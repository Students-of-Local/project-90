import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0285" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    "system_name": "Harbor Supply Co Order Portal",
    "entries": [
        {"log_seq": 3, "component": "web-tier", "kind": "installation_instruction", "text": "apt-get install nginx=1.24 on both hosts"},
        {"log_seq": 1, "component": "web-tier", "kind": "design_specification", "text": "TLS 1.2 or higher required on all public listeners"},
        {"log_seq": 2, "component": "database", "kind": "installation_instruction", "text": "Create schema orders_db with utf8mb4"},
        {"log_seq": 4, "component": "database", "kind": "system_information", "text": "Nightly backup overlaps the 02:00 batch job"},
    ],
}
INPUT = (
    "HANDOFF NOTES - Harbor Supply Co Order Portal\n"
    "log 3 | web-tier | Install: apt-get install nginx=1.24 on both hosts\n"
    "log 1 | web-tier | Spec: TLS 1.2 or higher required on all public listeners\n"
    "log 2 | database | Install: Create schema orders_db with utf8mb4\n"
    "log 4 | database | Known issue: Nightly backup overlaps the 02:00 batch job\n"
)


class S0285Test(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        steps = [e["step"] for e in self.expected["entries"]]
        self.assertEqual(steps, [2, 0, 1, 0])
        self.assertEqual(self.expected["install_count"], 2)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_float_whole_ok(self):
        self.assertEqual(check_grade(self.case, self.good.replace('"step": 2', '"step": 2.0')), [])

    def test_wrong_step_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["step"] = 1
        bad["entries"][2]["step"] = 2
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_section_fails(self):
        bad = json.loads(self.good)
        bad["entries"][1]["section"] = "system_information"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["info_count"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["system_name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["spec_count"] = "1"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["entries"][0]["step"] = True
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = json.loads(self.good)
        bad["entries"][2]["text"] = bad["entries"][2]["text"].replace("utf8mb4", "utf8mb3")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check_grade(self.case, self.good + " extra"))
        self.assertTrue(check_grade(self.case, ""))

    def test_reordered_entries_fail(self):
        bad = json.loads(self.good)
        bad["entries"].reverse()
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_runtime_catches_bad_copy(self):
        bad = json.loads(self.good)
        bad["entries"][1]["text"] = "TLS 1.3 required"
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
