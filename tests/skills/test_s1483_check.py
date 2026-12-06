import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("check_s1483", ROOT / "skills" / "s1483" / "scripts" / "check.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)

VALID = {
    "aircraft_registration": "N7421X",
    "compartments": [
        {
            "compartment_code": "Forward Cabin One",
            "total_load_lb": 786.0,
            "max_load_lb": 1200,
            "status": "within_limit"
        },
        {
            "compartment_code": "Aft Hold Two",
            "total_load_lb": 950.0,
            "max_load_lb": 950,
            "status": "at_limit"
        }
    ]
}


class TestS1483Check(unittest.TestCase):
    def case(self):
        return {"input": {}, "expected": copy.deepcopy(VALID)}

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case(), json.dumps(VALID)), [])

    def test_bad_outputs_fail(self):
        bads = []
        missing = copy.deepcopy(VALID)
        del missing["aircraft_registration"]
        bads.append(json.dumps(missing))
        first_text = copy.deepcopy(VALID)
        first_text["aircraft_registration"] = "x"
        bads.append(json.dumps(first_text))
        wrong_type = copy.deepcopy(VALID)
        wrong_type["compartments"][0]["total_load_lb"] = "786.0"
        bads.append(json.dumps(wrong_type))
        one_char = copy.deepcopy(VALID)
        one_char["compartments"][0]["status"] = "within_limIt"
        bads.append(json.dumps(one_char))
        bads.append(json.dumps(VALID) + "junk")
        bads.append("")
        for bad in bads:
            self.assertTrue(CHECK.check_grade(self.case(), bad))


if __name__ == "__main__":
    unittest.main()