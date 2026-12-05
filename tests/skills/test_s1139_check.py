import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1139" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1139_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "publication_title": "Harbor Quarterly",
    "master_file": "harbor_spring26.pdf",
    "format": "PDF/X-1a",
    "page_count": 96,
    "color_mode": "CMYK",
    "delivery_method": "secure FTP upload",
    "tracking_required": False,
    "transfer_size_mb": 412.5,
    "printer_name": "Northwick Press Co",
    "printer_contact": "jobs@northwickpress.example",
    "ship_date": "2026-03-10",
    "due_date": "2026-03-17",
}
CASE = {"input": "work order text", "expected": EXPECTED}


def _out(**changes):
    d = dict(EXPECTED)
    d.update(changes)
    return json.dumps(d)


class TestS1139Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _out()), [])

    def test_tracking_as_string_fails(self):
        bad = _out(tracking_required="no")
        self.assertTrue(check_grade(CASE, bad))

    def test_page_count_as_string_fails(self):
        bad = _out(page_count="96")
        self.assertTrue(check_grade(CASE, bad))

    def test_title_changed_fails(self):
        bad = _out(publication_title="x")
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_delivery_fails(self):
        bad = _out(delivery_method="email link")
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = json.loads(_out())
        bad["notes"] = "extra"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
