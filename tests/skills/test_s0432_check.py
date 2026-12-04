import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0432" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project_name": "Harbor Supply Co Carport Array", "permit_number": "EL-55012",
    "review_type": "internal_review", "mount_type": "carport", "roof_material": "no_roof",
    "inverter_type": "microinverter", "battery_storage": "dc_coupled",
    "interconnection": "zero_export", "occupancy": "commercial",
    "utility_status": "pto_pending", "monitoring": "no_monitoring",
    "system_size_kw": 24.8, "module_count": 58, "circuit_count": 4,
}
TEXT = "Harbor Supply Co Carport Array, permit EL-55012. Internal QA review. Solar carport. 58 modules."


def make_case(facts=FACTS):
    return {"input": TEXT, "expected": ans.answer(facts)}


class S0432Test(unittest.TestCase):
    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])

    def test_example_values(self):
        exp = ans.answer(FACTS)
        self.assertEqual(exp["sample_module_count"], 6)
        self.assertEqual(exp["item_count"], 21)
        self.assertNotIn("LARGE_PROTECTION", exp["items"])

    def test_large_threshold(self):
        f = dict(FACTS, system_size_kw=25.0)
        self.assertIn("LARGE_PROTECTION", ans.answer(f)["items"])

    def test_ground_mount_no_rsd(self):
        f = dict(FACTS, mount_type="ground_mount")
        items = ans.answer(f)["items"]
        self.assertNotIn("RAPID_SHUTDOWN", items)
        self.assertIn("GND_FOUNDATION", items)

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        for k in good:
            d = dict(good)
            del d[k]
            bads.append(json.dumps(d))
        d = dict(good); d["project_name"] = "x"; bads.append(json.dumps(d))
        d = dict(good); d["sample_module_count"] = "6"; bads.append(json.dumps(d))
        d = dict(good); d["sample_module_count"] = 7; bads.append(json.dumps(d))
        d = dict(good); d["circuit_test_count"] = 5; bads.append(json.dumps(d))
        d = dict(good); d["items"] = good["items"][:-1]; bads.append(json.dumps(d))
        d = dict(good); d["items"] = list(reversed(good["items"])); bads.append(json.dumps(d))
        d = dict(good); d["item_count"] = good["item_count"] + 1; bads.append(json.dumps(d))
        d = dict(good); d["checklist_type"] = "jurisdiction_inspection"; bads.append(json.dumps(d))
        d = dict(good); d["permit_number"] = "EL-55013"; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " junk")
        bads.append("")
        bads.append("[]")
        for b in bads:
            self.assertTrue(check.check_grade(case, b), b[:80])

    def test_runtime_flags_unknown_code(self):
        good = dict(ans.answer(FACTS))
        good["items"] = good["items"] + ["MADE_UP"]
        self.assertTrue(check.check_runtime(TEXT, json.dumps(good)))


if __name__ == "__main__":
    unittest.main()
