"""Unit tests for the spreadsheet-formula-build renderer and checker.

Proves the rendered workbook passes both layers, and that realistic broken workbooks
(wrong value, wrong formula, missing cell, extra cell, bad header, cross-case answer,
malformed artifact) fail the grade layer.
"""

import copy
import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "spreadsheet-formula-build"
SCRIPTS = SKILL / "scripts"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("spreadsheet_formula_build_render", "render.py")
CHECK = _load("spreadsheet_formula_build_check", "check.py")

DEV_CASES = [
    json.loads(line)
    for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
CASE = DEV_CASES[0]
OTHER_CASE = DEV_CASES[3]

CARD = {
    "sheet_name": "Q3 Sales vs Plan",
    "columns": ["Month", "Budget", "Actual", "Units", "Variance", "Variance %"],
    "rows": [
        ["Jan", "USD 12,000.00", "13,500.00", "40", "", ""],
        ["Feb", "15,000.00", "$14,200.00", "44", "", ""],
        ["Mar", "$9,000.00", "USD 8,200.00", "26", "", ""],
        ["Apr", "USD 11,000.00", "11,900.00", "33", "", ""],
        ["May", "13,000.00", "$12,400.00", "37", "", ""],
    ],
    "formula_columns": [
        {"header": "Variance", "formula": "Variance", "columns": ["Budget", "Actual"]},
        {
            "header": "Variance %",
            "formula": "Variance %",
            "columns": ["Budget", "Actual"],
        },
    ],
    "summary_rows": [
        {"label": "Total", "formula": "Sum", "columns": ["Budget", "Actual", "Units"]},
    ],
    "number_formats": {},
}


def render(card):
    rendered, fixes = RENDER.render_card(json.dumps(card))
    if rendered is None:
        raise AssertionError(f"renderer rejected the card: {fixes}")
    return rendered


def mutate(output, ref, **changes):
    workbook = json.loads(output)
    for section in ("rows", "summary_rows"):
        for row in workbook[section]:
            for cell in row["cells"]:
                if cell["ref"] == ref:
                    cell.update(changes)
                    return json.dumps(workbook)
    raise AssertionError(f"cell {ref} not found")


def drop_cell(output, ref):
    workbook = json.loads(output)
    for section in ("rows", "summary_rows"):
        for row in workbook[section]:
            row["cells"] = [cell for cell in row["cells"] if cell["ref"] != ref]
    return json.dumps(workbook)


def add_cell(output, row_number, ref, value):
    workbook = json.loads(output)
    for row in workbook["rows"]:
        if row["row"] == row_number:
            row["cells"].append({"ref": ref, "value": value})
            return json.dumps(workbook)
    raise AssertionError("row not found")


class SpreadsheetFormulaBuildTest(unittest.TestCase):
    maxDiff = None

    def assert_both_rejected(self, output):
        self.assertTrue(CHECK.check_runtime(CASE["input"], output), "runtime accepted")
        self.assertTrue(CHECK.check_grade(CASE, output), "grade accepted")

    def assert_grade_rejected(self, output):
        self.assertTrue(CHECK.check_grade(CASE, output), "grade accepted")

    def test_valid_workbook_passes(self):
        output = render(CARD)
        self.assertEqual(CHECK.check_runtime(CASE["input"], output), [])
        self.assertEqual(CHECK.check_grade(CASE, output), [])

    def test_renderer_emits_formulas_and_values(self):
        workbook = json.loads(render(CARD))
        cells = {
            cell["ref"]: cell
            for row in workbook["rows"] + workbook["summary_rows"]
            for cell in row["cells"]
        }
        self.assertEqual(cells["E2"]["formula"], "=C2-B2")
        self.assertEqual(cells["F2"]["formula"], "=(C2-B2)/B2")
        self.assertAlmostEqual(cells["E2"]["value"], 1500.0)
        self.assertAlmostEqual(cells["F2"]["value"], 0.125)
        self.assertEqual(cells["B7"]["formula"], "=SUM(B2:B6)")
        self.assertAlmostEqual(cells["C7"]["value"], 60200.0)

    def test_empty_output_fails(self):
        self.assert_both_rejected("")

    def test_code_fence_fails(self):
        self.assert_both_rejected("```json\n" + render(CARD) + "\n```")

    def test_malformed_json_fails(self):
        self.assert_both_rejected(render(CARD)[:-12])

    def test_missing_key_fails(self):
        workbook = json.loads(render(CARD))
        del workbook["summary_rows"]
        self.assert_both_rejected(json.dumps(workbook))

    def test_wrong_sheet_name_fails(self):
        workbook = json.loads(render(CARD))
        workbook["sheet_name"] = "Sheet1"
        self.assert_grade_rejected(json.dumps(workbook))

    def test_wrong_header_fails(self):
        workbook = json.loads(render(CARD))
        workbook["columns"][4] = "Diff"
        self.assert_grade_rejected(json.dumps(workbook))

    def test_wrong_data_value_fails(self):
        self.assert_both_rejected(mutate(render(CARD), "B2", value=15200.0))

    def test_wrong_computed_value_fails(self):
        self.assert_grade_rejected(mutate(render(CARD), "E2", value=1400.0))

    def test_wrong_formula_string_fails(self):
        self.assert_grade_rejected(
            mutate(render(CARD), "E2", formula="=B2-C2", value=-1500.0)
        )

    def test_missing_cell_fails(self):
        self.assert_grade_rejected(drop_cell(render(CARD), "F4"))

    def test_extra_cell_fails(self):
        self.assert_grade_rejected(add_cell(render(CARD), 2, "G2", 1.0))

    def test_dropped_data_row_fails(self):
        workbook = json.loads(render(CARD))
        workbook["rows"].pop()
        self.assert_both_rejected(json.dumps(workbook))

    def test_wrong_number_format_fails(self):
        workbook = json.loads(render(CARD))
        workbook["number_formats"]["Variance %"] = "#,##0.00"
        self.assert_grade_rejected(json.dumps(workbook))

    def test_missing_number_format_fails(self):
        workbook = json.loads(render(CARD))
        del workbook["number_formats"]["Variance"]
        self.assert_grade_rejected(json.dumps(workbook))

    def test_unsupported_function_fails(self):
        self.assert_both_rejected(
            mutate(render(CARD), "E2", formula="=VLOOKUP(B2,A2:A6,1)", value=1.0)
        )

    def test_unbalanced_formula_fails(self):
        self.assert_both_rejected(
            mutate(render(CARD), "F2", formula="=(C2-B2/B2", value=0.125)
        )

    def test_cross_case_answer_fails(self):
        # A perfectly valid answer for case 1 must fail when graded as case 4.
        output = render(CARD)
        self.assertEqual(CHECK.check_grade(CASE, output), [])
        self.assertNotEqual(
            OTHER_CASE["expected"]["columns"], CASE["expected"]["columns"]
        )
        self.assertTrue(CHECK.check_grade(OTHER_CASE, output))

    def test_renderer_fills_down_exact_formulas(self):
        card = copy.deepcopy(CARD)
        card["formula_columns"] = [
            {"header": "Variance", "formula": "Exact", "expression": "=C2-B2"}
        ]
        card["columns"] = ["Month", "Budget", "Actual", "Units", "Variance"]
        card["rows"] = [row[:4] + [""] for row in CARD["rows"]]
        card["summary_rows"] = []
        workbook = json.loads(render(card))
        formulas = [row["cells"][4]["formula"] for row in workbook["rows"]]
        self.assertEqual(formulas, ["=C2-B2", "=C3-B3", "=C4-B4", "=C5-B5", "=C6-B6"])

    def test_renderer_auto_selects_margin(self):
        card = {
            "sheet_name": "Auto",
            "columns": ["Line", "Revenue", "Cost", "Gross Margin %"],
            "rows": [["A", "1000", "600", ""], ["B", "2000", "1500", ""]],
            "formula_columns": [],
            "summary_rows": [],
            "number_formats": {},
        }
        workbook = json.loads(render(card))
        first = workbook["rows"][0]["cells"][3]
        self.assertEqual(first["formula"], "=(B2-C2)/B2")
        self.assertAlmostEqual(first["value"], 0.4)

    def test_renderer_rejects_ragged_row(self):
        card = copy.deepcopy(CARD)
        card["rows"][0] = ["Jan", "1", "2", "3", "", "", "extra"]
        rendered, fixes = RENDER.render_card(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(any("one cell per column" in line for line in fixes))

    def test_renderer_rejects_empty(self):
        rendered, fixes = RENDER.render_card("   ")
        self.assertIsNone(rendered)
        self.assertTrue(fixes)

    def test_renderer_accepts_sumif_and_countif(self):
        case = DEV_CASES[1]
        card = {
            "sheet_name": "Regional Pipeline",
            "columns": ["Region", "Rep", "Amount", "Stage"],
            "rows": [
                ["West", "Ana Ruiz", "48000", "Won"],
                ["East", "Ben Cole", "32500", "Won"],
                ["West", "Cal Ng", "21000", "Open"],
                ["North", "Dee Park", "17400", "Won"],
                ["East", "Eli Moss", "9800", "Open"],
            ],
            "formula_columns": [],
            "summary_rows": [
                {
                    "label": "West Won",
                    "formula": "SumIf",
                    "criteria_column": "Region",
                    "criteria": "West",
                    "sum_column": "Amount",
                },
                {
                    "label": "East Deals",
                    "formula": "CountIf",
                    "criteria_column": "Region",
                    "criteria": "East",
                    "column": "Rep",
                },
            ],
            "number_formats": {},
        }
        output = render(card)
        self.assertEqual(CHECK.check_grade(case, output), [])

    def test_renderer_accepts_if(self):
        case = DEV_CASES[5]
        card = {
            "sheet_name": "Support SLA Review",
            "columns": ["Ticket", "Priority", "Response Mins", "Status"],
            "rows": [
                ["T-1041", "High", "42", ""],
                ["T-1042", "Low", "95", ""],
                ["T-1043", "High", "61", ""],
                ["T-1044", "Medium", "58", ""],
                ["T-1045", "Low", "120", ""],
            ],
            "formula_columns": [
                {
                    "header": "Status",
                    "formula": "IF",
                    "column": "Response Mins",
                    "op": ">=",
                    "value": 60,
                    "then": "Breach",
                    "else": "Met",
                },
            ],
            "summary_rows": [],
            "number_formats": {},
        }
        output = render(card)
        self.assertEqual(CHECK.check_grade(case, output), [])
        workbook = json.loads(output)
        self.assertEqual(
            workbook["rows"][2]["cells"][3]["formula"], '=IF(C4>=60,"Breach","Met")'
        )


if __name__ == "__main__":
    unittest.main()
