"""The :class:`JpegFile` container model and segment payload parsers.

A parsed JPEG is represented as:

* ``frame``         -- geometry, sampling factors and component list
* ``quant_tables``  -- ``{id: 8x8 int32 array}`` in natural order
* ``huff_tables``   -- parsed DHT tables keyed by ``(class, id)``
* ``coefficients``  -- per component ``(ny, nx, 8, 8)`` int32 quantised DCT
                       blocks in natural order, padded to the MCU grid
* metadata          -- APPn payloads, comments, JFIF/Adobe parameters

``JpegFile.to_bytes()`` writes the structure back out; because coefficients are
written without ever touching pixels, a parse -> transform -> serialise cycle
is lossless.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

import numpy as np

from . import markers as M
from .encoder import encode_coefficients
from .errors import JPEGFormatError
from .huffman import HuffmanTable
from .schema import Component, FrameInfo
from .tables import ZIGZAG


# ---------------------------------------------------------------------------
# Segment payload parsers
# ---------------------------------------------------------------------------
def parse_dqt(payload: bytes) -> dict[int, np.ndarray]:
    """Parse a DQT payload into ``{table_id: 8x8 int32 array}``."""
    tables: dict[int, np.ndarray] = {}
    i = 0
    n = len(payload)
    while i < n:
        pq_tq = payload[i]
        i += 1
        pq = pq_tq >> 4
        tq = pq_tq & 0x0F
        if tq > 3:
            raise JPEGFormatError(f"invalid DQT table id {tq}")
        if pq == 0:
            if i + 64 > n:
                raise JPEGFormatError("truncated 8-bit DQT table")
            vals = np.frombuffer(payload, dtype=np.uint8, count=64, offset=i).astype(np.int32)
            i += 64
        elif pq == 1:
            if i + 128 > n:
                raise JPEGFormatError("truncated 16-bit DQT table")
            vals = np.frombuffer(payload, dtype=">u2", count=64, offset=i).astype(np.int32)
            i += 128
        else:
            raise JPEGFormatError(f"invalid DQT precision {pq}")
        table = np.empty(64, dtype=np.int32)
        table[ZIGZAG] = vals
        tables[tq] = table.reshape(8, 8)
    return tables


def parse_sof(payload: bytes, progressive: bool = False, sof_marker: int = M.SOF0) -> FrameInfo:
    """Parse an SOF payload into a :class:`FrameInfo`."""
    if len(payload) < 6:
        raise JPEGFormatError("truncated SOF segment")
    precision = payload[0]
    height = (payload[1] << 8) | payload[2]
    width = (payload[3] << 8) | payload[4]
    nf = payload[5]
    if precision != 8:
        raise JPEGFormatError(f"unsupported sample precision {precision} (only 8-bit)")
    if nf not in (1, 3, 4):
        raise JPEGFormatError(f"unsupported number of components: {nf}")
    if width == 0:
        raise JPEGFormatError("frame width is zero")
    if height == 0:
        raise JPEGFormatError("frame height 0 (DNL) is not supported")
    if len(payload) < 6 + 3 * nf:
        raise JPEGFormatError("SOF segment shorter than component list")
    comps: list[Component] = []
    for i in range(nf):
        off = 6 + 3 * i
        cid = payload[off]
        hv = payload[off + 1]
        tq = payload[off + 2]
        h, v = hv >> 4, hv & 0x0F
        if not (1 <= h <= 4 and 1 <= v <= 4):
            raise JPEGFormatError(f"invalid sampling factors h={h}, v={v}")
        if tq > 3:
            raise JPEGFormatError(f"invalid quantisation table selector {tq}")
        comps.append(Component(comp_id=cid, h=h, v=v, tq=tq))
    return FrameInfo(
        width=width,
        height=height,
        components=comps,
        precision=precision,
        progressive=progressive,
        sof_marker=sof_marker,
    )


def parse_sos(payload: bytes) -> tuple[list[tuple[int, int, int]], int, int, int, int]:
    """Parse an SOS payload.

    Returns ``(entries, ss, se, ah, al)`` where ``entries`` is a list of
    ``(component_id, dc_table_id, ac_table_id)`` triples and ``ss``/``se`` are
    the spectral selection bounds.
    """
    if len(payload) < 1:
        raise JPEGFormatError("truncated SOS segment")
    ns = payload[0]
    if ns < 1 or ns > 4:
        raise JPEGFormatError(f"invalid component count in SOS: {ns}")
    if len(payload) < 1 + 2 * ns + 3:
        raise JPEGFormatError("truncated SOS segment")
    entries = []
    for i in range(ns):
        off = 1 + 2 * i
        cid = payload[off]
        td_ta = payload[off + 1]
        entries.append((cid, td_ta >> 4, td_ta & 0x0F))
    off = 1 + 2 * ns
    ss, se = payload[off], payload[off + 1]
    ah_al = payload[off + 2]
    ah, al = ah_al >> 4, ah_al & 0x0F
    return entries, ss, se, ah, al


def parse_jfif(payload: bytes) -> dict:
    """Parse a JFIF APP0 payload."""
    if len(payload) < 14 or not payload.startswith(b"JFIF\x00"):
        raise JPEGFormatError("not a JFIF APP0 segment")
    units = payload[7]
    dx = (payload[8] << 8) | payload[9]
    dy = (payload[10] << 8) | payload[11]
    tw, th = payload[12], payload[13]
    return {
        "version": (payload[5], payload[6]),
        "units": units,
        "density": (dx, dy),
        "thumbnail": (tw, th),
        "thumbnail_data": payload[14 : 14 + 3 * tw * th],
    }


def parse_adobe(payload: bytes) -> dict:
    """Parse an Adobe APP14 payload (colour transform flag)."""
    if len(payload) < 12 or not payload.startswith(b"Adobe"):
        raise JPEGFormatError("not an Adobe APP14 segment")
    version = (payload[5] << 8) | payload[6]
    flags0 = (payload[7] << 8) | payload[8]
    flags1 = (payload[9] << 8) | payload[10]
    transform = payload[11]
    return {"version": version, "flags0": flags0, "flags1": flags1, "transform": transform}


# ---------------------------------------------------------------------------
# JpegFile
# ---------------------------------------------------------------------------
@dataclass
class JpegFile:
    """A parsed JPEG stream with direct access to its quantised coefficients."""

    frame: FrameInfo
    quant_tables: dict[int, np.ndarray]
    huff_tables: dict[tuple[int, int], HuffmanTable]
    coefficients: list[np.ndarray]
    app_segments: list[tuple[int, bytes]] = field(default_factory=list)
    comments: list[bytes] = field(default_factory=list)
    jfif: dict | None = None
    adobe: dict | None = None
    icc_chunks: list[bytes] = field(default_factory=list)
    trailing: bytes = b""
    file_size: int = 0
    scan_count: int = 0

    # -- introspection ---------------------------------------------------
    @property
    def width(self) -> int:
        return self.frame.width

    @property
    def height(self) -> int:
        return self.frame.height

    @property
    def num_components(self) -> int:
        return len(self.frame.components)

    @property
    def subsampling(self) -> str:
        return self.frame.sampling_string()

    def quant_table_list(self) -> list[tuple[int, list[list[int]]]]:
        return [(tid, np.asarray(t).astype(int).tolist()) for tid, t in sorted(self.quant_tables.items())]

    def summary(self) -> dict:
        """A JSON-serialisable description of the file."""
        luma = self.quant_tables.get(self.frame.components[0].tq)
        return {
            "width": self.width,
            "height": self.height,
            "components": self.num_components,
            "sampling": self.subsampling,
            "precision": self.frame.precision,
            "progressive": self.frame.progressive,
            "restart_interval": self.frame.restart_interval,
            "scans": self.scan_count,
            "file_size": self.file_size,
            "jfif": None if self.jfif is None else {k: v for k, v in self.jfif.items() if k != "thumbnail_data"},
            "adobe": self.adobe,
            "comments": [c.decode("utf-8", "replace") for c in self.comments],
            "app_markers": [M.marker_name(m) for m, _ in self.app_segments],
            "icc_profile_chunks": len(self.icc_chunks),
            "quant_table_ids": sorted(self.quant_tables),
            "huffman_table_keys": [list(k) for k in sorted(self.huff_tables)],
            "luma_quant_min_max": None if luma is None else [int(luma.min()), int(luma.max())],
            "mcus": list(self.frame.mcu_grid()),
            "mcu_pixels": list(self.frame.mcu_pixels()),
        }

    # -- serialisation ---------------------------------------------------
    def to_bytes(
        self,
        keep_metadata: bool = True,
        write_jfif: bool = True,
        restart_interval: int | None = None,
    ) -> bytes:
        """Serialise the current coefficients and tables back to JPEG bytes."""
        blocks_zz = [np.ascontiguousarray(_zigzag_last(c)).astype(np.int32) for c in self.coefficients]
        extra: list[tuple[int, bytes]] = []
        if keep_metadata:
            extra = [(m, p) for (m, p) in self.app_segments if m != M.APP0]
        comment = self.comments[0] if (keep_metadata and self.comments) else None
        jfif = self.jfif if (write_jfif and self.jfif is not None) else (None if write_jfif else False)
        if restart_interval is None:
            restart_interval = self.frame.restart_interval
        return encode_coefficients(
            blocks_zz,
            self.frame,
            self.quant_tables,
            self.huff_tables,
            jfif=jfif,
            comment=comment,
            extra_segments=extra,
            restart_interval=restart_interval,
        )

    def copy(self) -> "JpegFile":
        """Deep copy (coefficient arrays and tables are copied)."""
        return JpegFile(
            frame=FrameInfo(
                width=self.frame.width,
                height=self.frame.height,
                components=[Component(**vars(c)) for c in self.frame.components],
                precision=self.frame.precision,
                progressive=self.frame.progressive,
                restart_interval=self.frame.restart_interval,
            ),
            quant_tables={k: v.copy() for k, v in self.quant_tables.items()},
            huff_tables=dict(self.huff_tables),
            coefficients=[c.copy() for c in self.coefficients],
            app_segments=list(self.app_segments),
            comments=list(self.comments),
            jfif=None if self.jfif is None else dict(self.jfif),
            adobe=None if self.adobe is None else dict(self.adobe),
            icc_chunks=list(self.icc_chunks),
            trailing=self.trailing,
            file_size=self.file_size,
            scan_count=self.scan_count,
        )


def _zigzag_last(blocks: np.ndarray) -> np.ndarray:
    """(..., 8, 8) natural order -> (..., 64) zigzag order (view-free)."""
    flat = blocks.reshape(blocks.shape[:-2] + (64,))
    return flat[..., ZIGZAG]
