# Changelog

All notable changes to `jpeg-atlas` are documented here. The project follows
[Semantic Versioning](https://semver.org/) and keeps one section per release.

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
