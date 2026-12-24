# jpeg-atlas benchmark report

_Generated 2026-12-24 14:13 UTC by `benchmarks/run_all.py` (full run)._

| component | version |
| --- | --- |
| jpeg_atlas | 0.7.0 |
| python | 3.13.12 |
| numpy | 2.5.5 |
| pillow | 13.0.0 |
| platform | Linux-7.0.0-48-generic-x86_64-with-glibc2.43 |

## 1. Baseline codec vs libjpeg (Pillow)

- Cases: 60 (two synthetic images x three subsampling modes x ten qualities).
- Compressed size ratio (ours / Pillow): mean **0.997** (range 0.979 .. 1.001).
- PSNR gap (ours - Pillow): mean **+0.035 dB**, largest absolute gap 0.107 dB.
- Our decode vs Pillow's decode of the same stream: mean |diff| **0.437**, max |diff| **8** (8-bit levels).
- Pure-Python/NumPy speed: encode 8.2 ms, decode 9.5 ms per image on average.

| image | sub | q | bytes ours | bytes PIL | size ratio | PSNR ours | PSNR PIL | SSIM ours | max diff | mean diff | enc ms | dec ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photo_128x160 | 444 | 10 | 1598 | 1598 | 1 | 28.62 | 28.639 | 0.696 | 2 | 0.358 | 9.243 | 6.298 |
| photo_128x160 | 444 | 20 | 1978 | 1979 | 0.999 | 32.419 | 32.379 | 0.81 | 2 | 0.376 | 10.298 | 7.339 |
| photo_128x160 | 444 | 30 | 2246 | 2247 | 1 | 33.79 | 33.763 | 0.837 | 2 | 0.412 | 9.664 | 7.716 |
| photo_128x160 | 444 | 40 | 2489 | 2490 | 1 | 34.428 | 34.372 | 0.85 | 2 | 0.399 | 10.226 | 8.127 |
| photo_128x160 | 444 | 50 | 2779 | 2786 | 0.997 | 34.825 | 34.773 | 0.857 | 2 | 0.404 | 10.172 | 8.279 |
| photo_128x160 | 444 | 60 | 3108 | 3124 | 0.995 | 35.182 | 35.125 | 0.864 | 2 | 0.402 | 10.757 | 9.184 |
| photo_128x160 | 444 | 70 | 3613 | 3637 | 0.993 | 35.549 | 35.489 | 0.871 | 2 | 0.4 | 11.088 | 10.208 |
| photo_128x160 | 444 | 80 | 4649 | 4680 | 0.993 | 35.94 | 35.879 | 0.88 | 2 | 0.395 | 12.114 | 12.071 |
| photo_128x160 | 444 | 90 | 7150 | 7257 | 0.985 | 36.549 | 36.469 | 0.894 | 2 | 0.397 | 14.611 | 17.028 |
| photo_128x160 | 444 | 95 | 13567 | 13856 | 0.979 | 37.432 | 37.353 | 0.92 | 2 | 0.402 | 19.791 | 28.607 |
| photo_128x160 | 422 | 10 | 1390 | 1390 | 1 | 28.391 | 28.4 | 0.713 | 2 | 0.422 | 6.848 | 5.612 |
| photo_128x160 | 422 | 20 | 1673 | 1673 | 1 | 31.645 | 31.598 | 0.804 | 3 | 0.459 | 7.116 | 6.157 |
| photo_128x160 | 422 | 30 | 1930 | 1931 | 0.999 | 33.291 | 33.24 | 0.833 | 3 | 0.485 | 7.235 | 6.616 |
| photo_128x160 | 422 | 40 | 2155 | 2159 | 0.998 | 34.093 | 34.024 | 0.846 | 3 | 0.477 | 7.449 | 6.915 |
| photo_128x160 | 422 | 50 | 2384 | 2387 | 0.999 | 34.612 | 34.537 | 0.856 | 2 | 0.466 | 7.749 | 7.458 |
| photo_128x160 | 422 | 60 | 2652 | 2662 | 0.996 | 34.948 | 34.873 | 0.861 | 3 | 0.473 | 7.894 | 7.829 |
| photo_128x160 | 422 | 70 | 3061 | 3079 | 0.994 | 35.329 | 35.252 | 0.868 | 3 | 0.476 | 8.411 | 8.316 |
| photo_128x160 | 422 | 80 | 3827 | 3854 | 0.993 | 35.709 | 35.617 | 0.876 | 3 | 0.477 | 8.803 | 10.036 |
| photo_128x160 | 422 | 90 | 5739 | 5811 | 0.988 | 36.203 | 36.101 | 0.886 | 3 | 0.476 | 10.856 | 13.808 |
| photo_128x160 | 422 | 95 | 9272 | 9356 | 0.991 | 36.609 | 36.502 | 0.899 | 2 | 0.476 | 13.885 | 20.037 |
| photo_128x160 | 420 | 10 | 1255 | 1255 | 1 | 27.818 | 27.818 | 0.726 | 2 | 0.425 | 5.28 | 4.724 |
| photo_128x160 | 420 | 20 | 1461 | 1461 | 1 | 30.915 | 30.879 | 0.799 | 2 | 0.443 | 5.999 | 5.452 |
| photo_128x160 | 420 | 30 | 1646 | 1648 | 0.999 | 32.562 | 32.514 | 0.827 | 2 | 0.456 | 5.903 | 5.58 |
| photo_128x160 | 420 | 40 | 1827 | 1833 | 0.997 | 33.533 | 33.474 | 0.844 | 2 | 0.458 | 5.932 | 5.733 |
| photo_128x160 | 420 | 50 | 2014 | 2019 | 0.998 | 34.274 | 34.224 | 0.856 | 2 | 0.451 | 6.143 | 6.019 |
| photo_128x160 | 420 | 60 | 2238 | 2248 | 0.996 | 34.755 | 34.684 | 0.863 | 3 | 0.453 | 6.561 | 6.63 |
| photo_128x160 | 420 | 70 | 2587 | 2607 | 0.992 | 35.155 | 35.09 | 0.868 | 2 | 0.453 | 6.909 | 7.413 |
| photo_128x160 | 420 | 80 | 3261 | 3286 | 0.992 | 35.564 | 35.49 | 0.874 | 2 | 0.449 | 7.534 | 8.409 |
| photo_128x160 | 420 | 90 | 4956 | 5031 | 0.985 | 36.013 | 35.927 | 0.883 | 2 | 0.452 | 8.929 | 12.044 |
| photo_128x160 | 420 | 95 | 7924 | 8006 | 0.99 | 36.33 | 36.257 | 0.893 | 2 | 0.45 | 11.704 | 17.447 |
| texture_96x128 | 444 | 10 | 1587 | 1586 | 1.001 | 23.683 | 23.678 | 0.49 | 3 | 0.386 | 6.129 | 4.56 |
| texture_96x128 | 444 | 20 | 2152 | 2156 | 0.998 | 25.543 | 25.533 | 0.561 | 2 | 0.406 | 6.284 | 5.618 |
| texture_96x128 | 444 | 30 | 2630 | 2632 | 0.999 | 26.304 | 26.297 | 0.597 | 2 | 0.401 | 6.863 | 6.376 |
| texture_96x128 | 444 | 40 | 3063 | 3069 | 0.998 | 26.623 | 26.616 | 0.619 | 2 | 0.402 | 7.077 | 7.32 |
| texture_96x128 | 444 | 50 | 3443 | 3442 | 1 | 26.882 | 26.878 | 0.633 | 2 | 0.4 | 7.542 | 7.871 |
| texture_96x128 | 444 | 60 | 3871 | 3880 | 0.998 | 27.041 | 27.032 | 0.648 | 2 | 0.394 | 7.744 | 8.716 |
| texture_96x128 | 444 | 70 | 4516 | 4522 | 0.999 | 27.239 | 27.23 | 0.67 | 2 | 0.397 | 8.356 | 10.2 |
| texture_96x128 | 444 | 80 | 6214 | 6238 | 0.996 | 27.584 | 27.573 | 0.725 | 2 | 0.392 | 10.345 | 12.963 |
| texture_96x128 | 444 | 90 | 11337 | 11407 | 0.994 | 30.242 | 30.22 | 0.879 | 2 | 0.395 | 14.782 | 23.229 |
| texture_96x128 | 444 | 95 | 16514 | 16573 | 0.996 | 35.87 | 35.819 | 0.964 | 2 | 0.39 | 20.999 | 33.696 |
| texture_96x128 | 422 | 10 | 1357 | 1357 | 1 | 23.277 | 23.273 | 0.476 | 3 | 0.431 | 4.156 | 3.772 |
| texture_96x128 | 422 | 20 | 1793 | 1795 | 0.999 | 24.997 | 24.987 | 0.538 | 3 | 0.478 | 4.711 | 4.608 |
| texture_96x128 | 422 | 30 | 2143 | 2143 | 1 | 25.772 | 25.759 | 0.57 | 3 | 0.478 | 5.042 | 5.219 |
| texture_96x128 | 422 | 40 | 2485 | 2487 | 0.999 | 26.11 | 26.095 | 0.59 | 3 | 0.481 | 5.398 | 5.862 |
| texture_96x128 | 422 | 50 | 2797 | 2793 | 1.001 | 26.365 | 26.355 | 0.605 | 3 | 0.478 | 5.827 | 6.373 |
| texture_96x128 | 422 | 60 | 3128 | 3135 | 0.998 | 26.574 | 26.569 | 0.62 | 3 | 0.473 | 5.814 | 7.026 |
| texture_96x128 | 422 | 70 | 3662 | 3662 | 1 | 26.812 | 26.799 | 0.641 | 3 | 0.482 | 6.329 | 8.325 |
| texture_96x128 | 422 | 80 | 4721 | 4723 | 1 | 27.056 | 27.042 | 0.676 | 3 | 0.477 | 7.236 | 10.207 |
| texture_96x128 | 422 | 90 | 7699 | 7748 | 0.994 | 28.064 | 28.046 | 0.763 | 3 | 0.473 | 9.979 | 15.99 |
| texture_96x128 | 422 | 95 | 11184 | 11221 | 0.997 | 29.552 | 29.533 | 0.832 | 2 | 0.477 | 13.616 | 22.623 |
| texture_96x128 | 420 | 10 | 1233 | 1234 | 0.999 | 22.522 | 22.52 | 0.47 | 3 | 0.434 | 3.411 | 3.152 |
| texture_96x128 | 420 | 20 | 1560 | 1566 | 0.996 | 24.58 | 24.579 | 0.529 | 8 | 0.444 | 3.648 | 3.871 |
| texture_96x128 | 420 | 30 | 1855 | 1856 | 0.999 | 25.278 | 25.268 | 0.557 | 2 | 0.439 | 4.034 | 4.396 |
| texture_96x128 | 420 | 40 | 2147 | 2151 | 0.998 | 25.769 | 25.76 | 0.58 | 3 | 0.441 | 4.633 | 4.978 |
| texture_96x128 | 420 | 50 | 2408 | 2414 | 0.998 | 26.059 | 26.047 | 0.593 | 2 | 0.44 | 4.579 | 5.434 |
| texture_96x128 | 420 | 60 | 2688 | 2690 | 0.999 | 26.213 | 26.2 | 0.605 | 2 | 0.436 | 4.899 | 6.011 |
| texture_96x128 | 420 | 70 | 3152 | 3157 | 0.998 | 26.446 | 26.435 | 0.625 | 2 | 0.441 | 5.27 | 7.064 |
| texture_96x128 | 420 | 80 | 4121 | 4126 | 0.999 | 26.742 | 26.735 | 0.661 | 2 | 0.44 | 6.042 | 8.708 |
| texture_96x128 | 420 | 90 | 6187 | 6211 | 0.996 | 27.395 | 27.385 | 0.716 | 2 | 0.445 | 8.179 | 12.795 |
| texture_96x128 | 420 | 95 | 8796 | 8836 | 0.995 | 28.213 | 28.202 | 0.764 | 2 | 0.439 | 10.578 | 17.659 |

## 2. Lossless DCT-domain transforms

- Cases: 24 (2 sampling presets x 2 qualities x 6 transforms).
- Pixel-exact against the equivalent numpy operation in **24** cases (`all_exact = True`).
- Lossless route: **18.5 ms** mean vs pixel decode+transform+re-encode **21.7 ms** -> speed-up **1.2x** (min 1.1x).
- Output size relative to input: **0.997** lossless vs **0.998** for the re-encoding baseline.
- Generation loss: the lossless route is bit-exact; the decode+transform+re-encode route is also exact in **25%** of cases (4:4:4, where re-encoding reproduces the same quantised blocks) and drifts to **54.30 dB** mean PSNR in the rest (worst 50.38 dB, max pixel change 3 levels).

| sub | q | op | exact | lossless ms | pixel route ms | speed-up | size ratio | pixel route PSNR (dB) | pixel route max diff |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 444 | 75 | flip-h | True | 19.13 | 22.308 | 1.166 | 0.999 | inf | 0 |
| 444 | 75 | flip-v | True | 18.761 | 21.56 | 1.149 | 0.999 | inf | 0 |
| 444 | 75 | transpose | True | 18.79 | 21.699 | 1.155 | 0.983 | 52.858 | 3 |
| 444 | 75 | rotate90 | True | 19.059 | 21.919 | 1.15 | 0.983 | 52.858 | 3 |
| 444 | 75 | rotate180 | True | 19.106 | 21.512 | 1.126 | 0.999 | inf | 0 |
| 444 | 75 | rotate270 | True | 18.945 | 21.882 | 1.155 | 0.983 | 52.858 | 3 |
| 444 | 90 | flip-h | True | 27.528 | 30.276 | 1.1 | 1 | inf | 0 |
| 444 | 90 | flip-v | True | 27.628 | 30.502 | 1.104 | 1.001 | inf | 0 |
| 444 | 90 | transpose | True | 27.178 | 30.845 | 1.135 | 0.993 | 51.325 | 3 |
| 444 | 90 | rotate90 | True | 27.546 | 30.703 | 1.115 | 0.992 | 51.325 | 3 |
| 444 | 90 | rotate180 | True | 27.635 | 30.041 | 1.087 | 1.001 | inf | 0 |
| 444 | 90 | rotate270 | True | 27.449 | 30.395 | 1.107 | 0.993 | 51.325 | 3 |
| 420 | 75 | flip-h | True | 10.749 | 14.142 | 1.316 | 1.001 | 63.708 | 2 |
| 420 | 75 | flip-v | True | 10.863 | 14.344 | 1.32 | 0.999 | 63.708 | 2 |
| 420 | 75 | transpose | True | 10.832 | 13.983 | 1.291 | 1.002 | 52.575 | 3 |
| 420 | 75 | rotate90 | True | 10.886 | 14.564 | 1.338 | 1.004 | 52.575 | 3 |
| 420 | 75 | rotate180 | True | 10.888 | 14.211 | 1.305 | 1 | 63.708 | 2 |
| 420 | 75 | rotate270 | True | 10.908 | 14.218 | 1.303 | 1.004 | 52.575 | 3 |
| 420 | 90 | flip-h | True | 16.819 | 20.007 | 1.19 | 1 | 54.94 | 3 |
| 420 | 90 | flip-v | True | 16.808 | 20.342 | 1.21 | 1.001 | 54.94 | 3 |
| 420 | 90 | transpose | True | 16.789 | 19.764 | 1.177 | 0.998 | 50.385 | 3 |
| 420 | 90 | rotate90 | True | 16.901 | 20.544 | 1.216 | 0.999 | 50.385 | 3 |
| 420 | 90 | rotate180 | True | 16.776 | 19.826 | 1.182 | 1 | 54.94 | 3 |
| 420 | 90 | rotate270 | True | 16.855 | 20.126 | 1.194 | 0.998 | 50.376 | 3 |

## 3. Forensics

### 3.1 Quantisation-table estimation from decoded pixels

- Cases: 30 (3 seeds x 2 subsampling modes x 5 qualities).
- Table positions recovered: mean **34.8/64**; exact entries **99.9%**; within +-1 at least **98.4%**.
- Estimated IJG quality: exact in **90.0%** of cases, within +-1 in **100.0%**, mean |error| 0.10, max 1.

| sub | q | known | exact rate | within-1 rate | quality est mean | |d quality| mean |
| --- | --- | --- | --- | --- | --- | --- |
| 420 | 30 | 9 | 1 | 1 | 30 | 0 |
| 420 | 50 | 18 | 1 | 1 | 49.667 | 0.333 |
| 420 | 70 | 25 | 1 | 1 | 70 | 0 |
| 420 | 85 | 50.333 | 1 | 1 | 85 | 0 |
| 420 | 95 | 64 | 1 | 1 | 95 | 0 |
| 444 | 30 | 10.333 | 1 | 1 | 30 | 0 |
| 444 | 50 | 17.333 | 1 | 1 | 49.333 | 0.667 |
| 444 | 70 | 27 | 1 | 1 | 70 | 0 |
| 444 | 85 | 63.333 | 0.995 | 0.995 | 85 | 0 |
| 444 | 95 | 64 | 1 | 1 | 95 | 0 |

### 3.2 Double-JPEG lattice-gap indicator

- Threshold (calibrated on this bench): **2.20**; single-compressed images: 15, coarse-then-fine double-compressed: 24.
- False-positive rate on singles: **0.0%** (max single score 1.57); true-positive rate on doubles: **95.8%**; ROC-AUC **0.978**.

| pair (q1 -> q2) | mean score | flagged |
| --- | --- | --- |
| 40 -> 85 | 5.58 | 3/3 |
| 45 -> 80 | 5.05 | 3/3 |
| 50 -> 90 | 9.43 | 3/3 |
| 55 -> 95 | 12.00 | 2/3 |
| 60 -> 90 | 7.95 | 3/3 |
| 65 -> 88 | 4.29 | 3/3 |
| 70 -> 85 | 3.05 | 3/3 |
| 70 -> 92 | 6.32 | 3/3 |

### 3.3 Block grid and blockiness

- Blockiness (boundary / interior gradient ratio): JPEG-decoded **1.319** vs original **0.997**.
- Block-grid phase detection: aligned images **100%**, cropped images **100%** correct.

## 4. JEPA-style latent prediction sandbox

- Setup: 5 seeds x 2048 scenes x 300 steps, 8 texture classes; 16-dim embeddings; phase-randomised blocks (pixels unpredictable, class predictable).

| variant | effective rank (of 16) | feature std | pred MSE | probe (scene mean) | probe (context) | probe (predictor) | initial probe |
| --- | --- | --- | --- | --- | --- | --- | --- |
| prediction_only | 10.01 +- 0.45 | 0.499 +- 0.013 | 0.067 | 0.305 +- 0.025 | 0.313 | 0.308 | 0.268 |
| prediction+vicreg | 15.83 +- 0.04 | 1.159 +- 0.018 | 0.096 | 0.314 +- 0.020 | 0.313 | 0.307 | 0.268 |
| prediction+vicreg+sadl | 15.78 +- 0.06 | 1.166 +- 0.019 | 0.094 | 0.307 +- 0.008 | 0.302 | 0.283 | 0.268 |
| mse_only_no_norm | 11.31 +- 0.59 | 0.506 +- 0.032 | 0.178 | 0.310 +- 0.030 | 0.304 | 0.307 | 0.268 |

Reading: without anti-collapse terms the online embeddings contract (low feature std, rank well below 16), which is the geometric side of representation collapse. VICReg-style variance/covariance terms restore full rank and std, at the price of a higher latent prediction MSE (the MSE can no longer be lowered by shrinking embeddings). Linear probe accuracy, however, barely moves and stays far below the 100% a supervised model reaches — no collapse is not the same as useful representations, which is exactly the caveat raised in the December 2026 public debate.

## Artifacts

- `benchmarks/results/*.json` — raw numbers behind every table
- `reports/dashboard.html` — single-file interactive lab (when built)
- `reports/report.md` — this file
