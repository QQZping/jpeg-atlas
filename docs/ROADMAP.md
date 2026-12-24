# Roadmap

Releases are cut on `main` from `release/*` branches; `develop` is the
integration line. Priorities are indicative, not commitments.

## Shipped

- **v0.1.0** — baseline codec: DCT, quantisation, Huffman, encoder/decoder, container.
- **v0.2.0** — lossless DCT-domain transforms and transcoding.
- **v0.3.0** — quality metrics (PSNR, SSIM, MS-SSIM) and quality scale.
- **v0.4.0** — forensics: table estimation, double-JPEG, ELA, EXIF.
- **v0.5.0** — JEPA-style sandbox and research notes.
- **v0.6.0** — command line interface and PNM I/O.
- **v0.7.0** — benchmarks and the generated Markdown report.
- **v0.8.0** — single-file HTML lab dashboard.
- **v1.0.0** — full documentation, ADRs, formula notes, API reference, tutorials.

## Planned

### Near term (1.x)

- **Progressive JPEG** decoding (SOF2) — currently rejected with a clear error;
  a progressive → baseline conversion path via coefficient accumulation.
- **Arithmetic coding** (Annex G) as an optional entropy backend, behind the
  existing bitstream interface.
- **Lossless JPEG** (SOF3) mode for completeness.
- **Optimised Huffman tables** computed from per-image symbol statistics
  (the encoder currently emits the Annex K example tables).
- **4-component CMYK/YCCK** decoding with Adobe APP14 transform handling.

### Medium term

- A C-accelerated DCT backend (optional, with a pure-NumPy fallback) to close
  the speed gap to libjpeg while keeping the reference path intact.
- More forensic tools: JPEG ghost detection, resampling-grid detection,
  Exif-GPS parsing into structured output.

### Research / exploratory

- Extend the JEPA sandbox to real JPEG coefficient blocks (not just synthetic
  textures) and compare latent vs pixel prediction on a small natural-image
  dataset — still explicitly a sandbox, not a reproduction of any published
  method.

### Explicitly out of scope

- Reaching libjpeg speed parity in pure Python (the point is clarity, not
  throughput).
- Serving as a drop-in replacement for Pillow's JPEG support.
- Verifying or refuting the December 2026 "solved JEPA" claims — see
  `docs/research/zju-jepa-and-jpeg.md`.
