"""Shared helpers for the benchmark scripts: images, timing, JSON output."""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "benchmarks" / "results"
REPORTS_DIR = ROOT / "reports"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def environment() -> dict:
    info = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
    }
    try:
        import PIL

        info["pillow"] = PIL.__version__
    except Exception:  # pragma: no cover
        info["pillow"] = None
    try:
        import jpeg_atlas

        info["jpeg_atlas"] = jpeg_atlas.__version__
    except Exception:  # pragma: no cover
        pass
    return info


def photo_image(h: int = 128, w: int = 160, seed: int = 0, noise: float = 4.0) -> np.ndarray:
    """Deterministic photo-like synthetic image (waves, gradients, mild noise)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    r = 128 + 90 * np.sin(xx / 9.0 + seed) * np.cos(yy / 13.0)
    g = 40 + 180 * (xx / max(1, w - 1)) + 20 * np.sin(yy / 5.0)
    b = 30 + 190 * (yy / max(1, h - 1)) + 25 * np.cos(xx / 7.0)
    img = np.stack([r, g, b], axis=-1) + rng.normal(0, noise, (h, w, 3))
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def texture_image(h: int = 96, w: int = 128, seed: int = 0, noise: float = 12.0) -> np.ndarray:
    """Deterministic high-detail synthetic image."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    r = 128 + 100 * np.sin(xx / 3.0 + seed) * np.cos(yy / 4.0)
    g = xx * 255.0 / max(1, w - 1)
    b = yy * 255.0 / max(1, h - 1)
    img = np.stack([r, g, b], axis=-1) + rng.normal(0, noise, (h, w, 3))
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def best_time(fn, repeat: int = 3) -> tuple[float, object]:
    """Run ``fn`` ``repeat`` times; return ``(best_seconds, last_result)``."""
    best = float("inf")
    result = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        result = fn()
        best = min(best, time.perf_counter() - t0)
    return best, result


def auc(scores_pos, scores_neg) -> float:
    """ROC-AUC via the Mann-Whitney U statistic (0.5 = chance, 1.0 = perfect)."""
    pos = np.asarray(scores_pos, dtype=np.float64)
    neg = np.asarray(scores_neg, dtype=np.float64)
    if pos.size == 0 or neg.size == 0:
        return float("nan")
    greater = (pos[:, None] > neg[None, :]).sum()
    ties = (pos[:, None] == neg[None, :]).sum()
    return float((greater + 0.5 * ties) / (pos.size * neg.size))


def jsonable(obj):
    """Recursively convert numpy scalars/arrays to plain Python objects."""
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        value = float(obj)
        if not np.isfinite(value):
            return None
        return value
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(jsonable(payload), indent=2) + "\n", encoding="utf-8")
    return path


def markdown_table(headers: list[str], rows: list[list]) -> str:
    def fmt(v):
        if isinstance(v, float):
            if np.isnan(v):
                return "n/a"
            return f"{v:.4g}" if abs(v) < 1e-3 or abs(v) >= 1e5 else f"{v:.3f}".rstrip("0").rstrip(".") or "0"
        return str(v)

    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(fmt(v) for v in row) + " |")
    return "\n".join(lines)
