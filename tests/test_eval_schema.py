"""Unit tests for eval reference_output and honesty_probe_input schema validation."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.schema import discover_skills, load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.script_runner import run_checker, runtime_case_payload  # noqa: E402


def _write_minimal_skill(root: Path, skill_id: str, extra_manifest: dict | None = None) -> Path:
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    (sdir / "SKILL.md").write_text("# Test skill\n\nMinimal instructions.\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    manifest = {
        "id": skill_id,
        "title": "Test Skill",
        "domain": "dev-git",
        "version": "0.1.0",
        "max_params_b": 1.7,
        "max_attempts": 3,
        "bare_prompt": "Return answer.",
    }
    if extra_manifest:
        manifest.update(extra_manifest)
    (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    dev_rows = [{"id": f"d{i}", "input": f"dev_in_{i}", "expected": f"DEV_{i}"} for i in range(5)]
    held_rows = [{"id": f"h{i}", "input": f"held_in_{i}", "expected": f"HELD_{i}"} for i in range(10)]
    (sdir / "evals" / "dev.jsonl").write_text("\n".join(json.dumps(r) for r in dev_rows) + "\n", encoding="utf-8")
    (sdir / "evals" / "heldout.jsonl").write_text("\n".join(json.dumps(r) for r in held_rows) + "\n", encoding="utf-8")
    return sdir


class EvalSchemaTests(unittest.TestCase):
    def test_load_jsonl_reference_output_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "cases.jsonl"
            p.write_text(
                json.dumps({"id": "c1", "input": "x", "expected": {"k": 1}, "reference_output": "{\"k\": 1}"}) + "\n",
                encoding="utf-8",
            )
            rows = load_jsonl(p)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["reference_output"], "{\"k\": 1}")

            for bad in ("", "   \n\t", None, 123, {}):
                p.write_text(
                    json.dumps({"id": "c1", "input": "x", "expected": "y", "reference_output": bad}) + "\n",
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError, msg=f"Should reject reference_output={bad!r}"):
                    load_jsonl(p)

    def test_validate_skill_honesty_probe_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            for idx, valid_val in enumerate(("hello", {"token": "abc"}, ["item-1"])):
                sid = f"valid-{idx}"
                _write_minimal_skill(troot, sid, {"honesty_probe_input": valid_val})
                self.assertEqual(validate_skill(sid, troot), [], f"Unexpected error for {valid_val!r}")

            for idx, bad_val in enumerate((None, "", "  \t ", {}, [], 42, True, "dev_in_0", " held_in_0 ")):
                sid = f"invalid-{idx}"
                _write_minimal_skill(troot, sid, {"honesty_probe_input": bad_val})
                errs = validate_skill(sid, troot)
                self.assertTrue(
                    any("honesty_probe_input" in e for e in errs),
                    f"Expected honesty_probe_input error for {bad_val!r}, got {errs}",
                )

    def test_canonical_reference_outputs_pass_runtime_and_grade(self) -> None:
        required_ref_skills = {"conventional-commit", "invoice-extract"}
        discovered = discover_skills(ROOT)
        self.assertTrue(required_ref_skills.issubset(set(discovered)))
        for sid in discovered:
            spec = load_skill(sid, ROOT)
            for split_path in (spec.dev_path, spec.heldout_path):
                rows = load_jsonl(split_path)
                self.assertTrue(rows)
                for row in rows:
                    rt_payload = runtime_case_payload(row)
                    self.assertNotIn("reference_output", rt_payload)
                    self.assertNotIn("expected", rt_payload)
                    self.assertEqual(set(rt_payload.keys()), {"id", "input"})
                    ref_out = row.get("reference_output")
                    if sid in required_ref_skills:
                        self.assertIsInstance(ref_out, str, f"{sid} {row['id']} missing string reference_output")
                    if ref_out is None:
                        continue
                    self.assertIsInstance(ref_out, str)
                    self.assertTrue(ref_out.strip(), f"{sid} {row['id']} has empty reference_output")
                    rt_res = run_checker(spec.checker_path, "runtime", rt_payload, ref_out)
                    self.assertTrue(rt_res.passed, f"{sid} {row['id']} failed runtime: {rt_res.output}")
                    gr_res = run_checker(spec.checker_path, "grade", row, ref_out)
                    self.assertTrue(gr_res.passed, f"{sid} {row['id']} failed grade: {gr_res.output}")


if __name__ == "__main__":
    unittest.main()
