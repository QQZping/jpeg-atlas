"""Run every benchmark, write JSON results and the Markdown report.

Usage::

    python benchmarks/run_all.py           # full run
    python benchmarks/run_all.py --quick   # reduced grid for a fast smoke test
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from benchmarks import run_codec_bench, run_forensics_bench, run_jepa_bench, run_transform_bench
    from benchmarks.common import REPORTS_DIR, RESULTS_DIR, environment, jsonable, markdown_table, write_json
else:
    from . import run_codec_bench, run_forensics_bench, run_jepa_bench, run_transform_bench
    from .common import REPORTS_DIR, RESULTS_DIR, environment, jsonable, markdown_table, write_json


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def render_report(results: dict) -> str:
    env = results["environment"]
    lines: list[str] = []
    lines.append("# jpeg-atlas benchmark report")
    lines.append("")
    lines.append(f"_Generated {results['generated_at']} by `benchmarks/run_all.py` ({'quick' if results['quick'] else 'full'} run)._")
    lines.append("")
    lines.append("| component | version |")
    lines.append("| --- | --- |")
    for key in ("jpeg_atlas", "python", "numpy", "pillow", "platform"):
        lines.append(f"| {key} | {env.get(key)} |")
    lines.append("")

    # -- codec ------------------------------------------------------------
    codec = results["codec"]
    cs = codec["summary"]
    lines.append("## 1. Baseline codec vs libjpeg (Pillow)")
    lines.append("")
    lines.append(
        f"- Cases: {cs['n_cases']} (two synthetic images x three subsampling modes x ten qualities)."
    )
    lines.append(
        f"- Compressed size ratio (ours / Pillow): mean **{cs['size_ratio']['mean']:.3f}** "
        f"(range {cs['size_ratio']['min']:.3f} .. {cs['size_ratio']['max']:.3f})."
    )
    lines.append(
        f"- PSNR gap (ours - Pillow): mean **{cs['psnr_gap_db']['mean']:+.3f} dB**, "
        f"largest absolute gap {cs['psnr_gap_db']['max_abs']:.3f} dB."
    )
    lines.append(
        f"- Our decode vs Pillow's decode of the same stream: mean |diff| **{cs['ours_vs_pillow_mean']['mean']:.3f}**, "
        f"max |diff| **{cs['ours_vs_pillow_max']['max']:.0f}** (8-bit levels)."
    )
    lines.append(
        f"- Pure-Python/NumPy speed: encode {cs['encode_ms']['mean']:.1f} ms, decode {cs['decode_ms']['mean']:.1f} ms per image on average."
    )
    lines.append("")
    rows = [
        [
            r["image"], r["subsampling"], r["quality"], r["bytes_ours"], r["bytes_pillow"], r["size_ratio"],
            r["psnr_ours"], r["psnr_pillow"], r["ssim_ours"], r["ours_vs_pillow_max"], r["ours_vs_pillow_mean"],
            r["encode_ms"], r["decode_ms"],
        ]
        for r in codec["rows"]
    ]
    lines.append(
        markdown_table(
            ["image", "sub", "q", "bytes ours", "bytes PIL", "size ratio", "PSNR ours", "PSNR PIL", "SSIM ours", "max diff", "mean diff", "enc ms", "dec ms"],
            rows,
        )
    )
    lines.append("")

    # -- transforms ---------------------------------------------------------
    tr = results["transforms"]
    ts = tr["summary"]
    lines.append("## 2. Lossless DCT-domain transforms")
    lines.append("")
    lines.append(f"- Cases: {ts['n_cases']} (2 sampling presets x 2 qualities x 6 transforms).")
    lines.append(f"- Pixel-exact against the equivalent numpy operation in **{ts['n_cases'] if ts['all_exact'] else 'not all'}** cases (`all_exact = {ts['all_exact']}`).")
    lines.append(
        f"- Lossless route: **{ts['lossless_ms_mean']:.1f} ms** mean vs pixel decode+transform+re-encode "
        f"**{ts['pixel_route_ms_mean']:.1f} ms** -> speed-up **{ts['speedup_mean']:.1f}x** (min {ts['speedup_min']:.1f}x)."
    )
    lines.append(
        f"- Output size relative to input: **{ts['size_ratio_mean']:.3f}** lossless "
        f"vs **{ts['pixel_route_size_ratio_mean']:.3f}** for the re-encoding baseline."
    )
    lines.append(
        f"- Generation loss: the lossless route is bit-exact; the decode+transform+re-encode route is also exact in "
        f"**{ts['pixel_route_exact_rate']:.0%}** of cases (4:4:4, where re-encoding reproduces the same quantised blocks) "
        f"and drifts to **{ts['pixel_route_psnr_finite_mean']:.2f} dB** mean PSNR in the rest (worst "
        f"{ts['pixel_route_psnr_min']:.2f} dB, max pixel change {ts['pixel_route_max_diff_max']:.0f} levels)."
    )
    lines.append("")
    lines.append(
        markdown_table(
            ["sub", "q", "op", "exact", "lossless ms", "pixel route ms", "speed-up", "size ratio", "pixel route PSNR (dB)", "pixel route max diff"],
            [[r["subsampling"], r["quality"], r["op"], r["exact"], r["lossless_ms"], r["pixel_route_ms"], r["speedup"], r["size_ratio"], r["pixel_route_psnr"], r["pixel_route_max_diff"]] for r in tr["rows"]],
        )
    )
    lines.append("")

    # -- forensics ----------------------------------------------------------
    fo = results["forensics"]
    qt = fo["qtables"]["summary"]
    dj = fo["double_jpeg"]["summary"]
    ar = fo["artifacts"]["summary"]
    lines.append("## 3. Forensics")
    lines.append("")
    lines.append("### 3.1 Quantisation-table estimation from decoded pixels")
    lines.append("")
    lines.append(f"- Cases: {qt['n_cases']} (3 seeds x 2 subsampling modes x 5 qualities).")
    lines.append(f"- Table positions recovered: mean **{qt['known_mean']:.1f}/64**; exact entries **{qt['exact_rate_mean']:.1%}**; within +-1 at least **{qt['within1_rate_min']:.1%}**.")
    lines.append(f"- Estimated IJG quality: exact in **{qt['quality_exact_rate']:.1%}** of cases, within +-1 in **{qt['quality_within1_rate']:.1%}**, mean |error| {qt['quality_abs_err_mean']:.2f}, max {qt['quality_abs_err_max']}.")
    lines.append("")
    lines.append(
        markdown_table(
            ["sub", "q", "known", "exact rate", "within-1 rate", "quality est mean", "|d quality| mean"],
            [
                [
                    sub,
                    q,
                    _mean([r["known"] for r in fo["qtables"]["rows"] if r["subsampling"] == sub and r["quality"] == q]),
                    _mean([r["exact_rate"] for r in fo["qtables"]["rows"] if r["subsampling"] == sub and r["quality"] == q]),
                    _mean([r["within1_rate"] for r in fo["qtables"]["rows"] if r["subsampling"] == sub and r["quality"] == q]),
                    _mean([r["quality_est"] for r in fo["qtables"]["rows"] if r["subsampling"] == sub and r["quality"] == q]),
                    _mean([r["quality_abs_err"] for r in fo["qtables"]["rows"] if r["subsampling"] == sub and r["quality"] == q]),
                ]
                for sub in sorted({r["subsampling"] for r in fo["qtables"]["rows"]})
                for q in sorted({r["quality"] for r in fo["qtables"]["rows"]})
            ],
        )
    )
    lines.append("")
    lines.append("### 3.2 Double-JPEG lattice-gap indicator")
    lines.append("")
    lines.append(f"- Threshold (calibrated on this bench): **{dj['threshold']:.2f}**; single-compressed images: {dj['n_single']}, coarse-then-fine double-compressed: {dj['n_double']}.")
    lines.append(f"- False-positive rate on singles: **{dj['fpr']:.1%}** (max single score {dj['single_score_max']:.2f}); true-positive rate on doubles: **{dj['tpr']:.1%}**; ROC-AUC **{dj['auc']:.3f}**.")
    lines.append("")
    lines.append("| pair (q1 -> q2) | mean score | flagged |")
    lines.append("| --- | --- | --- |")
    pairs = sorted({(r["q1"], r["q2"]) for r in fo["double_jpeg"]["doubles"]})
    for q1, q2 in pairs:
        sel = [r for r in fo["double_jpeg"]["doubles"] if r["q1"] == q1 and r["q2"] == q2]
        lines.append(f"| {q1} -> {q2} | {_mean([r['score'] for r in sel]):.2f} | {sum(r['flagged'] for r in sel)}/{len(sel)} |")
    lines.append("")
    lines.append("### 3.3 Block grid and blockiness")
    lines.append("")
    lines.append(f"- Blockiness (boundary / interior gradient ratio): JPEG-decoded **{ar['blockiness_jpeg_mean']:.3f}** vs original **{ar['blockiness_raw_mean']:.3f}**.")
    lines.append(f"- Block-grid phase detection: aligned images **{ar['grid_aligned_accuracy']:.0%}**, cropped images **{ar['grid_crop_accuracy']:.0%}** correct.")
    lines.append("")

    # -- jepa ----------------------------------------------------------------
    jp = results["jepa"]
    lines.append("## 4. JEPA-style latent prediction sandbox")
    lines.append("")
    lines.append(
        f"- Setup: {jp['seeds']} seeds x {jp['n_samples']} scenes x {jp['steps']} steps, {jp['classes']} texture classes; "
        "16-dim embeddings; phase-randomised blocks (pixels unpredictable, class predictable)."
    )
    lines.append("")
    lines.append(
        markdown_table(
            ["variant", "effective rank (of 16)", "feature std", "pred MSE", "probe (scene mean)", "probe (context)", "probe (predictor)", "initial probe"],
            [
                [
                    name,
                    f"{b['summary']['effective_rank']['mean']:.2f} +- {b['summary']['effective_rank']['std']:.2f}",
                    f"{b['summary']['feature_std']['mean']:.3f} +- {b['summary']['feature_std']['std']:.3f}",
                    b["summary"]["prediction_loss"]["mean"],
                    f"{b['summary']['probe_accuracy']['mean']:.3f} +- {b['summary']['probe_accuracy']['std']:.3f}",
                    b["summary"]["probe_context_accuracy"]["mean"],
                    b["summary"]["probe_prediction_accuracy"]["mean"],
                    b["summary"].get("initial_probe_accuracy", {}).get("mean", float("nan")),
                ]
                for name, b in jp["variants"].items()
            ],
        )
    )
    lines.append("")
    lines.append(
        "Reading: without anti-collapse terms the online embeddings contract (low feature std, rank well below 16), "
        "which is the geometric side of representation collapse. VICReg-style variance/covariance terms restore full rank "
        "and std, at the price of a higher latent prediction MSE (the MSE can no longer be lowered by shrinking embeddings). "
        "Linear probe accuracy, however, barely moves and stays far below the 100% a supervised model reaches — "
        "no collapse is not the same as useful representations, which is exactly the caveat raised in the December 2026 public debate."
    )
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append("- `benchmarks/results/*.json` — raw numbers behind every table")
    lines.append("- `reports/dashboard.html` — single-file interactive lab (when built)")
    lines.append("- `reports/report.md` — this file")
    lines.append("")
    return "\n".join(lines)


def _mean(values) -> float:
    import numpy as np

    return float(np.mean(values)) if len(values) else float("nan")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def run_all(quick: bool = False) -> dict:
    if quick:
        codec = run_codec_bench.run(qualities=(20, 50, 80, 95), subsamplings=("444", "420"))
        transforms = run_transform_bench.run()
        forensics = run_forensics_bench.run(seeds=(0,))
        jepa = run_jepa_bench.run(n_seeds=2, n_samples=768, steps=120)
    else:
        codec = run_codec_bench.run()
        transforms = run_transform_bench.run()
        forensics = run_forensics_bench.run()
        jepa = run_jepa_bench.run()
    results = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "quick": quick,
        "environment": environment(),
        "codec": codec,
        "transforms": transforms,
        "forensics": forensics,
        "jepa": jepa,
    }
    return jsonable(results)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="run all jpeg-atlas benchmarks")
    parser.add_argument("--quick", action="store_true", help="reduced grid for a fast smoke run")
    args = parser.parse_args(argv)
    t0 = time.time()
    results = run_all(quick=args.quick)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    write_json(RESULTS_DIR / "codec.json", results["codec"])
    write_json(RESULTS_DIR / "transforms.json", results["transforms"])
    write_json(RESULTS_DIR / "forensics.json", results["forensics"])
    write_json(RESULTS_DIR / "jepa.json", results["jepa"])
    write_json(RESULTS_DIR / "all.json", results)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report = render_report(results)
    (REPORTS_DIR / "report.md").write_text(report, encoding="utf-8")
    print(f"wrote {RESULTS_DIR}/*.json and {REPORTS_DIR / 'report.md'} in {time.time() - t0:.1f}s")
    try:
        from jpeg_atlas.lab import build_dashboard
    except Exception as exc:  # dashboard arrives in a later release; report still works
        print(f"(dashboard not built: {exc})")
        return 0
    html = build_dashboard(results)
    (REPORTS_DIR / "dashboard.html").write_text(html, encoding="utf-8")
    print(f"wrote {REPORTS_DIR / 'dashboard.html'} ({len(html) / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
