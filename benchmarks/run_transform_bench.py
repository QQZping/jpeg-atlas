"""Lossless transform benchmark: exactness, speed-up vs pixel re-encoding, size.

For each sampling preset and transform the bench compares two routes:

* **DCT route** — parse the stream, permute quantised coefficients, serialise;
* **pixel route** — decode to pixels, apply the equivalent numpy operation,
  re-encode at the same quality and subsampling.

Run directly to write ``benchmarks/results/transforms.json``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from benchmarks.common import RESULTS_DIR, best_time, environment, photo_image, write_json
else:
    from .common import RESULTS_DIR, best_time, environment, photo_image, write_json

import jpeg_atlas as ja
from jpeg_atlas.transforms import lossless as T

OPS = {
    "flip-h": (T.flip_horizontal, lambda a: a[:, ::-1]),
    "flip-v": (T.flip_vertical, lambda a: a[::-1, :]),
    "transpose": (T.transpose, lambda a: a.transpose(1, 0, 2)),
    "rotate90": (T.rotate_90, lambda a: np.rot90(a, k=-1)),
    "rotate180": (T.rotate_180, lambda a: np.rot90(a, k=2)),
    "rotate270": (T.rotate_270, lambda a: np.rot90(a, k=1)),
}


def _finite(values):
    return [v for v in values if v is not None and np.isfinite(v)]


def _finite_mean(values):
    vals = _finite(values)
    return float(np.mean(vals)) if vals else None


def _finite_min(values):
    vals = _finite(values)
    return float(np.min(vals)) if vals else None


def run() -> dict:
    img = photo_image(128, 160, seed=3)  # multiples of 16: perfect for 4:2:0
    rows = []
    for preset in ("444", "420"):
        for quality in (75, 90):
            data = ja.encode(img, quality=quality, subsampling=preset)
            base = ja.decode(data)
            for name, (fn, np_fn) in OPS.items():
                lossless_s, out_bytes = best_time(lambda: fn(ja.parse(data)).to_bytes(), repeat=3)
                got = ja.decode(out_bytes)
                want = np_fn(base)

                def pixel_route():
                    pixels = np_fn(ja.decode(data))
                    return ja.encode(pixels, quality=quality, subsampling=preset)

                pixel_s, pixel_bytes = best_time(pixel_route, repeat=2)
                pixel_decoded = ja.decode(pixel_bytes)
                pixel_diff = np.abs(pixel_decoded.astype(int) - want.astype(int))
                from jpeg_atlas.quality.metrics import psnr as _psnr

                rows.append(
                    {
                        "subsampling": preset,
                        "quality": quality,
                        "op": name,
                        "exact": bool(np.array_equal(got, want)),
                        "lossless_ms": 1e3 * lossless_s,
                        "pixel_route_ms": 1e3 * pixel_s,
                        "speedup": pixel_s / lossless_s,
                        "size_ratio": len(out_bytes) / len(data),
                        "size_ratio_pixel_route": len(pixel_bytes) / len(data),
                        "pixel_route_psnr": _psnr(pixel_decoded, want),
                        "pixel_route_max_diff": float(pixel_diff.max()),
                    }
                )
    summary = {
        "n_cases": len(rows),
        "all_exact": all(r["exact"] for r in rows),
        "speedup_mean": float(np.mean([r["speedup"] for r in rows])),
        "speedup_min": float(np.min([r["speedup"] for r in rows])),
        "size_ratio_mean": float(np.mean([r["size_ratio"] for r in rows])),
        "pixel_route_size_ratio_mean": float(np.mean([r["size_ratio_pixel_route"] for r in rows])),
        "lossless_ms_mean": float(np.mean([r["lossless_ms"] for r in rows])),
        "pixel_route_ms_mean": float(np.mean([r["pixel_route_ms"] for r in rows])),
        "pixel_route_exact_rate": float(np.mean([not np.isfinite(r["pixel_route_psnr"]) for r in rows])),
        "pixel_route_psnr_finite_mean": _finite_mean([r["pixel_route_psnr"] for r in rows]),
        "pixel_route_psnr_min": _finite_min([r["pixel_route_psnr"] for r in rows]),
        "pixel_route_max_diff_max": float(np.max([r["pixel_route_max_diff"] for r in rows])),
    }
    return {"benchmark": "transforms", "environment": environment(), "summary": summary, "rows": rows}


def main() -> int:
    result = run()
    path = write_json(RESULTS_DIR / "transforms.json", result)
    s = result["summary"]
    print(
        f"transforms: {s['n_cases']} cases, all exact={s['all_exact']}, "
        f"speed-up mean {s['speedup_mean']:.1f}x (min {s['speedup_min']:.1f}x), "
        f"size ratio {s['size_ratio_mean']:.3f} vs pixel route {s['pixel_route_size_ratio_mean']:.3f}, "
        f"pixel route exact {s['pixel_route_exact_rate']:.0%}, finite PSNR mean {s['pixel_route_psnr_finite_mean']}"
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
