"""MSB-first bit I/O with JPEG 0xFF byte stuffing (clause F.1.2.3).

Entropy-coded segments may not contain a raw ``0xFF`` byte: the encoder
inserts a ``0x00`` after every ``0xFF``, and the decoder drops it again.
The reader stops at a real marker (``0xFF`` followed by anything other than
``0x00``) without consuming it, so the caller can inspect the marker.

A ``0xFF`` followed by ``0xFF`` is treated as a fill byte (clause B.1.1.2):
the extra ``0xFF`` bytes are skipped.
"""

from __future__ import annotations

from .errors import JPEGDecodeError


class BitWriter:
    """Writes bits MSB-first into a byte buffer with 0xFF stuffing."""

    __slots__ = ("_buf", "_acc", "_nbits")

    def __init__(self) -> None:
        self._buf = bytearray()
        self._acc = 0
        self._nbits = 0

    def write(self, value: int, nbits: int) -> None:
        """Append the ``nbits`` least-significant bits of ``value``."""
        if nbits <= 0:
            return
        if value < 0 or value >= (1 << nbits):
            raise ValueError(f"value {value} does not fit in {nbits} bits")
        self._acc = (self._acc << nbits) | value
        self._nbits += nbits
        while self._nbits >= 8:
            self._nbits -= 8
            byte = (self._acc >> self._nbits) & 0xFF
            self._emit(byte)
        self._acc &= (1 << self._nbits) - 1

    def _emit(self, byte: int) -> None:
        self._buf.append(byte)
        if byte == 0xFF:
            self._buf.append(0x00)

    def align(self) -> None:
        """Pad the current byte with 1-bits so the next write starts a new byte."""
        if self._nbits > 0:
            pad = 8 - self._nbits
            self.write((1 << pad) - 1, pad)

    def write_marker(self, code: int) -> None:
        """Byte-align (with 1-bits) and append the marker ``0xFF <code>``."""
        self.align()
        self._buf.append(0xFF)
        self._buf.append(code & 0xFF)

    def flush(self) -> bytes:
        """Pad the final byte with 1-bits (clause F.1.2.3) and return the buffer."""
        self.align()
        out = bytes(self._buf)
        self._buf.clear()
        self._acc = 0
        self._nbits = 0
        return out

    def tell_bits(self) -> int:
        """Number of bits written so far (including padding of flushed bytes)."""
        return len(self._buf) * 8 - self._nbits


class BitReader:
    """Reads bits MSB-first from an entropy-coded segment.

    Parameters
    ----------
    data:
        The complete JPEG byte stream; ``pos`` points at the first byte of the
        entropy-coded segment.
    pos:
        Current offset into ``data``.
    """

    __slots__ = ("data", "pos", "_acc", "_nbits", "marker")

    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos
        self._acc = 0
        self._nbits = 0
        self.marker: int | None = None  # last marker code seen (without 0xFF)

    # -- byte layer ------------------------------------------------------
    def _next_byte(self) -> int | None:
        """Return the next entropy-coded byte, or ``None`` when a marker is hit."""
        data = self.data
        n = len(data)
        while self.pos < n:
            byte = data[self.pos]
            if byte != 0xFF:
                self.pos += 1
                return byte
            # 0xFF: look ahead
            j = self.pos + 1
            while j < n and data[j] == 0xFF:
                j += 1  # fill bytes
            if j >= n:
                self.pos = n
                return None
            nxt = data[j]
            if nxt == 0x00:
                self.pos = j + 1
                return 0xFF
            # A real marker starts here; leave pos pointing at it.
            self.pos = j - 1
            self.marker = nxt
            return None
        return None

    # -- bit layer -------------------------------------------------------
    def _fill(self) -> bool:
        byte = self._next_byte()
        if byte is None:
            return False
        self._acc = byte
        self._nbits = 8
        return True

    def read_bit(self) -> int:
        if self._nbits == 0:
            if not self._fill():
                raise JPEGDecodeError("unexpected end of entropy-coded segment")
        self._nbits -= 1
        return (self._acc >> self._nbits) & 1

    def read(self, nbits: int) -> int:
        """Read ``nbits`` bits as an unsigned integer, MSB first."""
        if nbits == 0:
            return 0
        value = 0
        remaining = nbits
        while remaining > 0:
            if self._nbits == 0:
                if not self._fill():
                    raise JPEGDecodeError("unexpected end of entropy-coded segment")
            take = remaining if remaining < self._nbits else self._nbits
            self._nbits -= take
            value = (value << take) | ((self._acc >> self._nbits) & ((1 << take) - 1))
            remaining -= take
        return value

    def receive_extend(self, nbits: int) -> int:
        """Read ``nbits`` bits and sign-extend per JPEG figure F.12."""
        if nbits == 0:
            return 0
        value = self.read(nbits)
        if value < (1 << (nbits - 1)):
            value -= (1 << nbits) - 1
        return value

    def align_to_byte(self) -> None:
        """Discard the remaining bits of the current byte."""
        self._nbits = 0
        self._acc = 0

    def consume_restart_marker(self) -> int:
        """Consume ``0xFF 0xD0..0xD7``, returning the low nibble of the marker."""
        self.align_to_byte()
        data = self.data
        n = len(data)
        # skip fill bytes
        while self.pos < n and data[self.pos] == 0xFF and self.pos + 1 < n and data[self.pos + 1] == 0xFF:
            self.pos += 1
        if self.pos + 1 >= n or data[self.pos] != 0xFF:
            raise JPEGDecodeError("expected restart marker, found none")
        code = data[self.pos + 1]
        if not (0xD0 <= code <= 0xD7):
            raise JPEGDecodeError(f"expected restart marker RST0-7, found 0xFF{code:02X}")
        self.pos += 2
        self.marker = None
        return code - 0xD0

    def bits_remaining_in_byte(self) -> int:
        return self._nbits
