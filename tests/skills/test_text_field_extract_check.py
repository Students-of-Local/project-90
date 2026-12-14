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

_RENDER_PATH = _PATH.with_name("render.py")
_render_spec = importlib.util.spec_from_file_location(
    "text_field_extract_render", _RENDER_PATH
)
render_mod = importlib.util.module_from_spec(_render_spec)
_render_spec.loader.exec_module(render_mod)
render_reply = render_mod.render_reply
render_fix = render_mod.Fix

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


class TestTextFieldRender(unittest.TestCase):
    def raw(self, region="US", **values):
        card = {key: None for key in FIELDS}
        card.update(values)
        return json.dumps({"region": region, "values": card})

    def test_us_ten_digit_phone_gains_country_code(self):
        out = json.loads(render_reply(self.raw(phone="(208) 555-0164")))
        self.assertEqual(out["values"]["phone"], "+12085550164")

    def test_partially_normalized_us_phone_gains_country_code(self):
        out = json.loads(render_reply(self.raw(phone="+2085550164")))
        self.assertEqual(out["values"]["phone"], "+12085550164")

    def test_us_printed_country_code_is_kept_once(self):
        out = json.loads(render_reply(self.raw(phone="+1 512-555-0177")))
        self.assertEqual(out["values"]["phone"], "+15125550177")

    def test_gb_trunk_zero_becomes_country_code(self):
        out = json.loads(render_reply(self.raw(region="GB", phone="0131 555 0182")))
        self.assertEqual(out["values"]["phone"], "+441315550182")
        self.assertEqual(out["evidence"]["phone"], "0131 555 0182")

    def test_mechanical_fields_normalize_and_evidence_stays_printed(self):
        raw = self.raw(
            region="DE",
            email="Einkauf@Kranich-Werkstoffe.example",
            phone="+49 30 5550 1274",
            amount="3.480,50 EUR",
            date="14.11.2026",
            id="PO-2026-4471",
            postal="10119",
        )
        out = json.loads(render_reply(raw))
        self.assertEqual(out["values"]["email"], "einkauf@kranich-werkstoffe.example")
        self.assertEqual(out["values"]["amount"], 3480.5)
        self.assertEqual(out["values"]["date"], "2026-11-14")
        self.assertEqual(out["evidence"]["amount"], "3.480,50 EUR")

    def test_gb_postal_gains_its_space(self):
        out = json.loads(render_reply(self.raw(region="GB", postal="eh22er")))
        self.assertEqual(out["values"]["postal"], "EH2 2ER")

    def test_rendered_gb_card_grades(self):
        text = (
            "REGION: GB\nEllery & Fenn Ltd\n14 Princes Street\nEdinburgh EH2 2ER\n"
            "Tel: 0131 555 0182\nEmail: hello@elleryfenn.example\n"
            "Invoice ID: EF-7719\nInvoice Date: 19/05/2026\nAmount: £1,248.00"
        )
        case = {
            "input": json.dumps({"FIELDS": FIELDS, "TEXT": text}),
            "expected": {
                "email": "hello@elleryfenn.example",
                "phone": "+441315550182",
                "amount": 1248.0,
                "date": "2026-05-19",
                "id": "EF-7719",
                "postal": "EH2 2ER",
            },
        }
        out = render_reply(
            self.raw(
                region="GB",
                email="hello@elleryfenn.example",
                phone="0131 555 0182",
                amount="£1,248.00",
                date="19/05/2026",
                id="EF-7719",
                postal="EH2 2ER",
            )
        )
        self.assertEqual(check_grade(case, out), [])

    def test_empty_object_is_rejected(self):
        with self.assertRaises(render_fix):
            render_reply("{}")


if __name__ == "__main__":
    unittest.main()
