"""Lossless transforms in the quantised DCT domain (jpegtran-style).

Why this is possible
--------------------
For an orthonormal DCT-II, mirroring a block along an axis multiplies each
coefficient by ``(-1)**k`` where ``k`` is the frequency index along that axis,
and transposing a block transposes its coefficient matrix.  Both operations are
exact on integer coefficients: no IDCT, no re-quantisation, no rounding.  A
geometric transform of the whole image is therefore a per-block coefficient
permutation (plus block-order permutation), which is what this module does.

Constraints
-----------
Geometric transforms require "perfect" geometry: the image dimensions must be
multiples of the MCU size (8x8 for 4:4:4, 16x16 for 4:2:0, ...).  Partial MCUs
at the right/bottom edge hold replicated padding that only makes sense in the
original orientation, so transforming them would not be lossless for the real
pixels.  :class:`TransformError` explains which multiple is required.

``transcode`` is the one lossy operation here: it re-quantises coefficients
with a new quantization table without going through pixels.
"""

from __future__ import annotations

import numpy as np

from ..core.container import JpegFile
from ..core.dct import round_half_away
from ..core.encoder import scale_quant_table
from ..core.schema import Component, FrameInfo
from ..core.tables import STD_CHROMA_QUANT, STD_LUMA_QUANT
from .errors import TransformError

#: Coefficient sign pattern for mirroring along an axis:
#: ``SIGN[k] = (-1)**k`` for k = 0..7.
SIGN = np.array([1, -1, 1, -1, 1, -1, 1, -1], dtype=np.int32)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def _new_frame(frame: FrameInfo, width: int, height: int, components: list[Component]) -> FrameInfo:
    return FrameInfo(
        width=width,
        height=height,
        components=components,
        precision=frame.precision,
        progressive=frame.progressive,
        restart_interval=frame.restart_interval,
        sof_marker=frame.sof_marker,
    )


def _clone_components(frame: FrameInfo, swap_hv: bool = False) -> list[Component]:
    out = []
    for c in frame.components:
        h, v = (c.v, c.h) if swap_hv else (c.h, c.v)
        out.append(Component(comp_id=c.comp_id, h=h, v=v, tq=c.tq, td=c.td, ta=c.ta))
    return out


def _check_perfect(jf: JpegFile, op: str) -> None:
    """Require image dimensions to be multiples of the MCU size."""
    mw, mh = jf.frame.mcu_pixels()
    w, h = jf.frame.width, jf.frame.height
    if w % mw or h % mh:
        comps = [(c.h, c.v) for c in jf.frame.components]
        hint = ""
        if comps[:3] == [(1, 1), (1, 1), (1, 1)]:
            hint = " With 4:4:4 the MCU is 8x8, so any multiple of 8 works."
        elif comps[:3] == [(2, 1), (1, 1), (1, 1)]:
            hint = " With 4:2:2 the MCU is 16x8, so width must be a multiple of 16 and height of 8."
        elif comps[:3] == [(2, 2), (1, 1), (1, 1)]:
            hint = " With 4:2:0 the MCU is 16x16, so both dimensions must be multiples of 16."
        raise TransformError(
            f"{op} needs dimensions that are multiples of the MCU size "
            f"({mw}x{mh}); got {w}x{h}.{hint}"
        )


def _result(jf: JpegFile, frame: FrameInfo, coeffs: list[np.ndarray]) -> JpegFile:
    out = jf.copy()
    out.frame = frame
    out.coefficients = [np.ascontiguousarray(c, dtype=np.int32) for c in coeffs]
    out.scan_count = 1
    return out


# ---------------------------------------------------------------------------
# Lossless geometric transforms
# ---------------------------------------------------------------------------
def flip_horizontal(jf: JpegFile) -> JpegFile:
    """Mirror left <-> right in the DCT domain.

    Each block keeps its position in the block grid, but grid columns are
    reversed and each block's coefficients are multiplied by ``(-1)**u``
    where ``u`` is the horizontal frequency index.
    """
    _check_perfect(jf, "horizontal flip")
    coeffs = []
    for blocks in jf.coefficients:
        # Reverse the block column order and flip the sign of odd horizontal
        # frequencies.  Mirroring in the sample domain is a sign change in the
        # frequency domain, not a reversal of the frequency axis.
        flipped = blocks[:, ::-1, :, :] * SIGN
        coeffs.append(flipped.astype(np.int32))
    frame = _new_frame(jf.frame, jf.frame.width, jf.frame.height, _clone_components(jf.frame))
    return _result(jf, frame, coeffs)


def flip_vertical(jf: JpegFile) -> JpegFile:
    """Mirror top <-> bottom in the DCT domain."""
    _check_perfect(jf, "vertical flip")
    coeffs = []
    for blocks in jf.coefficients:
        flipped = blocks[::-1, :, :, :] * SIGN[:, None]
        coeffs.append(flipped.astype(np.int32))
    frame = _new_frame(jf.frame, jf.frame.width, jf.frame.height, _clone_components(jf.frame))
    return _result(jf, frame, coeffs)


def transpose(jf: JpegFile) -> JpegFile:
    """Transpose the image (swap x and y); sampling factors h and v swap too."""
    _check_perfect(jf, "transpose")
    coeffs = [blocks.transpose(1, 0, 3, 2).astype(np.int32) for blocks in jf.coefficients]
    frame = _new_frame(
        jf.frame,
        jf.frame.height,
        jf.frame.width,
        _clone_components(jf.frame, swap_hv=True),
    )
    out = _result(jf, frame, coeffs)
    # The quantisation table has orientation too: dequantised coefficient
    # (u, v) is quantised by Q[u, v], so swapping the frequency axes requires
    # swapping the table entries as well (the Annex K tables are asymmetric).
    out.quant_tables = {tid: np.ascontiguousarray(t.T) for tid, t in jf.quant_tables.items()}
    return out


def transverse(jf: JpegFile) -> JpegFile:
    """Anti-transpose (transpose across the anti-diagonal)."""
    return rotate_180(transpose(jf))


def rotate_90(jf: JpegFile) -> JpegFile:
    """Rotate 90 degrees clockwise: transpose, then flip horizontally."""
    return flip_horizontal(transpose(jf))


def rotate_180(jf: JpegFile) -> JpegFile:
    """Rotate 180 degrees (equivalent to horizontal + vertical flip)."""
    return flip_vertical(flip_horizontal(jf))


def rotate_270(jf: JpegFile) -> JpegFile:
    """Rotate 90 degrees counter-clockwise: transpose, then flip vertically."""
    return flip_vertical(transpose(jf))


# ---------------------------------------------------------------------------
# Lossless cropping
# ---------------------------------------------------------------------------
def crop(jf: JpegFile, left: int, top: int, width: int, height: int) -> JpegFile:
    """Crop an MCU-aligned rectangle in the DCT domain.

    ``left``/``top``/``width``/``height`` are in pixels and must be multiples
    of the MCU size; the rectangle must lie inside the image.
    """
    frame = jf.frame
    mw, mh = frame.mcu_pixels()
    if left < 0 or top < 0 or width <= 0 or height <= 0:
        raise TransformError("crop rectangle must have non-negative origin and positive size")
    if left % mw or top % mh or width % mw or height % mh:
        raise TransformError(
            f"crop rectangle must be aligned to the MCU size {mw}x{mh}; "
            f"got left={left}, top={top}, width={width}, height={height}"
        )
    if left + width > frame.width or top + height > frame.height:
        raise TransformError(
            f"crop rectangle {left},{top} {width}x{height} exceeds image {frame.width}x{frame.height}"
        )
    mcu_x0, mcu_y0 = left // mw, top // mh
    mcu_w, mcu_h = width // mw, height // mh
    coeffs = []
    for comp, blocks in zip(frame.components, jf.coefficients):
        x0, y0 = mcu_x0 * comp.h, mcu_y0 * comp.v
        nx, ny = mcu_w * comp.h, mcu_h * comp.v
        coeffs.append(blocks[y0 : y0 + ny, x0 : x0 + nx].copy())
    new_frame = _new_frame(frame, width, height, _clone_components(frame))
    return _result(jf, new_frame, coeffs)


# ---------------------------------------------------------------------------
# DCT-domain transcoding (lossy: re-quantisation only)
# ---------------------------------------------------------------------------
def transcode(
    jf: JpegFile,
    quality: float | None = None,
    quant_tables: dict[int, np.ndarray] | None = None,
) -> JpegFile:
    """Re-quantise coefficients with new tables without touching pixels.

    Parameters
    ----------
    quality:
        Target IJG quality for every table (ignored for tables supplied in
        ``quant_tables``).
    quant_tables:
        Explicit replacement tables keyed by table id; overrides ``quality``
        for those ids.

    The output keeps the original sampling factors, frame geometry and
    metadata; only quantization tables and coefficient values change.
    """
    if quality is None and not quant_tables:
        raise TransformError("transcode needs a target quality or explicit quant_tables")
    new_tables: dict[int, np.ndarray] = {}
    for tid, old_table in jf.quant_tables.items():
        if quant_tables is not None and tid in quant_tables:
            new = np.asarray(quant_tables[tid], dtype=np.int32)
            if new.shape != (8, 8):
                raise TransformError(f"quantisation table {tid} must be 8x8")
            new_tables[tid] = new.copy()
            continue
        if quality is None:
            new_tables[tid] = old_table.copy()
            continue
        base = STD_LUMA_QUANT if tid == 0 else STD_CHROMA_QUANT
        new_tables[tid] = scale_quant_table(base, quality)
    out = jf.copy()
    for i, comp in enumerate(jf.frame.components):
        old = jf.quant_tables[comp.tq].astype(np.float64)
        new = new_tables[comp.tq].astype(np.float64)
        dequant = jf.coefficients[i].astype(np.float64) * old
        out.coefficients[i] = round_half_away(dequant / new).astype(np.int32)
    out.quant_tables = new_tables
    return out


def transform_name(fn) -> str:
    """Human-readable name of a transform function (for CLI/report output)."""
    return {
        flip_horizontal: "flip-horizontal",
        flip_vertical: "flip-vertical",
        transpose: "transpose",
        transverse: "transverse",
        rotate_90: "rotate-90",
        rotate_180: "rotate-180",
        rotate_270: "rotate-270",
    }.get(fn, getattr(fn, "__name__", str(fn)))
