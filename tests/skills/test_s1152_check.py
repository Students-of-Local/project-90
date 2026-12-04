import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1152" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1152_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


_EXPECTED = {
    "account_holder": "Quillon Depot Partners",
    "account_type": "checking",
    "opening_deposit_dollars": 2500,
    "entry_status": "complete",
    "filing_location": "new_accounts_drawer",
    "related_forms": [{"form_name": "Signature Card", "form_number": "NA-204"}],
}
_CASE = {"input": "packet", "expected": _EXPECTED}


class TestS1152Check(unittest.TestCase):
    def _good(self):
        return json.dumps(_EXPECTED)

    def test_valid_output_passes(self):
        self.assertEqual(check_grade(_CASE, self._good()), [])

    def test_fence_fails(self):
        self.assertTrue(check_runtime("packet", "```json\n" + self._good() + "\n```"))

    def test_string_deposit_fails(self):
        bad = dict(_EXPECTED, opening_deposit_dollars="2500")
        self.assertTrue(check_grade(_CASE, json.dumps(bad)))

    def test_wrong_holder_fails(self):
        bad = dict(_EXPECTED, account_holder="x")
        self.assertTrue(check_grade(_CASE, json.dumps(bad)))

    def test_missing_forms_fails(self):
        bad = dict(_EXPECTED)
        del bad["related_forms"]
        self.assertTrue(check_grade(_CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(_CASE, ""))


if __name__ == "__main__":
    unittest.main()
