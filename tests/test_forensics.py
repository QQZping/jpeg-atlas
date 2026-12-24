"""Tests for digital forensics: quantisation tables, double JPEG, ELA, EXIF."""

from __future__ import annotations

import io
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import jpeg_atlas as ja  # noqa: E402
from helpers import pillow_decode, smooth_image, texture_image  # noqa: E402
from jpeg_atlas.core.encoder import scale_quant_table  # noqa: E402
from jpeg_atlas.core.tables import STD_LUMA_QUANT  # noqa: E402
from jpeg_atlas.forensics import double_jpeg as DJ  # noqa: E402
from jpeg_atlas.forensics import ela as ELA  # noqa: E402
from jpeg_atlas.forensics import metadata as MD  # noqa: E402
from jpeg_atlas.forensics import qtables as QT  # noqa: E402


def _photo(seed: int = 0, size: int = 256) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = smooth_image(size, size, seed=seed).astype(np.float64)
    noisy = np.clip(base + rng.normal(0, 15, base.shape), 0, 255)
    return noisy.astype(np.uint8)


def _pil_save(img: np.ndarray, quality: int, subsampling: int = 2, **kw) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format="JPEG", quality=quality, subsampling=subsampling, **kw)
    return buf.getvalue()


def _pil_load(data: bytes) -> np.ndarray:
    from PIL import Image

    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


# ---------------------------------------------------------------------------
# EXIF test fixtures: a minimal TIFF writer, independent of the parser
# ---------------------------------------------------------------------------
def build_exif_tiff(endian: str = "<", with_thumbnail: bool = True) -> tuple[bytes, dict]:
    """Build a small but valid EXIF TIFF block in the given byte order."""

    def pack(fmt: str, *vals) -> bytes:
        return struct.pack(endian + fmt, *vals)

    marker = b"II" if endian == "<" else b"MM"
    make = b"AtlasCam\x00"
    model = b"Model-Z\x00"
    dto = b"2026:12:24 10:00:00\x00"
    thumb = b"\xff\xd8\xff\xe0THUMBNAIL\xff\xd9" if with_thumbnail else b""

    ifd0_count = 6
    ifd1_count = 2
    exif_count = 2
    ifd0_off = 8
    ifd0_size = 2 + 12 * ifd0_count + 4
    ifd1_off = ifd0_off + ifd0_size
    ifd1_size = 2 + 12 * ifd1_count + 4
    exif_off = ifd1_off + ifd1_size
    exif_size = 2 + 12 * exif_count + 4
    data_off = exif_off + exif_size

    off_make = data_off
    off_model = off_make + len(make)
    off_xres = off_model + len(model)
    off_dto = off_xres + 8
    off_exp = off_dto + len(dto)
    off_thumb = off_exp + 8
    data = make + model + pack("II", 72, 1) + dto + pack("II", 1, 125) + thumb

    out = bytearray()
    out += marker + pack("H", 42) + pack("I", ifd0_off)

    def entry(tag: int, typ: int, count: int, payload: bytes) -> bytes:
        assert len(payload) == 4
        return pack("HHI", tag, typ, count) + payload

    # IFD0
    out += pack("H", ifd0_count)
    out += entry(0x010F, 2, len(make), pack("I", off_make))
    out += entry(0x0110, 2, len(model), pack("I", off_model))
    out += entry(0x0112, 3, 1, pack("HH", 6, 0))
    out += entry(0x011A, 5, 1, pack("I", off_xres))
    out += entry(0x8769, 4, 1, pack("I", exif_off))
    out += entry(0x0132, 2, len(dto), pack("I", off_dto))
    out += pack("I", ifd1_off if with_thumbnail else 0)

    # IFD1 (thumbnail): always present so the layout is fixed; a missing
    # thumbnail is expressed by a zero offset/length pair.
    out += pack("H", ifd1_count)
    out += entry(0x0201, 4, 1, pack("I", off_thumb if thumb else 0))
    out += entry(0x0202, 4, 1, pack("I", len(thumb)))
    out += pack("I", 0)

    # Exif sub-IFD
    out += pack("H", exif_count)
    out += entry(0x9003, 2, len(dto), pack("I", off_dto))
    out += entry(0x829A, 5, 1, pack("I", off_exp))
    out += pack("I", 0)

    assert len(out) == data_off, (len(out), data_off)
    out += data
    expected = {
        "make": "AtlasCam",
        "model": "Model-Z",
        "orientation": 6,
        "xres": 72.0,
        "datetime_original": "2026:12:24 10:00:00",
        "exposure": 1.0 / 125.0,
        "thumb": thumb,
    }
    return bytes(out), expected


class TestQuantTableEstimation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.photo = _photo(0)

    def test_recovers_tables_across_qualities(self):
        for q in (45, 70, 90):
            for sub in ("444", "420"):
                pix = ja.decode(ja.encode(self.photo, quality=q, subsampling=sub))
                est = QT.estimate_quant_table(pix)
                truth = scale_quant_table(STD_LUMA_QUANT, q)
                match = QT.table_match(est, truth)
                self.assertGreaterEqual(match["known"], 15, msg=f"q={q} {sub}")
                self.assertEqual(match["within1_rate"], 1.0, msg=f"q={q} {sub}")
                self.assertGreaterEqual(match["exact_rate"], 0.9, msg=f"q={q} {sub}")
                quality, err = QT.quality_from_estimated_table(est)
                self.assertLessEqual(abs(quality - q), 1, msg=f"q={q} {sub} -> {quality}")

    def test_estimate_quality_report(self):
        pix = ja.decode(ja.encode(self.photo, quality=72, subsampling="420"))
        rep = QT.estimate_quality(pix)
        self.assertLessEqual(abs(rep["quality"] - 72), 1)
        self.assertGreater(rep["known_positions"], 20)
        self.assertEqual(rep["total_positions"], 64)
        self.assertGreater(rep["coverage"], 0.3)
        table = np.array(rep["estimated_table"])
        self.assertEqual(table.shape, (8, 8))
        self.assertEqual(int(table[0, 0]), int(scale_quant_table(STD_LUMA_QUANT, 72)[0, 0]))

    def test_flat_image_has_no_evidence(self):
        pix = np.full((64, 64, 3), 120, dtype=np.uint8)
        rep = QT.estimate_quality(pix)
        self.assertEqual(rep["quality"], 0)
        self.assertLess(rep["known_positions"], 8)

    def test_grayscale_and_too_small(self):
        g = _photo(1)[..., 0]
        pix = ja.decode(ja.encode(g, quality=60))
        self.assertEqual(pix.ndim, 2)
        est = QT.estimate_quant_table(pix)
        self.assertGreaterEqual(QT.table_match(est, scale_quant_table(STD_LUMA_QUANT, 60))["known"], 15)
        with self.assertRaises(ValueError):
            QT.dct_coefficients(np.zeros((4, 4, 3), dtype=np.uint8))

    def test_luma_plane_conversions(self):
        rgb = _photo(2)[:16, :16]
        gray = QT.luma_plane(rgb)
        self.assertEqual(gray.shape, (16, 16))
        np.testing.assert_allclose(gray, 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])
        self.assertEqual(QT.luma_plane(gray)[0, 0], gray[0, 0])
        self.assertEqual(QT.luma_plane(rgb[..., :1]).shape, (16, 16))
        with self.assertRaises(ValueError):
            QT.luma_plane(np.zeros((4, 4, 2)))


class TestDoubleJPEG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.photo = _photo(0)
        cls.single = _pil_load(_pil_save(cls.photo, 60))
        cls.double = _pil_load(_pil_save(_pil_load(_pil_save(cls.photo, 50)), 90))

    def test_single_compression_not_flagged(self):
        rep = DJ.double_jpeg_report(self.single)
        self.assertFalse(rep["flagged"], msg=f"score={rep['score']} period={rep['best_period']}")
        self.assertLess(rep["score"], DJ.DEFAULT_COMB_THRESHOLD)

    def test_double_compression_flagged(self):
        rep = DJ.double_jpeg_report(self.double)
        self.assertTrue(rep["flagged"], msg=f"score={rep['score']} period={rep['best_period']}")
        self.assertGreater(rep["score"], DJ.DEFAULT_COMB_THRESHOLD)
        self.assertIsNotNone(rep["best_period"])
        self.assertGreaterEqual(len(rep["comb"]["per_position"]), 4)
        self.assertEqual(len(rep["comb"]["per_position"][0]), 4)

    def test_detect_boolean_and_threshold(self):
        self.assertTrue(DJ.detect_double_jpeg(self.double))
        self.assertFalse(DJ.detect_double_jpeg(self.single))
        rep = DJ.double_jpeg_report(self.double, threshold=1000.0)
        self.assertFalse(rep["flagged"])
        self.assertIn("verdict", rep)

    def test_benford_statistics(self):
        coeffs = QT.dct_coefficients(self.single)
        stats = DJ.benford_stats(coeffs)
        self.assertEqual(len(stats["histogram"]), 9)
        self.assertAlmostEqual(sum(stats["histogram"]), 1.0, places=6)
        self.assertGreaterEqual(stats["tvd"], 0.0)
        self.assertLessEqual(stats["tvd"], 1.0)
        self.assertGreater(stats["n"], 500)
        self.assertTrue(np.isfinite(stats["chi2"]))
        np.testing.assert_allclose(DJ.BENFORD.sum(), 1.0, atol=1e-12)

    def test_benford_empty_input(self):
        coeffs = QT.dct_coefficients(np.full((32, 32, 3), 128, dtype=np.uint8))
        stats = DJ.benford_stats(coeffs)
        self.assertEqual(stats["n"], 0)
        self.assertTrue(np.isnan(stats["tvd"]))

    def test_comb_analysis_structure(self):
        coeffs = QT.dct_coefficients(self.double)
        table = QT.estimate_quant_table(self.double)
        comb = DJ.comb_analysis(coeffs, table)
        self.assertIn("max_enrichment", comb)
        self.assertIn("per_position", comb)
        self.assertEqual(len(comb["per_position"]), len(DJ.DEFAULT_POSITIONS))
        for item in comb["per_position"]:
            self.assertIn(item["position"], DJ.DEFAULT_POSITIONS)
            self.assertGreaterEqual(item["enrichment"], 0.0)


class TestELA(unittest.TestCase):
    def test_ela_map_matches_recompression_difference(self):
        img = texture_image(64, 64, seed=3)
        diff = ELA.ela_map(img, quality=90)
        rec = ja.decode(ja.encode(img, quality=90, subsampling="444"))
        expected = np.abs(rec.astype(float) - img.astype(float)).mean(axis=2)
        np.testing.assert_allclose(diff, expected, atol=1e-12)
        self.assertEqual(diff.shape, img.shape[:2])

    def test_flat_image_has_zero_ela(self):
        flat = np.full((32, 32, 3), 128, dtype=np.uint8)
        stats = ELA.ela_stats(flat)
        self.assertEqual(stats["mean"], 0.0)
        self.assertEqual(stats["max"], 0.0)

    def test_ela_image_scaling_and_clipping(self):
        img = texture_image(48, 48, seed=4)
        diff = ELA.ela_map(img)
        out = ELA.ela_image(img, scale=15.0)
        self.assertEqual(out.dtype, np.uint8)
        np.testing.assert_array_equal(out, np.clip(diff * 15.0, 0, 255).astype(np.uint8))

    def test_ela_stats_shape(self):
        img = texture_image(64, 64, seed=5)
        stats = ELA.ela_stats(img)
        self.assertGreater(stats["mean"], 0.0)
        self.assertGreaterEqual(stats["p99"], stats["p95"])
        self.assertGreaterEqual(stats["max"], stats["p99"])
        self.assertGreaterEqual(stats["peak_block_ratio"], 1.0)
        self.assertEqual(len(stats["top_blocks"]), 5)
        errs = [b["mean_error"] for b in stats["top_blocks"]]
        self.assertEqual(errs, sorted(errs, reverse=True))

    def test_ela_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            ELA.ela_map(np.zeros((16, 16, 3), dtype=np.float32))
        with self.assertRaises(ValueError):
            ELA.ela_map(np.zeros((16, 16, 2), dtype=np.uint8))


class TestBlockArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(7)
        base = smooth_image(256, 256, seed=7).astype(np.float64)
        cls.photo = np.clip(base + rng.normal(0, 15, base.shape), 0, 255).astype(np.uint8)
        cls.pix = ja.decode(ja.encode(cls.photo, quality=65, subsampling="420"))

    def test_jpeg_blockiness_above_uncompressed(self):
        jb = ELA.blockiness_score(self.pix)
        raw = ELA.blockiness_score(self.photo)
        self.assertGreater(jb["blockiness"], 1.15)
        self.assertLess(raw["blockiness"], 1.02)
        rng = np.random.default_rng(1)
        noise = rng.integers(0, 256, size=(128, 128, 3)).astype(np.uint8)
        self.assertLess(ELA.blockiness_score(noise)["blockiness"], 1.02)

    def test_boundary_profile_peaks_at_block_boundary(self):
        prof = ELA.boundary_profile(self.pix)
        self.assertEqual(len(prof["horizontal"]), 8)
        self.assertEqual(int(np.argmax(prof["horizontal"])), 7)
        self.assertEqual(int(np.argmax(prof["vertical"])), 7)

    def test_grid_detection_aligned(self):
        g = ELA.estimate_block_grid(self.pix)
        self.assertEqual(tuple(g["best_offset"]), (0, 0))
        self.assertTrue(g["aligned"])
        self.assertGreater(g["contrast"], 0.1)
        scores = np.array(g["scores"])
        self.assertEqual(scores.shape, (8, 8))

    def test_grid_detection_after_crop(self):
        for dy, dx in [(3, 5), (1, 1), (7, 2)]:
            g = ELA.estimate_block_grid(self.pix[dy:, dx:])
            self.assertFalse(g["aligned"])
            self.assertEqual(tuple(g["best_offset"]), ((8 - dy) % 8, (8 - dx) % 8))
            self.assertGreater(g["contrast"], 0.1)


class TestMetadata(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.photo = _photo(2, size=96)

    def test_exif_roundtrip_both_endians(self):
        for endian in ("<", ">"):
            tiff, expected = build_exif_tiff(endian, with_thumbnail=True)
            app1 = b"Exif\x00\x00" + tiff
            for source in (app1, tiff):
                info = MD.parse_exif(source)
                self.assertTrue(info["present"])
                self.assertEqual(info["byte_order"], "little" if endian == "<" else "big")
                self.assertEqual(info["fields"]["Make"], expected["make"])
                self.assertEqual(info["fields"]["Model"], expected["model"])
                self.assertEqual(info["fields"]["Orientation"], expected["orientation"])
                self.assertEqual(info["orientation_name"], "right-top")
                self.assertAlmostEqual(info["fields"]["XResolution"], expected["xres"])
                self.assertEqual(info["exif"]["DateTimeOriginal"], expected["datetime_original"])
                self.assertAlmostEqual(info["exif"]["ExposureTime"], expected["exposure"], places=6)
                self.assertEqual(info["thumbnail_length"], len(expected["thumb"]))
                self.assertEqual(MD.exif_thumbnail(source), expected["thumb"])
                self.assertFalse(info["gps_present"])

    def test_exif_without_thumbnail(self):
        tiff, _ = build_exif_tiff("<", with_thumbnail=False)
        info = MD.parse_exif(tiff)
        self.assertIsNone(info["thumbnail_offset"])
        self.assertIsNone(MD.exif_thumbnail(tiff))

    def test_invalid_inputs(self):
        with self.assertRaises(MD.ExifError):
            MD.parse_exif(b"garbage")
        with self.assertRaises(MD.ExifError):
            MD.parse_exif(b"II*\x00\x08\x00\x00\x00")  # header only, IFD truncated
        with self.assertRaises(MD.ExifError):
            MD.parse_exif(b"XX*\x00\x08\x00\x00\x00")
        with self.assertRaises(MD.ExifError):
            MD.parse_exif(b"II\x2b\x00\x08\x00\x00\x00")
        jpeg_no_exif = ja.encode(self.photo, quality=70)
        with self.assertRaises(MD.ExifError):
            MD.parse_exif(jpeg_no_exif)

    def test_pillow_written_exif(self):
        from PIL import Image

        ex = Image.Exif()
        ex[0x010F] = "AtlasCam"
        ex[0x0110] = "Model-P"
        ex[0x0112] = 1
        ex[0x0131] = "jpeg-atlas"
        data = _pil_save(self.photo, 80, exif=ex.tobytes())
        info = MD.parse_exif(data)
        self.assertEqual(info["fields"]["Make"], "AtlasCam")
        self.assertEqual(info["fields"]["Model"], "Model-P")
        self.assertEqual(info["fields"]["Software"], "jpeg-atlas")
        self.assertEqual(info["orientation_name"], "top-left")

    def test_metadata_report(self):
        from PIL import Image

        ex = Image.Exif()
        ex[0x010F] = "AtlasCam"
        data = _pil_save(self.photo, 80, exif=ex.tobytes(), comment=b"note")
        rep = MD.metadata_report(data)
        self.assertTrue(rep["has_exif"])
        self.assertEqual(rep["comments"], ["note"])
        self.assertEqual(rep["jfif"]["density"], (1, 1))
        self.assertIsNone(rep["adobe"])
        self.assertFalse(rep["has_icc"])
        self.assertEqual(rep["exif"]["fields"]["Make"], "AtlasCam")

    def test_metadata_report_without_exif(self):
        data = ja.encode(self.photo, quality=70)
        rep = MD.metadata_report(data)
        self.assertFalse(rep["has_exif"])
        self.assertIn("error", rep["exif"])

    def test_strip_metadata_keeps_pixels(self):
        from PIL import Image

        ex = Image.Exif()
        ex[0x010F] = "AtlasCam"
        data = _pil_save(self.photo, 85, exif=ex.tobytes(), comment=b"secret")
        stripped = MD.strip_metadata(data)
        self.assertLess(len(stripped), len(data))
        self.assertTrue(np.array_equal(ja.decode(stripped), ja.decode(data)))
        rep = MD.metadata_report(stripped)
        self.assertFalse(rep["has_exif"])
        self.assertEqual(rep["comments"], [])
        # coefficients untouched as well
        np.testing.assert_array_equal(ja.parse(stripped).coefficients[0], ja.parse(data).coefficients[0])

    def test_strip_metadata_flags(self):
        from PIL import Image

        ex = Image.Exif()
        ex[0x010F] = "AtlasCam"
        data = _pil_save(self.photo, 85, exif=ex.tobytes(), comment=b"secret")
        keep_exif = MD.strip_metadata(data, keep_exif=True)
        rep = MD.metadata_report(keep_exif)
        self.assertTrue(rep["has_exif"])
        self.assertEqual(rep["comments"], [])
        self.assertGreater(len(keep_exif), len(MD.strip_metadata(data)))

    def test_icc_passthrough(self):
        # fabricate an APP2 ICC_PROFILE segment and splice it into a stream
        from jpeg_atlas.core import markers as M

        data = ja.encode(self.photo, quality=70)
        icc_payload = b"ICC_PROFILE\x00" + bytes([1, 1]) + b"fake-icc-profile-bytes"
        jf = ja.parse(data)
        jf.app_segments.append((M.APP2, icc_payload))
        with_icc = jf.to_bytes()
        rep = MD.metadata_report(with_icc)
        self.assertTrue(rep["has_icc"])
        self.assertEqual(rep["icc_chunks"][0]["chunks"], 1)
        dropped = MD.strip_metadata(with_icc)
        self.assertFalse(MD.metadata_report(dropped)["has_icc"])
        kept = MD.strip_metadata(with_icc, keep_icc=True)
        self.assertTrue(MD.metadata_report(kept)["has_icc"])
        self.assertTrue(np.array_equal(ja.decode(kept), ja.decode(with_icc)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
