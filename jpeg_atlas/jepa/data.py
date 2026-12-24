"""Synthetic DCT-block scenes for the JEPA-style latent prediction sandbox.

Each sample is a 16x16 scene (four 8x8 blocks) filled with one of eight
texture families with a random phase.  The phase makes *pixel* prediction
of a masked block impossible (the masked pixels are literally unpredictable),
while the *latent* class of the masked block is fully determined by the
visible blocks — the setting JEPA argues latent prediction is for.

A second dataset (:func:`make_scene_dataset`) additionally renders whole
32x32 images (16 blocks) for the HTML lab.
"""

from __future__ import annotations

import numpy as np

N_CLASSES = 8
BLOCK = 8
SCENE = 16  # 2x2 blocks


def _pattern(cls: int, size: int, phase: float, dx: float, dy: float) -> np.ndarray:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    x = xx + dx
    y = yy + dy
    if cls == 0:  # vertical stripes, period 8
        return 128.0 + 90.0 * np.sin(2 * np.pi * (x + phase) / 8.0)
    if cls == 1:  # horizontal stripes, period 8
        return 128.0 + 90.0 * np.sin(2 * np.pi * (y + phase) / 8.0)
    if cls == 2:  # diagonal stripes
        return 128.0 + 70.0 * np.sin(2 * np.pi * ((x + y) / np.sqrt(2.0) + phase) / 8.0)
    if cls == 3:  # 2-pixel checkerboard
        return 128.0 + 80.0 * np.cos(np.pi * x / 2.0 + phase) * np.cos(np.pi * y / 2.0)
    if cls == 4:  # vertical stripes, period 4
        return 128.0 + 80.0 * np.sin(2 * np.pi * (x + phase) / 4.0)
    if cls == 5:  # horizontal stripes, period 4
        return 128.0 + 80.0 * np.sin(2 * np.pi * (y + phase) / 4.0)
    if cls == 6:  # smooth blob
        return 128.0 + 85.0 * np.exp(-(((x - size / 2.0) ** 2 + (y - size / 2.0) ** 2) / 40.0))
    if cls == 7:  # product texture
        return 128.0 + 75.0 * np.sin(2 * np.pi * (x + phase) / 8.0) * np.sin(2 * np.pi * y / 8.0)
    raise ValueError(f"unknown class {cls}")


def make_scenes(n_samples: int = 4096, seed: int = 0, noise: float = 6.0, n_classes: int = N_CLASSES) -> dict:
    """Generate ``n_samples`` scenes: four blocks of one texture class.

    Each block is rendered with its **own** random phase and offset.  The
    phase makes the masked block's pixels unpredictable from its neighbours
    (the stripes need not line up), while the block's *class* — and therefore
    any phase-invariant representation of it — is fully determined by the
    visible blocks.  That is the regime latent prediction is meant for.

    Returns a dict with:
      ``blocks``  uint8 ``(N, 4, 8, 8)`` — the four 8x8 blocks per scene
      ``scenes``  uint8 ``(N, 16, 16)``
      ``classes`` int64 ``(N,)`` in ``0..n_classes-1``
    """
    rng = np.random.default_rng(seed)
    blocks = np.empty((n_samples, 4, BLOCK, BLOCK), dtype=np.uint8)
    scenes = np.empty((n_samples, SCENE, SCENE), dtype=np.uint8)
    labels = rng.integers(0, n_classes, size=n_samples)
    for i in range(n_samples):
        cls = int(labels[i])
        for j in range(4):
            phase = rng.uniform(0.0, 8.0)
            dx, dy = rng.uniform(-3.0, 3.0, size=2)
            canvas = _pattern(cls, BLOCK, phase, dx, dy) + rng.normal(0.0, noise, (BLOCK, BLOCK))
            blocks[i, j] = np.clip(np.rint(canvas), 0, 255).astype(np.uint8)
        scenes[i] = blocks[i].reshape(2, BLOCK, 2, BLOCK).transpose(0, 2, 1, 3).reshape(SCENE, SCENE)
    return {"blocks": blocks, "scenes": scenes, "classes": labels.astype(np.int64)}


def blocks_to_dct_features(blocks: np.ndarray) -> np.ndarray:
    """Flatten 8x8 pixel blocks into 64-D DCT feature vectors.

    Input shape ``(..., 8, 8)`` uint8 or float; output ``(..., 64)`` float64
    with coefficients in natural order (DC first), centred by subtracting 128
    and scaled by 1/64 so typical values are O(1).
    """
    from ..core.dct import fdct

    arr = np.asarray(blocks, dtype=np.float64) - 128.0
    coeffs = fdct(arr) / 64.0
    return coeffs.reshape(coeffs.shape[:-2] + (64,))


def make_scene_dataset(n_samples: int = 512, seed: int = 0, noise: float = 6.0) -> dict:
    """Larger 32x32 scenes (16 blocks) for the interactive HTML lab."""
    rng = np.random.default_rng(seed)
    images = np.empty((n_samples, 32, 32), dtype=np.uint8)
    labels = rng.integers(0, N_CLASSES, size=n_samples)
    for i in range(n_samples):
        cls = int(labels[i])
        phase = rng.uniform(0.0, 8.0)
        dx, dy = rng.uniform(-4.0, 4.0, size=2)
        canvas = _pattern(cls, 32, phase, dx, dy) + rng.normal(0.0, noise, (32, 32))
        images[i] = np.clip(np.rint(canvas), 0, 255).astype(np.uint8)
    blocks = images.reshape(n_samples, 4, 8, 4, 8).transpose(0, 1, 3, 2, 4).reshape(n_samples, 16, 8, 8)
    return {"images": images, "blocks": blocks, "classes": labels.astype(np.int64)}


def scene_statistics(blocks: np.ndarray) -> dict:
    """Basic statistics of a block dataset (used by tests/reports)."""
    b = np.asarray(blocks)
    return {
        "n_samples": int(b.shape[0]),
        "blocks_per_sample": int(b.shape[1]) if b.ndim == 4 else 1,
        "shape": list(b.shape),
        "mean": float(b.mean()),
        "std": float(b.std()),
        "min": int(b.min()),
        "max": int(b.max()),
    }
