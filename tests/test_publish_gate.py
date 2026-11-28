"""Behavior and security-invariant tests for the Project 90 publish gate."""
from __future__ import annotations

import copy
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "publish_gate"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "publish-gate.yml"

sys.path.insert(0, str(ROOT / "src"))

from p90 import cli  # noqa: E402
from p90.publish_gate import (  # noqa: E402
    APPROVAL_CHECK_NAME,
    STAGE1_CHECK_NAME,
    STAGE2_CHECK_NAME,
    approval_status,
    auto_merge_action,
    classify,
    merge_eligibility,
)


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _extract_run_blocks(workflow_text: str) -> list[str]:
    """Extract all `run:` step script bodies from a GitHub Actions YAML file using stdlib only."""
    lines = workflow_text.splitlines()
    blocks: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", line)
        if not m:
            i += 1
            continue
        base_indent = len(m.group(1))
        rest = m.group(2).strip()
        if rest and not rest.startswith(("|", ">")):
            blocks.append(rest)
            i += 1
            continue
        block_lines: list[str] = []
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if not nxt.strip():
                block_lines.append("")
                i += 1
                continue
            nxt_indent = len(nxt) - len(nxt.lstrip(" "))
            if nxt_indent <= base_indent:
                break
            block_lines.append(nxt)
            i += 1
        blocks.append("\n".join(block_lines))
    return blocks


class TestPublishGate(unittest.TestCase):
    def test_a_baney75_same_repo_pr_with_stage1_and_stage2_green_auto_merges(self) -> None:
        event = _load_fixture("trusted_baney75_opened.json")
        checks = {
            STAGE1_CHECK_NAME: "success",
            STAGE2_CHECK_NAME: "success",
        }

        cls = classify(event)
        self.assertEqual(cls.trust, "trusted")
        self.assertFalse(cls.untrusted_sender_push)

        approval = approval_status(event, reviews=[])
        self.assertTrue(approval.passed)
        self.assertEqual(approval.trust, "trusted")

        action = auto_merge_action(event, checks)
        self.assertEqual(action.action, "enable")

        elig = merge_eligibility(event, checks, reviews=[])
        self.assertTrue(elig.eligible)
        self.assertTrue(elig.auto_merge_enabled)
        self.assertTrue(elig.all_required_checks_green)
        self.assertTrue(elig.check_results[STAGE1_CHECK_NAME])
        self.assertTrue(elig.check_results[STAGE2_CHECK_NAME])
        self.assertTrue(elig.check_results[APPROVAL_CHECK_NAME])

        # Case-insensitive exact login match for baney75
        upper_event = copy.deepcopy(event)
        upper_event["pull_request"]["user"]["login"] = "Baney75"
        upper_event["sender"]["login"] = "BANEY75"
        self.assertEqual(classify(upper_event).trust, "trusted")

    def test_b1_baney75_same_repo_pr_with_failing_stage1_security_scan_does_not_merge(self) -> None:
        event = _load_fixture("trusted_baney75_opened.json")
        checks = {
            STAGE1_CHECK_NAME: "failure",
            STAGE2_CHECK_NAME: "skipped",
        }

        self.assertEqual(classify(event).trust, "trusted")
        self.assertTrue(approval_status(event, reviews=[]).passed)

        elig = merge_eligibility(event, checks, reviews=[])
        self.assertFalse(elig.eligible)
        self.assertFalse(elig.manual_merge_ready)
        self.assertFalse(elig.all_required_checks_green)
        self.assertFalse(elig.check_results[STAGE1_CHECK_NAME])

    def test_b2_baney75_same_repo_pr_with_failing_stage2_certification_does_not_merge(self) -> None:
        event = _load_fixture("trusted_baney75_opened.json")
        checks = {
            STAGE1_CHECK_NAME: "success",
            STAGE2_CHECK_NAME: "failure",
        }

        self.assertEqual(classify(event).trust, "trusted")
        self.assertTrue(approval_status(event, reviews=[]).passed)

        elig = merge_eligibility(event, checks, reviews=[])
        self.assertFalse(elig.eligible)
        self.assertFalse(elig.manual_merge_ready)
        self.assertFalse(elig.all_required_checks_green)
        self.assertTrue(elig.check_results[STAGE1_CHECK_NAME])
        self.assertFalse(elig.check_results[STAGE2_CHECK_NAME])

    def test_c_non_baney75_same_repo_pr_is_gated_and_never_auto_merges(self) -> None:
        event = _load_fixture("gated_gildrb_opened.json")
        head_sha = event["pull_request"]["head"]["sha"]
        checks = {
            STAGE1_CHECK_NAME: "success",
            STAGE2_CHECK_NAME: "success",
        }

        # Before Donovan approves: gated, no auto-merge, needs-donovan-approval red
        cls = classify(event)
        self.assertEqual(cls.trust, "gated")
        self.assertNotEqual(auto_merge_action(event, checks).action, "enable")
        self.assertEqual(auto_merge_action(event, checks).action, "none")

        before = approval_status(event, reviews=[])
        self.assertFalse(before.passed)
        elig_before = merge_eligibility(event, checks, reviews=[])
        self.assertFalse(elig_before.eligible)
        self.assertFalse(elig_before.manual_merge_ready)

        # After Donovan approves the current head: check turns green, manual merge only
        reviews = [
            {
                "id": 101,
                "user": {"login": "baney75"},
                "state": "APPROVED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T10:00:00Z",
            }
        ]
        after = approval_status(event, reviews=reviews)
        self.assertTrue(after.passed)
        self.assertEqual(after.trust, "gated")
        self.assertNotEqual(auto_merge_action(event, checks).action, "enable")

        elig_after = merge_eligibility(event, checks, reviews=reviews)
        self.assertFalse(elig_after.eligible)
        self.assertFalse(elig_after.auto_merge_enabled)
        self.assertTrue(elig_after.all_required_checks_green)
        self.assertTrue(elig_after.manual_merge_ready)

        # Bots such as dependabot[bot] are also gated
        bot_event = copy.deepcopy(event)
        bot_event["pull_request"]["user"]["login"] = "dependabot[bot]"
        bot_event["sender"]["login"] = "dependabot[bot]"
        self.assertEqual(classify(bot_event).trust, "gated")
        self.assertNotEqual(auto_merge_action(bot_event, checks).action, "enable")

    def test_d_fork_pr_spoofed_commits_and_lookalike_logins_are_gated(self) -> None:
        checks = {
            STAGE1_CHECK_NAME: "success",
            STAGE2_CHECK_NAME: "success",
        }
        for fixture_name in (
            "fork_spoofed_commit_author.json",
            "fork_lookalike_baney75x.json",
            "fork_lookalike_baney_dash_75.json",
        ):
            with self.subTest(fixture=fixture_name):
                event = _load_fixture(fixture_name)
                cls = classify(event)
                self.assertEqual(cls.trust, "gated")
                self.assertNotEqual(auto_merge_action(event, checks).action, "enable")
                self.assertFalse(approval_status(event, reviews=[]).passed)
                self.assertFalse(merge_eligibility(event, checks, reviews=[]).eligible)

        # Even a fork PR whose PR author login is baney75 must remain GATED
        baney_fork = _load_fixture("trusted_baney75_opened.json")
        baney_fork["pull_request"]["head"]["repo"] = {
            "full_name": "baney75/project-90",
            "fork": True,
        }
        self.assertEqual(classify(baney_fork).trust, "gated")
        self.assertNotEqual(auto_merge_action(baney_fork, checks).action, "enable")

    def test_e_trusted_pr_loses_trust_and_disables_auto_merge_when_gildrb_pushes(self) -> None:
        event = _load_fixture("trusted_pr_gildrb_synchronize.json")
        checks = {
            STAGE1_CHECK_NAME: "success",
            STAGE2_CHECK_NAME: "success",
        }

        cls = classify(event)
        self.assertEqual(cls.trust, "gated")
        self.assertTrue(cls.untrusted_sender_push)

        am = auto_merge_action(event, checks)
        self.assertEqual(am.action, "disable")
        self.assertFalse(approval_status(event, reviews=[]).passed)
        self.assertFalse(merge_eligibility(event, checks, reviews=[]).eligible)

        # Even if auto_merge was omitted/null in the event payload, untrusted push disables it
        no_am_field = copy.deepcopy(event)
        no_am_field["pull_request"]["auto_merge"] = None
        self.assertEqual(auto_merge_action(no_am_field, checks).action, "disable")

    def test_f_stale_approval_non_baney75_approval_and_revocation(self) -> None:
        event = _load_fixture("gated_gildrb_opened.json")
        head_sha = event["pull_request"]["head"]["sha"]
        old_sha = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

        # Stale approval from baney75 on an older commit does not count
        stale_reviews = [
            {
                "id": 1,
                "user": {"login": "baney75"},
                "state": "APPROVED",
                "commit_id": old_sha,
                "submitted_at": "2026-11-28T09:00:00Z",
            }
        ]
        stale_res = approval_status(event, reviews=stale_reviews)
        self.assertFalse(stale_res.passed)
        self.assertIn("stale", stale_res.reason.lower())

        # Approval from non-baney75 (including collaborator or lookalike) never counts
        other_reviews = [
            {
                "id": 2,
                "user": {"login": "gildrb"},
                "state": "APPROVED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:10:00Z",
            },
            {
                "id": 3,
                "user": {"login": "baney75x"},
                "state": "APPROVED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:11:00Z",
            },
        ]
        self.assertFalse(approval_status(event, reviews=other_reviews).passed)

        # baney75 CHANGES_REQUESTED after APPROVED revokes approval
        revoked_changes = [
            {
                "id": 10,
                "user": {"login": "baney75"},
                "state": "APPROVED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:20:00Z",
            },
            {
                "id": 11,
                "user": {"login": "baney75"},
                "state": "CHANGES_REQUESTED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:25:00Z",
            },
        ]
        revoked_res = approval_status(event, reviews=revoked_changes)
        self.assertFalse(revoked_res.passed)
        self.assertEqual(revoked_res.latest_review_state, "CHANGES_REQUESTED")

        # baney75 DISMISSED revokes approval
        dismissed_reviews = [
            {
                "id": 12,
                "user": {"login": "baney75"},
                "state": "DISMISSED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:30:00Z",
            }
        ]
        self.assertFalse(approval_status(event, reviews=dismissed_reviews).passed)

        # Follow-up COMMENTED review from baney75 does not erase current-head APPROVED
        commented_after = [
            {
                "id": 20,
                "user": {"login": "baney75"},
                "state": "APPROVED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:40:00Z",
            },
            {
                "id": 21,
                "user": {"login": "baney75"},
                "state": "COMMENTED",
                "commit_id": head_sha,
                "submitted_at": "2026-11-28T09:41:00Z",
            },
        ]
        self.assertTrue(approval_status(event, reviews=commented_after).passed)

    def test_g_missing_and_malformed_event_fields_default_to_gated(self) -> None:
        checks = {
            STAGE1_CHECK_NAME: "success",
            STAGE2_CHECK_NAME: "success",
        }
        malformed_cases: list[object] = [
            _load_fixture("malformed_missing_fields.json"),
            {},
            None,
            ["not", "an", "object"],
            {"action": "opened"},
            {"action": "unknown_action", "repository": {"full_name": "Students-of-Local/project-90"}},
        ]

        # Deleted fork repo (head.repo == None)
        deleted_fork = _load_fixture("trusted_baney75_opened.json")
        deleted_fork["pull_request"]["head"]["repo"] = None
        malformed_cases.append(deleted_fork)

        # Non-boolean head.repo.fork
        str_fork = _load_fixture("trusted_baney75_opened.json")
        str_fork["pull_request"]["head"]["repo"]["fork"] = "false"
        malformed_cases.append(str_fork)

        # Missing sender on code-push synchronize event
        missing_sender = _load_fixture("trusted_baney75_opened.json")
        missing_sender["action"] = "synchronize"
        del missing_sender["sender"]
        malformed_cases.append(missing_sender)

        for idx, payload in enumerate(malformed_cases):
            with self.subTest(case=idx):
                cls = classify(payload)
                self.assertEqual(cls.trust, "gated")
                self.assertFalse(approval_status(payload, reviews=[]).passed)
                self.assertNotEqual(auto_merge_action(payload, checks).action, "enable")
                self.assertFalse(merge_eligibility(payload, checks, reviews=[]).eligible)

        # CLI fails closed on invalid JSON files
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{not-valid-json", encoding="utf-8")
            gh_out = Path(tmp) / "github_output.txt"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(
                    [
                        "publish-gate",
                        "classify",
                        "--event",
                        str(bad_json),
                        "--github-output",
                        str(gh_out),
                        "--json",
                    ]
                )
            self.assertEqual(rc, 2)
            out_text = gh_out.read_text(encoding="utf-8")
            self.assertIn("trust=gated", out_text)
            self.assertIn("auto_merge_action=none", out_text)

    def test_h_workflow_security_invariants_and_no_key_allowlist(self) -> None:
        self.assertTrue(WORKFLOW_PATH.is_file(), f"Missing workflow {WORKFLOW_PATH}")
        text = WORKFLOW_PATH.read_text(encoding="utf-8")

        # Must trigger on pull_request_target and pull_request_review
        self.assertRegex(text, r"(?m)^\s*pull_request_target:\s*$")
        self.assertRegex(text, r"(?m)^\s*pull_request_review:\s*$")

        # Must NEVER reference PR head or check out a PR head ref
        self.assertNotIn("github.event.pull_request.head", text)
        self.assertNotRegex(
            text,
            r"uses:\s*actions/checkout@[^\n]+\n(?:\s+with:\s*\n\s+ref:)",
            "publish-gate.yml must use default base-branch checkout with no PR head ref",
        )

        # Must NEVER interpolate untrusted github.event.* expressions inside any `run:` block
        run_blocks = _extract_run_blocks(text)
        self.assertGreater(len(run_blocks), 0)
        for block in run_blocks:
            self.assertNotIn("${{ github.event.", block)
            self.assertNotIn("github.event.pull_request.title", block)
            self.assertNotIn("github.event.pull_request.body", block)
            self.assertNotIn("github.event.pull_request.head.ref", block)

        # Must define the required job named exactly needs-donovan-approval with fail-closed guard
        self.assertRegex(text, r"(?m)^  needs-donovan-approval:\s*$")
        self.assertRegex(text, r"(?m)^    name:\s*needs-donovan-approval\s*$")
        self.assertIn("if: always()", text)

        # Must NOT create any signing-key allowlist file anywhere in the repository
        disallowed_patterns = (
            "*allowlist*",
            "*allowed_signers*",
            "*allowed-signers*",
            "*trusted-keys*",
            "*trusted_keys*",
            "*signing-keys*",
            "*signing_keys*",
        )
        found_allowlists: list[str] = []
        for pattern in disallowed_patterns:
            for match in ROOT.rglob(pattern):
                if ".git" in match.parts:
                    continue
                found_allowlists.append(str(match.relative_to(ROOT)))
        self.assertEqual(found_allowlists, [], f"Unexpected key allowlist file(s): {found_allowlists}")

    def test_cli_publish_gate_subcommands_end_to_end(self) -> None:
        trusted_fixture = FIXTURES / "trusted_baney75_opened.json"
        gated_fixture = FIXTURES / "gated_gildrb_opened.json"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            gh_out = tmp_path / "gh_out.txt"
            reviews_path = tmp_path / "reviews.json"
            checks_path = tmp_path / "checks.json"
            reviews_path.write_text("[]\n", encoding="utf-8")
            checks_path.write_text(
                json.dumps({STAGE1_CHECK_NAME: "success", STAGE2_CHECK_NAME: "success"}),
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(
                    [
                        "publish-gate",
                        "classify",
                        "--event",
                        str(trusted_fixture),
                        "--repo",
                        "Students-of-Local/project-90",
                        "--github-output",
                        str(gh_out),
                        "--json",
                    ]
                )
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertEqual(parsed["classification"]["trust"], "trusted")
            self.assertEqual(parsed["auto_merge"]["action"], "enable")
            out_lines = gh_out.read_text(encoding="utf-8")
            self.assertIn("trust=trusted\n", out_lines)
            self.assertIn("auto_merge_action=enable\n", out_lines)

            # Gated PR approval returns exit code 1 when unapproved
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli.main(
                    [
                        "publish-gate",
                        "approval",
                        "--event",
                        str(gated_fixture),
                        "--reviews",
                        str(reviews_path),
                        "--json",
                    ]
                )
            self.assertEqual(rc2, 1)
            self.assertFalse(json.loads(buf2.getvalue())["passed"])

            # Trusted PR eligibility returns exit code 0 when Stage 1 + Stage 2 are green
            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                rc3 = cli.main(
                    [
                        "publish-gate",
                        "eligibility",
                        "--event",
                        str(trusted_fixture),
                        "--checks",
                        str(checks_path),
                        "--reviews",
                        str(reviews_path),
                        "--json",
                    ]
                )
            self.assertEqual(rc3, 0)
            self.assertTrue(json.loads(buf3.getvalue())["eligible"])


if __name__ == "__main__":
    unittest.main()
