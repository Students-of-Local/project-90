"""Unit tests for fail-closed flat schema sample synthesis and honesty helpers."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.honesty_synth import (  # noqa: E402
    SchemaSynthesisError,
    case_positive_output,
    collect_schema_enums,
    json_equal,
    matches_case_answer,
    outputs_equivalent,
    synthesize_sample,
    token_in_text,
)
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.script_runner import run_renderer  # noqa: E402


def _write_skill(root: Path, skill_id: str, *, extra_manifest: dict | None = None, dev_input: object = "dev0") -> Path:
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    (sdir / "SKILL.md").write_text("# Test skill\n\nMinimal.\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    manifest = {
        "id": skill_id,
        "title": "Test",
        "domain": "dev-git",
        "version": "0.1.0",
        "max_params_b": 1.7,
        "max_attempts": 3,
        "bare_prompt": "Return answer.",
    }
    if extra_manifest:
        manifest.update(extra_manifest)
    (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    dev_rows = [{"id": f"d{i}", "input": dev_input if i == 0 else f"d_{i}", "expected": f"D_{i}"} for i in range(5)]
    held_rows = [{"id": f"h{i}", "input": f"h_{i}", "expected": f"H_{i}"} for i in range(10)]
    (sdir / "evals" / "dev.jsonl").write_text("\n".join(json.dumps(r) for r in dev_rows) + "\n", encoding="utf-8")
    (sdir / "evals" / "heldout.jsonl").write_text("\n".join(json.dumps(r) for r in held_rows) + "\n", encoding="utf-8")
    return sdir


class HonestySynthTests(unittest.TestCase):
    def test_fail_closed_unsupported_and_invalid_schemas(self) -> None:
        deep: dict = {"type": "string"}
        for _ in range(14):
            deep = {"type": "object", "required": ["x"], "properties": {"x": deep}}
        for bad in (
            False,
            deep,
            {"$ref": "#/$defs/Port"},
            {"allOf": [{"type": "integer"}]},
            {"anyOf": [{"type": "string"}]},
            {"oneOf": [{"type": "string"}]},
            {"type": "string", "pattern": "^[0-9]{4}$"},
            {"type": "integer", "multipleOf": 5},
            {"type": "array", "uniqueItems": True, "items": {"type": "string"}},
            {"type": "number", "exclusiveMinimum": 0.0},
            {"type": "string", "enum": []},
            {"type": "bogus"},
            {"type": ["boolean", "string"]},
            {"type": "string", "format": "date", "minLength": 15},
            {"type": "object", "required": ["missing"], "properties": {}, "additionalProperties": False},
            {"type": "integer", "minimum": 10, "const": 5},
            {"type": "integer", "minimum": 10, "enum": [5, 8]},
            {"type": "integer", "minimum": 10**400},
            {"type": "integer", "minimum": 0.5, "maximum": 0.8},
            {"type": "array", "minItems": 1, "items": None},
        ):
            with self.assertRaises(SchemaSynthesisError, msg=f"Should reject {bad!r}"):
                synthesize_sample(bad)

    def test_valid_synthesis_variants_and_real_skill_renderers(self) -> None:
        wide0 = synthesize_sample({"type": "number", "minimum": -1e308, "maximum": 1e308}, variant=0)
        wide1 = synthesize_sample({"type": "number", "minimum": -1e308, "maximum": 1e308}, variant=1)
        self.assertEqual(wide0, -1e308)
        self.assertEqual(wide1, 0.0)

        for sid in ("branch-name-gen", "ssh-config-entry"):
            spec = load_skill(sid, ROOT)
            s0 = synthesize_sample(spec.manifest["output_schema"], variant=0)
            s1 = synthesize_sample(spec.manifest["output_schema"], variant=1)
            self.assertNotEqual(s0, s1)
            r0 = run_renderer(spec.renderer_path, json.dumps(s0), skill_id=sid)
            r1 = run_renderer(spec.renderer_path, json.dumps(s1), skill_id=sid)
            self.assertTrue(r0.passed, r0.output)
            self.assertTrue(r1.passed, r1.output)
            self.assertNotEqual(r0.output.strip(), r1.output.strip())

    def test_collect_schema_enums_depth_const_and_exclusions(self) -> None:
        # Depth 12 inside additionalProperties is collected; depth 13 is capped out
        d12: dict = {"const": "KeepMe"}
        for _ in range(12):
            d12 = {"additionalProperties": d12}
        d13 = {"additionalProperties": d12}
        self.assertEqual(collect_schema_enums(d12), {"keepme"})
        self.assertEqual(collect_schema_enums(d13), set())

        enums = collect_schema_enums({
            "type": "object",
            "properties": {
                "a": {"type": "string", "enum": ["Alpha", "Beta"], "default": {"enum": ["leaked"]}},
                "arr": {"type": "array", "items": {"enum": ["ItemVal"]}},
            },
            "anyOf": [{"properties": {"mode": {"const": "TCP"}}}],
            "$defs": {"Role": {"enum": ["Admin"]}},
            "not": {"enum": ["Forbidden"]},
            "x_extra": {"enum": ["Secret"]},
        })
        self.assertEqual(enums, {"alpha", "beta", "itemval", "tcp", "admin"})

    def test_comparisons_boundaries_and_schema_manifest_guards(self) -> None:
        self.assertFalse(json_equal(True, 1))
        self.assertTrue(json_equal(1, 1.0))
        self.assertTrue(outputs_equivalent('{"a": 1}', '{\n  "a": 1.0\n}'))
        self.assertFalse(outputs_equivalent("[" * 1000 + "]" * 1000, '{"a": 1}'))
        self.assertEqual(case_positive_output({"expected": 42}), "42")
        self.assertEqual(case_positive_output({"expected": True}), "true")
        self.assertIsNone(case_positive_output({"expected": None}))
        self.assertIsNone(case_positive_output({"expected": "   "}))
        self.assertTrue(matches_case_answer("{}", {"expected": {}}))
        self.assertFalse(matches_case_answer("null", {"expected": None, "reference_output": "ok"}))
        self.assertFalse(matches_case_answer("", {"expected": "   ", "reference_output": "ok"}))
        self.assertFalse(matches_case_answer('{"type": "feat"}', {"reference_output": "feat(a): b", "expected": {"type": "feat"}}))
        self.assertFalse(matches_case_answer('"ok"', {"expected": "ok"}))
        self.assertFalse(token_in_text("remove", "removePublic"))
        self.assertFalse(token_in_text("CAFE1234", "xCAFE1234"))
        self.assertFalse(token_in_text("-4321", "build-4321"))
        self.assertTrue(token_in_text("remove", "fix: use remove"))

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            p = troot / "c.jsonl"
            p.write_text(json.dumps({"id": "c1", "input": "x", "expected": "y", "counterexample_output": ""}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_jsonl(p)

            for idx, bad_mode in enumerate(("fuzzy", ["exact"], {"mode": "rubric"})):
                _write_skill(troot, f"bad-mode-{idx}", extra_manifest={"grading_mode": bad_mode})
                self.assertTrue(any("grading_mode" in e for e in validate_skill(f"bad-mode-{idx}", troot)))
            _write_skill(troot, "good-mode", extra_manifest={"grading_mode": "rubric"})
            self.assertEqual(validate_skill("good-mode", troot), [])

            _write_skill(troot, "no-str-json-collide", extra_manifest={"honesty_probe_input": '{"a": 1}'}, dev_input={"a": 1})
            self.assertEqual(validate_skill("no-str-json-collide", troot), [])
            _write_skill(troot, "dict-collide", extra_manifest={"honesty_probe_input": {"b": 2, "a": 1}}, dev_input={"a": 1, "b": 2})
            self.assertTrue(any("must not match any dev or heldout" in e for e in validate_skill("dict-collide", troot)))
