"""A tiny NumPy-only latent-prediction model with anti-collapse options.

This is a deliberately small sandbox: an online encoder, an exponential-moving-
average target encoder and a predictor, trained to predict the target
encoder's embedding of a masked block from the visible blocks.  Nothing here
is a language model, a vision transformer or a claim about JEPA as a whole;
it is the minimal mechanism needed to *observe* representation collapse and
the effect of regularisers on a synthetic DCT-block task.

All gradients are derived and implemented by hand (no autograd):

* encoder / predictor: two-layer tanh MLPs, MSE prediction loss in embedding
  space (targets stop-gradient, as in JEPA / BYOL-style training);
* ``var``: VICReg-style variance hinge ``mean(relu(gamma - std(z)))``;
* ``cov``: VICReg-style off-diagonal covariance penalty ``sum(C_ij^2)/d``;
* ``sadl``: a supply-demand inspired spread penalty
  ``mean(relu(margin - dist(z_i, z_perm(i))))`` — our own simplified reading
  of the publicly described SADL idea (keep distinct inputs distinct), not a
  reproduction of the unpublished method.

Regularisers act on the *online* encoder's embeddings so that gradients reach
its parameters; the prediction loss reaches the online encoder (through the
context blocks) and the predictor, never the target encoder.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .data import blocks_to_dct_features


@dataclass
class JEPAConfig:
    """Hyper-parameters of the sandbox (all default to a fast, small run)."""

    d_in: int = 64
    hidden: int = 64
    d_emb: int = 16
    predictor_hidden: int = 64
    ema: float = 0.99
    lr: float = 3e-3
    weight_decay: float = 1e-4
    beta1: float = 0.9
    beta2: float = 0.999
    eps: float = 1e-8
    steps: int = 300
    batch_size: int = 256
    seed: int = 0
    lambda_pred: float = 1.0
    lambda_var: float = 0.0
    lambda_cov: float = 0.0
    lambda_sadl: float = 0.0
    var_gamma: float = 1.0
    sadl_margin: float = 1.0
    target_position: int = 3
    n_blocks: int = 4
    normalize_prediction: bool = True

    def to_dict(self) -> dict:
        return dict(vars(self))


# ---------------------------------------------------------------------------
# MLP with manual back-propagation
# ---------------------------------------------------------------------------
def init_mlp(rng: np.random.Generator, dims: list[int]) -> dict[str, np.ndarray]:
    """Xavier-scaled weights, zero biases for a tanh MLP with linear output."""
    params: dict[str, np.ndarray] = {}
    for i in range(len(dims) - 1):
        fan_in, fan_out = dims[i], dims[i + 1]
        scale = np.sqrt(2.0 / (fan_in + fan_out))
        params[f"W{i}"] = rng.normal(0.0, scale, size=(fan_in, fan_out))
        params[f"b{i}"] = np.zeros(fan_out)
    return params


def mlp_forward(params: dict, x: np.ndarray, n_layers: int) -> tuple[np.ndarray, dict]:
    """Forward pass: tanh hidden layers, linear output layer."""
    cache = {"x": x, "act": [], "pre": []}
    h = x
    for i in range(n_layers):
        pre = h @ params[f"W{i}"] + params[f"b{i}"]
        cache["pre"].append(pre)
        if i < n_layers - 1:
            h = np.tanh(pre)
        else:
            h = pre
        cache["act"].append(h)
    return h, cache


def mlp_backward(params: dict, cache: dict, grad_out: np.ndarray, n_layers: int) -> tuple[dict, np.ndarray]:
    """Back-propagate ``grad_out``; returns parameter gradients and input gradient."""
    grads: dict[str, np.ndarray] = {}
    g = grad_out
    for i in reversed(range(n_layers)):
        if i < n_layers - 1:
            g = g * (1.0 - cache["act"][i] ** 2)
        h_prev = cache["x"] if i == 0 else cache["act"][i - 1]
        grads[f"W{i}"] = h_prev.T @ g
        grads[f"b{i}"] = g.sum(axis=0)
        if i == 0:
            grad_in = g @ params["W0"].T
        else:
            g = g @ params[f"W{i}"].T
    return grads, grad_in


# ---------------------------------------------------------------------------
# Adam
# ---------------------------------------------------------------------------
class Adam:
    """Adam optimiser with decoupled weight decay."""

    def __init__(self, params: dict, lr: float, beta1: float, beta2: float, eps: float, weight_decay: float):
        self.lr = lr
        self.beta1 = beta1
        self.beta2 = beta2
        self.eps = eps
        self.weight_decay = weight_decay
        self.t = 0
        self.m = {k: np.zeros_like(v) for k, v in params.items()}
        self.v = {k: np.zeros_like(v) for k, v in params.items()}

    def step(self, params: dict, grads: dict) -> None:
        self.t += 1
        bc1 = 1.0 - self.beta1 ** self.t
        bc2 = 1.0 - self.beta2 ** self.t
        for key in params:
            g = grads[key] + self.weight_decay * params[key]
            self.m[key] = self.beta1 * self.m[key] + (1.0 - self.beta1) * g
            self.v[key] = self.beta2 * self.v[key] + (1.0 - self.beta2) * (g * g)
            mhat = self.m[key] / bc1
            vhat = self.v[key] / bc2
            params[key] = params[key] - self.lr * mhat / (np.sqrt(vhat) + self.eps)


# ---------------------------------------------------------------------------
# Collapse regularisers (loss + gradient w.r.t. embeddings Z of shape (N, d))
# ---------------------------------------------------------------------------
def variance_gradient(z: np.ndarray, gamma: float) -> tuple[float, np.ndarray]:
    """VICReg variance hinge: encourages per-dimension std to reach ``gamma``."""
    n, d = z.shape
    zc = z - z.mean(axis=0, keepdims=True)
    var = (zc * zc).mean(axis=0)
    std = np.sqrt(var + 1e-6)
    shortfall = np.maximum(0.0, gamma - std)
    loss = float(shortfall.mean())
    mask = (shortfall > 0).astype(np.float64)
    grad = -(mask / (d * n * std))[None, :] * zc
    return loss, grad


def covariance_gradient(z: np.ndarray) -> tuple[float, np.ndarray]:
    """VICReg covariance term: penalises off-diagonal covariance of embeddings."""
    n, d = z.shape
    if n < 2:
        return 0.0, np.zeros_like(z)
    zc = z - z.mean(axis=0, keepdims=True)
    cov = (zc.T @ zc) / (n - 1)
    off = cov - np.diag(np.diag(cov))
    loss = float(np.sum(off * off) / d)
    grad = (4.0 / (d * (n - 1))) * (zc @ off)
    return loss, grad


def sadl_gradient(z: np.ndarray, margin: float, rng: np.random.Generator) -> tuple[float, np.ndarray]:
    """Supply-demand inspired spread penalty on random pairs of embeddings.

    Pairs each embedding with a randomly permuted partner; distances are RMS
    distances ``||a-b|| / sqrt(d)`` and pairs closer than ``margin`` are
    pushed apart.  This is our simplified stand-in for the SADL idea of
    keeping distinct inputs distinct, not the paper's loss.
    """
    n, d = z.shape
    if n < 2:
        return 0.0, np.zeros_like(z)
    perm = rng.permutation(n)
    # avoid pairing a sample with itself (a fixed point would always be "too close")
    fixed = perm == np.arange(n)
    if fixed.any():
        perm = np.where(fixed, (np.arange(n) + 1) % n, perm)
    a = z
    b = z[perm]
    diff = a - b
    dist = np.sqrt((diff * diff).sum(axis=1) / d + 1e-8)
    active = (dist < margin).astype(np.float64)
    if active.sum() == 0:
        return 0.0, np.zeros_like(z)
    loss = float((active * (margin - dist)).sum() / n)
    coeff = -(active / (n * dist * d))[:, None] * diff  # dL/da_i
    grad = coeff.copy()
    # b_i = z[perm[i]] contributes +(-coeff) at index perm[i]
    np.add.at(grad, perm, -coeff)
    return loss, grad


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------
def train_jepa(blocks: np.ndarray, config: JEPAConfig | None = None) -> dict:
    """Train the sandbox on a block dataset and return weights + history."""
    cfg = config or JEPAConfig()
    rng = np.random.default_rng(cfg.seed)
    x_all = blocks_to_dct_features(blocks)  # (N, 4, 64)
    if x_all.ndim != 3 or x_all.shape[1] != cfg.n_blocks:
        raise ValueError(f"expected blocks of shape (N, {cfg.n_blocks}, 8, 8), got {blocks.shape}")
    flat = x_all.reshape(-1, cfg.d_in)
    feat_mean = flat.mean(axis=0)
    feat_std = flat.std(axis=0) + 1e-6
    x_norm = (x_all - feat_mean) / feat_std
    n = x_norm.shape[0]
    ctx = [i for i in range(cfg.n_blocks) if i != cfg.target_position]

    enc = init_mlp(rng, [cfg.d_in, cfg.hidden, cfg.d_emb])
    target = {k: v.copy() for k, v in enc.items()}
    predictor = init_mlp(rng, [cfg.d_emb, cfg.predictor_hidden, cfg.d_emb])
    opt_enc = Adam(enc, cfg.lr, cfg.beta1, cfg.beta2, cfg.eps, cfg.weight_decay)
    opt_pred = Adam(predictor, cfg.lr, cfg.beta1, cfg.beta2, cfg.eps, cfg.weight_decay)

    history: list[dict] = []
    for step in range(cfg.steps):
        idx = rng.integers(0, n, size=cfg.batch_size)
        batch = x_norm[idx]  # (B, 4, 64)
        b = batch.shape[0]
        x_flat = batch.reshape(b * cfg.n_blocks, cfg.d_in)
        z_flat, enc_cache = mlp_forward(enc, x_flat, 2)
        z = z_flat.reshape(b, cfg.n_blocks, cfg.d_emb)

        context = z[:, ctx, :].mean(axis=1)  # (B, d)
        p, pred_cache = mlp_forward(predictor, context, 2)
        z_target, _ = mlp_forward(target, batch[:, cfg.target_position, :], 2)

        if cfg.normalize_prediction:
            # cosine-style prediction loss on the unit sphere (BYOL-style),
            # with the gradient flowing through the normalisation
            p_norm = np.sqrt((p * p).sum(axis=1, keepdims=True) + 1e-8)
            t_norm = np.sqrt((z_target * z_target).sum(axis=1, keepdims=True) + 1e-8)
            p_unit = p / p_norm
            t_unit = z_target / t_norm
            diff = p_unit - t_unit
            loss_pred = float(np.mean(diff * diff))
            g_unit = (2.0 / (b * cfg.d_emb)) * diff * cfg.lambda_pred
            g_p = (g_unit - p_unit * (g_unit * p_unit).sum(axis=1, keepdims=True)) / p_norm
        else:
            diff = p - z_target
            loss_pred = float(np.mean(diff * diff))
            g_p = (2.0 / (b * cfg.d_emb)) * diff * cfg.lambda_pred
        grads_pred, g_context = mlp_backward(predictor, pred_cache, g_p, 2)

        g_z = np.zeros_like(z)
        g_z[:, ctx, :] = (g_context / len(ctx))[:, None, :]

        # collapse regularisers on all online embeddings
        z2d = z.reshape(b * cfg.n_blocks, cfg.d_emb)
        reg_loss = 0.0
        grad_reg = np.zeros_like(z2d)
        stats = {"var_loss": 0.0, "cov_loss": 0.0, "sadl_loss": 0.0}
        if cfg.lambda_var > 0.0 or cfg.lambda_cov > 0.0 or cfg.lambda_sadl > 0.0:
            if cfg.lambda_var > 0.0:
                v_loss, v_grad = variance_gradient(z2d, cfg.var_gamma)
                reg_loss += cfg.lambda_var * v_loss
                grad_reg += cfg.lambda_var * v_grad
                stats["var_loss"] = v_loss
            if cfg.lambda_cov > 0.0:
                c_loss, c_grad = covariance_gradient(z2d)
                reg_loss += cfg.lambda_cov * c_loss
                grad_reg += cfg.lambda_cov * c_grad
                stats["cov_loss"] = c_loss
            if cfg.lambda_sadl > 0.0:
                s_loss, s_grad = sadl_gradient(z2d, cfg.sadl_margin, rng)
                reg_loss += cfg.lambda_sadl * s_loss
                grad_reg += cfg.lambda_sadl * s_grad
                stats["sadl_loss"] = s_loss
        g_z += grad_reg.reshape(b, cfg.n_blocks, cfg.d_emb)

        grads_enc, _ = mlp_backward(enc, enc_cache, g_z.reshape(b * cfg.n_blocks, cfg.d_emb), 2)
        opt_enc.step(enc, grads_enc)
        opt_pred.step(predictor, grads_pred)
        for key in enc:
            target[key] = cfg.ema * target[key] + (1.0 - cfg.ema) * enc[key]

        if step % max(1, cfg.steps // 10) == 0 or step == cfg.steps - 1:
            history.append(
                {
                    "step": step,
                    "loss_pred": loss_pred,
                    "loss_reg": reg_loss,
                    "effective_rank": effective_rank(z2d),
                    "feature_std": float(np.mean(np.sqrt(((z2d - z2d.mean(0)) ** 2).mean(0)) + 1e-6)),
                    **stats,
                }
            )

    return {
        "encoder": enc,
        "target_encoder": target,
        "predictor": predictor,
        "feat_mean": feat_mean,
        "feat_std": feat_std,
        "config": cfg.to_dict(),
        "history": history,
    }


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def embed_blocks(blocks: np.ndarray, params: dict, feat_mean: np.ndarray, feat_std: np.ndarray) -> np.ndarray:
    """Encode all blocks of all samples: ``(N, n_blocks, d_emb)``."""
    x = (blocks_to_dct_features(blocks) - feat_mean) / feat_std
    flat = x.reshape(-1, x.shape[-1])
    z, _ = mlp_forward(params, flat, 2)
    return z.reshape(x.shape[0], x.shape[1], -1)


def effective_rank(z: np.ndarray) -> float:
    """Effective rank: ``exp(entropy)`` of the normalised covariance spectrum."""
    z = np.asarray(z, dtype=np.float64)
    if z.ndim == 3:
        z = z.reshape(-1, z.shape[-1])
    if z.shape[0] < 2:
        return 0.0
    zc = z - z.mean(axis=0)
    cov = (zc.T @ zc) / (z.shape[0] - 1)
    eig = np.linalg.eigvalsh(cov)
    eig = np.clip(eig, 0.0, None)
    total = eig.sum()
    if total <= 1e-12:
        return 0.0
    p = eig / total
    p = p[p > 0]
    return float(np.exp(-np.sum(p * np.log(p))))


def linear_probe(
    z_train: np.ndarray,
    y_train: np.ndarray,
    z_test: np.ndarray,
    y_test: np.ndarray,
    n_classes: int,
    ridge: float = 1.0,
) -> dict:
    """Closed-form ridge regression probe on one-hot labels."""
    y = np.eye(n_classes)[y_train]
    a = np.hstack([z_train, np.ones((z_train.shape[0], 1))])
    reg = ridge * np.eye(a.shape[1])
    reg[-1, -1] = 0.0
    w = np.linalg.solve(a.T @ a + reg, a.T @ y)
    scores = np.hstack([z_test, np.ones((z_test.shape[0], 1))]) @ w
    pred = scores.argmax(axis=1)
    return {
        "accuracy": float(np.mean(pred == y_test)),
        "chance": 1.0 / n_classes,
        "n_train": int(z_train.shape[0]),
        "n_test": int(z_test.shape[0]),
    }


def evaluate_embeddings(embeddings: np.ndarray, classes: np.ndarray, n_classes: int, ridge: float = 1.0) -> dict:
    """Collapse metrics and a linear probe on averaged scene embeddings."""
    scene_emb = embeddings.mean(axis=1)
    z = embeddings.reshape(-1, embeddings.shape[-1])
    std = float(np.mean(np.std(z, axis=0)))
    # probe with a deterministic split: every 4th sample is held out
    test_mask = (np.arange(len(classes)) % 4) == 0
    probe = linear_probe(scene_emb[~test_mask], classes[~test_mask], scene_emb[test_mask], classes[test_mask], n_classes, ridge)
    return {
        "effective_rank": effective_rank(z),
        "feature_std": std,
        "probe_accuracy": probe["accuracy"],
        "probe_chance": probe["chance"],
    }


def predictor_outputs(model: dict, blocks: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(context_embedding, predictor_output)`` for every scene."""
    emb = embed_blocks(blocks, model["encoder"], model["feat_mean"], model["feat_std"])
    target_position = model["config"]["target_position"]
    ctx_idx = [i for i in range(emb.shape[1]) if i != target_position]
    context = emb[:, ctx_idx, :].mean(axis=1)
    pred, _ = mlp_forward(model["predictor"], context, 2)
    return context, pred


def evaluate_model(model: dict, blocks: np.ndarray, classes: np.ndarray, n_classes: int = 8) -> dict:
    """Evaluate the online encoder / predictor of a trained model."""
    emb = embed_blocks(blocks, model["encoder"], model["feat_mean"], model["feat_std"])
    out = evaluate_embeddings(emb, classes, n_classes)
    context, pred = predictor_outputs(model, blocks)
    test_mask = (np.arange(len(classes)) % 4) == 0
    out["probe_context_accuracy"] = linear_probe(
        context[~test_mask], classes[~test_mask], context[test_mask], classes[test_mask], n_classes
    )["accuracy"]
    out["probe_prediction_accuracy"] = linear_probe(
        pred[~test_mask], classes[~test_mask], pred[test_mask], classes[test_mask], n_classes
    )["accuracy"]
    out["prediction_loss"] = float(model["history"][-1]["loss_pred"]) if model["history"] else float("nan")
    return out
