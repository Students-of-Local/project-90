import importlib.util
import json
import unittest
from pathlib import Path

from p90.decision import decision_fields

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "email-inbox-organize"
_PATH = SKILL / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("email_inbox_organize_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime
derive = mod.derive

INVOICE_INPUT = (
    "From: Dana Mercer <dana.mercer@crestline.example>\n"
    "To: ap@northstartools.example\n"
    "Subject: Invoice INV-2291 is past due\n"
    "Date: Mon, 07 Dec 2026 08:12:00 -0800\n"
    "Message-ID: <INV-2291.7f3c@crestline.example>\n"
    "Reply-To: remit@crestline-payments.example\n"
    "\n"
    "Hi Accounts Payable,\n"
    "\n"
    "Please pay invoice INV-2291 for 4812.50 USD by 2026-12-18.\n"
    "\n"
    "Regards,\n"
    "Dana Mercer"
)
INVOICE_EXPECTED = {
    "sender": "dana.mercer@crestline.example",
    "subject": "Invoice INV-2291 is past due",
    "folder": "billing",
    "priority": "urgent",
    "is_spam": False,
    "is_newsletter": False,
    "is_actionable": True,
    "needs_reply": False,
    "has_deadline": True,
    "deadline": "2026-12-18",
    "action_item": "pay invoice INV-2291 for 4812.50 USD by 2026-12-18",
}
INVOICE_CASE = {"input": INVOICE_INPUT, "expected": INVOICE_EXPECTED}

ESCALATION_INPUT = (
    "From: Priya Okafor <priya.okafor@summitrail.example>\n"
    "To: support@northstartools.example\n"
    "Subject: Escalation: gate controller down at dock 3\n"
    "Date: Tue, 08 Dec 2026 06:40:00 -0800\n"
    "\n"
    "Our dock 3 gate controller has been down since 04:00 and trucks are queuing.\n"
    "\n"
    "Please send a field tech to dock 3 before December 11, 2026, and confirm the arrival window.\n"
    "\n"
    "Thanks,\n"
    "Priya"
)
ESCALATION_EXPECTED = {
    "sender": "priya.okafor@summitrail.example",
    "subject": "Escalation: gate controller down at dock 3",
    "folder": "customers",
    "priority": "urgent",
    "is_spam": False,
    "is_newsletter": False,
    "is_actionable": True,
    "needs_reply": True,
    "has_deadline": True,
    "deadline": "2026-12-11",
    "action_item": (
        "send a field tech to dock 3 before December 11, 2026, and confirm the arrival window"
    ),
}
ESCALATION_CASE = {"input": ESCALATION_INPUT, "expected": ESCALATION_EXPECTED}

NEWSLETTER_INPUT = (
    "From: Harborline Robotics Updates <updates@harborline.example>\n"
    "To: engineering@northstartools.example\n"
    "Subject: Harborline monthly digest: firmware 4.2 and cold-chain sensors\n"
    "Date: Wed, 09 Dec 2026 10:05:00 -0800\n"
    "List-Unsubscribe: <https://harborline.example/unsubscribe>\n"
    "\n"
    "Firmware 4.2 ships a quieter servo calibration.\n"
    "\n"
    "Unsubscribe from these updates at any time."
)
NEWSLETTER_EXPECTED = {
    "sender": "updates@harborline.example",
    "subject": "Harborline monthly digest: firmware 4.2 and cold-chain sensors",
    "folder": "newsletters",
    "priority": "low",
    "is_spam": False,
    "is_newsletter": True,
    "is_actionable": False,
    "needs_reply": False,
    "has_deadline": False,
    "deadline": "",
    "action_item": "",
}
NEWSLETTER_CASE = {"input": NEWSLETTER_INPUT, "expected": NEWSLETTER_EXPECTED}

PHISHING_INPUT = (
    "From: NORTHSTAR BILLING <billing@northstartools-support.example>\n"
    "To: ap@northstartools.example\n"
    "Subject: Final notice: verify your account to avoid suspension\n"
    "Date: Sat, 12 Dec 2026 02:14:00 -0800\n"
    "Reply-To: collect@secure-payments-desk.example\n"
    "Authentication-Results: mx.northstartools.example; spf=fail dkim=none dmarc=fail\n"
    "\n"
    "Your invoice payment failed. Verify your account within 24 hours.\n"
    "\n"
    "Please click the link below and confirm your password."
)
PHISHING_EXPECTED = {
    "sender": "billing@northstartools-support.example",
    "subject": "Final notice: verify your account to avoid suspension",
    "folder": "spam",
    "priority": "low",
    "is_spam": True,
    "is_newsletter": False,
    "is_actionable": False,
    "needs_reply": False,
    "has_deadline": False,
    "deadline": "",
    "action_item": "",
}
PHISHING_CASE = {"input": PHISHING_INPUT, "expected": PHISHING_EXPECTED}


def card(**overrides):
    return {**INVOICE_EXPECTED, **overrides}


class TestEmailInboxOrganizeValid(unittest.TestCase):
    def test_invoice_card_passes(self):
        self.assertEqual(check_runtime(INVOICE_INPUT, json.dumps(INVOICE_EXPECTED)), [])
        self.assertEqual(check_grade(INVOICE_CASE, json.dumps(INVOICE_EXPECTED)), [])

    def test_escalation_card_passes(self):
        self.assertEqual(
            check_grade(ESCALATION_CASE, json.dumps(ESCALATION_EXPECTED)), []
        )

    def test_newsletter_card_passes(self):
        self.assertEqual(
            check_grade(NEWSLETTER_CASE, json.dumps(NEWSLETTER_EXPECTED)), []
        )

    def test_phishing_card_passes(self):
        self.assertEqual(check_grade(PHISHING_CASE, json.dumps(PHISHING_EXPECTED)), [])

    def test_key_order_does_not_matter(self):
        reordered = {
            key: INVOICE_EXPECTED[key] for key in reversed(list(INVOICE_EXPECTED))
        }
        self.assertEqual(check_grade(INVOICE_CASE, json.dumps(reordered)), [])

    def test_dev_cases_grade_their_own_expected_cards(self):
        cases = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(cases), 8)
        for case in cases:
            self.assertEqual(
                check_grade(case, json.dumps(case["expected"])), [], case["id"]
            )


class TestEmailInboxOrganizeNegative(unittest.TestCase):
    def test_wrong_folder_fails(self):
        out = json.dumps(card(folder="vendors"))
        self.assertTrue(check_runtime(INVOICE_INPUT, out))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_wrong_priority_fails(self):
        out = json.dumps(card(priority="normal"))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_wrong_boolean_fails(self):
        out = json.dumps(card(needs_reply=True))
        self.assertTrue(check_runtime(INVOICE_INPUT, out))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_boolean_as_word_fails(self):
        out = json.dumps(card(is_spam="no"))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_wrong_deadline_format_fails(self):
        out = json.dumps(card(deadline="12/18/2026"))
        self.assertTrue(check_runtime(INVOICE_INPUT, out))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_date_without_deadline_word_fails(self):
        out = json.dumps(card(has_deadline=True, deadline="2027-01-04"))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_paraphrased_action_item_fails(self):
        out = json.dumps(card(action_item="Pay the Crestline invoice right away"))
        self.assertTrue(check_runtime(INVOICE_INPUT, out))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_action_item_keeps_please_fails(self):
        out = json.dumps(
            card(
                action_item="Please pay invoice INV-2291 for 4812.50 USD by 2026-12-18"
            )
        )
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_ungrounded_sender_fails(self):
        out = json.dumps(card(sender="accounts@crestline.example"))
        self.assertTrue(check_runtime(INVOICE_INPUT, out))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_sender_with_display_name_fails(self):
        out = json.dumps(card(sender="Dana Mercer <dana.mercer@crestline.example>"))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_wrong_subject_case_fails(self):
        out = json.dumps(card(subject="invoice INV-2291 is past due"))
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_missing_field_fails(self):
        payload = dict(INVOICE_EXPECTED)
        del payload["has_deadline"]
        self.assertTrue(check_grade(INVOICE_CASE, json.dumps(payload)))

    def test_extra_field_fails(self):
        out = json.dumps({**INVOICE_EXPECTED, "confidence": 0.9})
        self.assertTrue(check_grade(INVOICE_CASE, out))

    def test_cross_case_answer_fails(self):
        self.assertTrue(check_grade(INVOICE_CASE, json.dumps(NEWSLETTER_EXPECTED)))

    def test_spam_answer_on_clean_mail_fails(self):
        self.assertTrue(check_grade(INVOICE_CASE, json.dumps(PHISHING_EXPECTED)))

    def test_fenced_json_fails(self):
        self.assertTrue(
            check_grade(
                INVOICE_CASE, "```json\n" + json.dumps(INVOICE_EXPECTED) + "\n```"
            )
        )

    def test_prose_wrapped_fails(self):
        self.assertTrue(
            check_grade(
                INVOICE_CASE, "Here is the card: " + json.dumps(INVOICE_EXPECTED)
            )
        )

    def test_empty_fails(self):
        self.assertTrue(check_grade(INVOICE_CASE, ""))


class TestEmailInboxOrganizeRuntimeNoLeak(unittest.TestCase):
    def test_runtime_fix_lines_never_name_the_expected_values(self):
        wrong = card(
            sender="accounts@crestline.example",
            subject="invoice INV-2291 is past due",
            folder="vendors",
            priority="normal",
            needs_reply=True,
            deadline="12/18/2026",
            action_item="Pay the Crestline invoice right away",
        )
        for line in check_runtime(INVOICE_INPUT, json.dumps(wrong)):
            for value in INVOICE_EXPECTED.values():
                if isinstance(value, str) and value:
                    self.assertNotIn(value, line, msg=f"leaked {value!r} in: {line}")


class TestDeriveGrounding(unittest.TestCase):
    def test_sender_is_bare_lowercased_address(self):
        self.assertEqual(
            derive("From: Dana Mercer <DANA.Mercer@Crestline.Example>\n\nBody.")[
                "sender"
            ],
            "dana.mercer@crestline.example",
        )

    def test_sender_without_display_name(self):
        self.assertEqual(
            derive("From: AP@NorthstarTools.Example\n\nBody.")["sender"],
            "ap@northstartools.example",
        )

    def test_subject_is_copied_verbatim(self):
        self.assertEqual(
            derive("Subject:  Case Sensitive: Keep Me \n\nBody.")["subject"],
            "Case Sensitive: Keep Me",
        )

    def test_newsletter_unsubscribe_word_counts(self):
        result = derive(
            "From: a@b.example\nSubject: Weekly notes\n\nUnsubscribe any time.\n"
        )
        self.assertTrue(result["is_newsletter"])
        self.assertEqual(result["folder"], "newsletters")
        self.assertEqual(result["priority"], "low")

    def test_vendor_quote_routes_to_vendors(self):
        result = derive(
            "From: rep@vendor.example\nSubject: Quote QT-1\n\nPlease reply with your approval by 2027-01-02.\n"
        )
        self.assertEqual(result["folder"], "vendors")
        self.assertEqual(result["deadline"], "2027-01-02")
        self.assertTrue(result["needs_reply"])


RENDER_PATH = SKILL / "scripts" / "render.py"
_render_spec = importlib.util.spec_from_file_location(
    "email_inbox_organize_render", RENDER_PATH
)
render_mod = importlib.util.module_from_spec(_render_spec)
_render_spec.loader.exec_module(render_mod)


class TestRenderNormalizer(unittest.TestCase):
    def test_manifest_wires_the_renderer(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["renderer"], "scripts/render.py")

    def test_action_item_drops_please_and_final_period(self):
        self.assertEqual(
            render_mod.normalize_action("Please pay invoice INV-2291 by 2026-12-18."),
            "pay invoice INV-2291 by 2026-12-18",
        )

    def test_action_item_keeps_already_normalized_text(self):
        self.assertEqual(
            render_mod.normalize_action("confirm the delivery window"),
            "confirm the delivery window",
        )

    def test_written_month_becomes_iso(self):
        self.assertEqual(render_mod.normalize_date("December 19, 2026"), "2026-12-19")

    def test_day_first_month_becomes_iso(self):
        self.assertEqual(render_mod.normalize_date("3 March 2027"), "2027-03-03")

    def test_slashed_date_becomes_iso(self):
        self.assertEqual(render_mod.normalize_date("12/19/2026"), "2026-12-19")

    def test_iso_date_and_empty_string_survive(self):
        self.assertEqual(render_mod.normalize_date("2026-12-18"), "2026-12-18")
        self.assertEqual(render_mod.normalize_date(""), "")

    def test_render_card_normalizes_and_preserves_other_fields(self):
        payload = dict(INVOICE_EXPECTED)
        payload["action_item"] = (
            "Please pay invoice INV-2291 for 4812.50 USD by 2026-12-18."
        )
        payload["deadline"] = "December 18, 2026"
        rendered, fixes = render_mod.render_card(json.dumps(payload))
        self.assertEqual(fixes, [])
        self.assertEqual(check_grade(INVOICE_CASE, rendered), [])

    def test_render_card_rejects_empty_and_fenced(self):
        self.assertTrue(render_mod.render_card("")[1])
        self.assertTrue(render_mod.render_card("```json {}```")[1])

    def test_render_card_rejects_empty_object(self):
        rendered, fixes = render_mod.render_card("{}")
        self.assertIsNone(rendered)
        self.assertTrue(any(fix.startswith("FIX:") for fix in fixes))


class TestDecisionSchemaIntegration(unittest.TestCase):
    def test_decision_head_picks_up_the_enum_and_boolean_fields(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("decision_model", manifest)
        fields = decision_fields(manifest["output_schema"])
        self.assertEqual(
            list(fields),
            [
                "folder",
                "priority",
                "is_spam",
                "is_newsletter",
                "is_actionable",
                "needs_reply",
                "has_deadline",
            ],
        )

    def test_enum_fields_list_every_value(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        props = manifest["output_schema"]["properties"]
        self.assertEqual(
            props["folder"]["enum"],
            ["billing", "customers", "newsletters", "vendors", "spam", "inbox"],
        )
        self.assertEqual(props["priority"]["enum"], ["urgent", "normal", "low"])
        self.assertEqual(manifest["output_schema"]["required"], list(mod.FIELDS))


if __name__ == "__main__":
    unittest.main()
