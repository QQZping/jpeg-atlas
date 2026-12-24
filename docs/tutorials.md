# Tutorials

Step-by-step walkthroughs for each layer. Every snippet is runnable from a
source checkout (Python 3.10+, NumPy; Pillow only for the interoperability
checks).

## 1. Your first encode/decode

```python
import numpy as np
import jpeg_atlas as ja

# any HxWx3 uint8 RGB image
rng = np.random.default_rng(0)
yy, xx = np.mgrid[0:96, 0:128].astype(float)
img = np.clip(
    np.stack([128 + 90*np.sin(xx/9)*np.cos(yy/13), xx*2, yy*2], -1)
    + rng.normal(0, 3, (96, 128, 3)), 0, 255
).astype(np.uint8)

data = ja.encode(img, quality=80, subsampling="420")   # -> bytes
back = ja.decode(data)                                  # -> uint8 array
print(len(data), "bytes,", np.abs(back.astype(int) - img.astype(int)).mean(), "mean abs error")
```

## 2. Working with coefficients directly

```python
jf = ja.parse(data)
print(jf.summary())

blocks = jf.coefficients[0]          # luma: (ny, nx, 8, 8) quantised DCT
blocks[0, 0] = 0                     # zero out one block's coefficients
new_data = jf.to_bytes()             # re-serialise without touching pixels
```

## 3. Lossless transforms

```python
from jpeg_atlas.transforms import rotate_90, transpose, transcode

jf = ja.parse(ja.encode(img, quality=85, subsampling="444"))
rotated = rotate_90(jf)              # exact: coefficient permutation
smaller = transcode(jf, quality=40)  # DCT-domain re-quantisation, no pixel round trip
```

`rotate_90` needs dimensions that are multiples of the MCU size (8×8 for
4:4:4, 16×16 for 4:2:0); otherwise it raises a `TransformError` that explains
the requirement.

## 4. Quality metrics

```python
from jpeg_atlas.quality import psnr, ssim, ms_ssim

print(psnr(back, img), ssim(back, img), ms_ssim(back, img))
```

## 5. Forensics: recovering quality and spotting recompression

```python
from jpeg_atlas.forensics import estimate_quant_table, quality_from_estimated_table
from jpeg_atlas.forensics import double_jpeg

table = estimate_quant_table(back)                    # from pixels alone
quality, err = quality_from_estimated_table(table)
print("estimated quality", quality, "table error", round(err, 3))

report = double_jpeg.double_jpeg_report(back)
print(report["score"], report["verdict"])
```

## 6. The JEPA sandbox

```python
from jpeg_atlas.jepa import make_scenes, train_jepa, evaluate_model, JEPAConfig

data = make_scenes(1024, seed=0)                      # 4 blocks x 8 classes, phase-randomised
cfg = JEPAConfig(steps=200, lambda_var=1.0, lambda_cov=0.04)
model = train_jepa(data["blocks"], cfg)
metrics = evaluate_model(model, data["blocks"], data["classes"])
print(metrics)
```

See `docs/research/zju-jepa-and-jpeg.md` for what this does and does not claim.

## 7. The command line

```bash
python -m jpeg_atlas demo
python -m jpeg_atlas encode in.ppm out.jpg --quality 80 --sampling 420
python -m jpeg_atlas info out.jpg
python -m jpeg_atlas transform out.jpg rotated.jpg --op rotate90
python -m jpeg_atlas estimate out.jpg
python -m jpeg_atlas doublejpeg out.jpg
```

## 8. Benchmarks and the lab

```bash
python benchmarks/run_all.py            # full run -> JSON + reports/report.md + dashboard.html
python benchmarks/run_all.py --quick    # fast smoke run
```

Open `reports/dashboard.html` in a browser (no network needed).
