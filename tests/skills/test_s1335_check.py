from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestS1335Check(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        check_path = root / "skills" / "s1335" / "scripts" / "check.py"
        answer_path = root / "skills" / "s1335" / "scripts" / "answer.py"
        self.check_mod = _load_module(check_path, "s1335_check")
        self.answer_mod = _load_module(answer_path, "s1335_answer")

    def test_valid_case_passes(self):
        facts = {
            "facility_name": "Apex Financial Tower",
            "work_order_no": "WO-7712",
            "service_date": "2026-05-18",
            "service_type": "corrective_repair",
            "client_department": "Executive Trading Floor",
            "reported_issue": "Intermittent audio dropouts in broadcast feeds",
            "labor_hours": 2.0,
            "materials_cost": 150.0,
            "billing_status": "billable",
            "report_id": "TR-3320",
            "audio_snr_db": 71.0,
            "video_jitter_ms": 0.5,
            "hdmi_edid_handshake": "pass",
            "acoustic_spl_db": 65.0,
            "test_verdict": "pass",
            "maintenance_id": "ML-6614",
            "primary_system": "conference_room_display",
            "action_taken": "cable_replacement",
            "parts_replaced_count": 2,
            "equipment_operational_status": "fully_operational",
        }
        expected = self.answer_mod.answer(facts)
        case = {"input": "Sample input string", "facts": facts, "expected": expected}
        output_str = json.dumps(expected)

        runtime_errs = self.check_mod.check_runtime(case["input"], output_str)
        self.assertEqual(runtime_errs, [])
        grade_errs = self.check_mod.check_grade(case, output_str)
        self.assertEqual(grade_errs, [])

    def test_bad_outputs_fail(self):
        facts = {
            "facility_name": "Apex Financial Tower",
            "work_order_no": "WO-7712",
            "service_date": "2026-05-18",
            "service_type": "corrective_repair",
            "client_department": "Executive Trading Floor",
            "reported_issue": "Intermittent audio dropouts in broadcast feeds",
            "labor_hours": 2.0,
            "materials_cost": 150.0,
            "billing_status": "billable",
            "report_id": "TR-3320",
            "audio_snr_db": 71.0,
            "video_jitter_ms": 0.5,
            "hdmi_edid_handshake": "pass",
            "acoustic_spl_db": 65.0,
            "test_verdict": "pass",
            "maintenance_id": "ML-6614",
            "primary_system": "conference_room_display",
            "action_taken": "cable_replacement",
            "parts_replaced_count": 2,
            "equipment_operational_status": "fully_operational",
        }
        expected = self.answer_mod.answer(facts)
        case = {"input": "Sample input string", "facts": facts, "expected": expected}

        # 1. Empty output
        self.assertTrue(self.check_mod.check_grade(case, ""))

        # 2. Missing key
        bad1 = dict(expected)
        del bad1["record_reconciliation"]
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad1)))

        # 3. Wrong string
        bad2 = json.loads(json.dumps(expected))
        bad2["facility_name"] = "Wrong Facility"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad2)))

        # 4. Numerical error
        bad3 = json.loads(json.dumps(expected))
        bad3["record_reconciliation"]["total_service_cost"] += 50.0
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad3)))

        # 5. Type mismatch (string instead of int/float)
        bad4 = json.loads(json.dumps(expected))
        bad4["work_order_record"]["labor_hours"] = "2.0"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad4)))


if __name__ == "__main__":
    unittest.main()
