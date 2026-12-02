from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestS0350Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(__file__).resolve().parents[2] / "skills" / "s0350" / "scripts"
        cls.check_mod = load_module("s0350_check", base / "check.py")
        cls.answer_mod = load_module("s0350_answer", base / "answer.py")

    def test_answer_and_valid_grade(self):
        facts = {
            "reporting_month": "2026-03",
            "network_zone": "East-DC-Core",
            "total_monitored_hours": 720,
            "downtime_minutes": 45,
            "incident_count": 3,
            "sla_target_percent": 99.9,
            "avg_latency_ms": 14.25,
            "packet_loss_percent": 0.05,
            "health_status": "optimal",
        }
        expected = self.answer_mod.answer(facts)
        case = {"input": "Sample prompt", "expected": expected}
        valid_output_str = json.dumps(expected)

        # Runtime passes
        runtime_errs = self.check_mod.check_runtime(case["input"], valid_output_str)
        self.assertEqual(runtime_errs, [])

        # Grade passes
        grade_errs = self.check_mod.check_grade(case, valid_output_str)
        self.assertEqual(grade_errs, [])

    def test_rejected_mutations(self):
        facts = {
            "reporting_month": "2026-03",
            "network_zone": "East-DC-Core",
            "total_monitored_hours": 720,
            "downtime_minutes": 45,
            "incident_count": 3,
            "sla_target_percent": 99.9,
            "avg_latency_ms": 14.25,
            "packet_loss_percent": 0.05,
            "health_status": "optimal",
        }
        expected = self.answer_mod.answer(facts)
        case = {"input": "Sample prompt", "expected": expected}

        # 1. Dropped required field
        bad1 = dict(expected)
        del bad1["health_status"]
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad1)))

        # 2. First text field set to 'x'
        bad2 = dict(expected)
        bad2["reporting_month"] = "x"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad2)))

        # 3. Field changed to another type (bool to string)
        bad3 = dict(expected)
        bad3["sla_met"] = "false"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad3)))

        # 4. One character changed in numeric field
        bad4 = dict(expected)
        bad4["uptime_percent"] = 99.8951
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad4)))

        # 5. Junk appended
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(expected) + "\n extra garbage"))

        # 6. Empty output
        self.assertTrue(self.check_mod.check_grade(case, ""))


if __name__ == "__main__":
    unittest.main()
