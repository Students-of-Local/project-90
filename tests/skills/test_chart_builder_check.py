import copy
import importlib.util
import json
import re
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "chart-builder" / "scripts"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("chart_builder_render", _SKILL / "render.py")
check = _load("chart_builder_check", _SKILL / "check.py")

CARD = {
    "chart": "bar",
    "title": "Support tickets fell 22% after the new help center",
    "subtitle": "Weekly volume, all channels",
    "x_label": "Week",
    "y_label": "Tickets",
    "unit": None,
    "source": "Support ops, 9 Mar 2026",
    "series": [
        {
            "name": "Tickets",
            "color": None,
            "points": [
                {"x": "W1", "y": 1240},
                {"x": "W2", "y": 1180},
                {"x": "W3", "y": 1095},
                {"x": "W4", "y": 1024},
            ],
        }
    ],
    "annotations": [{"x": "W3", "text": "Help center live"}],
}
INPUT = "OUT: /tmp/chart.svg\n" + json.dumps(CARD)
CASE = {"input": INPUT, "expected": CARD}


def envelope(card=None) -> str:
    body, fixes = render.render_card(json.dumps(CARD if card is None else card))
    assert not fixes, fixes
    return json.dumps(body)


def mutate(fn) -> str:
    body = json.loads(envelope())
    fn(body)
    return json.dumps(body)


class TestChartBuilderRender(unittest.TestCase):
    def test_renderer_emits_svg_and_spec(self):
        body = json.loads(envelope())
        self.assertEqual(set(body), {"svg", "png", "png_note", "spec"})
        self.assertTrue(body["svg"].startswith("<svg"))
        self.assertTrue(body["svg"].rstrip().endswith("</svg>"))
        self.assertIsNone(body["png"])
        self.assertIn("PNG", body["png_note"])

    def test_renderer_rejects_empty_bad_json_and_fences(self):
        for raw in ("", "not json", "```json\n{}\n```"):
            body, fixes = render.render_card(raw)
            self.assertIsNone(body)
            self.assertTrue(fixes)

    def test_renderer_rejects_wrong_types_and_extra_keys(self):
        broken = copy.deepcopy(CARD)
        broken["series"][0]["points"][0]["y"] = "1240"
        self.assertTrue(render.render_card(json.dumps(broken))[1])
        extra = copy.deepcopy(CARD)
        extra["accent"] = "#0F6B5C"
        self.assertTrue(render.render_card(json.dumps(extra))[1])
        self.assertTrue(render.render_card(json.dumps({}))[1])

    def test_two_cards_render_differently(self):
        other = copy.deepcopy(CARD)
        other["title"] = "Tickets held flat through the quarter"
        self.assertNotEqual(envelope(), envelope(other))

    def test_all_eight_chart_types_render_and_pass(self):
        samples = {
            "bar": CARD,
            "line": {
                **CARD,
                "annotations": [],
                "chart": "line",
                "series": [
                    {
                        "name": "p95",
                        "color": None,
                        "points": [
                            {"x": "Jan", "y": 214},
                            {"x": "Feb", "y": 228},
                            {"x": "Mar", "y": 252},
                        ],
                    }
                ],
            },
            "area": {
                **CARD,
                "annotations": [],
                "chart": "area",
                "series": [
                    {
                        "name": "Stored",
                        "color": None,
                        "points": [
                            {"x": "Jan", "y": 18.4},
                            {"x": "Feb", "y": 23.1},
                            {"x": "Mar", "y": 27.8},
                        ],
                    }
                ],
            },
            "scatter": {
                **CARD,
                "annotations": [],
                "chart": "scatter",
                "series": [
                    {
                        "name": "Run A",
                        "color": None,
                        "points": [
                            {"x": "200", "y": 0.2},
                            {"x": "400", "y": 0.4},
                            {"x": "600", "y": 0.9},
                        ],
                    }
                ],
            },
            "pie": {
                **CARD,
                "chart": "pie",
                "unit": "%",
                "annotations": [],
                "series": [
                    {
                        "name": "Revenue",
                        "color": None,
                        "points": [
                            {"x": "Direct", "y": 58.2},
                            {"x": "Partner", "y": 21.4},
                            {"x": "Retail", "y": 13.1},
                            {"x": "Other", "y": 7.3},
                        ],
                    }
                ],
            },
            "histogram": {
                **CARD,
                "annotations": [],
                "chart": "histogram",
                "series": [
                    {
                        "name": "Requests",
                        "color": None,
                        "points": [
                            {"x": "0-50 ms", "y": 380},
                            {"x": "50-100 ms", "y": 455},
                            {"x": "100-150 ms", "y": 244},
                        ],
                    }
                ],
            },
            "stacked_bar": {
                **CARD,
                "chart": "stacked_bar",
                "annotations": [],
                "series": [
                    {
                        "name": "Americas",
                        "color": None,
                        "points": [{"x": "Q1", "y": 8.2}, {"x": "Q2", "y": 8.6}],
                    },
                    {
                        "name": "EMEA",
                        "color": None,
                        "points": [{"x": "Q1", "y": 5.4}, {"x": "Q2", "y": 6.1}],
                    },
                ],
            },
            "grouped_bar": {
                **CARD,
                "chart": "grouped_bar",
                "annotations": [],
                "series": [
                    {
                        "name": "Monthly",
                        "color": "#B4532A",
                        "points": [{"x": "Q1", "y": 1840}, {"x": "Q2", "y": 1710}],
                    },
                    {
                        "name": "Annual",
                        "color": None,
                        "points": [{"x": "Q1", "y": 3120}, {"x": "Q2", "y": 3480}],
                    },
                ],
            },
        }
        for chart, card in samples.items():
            with self.subTest(chart=chart):
                body, fixes = render.render_card(json.dumps(card))
                self.assertEqual(fixes, [])
                runtime = check.check_runtime(
                    "OUT: /tmp/c.svg\n" + json.dumps(card), json.dumps(body)
                )
                self.assertEqual(runtime, [])
                grade = check.check_grade(
                    {"input": "OUT: /tmp/c.svg\n" + json.dumps(card), "expected": card},
                    json.dumps(body),
                )
                self.assertEqual(grade, [])


class TestChartBuilderCheck(unittest.TestCase):
    def test_valid_passes_both_layers(self):
        self.assertEqual(check.check_runtime(INPUT, envelope()), [])
        self.assertEqual(check.check_grade(CASE, envelope()), [])

    def test_bare_card_passes_both_layers(self):
        raw = json.dumps(CARD)
        self.assertEqual(check.check_runtime(INPUT, raw), [])
        self.assertEqual(check.check_grade(CASE, raw), [])

    def test_bare_peer_card_fails_grade(self):
        other = copy.deepcopy(CARD)
        other["title"] = "Latency doubled during the migration"
        other["annotations"] = []
        raw = json.dumps(other)
        self.assertTrue(check.check_grade(CASE, raw))
        self.assertNotIn("Latency doubled", " ".join(check.check_runtime(INPUT, raw)))

    def test_runtime_fix_lines_do_not_name_data_values(self):
        other = copy.deepcopy(CARD)
        other["series"][0]["points"][3]["y"] = 1300
        messages = " ".join(check.check_runtime(INPUT, json.dumps(other)))
        for value in ("1,300", "1300", "1,024", "1024", "Support tickets"):
            self.assertNotIn(value, messages)

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_fences_fail(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + envelope() + "\n```"))

    def test_empty_svg_fails(self):
        broken = mutate(lambda body: body.__setitem__("svg", ""))
        self.assertTrue(check.check_grade(CASE, broken))

    def test_missing_series_fails(self):
        card = copy.deepcopy(CARD)
        card["series"].append(
            {
                "name": "Chat",
                "color": None,
                "points": [
                    {"x": "W1", "y": 320},
                    {"x": "W2", "y": 298},
                    {"x": "W3", "y": 275},
                    {"x": "W4", "y": 260},
                ],
            }
        )
        self.assertTrue(check.check_grade(CASE, envelope(card)))

    def test_dropped_point_fails(self):
        card = copy.deepcopy(CARD)
        card["series"][0]["points"].pop()
        self.assertTrue(check.check_grade(CASE, envelope(card)))

    def test_wrong_value_fails_grade(self):
        card = copy.deepcopy(CARD)
        card["series"][0]["points"][3]["y"] = 1300
        self.assertTrue(check.check_grade(CASE, envelope(card)))

    def test_unlabeled_axis_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg",
                re.sub(
                    r'<text[^>]*data-role="x-axis-title"[^>]*>.*?</text>',
                    "",
                    body["svg"],
                    flags=re.S,
                ),
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_missing_unit_in_axis_title_fails(self):
        card = copy.deepcopy(CARD)
        card["unit"] = "$M"
        body, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        broken = json.loads(json.dumps(body))
        broken["svg"] = broken["svg"].replace("Tickets ($M)", "Tickets")
        self.assertTrue(
            check.check_grade(
                {"input": "OUT: /tmp/c.svg\n" + json.dumps(card), "expected": card},
                json.dumps(broken),
            )
        )

    def test_missing_point_mark_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg",
                re.sub(
                    r'<rect[^>]*data-x="W4"[^>]*>.*?</rect>',
                    "",
                    body["svg"],
                    flags=re.S,
                ),
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_invalid_xml_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg", body["svg"].replace("</svg>", "</svgx>")
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_vertical_gridline_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg",
                body["svg"].replace(
                    "</svg>",
                    '<line x1="500" y1="200" x2="500" y2="600" stroke="#E6EBE8" '
                    'data-role="gridline"/></svg>',
                ),
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_rainbow_color_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg",
                body["svg"].replace(
                    "</svg>",
                    '<rect x="10" y="10" width="20" height="20" fill="#FF00AA"/></svg>',
                ),
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_extra_key_fails(self):
        broken = mutate(lambda body: body["spec"].__setitem__("accent", "#0F6B5C"))
        self.assertTrue(check.check_grade(CASE, broken))

    def test_wrong_viewbox_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg",
                body["svg"].replace('viewBox="0 0 1200 720"', 'viewBox="0 0 800 600"'),
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_wrong_title_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg",
                body["svg"].replace(
                    "Support tickets fell 22% after the new help center",
                    "Support tickets by week",
                ),
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_non_finite_value_fails(self):
        body = json.loads(envelope())
        body["spec"]["series"][0]["points"][2]["y"] = float("nan")
        self.assertTrue(check.check_grade(CASE, json.dumps(body)))

    def test_cross_case_answer_fails(self):
        other = copy.deepcopy(CARD)
        other["title"] = "Storage passed 40 TB in June"
        other["annotations"] = []
        other["series"][0]["points"] = [
            {"x": "Jan", "y": 18.4},
            {"x": "Feb", "y": 23.1},
        ]
        self.assertTrue(check.check_grade(CASE, envelope(other)))

    def test_tiny_type_fails(self):
        broken = mutate(
            lambda body: body.__setitem__(
                "svg", body["svg"].replace('font-size="11.5"', 'font-size="8"')
            )
        )
        self.assertTrue(check.check_grade(CASE, broken))

    def test_missing_line_end_label_fails(self):
        card = copy.deepcopy(CARD)
        card["chart"] = "line"
        body, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        broken = json.loads(json.dumps(body))
        broken["svg"] = broken["svg"].replace("Tickets 1,024", "")
        self.assertTrue(
            check.check_grade(
                {"input": "OUT: /tmp/c.svg\n" + json.dumps(card), "expected": card},
                json.dumps(broken),
            )
        )


if __name__ == "__main__":
    unittest.main()
