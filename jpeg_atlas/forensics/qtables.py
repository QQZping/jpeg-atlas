"""Quantisation-table estimation from decoded pixels.

The JPEG decoder rounds each reconstructed sample to an 8-bit integer, so the
DCT of a decoded 8x8 block reproduces the original quantised coefficient
``c * q`` up to a small error (measured below at ~0.15-0.35 in coefficient
units for typical images).  For a single-compressed image, every coefficient
at frequency ``(r, c)`` therefore lies within a fraction of one unit of an
integer multiple of the table entry ``Q[r, c]``.

Estimator
---------
For each of the 64 positions independently:

1. collect all coefficients in the block grid, drop the near-zero ones
   (|x| < 1) which are indistinguishable from quantised zeros, and require
   enough samples and distinct integer values;
2. for candidate steps ``q = 2..255`` compute the *coverage*: the fraction of
   samples within ``tolerance`` (0.75) of a multiple of ``q``;
3. pick the **largest** ``q`` whose coverage reaches ``0.85``.

Divisors of the true step also reach high coverage, so taking the largest
qualifying candidate is what selects the true step; steps one unit above the
truth are rejected because real coefficients sit on exact multiples while the
tolerance is well below 1.

The estimated luma table is then matched against the IJG quality grid to
recover the quality factor.
"""

from __future__ import annotations

import numpy as np

from ..core import color
from ..core.dct import fdct
from ..core.encoder import scale_quant_table
from ..core.tables import STD_LUMA_QUANT

#: Default estimator parameters (calibrated in benchmarks/run_forensics_bench.py).
DEFAULT_COVERAGE = 0.85
DEFAULT_TOLERANCE = 0.75
DEFAULT_MIN_SAMPLES = 80
DEFAULT_MIN_DISTINCT = 5
DEFAULT_MIN_ABS = 1.0


def luma_plane(pixels) -> np.ndarray:
    """Return the luminance plane as float64 (2-D input is returned as float)."""
    arr = np.asarray(pixels)
    if arr.ndim == 2:
        return arr.astype(np.float64)
    if arr.ndim == 3 and arr.shape[2] >= 3:
        return color.rgb_to_y(arr[..., :3])
    if arr.ndim == 3 and arr.shape[2] == 1:
        return arr[..., 0].astype(np.float64)
    raise ValueError(f"expected a 2-D or HxWx3 image, got shape {arr.shape}")


def dct_coefficients(pixels, block: int = 8) -> np.ndarray:
    """Unquantised 8x8 DCT coefficients of the luminance plane.

    The image is cropped to a whole number of blocks; each block is level
    shifted by 128 before the forward DCT.  Shape: ``(ny, nx, 8, 8)``.
    """
    if block != 8:
        raise ValueError("only 8x8 blocks are supported")
    plane = luma_plane(pixels)
    h = plane.shape[0] // 8 * 8
    w = plane.shape[1] // 8 * 8
    if h == 0 or w == 0:
        raise ValueError("image must be at least 8x8 pixels")
    blocks = plane[:h, :w].reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3)
    return fdct(blocks - 128.0)


def estimate_quant_table(
    pixels,
    coverage: float = DEFAULT_COVERAGE,
    tolerance: float = DEFAULT_TOLERANCE,
    min_samples: int = DEFAULT_MIN_SAMPLES,
    min_distinct: int = DEFAULT_MIN_DISTINCT,
    min_abs: float = DEFAULT_MIN_ABS,
) -> np.ndarray:
    """Estimate the 8x8 luma quantisation table of a decoded image.

    Entries where the estimate is not supported by enough data are ``0``
    (unknown) — typically high-frequency positions of small or smooth images.
    """
    coeffs = dct_coefficients(pixels)
    table = np.zeros((8, 8), dtype=np.int32)
    for r in range(8):
        for c in range(8):
            x = coeffs[..., r, c].ravel()
            x = x[np.abs(x) >= min_abs]
            if x.size < min_samples:
                continue
            rounded = np.rint(x)
            distinct = np.unique(rounded).size
            if distinct < min_distinct:
                continue
            best = 0
            for q in range(2, 256):
                dist = np.abs(x - np.rint(x / q) * q)
                if float(np.mean(dist <= tolerance)) >= coverage:
                    best = q
            table[r, c] = best if best else 1
    return table


def quality_from_estimated_table(
    table,
    base=STD_LUMA_QUANT,
    known: np.ndarray | None = None,
) -> tuple[int, float]:
    """Nearest IJG quality for an estimated table.

    Only positions with a non-zero estimate are compared.  Returns
    ``(quality, mean_absolute_error)``; ``quality`` is ``0`` when nothing is
    known.
    """
    est = np.asarray(table, dtype=np.float64)
    mask = np.asarray(known, dtype=bool) if known is not None else (est > 0)
    if not mask.any():
        return 0, float("nan")
    best_q, best_err = 0, float("inf")
    for q in range(1, 101):
        cand = scale_quant_table(base, q).astype(np.float64)
        err = float(np.mean(np.abs(cand[mask] - est[mask])))
        if err < best_err - 1e-12:
            best_err, best_q = err, q
    return best_q, best_err


def table_match(estimated, truth) -> dict:
    """Compare an estimated table with the ground-truth table (for benchmarks)."""
    est = np.asarray(estimated)
    tr = np.asarray(truth)
    known = est > 0
    if not known.any():
        return {"known": 0, "exact": 0, "within1": 0, "exact_rate": float("nan"), "within1_rate": float("nan"), "mae": float("nan")}
    diff = np.abs(est[known] - tr[known])
    n = int(known.sum())
    return {
        "known": n,
        "exact": int((diff == 0).sum()),
        "within1": int((diff <= 1).sum()),
        "exact_rate": float((diff == 0).sum() / n),
        "within1_rate": float((diff <= 1).sum() / n),
        "mae": float(diff.mean()),
    }


def estimate_quality(pixels) -> dict:
    """Estimate the JPEG quality of a decoded image from its quantisation grid."""
    table = estimate_quant_table(pixels)
    known = table > 0
    quality, error = quality_from_estimated_table(table, known=known)
    return {
        "quality": quality,
        "table_error": None if np.isnan(error) else round(float(error), 4),
        "known_positions": int(known.sum()),
        "total_positions": 64,
        "estimated_table": table.tolist(),
        "coverage": float(known.mean()),
    }
