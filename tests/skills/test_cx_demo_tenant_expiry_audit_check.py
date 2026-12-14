"""Unit tests for the cx-demo-tenant-expiry-audit renderer and checker.

Proves the manifest contract (twenty exact task ids, flat two-key schema, sampling
pins, two distinct honesty probes), four-line brief shape, parser tolerance,
misroute recovery, input-grounded cross-case rejection, dedicated task graders,
and an 80/80 CLI round trip through render.py then check.py in both phases.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "cx-demo-tenant-expiry-audit"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "cx-demo-tenant-expiry-audit",
    "cx-departed-rep-orphan-audit",
    "cx-depot-repair-quote-tieout",
    "cx-design-token-drift-audit",
    "cx-devportal-snippet-parity",
    "cx-digital-sku-checksum-audit",
    "cx-directmail-cass-suppression",
    "cx-disavow-syntax-dedupe-lint",
    "cx-discontinued-sku-301-map",
    "cx-discount-comm-haircut-calc",
    "cx-distributor-pos-inv-tie",
    "cx-dmca-notice-statute-lint",
    "cx-dogfood-blocker-triage",
    "cx-domain-dns-txt-verify-qa",
    "cx-dpia-field-retention-qa",
    "cx-driver-root-cause-table",
    "cx-dropship-vendor-route-calc",
    "cx-dsar-export-package-audit",
    "cx-dunning-grace-suspend-date",
    "cx-dunning-retry-recovery-tie",
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("cx_demo_render", SCRIPTS / "render.py")
CHECK = _load("cx_demo_check", SCRIPTS / "check.py")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _answer(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


def _card(case):
    return json.loads(case["input"])


def _lines(case):
    return list(_card(case)["lines"])


def _cue(case):
    first = _lines(case)[0]
    return first.split(":", 1)[1].strip()


def _run(args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, env=ENV, timeout=60)


def _run_render(card_text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "card.json"
        path.write_text(card_text, encoding="utf-8")
        return _run([str(SCRIPTS / "render.py"), "--input", str(path)])


def _run_check(phase, case, output_text, use_mode=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_path = Path(tmp) / "case.json"
        out_path = Path(tmp) / "output.json"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        args = [str(SCRIPTS / "check.py")]
        args += ["--mode", phase] if use_mode else [phase]
        args += ["--case", str(case_path), "--output", str(out_path)]
        return _run(args)


def _mutated(case, index=2):
    answer = json.loads(_answer(case))
    label, value = answer["lines"][index].split(":", 1)
    answer["lines"][index] = label + ":" + value + "9"
    return answer, label


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SOLVERS), sorted(SPEC_IDS))
        self.assertEqual(sorted(RENDER.SOLVERS), sorted(SPEC_IDS))

    def test_flat_two_key_output_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(sorted(schema["properties"]), ["lines", "task_id"])
        self.assertEqual(schema["properties"]["lines"]["type"], "array")
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})

    def test_sampling_and_runtime_pins(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 448, "think": False})
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        known = set()
        for case in ALL_CASES:
            known.add(json.dumps(case["input"], sort_keys=True))
            known.add(json.dumps(case["expected"], sort_keys=True))
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertEqual(len(probe["lines"]), 4)
            rendered = json.loads(RENDER.render(json.dumps(probe)))
            self.assertEqual(rendered["task_id"], probe["task_id"])
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)

    def test_counts_and_distinct_payloads(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        dev_tasks = [case["task_id"] for case in DEV_CASES]
        held_tasks = [case["task_id"] for case in HELDOUT_CASES]
        self.assertEqual(sorted(dev_tasks), sorted(SPEC_IDS))
        for task in SPEC_IDS:
            self.assertEqual(held_tasks.count(task), 3)
        inputs = {json.dumps(case["input"], sort_keys=True) for case in ALL_CASES}
        answers = {json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}
        self.assertEqual(len(inputs), 80)
        self.assertEqual(len(answers), 80)

    def test_four_line_short_ascii_briefs(self):
        for case in ALL_CASES:
            lines = _lines(case)
            self.assertEqual(len(lines), 4, case["id"])
            text = "\n".join(lines)
            text.encode("ascii")
            self.assertLessEqual(len(text), 195, case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertIn(":", lines[2], case["id"])
            self.assertIn(":", lines[3], case["id"])

    def test_cues_are_unique_and_match_the_skill_table(self):
        cues = {}
        for case in DEV_CASES:
            cue = _cue(case)
            self.assertNotIn(cue, cues.values())
            cues[case["task_id"]] = cue
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        for task in SPEC_IDS:
            self.assertIn("| " + cues[task] + " | " + task + " |", text)

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 85)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("unlock", text.lower())
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertIn("NEVER copy words from this table into lines[]; copy ONLY the brief's 4 real lines verbatim.", text)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)

    def test_signatures_and_echo_are_distinct_per_task(self):
        for task in SPEC_IDS:
            keys = set(CHECK._required_signature(task))
            self.assertEqual(len(keys), 4)
            self.assertEqual(CHECK._required_signature(task), RENDER._required_signature(task))
            for other in SPEC_IDS:
                if task != other:
                    self.assertFalse(keys <= set(CHECK._required_signature(other)), (task, other))
            self.assertIn("entity", CHECK.ECHO[task])
            self.assertIn("date", CHECK.ECHO[task])

    def test_expected_rows_match_grade_fields(self):
        for case in ALL_CASES:
            labels = [line.split(":", 1)[0] for line in case["expected"]["lines"]]
            self.assertEqual(tuple(labels), CHECK.GRADE_FIELDS[case["task_id"]], case["id"])


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_titles_equals_and_task_lines_are_tolerated(self):
        case = DEV_CASES[0]
        lines = _lines(case)
        tolerant = [
            "- " + lines[0],
            "* " + lines[1].replace(":", "=", 1),
            "Heading without a separator",
            lines[2],
            lines[3],
        ]
        card = {"task_id": case["task_id"], "lines": tolerant}
        self.assertEqual(json.loads(RENDER.render(json.dumps(card))), case["expected"])

    def test_multiline_string_is_accepted(self):
        case = DEV_CASES[1]
        card = {"task_id": case["task_id"], "lines": "\n".join(_lines(case))}
        self.assertEqual(json.loads(RENDER.render(json.dumps(card))), case["expected"])

    def test_angle_placeholder_is_rejected(self):
        card = {"task_id": DEV_CASES[0]["task_id"], "lines": ["Task: x", "Entity: <name> | Date: 2026-01-01", "Rule: pii_days 1", "Tenants: <row>"]}
        with self.assertRaisesRegex(RENDER.CardError, "copy real data lines from the brief, never angle-bracket placeholders"):
            RENDER.render(json.dumps(card))

    def test_bad_cards_are_rejected(self):
        task = DEV_CASES[0]["task_id"]
        bad = [
            "",
            "not json",
            json.dumps([]),
            json.dumps({"task_id": task}),
            json.dumps({"task_id": "unknown-task", "lines": _lines(DEV_CASES[0])}),
            json.dumps({"task_id": task, "lines": _lines(DEV_CASES[0]), "extra": 1}),
            json.dumps({"task_id": task, "lines": _lines(DEV_CASES[0])[:2]}),
        ]
        for text in bad:
            with self.assertRaises(RENDER.CardError):
                RENDER.render(text)

    def test_misroute_names_the_other_task_and_recovers(self):
        first, second = DEV_CASES[0], DEV_CASES[1]
        card = {"task_id": first["task_id"], "lines": _lines(second)}
        with self.assertRaisesRegex(RENDER.CardError, re.escape("copied lines match " + second["task_id"] + " keys, set task_id to " + second["task_id"])):
            RENDER.render(json.dumps(card))
        card["task_id"] = second["task_id"]
        self.assertEqual(json.loads(RENDER.render(json.dumps(card))), second["expected"])


class CheckerGroundingTests(unittest.TestCase):
    def test_expected_output_passes_both_phases(self):
        for case in ALL_CASES:
            self.assertEqual(CHECK.check_runtime(case["input"], _answer(case)), [], case["id"])
            self.assertEqual(CHECK.check_grade(case, _answer(case)), [], case["id"])

    def test_runtime_rejects_a_wrong_value_and_names_the_row(self):
        for case in ALL_CASES[:20]:
            answer, label = _mutated(case)
            fixes = CHECK.check_runtime(case["input"], json.dumps(answer))
            self.assertTrue(fixes, case["id"])
            self.assertTrue(any(label in line for line in fixes), (case["id"], label, fixes))

    def test_runtime_rejects_foreign_identity_and_cross_case_answer(self):
        first, second = DEV_CASES[0], HELDOUT_CASES[-1]
        self.assertNotEqual(first["task_id"], second["task_id"])
        fixes = CHECK.check_runtime(second["input"], _answer(first))
        self.assertTrue(fixes)
        self.assertFalse(any(first["task_id"] in line for line in fixes))
        same_task = [case for case in HELDOUT_CASES if case["task_id"] == first["task_id"]][0]
        fixes = CHECK.check_runtime(same_task["input"], _answer(first))
        self.assertTrue(fixes)
        self.assertFalse(any(json.dumps(first["expected"], sort_keys=True) in line for line in fixes))

    def test_runtime_never_reads_expected(self):
        case = DEV_CASES[5]
        self.assertEqual(CHECK.check_runtime(case["input"], _answer(case)), [])

    def test_wrong_shape_and_empty_output_are_rejected(self):
        case = DEV_CASES[0]
        for bad in ("", "{}", "[]", json.dumps({"task_id": case["task_id"]}), json.dumps({"lines": []})):
            self.assertTrue(CHECK.check_runtime(case["input"], bad))

    def test_grade_rejects_sibling_and_missing_rows(self):
        first = DEV_CASES[0]
        sibling = [case for case in HELDOUT_CASES if case["task_id"] == first["task_id"]][0]
        self.assertTrue(CHECK.check_grade(sibling, _answer(first)))
        answer = json.loads(_answer(first))
        answer["lines"] = answer["lines"][:-1]
        self.assertTrue(CHECK.check_grade(first, json.dumps(answer)))

    def test_every_task_has_a_dedicated_grader(self):
        self.assertEqual(sorted(CHECK.GRADERS), sorted(SPEC_IDS))
        self.assertEqual(sorted(CHECK.GRADE_FIELDS), sorted(SPEC_IDS))
        self.assertEqual(len(set(id(CHECK.GRADERS[task]) for task in SPEC_IDS)), 20)


class CliRoundTripTests(unittest.TestCase):
    def test_render_matches_expected_for_all_eighty(self):
        for case in ALL_CASES:
            result = _run_render(case["input"])
            self.assertEqual(result.returncode, 0, (case["id"], result.stdout, result.stderr))
            self.assertEqual(json.loads(result.stdout), case["expected"], case["id"])

    def test_eighty_case_cli_round_trip(self):
        for case in ALL_CASES:
            rendered = _run_render(case["input"])
            self.assertEqual(rendered.returncode, 0, case["id"])
            runtime = _run_check("runtime", case, rendered.stdout)
            grade = _run_check("grade", case, rendered.stdout)
            self.assertEqual(runtime.returncode, 0, (case["id"], runtime.stdout, runtime.stderr))
            self.assertEqual(grade.returncode, 0, (case["id"], grade.stdout, grade.stderr))

    def test_mode_alias_and_misroute_fix(self):
        case = DEV_CASES[0]
        result = _run_check("grade", case, _answer(case), use_mode=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        card = {"task_id": case["task_id"], "lines": _lines(DEV_CASES[1])}
        result = _run_render(json.dumps(card))
        self.assertEqual(result.returncode, 1)
        other = DEV_CASES[1]["task_id"]
        self.assertIn("FIX: copied lines match " + other + " keys, set task_id to " + other, result.stdout)

    def test_bad_output_exits_one_with_fix(self):
        case = DEV_CASES[0]
        result = _run_check("runtime", case, "not json")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stdout.startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
