# API reference

This is a high-level map of the public API. Docstrings in each module are the
authoritative, line-level reference; the tables below are for orientation.

## `jpeg_atlas` (top level)

| Symbol | Description |
| --- | --- |
| `encode(image, quality=75, subsampling="420", ...)` | uint8 RGB/grey → baseline JPEG bytes |
| `decode(data, upsample="bilinear")` | JPEG bytes → uint8 image array |
| `parse(data, strict=True)` | JPEG bytes → `JpegFile` |
| `reconstruct(jf)` | `JpegFile` → uint8 image array |

## `jpeg_atlas.core`

| Module | Key symbols |
| --- | --- |
| `tables` | `ZIGZAG`, `ZIGZAG_INV`, `STD_LUMA_QUANT`, `STD_CHROMA_QUANT`, `STANDARD_HUFFMAN` |
| `dct` | `dct_matrix`, `fdct`, `idct`, `round_half_away`, `quantize`, `dequantize` |
| `bitstream` | `BitWriter`, `BitReader` |
| `huffman` | `HuffmanTable`, `build_default_tables`, `canonical_codes` |
| `markers` | marker constants, `segment`, `next_marker`, `iter_segments`, `marker_name` |
| `color` | `rgb_to_ycbcr`, `ycbcr_to_rgb`, `rgb_to_y` |
| `entropy` | `amplitude_category`, `write_amplitude`, `read_amplitude`, `encode_block`, `decode_block` |
| `schema` | `Component`, `FrameInfo`, `SUBSAMPLING_PRESETS` |
| `encoder` | `encode`, `encode_coefficients`, `quality_scale`, `scale_quant_table`, `quality_from_tables`, `build_frame`, `quant_tables_for_quality` |
| `decoder` | `parse`, `decode`, `decode_scan`, `reconstruct`, `component_plane`, `upsample_plane`, `UnsupportedJPEGError` |
| `container` | `JpegFile`, `parse_dqt`, `parse_sof`, `parse_sos`, `parse_jfif`, `parse_adobe` |

## `jpeg_atlas.transforms`

| Symbol | Description |
| --- | --- |
| `flip_horizontal` / `flip_vertical` | lossless mirroring |
| `transpose` / `transverse` | lossless axis swap |
| `rotate_90` / `rotate_180` / `rotate_270` | lossless rotation |
| `crop(left, top, width, height)` | MCU-aligned lossless crop |
| `transcode(jf, quality=None, quant_tables=None)` | DCT-domain re-quantisation |
| `TransformError` | raised when a transform is not applicable |

## `jpeg_atlas.quality`

| Symbol | Description |
| --- | --- |
| `mse` / `rmse` / `mae` / `max_abs_diff` / `psnr` | point-wise distortion |
| `ssim` / `ssim_map` / `ms_ssim` / `downsample_2x` | structural similarity |
| `quality_scale` / `scale_quant_table` / `quality_from_tables` | IJG quality scale |
| `bits_per_pixel` / `compression_ratio` / `table_entropy` | rate helpers |

## `jpeg_atlas.forensics`

| Module | Key symbols |
| --- | --- |
| `qtables` | `estimate_quant_table`, `quality_from_estimated_table`, `table_match`, `estimate_quality`, `dct_coefficients`, `luma_plane` |
| `double_jpeg` | `benford_stats`, `comb_analysis`, `double_jpeg_report`, `detect_double_jpeg`, `DEFAULT_COMB_THRESHOLD` |
| `ela` | `ela_map`, `ela_image`, `ela_stats`, `blockiness_score`, `boundary_profile`, `estimate_block_grid` |
| `metadata` | `parse_exif`, `exif_thumbnail`, `metadata_report`, `strip_metadata`, `ExifError` |

## `jpeg_atlas.jepa`

| Module | Key symbols |
| --- | --- |
| `data` | `make_scenes`, `make_scene_dataset`, `blocks_to_dct_features`, `scene_statistics` |
| `model` | `JEPAConfig`, `train_jepa`, `embed_blocks`, `effective_rank`, `linear_probe`, `evaluate_model`, `evaluate_embeddings` |
| `experiment` | `VARIANTS`, `run_experiment`, `summarize`, `variant_config` |

## `jpeg_atlas.lab`

| Symbol | Description |
| --- | --- |
| `build_dashboard(results)` | benchmark results → self-contained HTML |
| `svg_line_chart` / `svg_bar_chart` / `svg_strip_plot` | hand-built chart builders |

## `jpeg_atlas.cli` / `jpeg_atlas.pnm`

| Symbol | Description |
| --- | --- |
| `cli.main(argv)` | command line entry point |
| `pnm.read_pnm` / `pnm.write_pnm` / `pnm.load_image` / `pnm.save_image` | PNM and Pillow-backed image I/O |
