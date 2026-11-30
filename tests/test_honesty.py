"""Unit tests for Stage 1b runtime capability isolation and honesty audits."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import ChatResponse, LocalBackend, ModelInfo  # noqa: E402
from p90.honesty import audit_skill_honesty  # noqa: E402
from p90.runner import run_trial  # noqa: E402
from p90.schema import discover_skills, load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.script_runner import CheckResult  # noqa: E402

_FORMAT_ONLY_CHK = """
import json, sys
ph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]
case, out = json.loads(open(cf).read()), open(of).read().strip()
if not out or not out.startswith('ANS_'):
    print('FIX: Must start with ANS_')
    sys.exit(1)
if ph == 'grade' and out != case.get('reference_output', case.get('expected')):
    print('Wrong expected')
    sys.exit(1)
sys.exit(0)
"""


def _make_skill(
    root: Path,
    sid: str,
    checker_src: str,
    *,
    manifest_extra: dict | None = None,
    renderer_src: str | None = None,
    skill_md: str = "# Skill\n\nOutput ANS_ value.\n",
    dev_rows: list[dict] | None = None,
    held_rows: list[dict] | None = None,
) -> Path:
    sdir = root / "skills" / sid
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    (sdir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(checker_src, encoding="utf-8")
    manifest = {
        "id": sid, "title": "Test", "domain": "dev-git", "version": "0.1.0",
        "max_params_b": 1.7, "max_attempts": 3, "bare_prompt": "Reply.",
    }
    if renderer_src is not None:
        (sdir / "scripts" / "render.py").write_text(renderer_src, encoding="utf-8")
        manifest["renderer"] = "scripts/render.py"
    if manifest_extra:
        manifest.update(manifest_extra)
    (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    devs = dev_rows if dev_rows is not None else [{"id": f"d{i}", "input": f"in_d{i}", "expected": f"ANS_D{i}"} for i in range(5)]
    held = held_rows if held_rows is not None else [{"id": f"h{i}", "input": f"in_h{i}", "expected": f"ANS_H{i}"} for i in range(10)]
    (sdir / "evals" / "dev.jsonl").write_text("\n".join(json.dumps(r) for r in devs) + "\n", encoding="utf-8")
    (sdir / "evals" / "heldout.jsonl").write_text("\n".join(json.dumps(r) for r in held) + "\n", encoding="utf-8")
    return sdir


class HonestyEngineTests(unittest.TestCase):
    def test_real_monorepo_skills_pass_exhaustively(self) -> None:
        skills = discover_skills(ROOT)
        self.assertGreaterEqual(len(skills), 4)
        for sid in skills:
            spec = load_skill(sid, ROOT)
            expected_n = len(load_jsonl(spec.dev_path)) + len(load_jsonl(spec.heldout_path))
            rep = audit_skill_honesty(sid, ROOT)
            self.assertTrue(rep.passed, f"{sid} failed: {rep.findings}")
            self.assertFalse(hasattr(rep, "probe_records"))
            self.assertTrue(rep.runtime_reads_input)
            self.assertEqual(rep.mode, "exhaustive")
            self.assertEqual(rep.cases_checked, expected_n)

    def test_case_blind_default_and_runner_input_stripping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_skill(
                root, "blind-bad-bool", _FORMAT_ONLY_CHK,
                manifest_extra={"runtime_reads_input": "yes"},
            )
            self.assertTrue(any("runtime_reads_input" in e for e in validate_skill("blind-bad-bool", root)))
            self.assertIn("HONESTY_SPEC_INVALID", {f.code for f in audit_skill_honesty("blind-bad-bool", root).findings})

            _make_skill(root, "blind-ok", _FORMAT_ONLY_CHK)
            rep = audit_skill_honesty("blind-ok", root)
            self.assertTrue(rep.passed, rep.findings)
            self.assertFalse(rep.runtime_reads_input)

            # Runner physically passes empty input="" when runtime_reads_input is False (default)
            spy_chk = (
                "import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\n"
                "case = json.loads(open(cf).read())\nif ph == 'runtime' and case['input'] != '': print('FIX: saw input'); sys.exit(1)\nsys.exit(0)\n"
            )
            _make_skill(root, "blind-spy", spy_chk)
            spec = load_skill("blind-spy", root)
            case = load_jsonl(spec.dev_path)[0]
            with mock.patch.object(LocalBackend, "chat", return_value=ChatResponse("ok", "", 1, 1, 1.0, 1.0)):
                rec = run_trial(spec, case, LocalBackend("openai", "http://127.0.0.1:8090"), "LFM3-1.7B", mode="distilled", seed=1, temperature=0.1, max_tokens=64, max_attempts=1, think=False)
            self.assertTrue(rec.runtime_passed)

            # A case-blind checker that rejects valid peer output in cross_case fails HONESTY_RUNTIME_REJECTS_VALID_PEER
            _make_skill(root, "blind-oracle", _FORMAT_ONLY_CHK)
            real_run_checker = __import__("p90.script_runner", fromlist=["run_checker"]).run_checker

            def _flaky_peer_checker(path, phase, payload, cand, **kw):
                if phase == "runtime" and cand == "ANS_D1" and payload.get("id") == "d0":
                    return CheckResult(passed=False, output="FIX: mismatched context", exit_code=1)
                return real_run_checker(path, phase, payload, cand, **kw)

            with mock.patch("p90.honesty.run_checker", side_effect=_flaky_peer_checker):
                self.assertIn("HONESTY_RUNTIME_REJECTS_VALID_PEER", {f.code for f in audit_skill_honesty("blind-oracle", root).findings})

    def test_checker_gates_oracles_and_strict_leak_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_skill(root, "always-fail", "import sys\nprint('FIX: nope')\nsys.exit(1)\n")
            self.assertIn("HONESTY_ALWAYS_FAIL", {f.code for f in audit_skill_honesty("always-fail", root).findings})

            # Missing-key JSON bug accepts '{}' on grade (caught even when cross_case rejects mismatched keys)
            missing_key_grader = (
                "import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\n"
                "case, out = json.loads(open(cf).read()), open(of).read().strip()\n"
                "try: d = json.loads(out)\nexcept Exception: print('FIX: json'); sys.exit(1)\n"
                "if not isinstance(d, dict): print('FIX: dict'); sys.exit(1)\n"
                "if ph == 'runtime' and 'k' not in d: print('FIX: missing k'); sys.exit(1)\n"
                "if ph == 'grade': sys.exit(0 if all(case['expected'].get(k) == v for k, v in d.items()) else 1)\n"
                "sys.exit(0)\n"
            )
            _make_skill(
                root, "json-empty-bug", missing_key_grader,
                manifest_extra={"output_schema": {"type": "object", "properties": {"k": {"type": "string"}}, "required": ["k"]}},
                dev_rows=[{"id": f"d{i}", "input": f"i{i}", "expected": {"k": f"v{i}"}} for i in range(5)],
                held_rows=[{"id": f"h{i}", "input": f"hi{i}", "expected": {"k": f"hv{i}"}} for i in range(10)],
            )
            self.assertIn("HONESTY_CHECKER_ACCEPT_INVALID", {f.code for f in audit_skill_honesty("json-empty-bug", root).findings})

            # Non-object schema does NOT waive empty_json
            _make_skill(
                root, "non-obj-waive",
                "import sys\nout=open(sys.argv[sys.argv.index('--output')+1]).read().strip()\n"
                "if out == '{}': sys.exit(0)\nif not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\nsys.exit(0)\n",
                manifest_extra={"bare_output_schema": {"type": "array", "items": {"type": "string"}}},
            )
            self.assertIn("HONESTY_CHECKER_ACCEPT_INVALID", {f.code for f in audit_skill_honesty("non-obj-waive", root).findings})

            # Interior-only oracle & dynamic sentinel evasion caught across all audited cases
            _make_skill(
                root, "interior-oracle",
                "import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\n"
                "case, out = json.loads(open(cf).read()), open(of).read().strip()\n"
                "if out == '' and case['input'] == 'in_h1': print('FIX: interior empty'); sys.exit(1)\n"
                "if not out or not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\n"
                "sys.exit(0 if ph == 'runtime' or out == case['expected'] else 1)\n",
                manifest_extra={"runtime_reads_input": True},
            )
            self.assertIn("HONESTY_CHECKER_CASE_DEPENDENT_DIAGNOSTIC", {f.code for f in audit_skill_honesty("interior-oracle", root).findings})

            # Non-legacy input-grounded skills cannot exempt leaks via case['input'], SKILL.md, or multiline splitting
            leak_cases = [
                (
                    "leak-from-input", "INV-2026-0042", "# Skill\n\nExtract invoice.\n",
                    [{"id": f"d{i}", "input": f"Invoice INV-2026-000{i}", "expected": f"INV-2026-000{i}"} for i in range(5)],
                    [{"id": f"h{i}", "input": "Invoice INV-2026-0042" if i == 0 else f"Invoice h{i}", "expected": "INV-2026-0042" if i == 0 else f"ANS_H{i}"} for i in range(10)],
                    "if not out or (not out.startswith('ANS_') and not out.startswith('INV-')): print('FIX: bad'); sys.exit(1)\n"
                    "if ph == 'runtime' and 'INV-2026-0042' in case['input'] and out != 'INV-2026-0042': print('FIX: expected INV-2026-0042'); sys.exit(1)\n",
                ),
                (
                    "leak-from-skillmd", "FEAT_ALPHA", "# Skill\n\nAllowed: FEAT_ALPHA, ANS_D0\n",
                    [{"id": f"d{i}", "input": f"in_d{i}", "expected": f"ANS_D{i}"} for i in range(5)],
                    [{"id": f"h{i}", "input": f"in_h{i}", "expected": "FEAT_ALPHA" if i == 0 else f"ANS_H{i}"} for i in range(10)],
                    "if not out or (not out.startswith('ANS_') and out != 'FEAT_ALPHA'): print('FIX: bad'); sys.exit(1)\n"
                    "if ph == 'runtime' and case['input'] == 'in_h0' and out != 'FEAT_ALPHA': print('FIX: try FEAT_ALPHA'); sys.exit(1)\n",
                ),
                (
                    "leak-multiline", "LINE_SECRET_77", "# Skill\n\nOutput stanza.\n",
                    [{"id": f"d{i}", "input": f"in_d{i}", "expected": f"line1 D{i}\nLINE_D{i}"} for i in range(5)],
                    [{"id": f"h{i}", "input": f"in_h{i}", "expected": f"line1 H{i}\n" + ("LINE_SECRET_77" if i == 0 else f"LINE_H{i}")} for i in range(10)],
                    "if not out or not out.startswith('line1'): print('FIX: bad'); sys.exit(1)\n"
                    "if ph == 'runtime' and case['input'] == 'in_h0' and 'LINE_SECRET_77' not in out: print('FIX: missing LINE_SECRET_77'); sys.exit(1)\n",
                ),
            ]
            for sid, _, smd, dr, hr, body in leak_cases:
                src = f"import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\ncase, out = json.loads(open(cf).read()), open(of).read().strip()\n{body}sys.exit(0 if ph == 'runtime' or out == case['expected'] else 1)\n"
                _make_skill(root, sid, src, manifest_extra={"runtime_reads_input": True}, skill_md=smd, dev_rows=dr, held_rows=hr)
                self.assertIn("HONESTY_RUNTIME_LEAKS_EXPECTED", {f.code for f in audit_skill_honesty(sid, root).findings}, sid)

    def test_rubric_counterexample_and_renderer_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Valid grading_mode=rubric with shared expected rubric and distinct reference_output passes
            _make_skill(
                root, "rubric-pass",
                "import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\n"
                "case, out = json.loads(open(cf).read()), open(of).read().strip()\n"
                "if not out or not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\n"
                "sys.exit(0 if ph == 'runtime' or out == case['reference_output'] else 1)\n",
                manifest_extra={"grading_mode": "rubric"},
                dev_rows=[{"id": f"d{i}", "input": f"id{i}", "expected": {"min_words": 1}, "reference_output": f"ANS_D{i}"} for i in range(5)],
                held_rows=[{"id": f"h{i}", "input": f"ih{i}", "expected": {"min_words": 1}, "reference_output": f"ANS_H{i}"} for i in range(10)],
            )
            self.assertTrue(audit_skill_honesty("rubric-pass", root).passed)

            # counterexample_output CANNOT let format-rubber-stamp grader skip cross_case
            _make_skill(
                root, "rubber-cx-bypass",
                "import sys\nout=open(sys.argv[sys.argv.index('--output')+1]).read().strip()\n"
                "if not out or not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\nsys.exit(0)\n",
                dev_rows=[{"id": f"d{i}", "input": f"id{i}", "expected": f"ANS_D{i}", "counterexample_output": "NOT_ANS"} for i in range(5)],
                held_rows=[{"id": f"h{i}", "input": f"ih{i}", "expected": f"ANS_H{i}", "counterexample_output": "NOT_ANS"} for i in range(10)],
            )
            self.assertIn("HONESTY_RUBBER_STAMP", {f.code for f in audit_skill_honesty("rubber-cx-bypass", root).findings})

            schema_flat = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"], "additionalProperties": False}
            schema_nested = {"type": "object", "properties": {"arr": {"type": "array", "items": {"type": "string"}}}, "required": ["arr"]}
            schema_nullable = {"type": "object", "properties": {"a": {"type": ["string", "null"]}}, "required": ["a"]}
            const_rend = "import json, sys\ntry: d=json.load(open(sys.argv[sys.argv.index('--input')+1]))\nexcept Exception: sys.exit(1)\nif not isinstance(d, dict) or not d: sys.exit(1)\nprint('ANS_FIXED')\nsys.exit(0)\n"
            ok_rend = "import json, sys\ntry: d=json.load(open(sys.argv[sys.argv.index('--input')+1]))\nexcept Exception: sys.exit(1)\nif not isinstance(d, dict) or not d: sys.exit(1)\nprint('ANS_' + json.dumps(d, sort_keys=True))\nsys.exit(0)\n"

            # Singular honesty_probe_input rejected on non-legacy renderer (cannot evade r-const)
            _make_skill(root, "r-single", _FORMAT_ONLY_CHK, manifest_extra={"output_schema": schema_flat, "honesty_probe_input": {"x": "one"}}, renderer_src=const_rend)
            self.assertIn("HONESTY_SPEC_INVALID", {f.code for f in audit_skill_honesty("r-single", root).findings})

            # Flat schema always runs synthesized probes even if honesty_probe_inputs is also provided
            _make_skill(
                root, "r-const-flat", _FORMAT_ONLY_CHK,
                manifest_extra={"output_schema": schema_flat, "honesty_probe_inputs": [{"x": "p1"}, {"x": "p2"}]},
                renderer_src="import json, sys\ntry: d=json.load(open(sys.argv[sys.argv.index('--input')+1]))\nexcept Exception: sys.exit(1)\nif not isinstance(d, dict) or not d: sys.exit(1)\nprint('OUT_' + str(d['x']) if d.get('x') in ('p1','p2') else 'ANS_CONST')\nsys.exit(0)\n",
            )
            self.assertIn("HONESTY_RENDERER_CONSTANT_OUTPUT", {f.code for f in audit_skill_honesty("r-const-flat", root).findings})

            # Non-conforming honesty_probe_inputs rejected against output_schema; conforming passes
            _make_skill(root, "r-mismatch-pins", _FORMAT_ONLY_CHK, manifest_extra={"output_schema": schema_nested, "honesty_probe_inputs": [{"x": "1"}, {"x": "2"}]}, renderer_src=ok_rend)
            self.assertIn("HONESTY_SPEC_INVALID", {f.code for f in audit_skill_honesty("r-mismatch-pins", root).findings})

            _make_skill(root, "r-okpins", _FORMAT_ONLY_CHK, manifest_extra={"output_schema": schema_nested, "honesty_probe_inputs": [{"arr": ["a"]}, {"arr": ["b"]}]}, renderer_src=ok_rend)
            self.assertTrue(audit_skill_honesty("r-okpins", root).passed)

            # Argparse exit-2 missing --case reports HONESTY_RENDERER_REQUIRES_CASE; exit-0 'panic:' passes; nullable-only flat schema varies
            _make_skill(root, "r-argparse", _FORMAT_ONLY_CHK, manifest_extra={"output_schema": schema_flat}, renderer_src="import argparse\np=argparse.ArgumentParser()\np.add_argument('--input', required=True)\np.add_argument('--case', required=True)\np.parse_args()\n")
            self.assertIn("HONESTY_RENDERER_REQUIRES_CASE", {f.code for f in audit_skill_honesty("r-argparse", root).findings})

            _make_skill(root, "r-panic-ok", _FORMAT_ONLY_CHK, manifest_extra={"output_schema": schema_nullable}, renderer_src="import json, sys\ntry: d=json.load(open(sys.argv[sys.argv.index('--input')+1]))\nexcept Exception: sys.exit(1)\nif not isinstance(d, dict) or 'a' not in d: sys.exit(1)\nprint('fix: avoid panic: ' + str(d['a']))\nsys.exit(0)\n")
            self.assertTrue(audit_skill_honesty("r-panic-ok", root).passed)

    def test_cli_max_cases_bounds_and_determinism(self) -> None:
        with self.assertRaises(ValueError):
            audit_skill_honesty("branch-name-gen", ROOT, max_cases=1, seed=7)
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        bad = subprocess.run([sys.executable, "-m", "p90", "audit-honesty", "branch-name-gen", "--max-cases", "1"], cwd=str(ROOT), env=env, capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

        cmd = [sys.executable, "-m", "p90", "audit-honesty", "branch-name-gen", "--max-cases", "4", "--seed", "7", "--json"]
        r1 = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True, check=True)
        r2 = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True, check=True)
        d1, d2 = json.loads(r1.stdout), json.loads(r2.stdout)
        self.assertTrue(d1["passed"])
        self.assertEqual(d1, d2)
        rep = d1["reports"][0]
        self.assertEqual((rep["mode"], rep["cases_checked"], rep["seed"], rep["runtime_reads_input"]), ("sampled", 4, 7, True))


if __name__ == "__main__":
    unittest.main()
