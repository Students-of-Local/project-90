import importlib.util
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
EXPORT_PATH = REPO / "scripts" / "p90_export_chart.py"
DEV_PATH = REPO / "skills" / "editorial-chart-spec" / "evals" / "dev.jsonl"

_spec = importlib.util.spec_from_file_location("p90_export_chart", EXPORT_PATH)
EXPORT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(EXPORT)

CASES = [
    json.loads(line)
    for line in DEV_PATH.read_text(encoding="utf-8").splitlines()
    if line.strip()
]


def card_of(case):
    return json.loads(json.dumps({key: value for key, value in case["expected"].items() if key != "unit"}))


class P90ExportChartTest(unittest.TestCase):
    def test_line_chart_exports_svg_and_2x_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "revenue.svg"
            png_path = Path(tmp) / "revenue.png"
            report = EXPORT.export_chart(card_of(CASES[0]), svg_path, png_path)

            self.assertTrue(svg_path.is_file())
            svg = svg_path.read_text(encoding="utf-8")
            self.assertTrue(svg.lstrip().startswith("<svg"))
            self.assertIn('viewBox="0 0 760 480"', svg)
            ET.fromstring(svg)

            self.assertTrue(png_path.is_file())
            with Image.open(png_path) as image:
                self.assertEqual(image.size, (1520, 960))
                rgb = image.convert("RGB")
                colors = rgb.getcolors(maxcolors=200000) or []
                self.assertGreater(len(colors), 20, "PNG is blank or near-blank")
                dark = sum(count for count, color in colors if sum(color) < 300)
                self.assertGreater(dark, 2000, "PNG has almost no drawn ink")
                self.assertGreater(rgb.getbbox()[2] - rgb.getbbox()[0], 1000)
            self.assertEqual(report["expected_size"], (1520, 960))

    def test_every_chart_type_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case in CASES:
                chart_type = case["expected"]["chart_type"]
                svg_path = Path(tmp) / f"{chart_type}.svg"
                png_path = Path(tmp) / f"{chart_type}.png"
                EXPORT.export_chart(card_of(case), svg_path, png_path)
                with Image.open(png_path) as image:
                    self.assertEqual(image.size, (1520, 960), chart_type)
                    colors = image.convert("RGB").getcolors(maxcolors=200000) or []
                    self.assertGreater(len(colors), 10, chart_type)

    def test_heatmap_png_has_filled_cells(self):
        heatmap = next(
            case for case in CASES if case["expected"]["chart_type"] == "heatmap"
        )
        with tempfile.TemporaryDirectory() as tmp:
            png_path = Path(tmp) / "heatmap.png"
            EXPORT.export_chart(card_of(heatmap), Path(tmp) / "heatmap.svg", png_path)
            with Image.open(png_path) as image:
                rgb = image.convert("RGB")
                sample = rgb.crop((400, 500, 700, 700))
                colors = sample.getcolors(maxcolors=200000) or []
                self.assertGreater(len(colors), 5)

    def test_invalid_card_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken = card_of(CASES[0])
            broken["chart_type"] = "pie"
            with self.assertRaises(ValueError):
                EXPORT.export_chart(
                    broken, Path(tmp) / "bad.svg", Path(tmp) / "bad.png"
                )
            broken = card_of(CASES[0])
            broken["series"][0]["values"] = [1, 2]
            with self.assertRaises(ValueError):
                EXPORT.export_chart(
                    broken, Path(tmp) / "bad.svg", Path(tmp) / "bad.png"
                )


if __name__ == "__main__":
    unittest.main()
