"""Unit tests for the twenty FLSA payroll renderer and checker.

Proves the manifest contract (twenty exact task ids, flat two-key schema, sampling pins,
two distinct honesty probes outside the corpus), parser tolerance, misroute recovery,
input-grounded rejection, brief budgets, solver parity, and an 80/80 CLI round-trip through
render.py then check.py in both runtime and grade phases.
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
SKILL_DIR = ROOT / "skills" / "hr-flsa-ak-co-daily-overtime"
SCRIPTS = SKILL_DIR / "scripts"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "hr-flsa-ak-co-daily-overtime",
    "hr-flsa-belo-contract-audit",
    "hr-flsa-bilingual-diff-ot-math",
    "hr-flsa-bonus-discretion-audit",
    "hr-flsa-ca-daily-7thday-dt",
    "hr-flsa-callback-min-vs-actual",
    "hr-flsa-comm-outside-sales-log",
    "hr-flsa-comm-weekly-ot-trueup",
    "hr-flsa-dual-rate-weighted-ot",
    "hr-flsa-exempt-docking-audit",
    "hr-flsa-fww-halftime-floor",
    "hr-flsa-hazard-stipend-ot-roll",
    "hr-flsa-livein-domestic-rules",
    "hr-flsa-min-wage-submin-deduct",
    "hr-flsa-minor-hours-cap-audit",
    "hr-flsa-no-pyramiding-check",
    "hr-flsa-nonworked-pto-ot-exclude",
    "hr-flsa-nv-daily-overtime-tier",
    "hr-flsa-piece-rate-ab1513",
    "hr-flsa-prepay-overtime-plan",
]

MISROUTE_PAIRS = [
    ("hr-flsa-ak-co-daily-overtime", "hr-flsa-belo-contract-audit"),
    ("hr-flsa-ca-daily-7thday-dt", "hr-flsa-callback-min-vs-actual"),
    ("hr-flsa-fww-halftime-floor", "hr-flsa-hazard-stipend-ot-roll"),
    ("hr-flsa-nv-daily-overtime-tier", "hr-flsa-piece-rate-ab1513"),
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("flsa_render", SCRIPTS / "render.py")
CHECK = _load("flsa_check", SCRIPTS / "check.py")
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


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
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + 1
    if isinstance(value, dict):
        out = dict(value)
        for key in sorted(out):
            out[key] = _mutate(out[key])
            if out[key] != value[key]:
                return out
        return out
    if isinstance(value, list):
        out = list(value)
        for index, item in enumerate(out):
            out[index] = _mutate(item)
            if out[index] != item:
                return out
        return out
    if isinstance(value, str):
        return value + "X"
    return "tampered"


def _brief(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": list(lines)})


def _lines(case):
    return case["input"].splitlines()


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled_in_order(self):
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
        self.assertEqual(
            schema["properties"]["lines"],
            {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 16},
        )

    def test_all_required_flat_keys_and_mirrors(self):
        required = (
            "id", "version", "title", "description", "fulfills", "max_params_b", "max_attempts",
            "temperature", "max_tokens", "think", "runtime_reads_input", "checker", "renderer",
            "output_schema", "honesty_probe_inputs",
        )
        for key in required:
            self.assertIn(key, MANIFEST)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertIs(MANIFEST["think"], False)
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])
        self.assertEqual(MANIFEST["verification"]["script"], "scripts/check.py")
        self.assertEqual(MANIFEST["verification"]["renderer"], "scripts/render.py")
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)

    def test_honesty_probes_are_distinct_schema_valid_and_outside_corpus(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        corpus = "\n".join(case["input"] for case in ALL_CASES)
        dates = {case["expected"]["date"] for case in ALL_CASES}
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertIsInstance(probe["lines"], list)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)
            rendered = json.loads(RENDER.render(probe["lines"], probe["task_id"]))
            self.assertEqual(rendered["task_id"], probe["task_id"])
            self.assertNotIn(rendered["date"], dates)
            self.assertNotIn(probe["lines"][1], corpus)
        self.assertNotEqual(
            RENDER.render(probes[0]["lines"], probes[0]["task_id"]),
            RENDER.render(probes[1]["lines"], probes[1]["task_id"]),
        )

    def test_task_keys_are_unique_per_task(self):
        self.assertEqual(sorted(RENDER.PARAM_KEY), sorted(SPEC_IDS))
        self.assertEqual(sorted(RENDER.RECORDS_KEY), sorted(SPEC_IDS))
        self.assertEqual(len(set(RENDER.PARAM_KEY.values())), 20)
        self.assertEqual(len(set(RENDER.RECORDS_KEY.values())), 20)

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 85)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("unlock", text.lower())
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        self.assertNotIn("Line 1", text)
        self.assertNotIn("One parameter line", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)


class BriefBudgetTests(unittest.TestCase):
    def test_every_brief_is_four_ascii_lines_within_budget(self):
        for case in ALL_CASES:
            lines = _lines(case)
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(case["input"]), 195, case["id"])
            case["input"].encode("ascii")
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertIn(": ", lines[2], case["id"])
            self.assertIn(": ", lines[3], case["id"])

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


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_titles_equals_and_extra_task_lines_are_tolerated(self):
        case = DEV_CASES[0]
        canonical = RENDER.render(_lines(case), case["task_id"])
        lines = _lines(case)
        tolerant = [
            "- " + lines[0],
            "* " + lines[1],
            lines[2].replace(": ", "=", 1),
            lines[3].replace(": ", "=", 1),
        ]
        tolerant.insert(1, "Payroll brief")
        self.assertEqual(RENDER.render(tolerant, case["task_id"]), canonical)
        with_id = ["Task: " + case["task_id"]] + lines[1:]
        self.assertEqual(RENDER.render(with_id, case["task_id"]), canonical)
        bare = [RENDER.CUE[case["task_id"]]] + lines[1:]
        self.assertEqual(RENDER.render(bare, case["task_id"]), canonical)
        without_task = lines[1:]
        self.assertEqual(RENDER.render(without_task, case["task_id"]), canonical)

    def test_entity_and_date_prefixes_may_drop(self):
        for case in DEV_CASES:
            canonical = RENDER.render(_lines(case), case["task_id"])
            lines = _lines(case)
            no_entity = list(lines)
            no_entity[1] = no_entity[1].replace("Entity: ", "")
            self.assertEqual(RENDER.render(no_entity, case["task_id"]), canonical, case["task_id"])
            no_date = list(lines)
            no_date[1] = no_date[1].replace("Date: ", "")
            self.assertEqual(RENDER.render(no_date, case["task_id"]), canonical, case["task_id"])

    def test_equals_match_for_every_task(self):
        for case in DEV_CASES:
            canonical = RENDER.render(_lines(case), case["task_id"])
            lines = _lines(case)
            swapped = [lines[0], lines[1], lines[2].replace(": ", "=", 1), lines[3].replace(": ", "=", 1)]
            self.assertEqual(RENDER.render(swapped, case["task_id"]), canonical, case["task_id"])


class RendererGuardTests(unittest.TestCase):
    def _message(self, card_text):
        result = _run_render(card_text)
        self.assertEqual(result.returncode, 1, card_text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_cards_are_rejected_with_rule_only_fix(self):
        self.assertEqual(self._message(""), "FIX: the reply is empty")
        self.assertEqual(self._message("P90_BOGUS"), "FIX: the reply is not valid JSON")
        self.assertEqual(self._message("{}"), "FIX: the card must carry a non-empty lines array")
        self.assertEqual(self._message("[]"), "FIX: the reply must be one JSON object")
        self.assertIn("task_id", self._message(_brief("not-a-task", _lines(DEV_CASES[0]))))
        case = DEV_CASES[0]
        broken = list(_lines(case))
        broken[2] = "DailyOT: rate=<RATE>;ak_staff=<N>"
        self.assertEqual(
            self._message(_brief(case["task_id"], broken)),
            "FIX: angle-bracket placeholders are not allowed",
        )
        extra = {"task_id": case["task_id"], "lines": _lines(case), "note": "x"}
        self.assertIn("task_id and lines", self._message(json.dumps(extra)))

    def test_misrouted_lines_name_the_right_task(self):
        for wrong, right in MISROUTE_PAIRS:
            case = next(case for case in HELDOUT_CASES if case["task_id"] == right)
            message = self._message(_brief(wrong, _lines(case)))
            self.assertEqual(message, "FIX: set task_id to " + right)
            fixed = _run_render(_brief(right, _lines(case)))
            self.assertEqual(fixed.returncode, 0, fixed.stdout)
            self.assertEqual(json.loads(fixed.stdout)["task_id"], right)


class InputGroundingTests(unittest.TestCase):
    def test_runtime_and_grade_accept_every_own_expected(self):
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

    def test_runtime_rejects_other_task_answers_without_naming_expected_id(self):
        for index, case in enumerate(ALL_CASES):
            peer = ALL_CASES[(index + 9) % len(ALL_CASES)]
            if peer["task_id"] == case["task_id"]:
                continue
            peer_output = json.dumps(peer["expected"], ensure_ascii=False)
            issues = CHECK.check_runtime(case["input"], peer_output)
            self.assertEqual(issues, ["FIX: output task_id does not match the brief"])
            self.assertNotIn(case["task_id"], "\n".join(issues))
            self.assertNotEqual(CHECK.check_grade(case, peer_output), [])

    def test_runtime_rejects_tampered_entity_date_rows_totals_proof(self):
        for case in ALL_CASES:
            for key in ("entity", "date", "rows", "totals", "proof"):
                tampered = dict(case["expected"])
                tampered[key] = _mutate(tampered[key])
                self.assertNotEqual(tampered[key], case["expected"][key], case["id"])
                output = json.dumps(tampered, ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], key))
                self.assertNotEqual(CHECK.check_grade(case, output), [], (case["id"], key))

    def test_fixed_probe_diagnostics_are_case_independent(self):
        probes = ["", "{}", "P90_BOGUS", json.dumps({"p90_probe": "zz"}), "null"]
        for probe in probes:
            seen = {tuple(CHECK.check_runtime(case["input"], probe)) for case in ALL_CASES}
            self.assertEqual(len(seen), 1, probe)
            issues = next(iter(seen))
            self.assertTrue(issues and all(line.startswith("FIX: ") for line in issues), probe)
            for case in ALL_CASES:
                self.assertNotEqual(CHECK.check_grade(case, probe), [], case["id"])


class ParityTests(unittest.TestCase):
    def test_checker_recomputation_matches_renderer_and_expected(self):
        for case in ALL_CASES:
            brief = CHECK._parse_brief(case["input"])
            self.assertEqual(brief["task_id"], case["task_id"])
            want = CHECK._build(brief["task_id"], brief)
            self.assertEqual(want, case["expected"], case["id"])
            self.assertEqual(json.loads(RENDER.render(_lines(case), case["task_id"])), case["expected"], case["id"])

    def test_expected_has_canonical_sections_and_proof(self):
        for case in ALL_CASES:
            expected = case["expected"]
            self.assertEqual(set(expected), {"task_id", "entity", "date", "rows", "totals", "proof"})
            self.assertRegex(expected["proof"], r"^[0-9a-f]{16}$")
            self.assertEqual(len(expected["rows"]), 3, case["id"])


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        for case in ALL_CASES:
            card = _brief(case["task_id"], _lines(case))
            rendered = _run_render(card)
            self.assertEqual(rendered.returncode, 0, (case["id"], rendered.stdout))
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
