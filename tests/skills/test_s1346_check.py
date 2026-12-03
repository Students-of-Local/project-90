import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1346" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1346_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "order_number": "WO-40217",
    "site_id": "TS-0912-B",
    "latitude": 41.2387,
    "longitude": -95.9341,
    "tower_height_ft": 180,
    "access_note": "Gate code at east fence",
    "work_type": "antenna_install",
}
CASE = {"input": "packet", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS1346Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_wrong_site_id_fails(self):
        bad = dict(EXPECTED, site_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_height_as_string_fails(self):
        bad = dict(EXPECTED, tower_height_ft="180")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_work_type_fails(self):
        bad = dict(EXPECTED, work_type="install")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_or_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))
        self.assertTrue(check_runtime("packet", "not json"))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime("packet", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
