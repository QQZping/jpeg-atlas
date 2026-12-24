"""Marker constants and low-level segment helpers for ITU-T T.81 annex B."""

from __future__ import annotations

from .errors import JPEGFormatError

#: Marker codes (the byte after 0xFF).
SOF0 = 0xC0  # Baseline DCT
SOF1 = 0xC1  # Extended sequential DCT, Huffman
SOF2 = 0xC2  # Progressive DCT, Huffman
SOF3 = 0xC3  # Lossless, Huffman
DHT = 0xC4
SOF5 = 0xC5
SOF6 = 0xC6
SOF7 = 0xC7
JPG = 0xC8
SOF9 = 0xC9
SOF10 = 0xCA
SOF11 = 0xCB
DAC = 0xCC
SOF13 = 0xCD
SOF14 = 0xCE
SOF15 = 0xCF
RST0 = 0xD0
RST1 = 0xD1
RST2 = 0xD2
RST3 = 0xD3
RST4 = 0xD4
RST5 = 0xD5
RST6 = 0xD6
RST7 = 0xD7
SOI = 0xD8
EOI = 0xD9
SOS = 0xDA
DQT = 0xDB
DNL = 0xDC
DRI = 0xDD
DHP = 0xDE
EXP = 0xDF
APP0 = 0xE0
APP1 = 0xE1
APP2 = 0xE2
APP3 = 0xE3
APP4 = 0xE4
APP5 = 0xE5
APP6 = 0xE6
APP7 = 0xE7
APP8 = 0xE8
APP9 = 0xE9
APP10 = 0xEA
APP11 = 0xEB
APP12 = 0xEC
APP13 = 0xED
APP14 = 0xEE
APP15 = 0xEF
COM = 0xFE
TEM = 0x01

#: Markers that carry no length field and therefore stand alone.
STANDALONE_MARKERS = frozenset({SOI, EOI, TEM, *range(RST0, RST7 + 1)})

#: Start-of-frame markers.
SOF_MARKERS = frozenset({SOF0, SOF1, SOF2, SOF3, SOF5, SOF6, SOF7, SOF9, SOF10, SOF11, SOF13, SOF14, SOF15})

_MARKER_NAMES = {
    SOF0: "SOF0", SOF1: "SOF1", SOF2: "SOF2", SOF3: "SOF3", DHT: "DHT", JPG: "JPG",
    DAC: "DAC", RST0: "RST0", RST1: "RST1", RST2: "RST2", RST3: "RST3", RST4: "RST4",
    RST5: "RST5", RST6: "RST6", RST7: "RST7", SOI: "SOI", EOI: "EOI", SOS: "SOS",
    DQT: "DQT", DNL: "DNL", DRI: "DRI", DHP: "DHP", EXP: "EXP", COM: "COM", TEM: "TEM",
    **{APP0 + i: f"APP{i}" for i in range(16)},
    **{SOF5 + i: f"SOF{5 + i}" for i in range(0, 3)},
    **{SOF9 + i: f"SOF{9 + i}" for i in range(0, 7)},
}


def marker_name(marker: int) -> str:
    """Human-readable name for a marker code (without the leading 0xFF)."""
    return _MARKER_NAMES.get(marker, f"0xFF{marker:02X}")


def segment(kind: int, payload: bytes) -> bytes:
    """Build ``0xFF <kind> <length:2> <payload>`` with the length including itself."""
    n = len(payload) + 2
    if n > 0xFFFF:
        raise ValueError("segment payload too large")
    return bytes([0xFF, kind, (n >> 8) & 0xFF, n & 0xFF]) + bytes(payload)


def next_marker(data: bytes, pos: int) -> tuple[int, int]:
    """Locate the next marker at or after ``pos``.

    Returns ``(marker_code, offset)`` where ``offset`` points at the 0xFF byte.
    Raises :class:`JPEGFormatError` if no marker is found.
    """
    n = len(data)
    i = pos
    while i < n:
        if data[i] != 0xFF:
            raise JPEGFormatError(f"expected 0xFF at offset {i}, found 0x{data[i]:02X}")
        j = i + 1
        while j < n and data[j] == 0xFF:
            j += 1
        if j >= n:
            break
        code = data[j]
        if code != 0x00:
            return code, i
        i = j + 1
    raise JPEGFormatError(f"no marker found at offset {pos}")


def iter_segments(data: bytes):
    """Yield ``(marker, payload, offset)`` for every header segment.

    Stops right after yielding the SOS header payload; entropy-coded data
    following SOS is *not* skipped automatically (use :func:`next_marker`).
    Stand-alone markers yield an empty payload.  The offset points at 0xFF.
    """
    n = len(data)
    pos = 0
    while pos < n:
        code, off = next_marker(data, pos)
        pos = off
        if code in STANDALONE_MARKERS:
            yield code, b"", off
            pos = off + 2
            continue
        if off + 4 > n:
            raise JPEGFormatError("truncated marker segment")
        length = (data[off + 2] << 8) | data[off + 3]
        if length < 2 or off + 2 + length > n:
            raise JPEGFormatError(f"invalid segment length {length} for marker 0x{code:02X}")
        payload = data[off + 4 : off + 2 + length]
        yield code, payload, off
        pos = off + 2 + length
        if code == SOS:
            return
