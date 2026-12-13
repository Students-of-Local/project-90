import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "table-format-convert" / "scripts"
DEV = ROOT / "skills" / "table-format-convert" / "evals" / "dev.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("table_format_convert_check", SCRIPTS / "check.py")
RENDER = _load("table_format_convert_render", SCRIPTS / "render.py")

CASES = [
    json.loads(line)
    for line in DEV.read_text(encoding="utf-8").splitlines()
    if line.strip()
]
BY_ID = {case["id"]: case for case in CASES}


def card_from_input(input_text):
    """The card a perfect student would emit for a case: the request plus every source row."""
    request = CHECK.parse_request(input_text)
    return {
        "target_format": request["target"],
        "columns": [
            {"source_col": source, "target_col": target, "type": kind}
            for source, target, kind in request["columns"]
        ],
        "sort_by": request["sort_by"],
        "filter": request["filter"],
        "rows": request["rows"],
    }


def case(case_id):
    return BY_ID[case_id]


def rendered(case_id):
    return RENDER.render_card(card_from_input(case(case_id)["input"]))


class TableFormatConvertDevTest(unittest.TestCase):
    def test_dev_split_covers_every_format(self):
        sources = {CHECK.parse_request(c["input"])["source_format"] for c in CASES}
        targets = {CHECK.parse_request(c["input"])["target"] for c in CASES}
        self.assertGreaterEqual(len(CASES), 8)
        self.assertEqual(sources, {"csv", "markdown", "tsv", "jsonl", "html"})
        self.assertEqual(targets, {"markdown", "csv", "tsv", "jsonl"})

    def test_every_dev_expected_passes_both_layers(self):
        for item in CASES:
            with self.subTest(case=item["id"]):
                self.assertEqual(
                    CHECK.check_runtime(item["input"], item["expected"]), []
                )
                self.assertEqual(CHECK.check_grade(item, item["expected"]), [])

    def test_renderer_reproduces_every_dev_expected(self):
        for item in CASES:
            with self.subTest(case=item["id"]):
                self.assertEqual(rendered(item["id"]), item["expected"])


class TableFormatConvertNegativeTest(unittest.TestCase):
    def assert_rejected(self, case_id, output, runtime=True):
        item = case(case_id)
        self.assertTrue(CHECK.check_grade(item, output), f"grade accepted: {output!r}")
        if runtime:
            self.assertTrue(
                CHECK.check_runtime(item["input"], output),
                f"runtime accepted: {output!r}",
            )

    def test_empty_output_fails(self):
        self.assert_rejected("dev-csv-to-markdown-rename", "")

    def test_code_fence_fails(self):
        expected = case("dev-csv-to-markdown-rename")["expected"]
        self.assert_rejected(
            "dev-csv-to-markdown-rename", "```markdown\n" + expected + "\n```"
        )

    def test_prose_preamble_fails(self):
        expected = case("dev-csv-to-markdown-rename")["expected"]
        self.assert_rejected(
            "dev-csv-to-markdown-rename", "Here is the converted table:\n" + expected
        )

    def test_swapped_values_fail(self):
        broken = case("dev-csv-to-markdown-rename")["expected"].replace(
            "| Acme, Inc. | 2026-03-14 | 1204.50 |",
            "| Acme, Inc. | 2026-03-14 | 1204.05 |",
        )
        self.assert_rejected("dev-csv-to-markdown-rename", broken, runtime=False)

    def test_wrong_currency_format_fails(self):
        broken = case("dev-csv-to-markdown-rename")["expected"].replace(
            "1204.50", "$1,204.50"
        )
        self.assert_rejected("dev-csv-to-markdown-rename", broken)

    def test_dropped_row_fails(self):
        expected = case("dev-csv-to-jsonl-sort-date")["expected"].splitlines()
        self.assert_rejected(
            "dev-csv-to-jsonl-sort-date", "\n".join(expected[:-1]), runtime=True
        )

    def test_extra_column_fails(self):
        expected = case("dev-markdown-to-csv-city-rollup")["expected"].splitlines()
        broken = ["city,population,updated,notes"] + [
            line + ",x" for line in expected[1:]
        ]
        self.assert_rejected("dev-markdown-to-csv-city-rollup", "\n".join(broken))

    def test_missing_separator_row_fails(self):
        lines = case("dev-tsv-to-markdown-dates")["expected"].splitlines()
        self.assert_rejected(
            "dev-tsv-to-markdown-dates", "\n".join([lines[0]] + lines[2:])
        )

    def test_unsorted_output_fails(self):
        lines = case("dev-csv-to-jsonl-sort-date")["expected"].splitlines()
        self.assert_rejected(
            "dev-csv-to-jsonl-sort-date", "\n".join(reversed(lines)), runtime=False
        )

    def test_unfiltered_output_fails(self):
        broken = (
            "| customer | joined | total |\n"
            "| --- | --- | --- |\n"
            "| B-310 | 2026-01-01 | 0.08 |"
        )
        self.assert_rejected("dev-markdown-to-csv-filter-sort", broken)

    def test_tsv_delivered_as_csv_fails(self):
        expected = case("dev-csv-to-tsv-invoices")["expected"].replace("\t", ",")
        self.assert_rejected("dev-csv-to-tsv-invoices", expected, runtime=True)

    def test_cross_case_answer_fails(self):
        self.assert_rejected(
            "dev-csv-to-markdown-rename", case("dev-markdown-to-jsonl-int")["expected"]
        )


class TableFormatConvertRendererTest(unittest.TestCase):
    def test_list_rows_are_rejected_with_a_fix(self):
        card = card_from_input(case("dev-markdown-to-csv-city-rollup")["input"])
        card["rows"] = [["Austin", "974447", "2026-01-01"]]
        with self.assertRaises(ValueError) as caught:
            RENDER.render_card(card)
        self.assertIn("object", str(caught.exception))

    def test_unknown_type_is_rejected(self):
        card = card_from_input(case("dev-markdown-to-csv-city-rollup")["input"])
        card["columns"][1]["type"] = "number"
        with self.assertRaises(ValueError) as caught:
            RENDER.render_card(card)
        self.assertIn("not allowed", str(caught.exception))

    def test_missing_source_key_is_rejected(self):
        card = card_from_input(case("dev-markdown-to-csv-city-rollup")["input"])
        del card["rows"][0]["population"]
        with self.assertRaises(ValueError) as caught:
            RENDER.render_card(card)
        self.assertIn("population", str(caught.exception))

    def test_unparseable_number_is_rejected(self):
        card = card_from_input(case("dev-markdown-to-csv-city-rollup")["input"])
        card["rows"][0]["population"] = "about 974k"
        with self.assertRaises(ValueError) as caught:
            RENDER.render_card(card)
        self.assertIn("not an integer", str(caught.exception))

    def test_fenced_card_still_renders(self):
        card = card_from_input(case("dev-markdown-to-csv-city-rollup")["input"])
        raw = "```json\n" + json.dumps(card) + "\n```"
        self.assertEqual(
            RENDER.render_card(RENDER.load_card(raw)),
            case("dev-markdown-to-csv-city-rollup")["expected"],
        )

    def test_filter_applies_before_coercion(self):
        card = card_from_input(case("dev-markdown-to-csv-filter-sort")["input"])
        card["sort_by"] = None
        card["filter"] = None
        table = RENDER.render_card(card)
        self.assertEqual(len(table.splitlines()), 5)

    def test_int_decimal_and_date_normalization(self):
        self.assertEqual(
            RENDER.coerce_cell("$1,204.5", "decimal", "x", 1)[0], "1204.50"
        )
        self.assertEqual(RENDER.coerce_cell("(45.00)", "decimal", "x", 1)[0], "-45.00")
        self.assertEqual(RENDER.coerce_cell("1,250", "int", "x", 1)[0], "1250")
        self.assertEqual(
            RENDER.coerce_cell("31 March 2026", "date", "x", 1)[0], "2026-03-31"
        )
        self.assertEqual(RENDER.coerce_cell("  2,000 ", "int", "x", 1)[0], "2000")


if __name__ == "__main__":
    unittest.main()
