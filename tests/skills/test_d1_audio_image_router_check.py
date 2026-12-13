import importlib.util
import json
import unittest
from pathlib import Path

from p90.decision import decision_fields

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "d1-audio-image-router"
_PATH = SKILL / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("d1_audio_image_router_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

VOICE_INPUT = (
    "FILTER: tag:collections\n"
    "ITEM:\n"
    "id: vm-0817\n"
    "file: VM_20261209_0817.m4a\n"
    "source: phone voicemail\n"
    "from: Dana Whitfield 206-555-0184\n"
    "tags: collections, callback\n"
    "text: This is Dana from Crestline Supply. Invoice 5521 is overdue and I need a callback today.\n"
    "flags: urgent"
)
VOICE_EXPECTED = {
    "modality": "audio",
    "head": "LFM3-Omni-2B",
    "doc_type": "voicemail",
    "matches_filter": True,
    "extract_skill": "voicemail-triage-json",
    "priority": "urgent",
    "reason": "collections",
}
VOICE_CASE = {"input": VOICE_INPUT, "expected": VOICE_EXPECTED}

INVOICE_INPUT = (
    'FILTER: "invoice 5521"\n'
    "ITEM:\n"
    "id: inv-5521\n"
    "file: invoice_scan_5521.pdf\n"
    "source: scanned invoice\n"
    "from: Crestline Supply\n"
    "tags: ap, invoices\n"
    "text: Invoice 5521 image only scan, balance due 1,284.40, terms net 30.\n"
    "flags: none"
)
INVOICE_EXPECTED = {
    "modality": "document",
    "head": "LFM3-VL-2B",
    "doc_type": "scanned_invoice",
    "matches_filter": True,
    "extract_skill": "invoice-extract",
    "priority": "normal",
    "reason": "invoice 5521",
}
INVOICE_CASE = {"input": INVOICE_INPUT, "expected": INVOICE_EXPECTED}

SHEET_INPUT = (
    "FILTER: tag:inventory\n"
    "ITEM:\n"
    "id: xls-7781\n"
    "file: q4_counts.xlsx\n"
    "source: Excel export\n"
    "tags: inventory, warehouse\n"
    "text: none\n"
    "flags: none"
)
SHEET_EXPECTED = {
    "modality": "document",
    "head": "d1-2B",
    "doc_type": "spreadsheet",
    "matches_filter": True,
    "extract_skill": "csv-table-normalize",
    "priority": "normal",
    "reason": "inventory",
}
SHEET_CASE = {"input": SHEET_INPUT, "expected": SHEET_EXPECTED}

CHART_INPUT = (
    'FILTER: "headcount"\n'
    "ITEM:\n"
    "id: shot-3310\n"
    "file: dashboard_q4.png\n"
    "source: chart screenshot\n"
    "tags: sales, q4\n"
    "text: Bar chart of monthly revenue for the west region, values from 41k to 97k.\n"
    "flags: none"
)
CHART_EXPECTED = {
    "modality": "image",
    "head": "LFM3-VL-2B",
    "doc_type": "chart_screenshot",
    "matches_filter": False,
    "extract_skill": "none",
    "priority": "normal",
    "reason": "chart screenshot",
}
CHART_CASE = {"input": CHART_INPUT, "expected": CHART_EXPECTED}


def card(**overrides):
    return {**VOICE_EXPECTED, **overrides}


class TestD1AudioImageRouterValid(unittest.TestCase):
    def test_voicemail_card_passes(self):
        self.assertEqual(check_runtime(VOICE_INPUT, json.dumps(VOICE_EXPECTED)), [])
        self.assertEqual(check_grade(VOICE_CASE, json.dumps(VOICE_EXPECTED)), [])

    def test_scanned_invoice_pdf_passes(self):
        self.assertEqual(check_grade(INVOICE_CASE, json.dumps(INVOICE_EXPECTED)), [])

    def test_spreadsheet_without_text_uses_d1(self):
        self.assertEqual(check_grade(SHEET_CASE, json.dumps(SHEET_EXPECTED)), [])

    def test_non_matching_chart_routes_to_none(self):
        self.assertEqual(check_grade(CHART_CASE, json.dumps(CHART_EXPECTED)), [])

    def test_key_order_does_not_matter(self):
        reordered = {key: VOICE_EXPECTED[key] for key in reversed(list(VOICE_EXPECTED))}
        self.assertEqual(check_grade(VOICE_CASE, json.dumps(reordered)), [])

    def test_realistic_speech_noise_does_not_break_derivation(self):
        noisy = VOICE_INPUT.replace(
            "This is Dana from Crestline Supply.",
            "Hi, um, this is Dana, sorry, from Crestline Supply.",
        )
        self.assertEqual(check_runtime(noisy, json.dumps(VOICE_EXPECTED)), [])


class TestD1AudioImageRouterNegative(unittest.TestCase):
    # Runtime checks structure only: a schema-valid card with the wrong labels passes it and
    # fails grade. That keeps every runtime FIX line free of the expected answer.
    def test_wrong_modality_fails_grade(self):
        out = json.dumps(card(modality="image"))
        self.assertEqual(check_runtime(VOICE_INPUT, out), [])
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_wrong_head_fails_grade(self):
        out = json.dumps(card(head="LFM3-1.7B"))
        self.assertEqual(check_runtime(VOICE_INPUT, out), [])
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_wrong_doc_type_fails_grade(self):
        out = json.dumps(card(doc_type="call_recording"))
        self.assertEqual(check_runtime(VOICE_INPUT, out), [])
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_wrong_extract_skill_fails_grade(self):
        out = json.dumps(card(extract_skill="text-field-extract"))
        self.assertEqual(check_runtime(VOICE_INPUT, out), [])
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_wrong_priority_fails_grade(self):
        out = json.dumps(card(priority="normal"))
        self.assertEqual(check_runtime(VOICE_INPUT, out), [])
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_wrong_boolean_fails_grade(self):
        out = json.dumps(card(matches_filter=False, extract_skill="none"))
        self.assertEqual(check_runtime(VOICE_INPUT, out), [])
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_boolean_as_word_fails(self):
        out = json.dumps(card(matches_filter="yes"))
        self.assertTrue(check_runtime(VOICE_INPUT, out))
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_non_enum_label_fails(self):
        out = json.dumps(card(doc_type="invoice"))
        self.assertTrue(check_runtime(VOICE_INPUT, out))
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_runtime_reason_fix_names_the_rule_not_the_answer(self):
        out = json.dumps(card(reason="collections tag"))
        fixes = check_runtime(VOICE_INPUT, out)
        self.assertTrue(fixes)
        text = " ".join(fixes).lower()
        for answer in ("voicemail", "voicemail-triage-json", "urgent", "lfm3-omni-2b"):
            self.assertNotIn(answer, text)

    def test_reason_case_change_fails(self):
        out = json.dumps(card(reason="Collections"))
        self.assertTrue(check_runtime(VOICE_INPUT, out))
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_paraphrased_reason_fails(self):
        out = json.dumps(card(reason="collections tag"))
        self.assertTrue(check_runtime(VOICE_INPUT, out))
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_missing_field_fails(self):
        payload = dict(VOICE_EXPECTED)
        del payload["matches_filter"]
        self.assertTrue(check_grade(VOICE_CASE, json.dumps(payload)))

    def test_extra_field_fails(self):
        out = json.dumps({**VOICE_EXPECTED, "confidence": 0.9})
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_cross_case_answer_fails(self):
        self.assertTrue(check_grade(VOICE_CASE, json.dumps(INVOICE_EXPECTED)))
        self.assertTrue(check_grade(INVOICE_CASE, json.dumps(VOICE_EXPECTED)))

    def test_image_extension_without_image_source_is_document_wrong(self):
        # A pdf scan is document modality but still a vision head; a plain document answer must fail.
        out = json.dumps({**INVOICE_EXPECTED, "head": "LFM3-1.7B"})
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_fenced_json_fails(self):
        out = "```json\n" + json.dumps(VOICE_EXPECTED) + "\n```"
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_prose_wrapped_fails(self):
        out = "Here is the card: " + json.dumps(VOICE_EXPECTED)
        self.assertTrue(check_grade(VOICE_CASE, out))

    def test_empty_fails(self):
        self.assertTrue(check_grade(VOICE_CASE, ""))


class TestDecisionSchemaIntegration(unittest.TestCase):
    def test_decision_head_picks_up_enum_and_boolean_fields(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("decision_model", manifest)
        fields = decision_fields(manifest["output_schema"])
        self.assertEqual(
            list(fields),
            [
                "modality",
                "head",
                "doc_type",
                "matches_filter",
                "extract_skill",
                "priority",
            ],
        )

    def test_decision_fields_are_choice_or_noul(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        for name, node in decision_fields(manifest["output_schema"]).items():
            self.assertIn(node.get("type"), ("string", "boolean"), name)
            if node.get("type") == "string":
                self.assertGreaterEqual(len(node.get("enum", [])), 2, name)


if __name__ == "__main__":
    unittest.main()
