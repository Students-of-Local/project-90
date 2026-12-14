import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "csv-table-normalize" / "scripts"
)


def _load():
    spec = importlib.util.spec_from_file_location(
        "csv_table_normalize_check", SCRIPTS / "check.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_renderer():
    spec = importlib.util.spec_from_file_location(
        "csv_table_normalize_render", SCRIPTS / "render.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load()
RENDER = _load_renderer()

INPUT = (
    "COLUMNS: name,email,signup_date,amount\n"
    "CSV:\n"
    "  ALICE  smith , ALICE@Example.COM ,3/14/2026, $1,234.5\n"
    "   , , ,\n"
    '  "Ortiz, Maria", MARIA@Example.com ,2026-01-02, ($45)\n'
)
EXPECTED = (
    "name,email,signup_date,amount\n"
    "Alice Smith,alice@example.com,2026-03-14,1234.50\n"
    '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
)


def case(expected=EXPECTED):
    return {"id": "unit", "input": INPUT, "expected": expected}


def card(source_lines, flags=None):
    payload = {"source_lines": source_lines}
    if flags is not None:
        payload["flags"] = flags
    return RENDER.load_card(json.dumps(payload))


def render(source_lines, flags=None):
    columns, rows, active, options = card(source_lines, flags)
    return RENDER.render(columns, rows, active, options)


class CsvTableNormalizeCheckTest(unittest.TestCase):
    def assert_both_rejected(self, output):
        self.assertTrue(
            CHECK.check_runtime(INPUT, output), f"runtime accepted: {output!r}"
        )
        self.assertTrue(
            CHECK.check_grade(case(), output), f"grade accepted: {output!r}"
        )

    def assert_grade_rejected(self, output):
        self.assertTrue(
            CHECK.check_grade(case(), output), f"grade accepted: {output!r}"
        )

    def test_expected_output_passes(self):
        self.assertEqual(CHECK.check_runtime(INPUT, EXPECTED), [])
        self.assertEqual(CHECK.check_grade(case(), EXPECTED), [])

    def test_empty_output_fails(self):
        self.assert_both_rejected("")

    def test_wrong_column_order_fails(self):
        self.assert_both_rejected(
            "email,name,signup_date,amount\n"
            "alice@example.com,Alice Smith,2026-03-14,1234.50\n"
            'maria@example.com,"Ortiz, Maria",2026-01-02,-45.00'
        )

    def test_unformatted_date_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            "Alice Smith,alice@example.com,3/14/2026,1234.50\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
        )

    def test_currency_formatted_amount_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            'Alice Smith,alice@example.com,2026-03-14,"$1,234.50"\n'
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
        )

    def test_one_decimal_place_amount_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            "Alice Smith,alice@example.com,2026-03-14,1234.5\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
        )

    def test_extra_field_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount,notes\n"
            "Alice Smith,alice@example.com,2026-03-14,1234.50,x\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00,x'
        )

    def test_extra_row_fails(self):
        self.assert_grade_rejected(
            EXPECTED + "\nSam Ortiz,sam@example.com,2025-08-09,99.00"
        )

    def test_dropped_row_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            "Alice Smith,alice@example.com,2026-03-14,1234.50"
        )

    def test_swapped_values_fail(self):
        self.assert_grade_rejected(
            "name,email,signup_date,amount\n"
            "Alice Smith,alice@example.com,2026-03-14,-45.00\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,1234.50'
        )

    def test_uppercase_email_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            "Alice Smith,ALICE@Example.COM,2026-03-14,1234.50\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
        )

    def test_untitled_name_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            "ALICE SMITH,alice@example.com,2026-03-14,1234.50\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
        )

    def test_blank_row_kept_fails(self):
        self.assert_both_rejected(
            "name,email,signup_date,amount\n"
            "Alice Smith,alice@example.com,2026-03-14,1234.50\n"
            ", , ,\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00'
        )

    def test_code_fence_fails(self):
        self.assert_both_rejected("```csv\n" + EXPECTED + "\n```")

    def test_prose_preamble_fails(self):
        self.assert_both_rejected("Here is the cleaned CSV:\n" + EXPECTED)

    def test_renderer_formats_a_source_lines_card(self):
        source = INPUT.splitlines()
        self.assertEqual(render(source), EXPECTED)

    def test_renderer_repairs_an_unquoted_amount_in_the_last_column(self):
        source = [
            "COLUMNS: name,email,signup_date,amount",
            "CSV:",
            "  Sam  Ortiz , sam.ortiz@Example.com ,8/9/2025, $12,500.75",
        ]
        self.assertEqual(
            render(source),
            "name,email,signup_date,amount\n"
            "Sam Ortiz,sam.ortiz@example.com,2025-08-09,12500.75",
        )

    def test_renderer_repairs_an_unquoted_amount_in_a_middle_column(self):
        source = [
            "COLUMNS: email,name,amount,signup_date",
            "CSV:",
            "  alice@example.com,Alice, $1,234.5, 3/14/2026",
            "  bob@example.com,Bob, -$45, 2026-01-02",
        ]
        self.assertEqual(
            render(source),
            "email,name,amount,signup_date\n"
            "alice@example.com,Alice,1234.50,2026-03-14\n"
            "bob@example.com,Bob,-45.00,2026-01-02",
        )

    def test_renderer_drops_blank_header_and_duplicate_rows(self):
        source = [
            "COLUMNS: name,email,signup_date,amount",
            "CSV:",
            "Alice,alice@example.com,3/14/2026,$10",
            "   , , ,",
            "name,email,signup_date,amount",
            "Alice,alice@example.com,3/14/2026,$10",
            "Bob,bob@example.com,2026-01-02,$20",
        ]
        self.assertEqual(
            render(source),
            "name,email,signup_date,amount\n"
            "Alice,alice@example.com,2026-03-14,10.00\n"
            "Bob,bob@example.com,2026-01-02,20.00",
        )

    def test_renderer_detects_semicolons_and_snake_cases_the_header(self):
        source = [
            "COLUMNS: Full Name; Email; Sign Up Date; Amount",
            "CSV:",
            "  ada  lovelace ; ADA@Example.COM ;3/14/2026; $1,204.50",
        ]
        self.assertEqual(
            render(source),
            "full_name,email,sign_up_date,amount\n"
            "Ada Lovelace,ada@example.com,2026-03-14,1204.50",
        )

    def test_renderer_honors_false_flags(self):
        source = [
            "COLUMNS: name,email,signup_date,amount",
            "CSV:",
            "ALICE,ALICE@Example.COM,3/14/2026,$1,234.5",
        ]
        self.assertEqual(
            render(source, {"title_case_names": False, "lowercase_emails": False}),
            "name,email,signup_date,amount\n"
            "ALICE,ALICE@Example.COM,2026-03-14,1234.50",
        )

    def test_renderer_rejects_non_json(self):
        with self.assertRaises(ValueError):
            RENDER.load_card(EXPECTED)

    def test_renderer_rejects_empty_source_lines(self):
        with self.assertRaises(ValueError):
            RENDER.load_card('{"source_lines": []}')

    def test_runtime_rejects_a_missing_data_row(self):
        output = (
            "name,email,signup_date,amount\n"
            "Alice Smith,alice@example.com,2026-03-14,1234.50"
        )
        self.assertTrue(CHECK.check_runtime(INPUT, output))

    def test_runtime_rejects_swapped_row_order(self):
        output = (
            "name,email,signup_date,amount\n"
            '"Ortiz, Maria",maria@example.com,2026-01-02,-45.00\n'
            "Alice Smith,alice@example.com,2026-03-14,1234.50"
        )
        self.assertTrue(CHECK.check_runtime(INPUT, output))


if __name__ == "__main__":
    unittest.main()
