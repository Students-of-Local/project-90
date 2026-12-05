import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0880" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "COUNTY DETENTION CENTER - BOOKING SHEET\n"
    "Name: Okafor, Dennis Ray      Booking No: BK-204518\n"
    "DOB: 04/07/1990               Booked: 03/14/2025\n"
    "Charges:\n"
    " 1. PC 459.2   Burglary in the Second Degree   FEL\n"
    " 2. PC 647(f)  Public Intoxication             MISD\n"
    " 3. VC 21453   Failure to Stop at Red Signal   INF\n"
    "Court notes: Ct 1 pleaded guilty 03/20. Ct 2 dropped by DA. Ct 3 hearing set.\n"
)

FACTS = {
    "inmate_name": "Okafor, Dennis Ray",
    "inmate_id": "BK-204518",
    "birth_date": "04/07/1990",
    "booking_date": "03/14/2025",
    "charges": [
        {"statute": "PC 459.2", "description": "Burglary in the Second Degree", "level": "felony", "status": "convicted"},
        {"statute": "PC 647(f)", "description": "Public Intoxication", "level": "misdemeanor", "status": "dismissed"},
        {"statute": "VC 21453", "description": "Failure to Stop at Red Signal", "level": "infraction", "status": "pending"},
    ],
}


class S0880Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        self.assertEqual(self.expected["birth_date"], "1990-04-07")
        self.assertEqual(self.expected["active_charge_count"], 2)
        self.assertEqual(self.expected["most_serious_active_level"], "felony")

    def test_all_dismissed(self):
        f = copy.deepcopy(FACTS)
        for c in f["charges"]:
            c["status"] = "dismissed"
        a = ans.answer(f)
        self.assertEqual(a["active_charge_count"], 0)
        self.assertEqual(a["most_serious_active_level"], "none")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["inmate_id"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad["inmate_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(self.expected)
        bad["active_charge_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad["active_charge_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.expected)
        bad["charges"][0]["statute"] = "PC 459.3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_swapped_date(self):
        bad = copy.deepcopy(self.expected)
        bad["birth_date"] = "1990-07-04"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_status_and_count(self):
        bad = copy.deepcopy(self.expected)
        bad["charges"][1]["status"] = "pending"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any("active_charge_count" in x for x in fixes))

    def test_dropped_charge(self):
        bad = copy.deepcopy(self.expected)
        bad["charges"] = bad["charges"][:2]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_extra_key(self):
        bad = copy.deepcopy(self.expected)
        bad["note"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_whole_float_count_ok(self):
        ok = copy.deepcopy(self.expected)
        ok["active_charge_count"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(ok)), [])


if __name__ == "__main__":
    unittest.main()
