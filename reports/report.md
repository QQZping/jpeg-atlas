# jpeg-atlas benchmark report

_Generated 2026-12-24 14:33 UTC by `benchmarks/run_all.py` (full run)._

| component | version |
| --- | --- |
| jpeg_atlas | 0.8.0 |
| python | 3.13.12 |
| numpy | 2.5.5 |
| pillow | 13.0.0 |
| platform | Linux-7.0.0-48-generic-x86_64-with-glibc2.43 |

## 1. Baseline codec vs libjpeg (Pillow)

- Cases: 60 (two synthetic images x three subsampling modes x ten qualities).
- Compressed size ratio (ours / Pillow): mean **0.997** (range 0.979 .. 1.001).
- PSNR gap (ours - Pillow): mean **+0.035 dB**, largest absolute gap 0.107 dB.
- Our decode vs Pillow's decode of the same stream: mean |diff| **0.437**, max |diff| **8** (8-bit levels).
- Pure-Python/NumPy speed: encode 9.0 ms, decode 10.4 ms per image on average.

| image | sub | q | bytes ours | bytes PIL | size ratio | PSNR ours | PSNR PIL | SSIM ours | max diff | mean diff | enc ms | dec ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photo_128x160 | 444 | 10 | 1598 | 1598 | 1 | 28.62 | 28.639 | 0.696 | 2 | 0.358 | 10.454 | 6.728 |
| photo_128x160 | 444 | 20 | 1978 | 1979 | 0.999 | 32.419 | 32.379 | 0.81 | 2 | 0.376 | 10.316 | 7.773 |
| photo_128x160 | 444 | 30 | 2246 | 2247 | 1 | 33.79 | 33.763 | 0.837 | 2 | 0.412 | 10.923 | 8.569 |
| photo_128x160 | 444 | 40 | 2489 | 2490 | 1 | 34.428 | 34.372 | 0.85 | 2 | 0.399 | 11.063 | 8.818 |
| photo_128x160 | 444 | 50 | 2779 | 2786 | 0.997 | 34.825 | 34.773 | 0.857 | 2 | 0.404 | 11.294 | 9.649 |
| photo_128x160 | 444 | 60 | 3108 | 3124 | 0.995 | 35.182 | 35.125 | 0.864 | 2 | 0.402 | 11.815 | 10.095 |
| photo_128x160 | 444 | 70 | 3613 | 3637 | 0.993 | 35.549 | 35.489 | 0.871 | 2 | 0.4 | 12.4 | 10.972 |
| photo_128x160 | 444 | 80 | 4649 | 4680 | 0.993 | 35.94 | 35.879 | 0.88 | 2 | 0.395 | 12.963 | 12.819 |
| photo_128x160 | 444 | 90 | 7150 | 7257 | 0.985 | 36.549 | 36.469 | 0.894 | 2 | 0.397 | 15.609 | 17.964 |
| photo_128x160 | 444 | 95 | 13567 | 13856 | 0.979 | 37.432 | 37.353 | 0.92 | 2 | 0.402 | 20.945 | 30.482 |
| photo_128x160 | 422 | 10 | 1390 | 1390 | 1 | 28.391 | 28.4 | 0.713 | 2 | 0.422 | 7.54 | 6.244 |
| photo_128x160 | 422 | 20 | 1673 | 1673 | 1 | 31.645 | 31.598 | 0.804 | 3 | 0.459 | 7.789 | 6.699 |
| photo_128x160 | 422 | 30 | 1930 | 1931 | 0.999 | 33.291 | 33.24 | 0.833 | 3 | 0.485 | 8.004 | 7.415 |
| photo_128x160 | 422 | 40 | 2155 | 2159 | 0.998 | 34.093 | 34.024 | 0.846 | 3 | 0.477 | 8.114 | 7.756 |
| photo_128x160 | 422 | 50 | 2384 | 2387 | 0.999 | 34.612 | 34.537 | 0.856 | 2 | 0.466 | 8.46 | 7.975 |
| photo_128x160 | 422 | 60 | 2652 | 2662 | 0.996 | 34.948 | 34.873 | 0.861 | 3 | 0.473 | 8.467 | 8.657 |
| photo_128x160 | 422 | 70 | 3061 | 3079 | 0.994 | 35.329 | 35.252 | 0.868 | 3 | 0.476 | 9.313 | 9.45 |
| photo_128x160 | 422 | 80 | 3827 | 3854 | 0.993 | 35.709 | 35.617 | 0.876 | 3 | 0.477 | 9.761 | 11.235 |
| photo_128x160 | 422 | 90 | 5739 | 5811 | 0.988 | 36.203 | 36.101 | 0.886 | 3 | 0.476 | 12.076 | 14.846 |
| photo_128x160 | 422 | 95 | 9272 | 9356 | 0.991 | 36.609 | 36.502 | 0.899 | 2 | 0.476 | 15.809 | 22.271 |
| photo_128x160 | 420 | 10 | 1255 | 1255 | 1 | 27.818 | 27.818 | 0.726 | 2 | 0.425 | 6.193 | 5.444 |
| photo_128x160 | 420 | 20 | 1461 | 1461 | 1 | 30.915 | 30.879 | 0.799 | 2 | 0.443 | 6.344 | 5.851 |
| photo_128x160 | 420 | 30 | 1646 | 1648 | 0.999 | 32.562 | 32.514 | 0.827 | 2 | 0.456 | 6.627 | 6.297 |
| photo_128x160 | 420 | 40 | 1827 | 1833 | 0.997 | 33.533 | 33.474 | 0.844 | 2 | 0.458 | 6.841 | 6.471 |
| photo_128x160 | 420 | 50 | 2014 | 2019 | 0.998 | 34.274 | 34.224 | 0.856 | 2 | 0.451 | 7.091 | 6.85 |
| photo_128x160 | 420 | 60 | 2238 | 2248 | 0.996 | 34.755 | 34.684 | 0.863 | 3 | 0.453 | 7.033 | 7.609 |
| photo_128x160 | 420 | 70 | 2587 | 2607 | 0.992 | 35.155 | 35.09 | 0.868 | 2 | 0.453 | 7.493 | 8.15 |
| photo_128x160 | 420 | 80 | 3261 | 3286 | 0.992 | 35.564 | 35.49 | 0.874 | 2 | 0.449 | 8.222 | 9.557 |
| photo_128x160 | 420 | 90 | 4956 | 5031 | 0.985 | 36.013 | 35.927 | 0.883 | 2 | 0.452 | 10.083 | 13.475 |
| photo_128x160 | 420 | 95 | 7924 | 8006 | 0.99 | 36.33 | 36.257 | 0.893 | 2 | 0.45 | 13.019 | 19.645 |
| texture_96x128 | 444 | 10 | 1587 | 1586 | 1.001 | 23.683 | 23.678 | 0.49 | 3 | 0.386 | 7.038 | 4.907 |
| texture_96x128 | 444 | 20 | 2152 | 2156 | 0.998 | 25.543 | 25.533 | 0.561 | 2 | 0.406 | 7.591 | 6.412 |
| texture_96x128 | 444 | 30 | 2630 | 2632 | 0.999 | 26.304 | 26.297 | 0.597 | 2 | 0.401 | 7.843 | 7.595 |
| texture_96x128 | 444 | 40 | 3063 | 3069 | 0.998 | 26.623 | 26.616 | 0.619 | 2 | 0.402 | 8.175 | 8.282 |
| texture_96x128 | 444 | 50 | 3443 | 3442 | 1 | 26.882 | 26.878 | 0.633 | 2 | 0.4 | 7.372 | 7.971 |
| texture_96x128 | 444 | 60 | 3871 | 3880 | 0.998 | 27.041 | 27.032 | 0.648 | 2 | 0.394 | 9.08 | 9.483 |
| texture_96x128 | 444 | 70 | 4516 | 4522 | 0.999 | 27.239 | 27.23 | 0.67 | 2 | 0.397 | 9.646 | 11.212 |
| texture_96x128 | 444 | 80 | 6214 | 6238 | 0.996 | 27.584 | 27.573 | 0.725 | 2 | 0.392 | 10.755 | 14.967 |
| texture_96x128 | 444 | 90 | 11337 | 11407 | 0.994 | 30.242 | 30.22 | 0.879 | 2 | 0.395 | 16.122 | 24.399 |
| texture_96x128 | 444 | 95 | 16514 | 16573 | 0.996 | 35.87 | 35.819 | 0.964 | 2 | 0.39 | 22.755 | 36.259 |
| texture_96x128 | 422 | 10 | 1357 | 1357 | 1 | 23.277 | 23.273 | 0.476 | 3 | 0.431 | 4.749 | 4.008 |
| texture_96x128 | 422 | 20 | 1793 | 1795 | 0.999 | 24.997 | 24.987 | 0.538 | 3 | 0.478 | 4.874 | 4.864 |
| texture_96x128 | 422 | 30 | 2143 | 2143 | 1 | 25.772 | 25.759 | 0.57 | 3 | 0.478 | 5.589 | 5.772 |
| texture_96x128 | 422 | 40 | 2485 | 2487 | 0.999 | 26.11 | 26.095 | 0.59 | 3 | 0.481 | 5.59 | 6.608 |
| texture_96x128 | 422 | 50 | 2797 | 2793 | 1.001 | 26.365 | 26.355 | 0.605 | 3 | 0.478 | 6.01 | 7.161 |
| texture_96x128 | 422 | 60 | 3128 | 3135 | 0.998 | 26.574 | 26.569 | 0.62 | 3 | 0.473 | 6.486 | 7.913 |
| texture_96x128 | 422 | 70 | 3662 | 3662 | 1 | 26.812 | 26.799 | 0.641 | 3 | 0.482 | 7.051 | 8.815 |
| texture_96x128 | 422 | 80 | 4721 | 4723 | 1 | 27.056 | 27.042 | 0.676 | 3 | 0.477 | 7.838 | 10.975 |
| texture_96x128 | 422 | 90 | 7699 | 7748 | 0.994 | 28.064 | 28.046 | 0.763 | 3 | 0.473 | 10.559 | 17.067 |
| texture_96x128 | 422 | 95 | 11184 | 11221 | 0.997 | 29.552 | 29.533 | 0.832 | 2 | 0.477 | 15.14 | 24.482 |
| texture_96x128 | 420 | 10 | 1233 | 1234 | 0.999 | 22.522 | 22.52 | 0.47 | 3 | 0.434 | 3.618 | 3.403 |
| texture_96x128 | 420 | 20 | 1560 | 1566 | 0.996 | 24.58 | 24.579 | 0.529 | 8 | 0.444 | 3.984 | 4.559 |
| texture_96x128 | 420 | 30 | 1855 | 1856 | 0.999 | 25.278 | 25.268 | 0.557 | 2 | 0.439 | 4.557 | 5.095 |
| texture_96x128 | 420 | 40 | 2147 | 2151 | 0.998 | 25.769 | 25.76 | 0.58 | 3 | 0.441 | 4.793 | 5.82 |
| texture_96x128 | 420 | 50 | 2408 | 2414 | 0.998 | 26.059 | 26.047 | 0.593 | 2 | 0.44 | 5.081 | 6.15 |
| texture_96x128 | 420 | 60 | 2688 | 2690 | 0.999 | 26.213 | 26.2 | 0.605 | 2 | 0.436 | 5.128 | 6.517 |
| texture_96x128 | 420 | 70 | 3152 | 3157 | 0.998 | 26.446 | 26.435 | 0.625 | 2 | 0.441 | 5.892 | 7.43 |
| texture_96x128 | 420 | 80 | 4121 | 4126 | 0.999 | 26.742 | 26.735 | 0.661 | 2 | 0.44 | 6.73 | 9.385 |
| texture_96x128 | 420 | 90 | 6187 | 6211 | 0.996 | 27.395 | 27.385 | 0.716 | 2 | 0.445 | 8.705 | 13.446 |
| texture_96x128 | 420 | 95 | 8796 | 8836 | 0.995 | 28.213 | 28.202 | 0.764 | 2 | 0.439 | 10.133 | 16.998 |

## 2. Lossless DCT-domain transforms

- Cases: 24 (2 sampling presets x 2 qualities x 6 transforms).
- Pixel-exact against the equivalent numpy operation in **24** cases (`all_exact = True`).
- Lossless route: **20.0 ms** mean vs pixel decode+transform+re-encode **23.6 ms** -> speed-up **1.2x** (min 1.1x).
- Output size relative to input: **0.997** lossless vs **0.998** for the re-encoding baseline.
- Generation loss: the lossless route is bit-exact; the decode+transform+re-encode route is also exact in **25%** of cases (4:4:4, where re-encoding reproduces the same quantised blocks) and drifts to **54.30 dB** mean PSNR in the rest (worst 50.38 dB, max pixel change 3 levels).

| sub | q | op | exact | lossless ms | pixel route ms | speed-up | size ratio | pixel route PSNR (dB) | pixel route max diff |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 444 | 75 | flip-h | True | 20.081 | 24.571 | 1.224 | 0.999 | inf | 0 |
| 444 | 75 | flip-v | True | 21.292 | 24.492 | 1.15 | 0.999 | inf | 0 |
| 444 | 75 | transpose | True | 21.049 | 24.098 | 1.145 | 0.983 | 52.858 | 3 |
| 444 | 75 | rotate90 | True | 20.951 | 23.945 | 1.143 | 0.983 | 52.858 | 3 |
| 444 | 75 | rotate180 | True | 21.157 | 23.996 | 1.134 | 0.999 | inf | 0 |
| 444 | 75 | rotate270 | True | 20.838 | 25.708 | 1.234 | 0.983 | 52.858 | 3 |
| 444 | 90 | flip-h | True | 31.558 | 34.639 | 1.098 | 1 | inf | 0 |
| 444 | 90 | flip-v | True | 29.926 | 33.331 | 1.114 | 1.001 | inf | 0 |
| 444 | 90 | transpose | True | 29.722 | 33.772 | 1.136 | 0.993 | 51.325 | 3 |
| 444 | 90 | rotate90 | True | 29.697 | 33.029 | 1.112 | 0.992 | 51.325 | 3 |
| 444 | 90 | rotate180 | True | 29.892 | 32.389 | 1.084 | 1.001 | inf | 0 |
| 444 | 90 | rotate270 | True | 28.854 | 31.604 | 1.095 | 0.993 | 51.325 | 3 |
| 420 | 75 | flip-h | True | 11.41 | 14.509 | 1.272 | 1.001 | 63.708 | 2 |
| 420 | 75 | flip-v | True | 11.4 | 15.027 | 1.318 | 0.999 | 63.708 | 2 |
| 420 | 75 | transpose | True | 11.28 | 14.381 | 1.275 | 1.002 | 52.575 | 3 |
| 420 | 75 | rotate90 | True | 11.241 | 15.286 | 1.36 | 1.004 | 52.575 | 3 |
| 420 | 75 | rotate180 | True | 11.372 | 14.896 | 1.31 | 1 | 63.708 | 2 |
| 420 | 75 | rotate270 | True | 11.123 | 18.693 | 1.681 | 1.004 | 52.575 | 3 |
| 420 | 90 | flip-h | True | 17.841 | 20.985 | 1.176 | 1 | 54.94 | 3 |
| 420 | 90 | flip-v | True | 17.843 | 21.529 | 1.207 | 1.001 | 54.94 | 3 |
| 420 | 90 | transpose | True | 17.945 | 21.018 | 1.171 | 0.998 | 50.385 | 3 |
| 420 | 90 | rotate90 | True | 17.955 | 21.813 | 1.215 | 0.999 | 50.385 | 3 |
| 420 | 90 | rotate180 | True | 17.811 | 21.726 | 1.22 | 1 | 54.94 | 3 |
| 420 | 90 | rotate270 | True | 17.747 | 21.84 | 1.231 | 0.998 | 50.376 | 3 |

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
