"""Tests for quality metrics (PSNR/SSIM/MS-SSIM) and quality-scale helpers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import smooth_image, texture_image  # noqa: E402
from jpeg_atlas.core.encoder import scale_quant_table  # noqa: E402
from jpeg_atlas.core.tables import STD_CHROMA_QUANT, STD_LUMA_QUANT  # noqa: E402
from jpeg_atlas.quality import metrics as Q  # noqa: E402
from jpeg_atlas.quality import scale as S  # noqa: E402


def _naive_ssim_single(a: np.ndarray, b: np.ndarray, win: int = 11, sigma: float = 1.5, L: float = 255.0) -> float:
    """Direct, unoptimised SSIM for a single channel (independent reference)."""
    a = a.astype(np.float64)
    b = b.astype(np.float64)
    r = win // 2
    g = np.exp(-((np.arange(win) - r) ** 2) / (2 * sigma ** 2))
    g = g / g.sum()

    def idx(i: int, n: int) -> int:
        while i < 0 or i >= n:
            if i < 0:
                i = -i
            if i >= n:
                i = 2 * n - 2 - i
        return i

    h, w = a.shape

    def filt(img: np.ndarray) -> np.ndarray:
        out = np.zeros_like(img)
        for y in range(h):
            for x in range(w):
                acc = 0.0
                for dy in range(-r, r + 1):
                    yy = idx(y + dy, h)
                    for dx in range(-r, r + 1):
                        acc += g[dy + r] * g[dx + r] * img[yy, idx(x + dx, w)]
                out[y, x] = acc
        return out

    c1 = (0.01 * L) ** 2
    c2 = (0.03 * L) ** 2
    norm = (win * win) / (win * win - 1.0)
    mu_a, mu_b = filt(a), filt(b)
    sa = norm * (filt(a * a) - mu_a ** 2)
    sb = norm * (filt(b * b) - mu_b ** 2)
    sab = norm * (filt(a * b) - mu_a * mu_b)
    m = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (sa + sb + c2))
    return float(m.mean())


class TestPointwiseMetrics(unittest.TestCase):
    def test_mse_psnr_basics(self):
        a = np.zeros((8, 8), dtype=np.uint8)
        b = a.copy()
        self.assertEqual(Q.mse(a, b), 0.0)
        self.assertEqual(Q.psnr(a, b), float("inf"))
        b[:] = 1
        self.assertEqual(Q.mse(a, b), 1.0)
        self.assertAlmostEqual(Q.psnr(a, b), 20 * np.log10(255.0), places=10)
        self.assertAlmostEqual(Q.rmse(a, b), 1.0)
        self.assertAlmostEqual(Q.mae(a, b), 1.0)
        self.assertEqual(Q.max_abs_diff(a, b), 1.0)

    def test_psnr_known_value(self):
        a = np.full((16, 16, 3), 100, dtype=np.uint8)
        b = np.full((16, 16, 3), 110, dtype=np.uint8)
        self.assertAlmostEqual(Q.psnr(a, b), 20 * np.log10(255.0 / 10.0), places=10)

    def test_shape_mismatch(self):
        with self.assertRaises(ValueError):
            Q.mse(np.zeros((4, 4)), np.zeros((4, 5)))


class TestSSIM(unittest.TestCase):
    def test_identical_is_one(self):
        img = smooth_image(48, 64, seed=0)
        self.assertAlmostEqual(Q.ssim(img, img), 1.0, places=12)
        self.assertAlmostEqual(Q.ssim(img[..., 0], img[..., 0]), 1.0, places=12)

    def test_symmetry(self):
        a = smooth_image(48, 64, seed=1)
        b = smooth_image(48, 64, seed=2)
        self.assertAlmostEqual(Q.ssim(a, b), Q.ssim(b, a), places=12)

    def test_against_naive_reference(self):
        rng = np.random.default_rng(5)
        a = rng.integers(0, 256, size=(32, 40)).astype(np.float64)
        b = np.clip(a + rng.normal(0, 20, a.shape), 0, 255)
        fast = Q.ssim(a, b)
        slow = _naive_ssim_single(a, b)
        self.assertAlmostEqual(fast, slow, places=9)

    def test_ssim_map_shape_and_mean(self):
        a = smooth_image(40, 56, seed=3)
        m = Q.ssim_map(a[..., 0], a[..., 0])
        self.assertEqual(m.shape, a.shape[:2])
        np.testing.assert_allclose(m, 1.0, atol=1e-12)
        self.assertAlmostEqual(float(m.mean()), Q.ssim(a[..., 0], a[..., 0]), places=12)

    def test_ssim_decreases_with_noise(self):
        rng = np.random.default_rng(6)
        img = smooth_image(64, 64, seed=4).astype(np.float64)
        scores = []
        for sigma in (0, 5, 15, 40, 90):
            noisy = np.clip(img + rng.normal(0, sigma, img.shape), 0, 255)
            scores.append(Q.ssim(img, noisy))
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertLess(scores[-1], 0.6)
        self.assertGreater(scores[1], 0.85)

    def test_ssim_colour_is_mean_of_channels(self):
        a = smooth_image(48, 64, seed=7)
        b = texture_image(48, 64, seed=7)
        per = [Q.ssim(a[..., c], b[..., c]) for c in range(3)]
        self.assertAlmostEqual(Q.ssim(a, b), float(np.mean(per)), places=12)

    def test_too_small_rejected(self):
        with self.assertRaises(ValueError):
            Q.ssim(np.zeros((8, 8)), np.zeros((8, 8)))

    def test_range(self):
        rng = np.random.default_rng(8)
        a = rng.integers(0, 256, size=(40, 40, 3)).astype(np.uint8)
        b = rng.integers(0, 256, size=(40, 40, 3)).astype(np.uint8)
        s = Q.ssim(a, b)
        self.assertGreaterEqual(s, -1.0)
        self.assertLessEqual(s, 1.0)


class TestMSSSIM(unittest.TestCase):
    def test_identical_is_one(self):
        img = smooth_image(64, 64, seed=9)
        self.assertAlmostEqual(Q.ms_ssim(img, img), 1.0, places=10)

    def test_monotone_in_noise(self):
        rng = np.random.default_rng(10)
        img = smooth_image(96, 96, seed=10).astype(np.float64)
        scores = []
        for sigma in (0, 4, 12, 30):
            noisy = np.clip(img + rng.normal(0, sigma, img.shape), 0, 255)
            scores.append(Q.ms_ssim(img, noisy))
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertLess(scores[-1], scores[0])

    def test_multiscale_differs_from_single_scale(self):
        # On an image large enough for several scales the multi-scale score is
        # not simply the single-scale SSIM (iid noise averages out at coarse
        # scales, so MS-SSIM is markedly higher here).
        rng = np.random.default_rng(11)
        img = smooth_image(96, 96, seed=11).astype(np.float64)
        noisy = np.clip(img + rng.normal(0, 25, img.shape), 0, 255)
        value = Q.ms_ssim(img, noisy)
        self.assertTrue(0.0 <= value <= 1.0)
        self.assertNotAlmostEqual(value, Q.ssim(img, noisy), places=2)

    def test_single_scale_equals_ssim(self):
        img = smooth_image(20, 20, seed=12)
        noisy = np.clip(img.astype(float) + 10, 0, 255).astype(np.uint8)
        self.assertAlmostEqual(Q.ms_ssim(img, noisy), Q.ssim(img, noisy), places=10)

    def test_symmetry(self):
        a = smooth_image(64, 64, seed=13)
        b = texture_image(64, 64, seed=13)
        self.assertAlmostEqual(Q.ms_ssim(a, b), Q.ms_ssim(b, a), places=10)

    def test_too_small(self):
        with self.assertRaises(ValueError):
            Q.ms_ssim(np.zeros((8, 8)), np.zeros((8, 8)))

    def test_downsample(self):
        img = np.array([[1, 3, 5, 7], [2, 4, 6, 8], [9, 11, 13, 15], [10, 12, 14, 16]], dtype=float)
        d = Q.downsample_2x(img)
        np.testing.assert_allclose(d, [[(1 + 3 + 2 + 4) / 4, (5 + 7 + 6 + 8) / 4], [(9 + 11 + 10 + 12) / 4, (13 + 15 + 14 + 16) / 4]])


class TestQualityScale(unittest.TestCase):
    def test_scale_helpers_agree_with_encoder(self):
        self.assertEqual(S.quality_scale(50), 100)
        np.testing.assert_array_equal(S.scale_quant_table(STD_LUMA_QUANT, 60), scale_quant_table(STD_LUMA_QUANT, 60))

    def test_quality_roundtrip_all_qualities(self):
        for q in range(1, 101):
            table = scale_quant_table(STD_LUMA_QUANT, q)
            est, err = S.quality_from_tables(table)
            self.assertEqual(err, 0.0, msg=f"quality {q}")
            self.assertEqual(est, q, msg=f"quality {q}")

    def test_table_is_standard(self):
        table = scale_quant_table(STD_LUMA_QUANT, 70)
        self.assertTrue(S.table_is_standard(table))
        self.assertFalse(S.table_is_standard(table + 1))
        self.assertTrue(S.table_is_standard(table + 1, tolerance=1.0))
        self.assertFalse(S.table_is_standard(scale_quant_table(STD_CHROMA_QUANT, 70)))

    def test_estimate_quality_from_jpeg(self):
        import jpeg_atlas as ja

        img = smooth_image(48, 64, seed=14)
        for q in (25, 55, 80, 92):
            jf = ja.parse(ja.encode(img, quality=q))
            est = S.estimate_quality_from_jpeg(jf)
            self.assertEqual(est["quality"], q)
            self.assertTrue(est["exact"])
            self.assertTrue(est["std_match"])

    def test_bpp_and_ratio(self):
        self.assertAlmostEqual(S.bits_per_pixel(3000, 100, 100), 2.4)
        r = S.compression_ratio(3000, 100, 100, channels=3)
        self.assertEqual(r["raw_bytes"], 30000)
        self.assertAlmostEqual(r["ratio"], 10.0)
        self.assertAlmostEqual(r["bpp"], 2.4)
        with self.assertRaises(ValueError):
            S.bits_per_pixel(10, 0, 10)

    def test_table_energy_and_entropy(self):
        self.assertEqual(S.table_energy(STD_LUMA_QUANT), float(STD_LUMA_QUANT.sum()))
        self.assertAlmostEqual(S.table_entropy(np.array([[1, 1], [2, 2]])), 1.0)
        self.assertEqual(S.table_entropy(np.ones((8, 8))), 0.0)
        self.assertGreater(S.table_entropy(STD_LUMA_QUANT), 3.0)

    def test_psnr_matches_encoder_reconstruction(self):
        import jpeg_atlas as ja

        img = texture_image(64, 64, seed=15)
        data = ja.encode(img, quality=80, subsampling="444")
        rec = ja.decode(data)
        self.assertGreater(Q.psnr(rec, img), 25.0)
        self.assertLess(Q.psnr(rec, img), 50.0)
        self.assertGreater(Q.ssim(rec, img), 0.7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
