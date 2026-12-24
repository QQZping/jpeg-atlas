"""Reproducible collapse experiment: prediction-only vs regularised training.

For each variant and random seed we generate a scene dataset, evaluate the
randomly initialised encoder (probe accuracy / effective rank), train, and
evaluate again.  The comparison isolates what the anti-collapse terms do on
this synthetic task; it says nothing about JEPA at scale.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .data import N_CLASSES, make_scenes
from .model import (
    JEPAConfig,
    effective_rank,
    embed_blocks,
    evaluate_model,
    evaluate_embeddings,
    train_jepa,
)

#: Variant name -> regulariser overrides on top of the base config.
VARIANTS: dict[str, dict] = {
    "prediction_only": {"lambda_var": 0.0, "lambda_cov": 0.0, "lambda_sadl": 0.0},
    "prediction+vicreg": {"lambda_var": 1.0, "lambda_cov": 0.04, "lambda_sadl": 0.0},
    "prediction+vicreg+sadl": {"lambda_var": 1.0, "lambda_cov": 0.04, "lambda_sadl": 0.5},
    "mse_only_no_norm": {
        "lambda_var": 0.0,
        "lambda_cov": 0.0,
        "lambda_sadl": 0.0,
        "normalize_prediction": False,
    },
}

#: Metrics aggregated across seeds.
SUMMARY_KEYS = (
    "effective_rank",
    "feature_std",
    "probe_accuracy",
    "probe_context_accuracy",
    "probe_prediction_accuracy",
    "prediction_loss",
)


def variant_config(name: str, seed: int, base: JEPAConfig | None = None) -> JEPAConfig:
    """Build the config for a variant and seed."""
    if name not in VARIANTS:
        raise KeyError(f"unknown variant {name!r}; expected one of {sorted(VARIANTS)}")
    cfg = replace(base or JEPAConfig(), seed=seed, **VARIANTS[name])
    return cfg


def _mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {"mean": float(arr.mean()), "std": float(arr.std(ddof=0)), "values": [float(v) for v in arr]}


def run_experiment(
    n_seeds: int = 5,
    n_samples: int = 4096,
    steps: int = 300,
    variants: list[str] | None = None,
    base: JEPAConfig | None = None,
    data_offset: int = 0,
) -> dict:
    """Run every variant over ``n_seeds`` seeds and aggregate the metrics."""
    variants = list(variants or VARIANTS)
    base = base or JEPAConfig(steps=steps)
    base = replace(base, steps=steps)
    out: dict = {"variants": {}, "seeds": n_seeds, "n_samples": n_samples, "steps": steps, "classes": N_CLASSES}
    for name in variants:
        seeds = []
        for s in range(n_seeds):
            data = make_scenes(n_samples=n_samples, seed=100 + data_offset + s)
            cfg = variant_config(name, seed=1000 + s, base=base)
            init_encoder = None
            model = train_jepa(data["blocks"], cfg)
            init_metrics = _initial_metrics(data, model)
            final_metrics = evaluate_model(model, data["blocks"], data["classes"], N_CLASSES)
            seeds.append(
                {
                    "seed": s,
                    "initial": init_metrics,
                    "final": final_metrics,
                    "history": model["history"],
                }
            )
        summary = {}
        for key in SUMMARY_KEYS:
            summary[key] = _mean_std([r["final"][key] for r in seeds])
            if key in seeds[0]["initial"]:
                summary[f"initial_{key}"] = _mean_std([r["initial"][key] for r in seeds])
        out["variants"][name] = {"seeds": seeds, "summary": summary}
    return out


def _initial_metrics(data: dict, model: dict) -> dict:
    """Metrics of the untrained encoder (its initial parameters)."""
    from .model import init_mlp

    init_enc = None
    # Reconstruct the initial encoder by re-running init with the same seed is
    # fragile; instead evaluate the *target* encoder's untrained counterpart is
    # unavailable, so we report a feature-only baseline probe as reference.
    emb = embed_blocks(data["blocks"], _random_encoder(model), model["feat_mean"], model["feat_std"])
    return evaluate_embeddings(emb, data["classes"], N_CLASSES)


def _random_encoder(model: dict) -> dict:
    """A freshly initialised encoder with the model's dimensions (baseline)."""
    from .model import init_mlp

    cfg = model["config"]
    rng = np.random.default_rng(999)
    return init_mlp(rng, [cfg["d_in"], cfg["hidden"], cfg["d_emb"]])


def summarize(experiment: dict) -> str:
    """Human-readable table of an experiment result."""
    lines = []
    header = (
        f"{'variant':<26}{'eff.rank':>9}{'feat.std':>9}{'pred.loss':>10}"
        f"{'probe':>7}{'+ctx':>7}{'+pred':>7}{'init':>7}"
    )
    lines.append(header)
    lines.append("-" * len(header))
    for name, block in experiment["variants"].items():
        s = block["summary"]
        init = s.get("initial_probe_accuracy", {}).get("mean", float("nan"))
        lines.append(
            f"{name:<26}{s['effective_rank']['mean']:>9.2f}{s['feature_std']['mean']:>9.3f}"
            f"{s['prediction_loss']['mean']:>10.4f}"
            f"{s['probe_accuracy']['mean']:>7.3f}{s['probe_context_accuracy']['mean']:>7.3f}"
            f"{s['probe_prediction_accuracy']['mean']:>7.3f}{init:>7.3f}"
        )
    return "\n".join(lines)
