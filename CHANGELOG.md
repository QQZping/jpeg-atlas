# Changelog

All notable changes to `jpeg-atlas` are documented here. The project follows
[Semantic Versioning](https://semver.org/) and keeps one section per release.

## [1.0.0] - 2026-12-24

### Added
- Full documentation: `docs/tutorials.md`, `docs/api.md`, `docs/formulas.md`,
  `docs/adr/README.md` (six architecture decision records) and
  `docs/ROADMAP.md`.
- Rewritten README with a single consolidated feature table, validation
  highlights and documentation index.

### Notes
- 1.0.0 marks a stable public API for the `core`, `transforms`, `quality`,
  `forensics`, `jepa`, `cli` and `lab` modules. Progressive JPEG, arithmetic
  coding and optimised Huffman tables remain future work (see `docs/ROADMAP.md`).

## [0.8.0] - 2026-12-24

### Added
- `jpeg_atlas.lab`: `build_dashboard()` renders the benchmark results into a
  single self-contained HTML file with hand-built SVG line/bar/strip charts,
  six sections and a sourced timeline of the 2026 ZJU story.
- `reports/dashboard.html`: committed build of the full benchmark run
  (no external assets, fonts or scripts).
- 14 lab/chart tests (190 total).

## [0.7.0] - 2026-12-24

### Added
- `benchmarks/run_codec_bench.py`: 60-case rate-distortion sweep against
  libjpeg/Pillow (size ratio, PSNR gap, pixel agreement, timings).
- `benchmarks/run_transform_bench.py`: lossless transform exactness, speed-up
  and generation-loss comparison against the pixel re-encoding route.
- `benchmarks/run_forensics_bench.py`: quantisation-table recovery rates,
  double-JPEG FPR/TPR/ROC-AUC, block-grid detection accuracy.
- `benchmarks/run_jepa_bench.py`: 5-seed collapse experiment.
- `benchmarks/run_all.py`: runs everything, writes
  `benchmarks/results/*.json` and `reports/report.md`.
- Committed full-run results under `benchmarks/results/` and `reports/report.md`.

## [0.6.0] - 2026-12-24

### Added
- `jpeg_atlas.cli`: `jpeg-atlas` command line interface with subcommands
  `info`, `decode`, `encode`, `transform`, `crop`, `transcode`, `estimate`,
  `inspect`, `doublejpeg`, `ela`, `strip`, `jepa`, `report` and `demo`.
- `jpeg_atlas.pnm`: dependency-free PNM (P5/P6) reader/writer; PNG/BMP via
  Pillow when installed.
- `__main__.py` entry point and the `jpeg-atlas` console script.
- 20 cli/PNM tests (176 total).

## [0.5.0] - 2026-12-24

### Added
- `jpeg_atlas.jepa.data`: synthetic 8x8 DCT-block scenes (4 blocks, 8 texture
  classes, independent per-block phase), DCT feature extraction, larger scene
  dataset for the lab.
- `jpeg_atlas.jepa.model`: NumPy-only two-layer MLPs with hand-derived
  back-propagation, EMA target encoder, predictor, Adam, VICReg-style
  variance/covariance gradients, a supply-demand inspired ("SADL-influenced")
  spread penalty, effective rank and ridge linear probe.
- `jpeg_atlas.jepa.experiment`: reproducible multi-seed comparison of four
  training variants with per-seed history and aggregated summaries.
- `docs/research/zju-jepa-and-jpeg.md`: research notes on the December 2026
  Zhejiang University "solved JEPA" story — timeline, what is verified vs
  claimed, why JEPA is not JPEG, and how the sandbox relates to it.
- 22 tests including finite-difference gradient checks for the MLP and every
  regulariser term.

## [0.4.0] - 2026-12-24

### Added
- `jpeg_atlas.forensics.qtables`: per-position quantisation-table estimation
  from decoded pixels, IJG quality recovery, table match statistics.
- `jpeg_atlas.forensics.double_jpeg`: Benford first-digit statistics and a
  periodic lattice-gap ("comb") detector for coarse-then-fine double
  compression, with a calibrated threshold and supporting sample counts.
- `jpeg_atlas.forensics.ela`: error level analysis map/image/stats, blocking
  grid phase estimation, blockiness metrics.
- `jpeg_atlas.forensics.metadata`: EXIF/TIFF reader for both byte orders
  (IFD0, Exif sub-IFD, IFD1 thumbnail), metadata report, lossless metadata
  stripping.
- 29 additional tests, including a hand-built EXIF fixture in little and big
  endian.

### Notes
- Double-JPEG detection is documented as a calibrated indicator, not proof:
  re-saving at the same quality is idempotent and leaves no lattice gap.

## [0.3.0] - 2026-12-24

### Added
- `jpeg_atlas.quality.metrics`: MSE / RMSE / MAE / PSNR, SSIM (11x11 Gaussian
  window, sample covariance), MS-SSIM over a dyadic pyramid.
- `jpeg_atlas.quality.scale`: IJG quality scale helpers, quality estimation
  from a parsed file, bits-per-pixel, compression ratio, table entropy/energy.
- 25 additional tests, including a naive nested-loop SSIM reference used to
  validate the vectorised implementation.

### Notes
- SSIM is validated against a direct, unoptimised implementation written in
  the test-suite (`tests/test_quality.py::_naive_ssim_single`).

## [0.2.0] - 2026-12-24

### Added
- `jpeg_atlas.transforms.lossless`: lossless DCT-domain transforms —
  `flip_horizontal`, `flip_vertical`, `transpose`, `transverse`, `rotate_90`,
  `rotate_180`, `rotate_270`, `crop` and `transcode`.
- Geometry validation (`TransformError`) requiring MCU-perfect dimensions for
  geometric transforms and MCU-aligned rectangles for cropping.
- 31 additional tests: pixel-exact equivalence with `numpy.rot90`/flips/slices,
  quantisation-table transposition, 4x rotate identity, metadata preservation.

### Notes
- Transposing an image also transposes its quantisation tables, because the
  Annex K luma table is asymmetric.

## [0.1.0] - 2026-12-24

### Added
- `jpeg_atlas.core.tables`: zigzag order, Annex K quantisation and Huffman tables.
- `jpeg_atlas.core.dct`: orthonormal 8×8 DCT-II / IDCT-III, JPEG rounding, quantisation.
- `jpeg_atlas.core.bitstream`: bit writer/reader with 0xFF stuffing, marker
  detection and restart-marker handling.
- `jpeg_atlas.core.huffman`: canonical Huffman codes, DHT payload parsing/writing.
- `jpeg_atlas.core.entropy`: DC difference / AC run-length block coding.
- `jpeg_atlas.core.encoder`: baseline sequential encoder with IJG quality scale,
  4:4:4/4:2:2/4:2:0/4:4:0/4:1:1 sampling, restart intervals, greyscale.
- `jpeg_atlas.core.decoder`: baseline sequential decoder with coefficient access,
  restart intervals, bilinear/nearest upsampling.
- `jpeg_atlas.core.container`: `JpegFile` model, segment parsers, lossless
  re-serialisation.
- 49 unit tests including libjpeg interoperability through Pillow.
