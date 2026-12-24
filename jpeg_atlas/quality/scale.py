"""Quality-scale helpers: IJG scale factors, table inspection, rate measures.

These build on the codec's own tables so that "what quality was this file
saved at?" can be answered from a decoded image, from quantisation tables, or
from a parsed :class:`~jpeg_atlas.core.container.JpegFile`.
"""

from __future__ import annotations

import numpy as np

from ..core.container import JpegFile
from ..core.encoder import quality_from_tables as _quality_from_tables
from ..core.encoder import quality_scale, scale_quant_table
from ..core.tables import STD_LUMA_QUANT

__all__ = [
    "quality_scale",
    "scale_quant_table",
    "quality_from_tables",
    "estimate_quality_from_jpeg",
    "bits_per_pixel",
    "compression_ratio",
    "table_entropy",
    "table_energy",
    "table_is_standard",
]


def quality_from_tables(luma_table, base=STD_LUMA_QUANT) -> tuple[int, float]:
    """Nearest IJG quality for a luma quantisation table and its table error."""
    return _quality_from_tables(np.asarray(luma_table), base)


def estimate_quality_from_jpeg(jf: JpegFile) -> dict:
    """Estimate the IJG quality of a parsed JPEG from its luma table."""
    comp = jf.frame.components[0]
    table = jf.quant_tables.get(comp.tq)
    if table is None:
        return {"quality": None, "table_error": None, "exact": False, "note": "luma table missing"}
    quality, error = quality_from_tables(table)
    return {
        "quality": quality,
        "table_error": round(float(error), 4),
        "exact": bool(error == 0.0),
        "asymmetric": bool(not np.array_equal(table, table.T)),
        "std_match": bool(np.array_equal(table, scale_quant_table(STD_LUMA_QUANT, quality))),
    }


def bits_per_pixel(num_bytes: int, width: int, height: int) -> float:
    """Compressed size in bits per pixel."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    return float(8.0 * num_bytes / (width * height))


def compression_ratio(num_bytes: int, width: int, height: int, channels: int = 3, bytes_per_sample: int = 1) -> dict:
    """Compression ratio and bits-per-pixel against an uncompressed baseline."""
    raw = width * height * channels * bytes_per_sample
    return {
        "raw_bytes": raw,
        "compressed_bytes": int(num_bytes),
        "ratio": float(raw / num_bytes) if num_bytes else float("inf"),
        "bpp": bits_per_pixel(num_bytes, width, height),
    }


def table_entropy(table) -> float:
    """Shannon entropy (bits) of a quantisation table's value distribution."""
    values = np.asarray(table, dtype=np.int64).ravel()
    _, counts = np.unique(values, return_counts=True)
    p = counts / counts.sum()
    return float(-(p * np.log2(p)).sum())


def table_energy(table) -> float:
    """Sum of all quantisation steps (a proxy for the quantisation budget)."""
    return float(np.asarray(table, dtype=np.float64).sum())


def table_is_standard(table, base=STD_LUMA_QUANT, tolerance: float = 0.0) -> bool:
    """Whether ``table`` lies on the IJG quality grid derived from ``base``."""
    _, error = quality_from_tables(table, base)
    return bool(error <= tolerance)

