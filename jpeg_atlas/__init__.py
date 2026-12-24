"""jpeg-atlas -- a from-scratch JPEG workbench.

The package is organised in five layers:

``jpeg_atlas.core``         baseline codec: DCT, quantisation, Huffman, container
``jpeg_atlas.transforms``   lossless DCT-domain transforms and transcoding
``jpeg_atlas.forensics``    quantisation-table estimation, double JPEG, ELA, EXIF
``jpeg_atlas.quality``      PSNR / SSIM / MS-SSIM and quality-scale utilities
``jpeg_atlas.jepa``         JEPA-style latent prediction sandbox on DCT blocks
"""

from __future__ import annotations

__version__ = "0.3.0"

from .core.decoder import decode, parse, reconstruct  # noqa: E402
from .core.encoder import encode  # noqa: E402

__all__ = ["__version__", "encode", "decode", "parse", "reconstruct"]
