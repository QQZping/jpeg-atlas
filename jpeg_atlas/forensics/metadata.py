"""EXIF / JFIF / ICC metadata inspection and stripping.

The TIFF/EXIF reader is written from the EXIF 2.3 specification: it handles
both byte orders (``II`` little endian, ``MM`` big endian), IFD0, the Exif
sub-IFD, IFD1 (thumbnail), GPS directory presence, and the standard value
types (BYTE, ASCII, SHORT, LONG, RATIONAL, UNDEFINED, SLONG, SRATIONAL).
"""

from __future__ import annotations

import struct

from ..core import markers as M
from ..core.decoder import parse as parse_jpeg

#: TIFF type id -> (size in bytes, struct format character)
_TIFF_TYPES = {
    1: (1, "B"),   # BYTE
    2: (1, "B"),   # ASCII
    3: (2, "H"),   # SHORT
    4: (4, "I"),   # LONG
    5: (8, "II"),  # RATIONAL
    6: (1, "b"),   # SBYTE
    7: (1, "B"),   # UNDEFINED
    8: (2, "h"),   # SSHORT
    9: (4, "i"),   # SLONG
    10: (8, "ii"), # SRATIONAL
    11: (4, "f"),  # FLOAT
    12: (8, "d"),  # DOUBLE
}

#: Human-readable names for the tags this module reports.
TAG_NAMES = {
    0x0100: "ImageWidth",
    0x0101: "ImageLength",
    0x0102: "BitsPerSample",
    0x0103: "Compression",
    0x0106: "PhotometricInterpretation",
    0x010E: "ImageDescription",
    0x010F: "Make",
    0x0110: "Model",
    0x0112: "Orientation",
    0x011A: "XResolution",
    0x011B: "YResolution",
    0x0128: "ResolutionUnit",
    0x0131: "Software",
    0x0132: "DateTime",
    0x011C: "PlanarConfiguration",
    0x0213: "YCbCrPositioning",
    0x0201: "ThumbnailOffset",
    0x0202: "ThumbnailLength",
    0x8298: "Copyright",
    0x829A: "ExposureTime",
    0x829D: "FNumber",
    0x8769: "ExifIFD",
    0x8822: "ExposureProgram",
    0x8827: "ISOSpeedRatings",
    0x9000: "ExifVersion",
    0x9003: "DateTimeOriginal",
    0x9004: "DateTimeDigitized",
    0x9209: "Flash",
    0x920A: "FocalLength",
    0x9286: "UserComment",
    0xA000: "FlashpixVersion",
    0xA001: "ColorSpace",
    0xA002: "PixelXDimension",
    0xA003: "PixelYDimension",
    0x8825: "GPSIFD",
}

#: Orientation code -> short description.
ORIENTATION_NAMES = {
    1: "top-left",
    2: "top-right (mirrored)",
    3: "bottom-right",
    4: "bottom-left (mirrored)",
    5: "left-top (mirrored)",
    6: "right-top",
    7: "right-bottom (mirrored)",
    8: "left-bottom",
}


class ExifError(ValueError):
    """Raised when an APP1 payload is not a readable EXIF/TIFF structure."""


def _read_ifd(tiff: bytes, offset: int, endian: str, depth: int = 0) -> tuple[dict, int]:
    """Read one IFD; returns ``({tag: value}, next_ifd_offset)``."""
    if offset + 2 > len(tiff):
        raise ExifError("IFD offset outside APP1 segment")
    (count,) = struct.unpack_from(endian + "H", tiff, offset)
    entries: dict[int, object] = {}
    pos = offset + 2
    for _ in range(count):
        if pos + 12 > len(tiff):
            raise ExifError("truncated IFD entry")
        tag, typ, n = struct.unpack_from(endian + "HHI", tiff, pos)
        value_field = tiff[pos + 8 : pos + 12]
        pos += 12
        if typ not in _TIFF_TYPES:
            entries[tag] = value_field
            continue
        size, fmt = _TIFF_TYPES[typ]
        total = size * n
        if total <= 4:
            raw = value_field[:total]
        else:
            (data_off,) = struct.unpack(endian + "I", value_field)
            if data_off + total > len(tiff):
                entries[tag] = value_field
                continue
            raw = tiff[data_off : data_off + total]
        if typ == 2:  # ASCII
            entries[tag] = raw.split(b"\x00", 1)[0].decode("latin-1", "replace")
        elif typ in (5, 10):  # RATIONAL / SRATIONAL
            nums = struct.unpack(endian + fmt * n, raw)
            vals = []
            for i in range(n):
                num, den = nums[2 * i], nums[2 * i + 1]
                vals.append(float(num) / den if den else 0.0)
            entries[tag] = vals[0] if n == 1 else tuple(vals)
        elif typ in (1, 7):
            entries[tag] = raw
        else:
            vals = struct.unpack(endian + fmt * n, raw)
            entries[tag] = vals[0] if n == 1 else tuple(vals)
    if pos + 4 > len(tiff):
        raise ExifError("truncated IFD link")
    (next_off,) = struct.unpack_from(endian + "I", tiff, pos)
    return entries, next_off


def _tiff_from(data: bytes) -> bytes:
    """Extract the TIFF block from JPEG bytes, an APP1 payload or a raw TIFF."""
    if data[:2] == b"\xff\xd8":
        for code, payload, _ in M.iter_segments(data):
            if code == M.APP1 and payload.startswith(b"Exif\x00\x00"):
                return payload[6:]
        raise ExifError("no EXIF APP1 segment found")
    if data[:6] == b"Exif\x00\x00":
        return data[6:]
    if data[:2] in (b"II", b"MM"):
        return data
    raise ExifError("not EXIF, APP1 or TIFF data")


def _names(entries: dict) -> dict:
    out = {}
    for tag, value in entries.items():
        name = TAG_NAMES.get(tag, f"0x{tag:04X}")
        out[name] = value
    return out


def parse_exif(data: bytes) -> dict:
    """Parse EXIF metadata from JPEG bytes, an APP1 payload or a TIFF block.

    Returns a dict with ``fields`` (IFD0), ``exif`` (Exif sub-IFD), ``gps``
    presence, thumbnail location/bytes and ``orientation`` description.
    """
    tiff = _tiff_from(data)
    if len(tiff) < 8:
        raise ExifError("TIFF header too short")
    if tiff[:2] == b"II":
        endian = "<"
        byte_order = "little"
    elif tiff[:2] == b"MM":
        endian = ">"
        byte_order = "big"
    else:
        raise ExifError("invalid TIFF byte-order marker")
    (magic,) = struct.unpack_from(endian + "H", tiff, 2)
    if magic != 42:
        raise ExifError(f"invalid TIFF magic {magic}")
    (ifd0_off,) = struct.unpack_from(endian + "I", tiff, 4)
    ifd0, next_off = _read_ifd(tiff, ifd0_off, endian)
    fields = _names(ifd0)

    exif_fields: dict = {}
    exif_off = ifd0.get(0x8769)
    if isinstance(exif_off, int) and exif_off:
        sub, _ = _read_ifd(tiff, exif_off, endian)
        exif_fields = _names(sub)

    gps_present = False
    gps_off = ifd0.get(0x8825)
    if isinstance(gps_off, int) and gps_off:
        gps_present = True

    thumb_offset = thumb_length = None
    if next_off:
        ifd1, _ = _read_ifd(tiff, next_off, endian)
        off = ifd1.get(0x0201)
        length = ifd1.get(0x0202)
        if isinstance(off, int) and isinstance(length, int) and off > 0 and length > 0:
            thumb_offset, thumb_length = off, length

    orientation = ifd0.get(0x0112)
    return {
        "present": True,
        "byte_order": byte_order,
        "fields": fields,
        "exif": exif_fields,
        "gps_present": gps_present,
        "orientation": orientation if isinstance(orientation, int) else None,
        "orientation_name": ORIENTATION_NAMES.get(orientation) if isinstance(orientation, int) else None,
        "thumbnail_offset": thumb_offset,
        "thumbnail_length": thumb_length,
        "tag_count": len(ifd0),
    }


def exif_thumbnail(data: bytes) -> bytes | None:
    """Return the embedded EXIF thumbnail bytes (JPEG) or ``None``."""
    tiff = _tiff_from(data)
    info = parse_exif(data)
    off, length = info.get("thumbnail_offset"), info.get("thumbnail_length")
    if not off or not length:
        return None
    if off + length > len(tiff):
        return None
    blob = tiff[off : off + length]
    if blob[:2] != b"\xff\xd8":
        return None
    return blob


def _icc_description(payload: bytes) -> dict:
    """Minimal ICC_PROFILE header reader (chunk number, JSON-safe summary)."""
    # APP2 ICC_PROFILE payload: b"ICC_PROFILE\0" + seq (1 byte) + count (1 byte) + data
    if len(payload) < 14:
        return {}
    seq, count = payload[12], payload[13]
    return {"sequence": seq, "chunks": count, "bytes": len(payload) - 14}


def metadata_report(data: bytes) -> dict:
    """One-call metadata overview of a JPEG file."""
    jf = parse_jpeg(data)
    exif = None
    try:
        exif = parse_exif(data)
        if exif.get("thumbnail_length"):
            exif["has_thumbnail"] = exif_thumbnail(data) is not None
    except ExifError as exc:
        exif = {"present": False, "error": str(exc)}
    icc = [_icc_description(p) for (m, p) in jf.app_segments if m == M.APP2 and p.startswith(b"ICC_PROFILE\x00")]
    return {
        "jfif": None if jf.jfif is None else {k: v for k, v in jf.jfif.items() if k != "thumbnail_data"},
        "adobe": jf.adobe,
        "exif": exif,
        "icc_chunks": icc,
        "comments": [c.decode("utf-8", "replace") for c in jf.comments],
        "app_markers": [M.marker_name(m) for m, _ in jf.app_segments],
        "has_exif": exif.get("present", False),
        "has_icc": bool(icc),
    }


def strip_metadata(data: bytes, keep_exif: bool = False, keep_icc: bool = False) -> bytes:
    """Return the JPEG re-serialised without comments and (most) APP segments.

    ``keep_exif`` keeps APP1 Exif segments, ``keep_icc`` keeps APP2
    ICC_PROFILE segments.  Coefficients are untouched: the image data is
    bit-identical, only metadata segments disappear.
    """
    jf = parse_jpeg(data)
    kept: list[tuple[int, bytes]] = []
    for marker, payload in jf.app_segments:
        if marker == M.APP1 and payload.startswith(b"Exif\x00\x00") and keep_exif:
            kept.append((marker, payload))
        elif marker == M.APP2 and payload.startswith(b"ICC_PROFILE\x00") and keep_icc:
            kept.append((marker, payload))
        elif marker == M.APP14 and payload.startswith(b"Adobe"):
            # APP14 carries the colour-transform flag for YCCK/CMYK files;
            # keep it so the pixel interpretation does not change.
            kept.append((marker, payload))
    jf.app_segments = kept
    jf.comments = []
    return jf.to_bytes(keep_metadata=True, write_jfif=True)
