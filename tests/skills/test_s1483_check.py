import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "s1483_check", ROOT / "skills" / "s1483" / "scripts" / "check.py"
)
CHECK = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(CHECK)

FACTS = {
    "flight": {
        "tail_number": "VQ-2291",
        "flight_number": "VA 118",
        "aircraft_type": "Meridian 7F",
        "chart_revision": "Chart 12 rev C",
    },
    "compartments": [
        {"name": "Forward Hold", "container_id": "AKE-4471", "tare_kg": 82.0, "max_gross_kg": 3200.0},
        {"name": "Aft Hold", "container_id": "AKE-4472", "tare_kg": 96.0, "max_gross_kg": 4100.0},
        {"name": "Bulk Hold", "container_id": "BULK-01", "tare_kg": 0.0, "max_gross_kg": 1500.0},
    ],
    "cargo_lines": [
        {"line_id": "LD-1041", "description": "Pallet of machine parts", "compartment": "Forward Hold", "gross_kg": 1000.0},
        {"line_id": "LD-1042", "description": "Crated textile rolls", "compartment": "Forward Hold", "gross_kg": 250.5},
        {"line_id": "LD-1043", "description": "Aerospace fasteners", "compartment": "Aft Hold", "gross_kg": 2000.0},
    ],
}

EXPECTED = {
    "tail_number": "VQ-2291",
    "flight_number": "VA 118",
    "compartments": [
        {
            "name": "Forward Hold",
            "container_id": "AKE-4471",
            "tare_kg": 82.0,
            "load_weight_kg": 1332.5,
            "max_gross_kg": 3200.0,
            "remaining_kg": 1867.5,
            "status": "within_limit",
        },
        {
            "name": "Aft Hold",
            "container_id": "AKE-4472",
            "tare_kg": 96.0,
            "load_weight_kg": 2096.0,
            "max_gross_kg": 4100.0,
            "remaining_kg": 2004.0,
            "status": "within_limit",
        },
        {
            "name": "Bulk Hold",
            "container_id": "BULK-01",
            "tare_kg": 0.0,
            "load_weight_kg": 0.0,
            "max_gross_kg": 1500.0,
            "remaining_kg": 1500.0,
            "status": "within_limit",
        },
    ],
    "total_load_kg": 3428.5,
    "overall_status": "within_limits",
}

CASE = {"input": FACTS, "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS1483Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(CHECK.check_grade(CASE, ""))

    def test_dropped_field_fails(self):
        bad = dict(EXPECTED)
        bad.pop("total_load_kg")
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_text_field_x_fails(self):
        bad = json.loads(GOOD)
        bad["tail_number"] = "x"
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(GOOD)
        bad["total_load_kg"] = "3428.5"
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_one_character_change_fails(self):
        bad = json.loads(GOOD)
        bad["compartments"][0]["load_weight_kg"] = 1332.4
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(CHECK.check_grade(CASE, GOOD + " trailing junk"))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["compartments"][0]["status"] = "over_limit"
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_missing_compartment_row_fails(self):
        bad = json.loads(GOOD)
        bad["compartments"] = bad["compartments"][:2]
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
