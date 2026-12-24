"""Command line interface for jpeg-atlas (standard library argparse only)."""

from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np

from . import __version__
from .core import markers as M
from .core.container import JpegFile
from .core.decoder import decode, parse
from .core.encoder import encode, quality_from_tables
from .core.errors import JPEGError
from .pnm import load_image, save_image
from .quality import metrics as Q
from .transforms import lossless as T
from .transforms.errors import TransformError


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _emit_json(obj) -> None:
    print(json.dumps(obj, indent=2, sort_keys=False, default=_json_default))


def _json_default(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def _print_file_summary(path: str, jf: JpegFile, size_bytes: int | None = None) -> None:
    s = jf.summary()
    nbytes = size_bytes if size_bytes is not None else s["file_size"]
    w, h = s["width"], s["height"]
    bpp = 8.0 * nbytes / (w * h)
    luma = jf.quant_tables.get(jf.frame.components[0].tq)
    print(f"file           : {path}")
    print(f"size           : {nbytes} bytes ({bpp:.3f} bits/pixel), {w}x{h}")
    print(f"components     : {s['components']} ({s['sampling']} sampling), precision {s['precision']}")
    kind = "progressive" if s["progressive"] else "baseline sequential (SOF0/SOF1)"
    print(f"structure      : {kind}, {s['scans']} scan(s), restart interval {s['restart_interval']}")
    print(f"quantisation   : tables {s['quant_table_ids']}, luma range {s['luma_quant_min_max']}, huffman tables {len(s['huffman_table_keys'])}")
    if luma is not None:
        q, err = quality_from_tables(luma)
        print(f"quality        : about {q} on the IJG scale (table error {err:.3f})")
    meta = [x for x in ("JFIF" if s["jfif"] else None, "Adobe" if s["adobe"] else None) if x]
    print(f"metadata       : {', '.join(meta) or 'none'}; APP markers {s['app_markers'] or 'none'}; comments {len(s['comments'])}")
    print(f"MCUs           : {s['mcus'][0]}x{s['mcus'][1]} of {s['mcu_pixels'][0]}x{s['mcu_pixels'][1]} pixels")


def _load_jpeg(path: str) -> tuple[JpegFile, int]:
    with open(path, "rb") as fh:
        data = fh.read()
    return parse(data), len(data)


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------
def cmd_info(args) -> int:
    jf, size = _load_jpeg(args.file)
    if args.json:
        out = jf.summary()
        out["file"] = args.file
        _emit_json(out)
    else:
        _print_file_summary(args.file, jf, size)
    return 0


def cmd_decode(args) -> int:
    with open(args.file, "rb") as fh:
        data = fh.read()
    img = decode(data, upsample=args.upsample)
    save_image(args.output, img)
    print(f"decoded {args.file} -> {args.output} ({img.shape[1]}x{img.shape[0]}, {img.ndim}D)")
    return 0


def cmd_encode(args) -> int:
    img = load_image(args.input)
    data = encode(
        img,
        quality=args.quality,
        subsampling=args.sampling,
        comment=args.comment,
        restart_interval=args.restart,
    )
    with open(args.output, "wb") as fh:
        fh.write(data)
    print(f"encoded {args.input} -> {args.output}: {len(data)} bytes, quality {args.quality}, sampling {args.sampling}")
    return 0


def cmd_transform(args) -> int:
    ops = {
        "rotate90": T.rotate_90,
        "rotate270": T.rotate_270,
        "rotate180": T.rotate_180,
        "flip-h": T.flip_horizontal,
        "flip-v": T.flip_vertical,
        "transpose": T.transpose,
        "transverse": T.transverse,
    }
    if args.op not in ops:
        print(f"unknown op {args.op!r}; choose from {sorted(ops)}", file=sys.stderr)
        return 2
    jf, _ = _load_jpeg(args.file)
    out = ops[args.op](jf)
    data = out.to_bytes(keep_metadata=not args.drop_metadata)
    with open(args.output, "wb") as fh:
        fh.write(data)
    print(
        f"{args.op}: {jf.width}x{jf.height} -> {out.width}x{out.height}, "
        f"{len(data)} bytes, lossless (coefficients permuted only)"
    )
    return 0


def cmd_crop(args) -> int:
    jf, _ = _load_jpeg(args.file)
    out = T.crop(jf, args.left, args.top, args.width, args.height)
    data = out.to_bytes(keep_metadata=not args.drop_metadata)
    with open(args.output, "wb") as fh:
        fh.write(data)
    print(f"cropped ({args.left},{args.top}) {args.width}x{args.height} -> {args.output}, {len(data)} bytes")
    return 0


def cmd_transcode(args) -> int:
    jf, size = _load_jpeg(args.file)
    out = T.transcode(jf, quality=args.quality)
    data = out.to_bytes(keep_metadata=not args.drop_metadata)
    with open(args.output, "wb") as fh:
        fh.write(data)
    print(f"transcoded quality {args.quality}: {size} -> {len(data)} bytes (DCT domain, no pixel round trip)")
    return 0


def cmd_estimate(args) -> int:
    from .forensics import qtables as QT

    with open(args.file, "rb") as fh:
        data = fh.read()
    jf = parse(data)
    pixels = decode(data)
    rep = QT.estimate_quality(pixels)
    luma = jf.quant_tables.get(jf.frame.components[0].tq)
    file_q, file_err = quality_from_tables(luma) if luma is not None else (None, None)
    table = np.array(rep["estimated_table"])
    result = {
        "file": args.file,
        "pixel_estimate": rep,
        "file_table_quality": {"quality": file_q, "table_error": None if file_err is None else round(float(file_err), 4)},
        "agree": bool(rep["quality"] and file_q is not None and abs(rep["quality"] - file_q) <= 2),
    }
    if args.json:
        _emit_json(result)
    else:
        print(f"file           : {args.file}")
        print(f"from DQT       : quality {file_q} (table error {file_err:.3f})")
        print(f"from pixels    : quality {rep['quality']} (table error {rep['table_error']})")
        print(f"coverage       : {rep['known_positions']}/64 positions estimated from the decoded image")
        print("estimated luma table (0 = unknown):")
        for row in table:
            print("  " + " ".join(f"{int(v):3d}" for v in row))
    return 0


def cmd_inspect(args) -> int:
    from .forensics import metadata as MD

    with open(args.file, "rb") as fh:
        data = fh.read()
    rep = MD.metadata_report(data)
    if args.json:
        _emit_json(rep)
    else:
        print(f"file           : {args.file}")
        print(f"compression    : {rep['app_markers'] or 'no extra APP segments'}")
        exif = rep["exif"]
        if exif and exif.get("present"):
            print("exif           : present")
            for key, value in exif.get("fields", {}).items():
                print(f"  {key:<22}: {value}")
            for key, value in exif.get("exif", {}).items():
                print(f"  exif.{key:<17}: {value}")
            print(f"  orientation           : {exif.get('orientation')} ({exif.get('orientation_name')})")
            print(f"  embedded thumbnail    : {'yes' if exif.get('has_thumbnail') else 'no'}")
        else:
            print("exif           : none")
        print(f"icc profile    : {'yes' if rep['has_icc'] else 'no'}")
        print(f"comments       : {rep['comments'] or 'none'}")
    return 0


def cmd_doublejpeg(args) -> int:
    from .forensics import double_jpeg as DJ

    with open(args.file, "rb") as fh:
        data = fh.read()
    pixels = decode(data)
    rep = DJ.double_jpeg_report(pixels, threshold=args.threshold)
    if args.json:
        _emit_json(rep)
    else:
        print(f"file           : {args.file}")
        print(f"score          : {rep['score']:.3f} (threshold {rep['threshold']:.2f}) -> {'FLAGGED' if rep['flagged'] else 'not flagged'}")
        print(f"best candidate : period {rep['best_period']} at zigzag position {rep['best_position']}")
        print(f"benford tvd    : {rep['benford']['tvd']:.4f} over {rep['benford']['n']} coefficients")
        print(f"verdict        : {rep['verdict']}")
    return 0


def cmd_ela(args) -> int:
    from .forensics import ela as ELA

    with open(args.file, "rb") as fh:
        data = fh.read()
    pixels = decode(data)
    img = ELA.ela_image(pixels, quality=args.quality, scale=args.scale)
    save_image(args.output, img)
    stats = ELA.ela_stats(pixels, quality=args.quality, scale=args.scale)
    print(f"ELA -> {args.output}; mean {stats['mean']}, p99 {stats['p99']}, peak block ratio {stats['peak_block_ratio']}")
    return 0


def cmd_strip(args) -> int:
    from .forensics import metadata as MD

    with open(args.file, "rb") as fh:
        data = fh.read()
    out = MD.strip_metadata(data, keep_exif=args.keep_exif, keep_icc=args.keep_icc)
    with open(args.output, "wb") as fh:
        fh.write(out)
    print(f"stripped metadata: {len(data)} -> {len(out)} bytes (pixels and coefficients unchanged)")
    return 0


def cmd_jepa(args) -> int:
    from .jepa import run_experiment, summarize

    if args.json:
        res = run_experiment(n_seeds=args.seeds, n_samples=args.samples, steps=args.steps)
        _emit_json(res)
    else:
        t0 = time.time()
        res = run_experiment(n_seeds=args.seeds, n_samples=args.samples, steps=args.steps)
        print(summarize(res))
        print(f"({args.seeds} seeds x {args.samples} scenes x {args.steps} steps, {time.time() - t0:.1f}s)")
    return 0


def cmd_report(args) -> int:
    try:
        import benchmarks.run_all as bench_run_all  # type: ignore
    except Exception as exc:
        print(
            f"jpeg-atlas: benchmarks package not available ({exc}); run 'python benchmarks/run_all.py' from a source checkout",
            file=sys.stderr,
        )
        return 1
    return 0 if bench_run_all.main(["--quick"] if args.quick else []) == 0 else 1


def cmd_demo(args) -> int:
    """End-to-end tour: no input files needed."""
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[0:96, 0:128].astype(np.float64)
    rgb = np.stack(
        [
            128 + 90 * np.sin(xx / 9.0) * np.cos(yy / 13.0),
            40 + 180 * xx / 127 + 20 * np.sin(yy / 5.0),
            30 + 190 * yy / 95 + 25 * np.cos(xx / 7.0),
        ],
        axis=-1,
    ) + rng.normal(0, 3.0, (96, 128, 3))
    img = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)

    data = encode(img, quality=80, subsampling="420", comment="jpeg-atlas demo")
    jf = parse(data)
    rec = decode(data)
    print("== encode -> parse -> decode ==")
    print(f"bytes {len(data)}  size {jf.width}x{jf.height}  sampling {jf.subsampling}  mcus {jf.frame.mcu_grid()}")
    print(f"PSNR {Q.psnr(rec, img):.2f} dB   SSIM {Q.ssim(rec, img):.4f}   MS-SSIM {Q.ms_ssim(rec, img):.4f}")

    print("== lossless DCT-domain transforms ==")
    rot = T.rotate_90(jf)
    rot_img = decode(rot.to_bytes())
    print(f"rotate90: {jf.width}x{jf.height} -> {rot.width}x{rot.height}; exact match {np.array_equal(rot_img, np.rot90(rec, k=-1))}")
    crop = T.crop(jf, 16, 16, 64, 48)
    crop_img = decode(crop.to_bytes())
    interior_exact = np.array_equal(crop_img[2:-2, 2:-2], rec[16:64, 16:80][2:-2, 2:-2])
    print(f"crop(16,16,64,48): {crop.width}x{crop.height}; interior exact match {interior_exact} (2px rim differs only in chroma upsampling)")

    print("== forensics ==")
    from .forensics import double_jpeg as DJ
    from .forensics import qtables as QT

    est = QT.estimate_quality(rec)
    print(f"estimated quality from pixels: {est['quality']} (coverage {est['known_positions']}/64 positions)")
    rep = DJ.double_jpeg_report(rec)
    print(f"double-JPEG score {rep['score']:.3f} -> {'flagged' if rep['flagged'] else 'not flagged'}")
    return 0


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="jpeg-atlas",
        description="From-scratch JPEG workbench: codec, lossless DCT transforms, forensics, quality metrics, JEPA sandbox.",
    )
    p.add_argument("--version", action="version", version=f"jpeg-atlas {__version__}")
    sub = p.add_subparsers(dest="command", metavar="COMMAND")

    sp = sub.add_parser("info", help="print structure, tables and quality of a JPEG file")
    sp.add_argument("file")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_info)

    sp = sub.add_parser("decode", help="decode a JPEG to PNM/PNG (PNM needs no dependencies)")
    sp.add_argument("file")
    sp.add_argument("output")
    sp.add_argument("--upsample", choices=["bilinear", "nearest"], default="bilinear")
    sp.set_defaults(func=cmd_decode)

    sp = sub.add_parser("encode", help="encode a PNM/PNG image to baseline JPEG")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--quality", type=int, default=80)
    sp.add_argument("--sampling", default="420", choices=["444", "422", "420", "440", "411"])
    sp.add_argument("--restart", type=int, default=0, help="MCUs per restart interval (0 = off)")
    sp.add_argument("--comment", default=None)
    sp.set_defaults(func=cmd_encode)

    sp = sub.add_parser("transform", help="lossless DCT-domain geometric transform")
    sp.add_argument("file")
    sp.add_argument("output")
    sp.add_argument("--op", required=True)
    sp.add_argument("--drop-metadata", action="store_true")
    sp.set_defaults(func=cmd_transform)

    sp = sub.add_parser("crop", help="lossless MCU-aligned crop")
    sp.add_argument("file")
    sp.add_argument("output")
    sp.add_argument("--left", type=int, required=True)
    sp.add_argument("--top", type=int, required=True)
    sp.add_argument("--width", type=int, required=True)
    sp.add_argument("--height", type=int, required=True)
    sp.add_argument("--drop-metadata", action="store_true")
    sp.set_defaults(func=cmd_crop)

    sp = sub.add_parser("transcode", help="DCT-domain requantisation to a new quality")
    sp.add_argument("file")
    sp.add_argument("output")
    sp.add_argument("--quality", type=int, required=True)
    sp.add_argument("--drop-metadata", action="store_true")
    sp.set_defaults(func=cmd_transcode)

    sp = sub.add_parser("estimate", help="estimate the quantisation table and quality from decoded pixels")
    sp.add_argument("file")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_estimate)

    sp = sub.add_parser("inspect", help="show EXIF / ICC / comments metadata")
    sp.add_argument("file")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_inspect)

    sp = sub.add_parser("doublejpeg", help="run double-compression indicators on a JPEG")
    sp.add_argument("file")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--threshold", type=float, default=None)
    sp.set_defaults(func=cmd_doublejpeg)

    sp = sub.add_parser("ela", help="write an error-level-analysis map (PGM/PNG)")
    sp.add_argument("file")
    sp.add_argument("output")
    sp.add_argument("--quality", type=int, default=90)
    sp.add_argument("--scale", type=float, default=15.0)
    sp.set_defaults(func=cmd_ela)

    sp = sub.add_parser("strip", help="remove metadata segments without touching pixels")
    sp.add_argument("file")
    sp.add_argument("output")
    sp.add_argument("--keep-exif", action="store_true")
    sp.add_argument("--keep-icc", action="store_true")
    sp.set_defaults(func=cmd_strip)

    sp = sub.add_parser("jepa", help="run the tiny latent-prediction collapse experiment")
    sp.add_argument("--seeds", type=int, default=2)
    sp.add_argument("--steps", type=int, default=120)
    sp.add_argument("--samples", type=int, default=768)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_jepa)

    sp = sub.add_parser("report", help="run benchmarks and regenerate reports/dashboard.html")
    sp.add_argument("--quick", action="store_true")
    sp.set_defaults(func=cmd_report)

    sp = sub.add_parser("demo", help="self-contained tour of every layer")
    sp.set_defaults(func=cmd_demo)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    # resolve lazily optional default for doublejpeg threshold
    if getattr(args, "command", None) == "doublejpeg" and args.threshold is None:
        from .forensics.double_jpeg import DEFAULT_COMB_THRESHOLD

        args.threshold = DEFAULT_COMB_THRESHOLD
    try:
        return int(args.func(args))
    except (JPEGError, TransformError, ValueError, OSError, RuntimeError) as exc:
        print(f"jpeg-atlas: error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:  # pragma: no cover
        return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
