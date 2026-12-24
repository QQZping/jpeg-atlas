"""Shared synthetic images and helpers for the test-suite."""

from __future__ import annotations

import io

import numpy as np

try:  # Pillow is only needed for interoperability tests
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None


def smooth_image(h: int = 96, w: int = 128, seed: int = 0) -> np.ndarray:
    """A deterministic photo-like RGB image (gradients, waves, mild noise)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    r = 128 + 90 * np.sin(xx / 9.0 + seed) * np.cos(yy / 13.0)
    g = 40 + 180 * (xx / max(1, w - 1)) + 20 * np.sin(yy / 5.0)
    b = 30 + 190 * (yy / max(1, h - 1)) + 25 * np.cos(xx / 7.0)
    img = np.stack([r, g, b], axis=-1) + rng.normal(0, 3.0, (h, w, 3))
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def texture_image(h: int = 97, w: int = 133, seed: int = 0) -> np.ndarray:
    """A noisier, odd-sized image used for stress tests."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    r = 128 + 100 * np.sin(xx / 3.0) * np.cos(yy / 4.0)
    g = xx * 255.0 / w
    b = yy * 255.0 / h
    img = np.stack([r, g, b], axis=-1) + rng.normal(0, 12.0, (h, w, 3))
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def gray_image(h: int = 90, w: int = 110, seed: int = 0) -> np.ndarray:
    return smooth_image(h, w, seed)[..., 0].copy()


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    if mse == 0:
        return float("inf")
    return 10.0 * np.log10(255.0 * 255.0 / mse)


def pillow_decode(data: bytes) -> np.ndarray:
    assert Image is not None, "Pillow is required for interoperability tests"
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


def pillow_decode_gray(data: bytes) -> np.ndarray:
    assert Image is not None
    return np.asarray(Image.open(io.BytesIO(data)).convert("L"))


def pillow_encode(img: np.ndarray, **kwargs) -> bytes:
    assert Image is not None
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format="JPEG", **kwargs)
    return buf.getvalue()
