import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0467" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project": "Harbor Supply Co Warehouse",
    "drawing_revision": "B",
    "estimate_revision": "C",
    "lines": [
        {"item": "Duplex receptacle", "qty": 40, "unit_cost": 18.5, "stated_amount": 740.0},
        {"item": "12 AWG THHN wire", "qty": 6, "unit_cost": 42.25, "stated_amount": 253.5},
        {"item": "Panel breaker 20A", "qty": 5, "unit_cost": 11.2, "stated_amount": 65.0},
    ],
    "stated_total": 1058.5,
    "circuits": [
        {"circuit": "C-1 Dock receptacles", "wire_gauge": 12, "breaker_amps": 20, "load_amps": 17},
        {"circuit": "C-2 Office lights", "wire_gauge": 14, "breaker_amps": 20, "load_amps": 9},
    ],
}

INPUT = (
    "HARBOR SUPPLY CO WAREHOUSE - ELECTRICAL PACKAGE\n"
    "Project: Harbor Supply Co Warehouse\n"
    "Drawing E-101 title block: Rev B\nEstimate header: based on drawing Rev C\n"
    "Duplex receptacle | 40 | $18.50 | $740.00\n"
    "12 AWG THHN wire | 6 | $42.25 | $253.50\n"
    "Panel breaker 20A | 5 | $11.20 | $65.00\n"
    "Estimate total: $1,058.50\n"
    "C-1 Dock receptacles: 12 AWG, 20 A breaker, load 17 A\n"
    "C-2 Office lights: 14 AWG, 20 A breaker, load 9 A\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["corrected_total"], 1049.5)
        self.assertEqual(e["issue_count"], 5)
        self.assertEqual(e["decision"], "return_for_correction")
        self.assertEqual([c["finding"] for c in e["circuit_checks"]],
                         ["load_over_80_percent", "breaker_exceeds_wire"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_equal_80_percent_conforms(self):
        f = copy.deepcopy(FACTS)
        f["circuits"] = [{"circuit": "L-4 Shop lighting", "wire_gauge": 10, "breaker_amps": 30, "load_amps": 24}]
        self.assertEqual(ans.answer(f)["circuit_checks"][0]["finding"], "conforms")

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["decision"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["estimate_lines"][2]["line_status"] = "correct"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_amount_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["estimate_lines"][2]["correct_amount"] = 65.0
        bad["corrected_total"] = 1058.5
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["corrected_total"] = 1049.4
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_project_changed_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["project"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["issue_count"] = "5"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_bool_for_number_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["corrected_total"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["note"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered_lines_fail(self):
        bad = copy.deepcopy(self.expected)
        bad["estimate_lines"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_flags_bad_item(self):
        bad = copy.deepcopy(self.expected)
        bad["estimate_lines"][0]["item"] = "Duplex outlet"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_runtime_flags_inconsistent_count(self):
        bad = copy.deepcopy(self.expected)
        bad["issue_count"] = 2
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
