"""Thorough unit tests for the meeting-actions Project 90 Wave 1 skill.

Covers:
- manifest, SKILL.md bounds (<= 120 lines, zero triple backticks), and strict security scan
- scripts/render.py relative date resolution, owner canonicalization, priority/blocker cleanup,
  deduplication, deterministic sorting, and error diagnostics
- scripts/check.py runtime (valid + >= 8 realistic failure modes)
- scripts/check.py grade (golden dev.jsonl >= 25 & heldout.jsonl >= 20 via render.py, plus negative modes)
- strict disjointness across SKILL.md, dev.jsonl, and heldout.jsonl
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_DIR = ROOT / "skills" / "meeting-actions"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"


def _synthesize_raw_from_expected(case: dict, *, reverse_order: bool = False) -> str:
    """Build a valid raw JSON candidate from case['expected'] without reading external files."""
    items = []
    for exp in case["expected"]["actions"]:
        act_tokens = [kw.split("|")[0] for kw in exp["action_keywords"]]
        action_text = f"complete {' '.join(act_tokens)}"
        if exp.get("blocker_keywords"):
            blk_tokens = [kw.split("|")[0] for kw in exp["blocker_keywords"]]
            blocker_text = f"waiting on {' '.join(blk_tokens)}"
        else:
            blocker_text = None
        items.append(
            {
                "owner": exp["owner"],
                "action": action_text,
                "due_date": exp["due_date"],
                "priority": exp["priority"],
                "blocker": blocker_text,
            }
        )
    if reverse_order and len(items) > 1:
        items = list(reversed(items))
    return json.dumps({"actions": items}, ensure_ascii=False)


class TestMeetingActionsSkillSpec(unittest.TestCase):
    def test_manifest_skill_md_and_security_scan(self) -> None:
        errors = validate_skill("meeting-actions", ROOT)
        self.assertEqual(errors, [], f"Skill validation errors: {errors}")

        spec = load_skill("meeting-actions", ROOT)
        self.assertEqual(spec.manifest["id"], "meeting-actions")
        self.assertEqual(spec.manifest["domain"], "comms-ops")
        self.assertEqual(spec.manifest["fulfills"], ["meeting-actions"])
        self.assertLessEqual(spec.manifest["max_params_b"], 3.0)
        self.assertEqual(spec.manifest["renderer"], "scripts/render.py")
        self.assertEqual(spec.manifest["checker"], "scripts/check.py")

        skill_text = spec.skill_md_path.read_text(encoding="utf-8")
        lines = skill_text.splitlines()
        self.assertLessEqual(len(lines), 120, f"SKILL.md too long: {len(lines)} lines")
        self.assertNotIn("```", skill_text, "SKILL.md must contain zero triple backticks")

        rep = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(rep.passed, f"Strict security scan failed: {rep.findings}")
        self.assertEqual(rep.findings, [])

    def test_dev_heldout_and_skill_disjointness(self) -> None:
        dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        held = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        self.assertGreaterEqual(len(dev), 25)
        self.assertGreaterEqual(len(held), 20)

        dev_ids = {c["id"] for c in dev}
        held_ids = {c["id"] for c in held}
        self.assertEqual(dev_ids & held_ids, set())

        # Extract person names from SKILL.md Examples, dev, and heldout
        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        examples_part = skill_text.split("## Examples", 1)[1]
        person_line_re = re.compile(r"^(?:Attendees|Participants)\s*:\s*(.+)$", re.I | re.M)
        speaker_re = re.compile(r"^(?:\[\d{2}:\d{2}\]\s*)?([A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+)?)\s*:", re.M)
        ignore_labels = {"Meeting Date", "Channel", "Attendees", "Participants", "Example 1 Input", "Example 2 Input"}

        def extract_name_tokens(texts: list[str]) -> tuple[set[str], set[str]]:
            full_names: set[str] = set()
            tokens: set[str] = set()
            for t in texts:
                for m in person_line_re.finditer(t):
                    for part in m.group(1).split(","):
                        name = part.strip()
                        if name:
                            full_names.add(name.lower())
                            for tok in name.split():
                                tokens.add(tok.lower())
                for m in speaker_re.finditer(t):
                    cand = m.group(1).strip()
                    if cand in ignore_labels:
                        continue
                    full_names.add(cand.lower())
                    for tok in cand.split():
                        tokens.add(tok.lower())
            return full_names, tokens

        s_full, s_tok = extract_name_tokens([examples_part])
        d_full, d_tok = extract_name_tokens([c["input"] for c in dev])
        h_full, h_tok = extract_name_tokens([c["input"] for c in held])

        self.assertEqual(s_full & d_full, set(), f"SKILL vs dev shared names: {s_full & d_full}")
        self.assertEqual(s_full & h_full, set(), f"SKILL vs heldout shared names: {s_full & h_full}")
        self.assertEqual(d_full & h_full, set(), f"dev vs heldout shared names: {d_full & h_full}")
        self.assertEqual(s_tok & d_tok, set(), f"SKILL vs dev shared name tokens: {s_tok & d_tok}")
        self.assertEqual(s_tok & h_tok, set(), f"SKILL vs heldout shared name tokens: {s_tok & h_tok}")
        self.assertEqual(d_tok & h_tok, set(), f"dev vs heldout shared name tokens: {d_tok & h_tok}")


class TestMeetingActionsRenderer(unittest.TestCase):
    def test_relative_dates_and_calendar_edge_cases(self) -> None:
        cases = [
            # (meeting_date_line, raw_due, expected_iso)
            ("Meeting Date: 2026-05-04 (Monday)", "today", "2026-05-04"),
            ("Meeting Date: 2026-05-04 (Monday)", "by EOD", "2026-05-04"),
            ("Meeting Date: 2026-05-04 (Monday)", "COB", "2026-05-04"),
            ("Meeting Date: 2026-05-04 (Monday)", "tonight", "2026-05-04"),
            ("Meeting Date: 2026-05-04 (Monday)", "tomorrow", "2026-05-05"),
            ("Meeting Date: 2026-05-04 (Monday)", "tomorrow morning", "2026-05-05"),
            ("Meeting Date: 2026-05-04 (Monday)", "by EOW", "2026-05-08"),
            ("Meeting Date: 2026-09-11 (Friday)", "EOW", "2026-09-11"),
            ("Meeting Date: 2026-08-09 (Sunday)", "EOW", "2026-08-14"),
            ("Meeting Date: 2026-02-11 (Wednesday)", "end of month", "2026-02-28"),
            ("Meeting Date: 2028-02-14 (Monday)", "EOM", "2028-02-29"),
            ("Meeting Date: 2026-04-16 (Thursday)", "end of month", "2026-04-30"),
            ("Meeting Date: 2026-07-20 (Monday)", "EOM", "2026-07-31"),
            ("Meeting Date: 2026-05-04 (Monday)", "Thursday", "2026-05-07"),
            ("Meeting Date: 2026-05-04 (Monday)", "Monday", "2026-05-11"),
            ("Meeting Date: 2026-05-04 (Monday)", "next Thursday", "2026-05-14"),
            ("Meeting Date: 2026-06-10 (Wednesday)", "next Monday", "2026-06-15"),
            ("Meeting Date: 2026-06-29 (Monday)", "July 3rd", "2026-07-03"),
            ("Meeting Date: 2026-11-02 (Monday)", "Nov 18", "2026-11-18"),
            ("Meeting Date: 2026-12-16 (Wednesday)", "January 14", "2027-01-14"),
            ("Meeting Date: 2026-10-06 (Tuesday)", "2026-10-14", "2026-10-14"),
            ("Meeting Date: 2026-10-06 (Tuesday)", "TBD", None),
            ("Meeting Date: 2026-10-06 (Tuesday)", None, None),
        ]
        for header, raw_due, expected_iso in cases:
            transcript = f"{header}\nAttendees: Alice Mercer\nAlice Mercer: I will finish the task."
            raw = json.dumps(
                {
                    "actions": [
                        {
                            "owner": "alice",
                            "action": "finish the task",
                            "due_date": raw_due,
                            "priority": "medium",
                            "blocker": "none",
                        }
                    ]
                }
            )
            res = run_renderer(RENDERER, raw, {"id": "t-date", "input": transcript})
            self.assertTrue(res.passed, f"Failed for {header} / {raw_due!r}: {res.output}")
            out = json.loads(res.output)
            self.assertEqual(out["actions"][0]["due_date"], expected_iso, f"{header} / {raw_due!r}")
            self.assertEqual(out["actions"][0]["owner"], "Alice Mercer")
            self.assertIsNone(out["actions"][0]["blocker"])

    def test_canonicalizes_priorities_dedupes_and_sorts(self) -> None:
        transcript = (
            "Meeting Date: 2026-05-04 (Monday)\n"
            "Attendees: Priya Nair, Marcus Chen\n"
            "Priya: I'll patch webhook.\n"
            "Marcus: I'll export csv."
        )
        raw = json.dumps(
            {
                "actions": [
                    {"owner": "@marcus", "action": "export csv", "due_date": None, "priority": "backlog", "blocker": "N/A"},
                    {"owner": "Priya", "action": "patch webhook", "due_date": "Friday", "priority": "P1", "blocker": None},
                    {"owner": "Priya Nair", "action": "patch webhook", "due_date": "Friday", "priority": "urgent", "blocker": None},
                    {"owner": "Marcus", "action": "review logs", "due_date": "Wednesday", "priority": "normal", "blocker": None},
                ]
            }
        )
        res = run_renderer(RENDERER, raw, {"id": "t-sort", "input": transcript})
        self.assertTrue(res.passed, res.output)
        acts = json.loads(res.output)["actions"]
        self.assertEqual(len(acts), 3)
        self.assertEqual([(a["priority"], a["due_date"], a["owner"]) for a in acts], [
            ("high", "2026-05-08", "Priya Nair"),
            ("medium", "2026-05-06", "Marcus Chen"),
            ("low", None, "Marcus Chen"),
        ])

    def test_renderer_rejects_fences_prose_and_bad_dates(self) -> None:
        transcript = "Meeting Date: 2026-05-04 (Monday)\nAttendees: Priya Nair\n"
        payload = {"id": "t-bad", "input": transcript}

        bad_fence = run_renderer(RENDERER, '```json\n{"actions": []}\n```', payload)
        self.assertFalse(bad_fence.passed)
        self.assertIn("FIX:", bad_fence.output)

        bad_prose = run_renderer(RENDERER, 'Here is the JSON:\n{"actions": []}', payload)
        self.assertFalse(bad_prose.passed)
        self.assertIn("FIX:", bad_prose.output)

        bad_date = run_renderer(
            RENDERER,
            json.dumps({"actions": [{"owner": "Priya Nair", "action": "ship fix", "due_date": "next century", "priority": "high", "blocker": None}]}),
            payload,
        )
        self.assertFalse(bad_date.passed)
        self.assertIn("unrecognized `due_date`", bad_date.output)

        impossible_date = run_renderer(
            RENDERER,
            json.dumps({"actions": [{"owner": "Priya Nair", "action": "ship fix", "due_date": "2026-02-30", "priority": "high", "blocker": None}]}),
            payload,
        )
        self.assertFalse(impossible_date.passed)
        self.assertIn("not a valid calendar date", impossible_date.output)


class TestMeetingActionsChecker(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.held = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        self.dev_map = {c["id"]: c for c in self.dev}

    def test_all_dev_and_heldout_golden_pass_render_and_grade(self) -> None:
        for split_name, cases in (("dev", self.dev), ("heldout", self.held)):
            for case in cases:
                raw = _synthesize_raw_from_expected(case, reverse_order=True)
                runtime_payload = {"id": case["id"], "input": case["input"]}
                rendered = run_renderer(RENDERER, raw, runtime_payload)
                self.assertTrue(rendered.passed, f"[{split_name}] {case['id']} render failed: {rendered.output}")

                rt = run_checker(CHECKER, "runtime", runtime_payload, rendered.output)
                self.assertTrue(rt.passed, f"[{split_name}] {case['id']} runtime failed: {rt.output}")

                gr = run_checker(CHECKER, "grade", case, rendered.output)
                self.assertTrue(gr.passed, f"[{split_name}] {case['id']} grade failed: {gr.output}")

    def test_dev_real_relative_phrases_from_transcript_pass(self) -> None:
        # Exercise genuine transcript phrases (priorities, relative dates, handoffs, null dates) through render + grade
        case = self.dev_map["dev-sprint-handoff"]
        raw = json.dumps(
            {
                "actions": [
                    {"owner": "Marcus", "action": "export customer churn CSV", "due_date": "by Wednesday", "priority": "normal", "blocker": "none"},
                    {"owner": "Priya", "action": "patch the billing webhook timeout", "due_date": "EOD", "priority": "urgent", "blocker": "waiting on Stripe sandbox credentials"},
                ]
            }
        )
        rendered = run_renderer(RENDERER, raw, {"id": case["id"], "input": case["input"]})
        self.assertTrue(rendered.passed, rendered.output)
        gr = run_checker(CHECKER, "grade", case, rendered.output)
        self.assertTrue(gr.passed, gr.output)

        # Leap-year EOM case
        leap_case = self.dev_map["dev-eom-leap-feb"]
        leap_raw = json.dumps(
            {
                "actions": [
                    {"owner": "Victor", "action": "reconcile AWS reserved instance credits", "due_date": "end of month", "priority": "medium", "blocker": None},
                    {"owner": "Sofia", "action": "fix the broken SSO redirect", "due_date": "today", "priority": "P0", "blocker": None},
                ]
            }
        )
        leap_rendered = run_renderer(RENDERER, leap_raw, {"id": leap_case["id"], "input": leap_case["input"]})
        self.assertTrue(leap_rendered.passed, leap_rendered.output)
        self.assertTrue(run_checker(CHECKER, "grade", leap_case, leap_rendered.output).passed)

    def test_runtime_rejects_realistic_failure_modes(self) -> None:
        case = self.dev_map["dev-sprint-handoff"]
        payload = {"id": case["id"], "input": case["input"]}

        # 1. Markdown code fences
        r1 = run_checker(CHECKER, "runtime", payload, '```json\n{"actions": []}\n```')
        self.assertFalse(r1.passed)
        self.assertIn("markdown code fences", r1.output)

        # 2. Empty actions array
        r2 = run_checker(CHECKER, "runtime", payload, '{"actions": []}')
        self.assertFalse(r2.passed)
        self.assertIn("No action items extracted", r2.output)

        # 3. Vague owner
        r3 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps({"actions": [{"owner": "Team", "action": "patch webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": None}]}),
        )
        self.assertFalse(r3.passed)
        self.assertIn("vague", r3.output)

        # 4. Ungrounded / hallucinated owner
        r4 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps({"actions": [{"owner": "Priya Smith", "action": "patch webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": None}]}),
        )
        self.assertFalse(r4.passed)
        self.assertIn("not grounded", r4.output)

        # 5. Date before Meeting Date
        r5 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps({"actions": [{"owner": "Priya Nair", "action": "patch webhook timeout", "due_date": "2026-05-01", "priority": "high", "blocker": None}]}),
        )
        self.assertFalse(r5.passed)
        self.assertIn("earlier than Meeting Date", r5.output)

        # 6. Invalid priority
        r6 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps({"actions": [{"owner": "Priya Nair", "action": "patch webhook timeout", "due_date": "2026-05-04", "priority": "urgent", "blocker": None}]}),
        )
        self.assertFalse(r6.passed)
        self.assertIn("priority", r6.output)

        # 7. Hallucinated ungrounded blocker
        r7 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps({"actions": [{"owner": "Priya Nair", "action": "patch webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": "waiting on Mars rover approval"}]}),
        )
        self.assertFalse(r7.passed)
        self.assertIn("not grounded", r7.output)

        # 8. Unsorted actions (medium before high)
        r8 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps(
                {
                    "actions": [
                        {"owner": "Marcus Chen", "action": "export customer churn CSV", "due_date": "2026-05-06", "priority": "medium", "blocker": None},
                        {"owner": "Priya Nair", "action": "patch webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": "waiting on Stripe sandbox credentials"},
                    ]
                }
            ),
        )
        self.assertFalse(r8.passed)
        self.assertIn("sorted", r8.output)

        # 9. String "none" in blocker instead of null
        r9 = run_checker(
            CHECKER,
            "runtime",
            payload,
            json.dumps({"actions": [{"owner": "Marcus Chen", "action": "export customer churn CSV", "due_date": "2026-05-06", "priority": "medium", "blocker": "none"}]}),
        )
        self.assertFalse(r9.passed)
        self.assertIn("JSON `null`", r9.output)

    def test_grade_catches_semantic_mistakes(self) -> None:
        case = self.dev_map["dev-sprint-handoff"]

        # Wrong owner (assigned to Elena who declined instead of Marcus who accepted handoff)
        wrong_owner = json.dumps(
            {
                "actions": [
                    {"owner": "Priya Nair", "action": "patch the billing webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": "waiting on Stripe sandbox credentials"},
                    {"owner": "Elena Rostova", "action": "export the customer churn CSV", "due_date": "2026-05-06", "priority": "medium", "blocker": None},
                ]
            }
        )
        g_owner = run_checker(CHECKER, "grade", case, wrong_owner)
        self.assertFalse(g_owner.passed)
        self.assertIn("owner=", g_owner.output)

        # Wrong count (included status update / brainstorm)
        extra_item = json.dumps(
            {
                "actions": [
                    {"owner": "Priya Nair", "action": "patch the billing webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": "waiting on Stripe sandbox credentials"},
                    {"owner": "Marcus Chen", "action": "export the customer churn CSV", "due_date": "2026-05-06", "priority": "medium", "blocker": None},
                    {"owner": "Marcus Chen", "action": "close Redis cache ticket", "due_date": None, "priority": "low", "blocker": None},
                ]
            }
        )
        g_count = run_checker(CHECKER, "grade", case, extra_item)
        self.assertFalse(g_count.passed)
        self.assertIn("expected 2", g_count.output)

        # Missing required blocker
        missing_blocker = json.dumps(
            {
                "actions": [
                    {"owner": "Priya Nair", "action": "patch the billing webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": None},
                    {"owner": "Marcus Chen", "action": "export the customer churn CSV", "due_date": "2026-05-06", "priority": "medium", "blocker": None},
                ]
            }
        )
        g_blk = run_checker(CHECKER, "grade", case, missing_blocker)
        self.assertFalse(g_blk.passed)
        self.assertIn("blocker=null", g_blk.output)

        # Hallucinated blocker on task that has none
        hallucinated_blk = json.dumps(
            {
                "actions": [
                    {"owner": "Priya Nair", "action": "patch the billing webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": "waiting on Stripe sandbox credentials"},
                    {"owner": "Marcus Chen", "action": "export the customer churn CSV", "due_date": "2026-05-06", "priority": "medium", "blocker": "waiting on Stripe sandbox credentials"},
                ]
            }
        )
        g_hblk = run_checker(CHECKER, "grade", case, hallucinated_blk)
        self.assertFalse(g_hblk.passed)
        self.assertIn("expected null", g_hblk.output)

        # Wrong due_date
        wrong_date = json.dumps(
            {
                "actions": [
                    {"owner": "Priya Nair", "action": "patch the billing webhook timeout", "due_date": "2026-05-04", "priority": "high", "blocker": "waiting on Stripe sandbox credentials"},
                    {"owner": "Marcus Chen", "action": "export the customer churn CSV", "due_date": "2026-05-08", "priority": "medium", "blocker": None},
                ]
            }
        )
        g_date = run_checker(CHECKER, "grade", case, wrong_date)
        self.assertFalse(g_date.passed)
        self.assertIn("due_date=", g_date.output)


if __name__ == "__main__":
    unittest.main()
