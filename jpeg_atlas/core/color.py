"""Colour space conversion between RGB and YCbCr (JFIF, full range).

Equations follow ITU-T T.871 (JFIF):
    Y  =  0.299 R + 0.587 G + 0.114 B
    Cb = -0.168736 R - 0.331264 G + 0.5 B + 128
    Cr =  0.5 R - 0.418688 G - 0.081312 B + 128
with the exact inverse used on the decoder side.  Both functions operate on
floating point arrays so the caller decides where rounding happens.
"""

from __future__ import annotations

import numpy as np

#: Forward matrix and offsets as ``(M, offset)``.
_FWD = np.array(
    [
        [0.299, 0.587, 0.114],
        [-0.168736, -0.331264, 0.5],
        [0.5, -0.418688, -0.081312],
    ],
    dtype=np.float64,
)
_FWD_OFFSET = np.array([0.0, 128.0, 128.0])

#: Inverse matrix (YCbCr with offset removed -> RGB).
_INV = np.linalg.inv(_FWD)


def rgb_to_ycbcr(rgb: np.ndarray) -> np.ndarray:
    """Convert ``(..., 3)`` RGB in [0, 255] to YCbCr (float64)."""
    arr = np.asarray(rgb, dtype=np.float64)
    out = arr @ _FWD.T + _FWD_OFFSET
    return out


def ycbcr_to_rgb(ycc: np.ndarray, clip: bool = True) -> np.ndarray:
    """Convert ``(..., 3)`` YCbCr to RGB; returns uint8 when ``clip`` is set."""
    arr = np.asarray(ycc, dtype=np.float64) - _FWD_OFFSET
    rgb = arr @ _INV.T
    if clip:
        rgb = np.clip(np.floor(rgb + 0.5), 0, 255).astype(np.uint8)
    return rgb


def rgb_to_y(rgb: np.ndarray) -> np.ndarray:
    """Luminance only (used by greyscale conversion)."""
    arr = np.asarray(rgb, dtype=np.float64)
    return arr @ _FWD[0]
