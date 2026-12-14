import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "editorial-chart-spec"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("editorial_chart_render", SKILL / "scripts" / "render.py")
CHECK = _load("editorial_chart_check", SKILL / "scripts" / "check.py")

DEV_CASES = [
    json.loads(line)
    for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]


def card_of(case):
    expected = case["expected"]
    card = {key: expected[key] for key in CHECK.DATA_KEYS if key in expected}
    card["data_lines"] = [
        entry["name"] + ": " + ", ".join(json.dumps(value) for value in entry["values"])
        for entry in expected["series"]
    ]
    return card


def with_card(svg, mutate):
    card = json.loads(CHECK.CARD_RE.findall(svg)[0])
    mutate(card)
    payload = json.dumps(card, separators=(",", ":"), ensure_ascii=True)
    return CHECK.CARD_RE.sub(lambda _m: "<!--p90-card " + payload + "-->", svg, count=1)


def render(case):
    normalised, fixes = RENDER.validate_card(json.loads(json.dumps(card_of(case))))
    assert not fixes, fixes
    return RENDER.render_svg(normalised)


def grade(case, svg):
    return CHECK.check_grade(case, svg)


class EditorialChartSpecCheckTest(unittest.TestCase):
    def test_every_dev_case_passes_runtime_and_grade(self):
        self.assertGreaterEqual(len(DEV_CASES), 8)
        for case in DEV_CASES:
            svg = render(case)
            self.assertEqual(CHECK.check_runtime(case["input"], svg), [], case["id"])
            self.assertEqual(grade(case, svg), [], case["id"])

    def test_all_chart_types_are_covered(self):
        kinds = {case["expected"]["chart_type"] for case in DEV_CASES}
        self.assertEqual(kinds, set(CHECK.CHART_TYPES))

    def test_wrong_value_fails(self):
        case = DEV_CASES[0]
        broken = json.loads(json.dumps(case))
        broken["expected"]["series"][0]["values"][0] = 99.9
        svg = render(broken)
        self.assertTrue(grade(case, svg))
        self.assertTrue(CHECK.check_runtime(case["input"], svg))

    def test_missing_field_fails(self):
        case = DEV_CASES[1]
        svg = with_card(render(case), lambda card: card.pop("source_note"))
        self.assertTrue(CHECK.check_runtime(case["input"], svg))
        self.assertTrue(grade(case, svg))
        normalised, fixes = RENDER.validate_card(card_of(case) | {"source_note": ""})
        self.assertIsNone(normalised)
        self.assertTrue(fixes)

    def test_extra_field_fails(self):
        case = DEV_CASES[2]
        svg = with_card(render(case), lambda card: card.update({"unit": "USD millions", "y_min": 0}))
        self.assertTrue(CHECK.check_runtime(case["input"], svg))
        self.assertTrue(grade(case, svg))
        normalised, fixes = RENDER.validate_card(card_of(case) | {"unit": "USD millions"})
        self.assertIsNone(normalised)
        self.assertTrue(any("unknown keys" in line for line in fixes))

    def test_wrong_chart_type_fails(self):
        case = DEV_CASES[3]
        broken = json.loads(json.dumps(case))
        broken["expected"]["chart_type"] = (
            "bar" if case["expected"]["chart_type"] != "bar" else "line"
        )
        svg = render(broken)
        self.assertTrue(grade(case, svg))

    def test_paraphrased_title_fails(self):
        case = DEV_CASES[4]
        broken = json.loads(json.dumps(case))
        broken["expected"]["title"] = "Demo spend and conversion moved together"
        svg = render(broken)
        self.assertTrue(grade(case, svg))

    def test_missing_accent_fails(self):
        case = DEV_CASES[5]
        broken = json.loads(json.dumps(case))
        broken["expected"]["accent_color"] = "#3F6B3A" if case["expected"]["accent_color"] != "#3F6B3A" else "#1F6F5C"
        svg = render(broken)
        self.assertTrue(grade(case, svg))

    def test_malformed_artifact_fails(self):
        case = DEV_CASES[0]
        self.assertTrue(CHECK.check_runtime(case["input"], ""))
        self.assertTrue(
            CHECK.check_runtime(case["input"], "Here is the chart you asked for.")
        )
        self.assertTrue(CHECK.check_runtime(case["input"], "<svg><g></svg>"))
        fenced = "```xml\n" + render(case) + "\n```"
        self.assertTrue(CHECK.check_runtime(case["input"], fenced))

    def test_cross_case_answer_fails(self):
        first, second = DEV_CASES[0], DEV_CASES[1]
        svg = render(second)
        errors = grade(first, svg)
        self.assertTrue(errors)

    def test_truncated_card_fails(self):
        case = DEV_CASES[6]
        svg = render(case)
        broken = svg.replace('"source_note":"', '"source_note":"', 1)
        broken = broken[: broken.index('<g data-role="plot"')]
        self.assertTrue(CHECK.check_structure(broken, card_of(case)))

    def test_top_spine_fails(self):
        case = DEV_CASES[7]
        svg = render(case)
        spine = '<line class="spine" data-role="spine" x1="104.00" y1="148.00" x2="716.00" y2="148.00" stroke="#2E2A24" stroke-width="1"/>'
        broken = svg.replace('<g data-role="plot"', spine + '<g data-role="plot"', 1)
        self.assertTrue(CHECK.check_runtime(case["input"], broken))

    def test_vertical_gridline_fails(self):
        case = DEV_CASES[8]
        svg = render(case)
        grid = '<line class="grid" data-role="grid" x1="300.00" y1="160.00" x2="300.00" y2="380.00" stroke="#E7E0D4" stroke-width="1"/>'
        broken = svg.replace("</g>", grid + "</g>", 1)
        self.assertTrue(CHECK.check_runtime(case["input"], broken))

    def test_nan_in_artifact_fails(self):
        case = DEV_CASES[9]
        svg = render(case).replace(
            "</svg>", '<text x="NaN" y="10" font-size="11">oops</text></svg>', 1
        )
        self.assertTrue(CHECK.check_runtime(case["input"], svg))

    def test_missing_series_label_fails(self):
        case = DEV_CASES[0]
        svg = render(case)
        broken = svg.replace('data-role="series-label"', 'data-role="annotation"', 1)
        self.assertTrue(CHECK.check_runtime(case["input"], broken))

    def test_tiny_axis_text_fails(self):
        case = DEV_CASES[1]
        svg = render(case).replace(
            'data-role="x-label" x="410.00" y="430.00" font-size="12"',
            'data-role="x-label" x="410.00" y="430.00" font-size="7"',
            1,
        )
        self.assertTrue(CHECK.check_runtime(case["input"], svg))

    def test_missing_baseline_fails(self):
        case = DEV_CASES[2]
        svg = render(case)
        broken = "\n".join(
            line for line in svg.splitlines() if 'data-role="axis"' not in line
        )
        self.assertTrue(CHECK.check_runtime(case["input"], broken))

    def test_waterfall_total_mismatch_fails(self):
        case = next(
            item for item in DEV_CASES if item["expected"]["chart_type"] == "waterfall"
        )
        broken = json.loads(json.dumps(case))
        broken["expected"]["series"][0]["values"][-1] = 31.0
        normalised, fixes = RENDER.validate_card(
            json.loads(json.dumps(card_of(broken)))
        )
        self.assertIsNone(normalised)
        self.assertTrue(fixes)

    def test_data_lines_accept_comma_numbers(self):
        case = DEV_CASES[0]
        loose = json.loads(json.dumps(card_of(case)))
        loose["data_lines"][0] = "North America: 1,200, 13.1, 14.8, 16.2"
        normalised, fixes = RENDER.validate_card(loose)
        self.assertEqual(fixes, [])
        self.assertEqual(normalised["series"][0]["values"][0], 1200)

    def test_omitted_data_line_fails_runtime(self):
        case = DEV_CASES[0]
        short = json.loads(json.dumps(card_of(case)))
        short["data_lines"] = short["data_lines"][:2]
        normalised, fixes = RENDER.validate_card(short)
        self.assertEqual(fixes, [])
        svg = RENDER.render_svg(normalised)
        self.assertTrue(CHECK.check_runtime(case["input"], svg))


if __name__ == "__main__":
    unittest.main()
