"""Baseline sequential JPEG encoder (ITU-T T.81, clauses B, F and Annex K).

Two entry points:

``encode(image, quality=75, subsampling="420")``
    The end-to-end pixel path: RGB (or greyscale) uint8 array -> JPEG bytes.

``encode_coefficients(blocks_zz, frame, quant_tables, huff_tables)``
    The structural path: takes already-quantised zigzag coefficient blocks and
    writes a complete stream.  The lossless transform engine and the forensic
    re-encoder both build on it, which means pixel encoding and coefficient
    rewriting share one implementation of the container format.

Quantisation tables follow the IJG convention: the Annex K tables scaled by
``5000/q`` for ``q < 50`` and ``200 - 2q`` otherwise, clamped to ``[1, 255]``.
"""

from __future__ import annotations

import struct

import numpy as np

from . import markers as M
from .color import rgb_to_ycbcr
from .dct import fdct, quantize
from .entropy import encode_interleaved_scan
from .huffman import HuffmanTable, build_default_tables
from .schema import SUBSAMPLING_PRESETS, Component, FrameInfo
from .tables import STD_CHROMA_QUANT, STD_LUMA_QUANT, ZIGZAG


# ---------------------------------------------------------------------------
# Quantisation tables and the IJG quality scale
# ---------------------------------------------------------------------------
def quality_scale(quality: float) -> int:
    """IJG scale factor for a quality in ``1..100`` (50 -> 100, 100 -> 0)."""
    q = int(round(quality))
    q = max(1, min(100, q))
    if q < 50:
        return 5000 // q
    return 200 - 2 * q


def scale_quant_table(base: np.ndarray, quality: float) -> np.ndarray:
    """Scale an Annex K base table with the IJG quality factor."""
    scale = quality_scale(quality)
    vals = (np.asarray(base, dtype=np.int64) * scale + 50) // 100
    return np.clip(vals, 1, 255).astype(np.int32)


def quality_from_tables(luma_table: np.ndarray, base: np.ndarray = STD_LUMA_QUANT) -> tuple[int, float]:
    """Recover the IJG quality that would produce ``luma_table`` from ``base``.

    Returns ``(nearest_quality, mean_absolute_error)``; the error is over the
    64 table entries and is 0 when the table is exactly on the IJG grid.
    """
    table = np.asarray(luma_table, dtype=np.float64)
    best_q = 50
    best_err = float("inf")
    # quality is piecewise monotone in the table; exhaustively scan 1..100
    for q in range(1, 101):
        cand = scale_quant_table(base, q).astype(np.float64)
        err = float(np.mean(np.abs(cand - table)))
        if err < best_err:
            best_err = err
            best_q = q
    return best_q, best_err


def quant_tables_for_quality(quality: float, gray: bool = False) -> dict[int, np.ndarray]:
    """Standard luminance/chrominance tables for a given quality."""
    tables = {0: scale_quant_table(STD_LUMA_QUANT, quality)}
    if not gray:
        tables[1] = scale_quant_table(STD_CHROMA_QUANT, quality)
    return tables


# ---------------------------------------------------------------------------
# Pixel -> coefficient blocks
# ---------------------------------------------------------------------------
def _plane_to_blocks(
    plane: np.ndarray,
    comp: Component,
    h_max: int,
    v_max: int,
    mcus_x: int,
    mcus_y: int,
) -> np.ndarray:
    """Pad, subsample (box average) and cut a component plane into 8x8 blocks."""
    height, width = plane.shape
    padded_h = mcus_y * 8 * v_max
    padded_w = mcus_x * 8 * h_max
    if (height, width) != (padded_h, padded_w):
        pad_bottom = max(0, padded_h - height)
        pad_right = max(0, padded_w - width)
        padded = np.pad(plane, ((0, pad_bottom), (0, pad_right)), mode="edge")
    else:
        padded = plane
    fy = v_max // comp.v
    fx = h_max // comp.h
    out_h = mcus_y * comp.v * 8
    out_w = mcus_x * comp.h * 8
    if fy > 1 or fx > 1:
        pooled = padded.reshape(out_h, fy, out_w, fx).mean(axis=(1, 3))
        # libjpeg rounds the box average to the nearest integer before the DCT
        small = np.floor(pooled + 0.5)
    else:
        small = padded
    ny = mcus_y * comp.v
    nx = mcus_x * comp.h
    return small.reshape(ny, 8, nx, 8).transpose(0, 2, 1, 3)


def _blocks_to_zigzag(blocks: np.ndarray, qtable: np.ndarray) -> np.ndarray:
    """DCT, quantise and zigzag-order a stack of 8x8 pixel blocks."""
    shifted = blocks.astype(np.float64) - 128.0
    q = quantize(fdct(shifted), qtable)
    return q.reshape(q.shape[:-2] + (64,))[..., ZIGZAG].astype(np.int32)


def build_frame(width: int, height: int, gray: bool, subsampling: str) -> FrameInfo:
    """Construct the component layout for a new image."""
    if gray:
        comps = [Component(comp_id=1, h=1, v=1, tq=0, td=0, ta=0)]
    else:
        if subsampling not in SUBSAMPLING_PRESETS:
            raise ValueError(
                f"unknown subsampling {subsampling!r}; expected one of {sorted(SUBSAMPLING_PRESETS)}"
            )
        spec = SUBSAMPLING_PRESETS[subsampling]
        comps = [
            Component(
                comp_id=i + 1,
                h=spec[i][0],
                v=spec[i][1],
                tq=0 if i == 0 else 1,
                td=0 if i == 0 else 1,
                ta=0 if i == 0 else 1,
            )
            for i in range(3)
        ]
    return FrameInfo(width=width, height=height, components=comps)


# ---------------------------------------------------------------------------
# Coefficient -> file bytes
# ---------------------------------------------------------------------------
def encode_coefficients(
    blocks_zz: list[np.ndarray],
    frame: FrameInfo,
    quant_tables: dict[int, np.ndarray],
    huff_tables: dict[tuple[int, int], HuffmanTable],
    *,
    jfif: dict | None = None,
    comment: bytes | str | None = None,
    extra_segments: list[tuple[int, bytes]] | None = None,
    restart_interval: int = 0,
) -> bytes:
    """Serialise quantised coefficients into a complete baseline JPEG stream.

    Parameters
    ----------
    blocks_zz:
        One array per component, shape ``(ny_i, nx_i, 64)``, zigzag order.
    frame:
        Component layout; ``frame.width``/``frame.height`` give the image size.
    quant_tables:
        ``{table_id: 8x8 int array}`` in natural order.
    huff_tables:
        ``{(class, id): HuffmanTable}`` with class 0 = DC, 1 = AC.
    jfif:
        JFIF APP0 fields; ``None`` writes the standard 1.01 / 72dpi header,
        ``False`` omits APP0 entirely.
    comment:
        Optional COM segment text.
    extra_segments:
        Additional ``(marker, payload)`` pairs (APP1 EXIF, ICC, ...) written
        right after APP0.
    restart_interval:
        MCUs per restart interval (0 disables restart markers).
    """
    width, height = frame.width, frame.height
    if not (1 <= width <= 65535 and 1 <= height <= 65535):
        raise ValueError("JPEG dimensions must be within 1..65535")
    out = bytearray()
    out += bytes([0xFF, M.SOI])

    if jfif is None:
        jfif = {"version": (1, 1), "units": 0, "density": (1, 1), "thumbnail": (0, 0)}
    if jfif is not False and jfif is not None:
        ver = jfif.get("version", (1, 1))
        units = jfif.get("units", 0)
        dx, dy = jfif.get("density", (1, 1))
        tw, th = jfif.get("thumbnail", (0, 0))
        payload = (
            b"JFIF\x00"
            + bytes([ver[0], ver[1], units])
            + struct.pack(">HH", dx, dy)
            + bytes([tw, th])
        )
        out += M.segment(M.APP0, payload)
    for marker, payload in extra_segments or []:
        out += M.segment(marker, payload)
    if comment is not None:
        if isinstance(comment, str):
            comment = comment.encode("utf-8")
        out += M.segment(M.COM, comment)

    # DQT (one segment per table; each carries Pq/Tq = 0x00 | id)
    for tid in sorted(quant_tables):
        qt = np.asarray(quant_tables[tid])
        if qt.shape != (8, 8):
            raise ValueError("quantisation tables must be 8x8")
        values = qt.reshape(64)[ZIGZAG]
        if values.min() < 1 or values.max() > 255:
            raise ValueError("8-bit quantisation table entries must be in 1..255")
        out += M.segment(M.DQT, bytes([tid & 0x0F]) + values.astype(np.uint8).tobytes())

    # SOF0
    sof = bytearray([8])
    sof += struct.pack(">HH", height, width)
    sof.append(len(frame.components))
    for comp in frame.components:
        sof += bytes([comp.comp_id, (comp.h << 4) | comp.v, comp.tq])
    out += M.segment(M.SOF0, bytes(sof))

    # DHT: write exactly the tables referenced by the scan, in a stable order
    used: list[tuple[int, int]] = []
    for comp in frame.components:
        for key in ((0, comp.td), (1, comp.ta)):
            if key not in used:
                used.append(key)
    for key in used:
        table = huff_tables[key]
        if table.table_class is None or table.table_id is None:
            table = HuffmanTable(table.bits, table.values, key[0], key[1])
        out += M.segment(M.DHT, table.to_payload())

    if restart_interval:
        out += M.segment(M.DRI, struct.pack(">H", restart_interval))

    # SOS
    sos = bytearray([len(frame.components)])
    for comp in frame.components:
        sos += bytes([comp.comp_id, (comp.td << 4) | comp.ta])
    sos += bytes([0, 63, 0])
    out += M.segment(M.SOS, bytes(sos))

    out += encode_interleaved_scan(
        blocks_zz,
        frame,
        {c.td: huff_tables[(0, c.td)] for c in frame.components},
        {c.ta: huff_tables[(1, c.ta)] for c in frame.components},
        restart_interval=restart_interval,
    )
    out += bytes([0xFF, M.EOI])
    return bytes(out)


# ---------------------------------------------------------------------------
# End-to-end pixel encoder
# ---------------------------------------------------------------------------
def encode(
    image: np.ndarray,
    quality: float = 75,
    subsampling: str = "420",
    comment: bytes | str | None = None,
    restart_interval: int = 0,
    jfif: dict | None = None,
) -> bytes:
    """Encode a uint8 RGB / greyscale image as baseline JPEG bytes.

    Parameters
    ----------
    image:
        ``H x W`` (greyscale) or ``H x W x 3`` (RGB) array of ``uint8``.
    quality:
        1..100, IJG scale (50 = Annex K tables, 75 = libjpeg default).
    subsampling:
        ``"444"``, ``"422"``, ``"420"``, ``"440"`` or ``"411"`` (RGB only).
    """
    arr = np.asarray(image)
    if arr.dtype != np.uint8:
        raise ValueError("encode expects a uint8 image")
    if arr.ndim == 2:
        gray = True
        height, width = arr.shape
        luma = arr.astype(np.float64)
        chroma = None
    elif arr.ndim == 3 and arr.shape[2] == 1:
        gray = True
        height, width = arr.shape[:2]
        luma = arr[:, :, 0].astype(np.float64)
        chroma = None
    elif arr.ndim == 3 and arr.shape[2] == 3:
        gray = False
        height, width = arr.shape[:2]
        ycc = rgb_to_ycbcr(arr)
        luma = ycc[:, :, 0]
        chroma = (ycc[:, :, 1], ycc[:, :, 2])
    elif arr.ndim == 3 and arr.shape[2] == 4:
        raise ValueError("RGBA input: composite to RGB before encoding")
    else:
        raise ValueError(f"unsupported image shape {arr.shape}")

    frame = build_frame(width, height, gray, subsampling)
    frame.restart_interval = restart_interval
    quant_tables = quant_tables_for_quality(quality, gray=gray)
    huff_tables = build_default_tables(gray=gray)

    mcus_x, mcus_y = frame.mcu_grid()
    planes = [luma] if gray else [luma, chroma[0], chroma[1]]
    blocks_zz: list[np.ndarray] = []
    for comp, plane in zip(frame.components, planes):
        blocks = _plane_to_blocks(plane, comp, frame.h_max, frame.v_max, mcus_x, mcus_y)
        blocks_zz.append(_blocks_to_zigzag(blocks, quant_tables[comp.tq]))

    return encode_coefficients(
        blocks_zz,
        frame,
        quant_tables,
        huff_tables,
        jfif=jfif,
        comment=comment,
        restart_interval=restart_interval,
    )
