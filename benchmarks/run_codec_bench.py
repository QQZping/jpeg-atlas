"""Codec benchmark: rate-distortion, Pillow agreement, speed.

For every (image, subsampling, quality) the bench records
- our compressed size and Pillow's (libjpeg's) size for the same settings,
- PSNR / SSIM of our decode and of Pillow's decode of the same file,
- the pixel difference between our decode and Pillow's decode of *our* file,
- encode / decode wall time.

Run directly to write ``benchmarks/results/codec.json``.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from benchmarks.common import RESULTS_DIR, best_time, environment, photo_image, texture_image, write_json
else:
    from .common import RESULTS_DIR, best_time, environment, photo_image, texture_image, write_json

import jpeg_atlas as ja
from jpeg_atlas.quality import metrics as Q

DEFAULT_QUALITIES = (10, 20, 30, 40, 50, 60, 70, 80, 90, 95)
DEFAULT_SUBSAMPLINGS = ("444", "422", "420")
PILLOW_SUB = {"444": 0, "422": 1, "420": 2}


def _pillow_encode(img: np.ndarray, quality: int, subsampling: str) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format="JPEG", quality=quality, subsampling=PILLOW_SUB[subsampling])
    return buf.getvalue()


def _pillow_decode(data: bytes) -> np.ndarray:
    from PIL import Image

    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


def run(qualities=DEFAULT_QUALITIES, subsamplings=DEFAULT_SUBSAMPLINGS) -> dict:
    images = {
        "photo_128x160": photo_image(128, 160, seed=0),
        "texture_96x128": texture_image(96, 128, seed=1),
    }
    rows = []
    for image_name, img in images.items():
        for sub in subsamplings:
            for q in qualities:
                enc_s, data = best_time(lambda: ja.encode(img, quality=q, subsampling=sub), repeat=2)
                dec_s, ours = best_time(lambda: ja.decode(data), repeat=2)
                pil_data = _pillow_encode(img, q, sub)
                pil = _pillow_decode(data)  # Pillow decoding *our* stream
                row = {
                    "image": image_name,
                    "subsampling": sub,
                    "quality": q,
                    "bytes_ours": len(data),
                    "bytes_pillow": len(pil_data),
                    "size_ratio": len(data) / len(pil_data),
                    "bpp_ours": 8.0 * len(data) / (img.shape[0] * img.shape[1]),
                    "psnr_ours": Q.psnr(ours, img),
                    "psnr_pillow": Q.psnr(pil, img),
                    "ssim_ours": Q.ssim(ours, img),
                    "ssim_pillow": Q.ssim(pil, img),
                    "ours_vs_pillow_max": float(np.abs(ours.astype(int) - pil.astype(int)).max()),
                    "ours_vs_pillow_mean": float(np.abs(ours.astype(int) - pil.astype(int)).mean()),
                    "encode_ms": 1e3 * enc_s,
                    "decode_ms": 1e3 * dec_s,
                }
                rows.append(row)

    def agg(key, subset=None):
        vals = [r[key] for r in rows if subset is None or subset(r)]
        return {"mean": float(np.mean(vals)), "max": float(np.max(vals)), "min": float(np.min(vals))}

    summary = {
        "n_cases": len(rows),
        "size_ratio": agg("size_ratio"),
        "psnr_gap_db": {
            "mean": float(np.mean([r["psnr_ours"] - r["psnr_pillow"] for r in rows])),
            "max_abs": float(np.max(np.abs([r["psnr_ours"] - r["psnr_pillow"] for r in rows]))),
        },
        "ours_vs_pillow_max": agg("ours_vs_pillow_max"),
        "ours_vs_pillow_mean": agg("ours_vs_pillow_mean"),
        "encode_ms": agg("encode_ms"),
        "decode_ms": agg("decode_ms"),
    }
    return {"benchmark": "codec", "environment": environment(), "qualities": list(qualities), "subsamplings": list(subsamplings), "summary": summary, "rows": rows}


def main() -> int:
    result = run()
    path = write_json(RESULTS_DIR / "codec.json", result)
    s = result["summary"]
    print(f"codec: {s['n_cases']} cases, size ratio {s['size_ratio']['mean']:.3f}, "
          f"PSNR gap mean {s['psnr_gap_db']['mean']:+.3f} dB (max |gap| {s['psnr_gap_db']['max_abs']:.3f}), "
          f"ours-vs-Pillow max pixel diff max {s['ours_vs_pillow_max']['max']:.0f}")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
