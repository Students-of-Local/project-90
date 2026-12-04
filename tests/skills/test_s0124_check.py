import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0124" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "taxpayer": "Tidewater Parts Inc",
    "entity_type": "c_corporation",
    "sells_inventory": "yes",
    "method_used": "cash",
    "exam_year": 2024,
    "gross_receipts_limit": 31000000,
    "gross_receipts": [
        {"year": 2021, "amount": 44000000},
        {"year": 2023, "amount": 48000000},
        {"year": 2022, "amount": 45500000},
        {"year": 2019, "amount": 1000},
    ],
    "entries": [
        {"entry_id": "AC-7", "amount": 12000, "event_year": 2023, "cash_year": 2024, "recorded_year": 2024},
        {"entry_id": "AC-8", "amount": 5500, "event_year": 2024, "cash_year": 2024, "recorded_year": 2024},
    ],
}
INPUT = (
    "EXAMINATION PACKET - Tidewater Parts Inc\nEntity: C corporation. Inventory held for sale: Yes. "
    "Cash method. Exam year 2024.\nAC-7 | $12,000\nAC-8 | $5,500"
)


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_values(self):
        e = self.expected
        self.assertEqual(e["total_gross_receipts"], 137500000)
        self.assertEqual(e["accrual_required"], "yes")
        self.assertEqual(e["method_finding"], "not_compliant")
        self.assertEqual(e["total_misstated_amount"], 12000)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])

    def test_small_cash_taxpayer(self):
        f = dict(FACTS, entity_type="sole_proprietorship", sells_inventory="no")
        e = ans.answer(f)
        self.assertEqual(e["accrual_required"], "no")
        self.assertEqual(e["governing_method"], "cash")
        self.assertEqual(e["method_finding"], "compliant")
        self.assertEqual(check.check_grade({"input": INPUT, "expected": e}, json.dumps(e)), [])

    def _bad(self, mutate):
        o = json.loads(json.dumps(self.expected))
        mutate(o)
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_bad_outputs(self):
        self._bad(lambda o: o.__setitem__("total_gross_receipts", 137500001))
        self._bad(lambda o: o.__setitem__("total_gross_receipts", "137500000"))
        self._bad(lambda o: o.__setitem__("method_finding", "compliant"))
        self._bad(lambda o: o.__setitem__("taxpayer", "x"))
        self._bad(lambda o: o.pop("entries"))
        self._bad(lambda o: o["entries"][0].__setitem__("finding", "correct_year"))
        self._bad(lambda o: o.__setitem__("total_misstated_amount", 12.5))
        self._bad(lambda o: o.__setitem__("extra", 1))

    def test_text_failures(self):
        good = json.dumps(self.expected)
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, good + " junk"))
        self.assertTrue(check.check_grade(self.case, "```json\n" + good + "\n```"))
        self.assertTrue(check.check_runtime(INPUT, "not json"))


if __name__ == "__main__":
    unittest.main()
