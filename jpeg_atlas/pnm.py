"""Tiny image I/O helpers: PNM (P5/P6) natively, Pillow optionally.

The library itself never needs an image library to read or write JPEG; this
module only exists so the CLI can exchange pixels with the rest of the world.
PNM is supported with the standard library alone, which keeps
``jpeg-atlas decode/encode`` dependency-free.  PNG/BMP/JPEG input/output uses
Pillow when it is installed.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

_PNM_EXT = {".ppm", ".pgm", ".pnm"}


def _read_pnm_header(data: bytes) -> tuple[bytes, int, int, int, int]:
    """Parse a P5/P6 header; returns ``(magic, width, height, maxval, header_len)``."""
    pos = 0
    tokens: list[bytes] = []
    while len(tokens) < 4:
        while pos < len(data) and data[pos : pos + 1].isspace():
            pos += 1
        if pos < len(data) and data[pos : pos + 1] == b"#":
            while pos < len(data) and data[pos : pos + 1] != b"\n":
                pos += 1
            continue
        start = pos
        while pos < len(data) and not data[pos : pos + 1].isspace():
            pos += 1
        tokens.append(data[start:pos])
    if tokens[0] not in (b"P5", b"P6"):
        raise ValueError(f"unsupported PNM magic {tokens[0]!r} (only P5/P6 8-bit)")
    # exactly one whitespace byte separates the header from the raster
    pos += 1
    return tokens[0], int(tokens[1]), int(tokens[2]), int(tokens[3]), pos


def read_pnm(data: bytes) -> np.ndarray:
    magic, width, height, maxval, start = _read_pnm_header(data)
    if maxval != 255:
        raise ValueError("only 8-bit PNM (maxval 255) is supported")
    channels = 1 if magic == b"P5" else 3
    expected = width * height * channels
    raster = data[start : start + expected]
    if len(raster) != expected:
        raise ValueError(f"truncated PNM raster: expected {expected} bytes, got {len(raster)}")
    arr = np.frombuffer(raster, dtype=np.uint8)
    if channels == 1:
        return arr.reshape(height, width).copy()
    return arr.reshape(height, width, 3).copy()


def write_pnm(path: str | Path, image: np.ndarray) -> None:
    arr = np.asarray(image)
    if arr.dtype != np.uint8:
        raise ValueError("PNM writer expects uint8 pixels")
    path = Path(path)
    if arr.ndim == 2:
        header = f"P5\n{arr.shape[1]} {arr.shape[0]}\n255\n".encode("ascii")
        payload = arr.tobytes()
    elif arr.ndim == 3 and arr.shape[2] == 3:
        header = f"P6\n{arr.shape[1]} {arr.shape[0]}\n255\n".encode("ascii")
        payload = arr.tobytes()
    else:
        raise ValueError(f"unsupported image shape {arr.shape}")
    path.write_bytes(header + payload)


def load_image(path: str | Path) -> np.ndarray:
    """Load an 8-bit image from PNM (native) or via Pillow for other formats."""
    path = Path(path)
    data = path.read_bytes()
    if path.suffix.lower() in _PNM_EXT or data[:2] in (b"P5", b"P6"):
        return read_pnm(data)
    try:
        from PIL import Image
    except Exception as exc:  # pragma: no cover - depends on environment
        raise RuntimeError(f"reading {path.suffix} files requires Pillow; convert to .ppm first") from exc
    img = Image.open(path)
    img.load()
    if img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    return np.asarray(img)


def save_image(path: str | Path, image: np.ndarray) -> None:
    """Save pixels: PNM natively, PNG/BMP/JPEG through Pillow when available."""
    path = Path(path)
    if path.suffix.lower() in _PNM_EXT:
        write_pnm(path, image)
        return
    try:
        from PIL import Image
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"writing {path.suffix} files requires Pillow; use .ppm/.pgm instead") from exc
    Image.fromarray(np.asarray(image)).save(path)
