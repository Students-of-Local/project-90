"""Unit tests for the twenty-audit commerce and CX copier renderer and checker.

Proves the manifest contract (twenty exact task ids, flat two-key schema, sampling pins,
two distinct honesty probes), parser tolerance, misroute FIX recovery, input-grounded
cross-case rejection, solver and checker parity, and an 80/80 CLI round-trip through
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
SKILL_DIR = ROOT / "skills" / "cx-gmc-feed-taxonomy-lint"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "cx-gmc-feed-taxonomy-lint",
    "cx-gmroi-turn-earn-index",
    "cx-goodwill-credit-cap-audit",
    "cx-grandfathered-sku-ledger",
    "cx-graphql-dep-caller-gate",
    "cx-growth-ice-score-velocity",
    "cx-gs1-prefix-brand-match",
    "cx-gsc-brand-nonbrand-split",
    "cx-gsc-ctr-curve-opportunity",
    "cx-gsc-striking-distance-rank",
    "cx-gtin-collision-audit",
    "cx-gtm-container-pii-audit",
    "cx-gtm-launch-tier-gate-qa",
    "cx-gwp-threshold-stock-check",
    "cx-har-console-bug-brief",
    "cx-hardware-doa-30d-swap-gate",
    "cx-hazmat-un-wh-check",
    "cx-helpdesk-dlq-sync-reconcile",
    "cx-helpdesk-rbac-perm-audit",
    "cx-helpdesk-trigger-loop-lint",
]

MISROUTE_PAIRS = [
    ("cx-gmc-feed-taxonomy-lint", "cx-gsc-striking-distance-rank"),
    ("cx-gmroi-turn-earn-index", "cx-grandfathered-sku-ledger"),
    ("cx-helpdesk-dlq-sync-reconcile", "cx-helpdesk-rbac-perm-audit"),
    ("cx-har-console-bug-brief", "cx-hazmat-un-wh-check"),
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("cxgmc_render", SCRIPTS / "render.py")
CHECK = _load("cxgmc_check", SCRIPTS / "check.py")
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
    for old, new in (("1", "2"), ("2", "3"), ("a", "b"), ("A", "B"), ("e", "f"), ("m", "n"), ("o", "p"), ("s", "t")):
        if old in text:
            changed = json.loads(text.replace(old, new, 1))
            if changed != value:
                return changed
    return "tampered"


def _brief(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": list(lines)})


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SIGNATURE), sorted(SPEC_IDS))
        self.assertEqual(set(RENDER.SOLVERS), set(SPEC_IDS))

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
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            rendered = json.loads(RENDER.render(json.dumps(probe)))
            self.assertEqual(rendered["task_id"], probe["task_id"])
        known = set()
        for case in ALL_CASES:
            known.add(json.dumps(case["input"], sort_keys=True))
            known.add(json.dumps(case["expected"], sort_keys=True))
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
        self.assertIn("NEVER copy words from this table into lines[]; copy ONLY the brief's 4 real lines verbatim.", text)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_headings_equals_and_task_lines_are_tolerated(self):
        base = ALL_CASES[0]
        canonical = RENDER.render(base["input"])
        lines = json.loads(base["input"])["lines"]
        tolerant = [lines[0], "- " + lines[1], lines[2].replace(": ", "=", 1), "* " + lines[3]]
        tolerant.insert(1, "Feed brief heading")
        tolerant.insert(2, "task_id: cx-gmc-feed-taxonomy-lint")
        self.assertEqual(RENDER.render(_brief("cx-gmc-feed-taxonomy-lint", tolerant)), canonical)

    def test_colon_and_equals_match_for_every_task(self):
        for task in SPEC_IDS:
            case = next(case for case in DEV_CASES if case["task_id"] == task)
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            swapped = [lines[0]] + [line.replace(":", "=", 1) if ":" in line else line for line in lines[1:]]
            self.assertEqual(RENDER.render(_brief(task, swapped)), canonical, task)

    def test_rbac_header_without_entity_prefix_and_bare_cues(self):
        case = next(case for case in DEV_CASES if case["id"] == "cx-helpdesk-rbac-perm-audit-dev-01")
        lines = [
            "Zendesk Jira DLQ reconcile",
            "Helpdesk RBAC dormant audit",
            "Agent Roster | Date: 2026-08-01",
            "Aging: 60 days | Restricted: export; token",
            "Agents: A-1 lead active 5 -; A-2 agent active 75 export",
        ]
        rendered = RENDER.render(_brief("cx-helpdesk-rbac-perm-audit", lines))
        self.assertEqual(json.loads(rendered), case["expected"])
        self.assertEqual(
            RENDER.render(_brief("cx-helpdesk-rbac-perm-audit", [lines[0], lines[2].replace("Date: ", "Date="), lines[3], lines[4]])),
            rendered,
        )
        for phase in ("runtime", "grade"):
            result = _run_check(phase, case, rendered)
            self.assertEqual(result.returncode, 0, (phase, result.stdout))
            self.assertEqual(result.stdout.strip(), "PASS", phase)
        kept = RENDER.render(
            _brief(
                "cx-helpdesk-rbac-perm-audit",
                ["Entity: Real Roster | Date: 2026-08-01", lines[2], lines[3], lines[4]],
            )
        )
        self.assertEqual(json.loads(kept)["entity"], "Real Roster")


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
        self.assertIn("non-empty", self._message(_brief("cx-gmc-feed-taxonomy-lint", [])))
        self.assertIn(
            "angle-bracket placeholders",
            self._message(_brief("cx-gmc-feed-taxonomy-lint", ["Task: GMC feed attribute lint", "Entity: <E> | Date: <D>",
                                                                 "Feed: <F>", "Catalog: <C>"])),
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
            issues = CHECK.check_runtime(case["input"], peer_output)
            self.assertEqual(issues, ["FIX: output task_id does not match the brief"])
            self.assertNotEqual(CHECK.check_grade(case, peer_output), [])

    def test_runtime_rejects_every_mutated_section(self):
        for case in ALL_CASES:
            section = CHECK.SECTIONS[case["task_id"]][0]
            mutated = dict(case["expected"])
            mutated[section] = _mutate(case["expected"][section])
            self.assertNotEqual(mutated[section], case["expected"][section], case["id"])
            output = json.dumps(mutated, ensure_ascii=False)
            self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], case["id"])
            self.assertNotEqual(CHECK.check_grade(case, output), [], case["id"])

    def test_runtime_rejects_copy_slips_in_entity_and_date(self):
        for case in ALL_CASES[:10]:
            for key in ("entity", "date"):
                mutated = dict(case["expected"])
                mutated[key] = "1999-01-01" if key == "date" else mutated[key] + " Ltd"
                output = json.dumps(mutated, ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, output), [], case["id"])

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
    def test_checker_recomputation_matches_renderer(self):
        for case in ALL_CASES:
            task_id, lines = CHECK._load_brief(case["input"])
            doc = CHECK.Doc(lines)
            want = CHECK.SOLVERS[task_id](doc)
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

    def test_splits_are_disjoint_and_distinct(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        self.assertEqual({case["task_id"] for case in DEV_CASES}, set(SPEC_IDS))
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["input"], sort_keys=True) for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}), 80)
        for task in SPEC_IDS:
            held = [case for case in HELDOUT_CASES if case["task_id"] == task]
            self.assertGreaterEqual(len(held), 3, task)
            self.assertGreaterEqual(len({json.dumps(case["expected"], sort_keys=True) for case in held}), 3, task)

    def test_every_brief_is_four_lines_and_short(self):
        for case in ALL_CASES:
            lines = json.loads(case["input"])["lines"]
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(sum(len(line) for line in lines), 195, case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertTrue(lines[1].startswith("Entity: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            for line in lines:
                line.encode("ascii")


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
