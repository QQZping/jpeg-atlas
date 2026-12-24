"""Error Level Analysis (ELA) and compression-artefact measurements.

ELA re-saves the decoded image at a fixed quality and measures where the
difference between the two versions is largest.  Regions that were edited or
spliced after the last JPEG save typically show a different error level from
the rest of the image.  It is a heuristic visual aid: results depend on the
chosen quality and are not proof of tampering.

The artefact measurements quantify the 8-pixel blocking grid left by every
JPEG save; the grid phase reveals crops/re-saves that are not aligned to the
original block boundaries.
"""

from __future__ import annotations

import numpy as np

from ..core.decoder import decode
from ..core.encoder import encode

DEFAULT_ELA_QUALITY = 90
DEFAULT_ELA_SCALE = 15.0


def _to_uint8(pixels) -> np.ndarray:
    arr = np.asarray(pixels)
    if arr.dtype != np.uint8:
        raise ValueError("ELA expects a uint8 image array")
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3 and arr.shape[2] == 3:
        return arr
    if arr.ndim == 3 and arr.shape[2] == 1:
        return arr[..., 0]
    raise ValueError(f"unsupported image shape {arr.shape}")


def ela_map(pixels, quality: int = DEFAULT_ELA_QUALITY) -> np.ndarray:
    """Absolute luminance difference between the image and its re-save at ``quality``."""
    arr = _to_uint8(pixels)
    data = encode(arr, quality=quality, subsampling="444")
    resaved = decode(data)
    diff = np.abs(resaved.astype(np.float64) - arr.astype(np.float64))
    if diff.ndim == 3:
        diff = diff.mean(axis=2)
    return diff


def ela_image(pixels, quality: int = DEFAULT_ELA_QUALITY, scale: float = DEFAULT_ELA_SCALE) -> np.ndarray:
    """Amplified ELA map clipped to 8-bit, suitable for saving as a PNG."""
    diff = ela_map(pixels, quality=quality)
    return np.clip(diff * scale, 0.0, 255.0).astype(np.uint8)


def ela_stats(pixels, quality: int = DEFAULT_ELA_QUALITY, scale: float = DEFAULT_ELA_SCALE) -> dict:
    """Summary statistics of the ELA map plus the strongest 8x8 blocks."""
    arr = _to_uint8(pixels)
    diff = ela_map(arr, quality=quality)
    h = diff.shape[0] // 8 * 8
    w = diff.shape[1] // 8 * 8
    blocks = diff[:h, :w].reshape(h // 8, 8, w // 8, 8).mean(axis=(1, 3))
    global_mean = float(diff.mean())
    flat = blocks.ravel()
    order = np.argsort(flat)[::-1][:5]
    top = [
        {
            "block": [int(i // blocks.shape[1]), int(i % blocks.shape[1])],
            "mean_error": round(float(flat[i]), 4),
            "ratio_to_global": round(float(flat[i] / global_mean), 3) if global_mean else 0.0,
        }
        for i in order
    ]
    return {
        "quality": int(quality),
        "scale": float(scale),
        "mean": round(global_mean, 4),
        "p95": round(float(np.percentile(diff, 95)), 4),
        "p99": round(float(np.percentile(diff, 99)), 4),
        "max": round(float(diff.max()), 4),
        "block_mean": round(float(blocks.mean()), 4),
        "block_max": round(float(blocks.max()), 4),
        "peak_block_ratio": round(float(blocks.max() / global_mean), 3) if global_mean else 0.0,
        "top_blocks": top,
    }


def boundary_profile(pixels, block: int = 8) -> dict:
    """Mean absolute gradient at every phase of the ``block``-pixel grid.

    Returns horizontal and vertical profiles of length ``block`` where index
    ``i`` is the mean gradient immediately *before* columns/rows congruent to
    ``i + 1`` modulo ``block``; the block boundary of an aligned JPEG sits at
    index ``block - 1``.
    """
    from .qtables import luma_plane

    plane = luma_plane(_to_uint8(pixels))
    return _boundary_profile_plane(plane, block)


def _boundary_profile_plane(plane: np.ndarray, block: int = 8) -> dict:
    """Boundary profile of an already converted luminance plane."""
    dh = np.abs(np.diff(plane, axis=1))
    dv = np.abs(np.diff(plane, axis=0))
    prof_h = np.array([float(dh[:, i::block].mean()) for i in range(block)])
    prof_v = np.array([float(dv[i::block, :].mean()) for i in range(block)])
    return {"horizontal": prof_h, "vertical": prof_v, "boundary_index": block - 1}


def blockiness_score(pixels, block: int = 8) -> dict:
    """How much stronger gradients are across block boundaries than inside blocks."""
    prof = boundary_profile(pixels, block)
    b = block - 1
    h_boundary = float(prof["horizontal"][b])
    h_interior = float(np.mean(np.delete(prof["horizontal"], b)))
    v_boundary = float(prof["vertical"][b])
    v_interior = float(np.mean(np.delete(prof["vertical"], b)))
    boundary = 0.5 * (h_boundary + v_boundary)
    interior = 0.5 * (h_interior + v_interior)
    return {
        "horizontal_ratio": h_boundary / h_interior if h_interior else float("inf"),
        "vertical_ratio": v_boundary / v_interior if v_interior else float("inf"),
        "blockiness": boundary / interior if interior else float("inf"),
        "boundary_gradient": boundary,
        "interior_gradient": interior,
    }


def estimate_block_grid(pixels, block: int = 8) -> dict:
    """Find the block-grid phase (crop/re-save offset) with the strongest boundary.

    Returns ``best_offset`` as ``(dy, dx)`` in ``0..block-1`` (the shift that
    makes block boundaries land on multiples of ``block``), plus the contrast
    between the best and worst phase.
    """
    from .qtables import luma_plane

    plane = luma_plane(_to_uint8(pixels))
    h, w = plane.shape
    scores = np.zeros((block, block))
    for dy in range(block):
        for dx in range(block):
            sub = plane[dy:, dx:]
            if sub.shape[0] < 2 * block or sub.shape[1] < 2 * block:
                continue
            prof = _boundary_profile_plane(sub, block)
            b = block - 1
            hb, hi = prof["horizontal"][b], np.mean(np.delete(prof["horizontal"], b))
            vb, vi = prof["vertical"][b], np.mean(np.delete(prof["vertical"], b))
            scores[dy, dx] = 0.5 * (hb / hi if hi else 0.0) + 0.5 * (vb / vi if vi else 0.0)
    dy, dx = np.unravel_index(int(np.argmax(scores)), scores.shape)
    best = float(scores[dy, dx])
    worst = float(scores.min())
    return {
        "best_offset": (int(dy), int(dx)),
        "aligned": bool((dy, dx) == (0, 0)),
        "score": round(best, 4),
        "worst_score": round(worst, 4),
        "contrast": round(best - worst, 4),
        "scores": np.round(scores, 3).tolist(),
    }
