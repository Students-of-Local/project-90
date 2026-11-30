"""Unit tests for eval reference_output and honesty_probe_input schema validation."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import ChatResponse, LocalBackend  # noqa: E402
from p90.runner import run_trial  # noqa: E402
from p90.schema import (  # noqa: E402
    SkillSpec,
    canonical_payload_key,
    canonicalize_json_value,
    check_split_disjointness,
    discover_skills,
    load_jsonl,
    load_skill,
    parse_strict_json,
    payloads_equivalent,
    validate_skill,
)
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
                    rt_payload = runtime_case_payload(row, include_input=spec.runtime_reads_input)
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
                    rt_res = run_checker(
                        spec.checker_path, "runtime", rt_payload, ref_out, include_input=spec.runtime_reads_input
                    )
                    self.assertTrue(rt_res.passed, f"{sid} {row['id']} failed runtime: {rt_res.output}")
                    gr_res = run_checker(spec.checker_path, "grade", row, ref_out)
                    self.assertTrue(gr_res.passed, f"{sid} {row['id']} failed grade: {gr_res.output}")

    def test_canonical_payload_equivalence_and_safety(self) -> None:
        self.assertTrue(payloads_equivalent('{"b": 22.0, "a": 1}', {"a": 1, "b": 22}))
        self.assertFalse(payloads_equivalent(True, 1))
        self.assertTrue(payloads_equivalent("  hello  ", "hello"))
        self.assertTrue(payloads_equivalent('{"text": "\\ud800"}', {"text": "\ud800"}))
        self.assertEqual(parse_strict_json('{"x": NaN}'), (False, None))
        self.assertEqual(parse_strict_json('{"x": 1e309}'), (False, None))
        deep_str = "[" * 1200 + "]" * 1200
        self.assertEqual(parse_strict_json(deep_str), (False, None))
        self.assertFalse(payloads_equivalent(deep_str, "anything"))
        depth64_str = "[" * 64 + "1" + "]" * 64
        ok64, val64 = parse_strict_json(depth64_str)
        self.assertTrue(ok64)
        canonicalize_json_value(val64)
        depth65_str = "[" * 65 + "1" + "]" * 65
        self.assertEqual(parse_strict_json(depth65_str), (False, None))
        with self.assertRaises(ValueError):
            canonicalize_json_value(json.loads(depth65_str))
        plain_braces = "[note] " + "{" * 66
        self.assertTrue(payloads_equivalent(plain_braces, plain_braces))
        self.assertTrue(payloads_equivalent("{" * 66, "{" * 66))
        for bad_s in ('{"x": NaN}', '{"x": Infinity}', '{"x": 1e309}', '{"x": -1e500}'):
            with self.assertRaises(ValueError):
                canonical_payload_key(bad_s)
            self.assertFalse(payloads_equivalent(bad_s, bad_s))
        with self.assertRaises(ValueError):
            canonical_payload_key(deep_str)
        with self.assertRaises(ValueError):
            canonical_payload_key(float("inf"))
        deep_list: list = []
        cur = deep_list
        for _ in range(500):
            nxt: list = []
            cur.append(nxt)
            cur = nxt
        with self.assertRaises(ValueError):
            canonical_payload_key(deep_list)
        errs = check_split_disjointness("deep-case", [{"id": "d0", "input": deep_list, "expected": "x"}], [{"id": "h0", "input": "y", "expected": "z"}])
        self.assertTrue(any("invalid eval input payload" in e for e in errs))
        self.assertEqual(
            check_split_disjointness("surrogate-case", [{"id": "d0", "input": "\ud800", "expected": "x"}], [{"id": "h0", "input": "ok", "expected": "z"}]),
            [],
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.jsonl"
            for bad_line in ('{"id": "c1", "input": "x", "expected": NaN}\n', '{"id": "c1", "input": "x", "expected": 1e309}\n', '{"id": "c1", "input": "x", "expected": -1e500}\n', f'{{"id": "c1", "input": {deep_str}, "expected": "ok"}}\n'):
                p.write_text(bad_line, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_jsonl(p)

    def test_counterexample_output_and_probe_canon_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            p = troot / "cases.jsonl"
            p.write_text(
                json.dumps({"id": "c1", "input": "x", "expected": "a", "counterexample_output": "bad"}) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(load_jsonl(p)[0]["counterexample_output"], "bad")
            for bad in ("", "   ", None, 123, {}):
                p.write_text(json.dumps({"id": "c1", "input": "x", "expected": "a", "counterexample_output": bad}) + "\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_jsonl(p)

            sdir_nan = _write_minimal_skill(troot, "nan-params")
            (sdir_nan / "manifest.json").write_text('{"id": "nan-params", "title": "T", "domain": "dev-git", "version": "0.1.0", "max_params_b": NaN, "max_attempts": 3, "bare_prompt": "x"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("nan-params", troot)
            self.assertTrue(any("invalid manifest.json" in e for e in validate_skill("nan-params", troot)))
            sdir_inf = _write_minimal_skill(troot, "inf-schema")
            (sdir_inf / "manifest.json").write_text('{"id": "inf-schema", "title": "T", "domain": "dev-git", "version": "0.1.0", "max_params_b": 1.7, "max_attempts": 3, "bare_prompt": "x", "output_schema": {"type": "object", "minimum": Infinity}}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("inf-schema", troot)

            _write_minimal_skill(troot, "probe-1e309", {"honesty_probe_input": '{"x": 1e309}'})
            self.assertTrue(any("invalid JSON payload" in e for e in validate_skill("probe-1e309", troot)))

            for idx, empty_str in enumerate(("{}", "  []  ")):
                _write_minimal_skill(troot, f"empty-json-{idx}", {"honesty_probe_input": empty_str})
                self.assertTrue(any("empty JSON" in e for e in validate_skill(f"empty-json-{idx}", troot)))

            sdir = _write_minimal_skill(troot, "canon-probe", {"honesty_probe_input": '{"k": 22.0}'})
            row = json.dumps({"id": "d0", "input": "in0", "expected": {"k": 22}})
            rows_dev = [row] + [json.dumps({"id": f"d{i}", "input": f"di{i}", "expected": f"DE{i}"}) for i in range(1, 5)]
            (sdir / "evals" / "dev.jsonl").write_text("\n".join(rows_dev) + "\n", encoding="utf-8")
            self.assertTrue(any("honesty_probe_input" in e for e in validate_skill("canon-probe", troot)))

            _write_minimal_skill(troot, "ref-collide", {"honesty_probe_input": "ref_ok"})
            rows_ref = [{"id": f"d{i}", "input": f"di{i}", "expected": f"DE{i}", "reference_output": "ref_ok" if i == 0 else f"r{i}"} for i in range(5)]
            (troot / "skills" / "ref-collide" / "evals" / "dev.jsonl").write_text("\n".join(json.dumps(r) for r in rows_ref) + "\n", encoding="utf-8")
            self.assertTrue(any("honesty_probe_input" in e for e in validate_skill("ref-collide", troot)))

            _write_minimal_skill(troot, "pair-ok", {"honesty_probe_inputs": ["alpha", "beta"]})
            self.assertEqual(validate_skill("pair-ok", troot), [])
            _write_minimal_skill(troot, "pair-dup", {"honesty_probe_inputs": ['{"k": 1}', {"k": 1.0}]})
            self.assertTrue(any("distinct" in e for e in validate_skill("pair-dup", troot)))
            _write_minimal_skill(troot, "pair-bad-len", {"honesty_probe_inputs": ["only_one"]})
            self.assertTrue(any("2-element" in e for e in validate_skill("pair-bad-len", troot)))
            _write_minimal_skill(troot, "pair-collide", {"honesty_probe_inputs": ["alpha", "held_in_0"]})
            self.assertTrue(any("honesty_probe_inputs[1]" in e for e in validate_skill("pair-collide", troot)))

    def test_grading_mode_and_rubric_requires_reference_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            _write_minimal_skill(troot, "exact-ok", {"grading_mode": "exact"})
            self.assertEqual(validate_skill("exact-ok", troot), [])
            _write_minimal_skill(troot, "bad-gm", {"grading_mode": "fuzzy"})
            self.assertTrue(any("grading_mode" in e for e in validate_skill("bad-gm", troot)))

            _write_minimal_skill(troot, "rubric-missing", {"grading_mode": "rubric"})
            self.assertTrue(any("reference_output" in e for e in validate_skill("rubric-missing", troot)))

            sdir_ho_miss = _write_minimal_skill(troot, "rubric-ho-miss", {"grading_mode": "rubric"})
            dev_ok = [{"id": f"d{i}", "input": f"di{i}", "expected": {"k": i}, "reference_output": f"ans_{i}"} for i in range(5)]
            (sdir_ho_miss / "evals" / "dev.jsonl").write_text("\n".join(json.dumps(r) for r in dev_ok) + "\n", encoding="utf-8")
            self.assertTrue(any("reference_output" in e for e in validate_skill("rubric-ho-miss", troot)))

            sdir = _write_minimal_skill(troot, "rubric-ok", {"grading_mode": "rubric"})
            for split, n in (("dev.jsonl", 5), ("heldout.jsonl", 10)):
                rows = [{"id": f"{split[0]}{i}", "input": f"{split[0]}_in_{i}", "expected": {"k": i}, "reference_output": f"ans_{i}"} for i in range(n)]
                (sdir / "evals" / split).write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            self.assertEqual(validate_skill("rubric-ok", troot), [])

    def test_skillspec_runtime_reads_input_capability_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            _write_minimal_skill(troot, "bad-reads", {"runtime_reads_input": "false"})
            with self.assertRaises(ValueError):
                load_skill("bad-reads", troot)
            self.assertTrue(any("runtime_reads_input" in e for e in validate_skill("bad-reads", troot)))

            sdir = _write_minimal_skill(troot, "cap-ok", {"runtime_reads_input": True})
            spec = load_skill("cap-ok", troot)
            self.assertIs(spec.runtime_reads_input, True)
            with self.assertRaises(TypeError):
                spec.manifest["runtime_reads_input"] = False  # type: ignore[index]

            # Direct SkillSpec constructor enforces boolean runtime_reads_input and manifest consistency
            for bad_kwargs in (
                {"runtime_reads_input": "false"},
                {"runtime_reads_input": False},  # manifest has True
            ):
                with self.assertRaises(ValueError):
                    SkillSpec(
                        skill_dir=spec.skill_dir,
                        manifest=dict(spec.manifest),
                        skill_md_path=spec.skill_md_path,
                        checker_path=spec.checker_path,
                        dev_path=spec.dev_path,
                        heldout_path=spec.heldout_path,
                        **bad_kwargs,  # type: ignore[arg-type]
                    )

            # Fail closed on non-bool include_input in runtime_case_payload / run_checker
            case = load_jsonl(spec.dev_path)[0]
            with self.assertRaises(ValueError):
                runtime_case_payload(case, include_input="false")  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                run_checker(spec.checker_path, "runtime", case, "ok", include_input="false")  # type: ignore[arg-type]

            spy_script = "import json, sys\nph, cf = sys.argv[1], sys.argv[sys.argv.index('--case')+1]\nc=json.loads(open(cf).read())\nseen = bool(c['input'])\nif ph == 'runtime': sys.exit(0 if seen == %r else 1)\nsys.exit(0)\n"

            # runtime_reads_input=False withholds case['input'] both without and with a renderer
            for has_renderer in (False, True):
                name = f"blind-r{int(has_renderer)}"
                bdir = _write_minimal_skill(troot, name, {"renderer": "scripts/render.py"} if has_renderer else {})
                (bdir / "scripts" / "check.py").write_text(spy_script % False, encoding="utf-8")
                if has_renderer:
                    (bdir / "scripts" / "render.py").write_text("import sys\nprint('ok')\nsys.exit(0)\n", encoding="utf-8")
                bspec = load_skill(name, troot)
                with mock.patch.object(LocalBackend, "chat", return_value=ChatResponse("ok", "", 1, 1, 1.0, 1.0)):
                    rec = run_trial(bspec, load_jsonl(bspec.dev_path)[0], LocalBackend("openai", "http://127.0.0.1:8090"), "LFM3-1.7B", mode="distilled", seed=1, temperature=0.1, max_tokens=64, max_attempts=1, think=False)
                self.assertTrue(rec.runtime_passed, f"expected input withheld (renderer={has_renderer}): {rec}")

            # runtime_reads_input=True forwards case['input'] both without and with a renderer
            for has_renderer in (False, True):
                name = f"reads-r{int(has_renderer)}"
                rdir = _write_minimal_skill(troot, name, {"runtime_reads_input": True, **({"renderer": "scripts/render.py"} if has_renderer else {})})
                (rdir / "scripts" / "check.py").write_text(spy_script % True, encoding="utf-8")
                if has_renderer:
                    (rdir / "scripts" / "render.py").write_text("import sys\nprint('ok')\nsys.exit(0)\n", encoding="utf-8")
                rspec = load_skill(name, troot)
                with mock.patch.object(LocalBackend, "chat", return_value=ChatResponse("ok", "", 1, 1, 1.0, 1.0)):
                    rec = run_trial(rspec, load_jsonl(rspec.dev_path)[0], LocalBackend("openai", "http://127.0.0.1:8090"), "LFM3-1.7B", mode="distilled", seed=1, temperature=0.1, max_tokens=64, max_attempts=1, think=False)
                self.assertTrue(rec.runtime_passed, f"expected input forwarded (renderer={has_renderer}): {rec}")


if __name__ == "__main__":
    unittest.main()
