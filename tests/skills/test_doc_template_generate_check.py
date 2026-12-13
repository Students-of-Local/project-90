import importlib.util
import json
import re
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "doc-template-generate" / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "doc_template_generate_" + name, SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("render")
check = _load("check")
check_grade = check.check_grade
check_runtime = check.check_runtime

BRIEF = (
    "Document type: release note\n"
    "Title: Release 4.8.0 - faster invoice exports\n"
    "Date: 2026-11-12\n"
    "Owner: Billing Platform\n"
    "Status: final\n"
    "Summary fact: Invoice exports now finish in under 10 seconds for accounts with as many as 50,000 invoices.\n"
    "Facts:\n"
    "- CSV export button added to the invoice list page\n"
    "- Export jobs retried twice before failing\n"
    "- Download links expire after 7 days\n"
    "Action items:\n"
    "- Priya Raman | Publish export limits to the help center | 2026-11-19\n"
    "- Marco Silva | Add a regression test for retries | 2026-11-26"
)

CARD = {
    "doc_type": "release_note",
    "title": "Release 4.8.0 - faster invoice exports",
    "date": "2026-11-12",
    "owner": "Billing Platform",
    "summary": "Invoice exports now finish in under 10 seconds for accounts with as many as 50,000 invoices.",
    "bullets": [
        "CSV export button added to the invoice list page",
        "Export jobs retried twice before failing",
        "Download links expire after 7 days",
    ],
    "action_items": [
        {
            "owner": "Priya Raman",
            "task": "Publish export limits to the help center",
            "due": "2026-11-19",
        },
        {
            "owner": "Marco Silva",
            "task": "Add a regression test for retries",
            "due": "2026-11-26",
        },
    ],
    "status": "final",
}

STOP = {
    "this",
    "that",
    "these",
    "those",
    "with",
    "from",
    "have",
    "has",
    "had",
    "will",
    "were",
    "was",
    "are",
    "and",
    "the",
    "for",
    "into",
    "over",
    "under",
    "until",
    "after",
    "before",
    "when",
    "they",
    "their",
    "them",
    "there",
    "then",
    "than",
    "also",
    "both",
    "each",
    "only",
    "more",
    "most",
    "must",
    "shall",
    "should",
    "could",
    "would",
    "about",
    "above",
    "below",
    "across",
    "again",
    "once",
    "every",
    "some",
    "such",
    "very",
    "just",
    "been",
    "being",
    "does",
    "done",
    "its",
    "our",
    "out",
    "off",
    "per",
    "via",
    "all",
    "any",
    "tells",
    "tell",
    "took",
    "made",
    "make",
    "like",
    "keep",
    "kept",
    "here",
    "what",
    "which",
    "while",
    "where",
    "within",
    "without",
}


def keys(text, limit=4):
    """Distinctive match keys: up to two numbers first, then content-word prefixes."""
    toks = re.findall(r"[a-z0-9]+", text.casefold())
    out = ["kw:" + t for t in toks if t.isdigit() and len(t) >= 2][:2]
    for tok in toks:
        if len(tok) < 4 or tok in STOP or tok.isdigit():
            continue
        key = "kw:" + tok[:5]
        if key not in out:
            out.append(key)
        if len(out) == limit:
            break
    return out


def expected_from(card):
    return {
        "doc_type": card["doc_type"],
        "title": card["title"],
        "date": card["date"],
        "owner": card["owner"],
        "status": card["status"],
        "summary_keywords": keys(card["summary"], limit=5),
        "bullets": [keys(b) for b in card["bullets"]],
        "action_items": [
            {
                "owner": item["owner"],
                "due": item["due"],
                "task_keywords": keys(item["task"]),
            }
            for item in card["action_items"]
        ],
    }


def make_case(card=None, brief=BRIEF):
    card = json.loads(json.dumps(card or CARD))
    return {"input": brief, "expected": expected_from(card)}


def render(card):
    parsed, fixes = RENDER.validate_card(json.dumps(card))
    if parsed is None:
        raise AssertionError("renderer rejected a valid card: " + " | ".join(fixes))
    return RENDER.render_document(parsed)


SIX_TYPES = {
    "release_note": "release note",
    "incident_report": "incident report",
    "exec_memo": "executive memo",
    "sop": "standard operating procedure",
    "meeting_minutes": "meeting minutes",
    "vendor_notice": "vendor notice",
}


def type_card(doc_type):
    return {
        "doc_type": doc_type,
        "title": "Quarterly equipment review",
        "date": "2026-10-14",
        "owner": "Facilities",
        "summary": "The review found two failed pumps and one loose valve in the east plant room.",
        "bullets": [
            "Pump seven failed its pressure test",
            "Valve twelve leaks at the flange",
            "The spare parts cabinet is fully stocked",
        ],
        "action_items": [
            {"owner": "Iris Kane", "task": "Replace pump seven", "due": "2026-10-21"},
            {
                "owner": "Ned Cole",
                "task": "Tighten valve twelve flange",
                "due": "2026-10-19",
            },
        ],
        "status": "review",
    }


class TestDocTemplateGenerateCheck(unittest.TestCase):
    def test_valid_card_passes_both_layers(self):
        out = render(CARD)
        self.assertEqual(check_runtime(BRIEF, out), [])
        self.assertEqual(check_grade(make_case(), out), [])

    def test_all_six_doc_types_pass(self):
        for doc_type, phrase in SIX_TYPES.items():
            card = type_card(doc_type)
            brief = (
                f"Document type: {phrase}\n"
                f"Title: {card['title']}\nDate: {card['date']}\nOwner: {card['owner']}\n"
                f"Status: {card['status']}\nSummary fact: {card['summary']}\nFacts:\n"
                + "\n".join("- " + b for b in card["bullets"])
                + "\nAction items:\n"
                + "\n".join(
                    f"- {a['owner']} | {a['task']} | {a['due']}"
                    for a in card["action_items"]
                )
            )
            out = render(card)
            self.assertEqual(check_runtime(brief, out), [], doc_type)
            self.assertEqual(
                check_grade({"input": brief, "expected": expected_from(card)}, out),
                [],
                doc_type,
            )

    def test_sop_renders_numbered_steps(self):
        out = render(type_card("sop"))
        self.assertIn(
            "\n1. Pump seven failed its pressure test\n2. Valve twelve leaks", out
        )

    def test_status_synonym_is_normalized(self):
        card = json.loads(json.dumps(CARD))
        card["status"] = "Approved"
        out = render(card)
        self.assertIn("- **Status:** Final", out)
        self.assertEqual(check_grade(make_case(), out), [])

    # --- Layer 1 negatives: the rendered artifact is structurally broken ---

    def test_markdown_fence_fails(self):
        out = "```json\n" + render(CARD) + "```\n"
        self.assertTrue(check_runtime(BRIEF, out))

    def test_wrong_section_heading_fails(self):
        out = render(CARD).replace("## What Changed", "## Impact")
        self.assertTrue(check_runtime(BRIEF, out))
        self.assertTrue(check_grade(make_case(), out))

    def test_tampered_table_header_fails(self):
        out = render(CARD).replace(
            "| # | Owner | Task | Due |", "| Id | Owner | Task | Due |"
        )
        self.assertTrue(check_runtime(BRIEF, out))

    def test_numbered_bullets_on_release_note_fail(self):
        out = render(CARD).replace("- CSV export", "1. CSV export")
        self.assertTrue(check_runtime(BRIEF, out))

    def test_dash_bullets_on_sop_fail(self):
        out = render(type_card("sop")).replace("1. Pump seven", "- Pump seven")
        self.assertTrue(check_runtime("", out))

    def test_missing_metadata_line_fails(self):
        out = render(CARD).replace("- **Owner:** Billing Platform\n", "")
        self.assertTrue(check_runtime(BRIEF, out))

    def test_extra_block_fails(self):
        out = render(CARD).replace(
            "## Action Items", "## Notes\n\nno notes\n\n## Action Items"
        )
        self.assertTrue(check_runtime(BRIEF, out))

    def test_too_few_action_rows_fail(self):
        out = render(CARD).replace(
            "| 2 | Marco Silva | Add a regression test for retries | 2026-11-26 |\n", ""
        )
        self.assertTrue(check_runtime(BRIEF, out))

    def test_duplicate_bullets_fail(self):
        out = render(CARD).replace(
            "- Export jobs retried twice before failing",
            "- CSV export button added to the invoice list page",
        )
        self.assertTrue(check_runtime(BRIEF, out))

    def test_trailing_whitespace_fails(self):
        out = render(CARD).replace("## Summary", "## Summary ")
        self.assertTrue(check_runtime(BRIEF, out))

    def test_wrong_document_label_fails(self):
        out = render(CARD).replace(
            "**Document:** Release Note", "**Document:** Change Log"
        )
        self.assertTrue(check_runtime(BRIEF, out))

    # --- Layer 2 negatives: the artifact is well formed but semantically wrong ---

    def test_wrong_due_date_fails_grade(self):
        card = json.loads(json.dumps(CARD))
        card["action_items"][1]["due"] = "2026-12-26"
        out = render(card)
        self.assertEqual(check_runtime(BRIEF, out), [])
        self.assertTrue(check_grade(make_case(), out))

    def test_wrong_action_owner_fails_grade(self):
        card = json.loads(json.dumps(CARD))
        card["action_items"][0]["owner"] = "Priya Ramanathan"
        out = render(card)
        self.assertTrue(check_grade(make_case(), out))

    def test_wrong_status_fails_grade(self):
        card = json.loads(json.dumps(CARD))
        card["status"] = "draft"
        out = render(card)
        self.assertTrue(check_grade(make_case(), out))

    def test_swapped_bullet_order_fails_grade(self):
        card = json.loads(json.dumps(CARD))
        card["bullets"][0], card["bullets"][1] = card["bullets"][1], card["bullets"][0]
        out = render(card)
        self.assertTrue(check_grade(make_case(), out))

    def test_invented_summary_fact_fails_grade(self):
        card = json.loads(json.dumps(CARD))
        card["summary"] = "Invoice exports now finish quickly for most accounts."
        out = render(card)
        self.assertTrue(check_grade(make_case(), out))

    def test_cross_case_answer_fails_grade(self):
        other = type_card("incident_report")
        self.assertTrue(check_grade(make_case(), render(other)))

    # --- Card validation negatives ---

    def test_extra_key_is_rejected(self):
        card = json.loads(json.dumps(CARD))
        card["priority"] = "high"
        parsed, fixes = RENDER.validate_card(json.dumps(card))
        self.assertIsNone(parsed)
        self.assertTrue(fixes)

    def test_missing_key_is_rejected(self):
        card = json.loads(json.dumps(CARD))
        del card["owner"]
        parsed, fixes = RENDER.validate_card(json.dumps(card))
        self.assertIsNone(parsed)
        self.assertTrue(fixes)

    def test_prose_around_json_is_rejected(self):
        parsed, fixes = RENDER.validate_card("Here is the card: " + json.dumps(CARD))
        self.assertIsNone(parsed)
        self.assertTrue(fixes)

    def test_invalid_enum_is_rejected(self):
        card = json.loads(json.dumps(CARD))
        card["doc_type"] = "press_release"
        parsed, fixes = RENDER.validate_card(json.dumps(card))
        self.assertIsNone(parsed)
        self.assertTrue(fixes)

    def test_two_action_items_are_required(self):
        card = json.loads(json.dumps(CARD))
        card["action_items"] = card["action_items"][:1]
        parsed, fixes = RENDER.validate_card(json.dumps(card))
        self.assertIsNone(parsed)
        self.assertTrue(fixes)


if __name__ == "__main__":
    unittest.main()
