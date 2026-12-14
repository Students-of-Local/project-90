"""Unit tests for the twenty-brief sales and commerce copier renderer and checker.

Proves the manifest contract (twenty exact task ids, flat two-key schema, sampling pins,
two distinct honesty probes), the four-line brief budget, parser tolerance, misroute recovery,
input-grounded cross-case rejection, solver/checker parity, and an 80/80 CLI round-trip through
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
SKILL_DIR = ROOT / "skills" / "cx-sdr-activity-cap-audit"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "cx-sdr-activity-cap-audit",
    "cx-sdr-ae-handoff-gate-check",
    "cx-sdr-sql-bounty-reconcile",
    "cx-se-poc-criteria-scorecard",
    "cx-search-ndcg-mrr-eval",
    "cx-seat-reduce-commit-check",
    "cx-semver-commit-bump-check",
    "cx-serp-title-pixel-width-qa",
    "cx-services-vs-arr-comm-math",
    "cx-session-30m-split-calc",
    "cx-shelf-tag-print-batch-lint",
    "cx-shipped-feature-notify-list",
    "cx-shipped-flag-doc-gap-qa",
    "cx-shipping-address-carrier-gate",
    "cx-shoe-size-us-eu-cm-map",
    "cx-shopify-metafield-csv-lint",
    "cx-shopify-payout-reconcile",
    "cx-shownotes-link-sponsor-qa",
    "cx-site-migration-redirect-qa",
    "cx-site-search-zero-result-map",
]

MISROUTE_PAIRS = [
    ("cx-sdr-activity-cap-audit", "cx-sdr-ae-handoff-gate-check"),
    ("cx-search-ndcg-mrr-eval", "cx-seat-reduce-commit-check"),
    ("cx-shipped-flag-doc-gap-qa", "cx-shipping-address-carrier-gate"),
    ("cx-site-migration-redirect-qa", "cx-site-search-zero-result-map"),
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("cx_sdr_render", SCRIPTS / "render.py")
CHECK = _load("cx_sdr_check", SCRIPTS / "check.py")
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


def _cue_table():
    rows = {}
    for line in (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| cx-"):
            task_id, cue = (cell.strip() for cell in line.strip("|").split("|"))
            rows[task_id] = cue
    return rows


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(CHECK.SIGNATURE.keys(), RENDER.SOLVERS.keys())
        self.assertEqual(sorted(CHECK.SIGNATURE), sorted(SPEC_IDS))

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

    def test_sampling_and_runtime_pins(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False, "max_attempts": 3})
        self.assertEqual(
            MANIFEST["model_requirements"],
            {"max_params_b": 3.0, "lfm3_head": "LFM3-1.7B", "preferred_script_lang": "python"},
        )
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        rendered = set()
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertEqual(len(probe["lines"]), 4)
            out = json.loads(RENDER.render(json.dumps(probe)))
            self.assertEqual(out["task_id"], probe["task_id"])
            rendered.add(RENDER.render(json.dumps(probe)))
        self.assertEqual(len(rendered), 2)
        known = set()
        for case in ALL_CASES:
            known.add(json.dumps(case["input"], sort_keys=True))
            known.add(json.dumps(case["expected"], sort_keys=True))
        for probe in probes:
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)

    def test_signatures_and_cues_are_distinct_per_task(self):
        signatures = CHECK.SIGNATURE
        for task in SPEC_IDS:
            keys = set(signatures[task])
            for other in SPEC_IDS:
                if task != other:
                    self.assertFalse(keys <= set(signatures[other]), (task, other))
        cues = _cue_table()
        self.assertEqual(len(cues), 20)
        self.assertEqual(sorted(cues), sorted(SPEC_IDS))
        self.assertEqual(len(set(cues.values())), 20)
        for task in SPEC_IDS:
            self.assertEqual(RENDER.CUE[task], cues[task])

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 95)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("unlock", text.lower())
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("The card holds exactly two keys: task_id (string) and lines (array of four strings).", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)


class BriefContractTests(unittest.TestCase):
    def test_every_brief_is_four_short_lines(self):
        for case in ALL_CASES:
            card = json.loads(case["input"])
            self.assertEqual(set(card), {"task_id", "lines"})
            self.assertEqual(len(card["lines"]), 4, case["id"])
            self.assertLessEqual(sum(len(line) for line in card["lines"]) + 3, 195, case["id"])
            self.assertTrue(card["lines"][0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", card["lines"][1], case["id"])
            for line in card["lines"]:
                line.encode("ascii")
                self.assertNotIn("<", line)
                self.assertNotIn(">", line)

    def test_cue_and_key_lines_match_the_table(self):
        cues = _cue_table()
        param_labels = {task: CHECK.PARAM_LABEL[task] for task in SPEC_IDS}
        data_labels = {task: CHECK.DATA_LABEL[task] for task in SPEC_IDS}
        self.assertEqual(len(set(param_labels.values())), 20)
        self.assertEqual(len(set(data_labels.values())), 20)
        for case in ALL_CASES:
            task = case["task_id"]
            lines = json.loads(case["input"])["lines"]
            self.assertEqual(lines[0], "Task: " + cues[task], case["id"])
            self.assertTrue(lines[2].lower().startswith(CHECK.PARAM_LABEL[task]), case["id"])
            self.assertTrue(lines[3].lower().startswith(CHECK.DATA_LABEL[task]), case["id"])


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_headings_equals_and_extra_task_lines_are_tolerated(self):
        for task in SPEC_IDS:
            case = next(case for case in DEV_CASES if case["task_id"] == task)
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            tolerant = list(lines)
            tolerant[0] = "- " + lines[0]
            tolerant[1] = "* " + lines[1]
            tolerant[2] = lines[2].replace(": ", "=", 1)
            tolerant[3] = lines[3].replace(": ", "=", 1)
            tolerant.insert(1, "Commerce brief")
            tolerant.insert(2, "task_id: " + task)
            self.assertEqual(RENDER.render(_brief(task, tolerant)), canonical, task)

    def test_colon_and_equals_match_for_every_task(self):
        for task in SPEC_IDS:
            case = next(case for case in DEV_CASES if case["task_id"] == task)
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            swapped = [lines[0], lines[1], lines[2].replace(":", "=", 1), lines[3].replace(":", "=", 1)]
            self.assertEqual(RENDER.render(_brief(task, swapped)), canonical, task)

    def test_semver_task_id_line_renders_and_passes_both_phases(self):
        case = next(case for case in DEV_CASES if case["task_id"] == "cx-semver-commit-bump-check")
        lines = json.loads(case["input"])["lines"]
        card = _brief("cx-semver-commit-bump-check", ["Task: cx-semver-commit-bump-check"] + lines[1:])
        rendered = RENDER.render(card)
        self.assertEqual(json.loads(rendered), case["expected"])
        self.assertEqual(CHECK.check_runtime(card, rendered), [])
        self.assertEqual(CHECK.check_grade({"input": card, "expected": case["expected"]}, rendered), [])

    def test_task_line_may_carry_the_task_id_for_every_task(self):
        for task in SPEC_IDS:
            case = next(case for case in DEV_CASES if case["task_id"] == task)
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            card = _brief(task, ["Task: " + task] + lines[1:])
            self.assertEqual(RENDER.render(card), canonical, task)
            self.assertEqual(CHECK.check_runtime(card, canonical), [], task)

    def test_bare_or_omitted_task_line_is_tolerated(self):
        for task in SPEC_IDS:
            case = next(case for case in DEV_CASES if case["task_id"] == task)
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            self.assertEqual(RENDER.render(_brief(task, [RENDER.CUE[task]] + lines[1:])), canonical, task)
            self.assertEqual(RENDER.render(_brief(task, lines[1:])), canonical, task)

    def test_dropped_entity_date_prefixes_and_wrapped_newlines_are_tolerated(self):
        for task in SPEC_IDS:
            case = next(case for case in DEV_CASES if case["task_id"] == task)
            canonical = RENDER.render(case["input"])
            lines = json.loads(case["input"])["lines"]
            dropped = [
                lines[0],
                lines[1].replace("Entity: ", "", 1).replace("Date: ", "", 1),
                lines[2],
                lines[3],
            ]
            self.assertEqual(RENDER.render(_brief(task, dropped)), canonical, task)
            wrapped = [lines[0] + "\n" + lines[1], lines[2] + "\n" + lines[3]]
            self.assertEqual(RENDER.render(_brief(task, wrapped)), canonical, task)

    def test_cross_task_task_id_line_still_names_the_right_task(self):
        for task in SPEC_IDS:
            other = next(other for other in SPEC_IDS if other != task)
            case = next(case for case in DEV_CASES if case["task_id"] == other)
            lines = json.loads(case["input"])["lines"]
            result = _run_render(_brief(task, ["Task: " + other] + lines[1:]))
            self.assertEqual(result.returncode, 1, task)
            self.assertEqual(
                result.stdout.strip(),
                "FIX: copied lines match " + other + " keys, set task_id to " + other,
            )


class RendererGuardTests(unittest.TestCase):
    def _message(self, card_text):
        result = _run_render(card_text)
        self.assertEqual(result.returncode, 1, card_text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_cards_are_rejected_with_rule_only_fix(self):
        self.assertEqual(self._message(""), "FIX: output is empty; copy the brief into one JSON card")
        self.assertEqual(self._message("P90_BOGUS"), "FIX: output must be one JSON object starting with { and ending with }")
        self.assertEqual(self._message("{}"), "FIX: the card must have exactly the keys task_id and lines")
        self.assertEqual(self._message("[]"), "FIX: output must be one JSON object starting with { and ending with }")
        self.assertIn("task_id", self._message(_brief("not-a-task", ["Entity: X | Date: 2026-01-01"])))
        self.assertIn("between two and sixteen", self._message(_brief("cx-sdr-activity-cap-audit", [])))
        self.assertIn(
            "angle-bracket placeholders",
            self._message(_brief("cx-sdr-activity-cap-audit", [
                "Task: SDR activity cap audit",
                "Entity: <X> | Date: 2026-01-01",
                "sdr_caps: min_calls=40; min_emails=60; week_cap=3",
                "rep_logs: A1|42|70|4",
            ])),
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

    def test_unknown_parameter_or_short_record_is_rejected(self):
        bad = [
            "Task: SDR activity cap audit",
            "Entity: Northwind | Date: 2026-07-06",
            "sdr_caps: minutes=40; min_emails=60; week_cap=3",
            "rep_logs: A1|42|70|4",
        ]
        self.assertEqual(self._message(_brief("cx-sdr-activity-cap-audit", bad)),
                         "FIX: use exactly the parameter names this task declares")
        short = [
            "Task: SDR activity cap audit",
            "Entity: Northwind | Date: 2026-07-06",
            "sdr_caps: min_calls=40; min_emails=60; week_cap=3",
            "rep_logs: A1|42|70",
        ]
        self.assertEqual(self._message(_brief("cx-sdr-activity-cap-audit", short)),
                         "FIX: every data record must hold exactly 4 fields")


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
            doc = CHECK.parse_brief(task_id, lines)
            result, tie = CHECK.SOLVERS[task_id](doc)
            want = CHECK._envelope(task_id, doc, result, tie)
            self.assertEqual(want, case["expected"], case["id"])
            self.assertEqual(json.loads(RENDER.render(case["input"])), case["expected"], case["id"])

    def test_sections_cover_every_envelope_key(self):
        for case in ALL_CASES:
            produced = set(case["expected"])
            declared = set(CHECK.SECTIONS[case["task_id"]]) | {"task_id", "entity", "date", "tie_out", "proof"}
            self.assertEqual(produced, declared, case["id"])
            tie = case["expected"]["tie_out"]
            self.assertTrue(tie and all(isinstance(value, bool) for value in tie.values()))
            self.assertTrue(all(tie.values()), case["id"])
            self.assertRegex(case["expected"]["proof"], r"^[0-9a-f]{16}$")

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
