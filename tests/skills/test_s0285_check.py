from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest


CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0285" / "scripts" / "check.py"
ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0285" / "scripts" / "answer.py"

spec = importlib.util.spec_from_file_location("s0285_check", CHECK_PATH)
check_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mod)
check_runtime = check_mod.check_runtime
check_grade = check_mod.check_grade

ans_spec = importlib.util.spec_from_file_location("s0285_answer", ANSWER_PATH)
answer_mod = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(answer_mod)
answer_fn = answer_mod.answer


class TestS0285Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "system_name": "ApexGateway-v4",
            "release_date": "2026-05-15",
            "target_environment": "production",
            "cpu_cores": 16,
            "memory_gb": 64,
            "storage_gb": 500,
            "ha_mode": "active_active",
            "service_port": 8443,
            "backup_retention_days": 30,
            "package_name": "apexgateway-4.1.0-x86_64.rpm",
        }
        self.expected = answer_fn(self.facts)
        self.case = {
            "input": "dummy input text describing facts",
            "expected": self.expected,
        }

    def test_valid_answer_passes(self) -> None:
        output_str = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], output_str), [])
        self.assertEqual(check_grade(self.case, output_str), [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_junk_appended_fails(self) -> None:
        output_str = json.dumps(self.expected) + "\nextra_junk"
        self.assertTrue(check_grade(self.case, output_str))

    def test_dropped_field_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        del bad["specification_document"]["hardware_requirements"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_x_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["specification_document"]["system_name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["specification_document"]["hardware_requirements"]["cpu_cores"] = "16"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_changed_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["specification_document"]["release_date"] = "2026-05-16"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
