# JEPA is not JPEG — research notes on the December 2026 Zhejiang University claim

**Status:** research note, last updated 2026-12-24 (UTC+8).
**Scope:** what was actually said and shown in the "Zhejiang University solved
JEPA" story, what is verified, what is only claimed, and how it relates (and
does not relate) to JPEG, the image format this repository implements.

---

## 1. The one-line correction

The viral story is about **JEPA** — *Joint Embedding Predictive Architecture*,
a self-supervised representation-learning idea proposed by Yann LeCun in 2022 —
**not about JPEG**, the *Joint Photographic Experts Group* image compression
standard (ITU-T T.81 / ISO 10918-1, 1992). The two acronyms look alike and are
unrelated: JEPA concerns where a model predicts (an abstract embedding space),
JPEG concerns how an 8×8 DCT coefficient block is quantised and Huffman-coded.

Nothing in the Zhejiang University work involves the JPEG file format, DCT
quantisation, or image compression. The connection in this repository is
therefore deliberate and artificial: `jpeg_atlas.jepa` is a small sandbox that
does *JEPA-style masked latent prediction* on *JPEG DCT blocks*, so that the
difference between the two ideas can be seen in running code. It is a teaching
toy, not a reproduction of anyone's results.

---

## 2. Timeline (all dates 2026 unless noted)

| Date (UTC+8) | Event | Status |
| --- | --- | --- |
| 2022-02 | LeCun publishes *A Path Towards Autonomous Machine Intelligence*, proposing JEPA | paper (public) |
| 2026-07-28 | **INTACT** preprint: Sun Junhan (first author), with Hao Zhao (Tsinghua) and Guofeng Zhang (Zhejiang University) — *Isomorphic Intent-to-Action Learning for Search-Free World Models* | arXiv preprint + code (public) |
| 2026-11-16 | **SADL** (*Supply And Demand Loss*) preprint submitted to arXiv by the same group; revised 2026-12-17 without result changes | arXiv preprint + code (public) |
| 2026-12-13 (night) | Sun posts on X: "I have completely solved JEPA", "a new era — the multimodal era — is coming", "I will open-source it"; ~40 minutes later adds "the real AI revolution is coming, LLMs really took the wrong path" | personal social-media claim |
| 2026-12-14 | LeCun replies under the post (eyes emoji), later "we shall see / let's wait and see" in substance; also notes ~4,400 JEPA-related papers in four years (as quoted by Chinese media) | social-media reply |
| 2026-12-14 | A separate team publishes **360°-JEPA** (*Latent Prediction Is All You Need*) on panoramic images; tops Hugging Face daily papers; later releases code, weights, benchmark | public preprint + code (not a verification of the claim) |
| 2026-12-16 | Tianhao Chen posts a preprint with counterexamples (partly formalised in Lean 4): even without collapse and even at the global optimum of a JEPA-style objective, a model can drop the information a downstream task needs | arXiv preprint |
| 2026-12-17 | SADL arXiv revision: clarifies joint vs single-task protocol and learning-rate schedule; results unchanged | arXiv revision |
| 2026-12-23 (evening) | Sun posts real-robot videos of **INTACT-Zero**: ~18 M parameters, 500–1,000 simulation trajectories per task, zero-shot transfer to real dual-arm robots; project page reports ~5 ms inference on a consumer RTX 5060 | demo videos + project page; training code and weights *not* published as of reports on 12-24 |
| 2026-12-24 | Chinese press (e.g. *National Business Daily* interview with the 360°-JEPA first author) summarises the state: the "completely solved JEPA" claim still has no accompanying paper or official code | press report |

## 3. What the earlier papers actually reported

These are the only technically detailed public artifacts behind the claim.

- **INTACT** proposes learning to map a current observation plus a goal
  observation directly to an action, instead of sampling many candidate
  actions and scoring them with a world model. Reported numbers: 95.61% mean
  direct-control success across four visual control tasks after one epoch;
  ~4.8 ms per plan in PushT vs ~1.48 s for cross-entropy-method search
  (~300× faster); on a real dual-arm bell-pressing task, 24/40 successful
  presses after training on 16,000 simulated trajectories.
- **SADL** targets representation collapse (the encoder mapping different
  inputs to nearly identical embeddings). In one four-task joint-training
  experiment across 10 random seeds, the baseline showed collapse in 5 seeds
  and "degraded" behaviour in the other 5; with SADL all 10 seeds trained
  normally (per the paper's own criterion, as reported).

Both are specific results under specific conditions. They are not the
"completely solved JEPA" claim, which is about a broader class of methods.

## 4. Verified / claimed / open

| Item | Status |
| --- | --- |
| INTACT and SADL preprints, code, and the numbers above | Public, but self-reported; not independently audited here |
| SADL reducing collapse in its reported 10-seed setting | Public result, narrow scope |
| "Completely solved JEPA" | Claim only — no paper, code or benchmark tied to this statement had appeared as of 2026-12-24 reporting |
| INTACT-Zero demo videos on real arms | Public videos + project page; training code and weights not released as of 2026-12-24 reports |
| Counterexample: no collapse ≠ useful representation | Public preprint (Tianhao Chen, 2026-12-16), partly machine-checked |
| "LLMs took the wrong path" | Opinion, not a testable result |

## 5. Why this repository includes a JEPA sandbox

`jpeg_atlas.jepa` turns the conceptual question into something runnable on a
laptop in seconds:

1. **Data** — 2×2 grids of 8×8 blocks; all four blocks carry one of eight
   texture classes, but each block has its own random phase. Predicting the
   masked block's *pixels* is impossible; predicting its *class* from the
   visible blocks is trivial. That is exactly the regime where latent
   prediction (rather than pixel reconstruction) is supposed to help.
2. **Model** — an online encoder, an EMA target encoder and a predictor
   (two-layer tanh MLPs, hand-written back-propagation), trained to predict
   the target embedding of the masked block from the visible blocks.
3. **Diagnostics** — effective rank and per-dimension std of embeddings, and a
   closed-form ridge probe that asks whether class information is linearly
   readable from the embeddings.

The experiment compares `prediction_only` with regularised variants
(VICReg-style variance/covariance terms, plus a simplified "supply–demand"
spread penalty inspired by the public description of SADL — our own
formulation, not a reproduction). Results in this sandbox are reported by
`benchmarks/run_jepa_bench.py`.

What the sandbox is designed to show with numbers is the same caveat the
12-16 counterexample makes formally: **anti-collapse regularisation changes
the geometry of embeddings (rank, variance), but keeping embeddings spread
out is not the same as making them useful.** In our runs the regularised
encoders keep a higher effective rank and larger embedding std than
prediction-only training, while linear probe accuracy only moves by a couple
of points and stays far from the teacher's 100% — a useful reminder not to
read "no collapse" as "solved".

## 6. Caveats about these notes

- The timeline is assembled from public press reports (Chinese technology
  media, 2026-12-14 to 2026-12-24), X posts as quoted in those reports, and
  arXiv metadata. Numbers quoted from the papers are as reported; they were
  not re-run for this note.
- Social-media statements by definition are not peer-reviewed. Nothing in
  this document should be read as a judgement on the researchers' work —
  only as a map of what exists in public.
- Names and dates follow the sources; where sources disagreed on details
  (e.g. exact wording of a reply), the note paraphrases in substance.

## 7. Sources

- ITU-T Recommendation T.81 / ISO/IEC 10918-1, *Digital compression and
  coding of continuous-tone still images* (JPEG specification).
- Y. LeCun, *A Path Towards Autonomous Machine Intelligence*, 2022.
- *Isomorphic Intent-to-Action Learning for Search-Free World Models*
  (INTACT), arXiv, 2026-07-28.
- *Supply And Demand Loss* (SADL), arXiv, submitted 2026-11-16, revised 2026-12-17.
- *360°-JEPA: Latent Prediction Is All You Need*, arXiv, 2026-12-14.
- Tianhao Chen, counterexample preprint, arXiv, 2026-12-16.
- 中国青年报 / 虎嗅 / 每日经济新闻 / 36氪 / 网易科技 coverage, 2026-12-14 … 2026-12-24
  (interviews, timeline and reported numbers).
