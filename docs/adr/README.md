# Architecture Decision Records

jpeg-atlas records significant, load-bearing decisions as short ADRs. They
explain *why* the code is shaped the way it is, so a future reader does not
have to reverse-engineer intent from the implementation.

## ADR-0001 — Pure Python + NumPy; Pillow as oracle, not dependency

**Status:** accepted

**Context.** A JPEG workbench exists to *show* how JPEG works. If the codec
path calls an image library, the exercise is defeated.

**Decision.** The library (everything under `jpeg_atlas/`) depends only on
NumPy. Pillow (libjpeg) is imported exclusively in `tests/`, `benchmarks/` and
the optional `pnm.load_image`/`save_image` fallback, where it acts as an
independent reference implementation against which our output is checked.

**Consequences.** `encode`/`decode`/`parse` run anywhere NumPy runs. The price
is that we re-implement IDCT/colour conversion in floating point, so our
decodes differ from libjpeg's integer path by ±1–2 levels; tests assert this
tolerance explicitly instead of chasing bit-identical pixels.

## ADR-0002 — Coefficients are first-class citizens

**Status:** accepted

**Context.** Most JPEG libraries expose only pixels. The transform engine,
forensics and the JEPA sandbox all operate in the quantised DCT domain.

**Decision.** `parse()` returns a `JpegFile` whose `coefficients` are the
quantised blocks (`(ny, nx, 8, 8)` int32); `to_bytes()` re-serialises them
without touching pixels. This is the single shared representation the higher
layers build on.

**Consequences.** Parse → mutate → serialise is lossless. Layers stay
orthogonal: `core` knows nothing about `transforms`/`forensics`/`jepa`.

## ADR-0003 — Orthonormal DCT, not libjpeg's scaled integer DCT

**Status:** accepted

**Context.** libjpeg uses a scaled, fixed-point DCT. An orthonormal matrix
makes Parseval's identity and the lossless-transform sign rules exact and
trivial to state.

**Decision.** Use the orthonormal DCT-II / IDCT-III (`T @ block @ T.T`), with
JPEG's round-half-away quantisation.

**Consequences.** `dct.dct_matrix()` is a clean, testable basis (orthonormality,
Parseval, DC = scaled mean). Interoperability tests verify ±2-level agreement
with libjpeg rather than bit-exactness.

## ADR-0004 — Lossless transforms: sign flips and table transposition

**Status:** accepted

**Context.** Mirroring a block multiplies coefficients by `(-1)^k` along the
mirrored frequency axis; transposing swaps frequency axes *and* the (asymmetric
Annex K) quantisation table.

**Decision.** Geometric transforms are implemented as coefficient permutations
plus quantisation-table transposition, never via IDCT/re-quantisation. Non-MCU-
perfect images are rejected with a `TransformError` explaining the required
multiple.

**Consequences.** Transforms are bit-exact and O(coefficients) in cost. The
subtle asymmetry of Annex K's luma table is handled explicitly and tested.

## ADR-0005 — Forensic estimators are calibrated indicators, not proof

**Status:** accepted

**Context.** Quantisation-table recovery and double-JPEG detection are
statistical; thresholds must come from data, and results must carry their
supporting sample counts.

**Decision.** Parameters (coverage 0.85, tolerance 0.75; comb threshold 2.2)
are calibrated once in `benchmarks/run_forensics_bench.py`. Reports always
include `n`/coverage and the detection verdict is a named indicator.

**Consequences.** The double-JPEG detector reports FPR/TPR/AUC rather than
claiming certainty; same-quality resaves are acknowledged as undetectable by
construction.

## ADR-0006 — The JEPA sandbox is a toy, and says so

**Status:** accepted

**Context.** "JEPA" (Joint Embedding Predictive Architecture) and "JPEG"
(Joint Photographic Experts Group) are unrelated acronyms that are frequently
confused. The December 2026 Zhejiang University story concerned JEPA.

**Decision.** Ship a minimal NumPy latent-prediction sandbox on DCT blocks
whose documentation and output state plainly that it illustrates the
collapse/geometry trade-off and verifies nothing about JEPA at scale. The
"SADL-inspired" spread penalty is our own formulation, labelled as such.

**Consequences.** The experiment is reproducible and honest; a research note
(`docs/research/zju-jepa-and-jpeg.md`) documents the distinction and timeline.
