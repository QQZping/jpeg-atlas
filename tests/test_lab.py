"""Tests for the single-file HTML lab and its SVG chart builders."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jpeg_atlas import lab  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results" / "all.json"
DASHBOARD = ROOT / "reports" / "dashboard.html"


def _load_results() -> dict:
    if not RESULTS.exists():
        raise unittest.SkipTest("benchmark results not generated yet")
    return json.loads(RESULTS.read_text(encoding="utf-8"))


class TestSVGBuilders(unittest.TestCase):
    def test_line_chart_structure(self):
        svg = lab.svg_line_chart(
            [
                {"name": "ours", "points": [(1.0, 30.0), (2.0, 34.0), (3.0, 37.5)]},
                {"name": "ref", "points": [(1.0, 30.1), (2.0, 33.9), (3.0, 37.2)], "dashed": True},
            ],
            "bits per pixel",
            "PSNR (dB)",
        )
        self.assertTrue(svg.startswith("<svg"))
        self.assertTrue(svg.endswith("</svg>"))
        self.assertNotIn("NaN", svg)
        self.assertEqual(svg.count("<polyline"), 2)
        self.assertEqual(svg.count("<circle"), 6)
        self.assertIn("ours", svg)
        self.assertIn("PSNR (dB)", svg)
        self.assertIn('stroke-dasharray="6 4"', svg)

    def test_line_chart_edge_cases(self):
        self.assertEqual(lab.svg_line_chart([], "x", "y"), "<svg></svg>")
        one = lab.svg_line_chart([{"name": "p", "points": [(5.0, 5.0)]}], "x", "y")
        self.assertNotIn("NaN", one)
        flat = lab.svg_line_chart([{"name": "p", "points": [(1.0, 2.0), (2.0, 2.0)]}], "x", "y")
        self.assertNotIn("NaN", flat)

    def test_bar_chart_structure_and_negative(self):
        svg = lab.svg_bar_chart(
            ["a", "b"],
            [{"name": "s1", "values": [1.0, 2.0]}, {"name": "s2", "values": [0.5, 1.5]}],
            "value",
        )
        self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
        self.assertEqual(svg.count("<rect"), 6)  # 4 bars + 2 legend swatches
        self.assertNotIn("NaN", svg)
        neg = lab.svg_bar_chart(["a"], [{"name": "s", "values": [-2.0]}, {"name": "t", "values": [3.0]}], "v")
        self.assertNotIn("NaN", neg)
        self.assertEqual(lab.svg_bar_chart([], [], "v"), "<svg></svg>")
        self.assertEqual(lab.svg_bar_chart(["a"], [{"name": "s", "values": [None]}], "v"), "<svg></svg>")

    def test_bar_chart_rect_count(self):
        svg = lab.svg_bar_chart(["a", "b"], [{"name": "s1", "values": [1.0, 2.0]}], "value")
        # 2 bars + 1 legend swatch
        self.assertEqual(svg.count("<rect"), 3)

    def test_strip_plot(self):
        svg = lab.svg_strip_plot(
            [
                {"name": "single", "values": [0.5, 1.1, 1.4]},
                {"name": "double", "values": [2.5, 5.0, 9.0]},
            ],
            threshold=2.2,
        )
        self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
        self.assertEqual(svg.count("<circle"), 6)
        self.assertIn("threshold 2.20", svg)
        self.assertNotIn("NaN", svg)
        self.assertEqual(lab.svg_strip_plot([], None), "<svg></svg>")
        self.assertNotIn("NaN", lab.svg_strip_plot([{"name": "g", "values": [3.0]}], threshold=1.0))


class TestDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = _load_results()
        cls.html = lab.build_dashboard(cls.results)

    def test_build_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            lab.build_dashboard([])
        with self.assertRaises(ValueError):
            lab.build_dashboard({"codec": {}})

    def test_document_shell(self):
        doc = self.html
        self.assertTrue(doc.startswith("<!DOCTYPE html>"))
        self.assertTrue(doc.rstrip().endswith("</html>"))
        self.assertIn('<meta charset="utf-8">', doc)
        self.assertIn("jpeg-atlas", doc)

    def test_self_contained(self):
        doc = self.html
        self.assertEqual(doc.count("<script"), 0)
        self.assertEqual(doc.count("<link"), 0)
        self.assertEqual(doc.count("<img"), 0)
        self.assertIsNone(re.search(r"https?://|//cdn|@import|url\(", doc))

    def test_sections_present(self):
        for section in ("flow", "codec", "transforms", "forensics", "jepa", "story"):
            self.assertIn(f'<section id="{section}">', self.html)

    def test_charts_are_rendered(self):
        self.assertGreaterEqual(self.html.count("<svg"), 6)
        self.assertNotIn("NaN", self.html)
        self.assertNotIn("undefined", self.html)

    def test_numbers_come_from_results(self):
        cs = self.results["codec"]["summary"]
        self.assertIn(f"{cs['psnr_gap_db']['mean']:+.3f}", self.html)
        # the _num formatter strips the leading zero for values < 1
        stripped = f"{cs['size_ratio']['mean']:.3f}".lstrip("0")
        self.assertIn(stripped, self.html)
        djs = self.results["forensics"]["double_jpeg"]["summary"]
        self.assertIn(f"{djs['auc']:.3f}", self.html)
        for name in self.results["jepa"]["variants"]:
            self.assertIn(name, self.html)
        # no fabricated claim markers
        self.assertNotIn("solved", self.html.lower().replace("completely solved jepa", ""))

    def test_story_section_mentions_verified_and_claimed(self):
        story = self.html[self.html.index('id="story"'):]
        self.assertIn("INTACT", story)
        self.assertIn("SADL", story)
        self.assertIn("claim only", story)
        self.assertIn("JEPA", story)
        self.assertIn("JPEG", story)

    def test_committed_dashboard_is_up_to_date(self):
        if not DASHBOARD.exists():
            self.skipTest("dashboard.html not generated yet")
        committed = DASHBOARD.read_text(encoding="utf-8")
        self.assertEqual(committed, self.html, "reports/dashboard.html is stale: rerun benchmarks/run_all.py")


class TestReport(unittest.TestCase):
    def test_report_markdown_sections(self):
        try:
            from benchmarks import run_all as bench_run_all
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"benchmarks package unavailable: {exc}")
        results = _load_results()
        report = bench_run_all.render_report(results)
        for heading in (
            "# jpeg-atlas benchmark report",
            "## 1. Baseline codec vs libjpeg",
            "## 2. Lossless DCT-domain transforms",
            "## 3. Forensics",
            "## 4. JEPA-style latent prediction sandbox",
        ):
            self.assertIn(heading, report)
        self.assertIn("ROC-AUC", report)
        self.assertGreater(len(report.splitlines()), 60)


if __name__ == "__main__":
    unittest.main(verbosity=2)
