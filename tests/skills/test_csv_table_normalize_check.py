import importlib.util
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
        self.assert_grade_rejected(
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

    def test_renderer_formats_a_card(self):
        card = (
            '{"columns": ["name", "email", "signup_date", "amount"], "rows": '
            '[["  ALICE  smith ", " ALICE@Example.COM ", "3/14/2026", " $1,234.5"], '
            '["Ortiz, Maria", " MARIA@Example.com ", "2026-01-02", " ($45)"]]}'
        )
        columns, rows = RENDER.load_card(card)
        self.assertEqual(RENDER.render(columns, rows), EXPECTED)

    def test_renderer_repairs_one_unquoted_amount(self):
        card = (
            '{"columns": ["name", "email", "signup_date", "amount"], "rows": '
            '[["Alice", "alice@example.com", "3/14/2026", "$1", "234.5"]]}'
        )
        columns, rows = RENDER.load_card(card)
        self.assertEqual(
            RENDER.render(columns, rows),
            "name,email,signup_date,amount\nAlice,alice@example.com,2026-03-14,1234.50",
        )

    def test_renderer_rejects_non_json(self):
        with self.assertRaises(ValueError):
            RENDER.load_card(
                "name,email,signup_date,amount\nAlice,alice@example.com,2026-03-14,1234.50"
            )


if __name__ == "__main__":
    unittest.main()
