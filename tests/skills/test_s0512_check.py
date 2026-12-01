import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0512" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0512_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "We need county boundary polygons for Harlow County. The agency publishes a bulk file download.",
    "expected": {
        "dataset": "county boundary polygons",
        "data_type": "vector",
        "source_type": "government",
        "access_method": "download",
    },
}


class TestS0512Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = '{"dataset": "county boundary polygons", "data_type": "vector", "source_type": "government", "access_method": "download"}'
        self.assertEqual(chk.check_grade(CASE, good), [])

    def test_wrong_enum_fails(self):
        bad = '{"dataset": "county boundary polygons", "data_type": "raster", "source_type": "government", "access_method": "download"}'
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_changed_text_fails(self):
        bad = '{"dataset": "x", "data_type": "vector", "source_type": "government", "access_method": "download"}'
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        bad = '```json\n{"dataset": "county boundary polygons", "data_type": "vector", "source_type": "government", "access_method": "download"}\n```'
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
