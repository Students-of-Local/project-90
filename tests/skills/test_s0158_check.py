import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "",
    "expected": {
        "policy_id": "Policy LG-204",
        "compliant_count": 1,
        "records": [
            {"shipment_id": "SH-1107", "status": "maintained", "missing_fields": 0},
            {"shipment_id": "SH-1108", "status": "incomplete", "missing_fields": 2},
        ],
    },
}

GOOD = '{"policy_id": "Policy LG-204", "records": [{"shipment_id": "SH-1107", "status": "maintained", "missing_fields": 0}, {"shipment_id": "SH-1108", "status": "incomplete", "missing_fields": 2}], "compliant_count": 1}'


class TestS0158(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = GOOD.replace('"incomplete"', '"maintained"', 1)
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_count_type_fails(self):
        bad = GOOD.replace('"compliant_count": 1', '"compliant_count": "1"')
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
