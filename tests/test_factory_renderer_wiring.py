"""A skill's renderer is wired whenever it exists, and a dev fix round may wire one (renderer wiring, cases 1 to 26)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from unittest import mock

from p90.factory.author import (PROMPTS, Author, closed_fields_note, closed_text_problem,
                                   fix_manifest_ok, graded_files, restore_closed_marks)
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from p90.factory.sandbox import sandbox_run
from p90.honesty import HonestyFinding
from tests.factory_family_fixtures import FAMILY_ID, context, reply
from tests.test_factory_grader import SKILL, SKILL_MD_PATH, Harness, rows

MANIFEST_PATH, RENDER_PATH = f"{SKILL}/manifest.json", f"{SKILL}/scripts/render.py"
RENDER_PY = '''import argparse
import json
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True)
try:
    data = json.loads(Path(ap.parse_args().input).read_text(encoding="utf-8"))
    print(json.dumps({"name": data["name"], "count": int(data["count"])}))
except Exception:
    print("FIX: reply with one JSON object holding name and count.")
    sys.exit(1)
'''
EXTRACTED = {"type": "object", "required": ["name", "count"],
             "properties": {"name": {"type": "string"}, "count": {"type": "string"}}}
# Closed text (rule 3): a fix that rewrites output_schema must keep every string an enum or copied from a fact.
NAME = {"type": "string", "x-from-fact": "name"}
CLOSED = {**EXTRACTED, "additionalProperties": False,
          "properties": {"name": NAME, "count": {"type": "string", "enum": ["1", "2"]}}}
CRASHES = "import sys\nprint(sys.argv[99])\n"  # a traceback on every reply
STAMPS = "print('{\"name\": \"x\", \"count\": 1}')\n"  # exit 0 on anything, even an empty reply
NESTED = {"type": "object", "additionalProperties": False, "required": ["name", "items"],
          "properties": {"name": NAME, "items": {"type": "array", "items": {"type": "string", "enum": ["x", "y"]}}}}
NESTED_PY = RENDER_PY.replace('"count": int(data["count"])', '"count": len(data["items"])')
PINS = [{"name": "a", "items": ["x"]}, {"name": "b", "items": ["x", "y"]}]
FLAT_PINS = [{"name": "a", "count": "1"}, {"name": "b", "count": "2"}]
FIXED_MD = "---\nname: demo-fam\ndescription: fixed\n---\n\n# Fixed\n\nGive name and count as text.\n"
DROP = object()  # a manifest change that removes the key


class Wiring(Harness):
    def setUp(self) -> None:
        """The spec commit's manifest carries runtime_reads_input, as stamp_manifest writes it, so dev_eval leaves
        the manifest bytes as the spec stage wrote them."""
        super().setUp()
        self.write(MANIFEST_PATH, json.dumps({**self.manifest(), "runtime_reads_input": True}))
        self.git("commit", "-q", "--amend", "--no-edit", "-a")

    def manifest(self) -> dict:
        return json.loads((self.worktree / MANIFEST_PATH).read_text())

    def changed(self, **changes) -> str:
        manifest = {**self.manifest(), **changes}
        return json.dumps({k: v for k, v in manifest.items() if v is not DROP}, indent=2)

    def write(self, name: str, text: str) -> None:
        (self.worktree / name).parent.mkdir(parents=True, exist_ok=True)
        (self.worktree / name).write_text(text)

    def gate(self) -> str | None:
        return Author(router=self.router, model="student-1", state=self.state).skill_gate(self.worktree, FAMILY_ID)

    def dev(self, root: Path, sid: str, model: str, sandbox=None, first_seed=1) -> dict:
        failures = self.results.pop(0)
        trials = [{"case_id": f"d-10-{k}", "seed": 1, "grade_passed": k >= failures, "final_output": '{"name": 1}',
                   "grade_log": "FIX: count is wrong."} for k in range(3)]
        return {"summary": {"failures": failures}, "trials": trials}

    def run_dev(self, results: list[int], files: dict[str, str]) -> None:
        self.results, self.router.replies = results, [(reply(files), "claude-haiku-5-5")]
        Author(router=self.router, model="student-1", state=self.state, evaluate=self.dev)(context(self.worktree, "dev_eval"))

    def refused(self, files: dict[str, str], reason: str) -> None:
        self.git("reset", "-q", "--hard")
        self.git("clean", "-qfd")
        with self.assertRaisesRegex(QueueError, f"^dev fix gate failed: {reason}$"):
            self.run_dev([1], files)
        self.assertEqual(self.results, [])  # the first eval ran, and no eval ran after the fix
        last = [r for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"][-1]
        self.assertEqual((last["model"], last["passed"]), ("claude-haiku-5-5", False))

    def reverted(self, files: dict[str, str]) -> None:
        self.git("reset", "-q", "--hard")
        self.git("clean", "-qfd")
        before_text = (self.worktree / MANIFEST_PATH).read_text(encoding="utf-8")
        before = json.loads(before_text)
        try:
            parsed_after = json.loads(files[MANIFEST_PATH])
        except ValueError:
            parsed_after = None
        self.assertFalse(fix_manifest_ok(before, parsed_after))  # gate itself is not loosened
        before_count = len([r for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"])
        self.run_dev([1, 0, 0], files)
        self.assertEqual(self.results, [])  # the round continued and the next eval ran
        self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), before_text)
        added = [(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"][before_count:]
        self.assertIn(("claude-haiku-5-5", False), added)


class SkillGate(Wiring):
    def test_case_1_a_render_py_the_manifest_does_not_name(self) -> None:
        self.write(RENDER_PATH, RENDER_PY)
        self.assertEqual(self.gate(), "renderer")

    def test_case_2_a_named_renderer_with_no_file(self) -> None:
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py"))
        self.assertIsNotNone(self.gate())  # "manifest": validate_skill reports the missing script first

    def test_case_3_named_and_present(self) -> None:
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py"))
        self.write(RENDER_PATH, RENDER_PY)
        self.assertIsNone(self.gate())

    def test_case_4_neither(self) -> None:
        self.assertIsNone(self.gate())

    def test_case_5_a_renderer_at_another_path(self) -> None:
        # validate_skill accepts scripts/other.py, so this is R1's own "renderer", with or without a render.py.
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/other.py"))
        self.write(f"{SKILL}/scripts/other.py", RENDER_PY)
        self.assertEqual(self.gate(), "renderer")
        self.write(RENDER_PATH, RENDER_PY)
        self.assertEqual(self.gate(), "renderer")


GUARDED = '''import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--input", required=True)
try:
    data = json.loads(Path(ap.parse_args().input).read_text(encoding="utf-8"))
    assert isinstance(data, dict) and "name" in data and "count" in data
except Exception:
    print("FIX: reply with one JSON object holding name and count."); sys.exit(1)
'''  # rejects every bad reply; each case below adds the line that misbehaves only on valid ones


class RendererProbe(Wiring):
    """CI's audit-honesty renderer probes, run by the gate in the stage that can still fix them."""

    def wire(self, script: str, **changes) -> str | None:
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py", **{"output_schema": EXTRACTED, "honesty_probe_inputs": FLAT_PINS, **changes}))
        self.write(RENDER_PATH, script)
        return self.gate()

    def test_case_15_a_renderer_that_crashes_on_a_bad_reply(self) -> None:
        self.assertEqual(self.wire(CRASHES), "renderer audit HONESTY_RENDERER_CRASH")

    def test_case_16_a_renderer_that_accepts_an_empty_reply(self) -> None:
        self.assertEqual(self.wire(STAMPS), "renderer audit HONESTY_RENDERER_RUBBER_STAMP")

    def test_case_17_a_nested_schema_needs_two_probe_inputs(self) -> None:
        self.assertEqual(self.wire(NESTED_PY, output_schema=NESTED, honesty_probe_inputs=DROP),
                         "renderer audit HONESTY_RENDERER_MISSING_PROBE_SPEC")
        self.assertIsNone(self.wire(NESTED_PY, output_schema=NESTED, honesty_probe_inputs=PINS))

    def test_case_18_an_object_schema_with_no_required_field_may_accept_an_empty_object(self) -> None:
        lenient = RENDER_PY.replace('data = json.loads(', 'data = {"name": "x", "count": 0} if Path(ap.parse_args().input)'
                                    '.read_text(encoding="utf-8") == "{}" else json.loads(')
        self.assertIsNone(self.wire(lenient, output_schema={**EXTRACTED, "required": []}))
        self.assertEqual(self.wire(lenient), "renderer audit HONESTY_RENDERER_RUBBER_STAMP")  # EXTRACTED requires both

    def test_case_24_valid_replies_must_render_to_different_answers(self) -> None:
        # The audit renders its synthesized pair ("alpha-1", "beta-2") first, then falls back to the pins.
        cases = {
            "crash": ('print(json.dumps({"name": data["name"], "count": int(data["count"])}))', "HONESTY_RENDERER_CRASH"),
            "empty": ('print(json.dumps({"count": int(data["count"])}) if data["count"].isdigit() else "")',
                      "HONESTY_RENDERER_EMPTY_OUTPUT"),
            "constant": ('print(json.dumps({"count": int(data["count"]) if data["count"].isdigit() else 0}))',
                         "HONESTY_RENDERER_CONSTANT_OUTPUT"),
            "pins constant": ('if not data["count"].isdigit(): print("FIX: count is a number"); sys.exit(1)\n'
                              'print(json.dumps({"name": "x", "count": 0}))', "HONESTY_RENDERER_CONSTANT_OUTPUT"),
        }
        for name, (line, code) in cases.items():
            with self.subTest(renderer=name):
                self.assertEqual(self.wire(GUARDED + line + "\n"), f"renderer audit {code}")
        self.assertIsNone(self.wire(RENDER_PY))

    def test_case_25_render_py_runs_only_in_the_sandbox_after_the_scan_and_never_at_spec(self) -> None:
        argv: list[str] = []
        author = Author(router=self.router, model="student-1", state=self.state,
                        sandbox=lambda cmd, *a, **k: argv.append(" ".join(map(str, cmd))) or sandbox_run(cmd, *a, **k))
        renders = lambda: [cmd for cmd in argv if "render.py" in cmd]  # noqa: E731
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py", output_schema=EXTRACTED,
                                               honesty_probe_inputs=FLAT_PINS))
        self.write(RENDER_PATH, "import socket\n" + RENDER_PY)  # the strict scan bans socket
        self.assertEqual((author.skill_gate(self.worktree, FAMILY_ID), renders()), ("scan", []))
        self.assertEqual((author.spec_gate(self.worktree, FAMILY_ID), renders()), ("renderer at spec", []))
        self.write(RENDER_PATH, RENDER_PY)
        argv.clear()
        self.assertEqual((author.spec_gate(self.worktree, FAMILY_ID), argv), ("renderer at spec", []))  # not even the tests
        self.assertIsNone(author.skill_gate(self.worktree, FAMILY_ID))
        self.assertGreaterEqual(len(renders()), 5)  # three bad replies and a valid pair, all through the sandbox

    def test_case_26_the_gate_blocks_on_every_finding_ci_blocks_on(self) -> None:
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py", output_schema=EXTRACTED,
                                               honesty_probe_inputs=FLAT_PINS))
        self.write(RENDER_PATH, RENDER_PY)
        for severity, expected in (("info", None), ("low", "renderer audit X"), ("medium", "renderer audit X")):
            found = [HonestyFinding("X", severity, "m", "scripts/render.py")]
            with self.subTest(severity=severity), mock.patch("p90.factory.author.renderer_findings", return_value=found):
                self.assertEqual(self.gate(), expected)
                self.assertEqual(found[0].blocking, expected is not None)  # the same rule audit-honesty fails CI on

    def test_case_19_the_spec_stage_writes_no_renderer(self) -> None:
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py"))
        self.write(RENDER_PATH, RENDER_PY)
        author = Author(router=self.router, model="student-1", state=self.state)
        self.assertIsNone(author.skill_gate(self.worktree, FAMILY_ID))
        self.assertEqual(author.spec_gate(self.worktree, FAMILY_ID), "renderer at spec")


class ManifestHash(Wiring):
    def entry(self) -> str | None:
        return graded_files(self.worktree, FAMILY_ID)[MANIFEST_PATH]

    def test_case_6_renderer_and_output_schema_do_not_change_the_hash(self) -> None:
        before = self.entry()
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py", output_schema=EXTRACTED))
        self.assertEqual(self.entry(), before)
        self.write(MANIFEST_PATH, self.changed(output_schema=DROP))
        self.assertEqual(self.entry(), before)

    def test_case_7_every_other_key_still_grades_the_skill(self) -> None:
        before, text = self.entry(), (self.worktree / MANIFEST_PATH).read_text()
        for key, value in (("max_attempts", 2), ("temperature", 0.7), ("checker", "scripts/other.py")):
            with self.subTest(key=key):
                self.write(MANIFEST_PATH, self.changed(**{key: value}))
                self.assertNotEqual(self.entry(), before)
                self.write(MANIFEST_PATH, text)

    def test_case_8_a_manifest_that_is_not_json(self) -> None:
        before = self.entry()
        self.write(MANIFEST_PATH, "{not json")
        self.assertNotIn(self.entry(), (before, None))
        (self.worktree / MANIFEST_PATH).unlink()
        self.assertIsNone(self.entry())


class DevFix(Wiring):
    def test_case_9_a_fix_may_wire_a_renderer(self) -> None:
        manifest = self.changed(renderer="scripts/render.py", output_schema=CLOSED, honesty_probe_inputs=FLAT_PINS)
        self.run_dev([1, 0, 0], {RENDER_PATH: RENDER_PY, MANIFEST_PATH: manifest, SKILL_MD_PATH: FIXED_MD})
        self.assertEqual(self.results, [])  # the next dev eval ran, so unchanged() passed
        self.assertEqual(self.manifest()["renderer"], "scripts/render.py")
        self.assertEqual([(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"],
                         [("claude-haiku-5-5", True)])

    def test_case_10_a_render_py_the_manifest_does_not_name(self) -> None:
        self.refused({RENDER_PATH: RENDER_PY}, "renderer")

    def test_case_11_a_manifest_key_that_grades_the_skill(self) -> None:
        self.reverted({MANIFEST_PATH: self.changed(temperature=0.7)})
        self.reverted({MANIFEST_PATH: "[]"})
        self.reverted({MANIFEST_PATH: "{not json"})

    def test_case_12_a_renderer_at_another_path(self) -> None:
        self.write(f"{SKILL}/scripts/x.py", RENDER_PY)  # present, so only the manifest gate can refuse it
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x.py")
        self.reverted({MANIFEST_PATH: self.changed(renderer="scripts/x.py")})

    def test_case_13_an_output_schema_that_is_not_an_object_schema(self) -> None:
        for schema in ([EXTRACTED], {"type": "array"}, DROP):  # DROP passes validate_skill: only R3 refuses it
            with self.subTest(schema=schema):
                self.reverted({MANIFEST_PATH: self.changed(output_schema=schema)})

    def test_r1_b2_a_fix_that_opens_output_schema_fails_closed_text(self) -> None:
        # The fix may rewrite output_schema (a FIX_KEY), so the closed-text check runs after every fix, not only at spec.
        for schema, reason in ((EXTRACTED, r"closed text \(\(answer\): additionalProperties\)"),
                               ({**CLOSED, "properties": {**CLOSED["properties"], "count": {"type": "string"}}},
                                r"closed text \(count\)")):
            with self.subTest(reason):
                self.refused({RENDER_PATH: RENDER_PY, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
                    renderer="scripts/render.py", output_schema=schema, honesty_probe_inputs=FLAT_PINS)}, reason)

    def test_case_14_the_prompts_state_the_renderer_contract(self) -> None:
        current = (self.worktree / MANIFEST_PATH).read_text().strip()
        self.run_dev([1, 0, 0], {SKILL_MD_PATH: FIXED_MD})
        prompt = self.router.calls[0]["prompt"]
        for text in ("## Current manifest.json", current, "--input", MANIFEST_PATH, '"output_schema"', "if and only if"):
            self.assertIn(text, prompt)
        spec = (PROMPTS / "spec.md").read_text(encoding="utf-8")
        self.assertRegex(spec, r"if\s+and\s+only\s+if")
        self.assertIn("--input", spec)
        self.assertNotIn("only if you write a renderer", spec)

    def test_case_20_a_type_only_change_to_a_grading_key(self) -> None:
        # 3.0 and 3 are equal in Python and both valid, so only a canonical comparison sees the change here.
        self.assertEqual(self.manifest()["max_params_b"], 3.0)
        self.reverted({MANIFEST_PATH: self.changed(max_params_b=3)})
        self.assertIs(type(self.manifest()["max_params_b"]), float)

    def test_case_21_a_fix_may_set_two_probe_inputs_for_a_nested_schema(self) -> None:
        self.refused({RENDER_PATH: NESTED_PY, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=NESTED, honesty_probe_inputs=[*PINS, PINS[0]])}, "manifest keys")
        self.git("reset", "-q", "--hard")
        self.git("clean", "-qfd")
        self.run_dev([1, 0, 0], {RENDER_PATH: NESTED_PY, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=NESTED, honesty_probe_inputs=PINS)})
        self.assertEqual((self.results, self.manifest()["honesty_probe_inputs"]), ([], PINS))

    def test_case_22_a_wired_renderer_needs_two_probe_inputs_that_match_the_schema(self) -> None:
        bad = {"missing": DROP, "one": FLAT_PINS[:1], "equal": [FLAT_PINS[0], dict(FLAT_PINS[0])],
               "off schema": [{"name": "a"}, {"name": "b"}], "empty object": [{}, FLAT_PINS[0]]}
        for label, probes in bad.items():
            with self.subTest(probes=label):
                self.refused({RENDER_PATH: RENDER_PY, MANIFEST_PATH: self.changed(
                    renderer="scripts/render.py", output_schema=EXTRACTED, honesty_probe_inputs=probes)}, "manifest keys")
        lenient = {**EXTRACTED, "required": []}  # {} matches it, so only the probe item check refuses {}
        self.refused({RENDER_PATH: RENDER_PY, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=lenient, honesty_probe_inputs=[{}, FLAT_PINS[0]])}, "manifest keys")

    def test_case_23_a_fix_wired_renderer_passes_the_honesty_audit(self) -> None:
        from p90.honesty import audit_skill_honesty

        self.run_dev([1, 0, 0], {RENDER_PATH: RENDER_PY, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=CLOSED, honesty_probe_inputs=FLAT_PINS)})
        # The audit needs held-out rows, which the held-out stage writes later; these are the fixture's synthetic ones.
        self.write(f"{SKILL}/evals/heldout.jsonl", "".join(json.dumps(r) + "\n" for r in rows({20: 3})))
        report = audit_skill_honesty(FAMILY_ID, root=self.worktree)
        self.assertEqual([(f.code, f.severity) for f in report.findings if f.severity in ("high", "critical")], [])

    def commit_manifest(self, **changes) -> None:
        self.write(MANIFEST_PATH, self.changed(**changes))
        self.git("add", MANIFEST_PATH)
        self.git("commit", "-q", "-m", "update manifest fixture")

    def test_dev_fix_restores_dropped_closed_marks_on_same_path_fields(self) -> None:
        # s0068-shaped schema: fixer wires a renderer, replaces computed fields with extracted inputs, and drops
        # x-from-fact from store and register (plus enum/const/date format/nested marks) during full-manifest rewrite.
        s0068_facts = {
            "type": "object",
            "additionalProperties": False,
            "required": ["store", "register", "expected_cash", "counted_cash", "report_date", "lines"],
            "properties": {
                "store": {"type": "string"},
                "register": {"type": "string"},
                "expected_cash": {"type": "number"},
                "counted_cash": {"type": "number"},
                "report_date": {"type": "string"},
                "lines": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["label"],
                        "properties": {"label": {"type": "string"}},
                    },
                },
            },
        }
        before_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": ["store", "register", "exception_type", "report_date", "currency", "discrepancy", "lines"],
            "properties": {
                "store": {"type": "string", "x-from-fact": "store", "description": "Store name."},
                "register": {"type": "string", "x-from-fact": "register", "description": "Register id."},
                "exception_type": {"type": "string", "enum": ["void", "refund"]},
                "report_date": {"type": "string", "format": "date"},
                "currency": {"type": "string", "const": "USD"},
                "discrepancy": {"type": "number"},
                "lines": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["label"],
                        "properties": {"label": {"type": "string", "x-from-fact": "lines[].label"}},
                    },
                },
            },
        }
        self.commit_manifest(facts_schema=s0068_facts, output_schema=before_schema)
        dropped_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": ["store", "register", "exception_type", "report_date", "currency", "expected_cash", "counted_cash", "lines"],
            "properties": {
                "store": {"type": "string", "description": "Store name copied from the report."},
                "register": {"type": "string", "description": "Register identifier copied exactly from the report."},
                "exception_type": {"type": "string", "description": "Kind of exception."},
                "report_date": {"type": "string", "description": "Report date."},
                "currency": {"type": "string", "description": "Currency code."},
                "expected_cash": {"type": "number"},
                "counted_cash": {"type": "number"},
                "lines": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["label"],
                        "properties": {"label": {"type": "string", "description": "Line label."}},
                    },
                },
            },
        }
        render_s0068 = '''import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True)
try:
    data = json.loads(Path(ap.parse_args().input).read_text(encoding="utf-8"))
    diff = round(float(data["counted_cash"]) - float(data["expected_cash"]), 2)
    print(json.dumps({"store": data["store"], "register": data["register"], "discrepancy": diff}))
except Exception:
    print("FIX: provide store, register, expected_cash, and counted_cash.")
    sys.exit(1)
'''
        probes = [
            {"store": "Harbor Point", "register": "R-4", "exception_type": "void", "report_date": "2026-03-01",
             "currency": "USD", "expected_cash": 100.0, "counted_cash": 95.0, "lines": [{"label": "A"}]},
            {"store": "Cedar Mill", "register": "Lane 2", "exception_type": "refund", "report_date": "2026-03-02",
             "currency": "USD", "expected_cash": 200.0, "counted_cash": 202.0, "lines": [{"label": "B"}]},
        ]
        self.run_dev([1, 0, 0], {
            RENDER_PATH: render_s0068,
            SKILL_MD_PATH: FIXED_MD,
            MANIFEST_PATH: self.changed(renderer="scripts/render.py", output_schema=dropped_schema,
                                        honesty_probe_inputs=probes),
        })
        saved = self.manifest()
        props = saved["output_schema"]["properties"]
        self.assertEqual(props["store"]["x-from-fact"], "store")
        self.assertEqual(props["store"]["description"], "Store name copied from the report.")
        self.assertEqual(props["register"]["x-from-fact"], "register")
        self.assertEqual(props["exception_type"]["enum"], ["void", "refund"])
        self.assertEqual(props["report_date"]["format"], "date")
        self.assertEqual(props["currency"]["const"], "USD")
        self.assertEqual(props["lines"]["items"]["properties"]["label"]["x-from-fact"], "lines[].label")
        self.assertIsNone(closed_text_problem(saved))
        self.assertEqual(self.results, [])

    def test_dev_fix_still_refuses_new_or_previously_unclosed_strings_and_open_objects(self) -> None:
        # New free-string field, integer->string field (even integer enum->string), and missing additionalProperties fail.
        new_field = {
            **CLOSED,
            "properties": {**CLOSED["properties"], "notes": {"type": "string"}},
        }
        # A newly added open string is dropped; the pre-fix closed fields stay and the gate is not loosened.
        self.run_dev([1, 0, 0], {RENDER_PATH: RENDER_PY, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=new_field, honesty_probe_inputs=FLAT_PINS)})
        self.assertNotIn("notes", self.manifest()["output_schema"]["properties"])
        self.assertIsNone(closed_text_problem(self.manifest()))

        self.git("reset", "-q", "--hard")
        self.git("clean", "-qfd")
        int_enum_before = {
            "type": "object", "additionalProperties": False, "required": ["name", "count"],
            "properties": {"name": NAME, "count": {"type": "integer", "enum": [1, 2]}},
        }
        self.commit_manifest(output_schema=int_enum_before)
        opened_count = {**CLOSED, "properties": {**CLOSED["properties"], "count": {"type": "string"}}}
        self.refused({RENDER_PATH: RENDER_PY, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=opened_count, honesty_probe_inputs=FLAT_PINS)},
            r"closed text \(count\)")

        open_obj = {k: v for k, v in CLOSED.items() if k != "additionalProperties"}
        self.refused({RENDER_PATH: RENDER_PY, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=open_obj, honesty_probe_inputs=FLAT_PINS)},
            r"closed text \(\(answer\): additionalProperties\)")

    def test_dev_fix_keeps_fixer_supplied_closed_marks_instead_of_overwriting(self) -> None:
        facts = {
            "type": "object", "additionalProperties": False, "required": ["store", "register", "count"],
            "properties": {"store": {"type": "string"}, "register": {"type": "string"}, "count": {"type": "integer"}},
        }
        before_schema = {
            "type": "object", "additionalProperties": False, "required": ["store", "register", "count"],
            "properties": {
                "store": {"type": "string", "x-from-fact": "store"},
                "register": {"type": "string", "x-from-fact": "register"},
                "count": {"type": "integer"},
            },
        }
        self.commit_manifest(facts_schema=facts, output_schema=before_schema)
        render_two = '''import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True)
try:
    data = json.loads(Path(ap.parse_args().input).read_text(encoding="utf-8"))
    print(json.dumps({"store": data["store"], "register": data["register"], "count": int(data["count"])}))
except Exception:
    print("FIX: provide store, register, and count.")
    sys.exit(1)
'''
        replaced_schema = {
            "type": "object", "additionalProperties": False, "required": ["store", "register", "count"],
            "properties": {
                "store": {"type": "string", "enum": ["Harbor Point", "Cedar Mill"]},
                "register": {"type": "string", "x-from-fact": "store"},
                "count": {"type": "integer"},
            },
        }
        probes = [
            {"store": "Harbor Point", "register": "Harbor Point", "count": 1},
            {"store": "Cedar Mill", "register": "Cedar Mill", "count": 2},
        ]
        self.run_dev([1, 0, 0], {
            RENDER_PATH: render_two,
            SKILL_MD_PATH: FIXED_MD,
            MANIFEST_PATH: self.changed(renderer="scripts/render.py", output_schema=replaced_schema,
                                        honesty_probe_inputs=probes),
        })
        props = self.manifest()["output_schema"]["properties"]
        self.assertEqual(props["store"], {"type": "string", "enum": ["Harbor Point", "Cedar Mill"]})
        self.assertNotIn("x-from-fact", props["store"])
        self.assertEqual(props["register"], {"type": "string", "x-from-fact": "store"})
        self.assertIsNone(closed_text_problem(self.manifest()))

        # An invalid fixer-supplied format is also kept so closed_text_problem rejects it.
        bad_format = {
            **replaced_schema,
            "properties": {**replaced_schema["properties"], "store": {"type": "string", "format": "email"}},
        }
        self.refused({RENDER_PATH: render_two, SKILL_MD_PATH: FIXED_MD, MANIFEST_PATH: self.changed(
            renderer="scripts/render.py", output_schema=bad_format, honesty_probe_inputs=probes)},
            r"closed text \(store: format\)")

    def test_dev_fix_restores_marks_on_flattened_s0285_leaf_names(self) -> None:
        # Real s0285 generator schema: closed HA lives under specification_document.architecture_design.
        # A flatten that keeps leaf names but drops marks must have those marks restored (not only same-path).
        facts = {
            "type": "object", "additionalProperties": False,
            "required": ["system_name", "target_environment", "ha_mode", "package_name"],
            "properties": {
                "system_name": {"type": "string"},
                "target_environment": {"type": "string", "enum": ["production", "staging", "disaster_recovery"]},
                "ha_mode": {"type": "string", "enum": ["active_passive", "active_active", "standalone"]},
                "package_name": {"type": "string"},
            },
        }
        before_schema = {
            "type": "object", "additionalProperties": False, "required": ["specification_document"],
            "properties": {
                "specification_document": {
                    "type": "object", "additionalProperties": False,
                    "required": ["system_name", "release_date", "environment", "hardware_requirements",
                                 "architecture_design", "installation_instructions"],
                    "properties": {
                        "system_name": {"type": "string", "x-from-fact": "system_name"},
                        "release_date": {"type": "string", "format": "date"},
                        "environment": {"type": "string", "enum": ["production", "staging", "disaster_recovery"],
                                        "x-from-fact": "target_environment"},
                        "hardware_requirements": {
                            "type": "object", "additionalProperties": False,
                            "required": ["cpu_cores", "memory_gb", "storage_gb"],
                            "properties": {
                                "cpu_cores": {"type": "integer"}, "memory_gb": {"type": "integer"},
                                "storage_gb": {"type": "integer"},
                            },
                        },
                        "architecture_design": {
                            "type": "object", "additionalProperties": False,
                            "required": ["high_availability_mode", "service_port", "backup_retention_days"],
                            "properties": {
                                "high_availability_mode": {
                                    "type": "string", "enum": ["active_passive", "active_active", "standalone"],
                                    "x-from-fact": "ha_mode",
                                },
                                "service_port": {"type": "integer"},
                                "backup_retention_days": {"type": "integer"},
                            },
                        },
                        "installation_instructions": {
                            "type": "object", "additionalProperties": False,
                            "required": ["package_name", "verification_command"],
                            "properties": {
                                "package_name": {"type": "string", "x-from-fact": "package_name"},
                                "verification_command": {"type": "string", "enum": [
                                    "systemctl status service", "service --check-health", "healthcheck.sh --verify",
                                ]},
                            },
                        },
                    },
                }
            },
        }
        self.commit_manifest(facts_schema=facts, output_schema=before_schema)
        flat_open = {
            "type": "object", "additionalProperties": False,
            "required": ["system_name", "release_date", "environment", "cpu_cores", "memory_gb", "storage_gb",
                         "high_availability_mode", "service_port", "backup_retention_days", "package_name"],
            "properties": {
                "system_name": {"type": "string", "description": "copied"},
                "release_date": {"type": "string", "description": "YYYY-MM-DD"},
                "environment": {"type": "string", "description": "tier"},
                "cpu_cores": {"type": "integer"}, "memory_gb": {"type": "integer"}, "storage_gb": {"type": "integer"},
                "high_availability_mode": {"type": "string", "description": "availability words"},
                "service_port": {"type": "integer"}, "backup_retention_days": {"type": "integer"},
                "package_name": {"type": "string", "description": "package file"},
            },
        }
        render = (
            "import argparse, json, sys\nfrom pathlib import Path\n"
            "ap = argparse.ArgumentParser(); ap.add_argument('--input', required=True)\n"
            "KEYS = ['system_name', 'release_date', 'environment', 'cpu_cores', 'memory_gb', 'storage_gb',\n"
            "        'high_availability_mode', 'service_port', 'backup_retention_days', 'package_name']\n"
            "try:\n"
            "    data = json.loads(Path(ap.parse_args().input).read_text(encoding='utf-8'))\n"
            "    if not isinstance(data, dict) or any(k not in data for k in KEYS):\n"
            "        raise ValueError('shape')\n"
            "    print(json.dumps(data))\n"
            "except Exception:\n"
            "    print('FIX: reply with the required specification fields.')\n"
            "    sys.exit(1)\n"
        )
        probes = [
            {"system_name": "NovaQueue", "release_date": "2026-03-01", "environment": "staging",
             "cpu_cores": 8, "memory_gb": 32, "storage_gb": 1500, "high_availability_mode": "active_passive",
             "service_port": 5432, "backup_retention_days": 21, "package_name": "novaqueue-2.0.1-amd64.deb"},
            {"system_name": "ApexGateway-v4", "release_date": "2026-05-15", "environment": "production",
             "cpu_cores": 16, "memory_gb": 64, "storage_gb": 500, "high_availability_mode": "active_active",
             "service_port": 8443, "backup_retention_days": 30, "package_name": "apexgateway-4.1.0-x86_64.rpm"},
        ]
        self.run_dev([1, 0, 0], {
            RENDER_PATH: render, SKILL_MD_PATH: FIXED_MD,
            MANIFEST_PATH: self.changed(renderer="scripts/render.py", output_schema=flat_open,
                                        honesty_probe_inputs=probes),
        })
        props = self.manifest()["output_schema"]["properties"]
        self.assertEqual(props["system_name"]["x-from-fact"], "system_name")
        self.assertEqual(props["release_date"]["format"], "date")
        self.assertEqual(props["environment"]["enum"], ["production", "staging", "disaster_recovery"])
        self.assertEqual(props["environment"]["x-from-fact"], "target_environment")
        self.assertEqual(props["high_availability_mode"]["enum"], ["active_passive", "active_active", "standalone"])
        self.assertEqual(props["high_availability_mode"]["x-from-fact"], "ha_mode")
        self.assertEqual(props["package_name"]["x-from-fact"], "package_name")
        self.assertIsNone(closed_text_problem(self.manifest()))
        self.assertEqual(self.results, [])

    def test_dev_fix_restores_s0071_renamed_array_cost_and_category(self) -> None:
        # Real s0071 generator schema used breakdown[].cost as a number and category as an enum.
        # The failing after-payload renamed the array to items[] and opened cost as a string.
        facts = {
            "type": "object", "additionalProperties": False, "required": ["site"],
            "properties": {"site": {"type": "string"}},
        }
        before_schema = {
            "type": "object", "additionalProperties": False,
            "required": ["site", "total_cost", "breakdown"],
            "properties": {
                "site": {"type": "string", "x-from-fact": "site"},
                "total_cost": {"type": "number", "minimum": 0},
                "breakdown": {
                    "type": "array",
                    "items": {
                        "type": "object", "additionalProperties": False, "required": ["category", "cost"],
                        "properties": {
                            "category": {"type": "string", "enum": ["repair", "preventive_maintenance"]},
                            "cost": {"type": "number", "minimum": 0},
                        },
                    },
                },
            },
        }
        self.commit_manifest(facts_schema=facts, output_schema=before_schema)
        opened = {
            "type": "object", "additionalProperties": False,
            "required": ["site", "total_cost", "items"],
            "properties": {
                "site": {"type": "string", "description": "site name"},
                "total_cost": {"type": "number", "minimum": 0},
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object", "additionalProperties": False, "required": ["category", "cost"],
                        "properties": {
                            "category": {"type": "string", "description": "work kind"},
                            "cost": {"type": "string", "description": "line cost copied from the input"},
                        },
                    },
                },
            },
        }
        render = (
            "import argparse, json, sys\nfrom pathlib import Path\n"
            "ap = argparse.ArgumentParser(); ap.add_argument('--input', required=True)\n"
            "try:\n"
            "    data = json.loads(Path(ap.parse_args().input).read_text(encoding='utf-8'))\n"
            "    items = data['items']\n"
            "    total = sum(float(row['cost']) for row in items)\n"
            "    print(json.dumps({'site': data['site'], 'total_cost': total, 'items': items}))\n"
            "except Exception:\n"
            "    print('FIX: reply with site and items each having category and cost.')\n"
            "    sys.exit(1)\n"
        )
        probes = [
            {"site": "Plant A", "total_cost": 120.0, "items": [{"category": "repair", "cost": 120.0}]},
            {"site": "Plant B", "total_cost": 45.5, "items": [{"category": "preventive_maintenance", "cost": 45.5}]},
        ]
        self.run_dev([1, 0, 0], {
            RENDER_PATH: render, SKILL_MD_PATH: FIXED_MD,
            MANIFEST_PATH: self.changed(renderer="scripts/render.py", output_schema=opened,
                                        honesty_probe_inputs=probes),
        })
        saved = self.manifest()["output_schema"]["properties"]
        self.assertEqual(saved["site"]["x-from-fact"], "site")
        item = saved["items"]["items"]["properties"]
        self.assertEqual(item["category"]["enum"], ["repair", "preventive_maintenance"])
        self.assertEqual(item["cost"]["type"], "number")
        self.assertEqual(item["cost"]["minimum"], 0)
        self.assertIsNone(closed_text_problem(self.manifest()))
        self.assertEqual(self.results, [])


class ClosedMarksRestore(Wiring):
    """Guard the restore helper against the real s0285 ha_cue and s0071 items[].cost payloads."""

    def test_restore_closed_marks_reattaches_s0285_ha_cue_rename(self) -> None:
        facts = {
            "type": "object", "additionalProperties": False,
            "required": ["system_name", "target_environment", "ha_mode", "package_name"],
            "properties": {
                "system_name": {"type": "string"},
                "target_environment": {"type": "string"},
                "ha_mode": {"type": "string"},
                "package_name": {"type": "string"},
            },
        }
        before = {
            "facts_schema": facts,
            "output_schema": {
                "type": "object", "additionalProperties": False, "required": ["specification_document"],
                "properties": {
                    "specification_document": {
                        "type": "object", "additionalProperties": False,
                        "required": ["system_name", "release_date", "environment", "hardware_requirements",
                                     "architecture_design", "installation_instructions"],
                        "properties": {
                            "system_name": {"type": "string", "x-from-fact": "system_name"},
                            "release_date": {"type": "string", "format": "date"},
                            "environment": {
                                "type": "string", "enum": ["production", "staging", "disaster_recovery"],
                                "x-from-fact": "target_environment",
                            },
                            "hardware_requirements": {
                                "type": "object", "additionalProperties": False,
                                "required": ["cpu_cores", "memory_gb", "storage_gb"],
                                "properties": {
                                    "cpu_cores": {"type": "integer"}, "memory_gb": {"type": "integer"},
                                    "storage_gb": {"type": "integer"},
                                },
                            },
                            "architecture_design": {
                                "type": "object", "additionalProperties": False,
                                "required": ["high_availability_mode", "service_port", "backup_retention_days"],
                                "properties": {
                                    "high_availability_mode": {
                                        "type": "string", "enum": ["active_passive", "active_active", "standalone"],
                                        "x-from-fact": "ha_mode",
                                    },
                                    "service_port": {"type": "integer"},
                                    "backup_retention_days": {"type": "integer"},
                                },
                            },
                            "installation_instructions": {
                                "type": "object", "additionalProperties": False,
                                "required": ["package_name", "verification_command"],
                                "properties": {
                                    "package_name": {"type": "string", "x-from-fact": "package_name"},
                                    "verification_command": {"type": "string", "enum": [
                                        "systemctl status service", "service --check-health",
                                        "healthcheck.sh --verify",
                                    ]},
                                },
                            },
                        },
                    }
                },
            },
        }
        # The live s0285 dev-fix after-payload: flattened, marks kept on same leaf names, HA renamed to open ha_cue.
        after = {
            "facts_schema": facts,
            "output_schema": {
                "type": "object", "additionalProperties": False,
                "required": ["system_name", "release_date", "environment", "cpu_cores", "memory_gb", "storage_gb",
                             "ha_cue", "service_port", "backup_retention_days", "package_name"],
                "properties": {
                    "system_name": {"type": "string", "x-from-fact": "system_name"},
                    "release_date": {"type": "string", "format": "date"},
                    "environment": {
                        "type": "string", "enum": ["production", "staging", "disaster_recovery"],
                        "x-from-fact": "target_environment",
                    },
                    "cpu_cores": {"type": "integer"}, "memory_gb": {"type": "integer"}, "storage_gb": {"type": "integer"},
                    "ha_cue": {"type": "string", "description": "Availability / cluster mode words copied from the input"},
                    "service_port": {"type": "integer"}, "backup_retention_days": {"type": "integer"},
                    "package_name": {"type": "string", "x-from-fact": "package_name"},
                },
            },
        }
        self.assertEqual(closed_text_problem(after), "closed text (ha_cue)")
        restored = restore_closed_marks(before, after)
        ha = restored["output_schema"]["properties"]["ha_cue"]
        self.assertEqual(ha["enum"], ["active_passive", "active_active", "standalone"])
        self.assertEqual(ha["x-from-fact"], "ha_mode")
        self.assertEqual(ha["description"], "Availability / cluster mode words copied from the input")
        self.assertIsNone(closed_text_problem(restored))
        self.assertIn("high_availability_mode", closed_fields_note(before))
        self.assertIn("x-from-fact=ha_mode", closed_fields_note(before))

    def test_restore_closed_marks_closes_s0071_items_cost_after_array_rename(self) -> None:
        facts = {"type": "object", "additionalProperties": False, "properties": {"site": {"type": "string"}}}
        before = {
            "facts_schema": facts,
            "output_schema": {
                "type": "object", "additionalProperties": False,
                "required": ["site", "total_cost", "breakdown"],
                "properties": {
                    "site": {"type": "string", "x-from-fact": "site"},
                    "total_cost": {"type": "number", "minimum": 0},
                    "breakdown": {
                        "type": "array",
                        "items": {
                            "type": "object", "additionalProperties": False, "required": ["category", "cost"],
                            "properties": {
                                "category": {"type": "string", "enum": ["repair", "preventive_maintenance"]},
                                "cost": {"type": "number", "minimum": 0},
                            },
                        },
                    },
                },
            },
        }
        after = {
            "facts_schema": facts,
            "output_schema": {
                "type": "object", "additionalProperties": False,
                "required": ["site", "total_cost", "items"],
                "properties": {
                    "site": {"type": "string", "x-from-fact": "site"},
                    "total_cost": {"type": "number", "minimum": 0},
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object", "additionalProperties": False, "required": ["category", "cost"],
                            "properties": {
                                "category": {"type": "string", "enum": ["repair", "preventive_maintenance"]},
                                "cost": {"type": "string", "description": "line cost copied from the input"},
                            },
                        },
                    },
                },
            },
        }
        self.assertEqual(closed_text_problem(after), "closed text (items[].cost)")
        restored = restore_closed_marks(before, after)
        item = restored["output_schema"]["properties"]["items"]["items"]["properties"]
        self.assertEqual(item["cost"]["type"], "number")
        self.assertEqual(item["cost"]["minimum"], 0)
        self.assertEqual(item["category"]["enum"], ["repair", "preventive_maintenance"])
        self.assertEqual(restored["output_schema"]["properties"]["site"]["x-from-fact"], "site")
        self.assertIsNone(closed_text_problem(restored))
        self.assertIn("breakdown[].cost", closed_fields_note(before))

    def test_restore_closed_marks_leaves_same_path_opened_number_and_new_fields(self) -> None:
        before = {
            "facts_schema": {"type": "object", "properties": {"name": {"type": "string"}}},
            "output_schema": {
                "type": "object", "additionalProperties": False, "required": ["name", "count"],
                "properties": {"name": NAME, "count": {"type": "integer", "enum": [1, 2]}},
            },
        }
        opened = {
            "facts_schema": before["facts_schema"],
            "output_schema": {
                "type": "object", "additionalProperties": False, "required": ["name", "count", "notes"],
                "properties": {
                    "name": {"type": "string"},
                    "count": {"type": "string"},
                    "notes": {"type": "string"},
                },
            },
        }
        restored = restore_closed_marks(before, opened)
        props = restored["output_schema"]["properties"]
        self.assertEqual(props["name"]["x-from-fact"], "name")
        self.assertEqual(props["count"], {"type": "string"})
        self.assertEqual(props["notes"], {"type": "string"})
        self.assertEqual(closed_text_problem(restored), "closed text (count)")

    def test_dev_fix_prompt_lists_closed_fields_as_read_only(self) -> None:
        prompt = (PROMPTS / "dev_fix.md").read_text(encoding="utf-8")
        self.assertIn("$closed_fields", prompt)
        self.assertIn("Closed fields are read-only", prompt)
        self.assertIn("not become an unmarked `ha_cue`", prompt)




del Harness  # imported for its setUp only: not a test case of this module
