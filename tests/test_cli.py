"""Tests for the command line interface and PNM helpers."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import jpeg_atlas as ja  # noqa: E402
from helpers import smooth_image  # noqa: E402
from jpeg_atlas import cli, pnm  # noqa: E402


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestPNM(unittest.TestCase):
    def test_p6_roundtrip(self):
        img = smooth_image(16, 24, seed=1)
        buf = io.BytesIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.ppm"
            pnm.write_pnm(path, img)
            back = pnm.read_pnm(path.read_bytes())
            np.testing.assert_array_equal(back, img)
            np.testing.assert_array_equal(pnm.load_image(path), img)
            self.assertTrue(path.read_bytes().startswith(b"P6\n24 16\n255\n"))

    def test_p5_roundtrip(self):
        img = smooth_image(16, 24, seed=2)[..., 0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "g.pgm"
            pnm.write_pnm(path, img)
            back = pnm.read_pnm(path.read_bytes())
            self.assertEqual(back.shape, (16, 24))
            np.testing.assert_array_equal(back, img)

    def test_header_with_comment(self):
        data = b"P5\n# a comment\n2 1\n255\n\x01\x02"
        arr = pnm.read_pnm(data)
        np.testing.assert_array_equal(arr, [[1, 2]])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            pnm.read_pnm(b"P3\n1 1\n255\n255 0 0\n")
        with self.assertRaises(ValueError):
            pnm.read_pnm(b"P5\n2 2\n255\n\x01")
        with self.assertRaises(ValueError):
            pnm.write_pnm(Path("/tmp/never_written.ppm"), np.zeros((2, 2), dtype=np.float32))
        with self.assertRaises(ValueError):
            pnm.write_pnm(Path("/tmp/never_written.ppm"), np.zeros((2, 2, 2), dtype=np.uint8))


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.img = smooth_image(64, 96, seed=3)
        self.ppm = self.dir / "in.ppm"
        pnm.write_pnm(self.ppm, self.img)
        self.jpg = self.dir / "out.jpg"
        code, out, err = run_cli("encode", str(self.ppm), str(self.jpg), "--quality", "80", "--sampling", "420", "--comment", "cli-test")
        self.assertEqual(code, 0, msg=err)
        self.assertTrue(self.jpg.exists())

    def tearDown(self):
        self.tmp.cleanup()

    def test_encode_decode_roundtrip(self):
        out_path = self.dir / "dec.ppm"
        code, out, err = run_cli("decode", str(self.jpg), str(out_path))
        self.assertEqual(code, 0, msg=err)
        dec = pnm.read_pnm(out_path.read_bytes())
        self.assertEqual(dec.shape, self.img.shape)
        self.assertEqual(out_path.read_bytes()[:2], b"P6")
        self.assertLess(np.abs(dec.astype(int) - self.img.astype(int)).mean(), 6.0)

    def test_info_text_and_json(self):
        code, out, err = run_cli("info", str(self.jpg))
        self.assertEqual(code, 0)
        self.assertIn("sampling", out)
        self.assertIn("420", out)
        self.assertIn("quality", out)
        code, out, err = run_cli("info", str(self.jpg), "--json")
        payload = json.loads(out)
        self.assertEqual(payload["width"], 96)
        self.assertEqual(payload["height"], 64)
        self.assertEqual(payload["comments"], ["cli-test"])
        self.assertEqual(payload["sampling"], "420")

    def test_transform_rotate_and_flip(self):
        self.img2 = smooth_image(64, 64, seed=4)
        p2 = self.dir / "sq.ppm"
        pnm.write_pnm(p2, self.img2)
        jpg2 = self.dir / "sq.jpg"
        run_cli("encode", str(p2), str(jpg2), "--quality", "75", "--sampling", "444")
        rot = self.dir / "rot.jpg"
        code, out, err = run_cli("transform", str(jpg2), str(rot), "--op", "rotate90")
        self.assertEqual(code, 0, msg=err)
        base = ja.decode(jpg2.read_bytes())
        np.testing.assert_array_equal(ja.decode(rot.read_bytes()), np.rot90(base, k=-1))
        flip = self.dir / "flip.jpg"
        run_cli("transform", str(jpg2), str(flip), "--op", "flip-v")
        np.testing.assert_array_equal(ja.decode(flip.read_bytes()), base[::-1])

    def test_transform_error_on_bad_op_and_imperfect_geometry(self):
        code, out, err = run_cli("transform", str(self.jpg), str(self.dir / "x.jpg"), "--op", "spin")
        self.assertEqual(code, 2)
        self.assertIn("unknown op", err)
        # 96x64 in 4:2:0 is perfect (multiples of 16); a 70-wide image is not
        bad = smooth_image(48, 70, seed=5)
        pbad = self.dir / "bad.ppm"
        pnm.write_pnm(pbad, bad)
        jbad = self.dir / "bad.jpg"
        run_cli("encode", str(pbad), str(jbad), "--sampling", "420")
        code, out, err = run_cli("transform", str(jbad), str(self.dir / "y.jpg"), "--op", "rotate90")
        self.assertEqual(code, 1)
        self.assertIn("MCU", err)

    def test_crop_command(self):
        out_file = self.dir / "crop.jpg"
        code, out, err = run_cli("crop", str(self.jpg), str(out_file), "--left", "16", "--top", "16", "--width", "48", "--height", "32")
        self.assertEqual(code, 0, msg=err)
        jf = ja.parse(out_file.read_bytes())
        self.assertEqual((jf.width, jf.height), (48, 32))
        base = ja.decode(self.jpg.read_bytes())
        got = ja.decode(out_file.read_bytes())
        np.testing.assert_array_equal(got[2:-2, 2:-2], base[16:48, 16:64][2:-2, 2:-2])

    def test_transcode_command(self):
        out_file = self.dir / "small.jpg"
        code, out, err = run_cli("transcode", str(self.jpg), str(out_file), "--quality", "20")
        self.assertEqual(code, 0, msg=err)
        self.assertLess(out_file.stat().st_size, self.jpg.stat().st_size)
        jf = ja.parse(out_file.read_bytes())
        from jpeg_atlas.core.encoder import quality_from_tables

        self.assertEqual(quality_from_tables(jf.quant_tables[0])[0], 20)

    def test_estimate_command(self):
        code, out, err = run_cli("estimate", str(self.jpg), "--json")
        self.assertEqual(code, 0, msg=err)
        payload = json.loads(out)
        self.assertEqual(payload["file_table_quality"]["quality"], 80)
        self.assertTrue(payload["agree"])
        self.assertIn("pixel_estimate", payload)

    def test_inspect_command(self):
        code, out, err = run_cli("inspect", str(self.jpg), "--json")
        self.assertEqual(code, 0, msg=err)
        payload = json.loads(out)
        self.assertFalse(payload["has_exif"])
        self.assertEqual(payload["comments"], ["cli-test"])
        code, out, err = run_cli("inspect", str(self.jpg))
        self.assertIn("exif", out)

    def test_doublejpeg_command(self):
        code, out, err = run_cli("doublejpeg", str(self.jpg), "--json")
        self.assertEqual(code, 0, msg=err)
        payload = json.loads(out)
        self.assertIn("flagged", payload)
        self.assertIn("score", payload)
        code, out, err = run_cli("doublejpeg", str(self.jpg))
        self.assertIn("score", out)

    def test_ela_command(self):
        out_file = self.dir / "ela.pgm"
        code, out, err = run_cli("ela", str(self.jpg), str(out_file), "--quality", "90")
        self.assertEqual(code, 0, msg=err)
        arr = pnm.read_pnm(out_file.read_bytes())
        self.assertEqual(arr.shape, (64, 96))
        self.assertEqual(arr.dtype, np.uint8)

    def test_strip_command(self):
        out_file = self.dir / "clean.jpg"
        code, out, err = run_cli("strip", str(self.jpg), str(out_file))
        self.assertEqual(code, 0, msg=err)
        self.assertLess(out_file.stat().st_size, self.jpg.stat().st_size)
        self.assertTrue(np.array_equal(ja.decode(out_file.read_bytes()), ja.decode(self.jpg.read_bytes())))
        self.assertEqual(ja.parse(out_file.read_bytes()).comments, [])

    def test_demo_command(self):
        code, out, err = run_cli("demo")
        self.assertEqual(code, 0, msg=err)
        for marker in ("PSNR", "rotate90", "crop", "estimated quality", "double-JPEG"):
            self.assertIn(marker, out)

    def test_jepa_command_quick(self):
        code, out, err = run_cli("jepa", "--seeds", "1", "--steps", "20", "--samples", "128")
        self.assertEqual(code, 0, msg=err)
        self.assertIn("eff.rank", out)
        self.assertIn("prediction_only", out)

    def test_error_paths(self):
        code, out, err = run_cli("info", str(self.dir / "missing.jpg"))
        self.assertEqual(code, 1)
        self.assertIn("error", err)
        garbage = self.dir / "garbage.jpg"
        garbage.write_bytes(b"not a jpeg")
        code, out, err = run_cli("info", str(garbage))
        self.assertEqual(code, 1)
        self.assertIn("error", err)

    def test_no_command_prints_help(self):
        code, out, err = run_cli()
        self.assertEqual(code, 0)
        self.assertIn("usage", out.lower())

    def test_module_entry_point(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, "-m", "jpeg_atlas", "--version"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn(ja.__version__, proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
