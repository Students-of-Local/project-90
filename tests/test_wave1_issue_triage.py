"""Unit tests for the Wave 1 issue-triage Project 90 skill."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import _strip_frontmatter, run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_DIR = ROOT / "skills" / "issue-triage"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"
SKILL_MD = SKILL_DIR / "SKILL.md"
DEV_PATH = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT_PATH = SKILL_DIR / "evals" / "heldout.jsonl"


def _extract_titles(texts: list[str]) -> set[str]:
    titles: set[str] = set()
    for text in texts:
        for line in text.splitlines():
            if line.startswith("Title:"):
                titles.add(re.sub(r"\s+", " ", line[6:].strip().lower()))
    return titles


class TestIssueTriageSkillContract(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = load_jsonl(DEV_PATH)
        self.heldout = load_jsonl(HELDOUT_PATH)

    def test_manifest_schema_security_and_skill_md_limits(self) -> None:
        errors = validate_skill("issue-triage", ROOT)
        self.assertEqual(errors, [], f"validate_skill failed: {errors}")

        spec = load_skill("issue-triage", ROOT)
        self.assertEqual(spec.manifest["domain"], "dev-git")
        self.assertEqual(spec.manifest["fulfills"], ["issue-triage"])
        self.assertLessEqual(spec.manifest["max_params_b"], 3.0)
        self.assertEqual(spec.manifest["renderer"], "scripts/render.py")
        self.assertEqual(spec.manifest["checker"], "scripts/check.py")

        report = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(report.passed, f"Strict security scan failed: {report.findings}")
        self.assertEqual(report.findings, [], f"Expected zero scan findings: {report.findings}")

        skill_text = SKILL_MD.read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"), "SKILL.md must begin with YAML frontmatter")
        self.assertNotIn("```", skill_text, "SKILL.md must contain zero triple backticks")
        self.assertLessEqual(len(skill_text.splitlines()), 120)
        self.assertTrue(_strip_frontmatter(skill_text).startswith("# "))

    def test_split_sizes_coverage_and_strict_disjointness(self) -> None:
        self.assertGreaterEqual(len(self.dev), 25)
        self.assertGreaterEqual(len(self.heldout), 20)

        dev_ids = [c["id"] for c in self.dev]
        ho_ids = [c["id"] for c in self.heldout]
        self.assertEqual(len(dev_ids), len(set(dev_ids)))
        self.assertEqual(len(ho_ids), len(set(ho_ids)))
        self.assertEqual(set(dev_ids) & set(ho_ids), set())

        norm = lambda s: re.sub(r"\s+", " ", s.strip().lower())
        dev_inputs = {norm(c["input"]) for c in self.dev}
        ho_inputs = {norm(c["input"]) for c in self.heldout}
        self.assertEqual(dev_inputs & ho_inputs, set())

        skill_text = SKILL_MD.read_text(encoding="utf-8")
        skill_titles = _extract_titles([skill_text])
        dev_titles = _extract_titles([c["input"] for c in self.dev])
        ho_titles = _extract_titles([c["input"] for c in self.heldout])
        self.assertEqual(len(skill_titles), 3, "Expected 3 distinct titled examples in SKILL.md")
        self.assertEqual(skill_titles & dev_titles, set())
        self.assertEqual(skill_titles & ho_titles, set())
        self.assertEqual(dev_titles & ho_titles, set())

        expected_components = {"auth", "api", "cli", "ui", "storage", "billing", "docs", "build"}
        expected_severities = {"critical", "high", "medium", "low"}
        expected_repros = {"reproducible", "partial", "needs_info", "not_applicable"}
        expected_labels = {
            "bug",
            "enhancement",
            "docs",
            "performance",
            "security",
            "regression",
            "needs-repro",
            "question",
        }
        for split_name, cases in (("dev", self.dev), ("heldout", self.heldout)):
            comps = {c["expected"]["component"] for c in cases}
            sevs = {c["expected"]["severity"] for c in cases}
            repros = {c["expected"]["repro_status"] for c in cases}
            labels = {lbl for c in cases for lbl in c["expected"]["labels"]}
            self.assertEqual(comps, expected_components, f"{split_name} missing components")
            self.assertEqual(sevs, expected_severities, f"{split_name} missing severities")
            self.assertEqual(repros, expected_repros, f"{split_name} missing repro_status")
            self.assertEqual(labels, expected_labels, f"{split_name} missing labels")


class TestIssueTriageRenderer(unittest.TestCase):
    def test_normalizes_case_whitespace_dedupes_and_sorts_labels(self) -> None:
        raw = json.dumps(
            {
                "labels": [" Security ", "BUG", "bug", "  regression  "],
                "severity": " CRITICAL ",
                "component": " Auth ",
                "repro_status": " Reproducible ",
                "rationale": "  Token  check\n  fails   in v2.0.1 with reproducible steps. ",
            }
        )
        res = run_renderer(RENDERER, raw)
        self.assertTrue(res.passed, res.output)
        parsed = json.loads(res.output)
        self.assertEqual(parsed["labels"], ["bug", "regression", "security"])
        self.assertEqual(parsed["severity"], "critical")
        self.assertEqual(parsed["component"], "auth")
        self.assertEqual(parsed["repro_status"], "reproducible")
        self.assertEqual(parsed["rationale"], "Token check fails in v2.0.1 with reproducible steps.")

    def test_adds_needs_repro_when_needs_info_and_room_under_3(self) -> None:
        raw = json.dumps(
            {
                "labels": ["bug"],
                "severity": "medium",
                "component": "api",
                "repro_status": "needs_info",
                "rationale": "User reports intermittent errors without logs or version.",
            }
        )
        res = run_renderer(RENDERER, raw)
        self.assertTrue(res.passed, res.output)
        self.assertEqual(json.loads(res.output)["labels"], ["bug", "needs-repro"])

        # Does not exceed 3 labels if already 3
        raw_full = json.dumps(
            {
                "labels": ["bug", "performance", "regression"],
                "severity": "high",
                "component": "storage",
                "repro_status": "needs_info",
                "rationale": "Slowdown reported without reproduction steps in v1.2.",
            }
        )
        res_full = run_renderer(RENDERER, raw_full)
        self.assertTrue(res_full.passed, res_full.output)
        self.assertEqual(json.loads(res_full.output)["labels"], ["bug", "performance", "regression"])

    def test_drops_needs_repro_on_not_applicable_and_forces_non_bug_repro(self) -> None:
        raw_drop = json.dumps(
            {
                "labels": ["docs", "needs-repro"],
                "severity": "low",
                "component": "docs",
                "repro_status": "not_applicable",
                "rationale": "README link points to missing quickstart markdown page.",
            }
        )
        res_drop = run_renderer(RENDERER, raw_drop)
        self.assertTrue(res_drop.passed, res_drop.output)
        self.assertEqual(json.loads(res_drop.output)["labels"], ["docs"])

        raw_force = json.dumps(
            {
                "labels": ["enhancement"],
                "severity": "low",
                "component": "cli",
                "repro_status": "partial",
                "rationale": "User asks for Fish shell completion support in CLI.",
            }
        )
        res_force = run_renderer(RENDERER, raw_force)
        self.assertTrue(res_force.passed, res_force.output)
        self.assertEqual(json.loads(res_force.output)["repro_status"], "not_applicable")

    def test_truncates_long_rationale_cleanly_at_word_boundary(self) -> None:
        long_text = " ".join(["evidence"] * 45)
        self.assertGreater(len(long_text), 220)
        raw = json.dumps(
            {
                "labels": ["bug"],
                "severity": "medium",
                "component": "cli",
                "repro_status": "reproducible",
                "rationale": long_text,
            }
        )
        res = run_renderer(RENDERER, raw)
        self.assertTrue(res.passed, res.output)
        rat = json.loads(res.output)["rationale"]
        self.assertGreaterEqual(len(rat), 10)
        self.assertLessEqual(len(rat), 220)
        self.assertTrue(rat.endswith("."))

    def test_rejects_fences_missing_keys_and_invalid_json(self) -> None:
        for bad in (
            "",
            '```json\n{"labels": ["bug"]}\n```',
            "Sure! Here is the JSON: {}",
            "{not valid json",
            json.dumps({"labels": ["bug"], "severity": "low"}),
            json.dumps(
                {
                    "labels": "bug",
                    "severity": "low",
                    "component": "cli",
                    "repro_status": "needs_info",
                    "rationale": "Valid length rationale string.",
                }
            ),
        ):
            res = run_renderer(RENDERER, bad)
            self.assertFalse(res.passed, f"Expected failure for {bad!r}")
            self.assertIn("FIX:", res.output)


class TestIssueTriageChecker(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = load_jsonl(DEV_PATH)
        self.heldout = load_jsonl(HELDOUT_PATH)
        self.sample_runtime_case = {"id": self.dev[0]["id"], "input": self.dev[0]["input"]}

    def _valid_payload(self, **overrides: object) -> str:
        base: dict[str, object] = {
            "labels": ["bug", "security"],
            "severity": "critical",
            "component": "auth",
            "repro_status": "reproducible",
            "rationale": "v3.1.0 invite acceptance lets viewer escalate to admin in reproducible steps.",
        }
        base.update(overrides)
        return json.dumps(base)

    def test_runtime_accepts_valid_outputs(self) -> None:
        docs_case = {
            "id": "syn-docs",
            "input": "Title: Typo in README.md\n\nBody:\nLine 10 of README.md misspells Configure.",
        }
        vague_case = {
            "id": "syn-vague",
            "input": "Title: App stops working randomly\n\nBody:\nSometimes it freezes up on us, please check.",
        }
        for case_obj, payload in (
            (self.sample_runtime_case, self._valid_payload()),
            (
                docs_case,
                self._valid_payload(
                    labels=["docs"],
                    severity="low",
                    component="docs",
                    repro_status="not_applicable",
                    rationale="Broken markdown link in README quickstart section.",
                ),
            ),
            (
                vague_case,
                self._valid_payload(
                    labels=["bug", "needs-repro"],
                    severity="medium",
                    component="api",
                    repro_status="needs_info",
                    rationale="User reports intermittent API errors without logs or version.",
                ),
            ),
        ):
            res = run_checker(CHECKER, "runtime", case_obj, payload)
            self.assertTrue(res.passed, res.output)

    def test_runtime_rejects_fences_missing_and_extra_keys(self) -> None:
        res_fence = run_checker(CHECKER, "runtime", self.sample_runtime_case, "```json\n" + self._valid_payload() + "\n```")
        self.assertFalse(res_fence.passed)
        self.assertIn("FIX:", res_fence.output)

        res_missing = run_checker(CHECKER, "runtime", self.sample_runtime_case, json.dumps({"labels": ["bug"]}))
        self.assertFalse(res_missing.passed)
        self.assertIn("Missing required JSON keys", res_missing.output)

        extra_obj = json.loads(self._valid_payload())
        extra_obj["priority"] = "p0"
        res_extra = run_checker(CHECKER, "runtime", self.sample_runtime_case, json.dumps(extra_obj))
        self.assertFalse(res_extra.passed)
        self.assertIn("unexpected top-level keys", res_extra.output)

    def test_runtime_rejects_invalid_enums_unsorted_and_too_many_labels(self) -> None:
        bad_unsorted = self._valid_payload(labels=["security", "bug"])
        res_unsorted = run_checker(CHECKER, "runtime", self.sample_runtime_case, bad_unsorted)
        self.assertFalse(res_unsorted.passed)
        self.assertIn("sorted", res_unsorted.output)

        bad_four = self._valid_payload(labels=["bug", "performance", "regression", "security"])
        res_four = run_checker(CHECKER, "runtime", self.sample_runtime_case, bad_four)
        self.assertFalse(res_four.passed)
        self.assertIn("1 to 3", res_four.output)

        bad_enum = self._valid_payload(component="database", severity="urgent")
        res_enum = run_checker(CHECKER, "runtime", self.sample_runtime_case, bad_enum)
        self.assertFalse(res_enum.passed)
        self.assertIn("`severity`", res_enum.output)
        self.assertIn("`component`", res_enum.output)

    def test_runtime_enforces_consistency_invariants(self) -> None:
        cases = [
            (self._valid_payload(labels=["bug", "enhancement"]), "both"),
            (self._valid_payload(labels=["question", "regression"]), "question"),
            (
                self._valid_payload(labels=["docs"], severity="low", component="docs", repro_status="partial"),
                "not_applicable",
            ),
            (
                self._valid_payload(labels=["bug"], severity="medium", component="api", repro_status="not_applicable"),
                "not_applicable",
            ),
            (
                self._valid_payload(labels=["bug", "security"], severity="low"),
                "security",
            ),
            (
                self._valid_payload(labels=["docs"], severity="high", component="docs", repro_status="not_applicable"),
                "docs",
            ),
            (
                self._valid_payload(labels=["bug", "needs-repro"], severity="medium", repro_status="partial"),
                "needs-repro",
            ),
            (
                self._valid_payload(rationale="too short"),
                "10 to 220",
            ),
            (
                self._valid_payload(rationale="x" * 221),
                "10 to 220",
            ),
        ]
        for payload, expected_substr in cases:
            res = run_checker(CHECKER, "runtime", self.sample_runtime_case, payload)
            self.assertFalse(res.passed, f"Expected failure for {payload}")
            self.assertIn("FIX:", res.output)
            self.assertIn(expected_substr, res.output)

    def test_all_dev_and_heldout_golden_cases_render_and_pass_grade(self) -> None:
        for case in [*self.dev, *self.heldout]:
            raw_golden = json.dumps(case["expected"], ensure_ascii=False)
            rendered = run_renderer(RENDERER, raw_golden, {"id": case["id"], "input": case["input"]})
            self.assertTrue(rendered.passed, f"{case['id']} render failed: {rendered.output}")
            graded = run_checker(CHECKER, "grade", case, rendered.output)
            self.assertTrue(graded.passed, f"{case['id']} grade failed: {graded.output}")

    def test_grade_catches_semantic_mismatches(self) -> None:
        case = self.dev[0]  # labels=["bug", "security"], severity="critical", component="auth", repro_status="reproducible"
        wrong_sev = self._valid_payload(severity="high")
        res_sev = run_checker(CHECKER, "grade", case, wrong_sev)
        self.assertFalse(res_sev.passed)
        self.assertIn("FAIL: severity=", res_sev.output)

        wrong_comp = self._valid_payload(component="api")
        res_comp = run_checker(CHECKER, "grade", case, wrong_comp)
        self.assertFalse(res_comp.passed)
        self.assertIn("FAIL: component=", res_comp.output)

        wrong_lbl = self._valid_payload(labels=["bug"])
        res_lbl = run_checker(CHECKER, "grade", case, wrong_lbl)
        self.assertFalse(res_lbl.passed)
        self.assertIn("FAIL: labels=", res_lbl.output)

        res_rt = run_checker(CHECKER, "runtime", case, self._valid_payload(repro_status="partial"))
        self.assertFalse(res_rt.passed)
        self.assertIn("FIX:", res_rt.output)
        self.assertIn("reproducible", res_rt.output)

        partial_case = {
            "id": "synth-repro-mismatch",
            "input": "Title: Storage exporter IOError on v1.4.2\nBody: Exports fail with `IOError: broken pipe` on v1.4.2.",
            "expected": {
                "labels": ["bug"],
                "severity": "medium",
                "component": "storage",
                "repro_status": "partial",
                "rationale": "Storage exporter fails with IOError on v1.4.2 without full reproduction steps.",
            },
        }
        wrong_repro = self._valid_payload(
            labels=["bug"],
            severity="medium",
            component="storage",
            repro_status="reproducible",
            rationale="Storage exporter fails with IOError on v1.4.2 without full reproduction steps.",
        )
        res_repro = run_checker(CHECKER, "grade", partial_case, wrong_repro)
        self.assertFalse(res_repro.passed)
        self.assertIn("FAIL: repro_status=", res_repro.output)


if __name__ == "__main__":
    unittest.main()
