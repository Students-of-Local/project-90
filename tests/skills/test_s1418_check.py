#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1418" / "scripts" / "check.py"
SPEC = importlib.util.spec_from_file_location("s1418_check", CHECK_PATH)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

CASE = {
    "input": "Northwind Polymer Works - Maintenance Shift Log\nWO 4471 / M-12 / L4 / 2026-03-14T09:30:00Z / heater band slipping / MECH-12 / 47 min / adjusted tension / open",
    "expected": {
        "records": [
            {
                "work_order": "4471",
                "machine_id": "M-12",
                "line": "L4",
                "reported_at": "2026-03-14T09:30:00Z",
                "symptom": "heater band slipping",
                "cause_category": "mechanical",
                "downtime_min": 47,
                "action_taken": "adjusted tension",
                "status": "open",
            }
        ]
    },
}

VALID = json.dumps(CASE["expected"])


class TestS1418Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(MOD.check_grade(CASE, VALID), [])

    def test_bad_outputs_fail(self):
        bad_outputs = []
        missing = json.loads(VALID)
        missing["records"][0].pop("work_order")
        bad_outputs.append(json.dumps(missing))
        first_text = json.loads(VALID)
        first_text["records"][0]["work_order"] = "x"
        bad_outputs.append(json.dumps(first_text))
        wrong_type = json.loads(VALID)
        wrong_type["records"][0]["downtime_min"] = "47"
        bad_outputs.append(json.dumps(wrong_type))
        one_char = json.loads(VALID)
        one_char["records"][0]["symptom"] = "heater band slippinG"
        bad_outputs.append(json.dumps(one_char))
        bad_outputs.append(VALID + " junk")
        bad_outputs.append("")
        for bad in bad_outputs:
            with self.subTest(bad=bad):
                self.assertTrue(MOD.check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
