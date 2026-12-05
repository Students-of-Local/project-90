import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0390" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "DRAWING DWG-4471  REV C  UNITS: MM\n"
    "PART: Pump Bracket\nCALLOUTS\n"
    "Bore A  25.000 +0.020 / -0.010\n"
    "Flange Thickness  12.00 +-0.10\n"
    "Slot Width  8.00 +0.05 / -0.00\n"
    "CMM REPORT\nBore A ACTUAL 25.012\nFlange Thickness ACTUAL 12.13\nSlot Width ACTUAL 7.98\n"
)

FACTS = {
    "drawing_number": "DWG-4471",
    "revision": "C",
    "unit": "mm",
    "features": [
        {"feature": "Bore A", "nominal": 25.0, "tol_plus": 0.02, "tol_minus": 0.01, "measured": 25.012},
        {"feature": "Flange Thickness", "nominal": 12.0, "tol_plus": 0.1, "tol_minus": 0.1, "measured": 12.13},
        {"feature": "Slot Width", "nominal": 8.0, "tol_plus": 0.05, "tol_minus": 0.0, "measured": 7.98},
    ],
}

EXPECTED = {
    "drawing_number": "DWG-4471",
    "revision": "C",
    "unit": "mm",
    "features": [
        {"feature": "Bore A", "measured": 25.012, "lower_limit": 24.99, "upper_limit": 25.02, "status": "in_tolerance"},
        {"feature": "Flange Thickness", "measured": 12.13, "lower_limit": 11.9, "upper_limit": 12.1, "status": "oversize"},
        {"feature": "Slot Width", "measured": 7.98, "lower_limit": 8.0, "upper_limit": 8.05, "status": "undersize"},
    ],
    "nonconforming_count": 2,
    "disposition": "reject",
}

CASE = {"input": INPUT, "expected": EXPECTED}


def dump(o):
    return json.dumps(o)


class TestS0390(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(ans.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, dump(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, dump(EXPECTED)), [])

    def test_limit_equal_is_in_tolerance(self):
        facts = {
            "drawing_number": "HX-208-A", "revision": "B", "unit": "in",
            "features": [{"feature": "Port Diameter", "nominal": 1.25, "tol_plus": 0.005, "tol_minus": 0.005, "measured": 1.255}],
        }
        out = ans.answer(facts)
        self.assertEqual(out["features"][0]["status"], "in_tolerance")
        self.assertEqual(out["disposition"], "accept")
        self.assertEqual(check.check_grade({"input": "HX-208-A B Port Diameter", "expected": out}, dump(out)), [])

    def test_bad_outputs_fail(self):
        bads = []
        b = copy.deepcopy(EXPECTED); b["features"][1]["status"] = "in_tolerance"; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); b["features"][0]["lower_limit"] = 24.98; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); del b["disposition"]; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); b["drawing_number"] = "x"; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); b["nonconforming_count"] = "2"; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); b["revision"] = "c"; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); b["features"][2]["measured"] = 7.981; bads.append(dump(b))
        b = copy.deepcopy(EXPECTED); b["features"].reverse(); bads.append(dump(b))
        bads.append(dump(EXPECTED) + " extra")
        bads.append("")
        for bad in bads:
            self.assertTrue(check.check_grade(CASE, bad), bad)

    def test_runtime_flags_wrong_status(self):
        b = copy.deepcopy(EXPECTED)
        b["features"][2]["status"] = "oversize"
        self.assertTrue(check.check_runtime(INPUT, dump(b)))


if __name__ == "__main__":
    unittest.main()
