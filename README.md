# jpeg-atlas

**From-scratch JPEG in pure Python + NumPy.** A spec-faithful baseline codec, a
lossless DCT-domain transform engine, forensic analysis tools, quality metrics
and a small JEPA-style latent-prediction sandbox on JPEG blocks.

> **Version:** 0.8.0 — codec, lossless transforms, quality metrics, forensics,
> JEPA sandbox, CLI, benchmarks, generated report and a single-file HTML lab.
> Next: full documentation and the 1.0 release.

> **Naming note.** JEPA (*Joint Embedding Predictive Architecture*, LeCun 2022)
> is not JPEG (*Joint Photographic Experts Group*). The December 2026 Zhejiang
> University story making the rounds is about JEPA. See
> [docs/research/zju-jepa-and-jpeg.md](docs/research/zju-jepa-and-jpeg.md) for
> a sourced timeline of that story and what the sandbox in `jpeg_atlas.jepa`
> does (and does not) claim.

---

## Why

JPEG is the most deployed image format in history, and almost nobody who uses
it has written one. `jpeg-atlas` writes it from the specification:

- **no image library in the codec path** — the baseline encoder/decoder are
  built from the ITU-T T.81 tables, equations and bit-level rules directly on
  NumPy arrays;
- **Pillow is a test oracle, not a dependency** — interoperability is checked
  against libjpeg (pixel deltas within rounding of the IDCT / colour
  conversion, byte streams mutually decodable);
- **coefficients are first-class** — parsing gives you quantised DCT blocks,
  not pixels, so the same engine drives lossless transforms, forensics and the
  JEPA experiments.

## What is inside (v0.1.0)

| Module | Contents |
| --- | --- |
| `jpeg_atlas.core.tables` | Zigzag scan order, Annex K.1 quantisation tables, Annex K.3 Huffman tables (BITS/HUFFVAL) |
| `jpeg_atlas.core.dct` | Orthonormal 8×8 DCT-II / IDCT-III, round-half-away quantisation, dequantisation |
| `jpeg_atlas.core.bitstream` | MSB-first bit writer/reader with 0xFF stuffing, fill bytes, restart-marker consumption |
| `jpeg_atlas.core.huffman` | Canonical Huffman code construction, DHT serialisation/parsing, symbol coding |
| `jpeg_atlas.core.markers` | Marker constants, segment builder, segment iterator |
| `jpeg_atlas.core.color` | JFIF RGB ↔ YCbCr (full range) |
| `jpeg_atlas.core.entropy` | Block-level DC/AC entropy coding (amplitude categories, ZRL, EOB) |
| `jpeg_atlas.core.encoder` | Baseline sequential encoder: RGB/grey → JPEG, 4:4:4 … 4:1:1, IJG quality scale, restart intervals |
| `jpeg_atlas.core.decoder` | Baseline sequential decoder: JPEG → coefficients → pixels, bilinear/nearest upsampling |
| `jpeg_atlas.core.container` | `JpegFile` model, DQT/SOF/SOS/JFIF/Adobe parsers, lossless re-serialisation |
| `jpeg_atlas.transforms.lossless` | Lossless coefficient-domain flip / transpose / rotate / crop, DCT-domain transcoding (`transcode`) |
| `jpeg_atlas.quality.metrics` | MSE, RMSE, MAE, PSNR, SSIM, SSIM map, MS-SSIM |
| `jpeg_atlas.quality.scale` | IJG quality helpers, bits-per-pixel, compression ratio, table entropy/energy |
| `jpeg_atlas.forensics.qtables` | Quantisation-table estimation from pixels, IJG quality recovery |
| `jpeg_atlas.forensics.double_jpeg` | Benford first-digit statistics, periodic lattice-gap (comb) double-compression indicator |
| `jpeg_atlas.forensics.ela` | Error level analysis, blockiness profile, 8-pixel grid phase detection |
| `jpeg_atlas.forensics.metadata` | EXIF/TIFF parser (both byte orders), thumbnail extraction, lossless metadata stripping |
| `jpeg_atlas.jepa` | Masked DCT-block latent prediction sandbox: NumPy MLPs with manual gradients, EMA target encoder, VICReg/SADL-inspired anti-collapse terms, rank and probe diagnostics |
| `docs/research/zju-jepa-and-jpeg.md` | Sourced research notes on the December 2026 Zhejiang University "solved JEPA" story and the JEPA/JPEG distinction |
| `jpeg_atlas.cli` / `jpeg_atlas.pnm` | `jpeg-atlas` CLI (info, encode, decode, transform, crop, transcode, estimate, inspect, doublejpeg, ela, strip, jepa, demo) and dependency-free PNM I/O |
| `benchmarks/` | Codec, transform, forensics and JEPA benchmarks; `run_all.py` writes JSON results and `reports/report.md` |
| `jpeg_atlas.lab` | Single-file HTML dashboard (`reports/dashboard.html`) with hand-built SVG charts |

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

## Validation

```bash
python -m unittest discover -s tests -t . -v
```

49 tests cover table integrity, DCT identities (orthonormality, Parseval),
bit-level I/O, Huffman coding, encoder/decoder behaviour and interoperability
with libjpeg:

- our streams decode in Pillow and Pillow streams decode here, with mean
  absolute pixel difference ≈ 0.4/255 and max ≤ 2;
- PSNR of our decode matches Pillow's within 0.25 dB;
- coefficient-level round trips are bit-exact through the Huffman coder;
- restart intervals, greyscale, odd / 1-pixel dimensions and 4:4:4–4:1:1
  sampling are covered.

## Limits (honest scope)

- baseline sequential only (SOF0/SOF1); progressive streams are rejected with
  a clear error;
- 8-bit precision, 1 or 3 components;
- floats, not libjpeg's integer IDCT, so decodes agree to ±1–2 LSB. Chroma
  upsampling is bilinear on the integer-factor grid; 4:1:1 differs more from
  libjpeg's replication filter than 4:2:0/4:2:2 do.

## License

MIT — see [LICENSE](LICENSE).
