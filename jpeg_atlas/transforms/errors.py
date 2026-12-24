"""Errors raised by the transform engine."""

from __future__ import annotations

from ..core.errors import JPEGError


class TransformError(JPEGError):
    """Raised when a lossless transform is not applicable to a given frame."""
