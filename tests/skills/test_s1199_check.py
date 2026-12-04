import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1199" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1199_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {
    "form_type": "mail_loss",
    "customer_name": "Marisol Quen",
    "service_name": "",
    "reference_number": "RX4471209",
    "event_date": "2026-02-18",
    "service_level": "standard",
    "item_count": 2,
}
CASE = {"input": "lost mail request", "expected": GOOD}


def _out(**kw):
    d = dict(GOOD)
    d.update(kw)
    return json.dumps(d)


class TestS1199(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_string_count_fails(self):
        self.assertTrue(check_grade(CASE, _out(item_count="2")))

    def test_wrong_customer_case_fails(self):
        self.assertTrue(check_grade(CASE, _out(customer_name="marisol quen")))

    def test_bad_date_format_fails(self):
        self.assertTrue(check_runtime(CASE["input"], _out(event_date="18/02/2026")))

    def test_bad_form_type_fails(self):
        self.assertTrue(check_runtime(CASE["input"], _out(form_type="other")))

    def test_extra_text_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "Here: " + json.dumps(GOOD)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
