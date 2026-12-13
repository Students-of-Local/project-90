import importlib.util
import json
import unittest
from pathlib import Path

_PATH = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "text-field-extract"
    / "scripts"
    / "check.py"
)
_spec = importlib.util.spec_from_file_location("text_field_extract_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

FIELDS = {
    "email": "email",
    "phone": "phone",
    "amount": "currency",
    "date": "date",
    "id": "id",
    "postal": "postal",
}
TEXT = (
    "REGION: US\n"
    "Ridgeway Fabrication\n"
    "Invoice No: INV-2041\n"
    "Invoice Date: 03/14/26\n"
    "Email: accounts@ridgeway.example\n"
    "Phone: (415) 555-0142\n"
    "Subtotal: $1,180.00\n"
    "Total Due: $1,277.35\n"
    "Ship to: 42 Foundry Road, Oakland, CA 94607"
)
INPUT = json.dumps({"FIELDS": FIELDS, "TEXT": TEXT})
EXPECTED = {
    "email": "accounts@ridgeway.example",
    "phone": "+14155550142",
    "amount": 1277.35,
    "date": "2026-03-14",
    "id": "INV-2041",
    "postal": "94607",
}
EVIDENCE = {
    "email": "accounts@ridgeway.example",
    "phone": "(415) 555-0142",
    "amount": "$1,277.35",
    "date": "03/14/26",
    "id": "INV-2041",
    "postal": "94607",
}
CASE = {"input": INPUT, "expected": EXPECTED}
VALID = json.dumps({"values": EXPECTED, "evidence": EVIDENCE})


def output(values=None, evidence=None):
    return json.dumps(
        {
            "values": {**EXPECTED, **(values or {})},
            "evidence": {**EVIDENCE, **(evidence or {})},
        }
    )


class TestTextFieldExtract(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime(INPUT, VALID), [])
        self.assertEqual(check_grade(CASE, VALID), [])

    def test_invented_email_fails(self):
        out = output(
            {"email": "ghost@ridgeway.example"},
            {"email": "ghost@ridgeway.example"},
        )
        self.assertTrue(check_grade(CASE, out))

    def test_invented_email_with_real_evidence_fails(self):
        out = output({"email": "ghost@ridgeway.example"})
        self.assertTrue(check_grade(CASE, out))

    def test_ungrounded_evidence_fails(self):
        out = output(evidence={"phone": "555-9999"})
        self.assertTrue(check_grade(CASE, out))

    def test_bad_calendar_date_fails(self):
        out = output({"date": "2026-02-30"}, {"date": "03/14/26"})
        self.assertTrue(check_grade(CASE, out))

    def test_non_iso_date_fails(self):
        out = output({"date": "03/14/2026"}, {"date": "03/14/26"})
        self.assertTrue(check_grade(CASE, out))

    def test_wrong_type_amount_fails(self):
        out = output({"amount": "1277.35"})
        self.assertTrue(check_grade(CASE, out))

    def test_grounded_but_wrong_amount_fails_grade(self):
        out = output({"amount": 1180.0}, {"amount": "$1,180.00"})
        self.assertEqual(check_runtime(INPUT, out), [])
        self.assertTrue(check_grade(CASE, out))

    def test_phone_must_be_e164(self):
        out = output({"phone": "4155550142"}, {"phone": "(415) 555-0142"})
        self.assertTrue(check_grade(CASE, out))

    def test_bad_postal_fails(self):
        out = output({"postal": "9460"}, {"postal": "94607"})
        self.assertTrue(check_grade(CASE, out))

    def test_missing_key_fails(self):
        data = json.loads(VALID)
        del data["values"]["postal"]
        self.assertTrue(check_grade(CASE, json.dumps(data)))

    def test_null_value_with_evidence_fails(self):
        out = output({"amount": None})
        self.assertTrue(check_grade(CASE, out))

    def test_null_when_text_has_value_fails(self):
        out = output({"amount": None}, {"amount": None})
        self.assertTrue(check_grade(CASE, out))

    def test_fence_wrapped_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + VALID + "\n```"))

    def test_missing_fields_case_passes(self):
        case = {
            "input": json.dumps(
                {"FIELDS": FIELDS, "TEXT": "REGION: US\nNothing else on this note."}
            ),
            "expected": {key: None for key in FIELDS},
        }
        out = json.dumps(
            {
                "values": {key: None for key in FIELDS},
                "evidence": {key: None for key in FIELDS},
            }
        )
        self.assertEqual(check_grade(case, out), [])


if __name__ == "__main__":
    unittest.main()
