"""Canonical Huffman codes as specified in ITU-T T.81 annex C.

A table is fully described by two lists: ``BITS`` (16 entries, ``BITS[i]`` is
the number of codes of length ``i+1``) and ``HUFFVAL`` (symbols in increasing
code order).  Code assignment follows clause C.2: shorter codes come first,
codes of equal length are consecutive integers, and the code is shifted left
by one whenever the length increases.
"""

from __future__ import annotations

from .bitstream import BitReader, BitWriter
from .errors import JPEGDecodeError, JPEGFormatError
from . import tables as _T


class HuffmanTable:
    """A canonical Huffman table with encoding and decoding support."""

    __slots__ = ("bits", "values", "codes", "_decode", "table_class", "table_id")

    def __init__(
        self,
        bits: list[int] | tuple[int, ...],
        values: list[int] | tuple[int, ...],
        table_class: int | None = None,
        table_id: int | None = None,
    ) -> None:
        if len(bits) != 16:
            raise JPEGFormatError("BITS must contain 16 entries")
        if sum(bits) != len(values):
            raise JPEGFormatError(
                f"malformed Huffman table: sum(BITS)={sum(bits)} but {len(values)} symbols"
            )
        self.bits = tuple(int(b) for b in bits)
        self.values = tuple(int(v) for v in values)
        self.table_class = table_class
        self.table_id = table_id
        codes: dict[int, tuple[int, int]] = {}
        decode: dict[tuple[int, int], int] = {}
        code = 0
        k = 0
        for length in range(1, 17):
            for _ in range(self.bits[length - 1]):
                sym = self.values[k]
                if sym in codes:
                    raise JPEGFormatError(f"duplicate symbol 0x{sym:02X} in Huffman table")
                codes[sym] = (code, length)
                decode[(length, code)] = sym
                code += 1
                k += 1
            if code > (1 << length):
                raise JPEGFormatError("oversubscribed Huffman table")
            code <<= 1
        self.codes = codes
        self._decode = decode

    # -- construction ----------------------------------------------------
    @classmethod
    def standard(cls, table_class: int, table_id: int) -> "HuffmanTable":
        """Return one of the four Annex K.3 example tables."""
        try:
            bits, values = _T.STANDARD_HUFFMAN[(table_class, table_id)]
        except KeyError as exc:
            raise KeyError(f"no standard Huffman table for class={table_class}, id={table_id}") from exc
        return cls(bits, values, table_class, table_id)

    @classmethod
    def from_payload(cls, payload: bytes) -> "HuffmanTable":
        """Parse a DHT segment payload (one or more tables)."""
        tables = []
        i = 0
        while i < len(payload):
            if i + 17 > len(payload):
                raise JPEGFormatError("truncated DHT segment")
            tc_th = payload[i]
            tc = tc_th >> 4
            th = tc_th & 0x0F
            if tc > 1 or th > 3:
                raise JPEGFormatError(f"invalid DHT table specifier 0x{tc_th:02X}")
            bits = list(payload[i + 1 : i + 17])
            total = sum(bits)
            if i + 17 + total > len(payload):
                raise JPEGFormatError("DHT segment truncated inside HUFFVAL")
            values = list(payload[i + 17 : i + 17 + total])
            tables.append(cls(bits, values, tc, th))
            i += 17 + total
        return tables  # type: ignore[return-value]

    def to_payload(self) -> bytes:
        """Serialise as a DHT payload entry (class/id byte + BITS + HUFFVAL)."""
        if self.table_class is None or self.table_id is None:
            raise ValueError("table class and id must be set to serialise a DHT entry")
        tc_th = (self.table_class << 4) | (self.table_id & 0x0F)
        return bytes([tc_th, *self.bits, *self.values])

    # -- coding ----------------------------------------------------------
    def encode(self, symbol: int) -> tuple[int, int]:
        """Return ``(code, length)`` for ``symbol``; KeyError if absent."""
        return self.codes[symbol]

    def write_symbol(self, writer: BitWriter, symbol: int) -> None:
        code, length = self.codes[symbol]
        writer.write(code, length)

    def decode(self, reader: BitReader) -> int:
        """Decode one symbol from ``reader`` bit by bit."""
        code = 0
        lookup = self._decode
        for length in range(1, 17):
            code = (code << 1) | reader.read_bit()
            sym = lookup.get((length, code))
            if sym is not None:
                return sym
        raise JPEGDecodeError("invalid Huffman code in entropy-coded segment")

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        kind = "DC" if self.table_class == 0 else "AC" if self.table_class == 1 else "?"
        return f"<HuffmanTable {kind} id={self.table_id} symbols={len(self.values)}>"


def build_default_tables(gray: bool = False) -> dict[tuple[int, int], HuffmanTable]:
    """Return the standard table set used by the baseline encoder."""
    out: dict[tuple[int, int], HuffmanTable] = {}
    for (tc, th) in [(0, 0), (1, 0)] + ([] if gray else [(0, 1), (1, 1)]):
        out[(tc, th)] = HuffmanTable.standard(tc, th)
    return out


def canonical_codes(bits: list[int], values: list[int]) -> dict[int, tuple[int, int]]:
    """Standalone helper returning ``{symbol: (code, length)}`` (clause C.2)."""
    return HuffmanTable(bits, values).codes
