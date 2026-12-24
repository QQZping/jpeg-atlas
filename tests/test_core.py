"""Tests for the from-scratch baseline JPEG codec (jpeg_atlas.core)."""

from __future__ import annotations

import io
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import jpeg_atlas as ja  # noqa: E402
from helpers import (  # noqa: E402
    gray_image,
    pillow_decode,
    pillow_decode_gray,
    pillow_encode,
    psnr,
    smooth_image,
    texture_image,
)
from jpeg_atlas.core import bitstream, color, dct, decoder, encoder, entropy, huffman, markers, tables  # noqa: E402
from jpeg_atlas.core.errors import JPEGDecodeError, JPEGFormatError  # noqa: E402
from jpeg_atlas.core.tables import ZIGZAG  # noqa: E402


class TestTables(unittest.TestCase):
    def test_zigzag_is_permutation(self):
        self.assertEqual(sorted(ZIGZAG.tolist()), list(range(64)))

    def test_zigzag_roundtrip(self):
        rng = np.random.default_rng(0)
        blocks = rng.integers(-50, 50, size=(3, 4, 8, 8))
        vec = tables.zigzag_scan(blocks)
        self.assertEqual(vec.shape, (3, 4, 64))
        back = tables.zigzag_unscan(vec)
        self.assertEqual(back.shape, (3, 4, 8, 8))
        np.testing.assert_array_equal(blocks, back)

    def test_zigzag_order_known_values(self):
        block = np.arange(64).reshape(8, 8)
        vec = tables.zigzag_scan(block)
        self.assertEqual(vec[:6].tolist(), [0, 1, 8, 16, 9, 2])
        self.assertEqual(vec[-3:].tolist(), [55, 62, 63])

    def test_standard_tables(self):
        self.assertEqual(tables.STD_LUMA_QUANT[0, 0], 16)
        self.assertEqual(tables.STD_CHROMA_QUANT[0, 0], 17)
        self.assertEqual(tables.STD_CHROMA_QUANT[7, 7], 99)
        self.assertEqual(len(tables.DC_LUMA_VALUES), 12)
        self.assertEqual(len(tables.AC_LUMA_VALUES), 162)
        self.assertEqual(len(tables.AC_CHROMA_VALUES), 162)
        self.assertEqual(sum(tables.AC_LUMA_BITS), 162)
        self.assertEqual(sum(tables.AC_CHROMA_BITS), 162)

    def test_standard_huffman_tables_are_complete(self):
        # Annex K tables must be usable without codes longer than 16 bits and
        # leave no all-ones code (that pattern is reserved as a marker prefix).
        for key in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            table = huffman.HuffmanTable.standard(*key)
            for code, length in table.codes.values():
                self.assertLessEqual(length, 16)
                self.assertNotEqual(code, (1 << length) - 1)


class TestDCT(unittest.TestCase):
    def test_matrix_is_orthonormal(self):
        t = dct.dct_matrix()
        np.testing.assert_allclose(t @ t.T, np.eye(8), atol=1e-12)

    def test_roundtrip_random_blocks(self):
        rng = np.random.default_rng(1)
        blocks = rng.normal(size=(2, 5, 8, 8))
        rec = dct.idct(dct.fdct(blocks))
        np.testing.assert_allclose(rec, blocks, atol=1e-10)

    def test_parseval(self):
        rng = np.random.default_rng(2)
        blocks = rng.normal(size=(7, 8, 8))
        left = np.sum(blocks ** 2, axis=(-1, -2))
        right = np.sum(dct.fdct(blocks) ** 2, axis=(-1, -2))
        np.testing.assert_allclose(left, right, rtol=1e-10)

    def test_dc_is_scaled_mean(self):
        block = np.full((8, 8), 8.0)
        coeffs = dct.fdct(block)
        self.assertAlmostEqual(coeffs[0, 0], 64.0, places=10)
        self.assertLess(np.abs(coeffs.ravel()[1:]).max(), 1e-10)

    def test_round_half_away(self):
        x = np.array([-2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 2.49])
        self.assertEqual(dct.round_half_away(x).tolist(), [-3.0, -2.0, -1.0, 1.0, 2.0, 3.0, 2.0])

    def test_quantize_dequantize(self):
        rng = np.random.default_rng(3)
        coeffs = rng.normal(0, 30, size=(64, 8, 8))
        q = tables.STD_LUMA_QUANT.astype(np.float64)
        qc = dct.quantize(coeffs, q)
        self.assertEqual(qc.dtype, np.int32)
        np.testing.assert_allclose(dct.dequantize(qc, q), qc * q)
        err = np.abs(dct.dequantize(qc, q) - coeffs).max()
        self.assertLessEqual(err, q.max() / 2 + 1e-9)


class TestBitstream(unittest.TestCase):
    def test_bit_roundtrip(self):
        rng = np.random.default_rng(4)
        writer = bitstream.BitWriter()
        chunks = []
        for _ in range(500):
            n = int(rng.integers(0, 17))
            v = int(rng.integers(0, 1 << n)) if n else 0
            writer.write(v, n)
            chunks.append((v, n))
        data = writer.flush()
        reader = bitstream.BitReader(data)
        for v, n in chunks:
            self.assertEqual(reader.read(n), v)

    def test_ff_stuffing(self):
        writer = bitstream.BitWriter()
        for _ in range(8):
            writer.write(0xFF, 8)
        data = writer.flush()
        self.assertEqual(data, bytes([0xFF, 0x00] * 8))
        reader = bitstream.BitReader(data)
        self.assertEqual([reader.read(8) for _ in range(8)], [0xFF] * 8)

    def test_reader_stops_at_marker(self):
        writer = bitstream.BitWriter()
        writer.write(0b1010, 4)
        prefix = writer.flush()
        data = prefix + bytes([0xFF, 0xD9, 0x12])
        reader = bitstream.BitReader(data)
        self.assertEqual(reader.read(4), 0b1010)
        self.assertIsNone(reader._next_byte())
        self.assertEqual(reader.marker, 0xD9)

    def test_receive_extend(self):
        writer = bitstream.BitWriter()
        cases = [(-1, 1), (-2, 2), (-3, 2), (3, 2), (0, 0), (-2047, 11), (2047, 11)]
        for value, n in cases:
            entropy.write_amplitude(writer, value, n)
        reader = bitstream.BitReader(writer.flush())
        for value, n in cases:
            self.assertEqual(reader.receive_extend(n), value)

    def test_restart_marker_consumption(self):
        writer = bitstream.BitWriter()
        writer.write(0b101, 3)
        writer.write_marker(0xD1)
        writer.write(0b11, 2)
        raw = writer.flush()
        reader = bitstream.BitReader(raw)
        self.assertEqual(reader.read(3), 0b101)
        self.assertEqual(reader.consume_restart_marker(), 1)
        self.assertEqual(reader.read(2), 0b11)


class TestHuffman(unittest.TestCase):
    def test_known_codes(self):
        table = huffman.HuffmanTable.standard(0, 0)
        self.assertEqual(table.encode(0), (0b00, 2))
        self.assertEqual(table.encode(1), (0b010, 3))
        self.assertEqual(table.encode(2), (0b011, 3))
        self.assertEqual(table.encode(3), (0b100, 3))
        self.assertEqual(table.encode(11), (0b111111110, 9))

    def test_prefix_free(self):
        for key in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            table = huffman.HuffmanTable.standard(*key)
            codes = sorted((code, length) for code, length in table.codes.values())
            for i, (c1, l1) in enumerate(codes):
                for c2, l2 in codes[i + 1 :]:
                    if l2 >= l1:
                        self.assertNotEqual(c1, c2 >> (l2 - l1))

    def test_all_symbols_roundtrip(self):
        for key in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            table = huffman.HuffmanTable.standard(*key)
            writer = bitstream.BitWriter()
            symbols = list(table.values) * 3
            for sym in symbols:
                table.write_symbol(writer, sym)
            reader = bitstream.BitReader(writer.flush())
            decoded = [table.decode(reader) for _ in symbols]
            self.assertEqual(decoded, symbols)

    def test_payload_roundtrip(self):
        table = huffman.HuffmanTable.standard(1, 1)
        payload = table.to_payload()
        self.assertEqual(len(payload), 1 + 16 + 162)
        parsed = huffman.HuffmanTable.from_payload(payload)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].codes, table.codes)

    def test_oversubscribed_rejected(self):
        bits = [3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        with self.assertRaises(JPEGFormatError):
            huffman.HuffmanTable(bits, [0, 1, 2])


class TestMarkers(unittest.TestCase):
    def test_segment_and_iter(self):
        payload = b"hello"
        seg = markers.segment(markers.COM, payload)
        self.assertEqual(seg[:4], bytes([0xFF, markers.COM, 0x00, 0x07]))
        parsed = list(markers.iter_segments(seg))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0][0], markers.COM)
        self.assertEqual(parsed[0][1], payload)

    def test_marker_names(self):
        self.assertEqual(markers.marker_name(markers.APP0), "APP0")
        self.assertEqual(markers.marker_name(markers.RST3), "RST3")


class TestEncoderDecoder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img = smooth_image(96, 128, seed=0)
        cls.noisy = texture_image(97, 133, seed=1)

    def test_our_file_decodes_in_pillow(self):
        data = ja.encode(self.img, quality=80, subsampling="444")
        pil = pillow_decode(data)
        self.assertEqual(pil.shape, self.img.shape)
        ours = ja.decode(data)
        self.assertEqual(ours.shape, self.img.shape)
        diff = np.abs(ours.astype(int) - pil.astype(int))
        self.assertLessEqual(diff.max(), 3)
        self.assertLess(diff.mean(), 0.8)

    def test_pillow_file_decodes_in_ours(self):
        data = pillow_encode(self.img, quality=80, subsampling=0)
        pil = pillow_decode(data)
        ours = ja.decode(data)
        diff = np.abs(ours.astype(int) - pil.astype(int))
        self.assertLessEqual(diff.max(), 3)
        self.assertLess(diff.mean(), 0.8)

    def test_psnr_close_to_pillow(self):
        for q in (25, 50, 85):
            data = ja.encode(self.img, quality=q, subsampling="444")
            ours = ja.decode(data)
            pil = pillow_decode(data)
            self.assertAlmostEqual(psnr(ours, self.img), psnr(pil, self.img), delta=0.25)

    def test_subsampling_presets(self):
        for sub in ("444", "422", "420", "440", "411"):
            data = ja.encode(self.img, quality=70, subsampling=sub)
            jf = ja.parse(data)
            self.assertEqual(jf.subsampling, sub)
            pil = pillow_decode(data)
            self.assertEqual(pil.shape, self.img.shape)
            ours = ja.decode(data)
            rel = np.abs(ours.astype(int) - pil.astype(int)).mean()
            # 4:1:1 chroma upsampling uses a different filter family than
            # libjpeg's replication path, so allow a looser bound there.
            self.assertLess(rel, 3.0 if sub == "411" else 1.2, msg=f"subsampling {sub}")

    def test_size_monotonic_in_quality(self):
        sizes = [len(ja.encode(self.img, quality=q)) for q in (10, 30, 50, 70, 90)]
        self.assertEqual(sizes, sorted(sizes))

    def test_quality_50_uses_standard_tables(self):
        data = ja.encode(self.img, quality=50)
        jf = ja.parse(data)
        np.testing.assert_array_equal(jf.quant_tables[0], tables.STD_LUMA_QUANT)
        np.testing.assert_array_equal(jf.quant_tables[1], tables.STD_CHROMA_QUANT)

    def test_quality_100_tables_are_ones(self):
        data = ja.encode(self.img, quality=100)
        jf = ja.parse(data)
        self.assertEqual(int(jf.quant_tables[0].max()), 1)

    def test_quality_scale_roundtrip(self):
        for q in (5, 17, 33, 50, 61, 75, 88, 95, 100):
            table = encoder.scale_quant_table(tables.STD_LUMA_QUANT, q)
            est, err = encoder.quality_from_tables(table)
            self.assertEqual(err, 0.0)
            self.assertEqual(est, q)

    def test_quality_scale_formula(self):
        self.assertEqual(encoder.quality_scale(50), 100)
        self.assertEqual(encoder.quality_scale(100), 0)
        self.assertEqual(encoder.quality_scale(75), 50)
        self.assertEqual(encoder.quality_scale(25), 200)
        self.assertEqual(encoder.quality_scale(1), 5000)
        self.assertEqual(encoder.quality_scale(150), 0)  # clamped to 100
        self.assertEqual(encoder.quality_scale(-3), 5000)  # clamped to 1

    def test_gray_roundtrip(self):
        g = gray_image(90, 110, seed=5)
        for q in (20, 60, 90):
            data = ja.encode(g, quality=q)
            ours = ja.decode(data)
            pil = pillow_decode_gray(data)
            self.assertEqual(ours.shape, g.shape)
            self.assertEqual(ours.ndim, 2)
            self.assertLessEqual(np.abs(ours.astype(int) - pil.astype(int)).max(), 2)

    def test_odd_dimensions(self):
        for h, w in [(1, 1), (7, 9), (16, 16), (17, 23), (33, 65)]:
            img = smooth_image(h, w, seed=h + w)
            for sub in ("444", "420"):
                data = ja.encode(img, quality=70, subsampling=sub)
                pil = pillow_decode(data)
                self.assertEqual(pil.shape, (h, w, 3))
                ours = ja.decode(data)
                self.assertEqual(ours.shape, (h, w, 3))
                self.assertLess(np.abs(ours.astype(int) - pil.astype(int)).mean(), 1.5)

    def test_restart_intervals_lossless_same_coefficients(self):
        base = ja.parse(ja.encode(self.img, quality=70, subsampling="420"))
        for ri in (1, 2, 5, 13):
            data = ja.encode(self.img, quality=70, subsampling="420", restart_interval=ri)
            jf = ja.parse(data)
            self.assertEqual(jf.frame.restart_interval, ri)
            for a, b in zip(base.coefficients, jf.coefficients):
                np.testing.assert_array_equal(a, b)
            pil = pillow_decode(data)
            ours = ja.decode(data)
            self.assertLess(np.abs(ours.astype(int) - pil.astype(int)).mean(), 1.5)

    def test_coefficients_exact(self):
        for sub in ("444", "420", "422"):
            frame = encoder.build_frame(self.img.shape[1], self.img.shape[0], False, sub)
            qt = encoder.quant_tables_for_quality(77)
            ycc = color.rgb_to_ycbcr(self.img)
            mcus_x, mcus_y = frame.mcu_grid()
            blocks = []
            for i, comp in enumerate(frame.components):
                b = encoder._plane_to_blocks(ycc[..., i], comp, frame.h_max, frame.v_max, mcus_x, mcus_y)
                blocks.append(encoder._blocks_to_zigzag(b, qt[comp.tq]))
            data = encoder.encode_coefficients(blocks, frame, qt, huffman.build_default_tables())
            jf = ja.parse(data)
            for i in range(3):
                got = jf.coefficients[i].reshape(jf.coefficients[i].shape[:2] + (64,))[..., ZIGZAG]
                np.testing.assert_array_equal(got, blocks[i], err_msg=f"component {i} sub {sub}")
            rec = ja.decode(data)
            self.assertEqual(rec.shape, self.img.shape)

    def test_comment_and_jfif_preserved(self):
        data = ja.encode(self.img, quality=60, comment="jpeg-atlas test")
        jf = ja.parse(data)
        self.assertEqual(jf.comments, [b"jpeg-atlas test"])
        self.assertEqual(jf.jfif["version"], (1, 1))
        self.assertEqual(jf.jfif["density"], (1, 1))
        s = jf.summary()
        self.assertEqual(s["comments"], ["jpeg-atlas test"])
        self.assertEqual(s["sampling"], "420")

    def test_reserialize_is_stable(self):
        data = ja.encode(self.img, quality=65)
        jf = ja.parse(data)
        again = jf.to_bytes()
        jf2 = ja.parse(again)
        self.assertEqual(jf2.summary()["width"], self.img.shape[1])
        for a, b in zip(jf.coefficients, jf2.coefficients):
            np.testing.assert_array_equal(a, b)
        np.testing.assert_array_equal(ja.decode(again), ja.decode(data))
        self.assertEqual(len(again), len(data))

    def test_decode_upsampling_modes(self):
        data = ja.encode(self.img, quality=70, subsampling="420")
        a = decoder.decode(data, upsample="bilinear")
        b = decoder.decode(data, upsample="nearest")
        self.assertEqual(a.shape, b.shape)
        self.assertFalse(np.array_equal(a, b))
        with self.assertRaises(ValueError):
            decoder.decode(data, upsample="cubic")

    def test_encoder_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            ja.encode(self.img.astype(np.float32))
        with self.assertRaises(ValueError):
            ja.encode(np.zeros((10, 10, 4), dtype=np.uint8))
        with self.assertRaises(ValueError):
            ja.encode(self.img, subsampling="999")

    def test_decoder_rejects_bad_streams(self):
        with self.assertRaises(JPEGFormatError):
            ja.parse(b"")
        with self.assertRaises(JPEGFormatError):
            ja.parse(b"not a jpeg at all")
        with self.assertRaises(JPEGFormatError):
            ja.parse(b"\xff\xd8\xff\xd9")
        data = ja.encode(self.img, quality=60)
        with self.assertRaises(JPEGDecodeError):
            ja.parse(data[: len(data) // 2])

    def test_progressive_rejected_with_clear_error(self):
        data = pillow_encode(self.img, quality=70, progressive=True)
        with self.assertRaises(JPEGFormatError) as ctx:
            ja.parse(data)
        self.assertIn("progressive", str(ctx.exception).lower())

    def test_decode_does_not_mutate_input(self):
        data = ja.encode(self.img, quality=60)
        copy = bytes(data)
        ja.parse(data)
        self.assertEqual(data, copy)


class TestColour(unittest.TestCase):
    def test_ycbcr_roundtrip(self):
        rng = np.random.default_rng(11)
        rgb = rng.integers(0, 256, size=(32, 32, 3)).astype(np.uint8)
        back = color.ycbcr_to_rgb(color.rgb_to_ycbcr(rgb))
        self.assertLessEqual(np.abs(back.astype(int) - rgb.astype(int)).max(), 1)

    def test_known_primaries(self):
        rgb = np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255], [0, 0, 0], [255, 255, 255]]], dtype=np.uint8)
        ycc = color.rgb_to_ycbcr(rgb)[0]
        np.testing.assert_allclose(ycc[0], [76.245, 84.972, 255.5], atol=1e-3)
        np.testing.assert_allclose(ycc[1], [149.685, 43.528, 21.235], atol=1e-3)
        np.testing.assert_allclose(ycc[2], [29.07, 255.5, 107.266], atol=1e-3)
        np.testing.assert_allclose(ycc[3], [0.0, 128.0, 128.0], atol=1e-9)
        np.testing.assert_allclose(ycc[4], [255.0, 128.0, 128.0], atol=1e-9)


class TestStreamLayout(unittest.TestCase):
    """Inspect the raw byte layout of an encoded stream."""

    def test_segment_order_and_markers(self):
        data = ja.encode(smooth_image(48, 64, seed=2), quality=70, comment=b"hi")
        seen = []
        for code, payload, off in markers.iter_segments(data):
            seen.append(code)
            if code == markers.SOS:
                break
        self.assertEqual(seen[0], markers.SOI)
        self.assertEqual(seen[1], markers.APP0)
        self.assertIn(markers.COM, seen)
        self.assertIn(markers.DQT, seen)
        self.assertIn(markers.SOF0, seen)
        self.assertIn(markers.DHT, seen)
        self.assertEqual(seen[-1], markers.SOS)
        self.assertEqual(seen.index(markers.DQT) < seen.index(markers.SOF0) < seen.index(markers.DHT), True)

    def test_sof_fields(self):
        img = smooth_image(48, 64, seed=2)
        data = ja.encode(img, quality=70, subsampling="420")
        for code, payload, off in markers.iter_segments(data):
            if code == markers.SOF0:
                precision = payload[0]
                height, width = struct.unpack(">HH", payload[1:5])
                nf = payload[5]
                self.assertEqual((precision, height, width, nf), (8, 48, 64, 3))
                self.assertEqual(payload[6:9], bytes([1, 0x22, 0]))
                self.assertEqual(payload[9:12], bytes([2, 0x11, 1]))
                self.assertEqual(payload[12:15], bytes([3, 0x11, 1]))
                break
        else:
            self.fail("no SOF0 segment found")

    def test_dqt_written_in_zigzag_order(self):
        data = ja.encode(smooth_image(16, 16, seed=3), quality=50)
        for code, payload, off in markers.iter_segments(data):
            if code == markers.DQT and payload[0] == 0:
                vals = np.frombuffer(payload[1:65], dtype=np.uint8)
                self.assertEqual(vals[:6].tolist(), [16, 11, 12, 14, 12, 10])
                break
        else:
            self.fail("no DQT segment found")

    def test_entropy_data_has_no_bare_ff(self):
        data = ja.encode(texture_image(64, 64, seed=9), quality=35, subsampling="420")
        # locate SOS header end
        sos_end = None
        for code, payload, off in markers.iter_segments(data):
            if code == markers.SOS:
                sos_end = off + 2 + 2 + len(payload)
                break
        self.assertIsNotNone(sos_end)
        body = data[sos_end:-2]
        i = 0
        while i < len(body):
            if body[i] == 0xFF:
                self.assertEqual(body[i + 1], 0x00, "bare 0xFF inside entropy-coded data")
                i += 2
            else:
                i += 1
        self.assertEqual(data[-2:], b"\xff\xd9")


if __name__ == "__main__":
    unittest.main(verbosity=2)
