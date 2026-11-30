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
        "id": skill_id, "title": "Test", "domain": "dev-git", "version": "0.1.0",
        "max_params_b": 1.7, "max_attempts": 3, "bare_prompt": "Return answer.",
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
        d12: dict = {"type": "string"}
        for _ in range(12):
            d12 = {"type": "object", "required": ["x"], "properties": {"x": d12}}
        d13 = {"type": "object", "required": ["x"], "properties": {"x": d12}}
        self.assertIsNotNone(synthesize_sample(d12))

        wide_128 = {"type": "object", "properties": {f"k{i}": {"type": "string"} for i in range(127)}}
        wide_129 = {"type": "object", "properties": {f"k{i}": {"type": "string"} for i in range(128)}}
        self.assertEqual(len(synthesize_sample(wide_128)), 127)

        for bad in (
            False, d13, wide_129,
            {"$ref": "#/$defs/Port"}, {"$dynamicRef": "#meta"}, {"allOf": [{"type": "integer"}]},
            {"anyOf": [{"type": "string"}]}, {"oneOf": [{"type": "string"}]},
            {"type": "string", "pattern": "^[0-9]{4}$"}, {"type": "integer", "multipleOf": 5},
            {"type": "array", "uniqueItems": True, "items": {"type": "string"}},
            {"type": "array", "items": {"$ref": "#/$defs/X"}},
            {"type": ["object", "null"], "properties": {"x": {"$ref": "#/$defs/X"}}},
            {"type": "number", "exclusiveMinimum": 0.0},
            {"type": "object", "required": ["a"], "dependentRequired": {"a": ["b"]}},
            {"type": "object", "required": ["x"], "unevaluatedProperties": False},
            {"type": None}, {"type": "bogus"}, {"type": ["boolean", "string"]},
            {"type": "string", "format": "ipv4"}, {"type": "string", "format": "date", "minLength": 15},
            {"type": "object", "properties": ["a"]}, {"type": "object", "required": [123]},
            {"type": "object", "additionalProperties": False, "const": {"a": 1}},
            {"type": "object", "required": ["missing"], "properties": {}, "additionalProperties": False},
            {"type": "object", "const": {"a": "bad"}, "properties": {"a": {"type": "integer"}}},
            {"type": "array", "const": [1], "items": {"type": "string"}},
            {"type": "string", "enum": []}, {"type": "string", "const": "a", "enum": ["b"]},
            {"const": float("nan"), "minimum": 10}, {"type": "integer", "minimum": 10, "const": 5},
            {"type": "integer", "minimum": 10, "enum": [5, 8]}, {"type": "integer", "minimum": 10**400},
            {"type": "integer", "minimum": 0.5, "maximum": 0.8},
            {"type": "number", "minimum": 9007199254740993, "maximum": 9007199254740992},
        ):
            with self.assertRaises(SchemaSynthesisError, msg=f"Should reject {bad!r}"):
                synthesize_sample(bad)

        ap = synthesize_sample({"type": "object", "required": ["port"], "additionalProperties": {"type": "integer", "minimum": 7}})
        self.assertEqual(ap, {"port": 7})

    def test_valid_variants_boundaries_and_real_renderers(self) -> None:
        self.assertEqual(synthesize_sample({"type": "number", "minimum": -1e308, "maximum": 1e308}, variant=0), -1e308)
        self.assertEqual(synthesize_sample({"type": "number", "minimum": -1e308, "maximum": 1e308}, variant=1), 0.0)
        self.assertGreaterEqual(synthesize_sample({"type": "number", "minimum": 2**53 + 1}), 2**53 + 1)

        # Distinct variants for nullable pairs, arrays without minItems, and formats
        self.assertIsNone(synthesize_sample({"type": ["string", "null"]}, variant=0))
        self.assertEqual(synthesize_sample({"type": ["string", "null"]}, variant=1), "beta-2")
        self.assertEqual(synthesize_sample({"type": "array", "items": {"type": "string"}}, variant=0), [])
        self.assertEqual(synthesize_sample({"type": "array", "items": {"type": "string"}}, variant=1), ["beta-2"])
        self.assertNotEqual(synthesize_sample({"type": "string", "format": "date"}, variant=0), synthesize_sample({"type": "string", "format": "date"}, variant=1))

        b0 = synthesize_sample(load_skill("branch-name-gen", ROOT).manifest["output_schema"], variant=0)
        b1 = synthesize_sample(load_skill("branch-name-gen", ROOT).manifest["output_schema"], variant=1)
        rb0 = run_renderer(load_skill("branch-name-gen", ROOT).renderer_path, json.dumps(b0), skill_id="branch-name-gen")
        rb1 = run_renderer(load_skill("branch-name-gen", ROOT).renderer_path, json.dumps(b1), skill_id="branch-name-gen")
        self.assertTrue(rb0.passed and rb1.passed and rb0.output.strip() != rb1.output.strip())

        s0 = synthesize_sample(load_skill("ssh-config-entry", ROOT).manifest["output_schema"], variant=0)
        rs0 = run_renderer(load_skill("ssh-config-entry", ROOT).renderer_path, json.dumps(s0), skill_id="ssh-config-entry")
        self.assertTrue(rs0.passed, rs0.output)

    def test_collect_schema_enums_reachability_depth_and_nodes(self) -> None:
        d12: dict = {"const": "KeepMe"}
        for _ in range(12):
            d12 = {"additionalProperties": d12}
        d13 = {"additionalProperties": d12}
        self.assertEqual(collect_schema_enums(d12), {"keepme"})
        self.assertEqual(collect_schema_enums(d13), set())

        wide_e = {"type": "object", "properties": {f"k{i}": {"const": f"v{i}"} for i in range(128)}}
        self.assertEqual(len(collect_schema_enums(wide_e)), 127)

        enums = collect_schema_enums({
            "type": "object",
            "properties": {
                "a": {"type": "string", "enum": ["Alpha", "Beta"], "default": {"enum": ["leaked"]}},
                "arr": {"type": "array", "items": {"enum": ["ItemVal"]}},
                "role": {"$ref": "#/$defs/Role"},
            },
            "anyOf": [{"properties": {"mode": {"const": "TCP"}}}],
            "if": {"const": "IfCond"},
            "then": {"const": "ThenVal"},
            "$defs": {"Role": {"enum": ["Admin"]}, "Unused": {"enum": ["Smuggled"]}},
            "not": {"enum": ["Forbidden"]},
            "x_extra": {"enum": ["Secret"]},
        })
        self.assertEqual(enums, {"alpha", "beta", "itemval", "tcp", "thenval", "admin"})
        self.assertEqual(collect_schema_enums({"type": "object", "then": {"enum": ["Orphan"]}}), set())

    def test_comparisons_boundaries_and_schema_manifest_guards(self) -> None:
        deep_list: list = [1]
        for _ in range(500):
            deep_list = [deep_list]
        self.assertTrue(json_equal(deep_list, deep_list))
        s500 = "[" * 500 + "]" * 500
        self.assertTrue(outputs_equivalent(s500, s500.replace("[", "[ ")))
        self.assertFalse(outputs_equivalent("[" * 1000 + "]" * 1000, '{"a": 1}'))
        self.assertFalse(outputs_equivalent("[NaN]", "[ NaN ]"))
        self.assertFalse(json_equal(True, 1))
        self.assertTrue(json_equal(1, 1.0))

        self.assertEqual(case_positive_output({"expected": 42}), "42")
        self.assertEqual(case_positive_output({"expected": True}), "true")
        self.assertIsNone(case_positive_output({"expected": None}))
        self.assertTrue(matches_case_answer("{}", {"expected": {}}))
        self.assertFalse(matches_case_answer("null", {"expected": None, "reference_output": "ok"}))
        self.assertFalse(matches_case_answer('{"type": "feat"}', {"reference_output": "feat(a): b", "expected": {"type": "feat"}}))
        self.assertFalse(matches_case_answer('"ok"', {"expected": "ok"}))
        self.assertFalse(token_in_text("remove", "removePublic"))
        self.assertFalse(token_in_text("-4321", "build-4321"))
        self.assertTrue(token_in_text("remove", "fix: use remove"))

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            p = troot / "c.jsonl"
            p.write_text(json.dumps({"id": "c1", "input": "x", "expected": "y", "counterexample_output": "bad"}) + "\n", encoding="utf-8")
            self.assertEqual(load_jsonl(p)[0]["counterexample_output"], "bad")
            for bad_cx in ("", 123):
                p.write_text(json.dumps({"id": "c1", "input": "x", "expected": "y", "counterexample_output": bad_cx}) + "\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_jsonl(p)

            for idx, bad_mode in enumerate(("fuzzy", ["exact"], {"mode": "rubric"})):
                _write_skill(troot, f"bad-mode-{idx}", extra_manifest={"grading_mode": bad_mode})
                self.assertTrue(any("grading_mode" in e for e in validate_skill(f"bad-mode-{idx}", troot)))
            _write_skill(troot, "good-mode", extra_manifest={"grading_mode": "rubric"})
            self.assertEqual(validate_skill("good-mode", troot), [])

            _write_skill(troot, "no-str-json-collide", extra_manifest={"honesty_probe_input": '{"a": 1}'}, dev_input={"a": 1})
            self.assertEqual(validate_skill("no-str-json-collide", troot), [])
            _write_skill(troot, "exp-collide", extra_manifest={"honesty_probe_input": "D_0"})
            self.assertTrue(any("must not match any dev or heldout" in e for e in validate_skill("exp-collide", troot)))
