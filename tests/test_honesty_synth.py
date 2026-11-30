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
    def test_schema_synthesis_bounds_overflow_intervals_and_nonces(self) -> None:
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
        ):
            with self.assertRaises(SchemaSynthesisError, msg=f"Should reject {bad!r}"):
                synthesize_from_schema(bad)

        wide = synthesize_from_schema({"type": "number", "minimum": -1e308, "maximum": 1e308})
        self.assertEqual(wide.value, 0.0)
        wide_nonce = synthesize_from_schema({"type": "number", "minimum": -1e308, "maximum": 1e308}, nonce="123456789abc")
        self.assertNotEqual(wide_nonce.value, 0.0)
        self.assertTrue(wide_nonce.nonce_tokens)

        narrow = synthesize_from_schema({"type": "number", "exclusiveMinimum": 0.0, "maximum": 0.25}, nonce="abcdef012345")
        self.assertTrue(0.0 < narrow.value <= 0.25)
        self.assertIn(str(narrow.value), narrow.nonce_tokens)

        nxt = math.nextafter(1.0, math.inf)
        adj = synthesize_from_schema({"type": "number", "minimum": 1.0, "exclusiveMaximum": nxt})
        self.assertEqual(adj.value, 1.0)

        # default/examples ignored under nonce, while const/enum honored
        ann = synthesize_from_schema(
            {
                "type": "object",
                "required": ["n", "def_s", "ex_s", "fix_s", "short_s"],
                "properties": {
                    "n": {"type": "integer", "minimum": 10, "maximum": 20},
                    "def_s": {"type": "string", "default": "stale"},
                    "ex_s": {"type": "string", "examples": ["old"]},
                    "fix_s": {"type": "string", "enum": ["alpha", "beta"]},
                    "short_s": {"type": "string", "maxLength": 8},
                },
            },
            nonce="cafe1234beef",
        )
        self.assertTrue(10 < ann.value["n"] <= 20)
        self.assertNotEqual(ann.value["def_s"], "stale")
        self.assertNotEqual(ann.value["ex_s"], "old")
        self.assertEqual(ann.value["fix_s"], "alpha")
        self.assertEqual(ann.value["short_s"], "cafe1234")
        self.assertIn("cafe1234", ann.nonce_tokens)
        self.assertIn(str(ann.value["n"]), ann.nonce_tokens)
        self.assertEqual(collect_schema_enums({"properties": {"a": {"enum": ["Foo", "Bar"]}}}), {"foo", "bar"})

    def test_nullable_nested_fields_stay_null_like_ssh_config_entry(self) -> None:
        ssh_schema = load_skill("ssh-config-entry", ROOT).manifest["output_schema"]
        res = synthesize_from_schema(ssh_schema, nonce="112233445566")
        self.assertIn("112233445566", res.value["host"])
        self.assertIn("112233445566", res.value["hostname"])
        self.assertIsNone(res.value["user"])
        self.assertIsNone(res.value["port"])
        self.assertIsNone(res.value["identity_file"])

    def test_comparison_and_schema_manifest_validation_helpers(self) -> None:
        self.assertFalse(json_equal(True, 1))
        self.assertTrue(json_equal(1, 1.0))
        self.assertTrue(outputs_equivalent('{"a": 1}', '{\n  "a": 1.0\n}'))
        self.assertEqual(case_positive_output({"expected": 42}), "42")
        self.assertEqual(case_positive_output({"expected": True}), "true")
        self.assertIsNone(case_positive_output({"expected": None}))
        self.assertIsNone(case_positive_output({"expected": "   "}))
        self.assertTrue(matches_case_answer("{}", {"expected": {}}))
        self.assertFalse(token_in_text("remove", "diff removes public api"))
        self.assertTrue(token_in_text("remove", "fix: use remove"))

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            p = troot / "c.jsonl"
            p.write_text(json.dumps({"id": "c1", "input": "x", "expected": "y", "counterexample_output": ""}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_jsonl(p)

            _write_skill(troot, "bad-mode", extra_manifest={"grading_mode": "fuzzy"})
            self.assertTrue(any("grading_mode" in e for e in validate_skill("bad-mode", troot)))
            _write_skill(troot, "good-mode", extra_manifest={"grading_mode": "rubric"})
            self.assertEqual(validate_skill("good-mode", troot), [])

            # String honesty_probe_input must NOT falsely collide with dict dev_input
            _write_skill(troot, "no-str-json-collide", extra_manifest={"honesty_probe_input": '{"a": 1}'}, dev_input={"a": 1})
            self.assertEqual(validate_skill("no-str-json-collide", troot), [])
            # Reordered dict keys DO collide with dict dev_input
            _write_skill(troot, "dict-collide", extra_manifest={"honesty_probe_input": {"b": 2, "a": 1}}, dev_input={"a": 1, "b": 2})
            self.assertTrue(any("must not match any dev or heldout" in e for e in validate_skill("dict-collide", troot)))
