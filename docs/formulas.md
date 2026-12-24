# Formula notes: the mathematics behind jpeg-atlas

These notes collect the exact equations the code implements, so the
implementation can be checked against the specification (ITU-T T.81) and the
literature without reading source.

---

## 1. The DCT and quantisation

The forward 8×8 DCT-II (clause A.3.3) is implemented in orthonormal form:

```
F(u, v) = (1/4) C(u) C(v) Σ_x Σ_y f(x, y) cos((2x+1)uπ/16) cos((2y+1)vπ/16)
```

with `C(0) = 1/√2`, `C(k) = 1` otherwise. As matrices this is `F = T · f · Tᵀ`
where `T[k, n] = c(k)/2 · cos((2n+1)kπ/16)`. Orthonormality (`T·Tᵀ = I`) gives
the inverse `f = Tᵀ · F · T` and Parseval's identity
`Σ f² = Σ F²` directly — both are unit-tested.

Quantisation follows the JPEG rule (clause A.3.4): **round to nearest, ties
away from zero**:

```
qF(u,v) = round( F(u,v) / Q(u,v) )
```

The 8-bit integer DCT in libjpeg uses the same rounding rule, which is why our
floating-point path and libjpeg's integer path agree to a level or two.

## 2. The IJG quality scale

Given a base table `B` (Annex K.1) and quality `Q ∈ [1, 100]`:

```
scale   = ⌊5000 / Q⌋          if Q < 50
        = 200 − 2Q            otherwise
T[i,j]  = clamp(⌊(B[i,j]·scale + 50) / 100⌋, 1, 255)
```

`Q = 50` reproduces the Annex K table exactly (`scale = 100`); `Q = 100` gives
all ones. `quality_from_tables` inverts this mapping by exhaustive search over
1..100 and reports the mean absolute table error, which is 0 when the table
lies exactly on the grid.

## 3. Huffman coding (clause C)

A table is `BITS` (16 counts) + `HUFFVAL` (symbols). Code assignment: start at
`code = 0`; for each length `L = 1..16`, emit the next `BITS[L−1]` symbols as
`(code, L)` in order, incrementing `code`, then `code <<= 1`. The all-ones code
at any length is forbidden because it is reserved for marker prefixes.

## 4. Amplitude coding (figure F.12)

A signed difference/coefficient `v` needs `s = ⌈log2(|v|)⌉` amplitude bits
(`s = 0` for `v = 0`). Positive `v` is written as its `s` bits; negative `v`
as `v + 2^s − 1` (one's-complement-style). Decoding sign-extends.

## 5. Lossless DCT-domain transforms

For an orthonormal DCT, the following are exact on quantised coefficients:

- **Horizontal flip:** reverse block columns; multiply by `(−1)^u` (sign flip
  on the horizontal frequency index `u`).
- **Vertical flip:** reverse block rows; multiply by `(−1)^v`.
- **Transpose:** swap block indices and frequency axes, **and transpose the
  quantisation tables** because `Q[u,v]` is generally not symmetric.

Each requires the image dimensions to be a multiple of the MCU size (otherwise
the right/bottom partial MCU holds replicated padding that only decodes
correctly in its original orientation).

## 6. SSIM and MS-SSIM

SSIM (Wang et al. 2004) with an 11×11 Gaussian window `w` (σ = 1.5), means
`µ`, sample variances/covariance `σ²` (normalised by `N/(N−1)` for
unbiasedness), `C1 = (0.01·L)²`, `C2 = (0.03·L)²`, `L = 255`:

```
SSIM = mean over pixels of  (2µₓµ_y + C1)(2σ_xy + C2) / ((µₓ²+µ_y²+C1)(σₓ²+σ_y²+C2))
```

MS-SSIM (Wang et al. 2003) iterates 2×2 average pooling down a dyadic
pyramid, multiplying contrast-structure terms `(2σ_xy + C2)/(σₓ²+σ_y²+C2)` at
each scale and the full SSIM at the coarsest, with weights
`(0.0448, 0.2856, 0.3001, 0.2363, 0.1333)` renormalised when fewer scales
fit.

## 7. Quantisation-table estimation

The decoder rounds each sample to 8 bits, so the DCT of a decoded block
reproduces `c·Q` up to a residual of ~0.15–0.35 coefficient units. At each
frequency position, the estimator selects the **largest** step `q ∈ [2, 255]`
whose coverage — the fraction of |coefficients| ≥ 1 within 0.75 of a multiple
of `q` — reaches 0.85. Taking the largest qualifying candidate avoids settling
on a divisor of the true step.

## 8. The double-JPEG comb statistic

With the last table `Q2` estimated, normalised integers `c = round(x/Q2)` are
integers for any JPEG. After a coarse-then-fine double compression they cluster
on a sub-lattice with spacing `r = Q1/Q2 > 1`. The enrichment of `c` near
multiples of a trial period `p`,

```
E(p) = observed_fraction(dist(c, pℤ) ≤ w) / (2w/p) − 1
```

is ≈ 0 for a smooth histogram and ≫ 1 for a comb of period `p`. The detector
takes the maximum over periods 1.5..14 and the first four AC positions, and
flags when it exceeds the calibrated threshold (2.2).

## 9. JEPA sandbox objectives

With online encoder `z = E(x)`, target encoder `z̄ = Ē(x)` (EMA of `E`), and
predictor `p = P(mean(ctx))`:

- **Prediction loss** (normalised variant): `‖p/‖p‖ − z̄/‖z̄‖‖²`.
- **Variance term (VICReg):** `mean(max(0, γ − std_j(z)))`.
- **Covariance term (VICReg):** `Σ_{i≠j} C_ij² / d` on the embedding
  covariance `C`.
- **Spread term (our SADL-inspired simplification):**
  `mean(max(0, m − ‖z_i − z_{π(i)}‖/√d))` over a derangement `π`.
