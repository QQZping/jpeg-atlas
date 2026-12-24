"""Block-level entropy coding (clauses F.1.2 / F.2.2).

The same routines serve two callers: the pixel encoder (which first turns
pixels into quantised DCT blocks) and the coefficient writer used by the
lossless transform engine (which already has coefficients).  Keeping the bit
layout in one place guarantees that both paths emit identical codewords.
"""

from __future__ import annotations

import numpy as np

from .bitstream import BitReader, BitWriter
from .errors import JPEGDecodeError
from .huffman import HuffmanTable
from .schema import FrameInfo
from .tables import ZIGZAG


# ---------------------------------------------------------------------------
# Amplitude coding (figure F.12 / table F.2)
# ---------------------------------------------------------------------------
def amplitude_category(value: int) -> int:
    """Number of bits needed to code ``value`` (0 for value 0)."""
    return abs(int(value)).bit_length()


def write_amplitude(writer: BitWriter, value: int, nbits: int) -> None:
    """Write the ``nbits`` amplitude bits of ``value``.

    Positive values are written as-is, negative values as ``value + 2^n - 1``.
    """
    if nbits == 0:
        return
    if value >= 0:
        writer.write(value, nbits)
    else:
        writer.write(value + (1 << nbits) - 1, nbits)


def read_amplitude(reader: BitReader, nbits: int) -> int:
    """Read ``nbits`` amplitude bits and sign-extend them."""
    return reader.receive_extend(nbits)


# ---------------------------------------------------------------------------
# Block encoding
# ---------------------------------------------------------------------------
def encode_block(
    writer: BitWriter,
    zz: np.ndarray,
    pred_dc: int,
    dc_table: HuffmanTable,
    ac_table: HuffmanTable,
) -> int:
    """Encode one block given its 64 zigzag-ordered quantised coefficients.

    Returns the DC coefficient so the caller can use it as the predictor for
    the next block of the same component.
    """
    dc = int(zz[0])
    diff = dc - pred_dc
    cat = amplitude_category(diff)
    if cat > 11:
        raise ValueError(f"DC difference category {cat} exceeds baseline limit 11")
    dc_table.write_symbol(writer, cat)
    write_amplitude(writer, diff, cat)

    run = 0
    ac_codes = ac_table.codes
    for k in range(1, 64):
        v = int(zz[k])
        if v == 0:
            run += 1
            continue
        while run > 15:
            code, length = ac_codes[0xF0]
            writer.write(code, length)
            run -= 16
        size = amplitude_category(v)
        if size > 10:
            raise ValueError(f"AC coefficient category {size} exceeds baseline limit 10")
        rs = (run << 4) | size
        code, length = ac_codes[rs]
        writer.write(code, length)
        write_amplitude(writer, v, size)
        run = 0
    if run > 0:
        code, length = ac_codes[0x00]
        writer.write(code, length)
    return dc


def decode_block(
    reader: BitReader,
    pred_dc: int,
    dc_table: HuffmanTable,
    ac_table: HuffmanTable,
) -> tuple[np.ndarray, int]:
    """Decode one block and return ``(8x8 coefficient array, dc)``."""
    zz = np.zeros(64, dtype=np.int32)
    cat = dc_table.decode(reader)
    if cat > 11:
        raise JPEGDecodeError(f"invalid DC category {cat}")
    dc = pred_dc + read_amplitude(reader, cat)
    zz[0] = dc
    k = 1
    while k < 64:
        rs = ac_table.decode(reader)
        run = rs >> 4
        size = rs & 0x0F
        if size == 0:
            if run == 15:
                k += 16
                continue
            break  # EOB
        k += run
        if k > 63:
            raise JPEGDecodeError("AC coefficient index overflow (bad run-length)")
        zz[k] = read_amplitude(reader, size)
        k += 1
    out = np.empty((8, 8), dtype=np.int32)
    out.reshape(64)[ZIGZAG] = zz
    return out, dc


# ---------------------------------------------------------------------------
# Scan encoding: walk MCUs in interleaved order
# ---------------------------------------------------------------------------
def encode_interleaved_scan(
    blocks_zz: list[np.ndarray],
    frame: FrameInfo,
    dc_tables: dict[int, HuffmanTable],
    ac_tables: dict[int, HuffmanTable],
    restart_interval: int = 0,
) -> bytes:
    """Entropy-code every component of ``frame`` in a single interleaved scan.

    ``blocks_zz[i]`` has shape ``(ny_i, nx_i, 64)`` in zigzag order where
    ``(nx_i, ny_i) = frame.block_grid(frame.components[i])``.
    """
    writer = BitWriter()
    comps = frame.components
    mcus_x, mcus_y = frame.mcu_grid()
    preds = [0] * len(comps)
    restart_index = 0
    mcu_index = 0
    for my in range(mcus_y):
        for mx in range(mcus_x):
            if restart_interval and mcu_index and mcu_index % restart_interval == 0:
                writer.write_marker(0xD0 + (restart_index & 7))
                restart_index += 1
                preds = [0] * len(comps)
            for ci, comp in enumerate(comps):
                dc_table = dc_tables[comp.td]
                ac_table = ac_tables[comp.ta]
                grid = blocks_zz[ci]
                for v in range(comp.v):
                    row = my * comp.v + v
                    for h in range(comp.h):
                        col = mx * comp.h + h
                        preds[ci] = encode_block(writer, grid[row, col], preds[ci], dc_table, ac_table)
            mcu_index += 1
    return writer.flush()


def encode_single_component_scan(
    blocks_zz: np.ndarray,
    comp,
    dc_table: HuffmanTable,
    ac_table: HuffmanTable,
    restart_interval: int = 0,
) -> bytes:
    """Entropy-code one component in non-interleaved raster order."""
    writer = BitWriter()
    ny, nx = blocks_zz.shape[:2]
    pred = 0
    restart_index = 0
    block_index = 0
    for y in range(ny):
        for x in range(nx):
            if restart_interval and block_index and block_index % restart_interval == 0:
                writer.write_marker(0xD0 + (restart_index & 7))
                restart_index += 1
                pred = 0
            pred = encode_block(writer, blocks_zz[y, x], pred, dc_table, ac_table)
            block_index += 1
    return writer.flush()
