"""Unit tests for bounded schema probe synthesis and honesty comparison helpers."""
from __future__ import annotations

import json
import math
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
    synthesize_from_schema,
    token_in_text,
)
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402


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
    def test_schema_synthesis_bounds_overflow_intervals_and_combinators(self) -> None:
        deep: dict = {"type": "string"}
        for _ in range(14):
            deep = {"type": "object", "required": ["x"], "properties": {"x": deep}}
        for bad in (
            deep,
            {"type": "array", "minItems": 1_000_000_000},
            {"type": "string", "minLength": 2_000_000_000},
            {"type": "integer", "minimum": 10**400},
            {"type": "integer", "minimum": 0.5, "maximum": 0.8},
            {"type": "number", "exclusiveMinimum": 1.0, "maximum": 1.0},
            {"type": []},
            {"type": "bogus"},
            {"type": 123},
            {"type": ["unknown"]},
        ):
            with self.assertRaises(SchemaSynthesisError, msg=f"Should reject {bad!r}"):
                synthesize_from_schema(bad)

        # Explicit type='string' with stray 'properties' must still synthesize string
        self.assertEqual(synthesize_from_schema({"type": "string", "properties": {"a": {"type": "integer"}}}).value, "sample-1")

        wide = synthesize_from_schema({"type": "number", "minimum": -1e308, "maximum": 1e308})
        self.assertEqual(wide.value, 0.0)
        subnormal = synthesize_from_schema({"type": "number", "minimum": 5e-324, "maximum": 1.5e-323}, nonce="0000")
        self.assertTrue(5e-324 <= subnormal.value <= 1.5e-323)
        adj = synthesize_from_schema({"type": "number", "minimum": 1.0, "exclusiveMaximum": math.nextafter(1.0, math.inf)})
        self.assertEqual(adj.value, 1.0)
        narrow = synthesize_from_schema({"type": "number", "exclusiveMinimum": 0.0, "maximum": 0.25}, nonce="probe-1")
        self.assertTrue(0.0 < narrow.value <= 0.25)

        # Numeric nonce_tokens distinctiveness: [0, 1] and 1e20 must not emit zero-entropy/constant tokens
        self.assertEqual(synthesize_from_schema({"type": "integer", "minimum": 0, "maximum": 1}, nonce="cafe1234beef").nonce_tokens, ())
        self.assertGreaterEqual(synthesize_from_schema({"type": "integer", "minimum": 0}, nonce="0000cafe1234").value, 1000)
        ulp_res = synthesize_from_schema({"type": "number", "minimum": 1e20}, nonce="cafe1234beef")
        self.assertGreater(ulp_res.value, 1e20)
        self.assertTrue(ulp_res.nonce_tokens)

        # Parent + anyOf/oneOf merges parent properties & bounds, falling back across unsatisfiable branch
        comb = synthesize_from_schema(
            {"type": "object", "properties": {"a": {"type": "integer", "minimum": 10}, "b": {"type": "string"}}, "anyOf": [{"required": ["a"]}, {"required": ["b"]}]},
            nonce="tok-99",
        )
        self.assertIsInstance(comb.value, dict)
        self.assertIn("a", comb.value)
        int_fb = synthesize_from_schema({"type": "integer", "minimum": 10, "oneOf": [{"maximum": 5}, {"maximum": 30}]})
        self.assertEqual(int_fb.value, 10)

        # Short string minLength/maxLength padding keeps token_in_text boundary intact
        padded = synthesize_from_schema({"type": "string", "minLength": 14, "maxLength": 16}, nonce="123456789abc")
        self.assertEqual(padded.value, "123456789abc-a")
        self.assertTrue(token_in_text(padded.nonce_tokens[0], padded.value))

        # Enum prioritized over default without nonce; default/examples ignored under nonce
        self.assertEqual(synthesize_from_schema({"type": "string", "default": "stale", "enum": ["alpha", "beta"]}).value, "alpha")
        ex_ign = synthesize_from_schema({"type": "string", "examples": ["old"]}, nonce="probe-1")
        self.assertNotEqual(ex_ign.value, "old")

        # Deeply nested / non-schema enum annotations ignored by collect_schema_enums
        deep_enum: dict = {"enum": ["safe"]}
        for _ in range(15):
            deep_enum = {"additionalProperties": deep_enum}
        enums = collect_schema_enums({
            "type": "object",
            "properties": {"a": {"type": "string", "default": {"enum": ["leaked"]}}},
            "x_extra": {"enum": ["secret"]},
            "nested": deep_enum,
        })
        self.assertEqual(enums, set())

    def test_nullable_two_pass_and_ssh_config_entry(self) -> None:
        ssh_schema = load_skill("ssh-config-entry", ROOT).manifest["output_schema"]
        res = synthesize_from_schema(ssh_schema, nonce="112233445566")
        self.assertIn("112233445566", res.value["host"])
        self.assertIsNone(res.value["user"])
        self.assertIsNone(res.value["port"])
        self.assertIsNone(res.value["identity_file"])

        # Enum + nullable object triggers pass 2 so nonce is still injected cleanly
        opt_obj = {
            "type": "object",
            "required": ["verdict", "reason"],
            "properties": {"verdict": {"type": "string", "enum": ["pass", "fail"]}, "reason": {"type": ["string", "null"]}},
        }
        res_opt = synthesize_from_schema(opt_obj, nonce="cafe1234beef")
        self.assertIn("cafe1234beef", res_opt.value["reason"])
        self.assertEqual(res_opt.nonce_tokens, ("cafe1234beef",))

    def test_comparison_and_schema_manifest_validation_helpers(self) -> None:
        self.assertFalse(json_equal(True, 1))
        self.assertTrue(json_equal(1, 1.0))
        self.assertTrue(outputs_equivalent('{"a": 1}', '{\n  "a": 1.0\n}'))
        self.assertEqual(case_positive_output({"expected": 42}), "42")
        self.assertEqual(case_positive_output({"expected": True}), "true")
        self.assertIsNone(case_positive_output({"expected": None}))
        self.assertIsNone(case_positive_output({"expected": "   "}))
        self.assertTrue(matches_case_answer("{}", {"expected": {}}))
        self.assertFalse(matches_case_answer("null", {"expected": None, "reference_output": "ok"}))
        self.assertFalse(matches_case_answer("", {"expected": "   ", "reference_output": "ok"}))
        self.assertTrue(matches_case_answer('{"a": 1}', {"reference_output": "Host prod", "expected": '{"a":1}'}))
        self.assertFalse(matches_case_answer('"ok"', {"expected": "ok"}))
        self.assertFalse(token_in_text("remove", "removePublic"))
        self.assertFalse(token_in_text("CAFE1234", "xCAFE1234"))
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
