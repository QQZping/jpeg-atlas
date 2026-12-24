"""Double-JPEG diagnostics.

A JPEG that was compressed twice — first at quality ``q1`` and later saved
again at a higher quality ``q2`` (a common edit-and-resave trace) — carries
its history in the *lattice* of its DCT coefficients.  With the last
quantisation table ``Q2`` estimated from the pixels, normalised coefficients
``c = round(x / Q2)`` are integers for any JPEG; after a coarse-then-fine
double compression they cluster on a coarser sub-lattice with spacing
``r = Q1 / Q2 > 1``, leaving periodic gaps in the integer histogram.

Two complementary indicators are reported:

``comb_analysis``
    For the first few zigzag frequencies, the *enrichment* of normalised
    integers near multiples of a trial period ``p``:

        E(p) = observed_fraction(dist(c, pZ) <= w) / (2w / p) - 1

    A smooth integer histogram has ``E ~ 0``; a comb with period ``p`` has
    ``E >> 1``.  The maximum over periods 1.5..14 and the first four AC
    positions is the score.  Threshold ``DEFAULT_COMB_THRESHOLD`` was
    calibrated on the synthetic benchmark (singles stay below ~1.5).

``benford_stats``
    First-significant-digit statistics of |AC coefficients| against
    Benford's law.  Reported as a soft diagnostic: it is not a classifier
    (quantisation itself distorts the digit law at low quality).

Both are *indicators*, not proof: re-saving at the same quality is
idempotent and leaves no trace, and very high ``q2`` with small images
leaves too little data, so detection is deliberately reported with its
supporting sample counts.
"""

from __future__ import annotations

import numpy as np

from ..core.tables import ZIGZAG
from .qtables import dct_coefficients, estimate_quant_table

DEFAULT_COMB_THRESHOLD = 2.2
DEFAULT_POSITIONS = (1, 2, 3, 4)
DEFAULT_PERIOD_RANGE = (1.5, 14.0)
DEFAULT_PERIOD_STEP = 0.02
DEFAULT_SPREAD = 0.22
DEFAULT_MAX_NORM = 64

#: Benford first-digit probabilities for digits 1..9.
BENFORD = np.log10(1.0 + 1.0 / np.arange(1, 10))


def benford_stats(coeffs: np.ndarray, positions=DEFAULT_POSITIONS) -> dict:
    """First-significant-digit histogram and distance from Benford's law."""
    magnitudes = []
    for k in positions:
        r, c = divmod(int(ZIGZAG[k]), 8)
        x = np.abs(coeffs[..., r, c].ravel())
        x = x[x >= 1.0]
        if x.size:
            magnitudes.append(x)
    if not magnitudes:
        return {"n": 0, "histogram": [0.0] * 9, "tvd": float("nan"), "chi2": float("nan")}
    x = np.concatenate(magnitudes)
    first = np.floor(x / 10.0 ** np.floor(np.log10(x))).astype(np.int64)
    counts = np.bincount(first, minlength=10)[1:10]
    hist = counts / counts.sum()
    tvd = float(0.5 * np.sum(np.abs(hist - BENFORD)))
    expected = BENFORD * counts.sum()
    chi2 = float(np.sum((counts - expected) ** 2 / expected))
    return {
        "n": int(counts.sum()),
        "histogram": [round(float(v), 8) for v in hist],
        "tvd": tvd,
        "chi2": chi2,
    }


def _position_enrichment(
    coeffs: np.ndarray,
    q_table: np.ndarray,
    zigzag_index: int,
    periods: np.ndarray,
    spread: float,
    max_norm: int,
    min_values: int,
) -> dict:
    r, c = divmod(int(ZIGZAG[zigzag_index]), 8)
    q = int(q_table[r, c])
    if q <= 0:
        return {"position": zigzag_index, "enrichment": 0.0, "period": None, "n": 0}
    x = coeffs[..., r, c].ravel() / float(q)
    x = x[np.abs(x) >= 0.75]
    ci = np.rint(x)
    ci = ci[np.abs(x - ci) < 0.3]
    ci = ci[(ci != 0) & (np.abs(ci) <= max_norm)]
    n = int(ci.size)
    if n < min_values:
        return {"position": zigzag_index, "enrichment": 0.0, "period": None, "n": n}
    best, best_p = 0.0, None
    for p in periods:
        phase = np.mod(ci, p)
        dist = np.minimum(phase, p - phase)
        observed = float(np.mean(dist < spread))
        expected = 2.0 * spread / p
        enrichment = observed / expected - 1.0
        if enrichment > best:
            best, best_p = float(enrichment), float(round(float(p), 2))
    return {"position": zigzag_index, "enrichment": best, "period": best_p, "n": n}


def comb_analysis(
    coeffs: np.ndarray,
    q_table: np.ndarray,
    positions=DEFAULT_POSITIONS,
    period_range=DEFAULT_PERIOD_RANGE,
    step: float = DEFAULT_PERIOD_STEP,
    spread: float = DEFAULT_SPREAD,
    max_norm: int = DEFAULT_MAX_NORM,
    min_values: int = 150,
) -> dict:
    """Periodic-gap analysis of normalised coefficients (see module docstring)."""
    lo, hi = period_range
    periods = np.arange(lo, hi + step / 2.0, step)
    per_position = [
        _position_enrichment(coeffs, q_table, k, periods, spread, max_norm, min_values) for k in positions
    ]
    best = max(per_position, key=lambda d: d["enrichment"])
    return {
        "max_enrichment": float(best["enrichment"]),
        "best_period": best["period"],
        "best_position": int(best["position"]),
        "per_position": per_position,
    }


def double_jpeg_report(pixels, threshold: float = DEFAULT_COMB_THRESHOLD) -> dict:
    """Run the double-compression diagnostics on a decoded image."""
    coeffs = dct_coefficients(pixels)
    q_table = estimate_quant_table(pixels)
    comb = comb_analysis(coeffs, q_table)
    benford = benford_stats(coeffs)
    flagged = bool(comb["max_enrichment"] >= threshold)
    return {
        "score": float(comb["max_enrichment"]),
        "threshold": float(threshold),
        "flagged": flagged,
        "best_period": comb["best_period"],
        "best_position": comb["best_position"],
        "comb": comb,
        "benford": benford,
        "known_positions": int((q_table > 0).sum()),
        "verdict": "periodic lattice gaps consistent with coarse-then-fine recompression"
        if flagged
        else "no periodic gap detected at the calibrated threshold",
    }


def detect_double_jpeg(pixels, threshold: float = DEFAULT_COMB_THRESHOLD) -> bool:
    """Boolean convenience wrapper around :func:`double_jpeg_report`."""
    return double_jpeg_report(pixels, threshold=threshold)["flagged"]
