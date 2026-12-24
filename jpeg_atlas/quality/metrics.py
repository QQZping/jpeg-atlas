"""Full-reference image quality metrics (NumPy only).

Implemented from the original definitions:

* MSE / RMSE / MAE / PSNR on 8-bit images (``data_range=255``).
* SSIM (Wang, Bovik, Sheikh, Simoncelli, IEEE TIP 2004) with an 11x11 Gaussian
  window (sigma 1.5), sample covariance and ``C1=(0.01 L)^2``, ``C2=(0.03 L)^2``.
* MS-SSIM (Wang, Simoncelli, Bovik, IEEE TIP 2003) over a dyadic pyramid
  produced by 2x2 average pooling.

For colour inputs, SSIM/MS-SSIM are computed per channel and averaged, which is
the convention used by ``skimage.metrics.structural_similarity`` with
``channel_axis=-1``.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

DEFAULT_WEIGHTS = (0.0448, 0.2856, 0.3001, 0.2363, 0.1333)


# ---------------------------------------------------------------------------
# Point-wise distortion metrics
# ---------------------------------------------------------------------------
def _as_float(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def mse(a, b) -> float:
    """Mean squared error between two arrays."""
    x, y = _as_float(a), _as_float(b)
    if x.shape != y.shape:
        raise ValueError(f"shape mismatch: {x.shape} vs {y.shape}")
    return float(np.mean((x - y) ** 2))


def rmse(a, b) -> float:
    """Root mean squared error."""
    return float(np.sqrt(mse(a, b)))


def mae(a, b) -> float:
    """Mean absolute error."""
    return float(np.mean(np.abs(_as_float(a) - _as_float(b))))


def max_abs_diff(a, b) -> float:
    """Largest absolute difference."""
    return float(np.max(np.abs(_as_float(a) - _as_float(b))))


def psnr(a, b, data_range: float = 255.0) -> float:
    """Peak signal-to-noise ratio in dB (``inf`` for identical inputs)."""
    err = mse(a, b)
    if err == 0.0:
        return float("inf")
    return float(10.0 * np.log10((data_range ** 2) / err))


# ---------------------------------------------------------------------------
# SSIM
# ---------------------------------------------------------------------------
@lru_cache(maxsize=8)
def _gaussian_kernel(size: int = 11, sigma: float = 1.5) -> np.ndarray:
    x = np.arange(size, dtype=np.float64) - (size - 1) / 2.0
    k = np.exp(-(x ** 2) / (2.0 * sigma ** 2))
    k /= k.sum()
    k.setflags(write=False)
    return k


def _filter_separable(img: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Same-size separable correlation with reflect padding."""
    r = len(kernel) // 2
    h, w = img.shape
    padded = np.pad(img, ((0, 0), (r, r)), mode="reflect")
    tmp = np.zeros_like(img, dtype=np.float64)
    for i, weight in enumerate(kernel):
        tmp += weight * padded[:, i : i + w]
    padded = np.pad(tmp, ((r, r), (0, 0)), mode="reflect")
    out = np.zeros_like(img, dtype=np.float64)
    for i, weight in enumerate(kernel):
        out += weight * padded[i : i + h, :]
    return out


def ssim_map(
    a,
    b,
    data_range: float = 255.0,
    win_size: int = 11,
    sigma: float = 1.5,
    K1: float = 0.01,
    K2: float = 0.03,
) -> np.ndarray:
    """Per-pixel SSIM map for two single-channel images."""
    x, y = _as_float(a), _as_float(b)
    if x.shape != y.shape:
        raise ValueError(f"shape mismatch: {x.shape} vs {y.shape}")
    if x.ndim != 2:
        raise ValueError("ssim_map expects 2-D single-channel images")
    if min(x.shape) < win_size:
        raise ValueError(f"images must be at least {win_size}x{win_size} for SSIM")
    kernel = _gaussian_kernel(win_size, sigma)
    c1 = (K1 * data_range) ** 2
    c2 = (K2 * data_range) ** 2
    np_ = win_size * win_size
    cov_norm = np_ / (np_ - 1.0)  # sample covariance (unbiased)

    mu_x = _filter_separable(x, kernel)
    mu_y = _filter_separable(y, kernel)
    mu_x2, mu_y2, mu_xy = mu_x * mu_x, mu_y * mu_y, mu_x * mu_y

    sigma_x2 = cov_norm * (_filter_separable(x * x, kernel) - mu_x2)
    sigma_y2 = cov_norm * (_filter_separable(y * y, kernel) - mu_y2)
    sigma_xy = cov_norm * (_filter_separable(x * y, kernel) - mu_xy)

    numerator = (2.0 * mu_xy + c1) * (2.0 * sigma_xy + c2)
    denominator = (mu_x2 + mu_y2 + c1) * (sigma_x2 + sigma_y2 + c2)
    return numerator / denominator


def ssim(a, b, data_range: float = 255.0, win_size: int = 11, sigma: float = 1.5) -> float:
    """Structural similarity index (mean of the SSIM map, averaged over channels)."""
    x, y = _as_float(a), _as_float(b)
    if x.ndim == 2:
        return float(np.mean(ssim_map(x, y, data_range, win_size, sigma)))
    if x.ndim == 3:
        return float(
            np.mean([np.mean(ssim_map(x[..., c], y[..., c], data_range, win_size, sigma)) for c in range(x.shape[2])])
        )
    raise ValueError("ssim expects 2-D or 3-D arrays")


def downsample_2x(img: np.ndarray) -> np.ndarray:
    """Dyadic low-pass downsampling: 2x2 average pooling (as in MS-SSIM)."""
    img = np.asarray(img, dtype=np.float64)
    h, w = img.shape[:2]
    h2, w2 = h // 2, w // 2
    if h2 == 0 or w2 == 0:
        raise ValueError("image too small to downsample")
    core = img[: h2 * 2, : w2 * 2]
    if img.ndim == 2:
        return core.reshape(h2, 2, w2, 2).mean(axis=(1, 3))
    return core.reshape(h2, 2, w2, 2, img.shape[2]).mean(axis=(1, 3))


def ms_ssim(
    a,
    b,
    data_range: float = 255.0,
    weights=DEFAULT_WEIGHTS,
    win_size: int = 11,
    sigma: float = 1.5,
) -> float:
    """Multi-scale SSIM.

    Uses as many dyadic scales as the image supports (up to ``len(weights)``)
    and renormalises the weights when fewer scales are available.
    """
    x, y = _as_float(a), _as_float(b)
    if x.shape != y.shape:
        raise ValueError(f"shape mismatch: {x.shape} vs {y.shape}")
    weights = np.asarray(weights, dtype=np.float64)
    levels = []
    cx, cy = x, y
    for _ in range(len(weights)):
        if min(cx.shape[:2]) < win_size:
            break
        levels.append((cx, cy))
        h, w = cx.shape[:2]
        if h // 2 < win_size or w // 2 < win_size:
            break
        cx = downsample_2x(cx)
        cy = downsample_2x(cy)
    if not levels:
        raise ValueError(f"images too small for MS-SSIM (need at least {win_size}x{win_size})")
    w = weights[: len(levels)]
    w = w / w.sum()
    value = 1.0
    for index, (lx, ly) in enumerate(levels):
        if index == len(levels) - 1:
            s = ssim(lx, ly, data_range, win_size, sigma)
        else:
            # contrast-structure term: mean of (sigma_xy + C2)/(sigma_x2 + sigma_y2 + C2)
            s = _cs_score(lx, ly, data_range, win_size, sigma)
        value *= max(s, 0.0) ** w[index]
    return float(value)


def _cs_score(a, b, data_range, win_size, sigma) -> float:
    """Mean contrast-structure term (the CS component of SSIM)."""
    x, y = _as_float(a), _as_float(b)
    if x.ndim == 3:
        return float(np.mean([_cs_score(x[..., c], y[..., c], data_range, win_size, sigma) for c in range(x.shape[2])]))
    kernel = _gaussian_kernel(win_size, sigma)
    c2 = (0.03 * data_range) ** 2
    np_ = win_size * win_size
    cov_norm = np_ / (np_ - 1.0)
    mu_x = _filter_separable(x, kernel)
    mu_y = _filter_separable(y, kernel)
    sigma_x2 = cov_norm * (_filter_separable(x * x, kernel) - mu_x * mu_x)
    sigma_y2 = cov_norm * (_filter_separable(y * y, kernel) - mu_y * mu_y)
    sigma_xy = cov_norm * (_filter_separable(x * y, kernel) - mu_x * mu_y)
    return float(np.mean((2.0 * sigma_xy + c2) / (sigma_x2 + sigma_y2 + c2)))
