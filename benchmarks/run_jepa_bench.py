"""JEPA sandbox benchmark: the collapse experiment across variants and seeds.

Run directly to write ``benchmarks/results/jepa.json``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from benchmarks.common import RESULTS_DIR, environment, write_json
else:
    from .common import RESULTS_DIR, environment, write_json

from jpeg_atlas.jepa import run_experiment

FINAL_KEYS = (
    "effective_rank",
    "feature_std",
    "probe_accuracy",
    "probe_context_accuracy",
    "probe_prediction_accuracy",
    "prediction_loss",
)


def run(n_seeds: int = 5, n_samples: int = 2048, steps: int = 300) -> dict:
    res = run_experiment(n_seeds=n_seeds, n_samples=n_samples, steps=steps)
    variants = {}
    for name, block in res["variants"].items():
        variants[name] = {
            "summary": block["summary"],
            "per_seed_final": [
                {k: float(seed["final"][k]) for k in FINAL_KEYS} for seed in block["seeds"]
            ],
            "example_history": block["seeds"][0]["history"],
        }
    return {
        "benchmark": "jepa",
        "environment": environment(),
        "seeds": n_seeds,
        "n_samples": n_samples,
        "steps": steps,
        "classes": res["classes"],
        "variants": variants,
    }


def main() -> int:
    result = run()
    path = write_json(RESULTS_DIR / "jepa.json", result)
    print(f"{'variant':<26}{'eff.rank':>10}{'feat.std':>10}{'pred.loss':>11}{'probe':>8}{'init':>8}")
    for name, block in result["variants"].items():
        s = block["summary"]
        init = s.get("initial_probe_accuracy", {}).get("mean", float("nan"))
        print(
            f"{name:<26}{s['effective_rank']['mean']:>10.2f}{s['feature_std']['mean']:>10.3f}"
            f"{s['prediction_loss']['mean']:>11.4f}{s['probe_accuracy']['mean']:>8.3f}{init:>8.3f}"
        )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
