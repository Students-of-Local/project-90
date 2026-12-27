"""Unit tests for real-med-scan-triage."""
from __future__ import annotations
import json, sys, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "real-med-scan-triage"
sys.path.insert(0, str(SKILL / "scripts"))
import check as C, render as R

class TestRealMedScanTriage(unittest.TestCase):
    def test_parity_and_valid(self) -> None:
        for doc in [
            {"workflow": "real-med-scan-triage", "fields": {"modality": "chest_xray"}},
            {"workflow": "real-med-scan-triage", "fields": {"modality": "brain_mri"}},
            {"workflow": "unreadable-image", "fields": {}},
        ]:
            out = R.render(doc)
            self.assertEqual(out, C.compute_expected(doc))
            case = {"id": "t", "expected": out}
            self.assertEqual(C.check_runtime(case, json.dumps(doc)), [])
            self.assertEqual(C.check_grade(case, json.dumps(doc)), [])
            self.assertEqual(C.check_grade(case, json.dumps(out)), [])

    def test_rejections(self) -> None:
        for bad in [
            {"workflow": "real-med-scan-triage", "fields": {"modality": "ct_head"}},
            {"workflow": "unreadable-image", "fields": {"note": "blur"}},
            {"task_id": "real-med-scan-triage", "status": "valid", "modality": "chest_xray", "anatomy": "thorax", "plane": "pa_ap", "non_diagnostic": False},
        ]:
            self.assertTrue(C.check_runtime({}, json.dumps(bad)))

if __name__ == "__main__":
    unittest.main()
