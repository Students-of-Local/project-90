"""Tests for factory PR auto-landing (p90.factory.land) and scan finding diagnostics."""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import _scan_gate
from p90.factory.generate import GateFailed
from p90.factory.land import LandResult, cert_ok, classify_checks, land_once, list_family_prs, pick_oldest_family_pr
from tests.test_factory_queue import GIT_ENV


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env={**os.environ, **GIT_ENV}
    ).stdout.strip()


def _cert(sid: str, *, certified: bool = True, failures: object = 0) -> dict:
    return {"skill_id": sid, "certified": certified, "security_passed": True,
            "distilled_failures": failures, "distilled_total": 30}


def _pr(number: int, sid: str, sha: str, rollup: list[dict], mergeable: str = "MERGEABLE") -> dict:
    return {
        "number": number, "headRefName": f"factory/family-{sid}", "headRefOid": sha,
        "isDraft": False, "isCrossRepository": False, "mergeable": mergeable, "statusCheckRollup": rollup,
    }


OK_ROLLUP = [{"name": "check", "status": "COMPLETED", "conclusion": "SUCCESS"}]
FAIL_ROLLUP = [{"name": "check", "status": "COMPLETED", "conclusion": "FAILURE"}]


class PureHelpersTest(unittest.TestCase):
    def test_classify_checks_handles_check_runs_and_status_contexts(self) -> None:
        self.assertEqual(classify_checks([]), "pending")
        self.assertEqual(classify_checks([{"name": "Stage 1", "status": "COMPLETED", "conclusion": "SUCCESS"}]), "pending")
        self.assertEqual(classify_checks([{"name": "Stage 2", "status": "IN_PROGRESS", "conclusion": ""}]), "pending")
        self.assertEqual(classify_checks(OK_ROLLUP), "passed")
        self.assertEqual(classify_checks(FAIL_ROLLUP), "failed")
        # Sibling CheckRun failure fails closed even if `check` passed (security-blast-F1).
        self.assertEqual(
            classify_checks([
                {"name": "Stage 2", "status": "COMPLETED", "conclusion": "FAILURE"},
                {"name": "check", "status": "COMPLETED", "conclusion": "SUCCESS"},
            ]),
            "failed",
        )
        # Completed StatusContext SUCCESS alongside `check` passes (spec-standards-F2 / security-blast-F2).
        self.assertEqual(
            classify_checks([
                {"context": "pages", "state": "SUCCESS"},
                {"name": "check", "status": "COMPLETED", "conclusion": "SUCCESS"},
            ]),
            "passed",
        )
        # Failing StatusContext fails closed; pending StatusContext waits.
        self.assertEqual(
            classify_checks([{"context": "pages", "state": "FAILURE"}, *OK_ROLLUP]),
            "failed",
        )
        self.assertEqual(
            classify_checks([{"context": "pages", "state": "PENDING"}, *OK_ROLLUP]),
            "pending",
        )

    def test_list_and_pick_family_prs(self) -> None:
        prs = [
            {"number": 200, "headRefName": "factory/family-s0001", "isDraft": True, "isCrossRepository": False},
            {"number": 201, "headRefName": "factory/family-s0002", "isDraft": False, "isCrossRepository": True},
            {"number": 202, "headRefName": "fix/other", "isDraft": False, "isCrossRepository": False},
            {"number": 239, "headRefName": "factory/family-s0432", "isDraft": False, "isCrossRepository": False},
            {"number": 238, "headRefName": "factory/family-s1436", "isDraft": False, "isCrossRepository": False},
        ]
        self.assertEqual([n["number"] for n, _ in list_family_prs(prs)], [238, 239])
        pr, sid = pick_oldest_family_pr(prs)
        self.assertEqual((pr["number"], sid), (238, "s1436"))

    def test_cert_ok_rejects_boolean_and_non_dict_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root / "results" / "s0116" / "p90-cert.json"
            p.parent.mkdir(parents=True)
            for payload in (json.dumps(_cert("s0116", failures=False)), "[]", "null", '"ok"', "0"):
                p.write_text(payload, encoding="utf-8")
                self.assertFalse(cert_ok(root, "s0116"), payload)

    def test_scan_gate_includes_finding_code(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "gen_validation.py").write_text("import random\nprint(random.random())\n", encoding="utf-8")
            with self.assertRaises(GateFailed) as ctx:
                _scan_gate(root, "s0427", "gen_validation.py")
            self.assertTrue(str(ctx.exception).startswith("gate scan failed: gen_validation.py (PY-IMPORT-UNLISTED:"))


class LandRepoTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.origin, self.repo, self.state = self.root / "origin.git", self.root / "repo", self.root / "state"
        self.origin.mkdir()
        _git(self.origin, "init", "--bare", "-b", "main")
        _git(self.root, "clone", str(self.origin), str(self.repo))
        (self.repo / "docs").mkdir()
        (self.repo / "site").mkdir()
        (self.repo / "docs" / "SCOREBOARD.md").write_text("old\n", encoding="utf-8")
        (self.repo / "site" / "status.json").write_text('{"build_id":"old"}\n', encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "initial")
        _git(self.repo, "push", "-q", "-u", "origin", "main")

    def _branch(self, sid: str, cert: dict | None, extra: tuple[str, str] | None = None) -> str:
        branch = f"factory/family-{sid}"
        _git(self.repo, "checkout", "-q", "-b", branch, "origin/main")
        if cert is not None:
            p = self.repo / "results" / sid / "p90-cert.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(cert), encoding="utf-8")
        if extra:
            fp = self.repo / extra[0]
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(extra[1], encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", f"certify {sid}")
        sha = _git(self.repo, "rev-parse", "HEAD")
        _git(self.repo, "push", "-q", "origin", branch)
        _git(self.repo, "checkout", "-q", "--detach", "origin/main")
        return sha

    def _runner(self, prs: list[dict], merged: list[list[str]]):
        def run(argv, **kw):
            if argv[0] == "gh":
                if argv[1:3] == ["pr", "list"]:
                    return subprocess.CompletedProcess(argv, 0, json.dumps(prs).encode(), b"")
                if argv[1:3] == ["pr", "merge"]:
                    merged.append(argv)
                    return subprocess.CompletedProcess(argv, 0, b"", b"")
            return subprocess.run(argv, **{**kw, "env": {**(kw.get("env") or {}), **GIT_ENV}})
        return run

    def test_refreshes_once_waits_on_unknown_mergeable_then_merges(self) -> None:
        sha = self._branch("s1436", _cert("s1436"))
        prs, merged = [_pr(238, "s1436", sha, FAIL_ROLLUP)], []
        regen = lambda wt: (wt / "docs" / "SCOREBOARD.md").write_text("with-s1436\n", encoding="utf-8")
        self.assertEqual(land_once(self.repo, self.state, run=self._runner(prs, merged), regenerate=regen, validate=lambda _: []),
                         [LandResult("refreshed", 238, "s1436")])
        new_sha = _git(self.origin, "rev-parse", "refs/heads/factory/family-s1436")
        self.assertNotEqual(new_sha, sha)

        # Already synced + failing CI stops without pushing again.
        prs[0]["headRefOid"] = new_sha
        self.assertEqual(land_once(self.repo, self.state, run=self._runner(prs, merged), regenerate=regen, validate=lambda _: [])[0].action,
                         "needs_attention")

        # Green CI + mergeable=UNKNOWN waits instead of falling through to needs_attention (spec-standards-F1).
        prs[0] = _pr(238, "s1436", new_sha, OK_ROLLUP, mergeable="UNKNOWN")
        self.assertEqual(land_once(self.repo, self.state, run=self._runner(prs, merged), regenerate=regen, validate=lambda _: [])[0].action,
                         "waiting")

        # Green CI + MERGEABLE merges with --match-head-commit.
        prs[0]["mergeable"] = "MERGEABLE"
        self.assertEqual(land_once(self.repo, self.state, max_steps=1, run=self._runner(prs, merged), regenerate=regen, validate=lambda _: []),
                         [LandResult("merged", 238, "s1436")])
        self.assertEqual(merged, [["gh", "pr", "merge", "238", "--merge", "--match-head-commit", new_sha]])

    def test_conflicting_with_empty_rollup_refreshes_and_source_conflict_aborts(self) -> None:
        sha = self._branch("s0432", _cert("s0432"), ("docs/SCOREBOARD.md", "branch\n"))
        _git(self.repo, "checkout", "-q", "-B", "main", "origin/main")
        (self.repo / "docs" / "SCOREBOARD.md").write_text("main\n", encoding="utf-8")
        _git(self.repo, "commit", "-qam", "main scoreboard")
        _git(self.repo, "push", "-q", "origin", "main")
        _git(self.repo, "checkout", "-q", "--detach", "origin/main")
        # Real GitHub behavior: CONFLICTING PR has empty statusCheckRollup (architect-F2).
        res = land_once(self.repo, self.state, run=self._runner([_pr(239, "s0432", sha, [], "CONFLICTING")], []),
                        regenerate=lambda wt: (wt / "docs" / "SCOREBOARD.md").write_text("merged\n", encoding="utf-8"), validate=lambda _: [])
        self.assertEqual(res, [LandResult("refreshed", 239, "s0432")])

        # Conflict inside family's own skill file aborts cleanly.
        sha2 = self._branch("s0500", _cert("s0500"), ("skills/s0500/SKILL.md", "branch\n"))
        _git(self.repo, "checkout", "-q", "-B", "main", "origin/main")
        (self.repo / "skills" / "s0500").mkdir(parents=True, exist_ok=True)
        (self.repo / "skills" / "s0500" / "SKILL.md").write_text("main\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "main skill")
        _git(self.repo, "push", "-q", "origin", "main")
        _git(self.repo, "checkout", "-q", "--detach", "origin/main")
        res2 = land_once(self.repo, self.state, run=self._runner([_pr(240, "s0500", sha2, [], "CONFLICTING")], []),
                         regenerate=lambda _: None, validate=lambda _: [])
        self.assertEqual(res2[0].action, "conflict")

    def test_refuses_out_of_scope_and_symlinks_and_skips_broken_head_of_line(self) -> None:
        # Out-of-scope file modification refused (security-blast-F3).
        sha_bad = self._branch("s0601", _cert("s0601"), ("src/p90/evil.py", "x = 1\n"))
        # Symlink at docs/SCOREBOARD.md pointing outside worktree refused without touching external target (architect-F1).
        external = self.root / "outside.txt"
        external.write_text("keep-me\n", encoding="utf-8")
        _git(self.repo, "checkout", "-q", "-b", "factory/family-s0602", "origin/main")
        p = self.repo / "results" / "s0602" / "p90-cert.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(_cert("s0602")), encoding="utf-8")
        (self.repo / "docs" / "SCOREBOARD.md").unlink()
        os.symlink(str(external), self.repo / "docs" / "SCOREBOARD.md")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "symlink attack")
        sha_sym = _git(self.repo, "rev-parse", "HEAD")
        _git(self.repo, "push", "-q", "origin", "factory/family-s0602")
        _git(self.repo, "checkout", "-q", "--detach", "origin/main")

        # Healthy newer PR behind broken ones still merges (security-blast-F4).
        sha_good = self._branch("s0603", _cert("s0603"))
        prs = [
            _pr(241, "s0601", sha_bad, OK_ROLLUP),
            _pr(242, "s0602", sha_sym, FAIL_ROLLUP),
            _pr(243, "s0603", sha_good, OK_ROLLUP),
        ]
        merged: list[list[str]] = []
        res = land_once(self.repo, self.state, max_steps=5, run=self._runner(prs, merged),
                        regenerate=lambda wt: (wt / "docs" / "SCOREBOARD.md").write_text("pwned\n", encoding="utf-8"),
                        validate=lambda _: [])
        self.assertEqual([r.action for r in res[:3]], ["out_of_scope", "out_of_scope", "merged"])
        self.assertEqual(external.read_text(encoding="utf-8"), "keep-me\n")
        self.assertEqual(merged, [["gh", "pr", "merge", "243", "--merge", "--match-head-commit", sha_good]])

    def test_refuses_rename_from_out_of_scope_and_isolates_per_pr_errors_and_quarantines(self) -> None:
        # Add an out-of-scope file on main, then git mv it into results/s0701/ (security-blast-F3).
        _git(self.repo, "checkout", "-q", "-B", "main", "origin/main")
        (self.repo / "CODEOWNERS").write_text("* @owners\n", encoding="utf-8")
        _git(self.repo, "add", "CODEOWNERS")
        _git(self.repo, "commit", "-q", "-m", "add codeowners")
        _git(self.repo, "push", "-q", "origin", "main")
        _git(self.repo, "checkout", "-q", "-b", "factory/family-s0701", "origin/main")
        (self.repo / "results" / "s0701").mkdir(parents=True, exist_ok=True)
        (self.repo / "results" / "s0701" / "p90-cert.json").write_text(json.dumps(_cert("s0701")), encoding="utf-8")
        _git(self.repo, "mv", "CODEOWNERS", "results/s0701/moved")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "rename attack")
        sha_mv = _git(self.repo, "rev-parse", "HEAD")
        _git(self.repo, "push", "-q", "origin", "factory/family-s0701")
        _git(self.repo, "checkout", "-q", "--detach", "origin/main")

        # PR whose merge fails operationally must not starve newer PR (security-blast-F4).
        sha_err = self._branch("s0702", _cert("s0702"))
        # PR that enters needs_attention stays quarantined even after origin/main advances (architect-F3).
        sha_q = self._branch("s0703", _cert("s0703"))
        sha_ok = self._branch("s0704", _cert("s0704"))

        merged: list[list[str]] = []
        prs = [
            _pr(250, "s0701", sha_mv, OK_ROLLUP),
            _pr(251, "s0702", sha_err, OK_ROLLUP),
            _pr(252, "s0703", sha_q, FAIL_ROLLUP),
            _pr(253, "s0704", sha_ok, OK_ROLLUP),
        ]

        def flaky_runner(argv, **kw):
            if argv[0] == "gh" and argv[1:4] == ["pr", "merge", "251"]:
                return subprocess.CompletedProcess(argv, 1, b"", b"branch protection rejected")
            return self._runner(prs, merged)(argv, **kw)

        res = land_once(self.repo, self.state, max_steps=1, run=flaky_runner, regenerate=lambda _: None, validate=lambda _: [])
        self.assertEqual([r.action for r in res], ["out_of_scope", "needs_attention", "needs_attention", "merged"])
        self.assertEqual(merged, [["gh", "pr", "merge", "253", "--merge", "--match-head-commit", sha_ok]])

        # Advance main; next tick must still quarantine PR #252 (same head_sha) without pushing, and merge PR #254.
        _git(self.repo, "checkout", "-q", "-B", "main", "origin/main")
        (self.repo / "docs" / "SCOREBOARD.md").write_text("advanced\n", encoding="utf-8")
        _git(self.repo, "commit", "-qam", "advance main")
        _git(self.repo, "push", "-q", "origin", "main")
        _git(self.repo, "checkout", "-q", "--detach", "origin/main")
        sha_next = self._branch("s0705", _cert("s0705"))
        prs2 = [_pr(252, "s0703", sha_q, FAIL_ROLLUP), _pr(254, "s0705", sha_next, OK_ROLLUP)]
        merged2: list[list[str]] = []
        res2 = land_once(self.repo, self.state, max_steps=1, run=self._runner(prs2, merged2),
                         regenerate=lambda wt: (wt / "docs" / "SCOREBOARD.md").write_text("regen\n", encoding="utf-8"),
                         validate=lambda _: [])
        self.assertEqual([r.action for r in res2], ["needs_attention", "merged"])
        self.assertEqual(_git(self.origin, "rev-parse", "refs/heads/factory/family-s0703"), sha_q)
        self.assertEqual(merged2, [["gh", "pr", "merge", "254", "--merge", "--match-head-commit", sha_next]])

    def test_refuses_uncertified_and_respects_lock(self) -> None:
        sha = self._branch("s9999", _cert("s9999", certified=False, failures=1))
        res = land_once(self.repo, self.state, run=self._runner([_pr(244, "s9999", sha, OK_ROLLUP)], []),
                        regenerate=lambda _: None, validate=lambda _: [])
        self.assertEqual(res[0].action, "uncertified")
        lock = self.state / "locks" / "land.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        with lock.open("a+") as fd:
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                self.assertEqual(land_once(self.repo, self.state), [LandResult("busy")])
            finally:
                fcntl.flock(fd.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    unittest.main()
