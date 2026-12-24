# jpeg-atlas benchmark report

_Generated 2026-12-24 14:12 UTC by `benchmarks/run_all.py` (full run)._

| component | version |
| --- | --- |
| jpeg_atlas | 0.6.0 |
| python | 3.13.12 |
| numpy | 2.5.5 |
| pillow | 13.0.0 |
| platform | Linux-7.0.0-48-generic-x86_64-with-glibc2.43 |

## 1. Baseline codec vs libjpeg (Pillow)

- Cases: 60 (two synthetic images x three subsampling modes x ten qualities).
- Compressed size ratio (ours / Pillow): mean **0.997** (range 0.979 .. 1.001).
- PSNR gap (ours - Pillow): mean **+0.035 dB**, largest absolute gap 0.107 dB.
- Our decode vs Pillow's decode of the same stream: mean |diff| **0.437**, max |diff| **8** (8-bit levels).
- Pure-Python/NumPy speed: encode 8.8 ms, decode 10.1 ms per image on average.

| image | sub | q | bytes ours | bytes PIL | size ratio | PSNR ours | PSNR PIL | SSIM ours | max diff | mean diff | enc ms | dec ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photo_128x160 | 444 | 10 | 1598 | 1598 | 1 | 28.62 | 28.639 | 0.696 | 2 | 0.358 | 10.178 | 6.554 |
| photo_128x160 | 444 | 20 | 1978 | 1979 | 0.999 | 32.419 | 32.379 | 0.81 | 2 | 0.376 | 10.307 | 7.778 |
| photo_128x160 | 444 | 30 | 2246 | 2247 | 1 | 33.79 | 33.763 | 0.837 | 2 | 0.412 | 10.458 | 7.881 |
| photo_128x160 | 444 | 40 | 2489 | 2490 | 1 | 34.428 | 34.372 | 0.85 | 2 | 0.399 | 10.475 | 8.582 |
| photo_128x160 | 444 | 50 | 2779 | 2786 | 0.997 | 34.825 | 34.773 | 0.857 | 2 | 0.404 | 11.005 | 8.991 |
| photo_128x160 | 444 | 60 | 3108 | 3124 | 0.995 | 35.182 | 35.125 | 0.864 | 2 | 0.402 | 11.071 | 9.868 |
| photo_128x160 | 444 | 70 | 3613 | 3637 | 0.993 | 35.549 | 35.489 | 0.871 | 2 | 0.4 | 11.508 | 10.7 |
| photo_128x160 | 444 | 80 | 4649 | 4680 | 0.993 | 35.94 | 35.879 | 0.88 | 2 | 0.395 | 12.608 | 12.688 |
| photo_128x160 | 444 | 90 | 7150 | 7257 | 0.985 | 36.549 | 36.469 | 0.894 | 2 | 0.397 | 15.275 | 17.576 |
| photo_128x160 | 444 | 95 | 13567 | 13856 | 0.979 | 37.432 | 37.353 | 0.92 | 2 | 0.402 | 20.532 | 30.077 |
| photo_128x160 | 422 | 10 | 1390 | 1390 | 1 | 28.391 | 28.4 | 0.713 | 2 | 0.422 | 7.257 | 6.158 |
| photo_128x160 | 422 | 20 | 1673 | 1673 | 1 | 31.645 | 31.598 | 0.804 | 3 | 0.459 | 7.653 | 6.708 |
| photo_128x160 | 422 | 30 | 1930 | 1931 | 0.999 | 33.291 | 33.24 | 0.833 | 3 | 0.485 | 7.919 | 6.782 |
| photo_128x160 | 422 | 40 | 2155 | 2159 | 0.998 | 34.093 | 34.024 | 0.846 | 3 | 0.477 | 8.011 | 7.203 |
| photo_128x160 | 422 | 50 | 2384 | 2387 | 0.999 | 34.612 | 34.537 | 0.856 | 2 | 0.466 | 8.077 | 7.58 |
| photo_128x160 | 422 | 60 | 2652 | 2662 | 0.996 | 34.948 | 34.873 | 0.861 | 3 | 0.473 | 8.304 | 8.627 |
| photo_128x160 | 422 | 70 | 3061 | 3079 | 0.994 | 35.329 | 35.252 | 0.868 | 3 | 0.476 | 8.948 | 9.135 |
| photo_128x160 | 422 | 80 | 3827 | 3854 | 0.993 | 35.709 | 35.617 | 0.876 | 3 | 0.477 | 9.578 | 10.795 |
| photo_128x160 | 422 | 90 | 5739 | 5811 | 0.988 | 36.203 | 36.101 | 0.886 | 3 | 0.476 | 11.594 | 14.811 |
| photo_128x160 | 422 | 95 | 9272 | 9356 | 0.991 | 36.609 | 36.502 | 0.899 | 2 | 0.476 | 14.974 | 21.734 |
| photo_128x160 | 420 | 10 | 1255 | 1255 | 1 | 27.818 | 27.818 | 0.726 | 2 | 0.425 | 5.773 | 5.184 |
| photo_128x160 | 420 | 20 | 1461 | 1461 | 1 | 30.915 | 30.879 | 0.799 | 2 | 0.443 | 5.805 | 5.313 |
| photo_128x160 | 420 | 30 | 1646 | 1648 | 0.999 | 32.562 | 32.514 | 0.827 | 2 | 0.456 | 6.121 | 5.732 |
| photo_128x160 | 420 | 40 | 1827 | 1833 | 0.997 | 33.533 | 33.474 | 0.844 | 2 | 0.458 | 6.335 | 6.187 |
| photo_128x160 | 420 | 50 | 2014 | 2019 | 0.998 | 34.274 | 34.224 | 0.856 | 2 | 0.451 | 6.744 | 6.613 |
| photo_128x160 | 420 | 60 | 2238 | 2248 | 0.996 | 34.755 | 34.684 | 0.863 | 3 | 0.453 | 6.85 | 6.834 |
| photo_128x160 | 420 | 70 | 2587 | 2607 | 0.992 | 35.155 | 35.09 | 0.868 | 2 | 0.453 | 7.221 | 7.811 |
| photo_128x160 | 420 | 80 | 3261 | 3286 | 0.992 | 35.564 | 35.49 | 0.874 | 2 | 0.449 | 7.606 | 9.343 |
| photo_128x160 | 420 | 90 | 4956 | 5031 | 0.985 | 36.013 | 35.927 | 0.883 | 2 | 0.452 | 9.664 | 12.958 |
| photo_128x160 | 420 | 95 | 7924 | 8006 | 0.99 | 36.33 | 36.257 | 0.893 | 2 | 0.45 | 12.689 | 18.563 |
| texture_96x128 | 444 | 10 | 1587 | 1586 | 1.001 | 23.683 | 23.678 | 0.49 | 3 | 0.386 | 6.285 | 4.659 |
| texture_96x128 | 444 | 20 | 2152 | 2156 | 0.998 | 25.543 | 25.533 | 0.561 | 2 | 0.406 | 6.7 | 5.801 |
| texture_96x128 | 444 | 30 | 2630 | 2632 | 0.999 | 26.304 | 26.297 | 0.597 | 2 | 0.401 | 7.38 | 7.106 |
| texture_96x128 | 444 | 40 | 3063 | 3069 | 0.998 | 26.623 | 26.616 | 0.619 | 2 | 0.402 | 7.555 | 7.78 |
| texture_96x128 | 444 | 50 | 3443 | 3442 | 1 | 26.882 | 26.878 | 0.633 | 2 | 0.4 | 8.153 | 8.41 |
| texture_96x128 | 444 | 60 | 3871 | 3880 | 0.998 | 27.041 | 27.032 | 0.648 | 2 | 0.394 | 8.731 | 9.202 |
| texture_96x128 | 444 | 70 | 4516 | 4522 | 0.999 | 27.239 | 27.23 | 0.67 | 2 | 0.397 | 9.124 | 10.565 |
| texture_96x128 | 444 | 80 | 6214 | 6238 | 0.996 | 27.584 | 27.573 | 0.725 | 2 | 0.392 | 10.487 | 14.028 |
| texture_96x128 | 444 | 90 | 11337 | 11407 | 0.994 | 30.242 | 30.22 | 0.879 | 2 | 0.395 | 15.969 | 24.702 |
| texture_96x128 | 444 | 95 | 16514 | 16573 | 0.996 | 35.87 | 35.819 | 0.964 | 2 | 0.39 | 22.163 | 35.669 |
| texture_96x128 | 422 | 10 | 1357 | 1357 | 1 | 23.277 | 23.273 | 0.476 | 3 | 0.431 | 4.522 | 4.027 |
| texture_96x128 | 422 | 20 | 1793 | 1795 | 0.999 | 24.997 | 24.987 | 0.538 | 3 | 0.478 | 4.948 | 5.064 |
| texture_96x128 | 422 | 30 | 2143 | 2143 | 1 | 25.772 | 25.759 | 0.57 | 3 | 0.478 | 5.422 | 5.671 |
| texture_96x128 | 422 | 40 | 2485 | 2487 | 0.999 | 26.11 | 26.095 | 0.59 | 3 | 0.481 | 5.628 | 6.296 |
| texture_96x128 | 422 | 50 | 2797 | 2793 | 1.001 | 26.365 | 26.355 | 0.605 | 3 | 0.478 | 6.31 | 7.299 |
| texture_96x128 | 422 | 60 | 3128 | 3135 | 0.998 | 26.574 | 26.569 | 0.62 | 3 | 0.473 | 6.33 | 7.507 |
| texture_96x128 | 422 | 70 | 3662 | 3662 | 1 | 26.812 | 26.799 | 0.641 | 3 | 0.482 | 6.864 | 8.728 |
| texture_96x128 | 422 | 80 | 4721 | 4723 | 1 | 27.056 | 27.042 | 0.676 | 3 | 0.477 | 7.744 | 10.534 |
| texture_96x128 | 422 | 90 | 7699 | 7748 | 0.994 | 28.064 | 28.046 | 0.763 | 3 | 0.473 | 10.869 | 16.759 |
| texture_96x128 | 422 | 95 | 11184 | 11221 | 0.997 | 29.552 | 29.533 | 0.832 | 2 | 0.477 | 14.718 | 24.204 |
| texture_96x128 | 420 | 10 | 1233 | 1234 | 0.999 | 22.522 | 22.52 | 0.47 | 3 | 0.434 | 3.784 | 3.353 |
| texture_96x128 | 420 | 20 | 1560 | 1566 | 0.996 | 24.58 | 24.579 | 0.529 | 8 | 0.444 | 3.902 | 4.042 |
| texture_96x128 | 420 | 30 | 1855 | 1856 | 0.999 | 25.278 | 25.268 | 0.557 | 2 | 0.439 | 4.215 | 4.789 |
| texture_96x128 | 420 | 40 | 2147 | 2151 | 0.998 | 25.769 | 25.76 | 0.58 | 3 | 0.441 | 4.508 | 5.291 |
| texture_96x128 | 420 | 50 | 2408 | 2414 | 0.998 | 26.059 | 26.047 | 0.593 | 2 | 0.44 | 4.78 | 5.76 |
| texture_96x128 | 420 | 60 | 2688 | 2690 | 0.999 | 26.213 | 26.2 | 0.605 | 2 | 0.436 | 5.038 | 6.683 |
| texture_96x128 | 420 | 70 | 3152 | 3157 | 0.998 | 26.446 | 26.435 | 0.625 | 2 | 0.441 | 5.897 | 7.591 |
| texture_96x128 | 420 | 80 | 4121 | 4126 | 0.999 | 26.742 | 26.735 | 0.661 | 2 | 0.44 | 6.503 | 9.499 |
| texture_96x128 | 420 | 90 | 6187 | 6211 | 0.996 | 27.395 | 27.385 | 0.716 | 2 | 0.445 | 8.716 | 13.492 |
| texture_96x128 | 420 | 95 | 8796 | 8836 | 0.995 | 28.213 | 28.202 | 0.764 | 2 | 0.439 | 11.358 | 18.691 |

## 2. Lossless DCT-domain transforms

- Cases: 24 (2 sampling presets x 2 qualities x 6 transforms).
- Pixel-exact against the equivalent numpy operation in **24** cases (`all_exact = True`).
- Lossless route: **19.5 ms** mean vs pixel decode+transform+re-encode **23.3 ms** -> speed-up **1.2x** (min 1.1x).
- Output size relative to input: **0.997** lossless vs **0.998** for the re-encoding baseline.

| sub | q | op | exact | lossless ms | pixel route ms | speed-up | size ratio | size ratio (pixel route) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 444 | 75 | flip-h | True | 20.177 | 23.764 | 1.178 | 0.999 | 0.999 |
| 444 | 75 | flip-v | True | 20.135 | 23.657 | 1.175 | 0.999 | 0.999 |
| 444 | 75 | transpose | True | 20.064 | 23.804 | 1.186 | 0.983 | 0.982 |
| 444 | 75 | rotate90 | True | 20.169 | 23.489 | 1.165 | 0.983 | 0.982 |
| 444 | 75 | rotate180 | True | 19.921 | 23.315 | 1.17 | 0.999 | 0.999 |
| 444 | 75 | rotate270 | True | 19.977 | 23.297 | 1.166 | 0.983 | 0.981 |
| 444 | 90 | flip-h | True | 28.876 | 33.026 | 1.144 | 1 | 1 |
| 444 | 90 | flip-v | True | 29.041 | 32.695 | 1.126 | 1.001 | 1.001 |
| 444 | 90 | transpose | True | 29.324 | 32.943 | 1.123 | 0.993 | 0.998 |
| 444 | 90 | rotate90 | True | 29.536 | 32.556 | 1.102 | 0.992 | 0.997 |
| 444 | 90 | rotate180 | True | 29.226 | 32.451 | 1.11 | 1.001 | 1.001 |
| 444 | 90 | rotate270 | True | 28.921 | 32.604 | 1.127 | 0.993 | 0.997 |
| 420 | 75 | flip-h | True | 11.028 | 15.611 | 1.416 | 1.001 | 1.001 |
| 420 | 75 | flip-v | True | 11.216 | 14.901 | 1.329 | 0.999 | 0.999 |
| 420 | 75 | transpose | True | 11.211 | 14.817 | 1.322 | 1.002 | 1.001 |
| 420 | 75 | rotate90 | True | 11.408 | 15.48 | 1.357 | 1.004 | 1.002 |
| 420 | 75 | rotate180 | True | 11.357 | 15.395 | 1.356 | 1 | 1 |
| 420 | 75 | rotate270 | True | 11.434 | 15.57 | 1.362 | 1.004 | 1.003 |
| 420 | 90 | flip-h | True | 17.36 | 21.393 | 1.232 | 1 | 1 |
| 420 | 90 | flip-v | True | 17.652 | 21.494 | 1.218 | 1.001 | 1 |
| 420 | 90 | transpose | True | 17.66 | 21.512 | 1.218 | 0.998 | 1.004 |
| 420 | 90 | rotate90 | True | 17.379 | 21.49 | 1.237 | 0.999 | 1.004 |
| 420 | 90 | rotate180 | True | 17.541 | 21.96 | 1.252 | 1 | 1.002 |
| 420 | 90 | rotate270 | True | 17.964 | 21.919 | 1.22 | 0.998 | 1.005 |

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
