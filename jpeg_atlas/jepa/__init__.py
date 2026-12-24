"""JEPA-style latent prediction sandbox on JPEG DCT blocks.

Naming note: JEPA (Joint Embedding Predictive Architecture, LeCun 2022) is
unrelated to JPEG (Joint Photographic Experts Group).  This package exists
because the two acronyms are confused often enough that a JPEG workbench is a
useful place to make the difference concrete: the encoder here operates on
8x8 JPEG DCT blocks, masks one block, and predicts its *embedding* rather
than its pixels.
"""

from .data import blocks_to_dct_features, make_scene_dataset, make_scenes, scene_statistics
from .experiment import VARIANTS, run_experiment, summarize, variant_config
from .model import (
    JEPAConfig,
    effective_rank,
    embed_blocks,
    evaluate_embeddings,
    evaluate_model,
    linear_probe,
    train_jepa,
)

__all__ = [
    "JEPAConfig",
    "train_jepa",
    "embed_blocks",
    "effective_rank",
    "linear_probe",
    "evaluate_embeddings",
    "evaluate_model",
    "make_scenes",
    "make_scene_dataset",
    "blocks_to_dct_features",
    "scene_statistics",
    "run_experiment",
    "summarize",
    "variant_config",
    "VARIANTS",
]
