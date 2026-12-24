# jpeg-atlas

**From-scratch JPEG in pure Python + NumPy** — a spec-faithful baseline codec,
a lossless DCT-domain transform engine, forensic analysis tools, quality
metrics, and a small JEPA-style latent-prediction sandbox on JPEG blocks.

[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-190%20passing-brightgreen.svg)](tests/)

> **Naming note.** JEPA (*Joint Embedding Predictive Architecture*, LeCun 2022)
> is not JPEG (*Joint Photographic Experts Group*). The December 2026 Zhejiang
> University story making the rounds is about JEPA. See
> [docs/research/zju-jepa-and-jpeg.md](docs/research/zju-jepa-and-jpeg.md) for
> a sourced timeline of that story and what `jpeg_atlas.jepa` does (and does
> not) claim.

---

## Why

JPEG is the most deployed image format in history, and almost nobody who uses
it has written one. `jpeg-atlas` writes it from the specification:

- **no image library in the codec path** — the baseline encoder/decoder are
  built from the ITU-T T.81 tables, equations and bit-level rules directly on
  NumPy arrays;
- **Pillow (libjpeg) is a test oracle, not a dependency** — interoperability is
  checked against it (pixel deltas within rounding of the IDCT/colour
  conversion, byte streams mutually decodable);
- **coefficients are first-class** — `parse()` gives you quantised DCT blocks,
  not pixels, so the same engine drives lossless transforms, forensics and the
  JEPA experiments.

## What is inside

| Module | Contents |
| --- | --- |
| `jpeg_atlas.core` | Baseline codec: DCT-II/III, quantisation, zigzag, canonical Huffman, 0xFF stuffing, restart markers, encoder, decoder, `JpegFile` container |
| `jpeg_atlas.transforms` | Lossless coefficient-domain flip / transpose / rotate / crop, DCT-domain `transcode` |
| `jpeg_atlas.quality` | PSNR / SSIM / MS-SSIM, IJG quality scale and rate helpers |
| `jpeg_atlas.forensics` | Quantisation-table estimation, double-JPEG indicators, ELA, block-grid detection, EXIF/TIFF parsing |
| `jpeg_atlas.jepa` | Masked DCT-block latent prediction sandbox with rank/collapse diagnostics |
| `jpeg_atlas.cli` / `jpeg_atlas.pnm` | `jpeg-atlas` command line interface and dependency-free PNM I/O |
| `jpeg_atlas.lab` | Single-file HTML dashboard (`reports/dashboard.html`) |
| `benchmarks/` | Codec / transform / forensics / JEPA benchmarks; `run_all.py` writes JSON + `reports/report.md` |

## Quick start

```python
import numpy as np
import jpeg_atlas as ja

data = ja.encode(image, quality=80, subsampling="420")   # numpy uint8 RGB -> bytes
img = ja.decode(data)                                     # bytes -> numpy uint8 RGB

jf = ja.parse(data)                                       # coefficients, tables, metadata
print(jf.summary())
blocks = jf.coefficients[0]                               # (ny, nx, 8, 8) quantised DCT blocks
```

```bash
pip install -e ".[dev]"
python -m jpeg_atlas demo
python -m jpeg_atlas encode in.ppm out.jpg --quality 80 --sampling 420
python -m jpeg_atlas info out.jpg
```

## Validation

```bash
python -m unittest discover -s tests -t . -v    # 190 tests
python benchmarks/run_all.py                     # benchmarks -> JSON + report + dashboard
```

Highlights from the committed benchmark run:

- our streams decode in Pillow and vice versa, with mean |diff| ≈ 0.44/255 and
  max ≤ 8; PSNR gap vs libjpeg is +0.03 dB on average;
- every lossless transform is **pixel-exact** against the numpy reference;
- quantisation tables are recovered from pixels with quality within ±1 in
  100% of the 30 benchmark cases;
- the double-JPEG lattice-gap indicator reaches ROC-AUC 0.978 on synthetic
  coarse-then-fine pairs (FPR 0 at the calibrated threshold).

## Documentation

- [docs/tutorials.md](docs/tutorials.md) — runnable walkthroughs for every layer.
- [docs/api.md](docs/api.md) — public API map.
- [docs/formulas.md](docs/formulas.md) — the exact mathematics implemented.
- [docs/adr/](docs/adr/) — architecture decision records.
- [docs/research/zju-jepa-and-jpeg.md](docs/research/zju-jepa-and-jpeg.md) — the JEPA/JPEG distinction and the 2026 story.
- [docs/ROADMAP.md](docs/ROADMAP.md) — what is planned.
- [CHANGELOG.md](CHANGELOG.md) — release history.

## Limits (honest scope)

- baseline sequential only (SOF0/SOF1); progressive streams are rejected with a
  clear error;
- 8-bit precision, 1 or 3 components;
- floats, not libjpeg's integer IDCT, so decodes agree to ±1–2 levels;
- the encoder emits Annex K example Huffman tables (optimised tables are on the
  roadmap).

## License

MIT — see [LICENSE](LICENSE).
