"""Unit tests for the twenty-audit brief copier renderer and checker.

Proves the manifest contract (twenty exact task ids, flat two-key schema, sampling pins,
two distinct honesty probes), the four-line brief budget, parser tolerance, misroute
recovery, input-grounded cross-case rejection, solver parity, finding-code coverage and an
80/80 CLI round-trip through render.py then check.py in both phases.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "cx-eng-allocation-pct-sum-100"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "cx-eng-allocation-pct-sum-100",
    "cx-enrich-waterfall-stale-audit",
    "cx-enterprise-branch-hq-map",
    "cx-enterprise-nextstep-exec-qa",
    "cx-enterprise-sla-addendum-qa",
    "cx-entitlement-pricing-parity",
    "cx-env-os-version-extract",
    "cx-eoq-moq-order-round",
    "cx-epic-point-progress-rollup",
    "cx-error-doc-link-map-lint",
    "cx-escaped-defect-ratio-calc",
    "cx-ethoca-alert-refund-race",
    "cx-eu-30day-lowest-price-audit",
    "cx-eu-ioss-150-threshold-calc",
    "cx-event-lead-scan-normalize",
    "cx-event-payload-schema-qa",
    "cx-event-prop-pii-scan",
    "cx-event-speaker-asset-audit",
    "cx-exchange-tax-diff-calc",
    "cx-exec-sponsor-touch-audit",
]

MISROUTE_PAIRS = [
    ("cx-eng-allocation-pct-sum-100", "cx-enrich-waterfall-stale-audit"),
    ("cx-enterprise-branch-hq-map", "cx-enterprise-nextstep-exec-qa"),
    ("cx-env-os-version-extract", "cx-eoq-moq-order-round"),
    ("cx-event-payload-schema-qa", "cx-event-prop-pii-scan"),
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("cx_alloc_render", SCRIPTS / "render.py")
CHECK = _load("cx_alloc_check", SCRIPTS / "check.py")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _run_render(card_text):
    with tempfile.TemporaryDirectory() as tmp:
        card_path = Path(tmp) / "card.json"
        card_path.write_text(card_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card_path)],
            capture_output=True, text=True, env=ENV, timeout=60,
        )


def _run_check(phase, case, output_text, mode_flag=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_path = Path(tmp) / "case.json"
        out_path = Path(tmp) / "output.txt"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "check.py")]
        if mode_flag:
            args += ["--mode", phase]
        else:
            args += [phase]
        args += ["--case", str(case_path), "--output", str(out_path)]
        return subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=60)


def _mutate(value):
    text = json.dumps(value, sort_keys=True)
    for old, new in (("1", "2"), ("2", "3"), ("a", "b"), ("A", "B"), ("e", "f"), ("m", "n")):
        if old in text:
            changed = json.loads(text.replace(old, new, 1))
            if changed != value:
                return changed
    return "tampered"


def _brief(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": list(lines)})


def _codes(case):
    found = set()
    for row in case["expected"].get("findings", []):
        found.add(row["code"])
    for key in ("codes", "tiers", "speakers"):
        for row in case["expected"].get(key, []):
            found.update(row.get("faults", []))
    return found


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SIGNATURE), sorted(SPEC_IDS))
        self.assertEqual(CHECK.SIGNATURE, RENDER.SIGNATURE)
        self.assertEqual(sorted(CHECK.SOLVERS), sorted(SPEC_IDS))
        self.assertEqual(CHECK.SOLVERS.keys(), RENDER.SOLVERS.keys())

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
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertNotEqual(probes[0], probes[1])
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            rendered = json.loads(RENDER.render(json.dumps(probe)))
            self.assertEqual(rendered["task_id"], probe["task_id"])
        known = {json.dumps(case["input"], sort_keys=True) for case in ALL_CASES}
        for probe in probes:
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)

    def test_signatures_are_distinct_per_task(self):
        signatures = CHECK.SIGNATURE
        for task in SPEC_IDS:
            keys = set(signatures[task])
            for other in SPEC_IDS:
                if task != other:
                    self.assertFalse(keys <= set(signatures[other]), (task, other))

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
        self.assertIn(
            "NEVER copy words from this table into lines[]; copy ONLY the brief's 4 real lines verbatim.",
            text,
        )
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)


class BriefBudgetTests(unittest.TestCase):
    def test_every_brief_has_four_short_lines(self):
        for case in ALL_CASES:
            lines = json.loads(case["input"])["lines"]
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(sum(len(line) for line in lines), 195, case["id"])
            self.assertEqual(lines[0], "Task: " + case["task_id"], case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertTrue(lines[2].startswith(("Target: ", "Policy: ", "Hq: ", "Gate: ", "Cap: ",
                                                 "Plan: ", "Rules: ", "Setup: ", "Flag: ", "Host: ",
                                                 "Rate: ", "Window: ", "Sale: ", "Fx: ", "Booth: ",
                                                 "Schema: ", "Scan: ", "Limits: ", "Tax: ", "Touch: ")),
                            case["id"])

    def test_no_finding_code_is_heldout_only(self):
        dev_codes = set()
        for case in DEV_CASES:
            dev_codes |= _codes(case)
        held_codes = set()
        for case in HELDOUT_CASES:
            held_codes |= _codes(case)
        self.assertEqual(held_codes - dev_codes, set())
        for code in held_codes:
            self.assertGreater(len(code), 0)
            self.assertLessEqual(len("".join(ch for ch in code if ch.isalnum())), 15)


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_headings_and_equals_are_tolerated(self):
        case = ALL_CASES[0]
        canonical = RENDER.render(case["input"])
        lines = json.loads(case["input"])["lines"]
        tolerant = ["- " + lines[0], "* " + lines[1], lines[2].replace(": ", "= ", 1), lines[3]]
        tolerant.insert(1, "Allocation brief")
        tolerant.insert(2, "task_id: " + case["task_id"])
        self.assertEqual(RENDER.render(_brief(case["task_id"], tolerant)), canonical)

    def test_colon_and_equals_match_for_every_task(self):
        for case in DEV_CASES:
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            swapped = [lines[0], lines[1]] + [line.replace(": ", "= ", 1) for line in lines[2:]]
            self.assertEqual(RENDER.render(_brief(case["task_id"], swapped)), canonical, case["id"])


class RendererGuardTests(unittest.TestCase):
    def _message(self, card_text):
        result = _run_render(card_text)
        self.assertEqual(result.returncode, 1, card_text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_cards_are_rejected_with_rule_only_fix(self):
        self.assertEqual(self._message(""), "FIX: the reply is not valid JSON")
        self.assertEqual(self._message("P90_BOGUS"), "FIX: the reply is not valid JSON")
        self.assertEqual(self._message("{}"), "FIX: the card must have only task_id and lines")
        self.assertEqual(self._message("[]"), "FIX: the reply must be one JSON object")
        self.assertIn("task_id", self._message(_brief("not-a-task", ["Entity: X"])))
        first = json.loads(DEV_CASES[0]["input"])
        self.assertIn("non-empty", self._message(_brief(first["task_id"], [])))
        self.assertIn(
            "angle-bracket placeholders",
            self._message(_brief(first["task_id"], ["Task: x", "Entity: <name> | Date: <date>",
                                                    "Target: <f>", "Squads: <rows>"])),
        )
        self.assertEqual(
            self._message(_brief(first["task_id"], ["Task: x", "Entity: X | Date: 2026-01-01",
                                                    "Other: 1", "Rows: a b"])),
            "FIX: the card is missing a required brief line",
        )

    def test_misrouted_lines_name_the_right_task(self):
        for wrong, right in MISROUTE_PAIRS:
            case = next(case for case in HELDOUT_CASES if case["task_id"] == right)
            lines = json.loads(case["input"])["lines"]
            message = self._message(_brief(wrong, lines))
            self.assertEqual(message, "FIX: copied lines match " + right + " keys, set task_id to " + right)
            fixed = _run_render(_brief(right, lines))
            self.assertEqual(fixed.returncode, 0, fixed.stdout)
            self.assertEqual(json.loads(fixed.stdout)["task_id"], right)


class InputGroundingTests(unittest.TestCase):
    def test_runtime_accepts_every_own_expected(self):
        for case in ALL_CASES:
            output = json.dumps(case["expected"], ensure_ascii=False)
            self.assertEqual(CHECK.check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(CHECK.check_grade(case, output), [], case["id"])

    def test_runtime_rejects_same_task_peer_answers(self):
        by_task = {}
        for case in HELDOUT_CASES:
            by_task.setdefault(case["task_id"], []).append(case)
        for task, cases in by_task.items():
            for index, case in enumerate(cases):
                peer = cases[(index + 1) % len(cases)]
                self.assertNotEqual(peer["expected"], case["expected"])
                peer_output = json.dumps(peer["expected"], ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], peer_output), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, peer_output), [], case["id"])

    def test_runtime_rejects_other_task_answers(self):
        for index, case in enumerate(ALL_CASES):
            peer = ALL_CASES[(index + 9) % len(ALL_CASES)]
            if peer["task_id"] == case["task_id"]:
                continue
            peer_output = json.dumps(peer["expected"], ensure_ascii=False)
            self.assertEqual(CHECK.check_runtime(case["input"], peer_output),
                             ["FIX: output task_id does not match the brief"])
            self.assertNotEqual(CHECK.check_grade(case, peer_output), [])

    def test_runtime_rejects_every_mutated_section(self):
        for case in ALL_CASES:
            for section in CHECK.SECTIONS[case["task_id"]]:
                mutated = dict(case["expected"])
                mutated[section] = _mutate(case["expected"][section])
                self.assertNotEqual(mutated[section], case["expected"][section], case["id"])
                output = json.dumps(mutated, ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], section))
                self.assertNotEqual(CHECK.check_grade(case, output), [], (case["id"], section))

    def test_runtime_rejects_mutated_entity_and_date(self):
        for case in ALL_CASES:
            for key in ("entity", "date"):
                mutated = dict(case["expected"])
                mutated[key] = _mutate(case["expected"][key])
                output = json.dumps(mutated, ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], key))

    def test_fixed_probe_diagnostics_are_case_independent(self):
        probes = ["", "{}", "P90_BOGUS", json.dumps({"p90_probe": "zz"}), "null"]
        for probe in probes:
            seen = {tuple(CHECK.check_runtime(case["input"], probe)) for case in ALL_CASES}
            self.assertEqual(len(seen), 1, probe)
            issues = next(iter(seen))
            self.assertTrue(issues and all(line.startswith("FIX: ") for line in issues), probe)


class ParityTests(unittest.TestCase):
    def test_checker_recomputation_matches_renderer(self):
        for case in ALL_CASES:
            task_id, lines = CHECK._load_brief(case["input"])
            want = CHECK.SOLVERS[task_id](CHECK.Doc(lines))
            self.assertEqual(want, case["expected"], case["id"])
            self.assertEqual(RENDER.SOLVERS[task_id](RENDER.Doc(lines)), case["expected"], case["id"])

    def test_sections_cover_every_solver_key(self):
        for case in ALL_CASES:
            task_id, lines = CHECK._load_brief(case["input"])
            produced = set(CHECK.SOLVERS[task_id](CHECK.Doc(lines)))
            declared = set(CHECK.SECTIONS[task_id]) | {"task_id", "entity", "date", "tie_out"}
            self.assertEqual(produced, declared, task_id)
            tie = case["expected"]["tie_out"]
            self.assertTrue(tie and all(isinstance(value, bool) for value in tie.values()))
            self.assertTrue(all(tie.values()), case["id"])

    def test_splits_are_disjoint_and_distinct(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        self.assertEqual({case["task_id"] for case in DEV_CASES}, set(SPEC_IDS))
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 80)
        self.assertEqual(len({case["input"] for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}), 80)
        for task in SPEC_IDS:
            held = [case for case in HELDOUT_CASES if case["task_id"] == task]
            self.assertEqual(len(held), 3, task)
            self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in held}), 3, task)


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        for case in ALL_CASES:
            rendered = _run_render(case["input"])
            self.assertEqual(rendered.returncode, 0, case["id"])
            self.assertEqual(json.loads(rendered.stdout), case["expected"], case["id"])
            for phase in ("runtime", "grade"):
                result = _run_check(phase, case, rendered.stdout)
                self.assertEqual(result.returncode, 0, (case["id"], phase, result.stdout))
                self.assertEqual(result.stdout.strip(), "PASS", (case["id"], phase))
            graded = _run_check("grade", case, rendered.stdout, mode_flag=True)
            self.assertEqual(graded.returncode, 0, (case["id"], graded.stdout))

    def test_cli_rejects_wrong_answer_and_recovers(self):
        case = ALL_CASES[0]
        peer = ALL_CASES[1]
        wrong = json.dumps(peer["expected"], ensure_ascii=False)
        for phase in ("runtime", "grade"):
            result = _run_check(phase, case, wrong)
            self.assertEqual(result.returncode, 1, (phase, result.stdout))
            self.assertIn("FIX: ", result.stdout)
        good = json.dumps(case["expected"], ensure_ascii=False)
        self.assertEqual(_run_check("runtime", case, good).returncode, 0)
        self.assertEqual(_run_check("grade", case, good).returncode, 0)


if __name__ == "__main__":
    unittest.main()
