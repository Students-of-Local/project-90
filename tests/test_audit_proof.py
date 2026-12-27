"""Integration checks with real git merge parents and the public audit command."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from p90 import audit_proof as proof, cli
from p90.honesty import HonestyFinding, HonestyReport


class AuditProofTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                                        "-c", "commit.gpgsign=false", *args], cwd=self.root, text=True).strip()

    def write(self, path, text):
        dest = self.root / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_text(text)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        self.root.mkdir()
        self.out = self.root.parent / "proofs"
        self.git("init", "-q", "-b", "main")
        for sid in [*(f"s{i}" for i in range(9)), *(f"t{i}" for i in range(8))]:
            self.write(f"skills/{sid}/manifest.json", "{}")
            self.write(f"skills/{sid}/scripts/check.py", "pass")
        self.write(".gitignore", "*.log\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")
        env = patch.dict(os.environ, GITHUB_ACTIONS="true", GITHUB_REPOSITORY="Students-of-Local/project-90",
                         GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/main", GITHUB_SHA=self.base,
                         P90_PROOF_OUT_DIR=str(self.out))
        env.start()
        self.addCleanup(env.stop)
        for key in ("P90_BASE_PROOF_DIR", "P90_BASE_SHA"):
            os.environ.pop(key, None)
        with patch.object(proof, "_runtime", return_value="same") as runtime:
            self.runtime = runtime
            self.assertEqual(len(self.invoke()), 17)
        self.assertEqual(len(list(self.out.glob("audit-*.json"))), 4)

    def merge(self, *changes):
        self.git("switch", "-qc", "candidate")
        for path in changes or ("README.md",):
            self.write(path, "changed")
        self.git("add", ".")
        self.git("commit", "-qm", "proposal")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "candidate")
        os.environ.pop("P90_PROOF_OUT_DIR")
        os.environ.update(GITHUB_EVENT_NAME="pull_request", GITHUB_REF="refs/pull/42/merge",
                          GITHUB_SHA=self.git("rev-parse", "HEAD"), P90_BASE_SHA=self.base,
                          P90_BASE_PROOF_DIR=str(self.out))

    def invoke(self, *extra, fail=None, shards=range(4)):
        log = io.StringIO()
        with patch.object(cli, "repo_root", return_value=self.root), patch.object(cli, "audit_skill_honesty") as run, \
                contextlib.redirect_stdout(log), contextlib.redirect_stderr(log), patch.object(proof, "_runtime", self.runtime):
            def report(sid, *args, **kwargs):
                findings = (HonestyFinding("TEST", "critical", "reject", "x"),) if sid == fail else ()
                return HonestyReport(sid, findings, 12, None, cases_checked=2)
            run.side_effect = report
            codes = [cli.main(["audit-honesty", "--shard-count", "4", "--shard-index", str(i), *extra])
                     for i in shards]
            self.assertEqual(sum(codes), int(fail is not None), log.getvalue())
            self.output = log.getvalue()
            return sorted(c.args[0] for c in run.call_args_list)

    def test_reshuffle_and_recheck_every_changed_skill(self):
        self.merge("skills/a/manifest.json", "skills/s1/scripts/check.py", "skills/s2/SKILL.md",
                   "skills/s3/evals/dev.jsonl", "skills/s4/evals/heldout.jsonl",
                   "skills/s5/manifest.json", "skills/s6/scripts/render.py", "skills/s7/extra.txt")
        self.assertEqual(self.invoke(), ["a", *[f"s{i}" for i in range(1, 8)]])
        self.assertIn("reused", self.output)

    def test_changed_failure_blocks(self):
        self.merge("skills/s0/scripts/check.py")
        self.assertEqual(self.invoke(fail="s0"), ["s0"])

    def test_all_identical_and_explicit_runs(self):
        self.merge()
        self.assertEqual(self.invoke(), [])
        self.assertIn("5/5 skills honest (0 live, 5 reused)", self.output)
        for flags in (("--json",), ("--seed", "0"), ("--max-cases", "3"), ("--workers", "1")):
            self.assertEqual(len(self.invoke(*flags)), 17)
        self.assertEqual(self.invoke("s0"), ["s0"])
        self.assertNotIn("reused", self.output)
        with patch.dict(os.environ, P90_BASE_PROOF_DIR=""):
            self.assertEqual(len(self.invoke()), 17)

    def test_missing_corrupt_mixed_or_redirected_proofs(self):
        self.merge()
        # Shard 1 must fall back even when only shard 0 is damaged.
        file = self.out / "audit-0.json"
        raw = file.read_bytes()
        file.unlink()
        shard1 = sorted([*(f"s{i}" for i in range(9)), *(f"t{i}" for i in range(8))])[1::4]
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        file.symlink_to(self.out / "audit-1.json")
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        file.unlink()
        for data in (b"{", b"x" * (proof.LIMIT + 1), (self.out / "audit-1.json").read_bytes(),
                     raw.replace(b'"passed":true', b'"passed":false'), raw.replace(self.base.encode(), b"0"*40)):
            file.write_bytes(data)
            self.assertEqual(self.invoke(shards=(1,)), shard1)
        file.write_bytes(raw)
        self.assertEqual(self.invoke(), [])

    def test_wrong_context_and_dirty_tree(self):
        self.merge()
        shard1 = sorted([*(f"s{i}" for i in range(9)), *(f"t{i}" for i in range(8))])[1::4]
        for env in (dict(GITHUB_SHA=self.base), dict(P90_BASE_SHA=os.environ["GITHUB_SHA"]),
                    dict(GITHUB_REPOSITORY="elsewhere/project-90"), dict(GITHUB_REF="refs/heads/main"),
                    dict(GITHUB_ACTIONS="false"), dict(P90_BASE_SHA="bad"), dict(GITHUB_EVENT_NAME="push")):
            with patch.dict(os.environ, env):
                self.assertEqual(self.invoke(shards=(1,)), shard1)
        self.runtime.return_value = "different"
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        self.runtime.return_value = "same"
        self.write("skills/s1/ignored.log", "extra")
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        (self.root / "skills/s1/ignored.log").unlink()
        self.write("skills/s1/scripts/check.py", "changed")
        self.assertEqual(self.invoke(shards=(1,)), shard1)

    def test_assume_unchanged_cannot_hide_edits(self):
        self.merge()
        shard1 = sorted([*(f"s{i}" for i in range(9)), *(f"t{i}" for i in range(8))])[1::4]
        name = "skills/s0/scripts/check.py"
        self.git("update-index", "--assume-unchanged", name)
        self.write(name, "raise SystemExit(1)")
        self.assertEqual(self.invoke(shards=(1,)), shard1)

    def test_external_toolchains_are_never_reused(self):
        self.write("skills/s0/manifest.json", json.dumps({"runtime_deps": ["external"]}))
        self.write("skills/s1/scripts/render.go", "package main")
        self.write("skills/s2/manifest.json", json.dumps({"checker": "adapter/check.rs"}))
        self.write("skills/s2/adapter/check.rs", "fn main() {}")
        self.write("skills/README.md", "collection metadata")
        self.git("add", ".")
        self.git("commit", "-qm", "external runtimes")
        self.base = self.git("rev-parse", "HEAD")
        self.out = self.root.parent / "external"
        os.environ.update(GITHUB_SHA=self.base, P90_PROOF_OUT_DIR=str(self.out))
        self.assertEqual(len(self.invoke()), 17)
        self.merge()
        self.assertEqual(self.invoke(), ["s0", "s1", "s2"])
        self.digest_set()
        self.assertEqual(self.invoke(fail="s2"), ["s0", "s1", "s2"])

    def test_template_change_invalidates_shared_identity(self):
        self.merge("skills/_template/scripts/render.py")
        self.assertEqual(len(self.invoke()), 17)

    def test_programmatic_default_workers(self):
        self.merge()
        args = argparse.Namespace(skills=[], shard_count=4, shard_index=0, max_cases=None, seed=None, json=False)
        with patch.object(cli, "repo_root", return_value=self.root), patch.object(proof, "_runtime", self.runtime), \
                patch.object(cli, "audit_skill_honesty") as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli._cmd_audit_honesty(args), 0)
            run.assert_not_called()

    def test_global_input_change(self):
        self.merge("config/honesty-grandfather.json")
        self.assertEqual(len(self.invoke()), 17)

    def test_no_failed_or_sampled_receipt(self):
        for p in self.out.iterdir():
            p.unlink()
        self.invoke("--max-cases", "3")
        self.assertEqual(list(self.out.iterdir()), [])
        self.invoke(fail="s0")
        self.assertFalse((self.out / "audit-0.json").exists())

    def digest_set(self):
        for path in self.out.glob("audit-*.json"):
            path.with_suffix(".sha256").write_bytes(hashlib.sha256(path.read_bytes()).hexdigest().encode())
            path.unlink()

    def test_digests_bind_every_shard_and_changed_failure(self):
        self.digest_set()
        shard1 = sorted([*(f"s{i}" for i in range(9)), *(f"t{i}" for i in range(8))])[1::4]
        self.merge("skills/s0/scripts/check.py")
        self.assertEqual(self.invoke(fail="s0"), ["s0"])
        with patch.dict(os.environ, P90_BASE_SHA=os.environ["GITHUB_SHA"]):
            self.assertEqual(self.invoke(shards=(1,)), shard1)
        self.runtime.return_value = "other-python"
        self.assertEqual(self.invoke(shards=(1,)), shard1)

    def test_mixed_or_malformed_digests_run_full(self):
        original = (self.out / "audit-0.json").read_bytes()
        shard1 = sorted([*(f"s{i}" for i in range(9)), *(f"t{i}" for i in range(8))])[1::4]
        self.digest_set()
        self.merge()
        self.assertEqual(self.invoke(shards=(1,)), [])
        target = self.out / "audit-0.sha256"
        raw = target.read_bytes()
        target.unlink()
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        copy = self.out.parent / "copy"
        copy.write_bytes(raw)
        target.symlink_to(copy)
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        target.unlink()
        for wrong in (b"0" * 64, raw[:-1], raw.upper(), raw + b"\n", (self.out / "audit-2.sha256").read_bytes()):
            target.write_bytes(wrong)
            self.assertEqual(self.invoke(shards=(1,)), shard1)
        target.write_bytes(raw)
        target.with_suffix(".json").write_bytes(original)
        self.assertEqual(self.invoke(shards=(1,)), shard1)
        target.unlink()
        self.assertEqual(self.invoke(shards=(1,)), shard1)
