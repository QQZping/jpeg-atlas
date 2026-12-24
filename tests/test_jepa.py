"""Tests for the JEPA-style latent prediction sandbox (numpy autograd-free)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jpeg_atlas.jepa import data as D  # noqa: E402
from jpeg_atlas.jepa import experiment as X  # noqa: E402
from jpeg_atlas.jepa import model as M  # noqa: E402


def _num_grad(fn, x, eps=1e-6):
    grad = np.zeros_like(x, dtype=np.float64)
    it = np.nditer(x, flags=["multi_index"])
    while not it.finished:
        idx = it.multi_index
        old = x[idx]
        x[idx] = old + eps
        plus = fn(x)
        x[idx] = old - eps
        minus = fn(x)
        x[idx] = old
        grad[idx] = (plus - minus) / (2 * eps)
        it.iternext()
    return grad


class TestData(unittest.TestCase):
    def test_make_scenes_shapes_and_ranges(self):
        d = D.make_scenes(64, seed=3)
        self.assertEqual(d["blocks"].shape, (64, 4, 8, 8))
        self.assertEqual(d["scenes"].shape, (64, 16, 16))
        self.assertEqual(d["classes"].shape, (64,))
        self.assertEqual(d["blocks"].dtype, np.uint8)
        self.assertGreaterEqual(int(d["classes"].min()), 0)
        self.assertLess(int(d["classes"].max()), D.N_CLASSES)
        # scenes are assembled from the blocks
        np.testing.assert_array_equal(
            d["scenes"][0], d["blocks"][0].reshape(2, 8, 2, 8).transpose(0, 2, 1, 3).reshape(16, 16)
        )

    def test_blocks_are_phase_independent(self):
        # blocks of the same scene are not pixel-continuous copies
        d = D.make_scenes(32, seed=4)
        same = d["blocks"][0]
        for j in range(1, 4):
            self.assertGreater(np.abs(same[0].astype(int) - same[j].astype(int)).mean(), 5.0)

    def test_determinism(self):
        a = D.make_scenes(16, seed=5)
        b = D.make_scenes(16, seed=5)
        c = D.make_scenes(16, seed=6)
        np.testing.assert_array_equal(a["blocks"], b["blocks"])
        np.testing.assert_array_equal(a["classes"], b["classes"])
        self.assertFalse(np.array_equal(a["blocks"], c["blocks"]))

    def test_dct_features(self):
        blocks = np.full((2, 4, 8, 8), 128, dtype=np.uint8)
        f = D.blocks_to_dct_features(blocks)
        self.assertEqual(f.shape, (2, 4, 64))
        np.testing.assert_allclose(f, 0.0, atol=1e-12)
        blocks64 = np.full((1, 1, 8, 8), 192, dtype=np.uint8)  # constant +64 -> DC = 512 / 64 = 8
        f64 = D.blocks_to_dct_features(blocks64)
        self.assertAlmostEqual(float(f64[0, 0, 0]), 8.0, places=9)
        self.assertLess(float(np.abs(f64[0, 0, 1:]).max()), 1e-9)

    def test_scene_dataset_and_stats(self):
        d = D.make_scene_dataset(8, seed=1)
        self.assertEqual(d["images"].shape, (8, 32, 32))
        self.assertEqual(d["blocks"].shape, (8, 16, 8, 8))
        s = D.scene_statistics(d["blocks"])
        self.assertEqual(s["n_samples"], 8)
        self.assertEqual(s["blocks_per_sample"], 16)
        self.assertEqual(s["min"], int(d["blocks"].min()))


class TestGradients(unittest.TestCase):
    def test_mlp_backward_matches_finite_differences(self):
        rng = np.random.default_rng(0)
        params = M.init_mlp(rng, [5, 7, 3])
        x = rng.normal(size=(4, 5))
        w = rng.normal(size=(4, 3))
        out, cache = M.mlp_forward(params, x, 2)
        grads, dx = M.mlp_backward(params, cache, w, 2)
        loss = lambda: float(np.sum(M.mlp_forward(params, x, 2)[0] * w))
        for key in params:
            num = _num_grad(lambda _unused: loss(), params[key])
            np.testing.assert_allclose(grads[key], num, atol=1e-6, err_msg=key)
        num_x = _num_grad(lambda arr: float(np.sum(M.mlp_forward(params, arr, 2)[0] * w)), x)
        np.testing.assert_allclose(dx, num_x, atol=1e-6)

    def test_variance_gradient(self):
        rng = np.random.default_rng(1)
        z = rng.normal(size=(7, 4)) * 0.5
        loss, grad = M.variance_gradient(z, gamma=1.0)
        num = _num_grad(lambda arr: M.variance_gradient(arr, gamma=1.0)[0], z.copy())
        np.testing.assert_allclose(grad, num, atol=1e-7)
        self.assertGreater(loss, 0.0)
        # embeddings already at/above gamma produce zero loss and gradient
        z_big = rng.normal(size=(50, 4)) * 3.0
        loss_big, grad_big = M.variance_gradient(z_big, gamma=1.0)
        self.assertEqual(loss_big, 0.0)
        np.testing.assert_allclose(grad_big, 0.0)

    def test_covariance_gradient(self):
        rng = np.random.default_rng(2)
        z = rng.normal(size=(9, 4))
        loss, grad = M.covariance_gradient(z)
        num = _num_grad(lambda arr: M.covariance_gradient(arr)[0], z.copy())
        np.testing.assert_allclose(grad, num, atol=1e-7)
        self.assertGreater(loss, 0.0)

    def test_sadl_gradient(self):
        rng = np.random.default_rng(3)
        z = rng.normal(scale=0.3, size=(8, 4))
        loss, grad = M.sadl_gradient(z, margin=1.0, rng=np.random.default_rng(42))
        num = _num_grad(lambda arr: M.sadl_gradient(arr, margin=1.0, rng=np.random.default_rng(42))[0], z.copy())
        np.testing.assert_allclose(grad, num, atol=1e-7)
        self.assertGreater(loss, 0.0)
        # far-apart embeddings: no active pairs, zero gradient
        far = rng.normal(scale=50.0, size=(8, 4))
        loss_far, grad_far = M.sadl_gradient(far, margin=1.0, rng=np.random.default_rng(42))
        self.assertEqual(loss_far, 0.0)
        np.testing.assert_allclose(grad_far, 0.0)


class TestMetrics(unittest.TestCase):
    def test_effective_rank_isotropic_and_collapsed(self):
        rng = np.random.default_rng(4)
        z = rng.normal(size=(4000, 8))
        self.assertAlmostEqual(M.effective_rank(z), 8.0, delta=0.15)
        collapsed = np.ones((100, 8)) + rng.normal(scale=1e-9, size=(100, 8))
        self.assertLess(M.effective_rank(collapsed), 1.5)
        rank1 = np.repeat(rng.normal(size=(100, 1)), 4, axis=1)
        self.assertAlmostEqual(M.effective_rank(rank1), 1.0, delta=0.05)

    def test_linear_probe_learns(self):
        rng = np.random.default_rng(5)
        centres = rng.normal(scale=4.0, size=(5, 6))
        y = rng.integers(0, 5, size=300)
        z = centres[y] + rng.normal(scale=0.3, size=(300, 6))
        probe = M.linear_probe(z[:200], y[:200], z[200:], y[200:], 5)
        self.assertGreater(probe["accuracy"], 0.98)
        self.assertEqual(probe["chance"], 0.2)

    def test_linear_probe_random_labels_near_chance(self):
        rng = np.random.default_rng(6)
        z = rng.normal(size=(120, 8))
        y = rng.integers(0, 4, size=120)
        probe = M.linear_probe(z[:80], y[:80], z[80:], y[80:], 4)
        self.assertLess(probe["accuracy"], 0.6)
        self.assertGreaterEqual(probe["accuracy"], 0.0)


class TestTraining(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = D.make_scenes(384, seed=11)
        cls.cfg = M.JEPAConfig(steps=80, batch_size=128, seed=0, d_emb=16, hidden=48)

    def test_train_returns_structure(self):
        model = M.train_jepa(self.data["blocks"], self.cfg)
        self.assertIn("encoder", model)
        self.assertIn("target_encoder", model)
        self.assertIn("predictor", model)
        self.assertGreater(len(model["history"]), 2)
        for key in ("step", "loss_pred", "effective_rank", "feature_std"):
            self.assertIn(key, model["history"][0])
        self.assertEqual(model["feat_mean"].shape, (64,))
        self.assertEqual(model["encoder"]["W0"].shape, (64, 48))
        self.assertEqual(model["encoder"]["W1"].shape, (48, 16))

    def test_training_is_deterministic(self):
        a = M.train_jepa(self.data["blocks"], self.cfg)
        b = M.train_jepa(self.data["blocks"], self.cfg)
        for key in ("W0", "W1"):
            np.testing.assert_array_equal(a["encoder"][key], b["encoder"][key])
        self.assertEqual(a["history"], b["history"])

    def test_prediction_loss_decreases(self):
        model = M.train_jepa(self.data["blocks"], self.cfg)
        first, last = model["history"][0]["loss_pred"], model["history"][-1]["loss_pred"]
        self.assertLess(last, first * 0.6)

    def test_ema_target_tracks_encoder(self):
        model = M.train_jepa(self.data["blocks"], self.cfg)
        enc, tgt = model["encoder"], model["target_encoder"]
        self.assertFalse(np.allclose(enc["W0"], tgt["W0"]))
        self.assertLess(np.abs(enc["W0"] - tgt["W0"]).mean(), np.abs(enc["W0"]).mean())

    def test_evaluate_model(self):
        model = M.train_jepa(self.data["blocks"], self.cfg)
        metrics = M.evaluate_model(model, self.data["blocks"], self.data["classes"], 8)
        for key in ("effective_rank", "feature_std", "probe_accuracy", "probe_context_accuracy", "probe_prediction_accuracy", "prediction_loss"):
            self.assertIn(key, metrics)
            self.assertTrue(np.isfinite(metrics[key]))
        self.assertGreater(metrics["effective_rank"], 0.5)
        self.assertLessEqual(metrics["probe_accuracy"], 1.0)
        self.assertGreaterEqual(metrics["probe_accuracy"], 0.0)

    def test_embedding_shape_and_predictor_outputs(self):
        model = M.train_jepa(self.data["blocks"], self.cfg)
        emb = M.embed_blocks(self.data["blocks"], model["encoder"], model["feat_mean"], model["feat_std"])
        self.assertEqual(emb.shape, (384, 4, 16))
        ctx, pred = M.predictor_outputs(model, self.data["blocks"])
        self.assertEqual(ctx.shape, (384, 16))
        self.assertEqual(pred.shape, (384, 16))

    def test_rejects_wrong_layout(self):
        with self.assertRaises(ValueError):
            M.train_jepa(self.data["blocks"][:, :3], self.cfg)

    def test_regularised_training_keeps_more_rank(self):
        base = M.JEPAConfig(steps=120, batch_size=128, seed=0, d_emb=16, hidden=48)
        plain = M.train_jepa(self.data["blocks"], base)
        reg = M.train_jepa(
            self.data["blocks"],
            M.JEPAConfig(steps=120, batch_size=128, seed=0, d_emb=16, hidden=48, lambda_var=4.0, lambda_cov=0.1),
        )
        self.assertGreater(reg["history"][-1]["feature_std"], plain["history"][-1]["feature_std"])
        self.assertGreater(reg["history"][-1]["effective_rank"], plain["history"][-1]["effective_rank"])


class TestExperiment(unittest.TestCase):
    def test_run_experiment_structure(self):
        res = X.run_experiment(
            n_seeds=1,
            n_samples=256,
            steps=40,
            variants=["prediction_only", "prediction+vicreg"],
        )
        self.assertEqual(set(res["variants"]), {"prediction_only", "prediction+vicreg"})
        block = res["variants"]["prediction+vicreg"]
        self.assertEqual(len(block["seeds"]), 1)
        for key in X.SUMMARY_KEYS:
            self.assertIn(key, block["summary"])
            self.assertIn("mean", block["summary"][key])
            self.assertIn("std", block["summary"][key])
        text = X.summarize(res)
        self.assertIn("prediction_only", text)
        self.assertIn("prediction+vicreg", text)
        self.assertIn("eff.rank", text)

    def test_variant_config_and_errors(self):
        cfg = X.variant_config("prediction+vicreg+sadl", seed=7)
        self.assertEqual(cfg.seed, 7)
        self.assertGreater(cfg.lambda_var, 0.0)
        self.assertGreater(cfg.lambda_sadl, 0.0)
        with self.assertRaises(KeyError):
            X.variant_config("does-not-exist", seed=0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
