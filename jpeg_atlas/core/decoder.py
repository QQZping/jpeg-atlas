"""Baseline JPEG decoder: byte stream -> coefficients -> pixels.

The parser handles baseline and extended-sequential Huffman streams (SOF0 /
SOF1) with any sampling factors in 1..4, restart intervals, multiple scans and
arbitrary ``huff_tables``; progressive streams (SOF2) are rejected with a
dedicated error.  Entropy decoding fills coefficient arrays directly, so
``parse()`` gives access to the quantised DCT domain without going through
pixels.  :func:`reconstruct` performs dequantisation, IDCT, upsampling and
colour conversion.
"""

from __future__ import annotations

import struct

import numpy as np

from . import markers as M
from .bitstream import BitReader
from .color import ycbcr_to_rgb
from .container import (
    JpegFile,
    parse_adobe,
    parse_dqt,
    parse_jfif,
    parse_sof,
    parse_sos,
)
from .dct import idct
from .entropy import decode_block
from .errors import JPEGDecodeError, JPEGFormatError
from .huffman import HuffmanTable
from .schema import FrameInfo

_APP_MARKERS = frozenset(range(M.APP0, M.APP15 + 1))


class UnsupportedJPEGError(JPEGFormatError):
    """Raised for valid JPEG features outside the baseline sequential subset."""


# ---------------------------------------------------------------------------
# Entropy decoding
# ---------------------------------------------------------------------------
def decode_scan(
    reader: BitReader,
    frame: FrameInfo,
    entries: list[tuple[int, int, int]],
    huff: dict[tuple[int, int], HuffmanTable],
    coeffs: list[np.ndarray],
    restart_interval: int,
) -> None:
    """Decode one scan into ``coeffs`` (in place).

    ``entries`` holds ``(component_id, dc_table_id, ac_table_id)`` per scan
    component.  Handles both interleaved (``len(entries) > 1``) and
    single-component scans, plus restart markers.
    """
    index_by_id = {c.comp_id: i for i, c in enumerate(frame.components)}
    resolved = []
    for cid, td, ta in entries:
        if cid not in index_by_id:
            raise JPEGFormatError(f"scan references unknown component id {cid}")
        ci = index_by_id[cid]
        comp = frame.components[ci]
        if (0, td) not in huff or (1, ta) not in huff:
            raise JPEGFormatError(
                f"scan references missing Huffman table (DC id {td}, AC id {ta})"
            )
        resolved.append((ci, comp, huff[(0, td)], huff[(1, ta)]))

    if len(resolved) == 1:
        # Non-interleaved scan: component's own block grid, no MCU padding.
        ci, comp, dc_tab, ac_tab = resolved[0]
        nx, ny = frame.real_block_grid(comp)
        grid = coeffs[ci]
        if ny > grid.shape[0] or nx > grid.shape[1]:
            raise JPEGFormatError("component block grid exceeds frame geometry")
        pred = 0
        idx = 0
        for y in range(ny):
            for x in range(nx):
                if restart_interval and idx and idx % restart_interval == 0:
                    reader.consume_restart_marker()
                    pred = 0
                block, pred = decode_block(reader, pred, dc_tab, ac_tab)
                grid[y, x] = block
                idx += 1
        return

    mcus_x, mcus_y = frame.mcu_grid()
    preds = [0] * len(resolved)
    mcu_index = 0
    for my in range(mcus_y):
        for mx in range(mcus_x):
            if restart_interval and mcu_index and mcu_index % restart_interval == 0:
                reader.consume_restart_marker()
                preds = [0] * len(resolved)
            for si, (ci, comp, dc_tab, ac_tab) in enumerate(resolved):
                grid = coeffs[ci]
                for v in range(comp.v):
                    row = my * comp.v + v
                    for h in range(comp.h):
                        col = mx * comp.h + h
                        block, preds[si] = decode_block(reader, preds[si], dc_tab, ac_tab)
                        grid[row, col] = block
            mcu_index += 1


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def parse(data: bytes, strict: bool = True) -> JpegFile:
    """Parse a JPEG byte stream into a :class:`JpegFile`.

    ``strict`` additionally verifies that the scan parameters describe a
    baseline sequential scan (``Ss=0, Se=63, Ah=Al=0``).
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("parse expects bytes")
    data = bytes(data)
    n = len(data)
    if n < 4:
        raise JPEGFormatError("stream too short to be a JPEG file")

    code, off = M.next_marker(data, 0)
    if code != M.SOI:
        raise JPEGFormatError("missing SOI marker: not a JPEG stream")
    pos = off + 2

    frame: FrameInfo | None = None
    quant: dict[int, np.ndarray] = {}
    huff: dict[tuple[int, int], HuffmanTable] = {}
    app_segments: list[tuple[int, bytes]] = []
    comments: list[bytes] = []
    icc_chunks: list[bytes] = []
    jfif: dict | None = None
    adobe: dict | None = None
    coeffs: list[np.ndarray] | None = None
    restart_interval = 0
    scan_count = 0
    trailing = b""
    seen_eoi = False

    while pos < n:
        code, off = M.next_marker(data, pos)
        if code == M.EOI:
            trailing = data[off + 2 :]
            seen_eoi = True
            break
        if code == M.SOI:
            pos = off + 2
            continue
        if code in M.STANDALONE_MARKERS or code == M.TEM:
            pos = off + 2
            continue
        if off + 4 > n:
            raise JPEGFormatError("truncated segment header")
        length = (data[off + 2] << 8) | data[off + 3]
        if length < 2 or off + 2 + length > n:
            raise JPEGFormatError(
                f"invalid segment length {length} for marker 0x{code:02X} at offset {off}"
            )
        payload = data[off + 4 : off + 2 + length]
        seg_end = off + 2 + length

        if code == M.DQT:
            quant.update(parse_dqt(payload))
        elif code in (M.SOF0, M.SOF1):
            if frame is not None:
                raise JPEGFormatError("multiple SOF segments")
            frame = parse_sof(payload, progressive=False, sof_marker=code)
        elif code in (M.SOF2, M.SOF6, M.SOF10, M.SOF14):
            raise UnsupportedJPEGError(
                "progressive JPEG (SOF2) is not supported by the baseline decoder; "
                "decode it to a baseline stream first (e.g. Pillow save with progressive=False)"
            )
        elif code in M.SOF_MARKERS:
            raise UnsupportedJPEGError(f"unsupported frame type {M.marker_name(code)}")
        elif code == M.DHT:
            for table in HuffmanTable.from_payload(payload):
                huff[(table.table_class, table.table_id)] = table
        elif code == M.DRI:
            if len(payload) < 2:
                raise JPEGFormatError("truncated DRI segment")
            restart_interval = struct.unpack(">H", payload[:2])[0]
        elif code == M.APP0:
            if payload.startswith(b"JFIF\x00"):
                jfif = parse_jfif(payload)
            else:
                app_segments.append((code, payload))
        elif code == M.APP14:
            if payload.startswith(b"Adobe"):
                adobe = parse_adobe(payload)
            app_segments.append((code, payload))
        elif code == M.APP2:
            if payload.startswith(b"ICC_PROFILE\x00"):
                icc_chunks.append(payload)
            app_segments.append((code, payload))
        elif code in _APP_MARKERS:
            app_segments.append((code, payload))
        elif code == M.COM:
            comments.append(payload)
        elif code == M.SOS:
            if frame is None:
                raise JPEGFormatError("SOS before SOF")
            entries, ss, se, ah, al = parse_sos(payload)
            for cid, td, ta in entries:
                for comp in frame.components:
                    if comp.comp_id == cid:
                        comp.td, comp.ta = td, ta
            if strict and (ss != 0 or se != 63 or ah != 0 or al != 0):
                raise UnsupportedJPEGError(
                    f"non-sequential scan parameters (Ss={ss}, Se={se}, Ah={ah}, Al={al})"
                )
            if coeffs is None:
                coeffs = _allocate_coefficients(frame)
            reader = BitReader(data, seg_end)
            decode_scan(reader, frame, entries, huff, coeffs, restart_interval)
            scan_count += 1
            pos = reader.pos
            continue
        else:
            # Unknown but length-delimited marker: skip its payload.
            pass
        pos = seg_end

    if frame is None:
        raise JPEGFormatError("no SOF segment found")
    if coeffs is None:
        raise JPEGFormatError("no SOS segment found")
    if not seen_eoi and strict:
        # Truncated files are common in the wild; the coefficients decoded so
        # far are still valid, so only the strict mode complains.
        raise JPEGFormatError("missing EOI marker (truncated stream?)")

    frame.restart_interval = restart_interval
    return JpegFile(
        frame=frame,
        quant_tables=quant,
        huff_tables=huff,
        coefficients=coeffs,
        app_segments=app_segments,
        comments=comments,
        jfif=jfif,
        adobe=adobe,
        icc_chunks=icc_chunks,
        trailing=trailing,
        file_size=n,
        scan_count=scan_count,
    )


def _allocate_coefficients(frame: FrameInfo) -> list[np.ndarray]:
    out = []
    for comp in frame.components:
        nx, ny = frame.block_grid(comp)
        out.append(np.zeros((ny, nx, 8, 8), dtype=np.int32))
    return out


# ---------------------------------------------------------------------------
# Reconstruction
# ---------------------------------------------------------------------------
def upsample_plane(plane: np.ndarray, out_h: int, out_w: int, method: str = "bilinear") -> np.ndarray:
    """Resample a component plane to ``(out_h, out_w)``.

    ``bilinear`` uses pixel-centre aligned bilinear interpolation (similar to
    libjpeg's "fancy" triangle upsampling), ``nearest`` replicates samples.
    """
    ih, iw = plane.shape
    if ih == out_h and iw == out_w:
        return plane
    if method == "nearest":
        yi = np.minimum((np.arange(out_h) * ih) // out_h, ih - 1)
        xi = np.minimum((np.arange(out_w) * iw) // out_w, iw - 1)
        return plane[yi][:, xi]
    if method != "bilinear":
        raise ValueError(f"unknown upsampling method {method!r}")
    # Upsample onto the integer-factor grid (e.g. 67 -> 134 for a 2x factor,
    # even when the image width is odd so the final grid is 134 for 133
    # pixels) and crop afterwards: this keeps sample phase aligned with
    # libjpeg instead of rescaling the whole plane.
    fy = max(1, int(np.ceil(out_h / ih - 1e-9)))
    fx = max(1, int(np.ceil(out_w / iw - 1e-9)))
    full_h, full_w = ih * fy, iw * fx
    ys = (np.arange(full_h, dtype=np.float64) + 0.5) / fy - 0.5
    xs = (np.arange(full_w, dtype=np.float64) + 0.5) / fx - 0.5
    y0 = np.clip(np.floor(ys).astype(np.intp), 0, ih - 1)
    x0 = np.clip(np.floor(xs).astype(np.intp), 0, iw - 1)
    y1 = np.clip(y0 + 1, 0, ih - 1)
    x1 = np.clip(x0 + 1, 0, iw - 1)
    wy = np.clip(ys - y0, 0.0, 1.0)[:, None]
    wx = np.clip(xs - x0, 0.0, 1.0)[None, :]
    top = plane[y0][:, x0] * (1.0 - wx) + plane[y0][:, x1] * wx
    bottom = plane[y1][:, x0] * (1.0 - wx) + plane[y1][:, x1] * wx
    out = top * (1.0 - wy) + bottom * wy
    return out[:out_h, :out_w]


def component_plane(jf: JpegFile, index: int, upsample: str = "bilinear") -> np.ndarray:
    """Fully reconstructed (unclipped, float) plane of component ``index``."""
    frame = jf.frame
    comp = frame.components[index]
    q = jf.quant_tables.get(comp.tq)
    if q is None:
        raise JPEGFormatError(f"component {comp.comp_id} references missing DQT table {comp.tq}")
    blocks = jf.coefficients[index]
    dequant = blocks.astype(np.float64) * q.astype(np.float64)
    pixels = idct(dequant) + 128.0  # (ny, nx, 8, 8)
    ny, nx = blocks.shape[:2]
    plane = pixels.transpose(0, 2, 1, 3).reshape(ny * 8, nx * 8)
    cw, ch = frame.component_size(comp)
    plane = plane[:ch, :cw]
    if (ch, cw) != (frame.height, frame.width):
        plane = upsample_plane(plane, frame.height, frame.width, method=upsample)
    return plane


def reconstruct(jf: JpegFile, upsample: str = "bilinear") -> np.ndarray:
    """Turn decoded coefficients into pixels (``H x W x 3`` or ``H x W`` uint8)."""
    frame = jf.frame
    ncomp = len(frame.components)
    if ncomp == 1:
        plane = component_plane(jf, 0, upsample)
        return np.clip(np.floor(plane + 0.5), 0, 255).astype(np.uint8)
    if ncomp == 3:
        planes = [component_plane(jf, i, upsample) for i in range(3)]
        ycc = np.stack(planes, axis=-1)
        if jf.adobe is not None and jf.adobe.get("transform") == 0:
            # Adobe transform 0 means RGB already (no YCbCr conversion).
            rgb = ycc
            return np.clip(np.floor(rgb + 0.5), 0, 255).astype(np.uint8)
        return ycbcr_to_rgb(ycc)
    raise UnsupportedJPEGError(
        f"cannot reconstruct {ncomp}-component images (CMYK/YCCK not supported)"
    )


def decode(data: bytes, upsample: str = "bilinear") -> np.ndarray:
    """Decode a baseline JPEG byte stream into a uint8 image array."""
    return reconstruct(parse(data), upsample=upsample)
