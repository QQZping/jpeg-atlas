"""Tests for lossless DCT-domain transforms and DCT-domain transcoding."""

from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import jpeg_atlas as ja  # noqa: E402
from helpers import pillow_decode, pillow_encode, psnr, smooth_image, texture_image  # noqa: E402
from jpeg_atlas.core import markers as M  # noqa: E402
from jpeg_atlas.core.encoder import scale_quant_table  # noqa: E402
from jpeg_atlas.core.tables import STD_CHROMA_QUANT, STD_LUMA_QUANT  # noqa: E402
from jpeg_atlas.transforms import lossless as T  # noqa: E402
from jpeg_atlas.transforms.errors import TransformError  # noqa: E402


def _jpeg(img, quality=75, subsampling="420", **kw):
    return ja.parse(ja.encode(img, quality=quality, subsampling=subsampling, **kw))


class TestLosslessGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 64x96: multiple of 16 so every preset (even 4:2:0) is "perfect"
        cls.img = smooth_image(64, 96, seed=7)
        cls.files = {
            "444": _jpeg(cls.img, 72, "444"),
            "420": _jpeg(cls.img, 72, "420"),
            "422": _jpeg(cls.img, 72, "422"),
        }

    def _check(self, fn, np_fn, name):
        for sub, jf in self.files.items():
            out = fn(jf)
            got = ja.decode(out.to_bytes())
            want = np_fn(ja.decode(jf.to_bytes()))
            self.assertEqual(got.shape, want.shape, msg=f"{name}/{sub} shape")
            np.testing.assert_array_equal(got, want, err_msg=f"{name}/{sub} pixels differ")

    def test_flip_horizontal(self):
        self._check(T.flip_horizontal, lambda a: a[:, ::-1], "flip-horizontal")

    def test_flip_vertical(self):
        self._check(T.flip_vertical, lambda a: a[::-1, :], "flip-vertical")

    def test_transpose(self):
        self._check(T.transpose, lambda a: a.transpose(1, 0, 2), "transpose")

    def test_rotate_90(self):
        self._check(T.rotate_90, lambda a: np.rot90(a, k=-1), "rotate-90")

    def test_rotate_180(self):
        self._check(T.rotate_180, lambda a: np.rot90(a, k=2), "rotate-180")

    def test_rotate_270(self):
        self._check(T.rotate_270, lambda a: np.rot90(a, k=1), "rotate-270")

    def test_transverse(self):
        self._check(T.transverse, lambda a: np.rot90(a.transpose(1, 0, 2), 2), "transverse")

    def test_pillow_decodes_transformed_files(self):
        jf = self.files["420"]
        for fn in (T.rotate_90, T.rotate_270, T.transpose, T.flip_horizontal, T.rotate_180):
            data = fn(jf).to_bytes()
            pil = pillow_decode(data)
            ours = ja.decode(data)
            self.assertLess(np.abs(pil.astype(int) - ours.astype(int)).max(), 4)
            self.assertIn(data[:2], (b"\xff\xd8",))

    def test_quant_tables_follow_transpose(self):
        jf = self.files["420"]
        for tid in jf.quant_tables:
            np.testing.assert_array_equal(T.flip_horizontal(jf).quant_tables[tid], jf.quant_tables[tid])
            np.testing.assert_array_equal(T.flip_vertical(jf).quant_tables[tid], jf.quant_tables[tid])
            np.testing.assert_array_equal(T.rotate_180(jf).quant_tables[tid], jf.quant_tables[tid])
            np.testing.assert_array_equal(T.rotate_90(jf).quant_tables[tid], jf.quant_tables[tid].T)
            np.testing.assert_array_equal(T.rotate_270(jf).quant_tables[tid], jf.quant_tables[tid].T)

    def test_coefficients_untouched_multiset(self):
        # A geometric transform only permutes the magnitudes of coefficients
        # within the frame (flips change signs, never values).
        jf = self.files["444"]
        out = T.rotate_90(jf)
        orig = np.sort(np.abs(jf.coefficients[0].ravel()))
        new = np.sort(np.abs(out.coefficients[0].ravel()))
        np.testing.assert_array_equal(orig, new)

    def test_transpose_transposes_quant_tables(self):
        jf = self.files["444"]
        out = T.transpose(jf)
        for tid in jf.quant_tables:
            np.testing.assert_array_equal(out.quant_tables[tid], jf.quant_tables[tid].T)
        # the Annex K luma table is asymmetric, so transposition is observable
        luma = jf.quant_tables[0]
        self.assertNotEqual(int(luma[0, 1]), int(luma[1, 0]))
        self.assertEqual(int(out.quant_tables[0][0, 1]), int(luma[1, 0]))
        self.assertEqual(int(out.quant_tables[0][1, 0]), int(luma[0, 1]))

    def test_rotate_90_four_times_is_identity(self):
        jf = self.files["420"]
        cur = jf
        for _ in range(4):
            cur = T.rotate_90(cur)
        self.assertEqual(cur.frame.width, jf.frame.width)
        self.assertEqual(cur.frame.height, jf.frame.height)
        for a, b in zip(jf.coefficients, cur.coefficients):
            np.testing.assert_array_equal(a, b)
        self.assertEqual(cur.frame.sampling_string(), jf.frame.sampling_string())

    def test_sampling_factors_swap_on_transpose(self):
        out = T.transpose(self.files["422"])
        self.assertEqual(out.frame.sampling_string(), "440")
        self.assertEqual(out.frame.width, self.files["422"].frame.height)
        self.assertEqual(out.frame.height, self.files["422"].frame.width)
        back = T.transpose(out)
        self.assertEqual(back.frame.sampling_string(), "422")

    def test_file_size_stable(self):
        jf = self.files["420"]
        base = len(jf.to_bytes())
        for fn in (T.rotate_90, T.rotate_270, T.flip_horizontal, T.flip_vertical, T.transpose):
            size = len(fn(jf).to_bytes())
            # sign flips change which Huffman codes are used by a few bits
            self.assertLess(abs(size - base) / base, 0.02, msg=fn.__name__)

    def test_metadata_preserved(self):
        data = pillow_encode(self.img, quality=70, exif=b"Exif\x00\x00" + b"\x00" * 16, comment=b"c")
        jf = ja.parse(data)
        out = T.rotate_90(jf)
        again = ja.parse(out.to_bytes())
        self.assertEqual([m for m, _ in again.app_segments], [m for m, _ in jf.app_segments])
        self.assertEqual(again.comments, jf.comments)

    def test_imperfect_dimensions_rejected_with_hint(self):
        jf = _jpeg(smooth_image(50, 70, seed=2), 70, "420")
        with self.assertRaises(TransformError) as ctx:
            T.rotate_90(jf)
        self.assertIn("16x16", str(ctx.exception))
        # the same image works in 4:4:4 when both sides are multiples of 8
        jf444 = _jpeg(smooth_image(48, 72, seed=2), 70, "444")
        self.assertEqual(ja.decode(T.rotate_90(jf444).to_bytes()).shape, (72, 48, 3))

    def test_445_message_single_component(self):
        g = smooth_image(48, 72, seed=3)[..., 0]
        jf = ja.parse(ja.encode(g, quality=70))
        out = T.rotate_90(jf)
        self.assertEqual(ja.decode(out.to_bytes()).shape, (72, 48))


class TestCrop(unittest.TestCase):
    def test_crop_matches_pixel_slice(self):
        img = smooth_image(64, 96, seed=11)
        base444 = ja.decode(_jpeg(img, 75, "444").to_bytes())
        got = ja.decode(T.crop(_jpeg(img, 75, "444"), 16, 16, 48, 32).to_bytes())
        np.testing.assert_array_equal(got, base444[16:48, 16:64])
        # With subsampled chroma the crop boundary has no chroma neighbour
        # outside the crop, so the outermost ring may differ slightly; the
        # interior must still be bit-exact.
        base420 = ja.decode(_jpeg(img, 75, "420").to_bytes())
        got = ja.decode(T.crop(_jpeg(img, 75, "420"), 16, 16, 48, 32).to_bytes())
        np.testing.assert_array_equal(got[2:-2, 2:-2], base420[16:48, 16:64][2:-2, 2:-2])
        self.assertLess(np.abs(got.astype(int) - base420[16:48, 16:64].astype(int)).mean(), 0.5)

    def test_crop_444_can_use_8px_alignment(self):
        img = smooth_image(48, 64, seed=12)
        jf = _jpeg(img, 75, "444")
        base = ja.decode(jf.to_bytes())
        got = ja.decode(T.crop(jf, 8, 16, 32, 24).to_bytes())
        np.testing.assert_array_equal(got, base[16:40, 8:40])

    def test_crop_420_requires_16px_alignment(self):
        jf = _jpeg(smooth_image(64, 96, seed=13), 75, "420")
        with self.assertRaises(TransformError):
            T.crop(jf, 8, 0, 32, 32)
        with self.assertRaises(TransformError):
            T.crop(jf, 0, 0, 24, 32)

    def test_crop_out_of_bounds(self):
        jf = _jpeg(smooth_image(64, 96, seed=14), 75, "420")
        with self.assertRaises(TransformError):
            T.crop(jf, 48, 0, 64, 32)
        with self.assertRaises(TransformError):
            T.crop(jf, 0, 48, 32, 32)
        with self.assertRaises(TransformError):
            T.crop(jf, -16, 0, 32, 32)
        with self.assertRaises(TransformError):
            T.crop(jf, 0, 0, 0, 32)

    def test_crop_then_rotate(self):
        jf = _jpeg(smooth_image(64, 96, seed=15), 70, "420")
        out = T.rotate_90(T.crop(jf, 16, 0, 64, 64))
        self.assertEqual((out.frame.width, out.frame.height), (64, 64))
        base = ja.decode(jf.to_bytes())[0:64, 16:80]
        got = ja.decode(out.to_bytes())
        want = np.rot90(base, k=-1)
        np.testing.assert_array_equal(got[3:-3, 3:-3], want[3:-3, 3:-3])
        self.assertLess(np.abs(got.astype(int) - want.astype(int)).mean(), 0.5)

    def test_crop_sizes(self):
        jf = _jpeg(smooth_image(64, 96, seed=16), 70, "420")
        out = T.crop(jf, 0, 0, 96, 64)
        self.assertEqual(len(out.to_bytes()), len(jf.to_bytes()))
        for a, b in zip(out.coefficients, jf.coefficients):
            np.testing.assert_array_equal(a, b)


class TestTranscode(unittest.TestCase):
    def test_requantisation_is_exact(self):
        from jpeg_atlas.core.dct import round_half_away

        img = texture_image(64, 96, seed=21)
        jf = _jpeg(img, 92, "444")
        out = T.transcode(jf, quality=35)
        new_luma = scale_quant_table(STD_LUMA_QUANT, 35)
        new_chroma = scale_quant_table(STD_CHROMA_QUANT, 35)
        np.testing.assert_array_equal(out.quant_tables[0], new_luma)
        np.testing.assert_array_equal(out.quant_tables[1], new_chroma)
        old = jf.quant_tables[0].astype(float)
        expected = round_half_away(jf.coefficients[0].astype(float) * old / new_luma).astype(np.int32)
        np.testing.assert_array_equal(out.coefficients[0], expected)

    def test_transcode_decodes_and_has_expected_size(self):
        img = texture_image(64, 96, seed=22)
        jf = _jpeg(img, 95, "420")
        out = T.transcode(jf, quality=30)
        data = out.to_bytes()
        pil = pillow_decode(data)
        self.assertEqual(pil.shape, img.shape)
        self.assertLess(len(data), len(jf.to_bytes()))
        # transcode output should be close to a direct encode at the new quality
        direct = ja.decode(ja.encode(img, quality=30, subsampling="420"))
        self.assertGreater(psnr(ja.decode(data), direct), 24.0)

    def test_transcode_down_then_up_degrades_gracefully(self):
        img = texture_image(64, 96, seed=23)
        data = ja.encode(img, quality=90, subsampling="444")
        jf = ja.parse(data)
        low = T.transcode(jf, quality=25)
        self.assertLess(len(low.to_bytes()), len(data))
        high = T.transcode(low, quality=95)
        # values already quantised coarsely cannot come back
        self.assertLessEqual(psnr(ja.decode(high.to_bytes()), img), psnr(ja.decode(data), img))

    def test_transcode_preserves_metadata_and_tables_identity(self):
        img = smooth_image(64, 96, seed=24)
        jf = ja.parse(pillow_encode(img, quality=80, comment=b"keep me"))
        out = T.transcode(jf, quality=60)
        again = ja.parse(out.to_bytes())
        self.assertEqual(again.comments, [b"keep me"])
        self.assertEqual(again.frame.sampling_string(), jf.frame.sampling_string())

    def test_transcode_explicit_table(self):
        img = smooth_image(64, 96, seed=25)
        jf = _jpeg(img, 85, "420")
        custom = np.full((8, 8), 4, dtype=np.int32)
        out = T.transcode(jf, quant_tables={0: custom})
        np.testing.assert_array_equal(out.quant_tables[0], custom)
        np.testing.assert_array_equal(out.quant_tables[1], jf.quant_tables[1])

    def test_transcode_requires_target(self):
        jf = _jpeg(smooth_image(48, 48, seed=26), 80, "444")
        with self.assertRaises(TransformError):
            T.transcode(jf)

    def test_transcode_to_quality_100_preserves_dequantised_coefficients(self):
        img = smooth_image(64, 64, seed=27)
        jf = _jpeg(img, 40, "444")
        out = T.transcode(jf, quality=100)
        # quality 100 means a table of ones: re-quantisation is the identity
        # on the dequantised coefficients, so the reconstruction is unchanged.
        np.testing.assert_allclose(
            out.coefficients[0].astype(float) * out.quant_tables[0],
            jf.coefficients[0].astype(float) * jf.quant_tables[0],
        )
        self.assertLessEqual(
            np.abs(ja.decode(out.to_bytes()).astype(int) - ja.decode(jf.to_bytes()).astype(int)).max(), 1
        )

    def test_quality_estimate_after_transcode(self):
        from jpeg_atlas.core.encoder import quality_from_tables

        jf = _jpeg(smooth_image(48, 48, seed=28), 80, "444")
        for q in (20, 45, 68, 91):
            out = T.transcode(jf, quality=q)
            est, err = quality_from_tables(out.quant_tables[0])
            self.assertEqual(est, q)
            self.assertEqual(err, 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
