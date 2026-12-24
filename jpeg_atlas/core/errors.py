"""Exception hierarchy for :mod:`jpeg_atlas`.

``JPEGFormatError``   -- the byte stream violates the syntax of ITU-T T.81.
``JPEGDecodeError``   -- the stream is syntactically plausible but cannot be
                         entropy-decoded (bad Huffman code, truncated scan, ...).
"""


class JPEGError(Exception):
    """Base class for every error raised by jpeg_atlas."""


class JPEGFormatError(JPEGError):
    """Raised when a JPEG stream is structurally invalid or unsupported."""


class JPEGDecodeError(JPEGError):
    """Raised when entropy decoding fails (malformed or truncated scan data)."""
