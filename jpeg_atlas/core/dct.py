"""Orthonormal 8x8 DCT-II / IDCT-III and coefficient quantisation.

The forward transform is

    F(u, v) = 1/4 C(u) C(v) sum_{x, y} f(x, y) cos((2x+1)u pi / 16) cos((2y+1)v pi / 16)

with C(0) = 1/sqrt(2) and C(k) = 1 otherwise.  It is implemented as a pair of
8x8 matrix products (``T @ block @ T.T``) applied in a single broadcast over
any number of blocks, which keeps the NumPy-only implementation compact and
numerically exact to ~1e-13.  A matrix formulation is used on purpose: the
tests verify the orthonormality identities and compare against explicit
summation, so the transform doubles as a reference implementation.

Quantisation follows the JPEG rounding rule: round to nearest, ties away
from zero (``round_half_away``), exactly like the integer DCT in libjpeg.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np


@lru_cache(maxsize=1)
def dct_matrix() -> np.ndarray:
    """Return the 8x8 orthonormal DCT-II basis matrix ``T`` (``T @ T.T == I``).

    ``T[k, n] = c(k)/2 * cos((2n+1) k pi / 16)`` with ``c(0)=1/sqrt(2)``.
    """
    k = np.arange(8, dtype=np.float64)[:, None]
    n = np.arange(8, dtype=np.float64)[None, :]
    mat = 0.5 * np.cos((2.0 * n + 1.0) * k * np.pi / 16.0)
    mat[0, :] *= 1.0 / np.sqrt(2.0)
    mat.setflags(write=False)
    return mat


def fdct(blocks: np.ndarray) -> np.ndarray:
    """Forward 8x8 DCT on the last two axes of ``blocks``."""
    t = dct_matrix()
    blocks = np.asarray(blocks, dtype=np.float64)
    return t @ blocks @ t.T


def idct(coeffs: np.ndarray) -> np.ndarray:
    """Inverse 8x8 DCT (DCT-III) on the last two axes of ``coeffs``."""
    t = dct_matrix()
    coeffs = np.asarray(coeffs, dtype=np.float64)
    return t.T @ coeffs @ t


def round_half_away(x: np.ndarray) -> np.ndarray:
    """Round to nearest integer with ties away from zero (JPEG / libjpeg rule)."""
    x = np.asarray(x, dtype=np.float64)
    return np.sign(x) * np.floor(np.abs(x) + 0.5)


def quantize(coeffs: np.ndarray, qtable: np.ndarray) -> np.ndarray:
    """Divide DCT coefficients by ``qtable`` and round to signed integers."""
    q = np.asarray(qtable, dtype=np.float64)
    return round_half_away(np.asarray(coeffs, dtype=np.float64) / q).astype(np.int32)


def dequantize(qcoeffs: np.ndarray, qtable: np.ndarray) -> np.ndarray:
    """Multiply quantised coefficients by their quantisation steps."""
    return np.asarray(qcoeffs, dtype=np.float64) * np.asarray(qtable, dtype=np.float64)


def block_dct_quantized(blocks: np.ndarray, qtable: np.ndarray) -> np.ndarray:
    """Convenience: forward DCT followed by quantisation."""
    return quantize(fdct(blocks), qtable)


def block_reconstruct(qblocks: np.ndarray, qtable: np.ndarray) -> np.ndarray:
    """Convenience: dequantisation followed by the inverse DCT (level-shifted)."""
    return idct(dequantize(qblocks, qtable))
