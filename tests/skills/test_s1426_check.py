import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1426" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1426_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "depot": "Quillon Depot",
    "part_no": "BX-4410-A",
    "book_balance": 12,
    "variance": -1,
    "variance_status": "shortage",
    "stock_position": 11,
    "reorder_needed": "no",
    "reorder_quantity": 0,
    "reorder_value": 0.0,
    "usable_for_issue": "yes",
}
CASE = {"input": "x", "expected": EXPECTED}


def _out(**over):
    d = dict(EXPECTED)
    d.update(over)
    return json.dumps(d)


class TestS1426Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, _out()), [])

    def test_wrong_variance_fails(self):
        self.assertTrue(mod.check_grade(CASE, _out(variance=1)))

    def test_wrong_status_fails(self):
        self.assertTrue(mod.check_grade(CASE, _out(variance_status="match")))

    def test_string_number_fails(self):
        self.assertTrue(mod.check_grade(CASE, _out(book_balance="12")))

    def test_changed_depot_fails(self):
        self.assertTrue(mod.check_grade(CASE, _out(depot="x")))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_fences_fail(self):
        self.assertTrue(mod.check_runtime("x", "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
