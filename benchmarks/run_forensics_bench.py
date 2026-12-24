"""Forensics benchmark: quantisation-table estimation and double-JPEG scoring.

Reports
- how often the per-position estimator recovers the exact luma table entry,
  the estimated quality, and coverage, across qualities / subsampling / seeds;
- false-positive rate of the comb detector on single-compressed images and
  true-positive rate on coarse-then-fine double-compressed images, plus the
  ROC-AUC of the score;
- correctness of block-grid phase detection and blockiness separation.

Run directly to write ``benchmarks/results/forensics.json``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from benchmarks.common import RESULTS_DIR, auc, environment, photo_image, write_json
else:
    from .common import RESULTS_DIR, auc, environment, photo_image, write_json

import jpeg_atlas as ja
from jpeg_atlas.core.encoder import scale_quant_table
from jpeg_atlas.core.tables import STD_LUMA_QUANT
from jpeg_atlas.forensics import double_jpeg as DJ
from jpeg_atlas.forensics import ela as ELA
from jpeg_atlas.forensics import qtables as QT


def _pillow_roundtrip(img: np.ndarray, quality: int) -> np.ndarray:
    from PIL import Image
    import io

    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format="JPEG", quality=quality, subsampling=2)
    return np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"))


def run_quant_tables(seeds=(0, 1, 2), qualities=(30, 50, 70, 85, 95), subsamplings=("444", "420")) -> dict:
    rows = []
    for seed in seeds:
        img = photo_image(256, 256, seed=seed, noise=15.0)
        for sub in subsamplings:
            for q in qualities:
                pixels = ja.decode(ja.encode(img, quality=q, subsampling=sub))
                est = QT.estimate_quant_table(pixels)
                match = QT.table_match(est, scale_quant_table(STD_LUMA_QUANT, q))
                est_q, q_err = QT.quality_from_estimated_table(est)
                rows.append(
                    {
                        "seed": seed,
                        "subsampling": sub,
                        "quality": q,
                        "known": match["known"],
                        "exact_rate": match["exact_rate"],
                        "within1_rate": match["within1_rate"],
                        "mae": match["mae"],
                        "quality_est": int(est_q),
                        "quality_abs_err": int(abs(est_q - q)),
                        "quality_table_err": float(q_err),
                    }
                )
    summary = {
        "n_cases": len(rows),
        "known_mean": float(np.mean([r["known"] for r in rows])),
        "exact_rate_mean": float(np.mean([r["exact_rate"] for r in rows])),
        "within1_rate_min": float(np.min([r["within1_rate"] for r in rows])),
        "mae_mean": float(np.mean([r["mae"] for r in rows])),
        "quality_exact_rate": float(np.mean([r["quality_abs_err"] == 0 for r in rows])),
        "quality_within1_rate": float(np.mean([r["quality_abs_err"] <= 1 for r in rows])),
        "quality_abs_err_mean": float(np.mean([r["quality_abs_err"] for r in rows])),
        "quality_abs_err_max": int(np.max([r["quality_abs_err"] for r in rows])),
    }
    return {"summary": summary, "rows": rows}


def run_double_jpeg(seeds=(0, 1, 2)) -> dict:
    singles_q = (30, 45, 60, 75, 90)
    double_pairs = ((40, 85), (50, 90), (60, 90), (70, 85), (70, 92), (55, 95), (65, 88), (45, 80))
    total = len(singles_q) * len(seeds)
    single_scores, double_scores = [], []
    single_rows, double_rows = [], []
    for seed in seeds:
        img = photo_image(256, 256, seed=seed, noise=15.0)
        for q in singles_q:
            pixels = _pillow_roundtrip(img, q)
            rep = DJ.double_jpeg_report(pixels)
            single_scores.append(rep["score"])
            single_rows.append({"seed": seed, "quality": q, "score": rep["score"], "period": rep["best_period"], "flagged": rep["flagged"]})
        for q1, q2 in double_pairs:
            first = _pillow_roundtrip(img, q1)
            second = _pillow_roundtrip(first, q2)
            rep = DJ.double_jpeg_report(second)
            double_scores.append(rep["score"])
            double_rows.append({"seed": seed, "q1": q1, "q2": q2, "score": rep["score"], "period": rep["best_period"], "flagged": rep["flagged"]})
    threshold = DJ.DEFAULT_COMB_THRESHOLD
    summary = {
        "n_single": len(single_scores),
        "n_double": len(double_scores),
        "threshold": threshold,
        "single_score_mean": float(np.mean(single_scores)),
        "single_score_max": float(np.max(single_scores)),
        "double_score_mean": float(np.mean(double_scores)),
        "fpr": float(np.mean(np.asarray(single_scores) >= threshold)),
        "tpr": float(np.mean(np.asarray(double_scores) >= threshold)),
        "auc": auc(double_scores, single_scores),
    }
    return {"summary": summary, "singles": single_rows, "doubles": double_rows}


def run_artifacts(seeds=(0, 1, 2)) -> dict:
    rows = []
    for seed in seeds:
        img = photo_image(256, 256, seed=seed, noise=15.0)
        pixels = ja.decode(ja.encode(img, quality=70, subsampling="420"))
        grid = ELA.estimate_block_grid(pixels)
        crops = {}
        for dy, dx in ((3, 5), (1, 1), (7, 2)):
            g = ELA.estimate_block_grid(pixels[dy:, dx:])
            crops[f"{dy},{dx}"] = {"best_offset": list(g["best_offset"]), "correct": bool(g["best_offset"] == ((8 - dy) % 8, (8 - dx) % 8))}
        rows.append(
            {
                "seed": seed,
                "blockiness_jpeg": ELA.blockiness_score(pixels)["blockiness"],
                "blockiness_raw": ELA.blockiness_score(img)["blockiness"],
                "grid_aligned_correct": bool(grid["aligned"]),
                "grid_contrast": grid["contrast"],
                "crops": crops,
            }
        )
    summary = {
        "n_cases": len(rows),
        "blockiness_jpeg_mean": float(np.mean([r["blockiness_jpeg"] for r in rows])),
        "blockiness_raw_mean": float(np.mean([r["blockiness_raw"] for r in rows])),
        "grid_aligned_accuracy": float(np.mean([r["grid_aligned_correct"] for r in rows])),
        "grid_crop_accuracy": float(np.mean([c["correct"] for r in rows for c in r["crops"].values()])),
    }
    return {"summary": summary, "rows": rows}


def run(seeds=(0, 1, 2)) -> dict:
    return {
        "benchmark": "forensics",
        "environment": environment(),
        "qtables": run_quant_tables(seeds=seeds),
        "double_jpeg": run_double_jpeg(seeds=seeds),
        "artifacts": run_artifacts(seeds=seeds),
    }


def main() -> int:
    result = run()
    path = write_json(RESULTS_DIR / "forensics.json", result)
    qt = result["qtables"]["summary"]
    dj = result["double_jpeg"]["summary"]
    ar = result["artifacts"]["summary"]
    print(
        f"qtables: exact {qt['exact_rate_mean']:.3f}, within1 min {qt['within1_rate_min']:.3f}, "
        f"quality exact {qt['quality_exact_rate']:.3f}, within1 {qt['quality_within1_rate']:.3f}, max err {qt['quality_abs_err_max']}"
    )
    print(
        f"double-jpeg: threshold {dj['threshold']}, FPR {dj['fpr']:.3f}, TPR {dj['tpr']:.3f}, AUC {dj['auc']:.3f}, "
        f"single max {dj['single_score_max']:.2f}"
    )
    print(
        f"artifacts: blockiness jpeg {ar['blockiness_jpeg_mean']:.3f} vs raw {ar['blockiness_raw_mean']:.3f}, "
        f"grid accuracy aligned {ar['grid_aligned_accuracy']:.2f}, crops {ar['grid_crop_accuracy']:.2f}"
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
