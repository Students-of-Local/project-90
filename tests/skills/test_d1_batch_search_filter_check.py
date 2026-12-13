import importlib.util
import json
import unittest
from pathlib import Path

from p90.decision import decision_fields

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "d1-batch-search-filter"
_PATH = SKILL / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("d1_batch_search_filter_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime
derive = mod.derive

WIRE_INPUT = (
    'QUERY: "wire transfer"\n'
    "RECORD:\n"
    "kind: email\n"
    "source: mail\n"
    "subject: Approval needed for wire transfer 5521\n"
    "body: Please approve the wire transfer of 41,250 dollars before 5pm today. This is urgent.\n"
    "tags: finance, approval"
)
WIRE_EXPECTED = {
    "relevant": True,
    "route": "billing",
    "priority": "urgent",
    "needs_followup": True,
    "category": "email",
}
WIRE_CASE = {"input": WIRE_INPUT, "expected": WIRE_EXPECTED}

LOG_INPUT = (
    'QUERY: "timeout"\n'
    "RECORD:\n"
    "kind: file\n"
    "source: local disk\n"
    "filename: checkout-service.log\n"
    "description: Log excerpt with repeated timeout errors on the checkout endpoint. Production down for 12 minutes."
)
LOG_EXPECTED = {
    "relevant": True,
    "route": "support",
    "priority": "urgent",
    "needs_followup": False,
    "category": "file",
}
LOG_CASE = {"input": LOG_INPUT, "expected": LOG_EXPECTED}

IMAGE_INPUT = (
    'QUERY: "invoice"\n'
    "RECORD:\n"
    "kind: image\n"
    "source: chat upload\n"
    "filename: IMG_4470.png\n"
    "caption: Screenshot of a sprint board with six open cards for the mobile team."
)
IMAGE_EXPECTED = {
    "relevant": False,
    "route": "general",
    "priority": "normal",
    "needs_followup": False,
    "category": "image",
}
IMAGE_CASE = {"input": IMAGE_INPUT, "expected": IMAGE_EXPECTED}


def card(**overrides):
    return {**WIRE_EXPECTED, **overrides}


class TestD1BatchSearchFilterValid(unittest.TestCase):
    def test_urgent_wire_transfer_email_passes(self):
        self.assertEqual(check_runtime(WIRE_INPUT, json.dumps(WIRE_EXPECTED)), [])
        self.assertEqual(check_grade(WIRE_CASE, json.dumps(WIRE_EXPECTED)), [])

    def test_low_signal_log_file_passes(self):
        self.assertEqual(check_grade(LOG_CASE, json.dumps(LOG_EXPECTED)), [])

    def test_non_matching_image_caption_passes(self):
        self.assertEqual(check_grade(IMAGE_CASE, json.dumps(IMAGE_EXPECTED)), [])

    def test_key_order_does_not_matter(self):
        reordered = {key: WIRE_EXPECTED[key] for key in reversed(list(WIRE_EXPECTED))}
        self.assertEqual(check_grade(WIRE_CASE, json.dumps(reordered)), [])

    def test_every_dev_and_heldout_expected_card_passes(self):
        for split in ("dev", "heldout"):
            path = SKILL / "evals" / f"{split}.jsonl"
            rows = [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertGreaterEqual(len(rows), 10 if split == "dev" else 18)
            for row in rows:
                case = {"input": row["input"], "expected": row["expected"]}
                self.assertEqual(
                    check_grade(case, json.dumps(row["expected"])), [], row["id"]
                )

    def test_derive_agrees_with_every_authored_card(self):
        for split in ("dev", "heldout"):
            path = SKILL / "evals" / f"{split}.jsonl"
            rows = [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            for row in rows:
                self.assertEqual(derive(row["input"]), row["expected"], row["id"])


class TestD1BatchSearchFilterNegative(unittest.TestCase):
    def test_wrong_route_fails(self):
        out = json.dumps(card(route="support"))
        self.assertEqual(check_runtime(WIRE_INPUT, out), [])
        self.assertTrue(check_grade(WIRE_CASE, out))

    def test_unknown_enum_value_fails(self):
        self.assertTrue(check_grade(WIRE_CASE, json.dumps(card(category="video"))))

    def test_wrong_priority_fails(self):
        self.assertTrue(check_grade(WIRE_CASE, json.dumps(card(priority="normal"))))

    def test_wrong_boolean_fails(self):
        out = json.dumps(card(needs_followup=False))
        self.assertEqual(check_runtime(WIRE_INPUT, out), [])
        self.assertTrue(check_grade(WIRE_CASE, out))

    def test_flipped_relevance_fails(self):
        out = json.dumps({**IMAGE_EXPECTED, "relevant": True})
        self.assertEqual(check_runtime(IMAGE_INPUT, out), [])
        self.assertTrue(check_grade(IMAGE_CASE, out))

    def test_boolean_as_word_fails(self):
        self.assertTrue(check_grade(WIRE_CASE, json.dumps(card(relevant="yes"))))

    def test_missing_field_fails(self):
        payload = dict(WIRE_EXPECTED)
        del payload["needs_followup"]
        self.assertTrue(check_grade(WIRE_CASE, json.dumps(payload)))

    def test_extra_field_fails(self):
        self.assertTrue(
            check_grade(WIRE_CASE, json.dumps({**WIRE_EXPECTED, "confidence": 0.93}))
        )

    def test_cross_case_answer_fails(self):
        self.assertTrue(check_grade(WIRE_CASE, json.dumps(LOG_EXPECTED)))

    def test_fenced_json_fails(self):
        self.assertTrue(
            check_grade(WIRE_CASE, "```json\n" + json.dumps(WIRE_EXPECTED) + "\n```")
        )

    def test_prose_wrapped_fails(self):
        self.assertTrue(
            check_grade(WIRE_CASE, "Here is the card: " + json.dumps(WIRE_EXPECTED))
        )

    def test_empty_fails(self):
        self.assertTrue(check_grade(WIRE_CASE, ""))


class TestDecisionSchemaIntegration(unittest.TestCase):
    def test_manifest_names_d1_and_all_five_fields_are_decidable(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["decision_model"], "d1-2B")
        fields = decision_fields(manifest["output_schema"])
        self.assertEqual(
            list(fields),
            ["relevant", "route", "priority", "needs_followup", "category"],
        )
        for node in fields.values():
            self.assertTrue(node.get("enum") or node.get("type") == "boolean")


if __name__ == "__main__":
    unittest.main()
