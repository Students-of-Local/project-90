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
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

TEXT1 = ("CLOSEOUT RECORD - Project No. SP-2291 (Permit BP-88213)\n"
         "Site: Willow Creek Elementary School, 14 Mill Rd\n"
         "Array: roof-mounted, 38.4 kW DC. String inverters. No battery storage.\n"
         "Grid-tied. Request: full closeout review and site inspection.")
FACTS1 = {"project_id": "SP-2291", "site_name": "Willow Creek Elementary School",
          "system_kw": 38.4, "mount_type": "rooftop", "inverter_type": "string",
          "battery": "no_battery", "interconnection": "grid_tied", "purpose": "combined"}
TEXT3 = ("Project No. SP-4410 | Harbor Supply Co | solar carport, 25 kW DC, microinverters, "
         "ESS installed, utility interconnection. Desk review.")
FACTS3 = {"project_id": "SP-4410", "site_name": "Harbor Supply Co", "system_kw": 25,
          "mount_type": "carport", "inverter_type": "micro", "battery": "with_battery",
          "interconnection": "grid_tied", "purpose": "document_review"}


def make_case(text, facts):
    return {"input": text, "expected": answer_mod.answer(facts)}


class TestS0432(unittest.TestCase):
    def test_expected_values(self):
        exp = answer_mod.answer(FACTS1)
        self.assertEqual(len(exp["checklist"]), 15)
        self.assertIn("PRODUCTION_METER_CHECK", exp["checklist"])
        exp3 = answer_mod.answer(FACTS3)
        self.assertEqual(exp3["checklist"][-1], "WARRANTY_AND_MANUAL_PACKET")
        self.assertIn("ARC_FLASH_STUDY_REVIEW", exp3["checklist"])

    def test_valid_pass(self):
        for text, facts in ((TEXT1, FACTS1), (TEXT3, FACTS3)):
            case = make_case(text, facts)
            self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])
            self.assertEqual(check_runtime(text, json.dumps(case["expected"])), [])

    def test_fenced_pass(self):
        case = make_case(TEXT1, FACTS1)
        out = "```json\n" + json.dumps(case["expected"]) + "\n```"
        self.assertEqual(check_grade(case, out), [])

    def test_bad_outputs_fail(self):
        case = make_case(TEXT1, FACTS1)
        good = case["expected"]
        self.assertTrue(check_grade(case, ""))
        self.assertTrue(check_grade(case, json.dumps(good) + " junk"))
        bad = dict(good); del bad["checklist"]
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good); bad["project_id"] = "x"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good); bad["purpose"] = "field_inspection"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good); bad["checklist"] = "PERMIT_FINAL_SIGNOFF"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good); bad["checklist"] = good["checklist"][:-1]
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good); bad["site_name"] = good["site_name"][:-1] + "X"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good); bad["checklist"] = list(reversed(good["checklist"]))
        self.assertTrue(check_grade(case, json.dumps(bad)))

    def test_wrong_logic_fails(self):
        case = make_case(TEXT3, FACTS3)
        good = case["expected"]
        bad = dict(good)
        bad["checklist"] = [c for c in good["checklist"] if c != "ARC_FLASH_STUDY_REVIEW"]
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good)
        bad["checklist"] = good["checklist"] + ["MODULE_RACKING_TORQUE"]
        self.assertTrue(check_grade(case, json.dumps(bad)))

    def test_runtime_fixes(self):
        good = answer_mod.answer(FACTS1)
        bad = dict(good); bad["project_id"] = "BP-88213x"
        self.assertTrue(check_runtime(TEXT1, json.dumps(bad)))
        bad = dict(good); bad["checklist"] = good["checklist"] + ["GROUND_FOUNDATION_FENCING"]
        self.assertTrue(check_runtime(TEXT1, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
