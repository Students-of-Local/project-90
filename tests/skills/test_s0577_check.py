import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0577" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0577_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Ms. Alder requests streamflow for ST-114 on 2024-03-02, 42.5 cfs. All records available.",
    "expected": {
        "request_type": "streamflow",
        "requester": "Ms. Alder",
        "records": [{"station_id": "ST-114", "date": "2024-03-02", "value": 42.5, "units": "cfs"}],
        "delivery_note": "delivered",
    },
}


class S0577CheckTest(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, self.good()), [])

    def test_wrong_delivery_fails(self):
        bad = dict(CASE["expected"], delivery_note="partial")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = json.loads(self.good())
        bad["records"][0]["value"] = 42.6
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(self.good())
        bad["records"][0]["value"] = "42.5"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
