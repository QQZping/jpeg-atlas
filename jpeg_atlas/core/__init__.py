"""Core building blocks of the JPEG baseline (ITU-T T.81 / ISO 10918-1).

Modules
-------
errors     -- exception hierarchy
tables     -- zigzag order, standard quantization and Huffman tables (Annex K)
dct        -- orthonormal 8x8 DCT-II / IDCT-III and coefficient quantisation
bitstream  -- MSB-first bit reader/writer with 0xFF byte stuffing
huffman    -- canonical Huffman code construction, encoding and decoding
markers    -- marker constants and segment splitting
entropy    -- block-level entropy coder shared by the pixel and coefficient paths
encoder    -- RGB/grey -> baseline JPEG bytes
decoder    -- JPEG bytes -> coefficients and -> RGB pixels
container  -- JpegFile: parsed structure, segment handling, coefficient access
"""

from .errors import JPEGDecodeError, JPEGFormatError, JPEGError

__all__ = ["JPEGError", "JPEGFormatError", "JPEGDecodeError"]
