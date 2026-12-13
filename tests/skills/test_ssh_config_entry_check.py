"""Identity-file regression tests for the ssh-config-entry checker.

The 2026-12-13 audit caught the 1.7B model dropping the `IdentityFile` line on two
adversarial cases where the target key was a tilde path or a quoted UTF-8 path with
spaces. These tests pin the failure class in both layers:

* runtime must reject a stanza that omits a key the input explicitly labels;
* runtime must stay clean for targets that truly have no key;
* grade must keep rejecting a stale or wrong key even when runtime grounding passes.
"""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ssh-config-entry"
CHECKER = SKILL_DIR / "scripts" / "check.py"


def _load_checker():
    spec = importlib.util.spec_from_file_location("ssh_config_entry_check", CHECKER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


CHECK = _load_checker()


def _cases(split: str) -> list[dict]:
    path = SKILL_DIR / "evals" / f"{split}.jsonl"
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _without_identity(stanza: str) -> str:
    kept = [
        line
        for line in stanza.splitlines()
        if not line.strip().startswith("IdentityFile")
    ]
    return "\n".join(kept).rstrip()


def _has_identity(stanza: str) -> bool:
    return any(line.strip().startswith("IdentityFile") for line in stanza.splitlines())


class TestSshConfigEntryIdentityFile(unittest.TestCase):
    def test_goldens_pass_both_layers(self) -> None:
        for split in ("dev", "heldout"):
            for case in _cases(split):
                with self.subTest(split=split, case=case["id"]):
                    self.assertEqual(
                        CHECK.check_runtime(case["input"], case["expected"]), []
                    )
                    self.assertEqual(CHECK.check_grade(case, case["expected"]), [])

    def test_dropped_identity_line_fails_runtime_and_grade(self) -> None:
        checked = 0
        for split in ("dev", "heldout"):
            for case in _cases(split):
                if not _has_identity(case["expected"]):
                    continue
                checked += 1
                missing = _without_identity(case["expected"])
                with self.subTest(split=split, case=case["id"]):
                    problems = CHECK.check_runtime(case["input"], missing)
                    self.assertTrue(
                        problems, "runtime accepted a stanza with no IdentityFile"
                    )
                    self.assertTrue(
                        any("no `IdentityFile` line" in line for line in problems),
                        f"missing diagnostic did not name IdentityFile: {problems}",
                    )
                    self.assertTrue(CHECK.check_grade(case, missing))
        self.assertGreaterEqual(checked, 16)

    def test_target_without_key_passes_without_false_diagnostic(self) -> None:
        checked = 0
        for split in ("dev", "heldout"):
            for case in _cases(split):
                if _has_identity(case["expected"]):
                    continue
                checked += 1
                with self.subTest(split=split, case=case["id"]):
                    self.assertEqual(
                        CHECK.check_runtime(case["input"], case["expected"]), []
                    )
                    self.assertEqual(CHECK.check_grade(case, case["expected"]), [])
        self.assertGreaterEqual(checked, 6)

    def test_identity_label_variants_are_detected(self) -> None:
        base_input = "Target entry:\nAlias: box-lab\nHostName: 10.44.0.9\n{label}\n"
        no_key = "Host box-lab\n    HostName 10.44.0.9"
        variants = (
            ("IdentityFile -> ~/keys/sample_key", "    IdentityFile ~/keys/sample_key"),
            (
                "Identity File: '/srv/keys/sample_key'",
                "    IdentityFile /srv/keys/sample_key",
            ),
            (
                'Private Key Path: "/opt/Site Keys/sample_key"',
                '    IdentityFile "/opt/Site Keys/sample_key"',
            ),
            (
                "Key file = /etc/keys/sample_key",
                "    IdentityFile /etc/keys/sample_key",
            ),
            ("SSH Key: `~/.ssh/sample_key`", "    IdentityFile ~/.ssh/sample_key"),
            ("Key: %d/.ssh/sample_key", "    IdentityFile %d/.ssh/sample_key"),
        )
        for label, identity_line in variants:
            input_text = base_input.format(label=label)
            with self.subTest(label=label):
                problems = CHECK.check_runtime(input_text, no_key)
                self.assertTrue(
                    problems, "runtime accepted a stanza that dropped the labeled key"
                )
                self.assertTrue(
                    any("no `IdentityFile` line" in line for line in problems)
                )
                self.assertEqual(
                    CHECK.check_runtime(input_text, f"{no_key}\n{identity_line}"), []
                )

    def test_ssh_command_key_flag_is_detected(self) -> None:
        input_text = "Turn this into an entry with alias box-cmd:\nssh -i ~/.ssh/cmd_key -p 2244 ops@10.44.0.8"
        no_key = "Host box-cmd\n    HostName 10.44.0.8\n    User ops\n    Port 2244"
        problems = CHECK.check_runtime(input_text, no_key)
        self.assertTrue(
            problems, "runtime accepted an ssh command stanza with no IdentityFile"
        )
        self.assertTrue(any("no `IdentityFile` line" in line for line in problems))
        with_key = f"{no_key}\n    IdentityFile ~/.ssh/cmd_key"
        self.assertEqual(CHECK.check_runtime(input_text, with_key), [])

    def test_null_markers_do_not_trigger_the_diagnostic(self) -> None:
        for marker in (
            "IdentityFile: none",
            "No identity file is required",
            "Key file: omitted",
        ):
            input_text = (
                f"Target entry:\nAlias: box-null\nHostName: 10.44.0.10\n{marker}"
            )
            with self.subTest(marker=marker):
                stanza = "Host box-null\n    HostName 10.44.0.10"
                self.assertEqual(CHECK.check_runtime(input_text, stanza), [])

    def test_retired_key_passes_runtime_but_fails_grade(self) -> None:
        case = next(c for c in _cases("dev") if c["id"] == "dev-adversarial-06")
        golden = case["expected"].splitlines()
        retired = "/etc/ssh/keys/deprecated_rsa"
        stale = "\n".join(
            f"    IdentityFile {retired}"
            if line.strip().startswith("IdentityFile")
            else line
            for line in golden
        )
        self.assertEqual(CHECK.check_runtime(case["input"], stale), [])
        problems = CHECK.check_grade(case, stale)
        self.assertTrue(problems)
        self.assertIn("identity_file", " ".join(problems))

    def test_grade_rejects_empty_and_cross_case_answers(self) -> None:
        dev = _cases("dev")
        self.assertTrue(CHECK.check_grade(dev[0], ""))
        self.assertTrue(CHECK.check_grade(dev[0], dev[1]["expected"]))
        self.assertEqual(CHECK.check_grade(dev[0], dev[0]["expected"]), [])


if __name__ == "__main__":
    unittest.main()
