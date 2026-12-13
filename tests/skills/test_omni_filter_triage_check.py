import importlib.util
import json
import unittest
from pathlib import Path

from p90.decision import decision_fields

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "omni-filter-triage"
_PATH = SKILL / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("omni_filter_triage_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

AUDIO_INPUT = (
    'QUERY: "wire transfer"\n'
    "ITEM:\n"
    "id: call-8831\n"
    "type: audio\n"
    "source: voicemail\n"
    "transcript: Hi, this is Dana. Please call me back at 206-555-0184 about the wire transfer approval.\n"
    "flags: none"
)
AUDIO_EXPECTED = {
    "modality_route": "audio",
    "priority": "normal",
    "action": "extract",
    "needs_ocr": False,
    "contains_pii": True,
    "matches_query": True,
    "match_reason": "wire transfer",
}
AUDIO_CASE = {"input": AUDIO_INPUT, "expected": AUDIO_EXPECTED}

DOC_INPUT = (
    'QUERY: "purchase order"\n'
    "ITEM:\n"
    "id: eml-7710\n"
    "type: email\n"
    "from: Procurement <procurement@summitrail.example>\n"
    "tags: finance, approval\n"
    "title: purchase order 5521 ready for signoff\n"
    "body: The purchase order needs your signature by 5pm today. This is urgent.\n"
    "flags: urgent"
)
DOC_EXPECTED = {
    "modality_route": "document",
    "priority": "urgent",
    "action": "escalate",
    "needs_ocr": False,
    "contains_pii": True,
    "matches_query": True,
    "match_reason": "purchase order",
}
DOC_CASE = {"input": DOC_INPUT, "expected": DOC_EXPECTED}

SKIP_INPUT = (
    "QUERY: tag:invoice\n"
    "ITEM:\n"
    "id: msg-9901\n"
    "type: spam\n"
    "from: Lucky Draw Team\n"
    "tags: promo\n"
    "title: You won a gift card\n"
    "body: Claim your prize now.\n"
    "flags: none"
)
SKIP_EXPECTED = {
    "modality_route": "skip",
    "priority": "low",
    "action": "archive",
    "needs_ocr": False,
    "contains_pii": False,
    "matches_query": False,
    "match_reason": "",
}
SKIP_CASE = {"input": SKIP_INPUT, "expected": SKIP_EXPECTED}


def card(**overrides):
    return {**AUDIO_EXPECTED, **overrides}


class TestOmniFilterTriageValid(unittest.TestCase):
    def test_audio_card_passes(self):
        self.assertEqual(check_runtime(AUDIO_INPUT, json.dumps(AUDIO_EXPECTED)), [])
        self.assertEqual(check_grade(AUDIO_CASE, json.dumps(AUDIO_EXPECTED)), [])

    def test_urgent_document_passes(self):
        self.assertEqual(check_grade(DOC_CASE, json.dumps(DOC_EXPECTED)), [])

    def test_skip_card_passes(self):
        self.assertEqual(check_grade(SKIP_CASE, json.dumps(SKIP_EXPECTED)), [])

    def test_key_order_does_not_matter(self):
        reordered = {key: AUDIO_EXPECTED[key] for key in reversed(list(AUDIO_EXPECTED))}
        self.assertEqual(check_grade(AUDIO_CASE, json.dumps(reordered)), [])


class TestOmniFilterTriageNegative(unittest.TestCase):
    def test_wrong_enum_value_fails(self):
        out = json.dumps(card(modality_route="video"))
        self.assertTrue(check_runtime(AUDIO_INPUT, out))
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_wrong_priority_fails_grade(self):
        out = json.dumps(card(priority="low"))
        self.assertTrue(check_runtime(AUDIO_INPUT, out))
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_wrong_action_fails(self):
        out = json.dumps(card(action="keep"))
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_wrong_boolean_fails(self):
        out = json.dumps(card(contains_pii=False))
        self.assertTrue(check_runtime(AUDIO_INPUT, out))
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_boolean_as_word_fails(self):
        out = json.dumps(card(contains_pii="yes"))
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_wrong_match_reason_fails(self):
        out = json.dumps(card(match_reason="Wire Transfer"))
        self.assertTrue(check_runtime(AUDIO_INPUT, out))
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_missing_field_fails(self):
        payload = dict(AUDIO_EXPECTED)
        del payload["needs_ocr"]
        self.assertTrue(check_grade(AUDIO_CASE, json.dumps(payload)))

    def test_extra_field_fails(self):
        out = json.dumps({**AUDIO_EXPECTED, "confidence": 0.9})
        self.assertTrue(check_grade(AUDIO_CASE, out))

    def test_cross_case_answer_fails(self):
        self.assertTrue(check_grade(AUDIO_CASE, json.dumps(DOC_EXPECTED)))

    def test_fenced_json_fails(self):
        self.assertTrue(
            check_grade(AUDIO_CASE, "```json\n" + json.dumps(AUDIO_EXPECTED) + "\n```")
        )

    def test_prose_wrapped_fails(self):
        self.assertTrue(
            check_grade(AUDIO_CASE, "Here is the card: " + json.dumps(AUDIO_EXPECTED))
        )

    def test_empty_fails(self):
        self.assertTrue(check_grade(AUDIO_CASE, ""))


class TestDecisionSchemaIntegration(unittest.TestCase):
    def test_decision_head_picks_up_enum_and_boolean_fields(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("decision_model", manifest)
        fields = decision_fields(manifest["output_schema"])
        self.assertEqual(
            list(fields),
            [
                "modality_route",
                "priority",
                "action",
                "needs_ocr",
                "contains_pii",
                "matches_query",
            ],
        )


if __name__ == "__main__":
    unittest.main()
