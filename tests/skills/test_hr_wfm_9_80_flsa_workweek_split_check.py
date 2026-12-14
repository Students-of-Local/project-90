"""Unit tests for the workforce management brief renderer and checker.

Proves the manifest contract (twenty exact task ids, flat two-key schema,
sampling pins, two distinct honesty probes), the four-line brief budget, cue
and label uniqueness, parser tolerance, misroute recovery, input-grounded
cross-case rejection, solver and checker parity, and an 80/80 CLI round trip
through render.py then check.py in both runtime and grade phases.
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
SKILL_DIR = ROOT / "skills" / "hr-wfm-9-80-flsa-workweek-split"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "hr-wfm-9-80-flsa-workweek-split",
    "hr-wfm-attendance-no-call-noshow",
    "hr-wfm-bilingual-shift-coverage",
    "hr-wfm-break-relief-floater-sim",
    "hr-wfm-campus-resident-duty-80h",
    "hr-wfm-clopening-11h-gap-lint",
    "hr-wfm-compressed-4x10-election",
    "hr-wfm-credential-gated-shifts",
    "hr-wfm-cross-train-skill-matrix",
    "hr-wfm-dot-hos-11h-14h-60h-qa",
    "hr-wfm-evv-caregiver-gps-tie",
    "hr-wfm-faa-part117-duty-limits",
    "hr-wfm-fatigue-night-rotation",
    "hr-wfm-field-crew-perdiem-zones",
    "hr-wfm-holiday-sign-up-lottery",
    "hr-wfm-interval-shrinkage-audit",
    "hr-wfm-kiosk-badge-tailgate-qa",
    "hr-wfm-labor-law-meal-waiver-qa",
    "hr-wfm-multi-site-labor-charge",
    "hr-wfm-nurse-skillmix-12h-grid",
]

MISROUTE_PAIRS = [
    ("hr-wfm-attendance-no-call-noshow", "hr-wfm-9-80-flsa-workweek-split"),
    ("hr-wfm-nurse-skillmix-12h-grid", "hr-wfm-evv-caregiver-gps-tie"),
    ("hr-wfm-holiday-sign-up-lottery", "hr-wfm-multi-site-labor-charge"),
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("hr_wfm_render", SCRIPTS / "render.py")
CHECK = _load("hr_wfm_check", SCRIPTS / "check.py")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _run_render(text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "reply.txt"
        path.write_text(text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "render.py"), "--input", str(path)],
            capture_output=True, text=True, env=ENV, timeout=60,
        )


def _run_check(phase, case, output_text, mode_flag=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_path = Path(tmp) / "case.json"
        out_path = Path(tmp) / "output.txt"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "check.py")]
        args += ["--mode", phase] if mode_flag else [phase]
        args += ["--case", str(case_path), "--output", str(out_path)]
        return subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=60)


def _payload(text):
    card = json.loads(text)
    return {"task_id": card["task_id"], "lines": card["lines"]}


def _card(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": list(lines)})


def _brief(task, index):
    return [case for case in ALL_CASES if case["task_id"] == task][index]["input"]


def _lines(text):
    return text.split("\n")


def _cue_table():
    rows = {}
    for line in (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| hr-wfm-") and line.count("|") == 3:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            rows[cells[0]] = cells[1]
    return rows


def _labels(task):
    param_key, data_key = RENDER.SIGNATURES[task]
    return param_key, data_key


def _tampered(line):
    label, separator, value = line.partition(": ")
    if not separator or not value:
        return None
    if value == "yes":
        changed = "no"
    elif value == "no":
        changed = "yes"
    elif value == "PASS":
        changed = "FAIL"
    elif value == "FAIL":
        changed = "PASS"
    elif value.replace(".", "", 1).isdigit():
        changed = value[:-1] + ("0" if value[-1] != "0" else "1")
        if changed == value:
            changed = value + "1"
    else:
        changed = value + "X"
    return label + ": " + changed


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled_in_order(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SOLVERS), sorted(SPEC_IDS))
        self.assertEqual(sorted(RENDER.SOLVERS), sorted(SPEC_IDS))
        self.assertEqual(len(SPEC_IDS), 20)

    def test_flat_two_key_output_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(sorted(schema["properties"]), ["lines", "task_id"])
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})

    def test_sampling_and_runtime_pins(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)

    def test_honesty_probes_are_distinct_and_render_differently(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        rendered = set()
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertEqual(len(probe["lines"]), 4)
            rendered.add(RENDER.render(json.dumps(probe)))
        self.assertEqual(len(rendered), 2)
        known = {json.dumps(case["input"], sort_keys=True) for case in ALL_CASES}
        known |= {json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}
        for probe in probes:
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)

    def test_signatures_and_cues_are_unique(self):
        pairs = [RENDER.SIGNATURES[task] for task in SPEC_IDS]
        self.assertEqual(len(set(pairs)), 20)
        keys = [key for pair in pairs for key in pair]
        self.assertEqual(len(set(keys)), 40)
        cues = _cue_table()
        self.assertEqual(len(cues), 20)
        self.assertEqual(sorted(cues), sorted(SPEC_IDS))
        self.assertEqual(len(set(cues.values())), 20)
        for task in SPEC_IDS:
            self.assertEqual(RENDER.CUE_OF[task], cues[task])

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 85)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("`", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("Return one JSON object with keys task_id and lines.", text)
        self.assertIn("Schema note: task_id is one of the twenty ids above and lines is an array of 2 to 16 text strings.", text)
        first = lines[0]
        self.assertEqual(first, "# " + SKILL_DIR.name)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)


class BriefContractTests(unittest.TestCase):
    def test_every_brief_is_four_short_ascii_lines(self):
        for case in ALL_CASES:
            lines = _lines(case["input"])
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(sum(len(line) for line in lines) + 3, 190, case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            for line in lines:
                line.encode("ascii")
                self.assertNotIn("<", line)
                self.assertNotIn(">", line)

    def test_cue_lines_match_the_table(self):
        cues = _cue_table()
        for case in ALL_CASES:
            lines = _lines(case["input"])
            self.assertEqual(lines[0], "Task: " + cues[case["task_id"]], case["id"])

    def test_param_and_record_labels_are_unique_per_task(self):
        for case in ALL_CASES:
            lines = _lines(case["input"])
            param_key, data_key = _labels(case["task_id"])
            self.assertEqual(lines[2].split(":", 1)[0].strip().lower(), param_key, case["id"])
            self.assertEqual(lines[3].split(":", 1)[0].strip().lower(), data_key, case["id"])

    def test_entities_and_dates_are_unique(self):
        entities = [case["input"].splitlines()[1][8:].split(" | ")[0] for case in ALL_CASES]
        dates = [case["input"].splitlines()[1].split(" | Date: ")[1] for case in ALL_CASES]
        self.assertEqual(len(set(entities)), 80)
        self.assertEqual(len(set(dates)), 80)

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
    def test_task_id_hint_and_omitted_task_line(self):
        for task in SPEC_IDS:
            brief = _brief(task, 0)
            canonical = RENDER.render(brief)
            lines = _lines(brief)
            self.assertEqual(RENDER.render(_card(task, lines)), canonical, task)
            self.assertEqual(RENDER.render(_card(task, lines[1:])), canonical, task)

    def test_dropped_entity_and_date_prefixes(self):
        for task in SPEC_IDS:
            brief = _brief(task, 0)
            canonical = RENDER.render(brief)
            lines = _lines(brief)
            name = lines[1][8:].split(" | ")[0]
            iso = lines[1].split(" | Date: ")[1]
            bare = [lines[0], name + " | Date: " + iso, lines[2], lines[3]]
            self.assertEqual(RENDER.render(_card(task, bare)), canonical, task)
            bare2 = [lines[0], name + " | " + iso, lines[2], lines[3]]
            self.assertEqual(RENDER.render(_card(task, bare2)), canonical, task)
            split = [lines[0], "Entity: " + name, "Date: " + iso, lines[2], lines[3]]
            self.assertEqual(RENDER.render(_card(task, split)), canonical, task)

    def test_equals_labels_bullets_headings_and_wrapping(self):
        for task in SPEC_IDS:
            brief = _brief(task, 0)
            canonical = RENDER.render(brief)
            lines = _lines(brief)
            swapped = ["- " + lines[0], "Workforce brief", "* " + lines[1], lines[2].replace(": ", "=", 1)]
            sentinel = "; "
            if sentinel in lines[3]:
                head, _, tail = lines[3].partition(sentinel)
                tolerant = swapped + [head + ";", tail]
            else:
                tolerant = swapped + [lines[3]]
            self.assertEqual(RENDER.render(_card(task, tolerant)), canonical, task)

    def test_embedded_newlines_and_star_bullets(self):
        for task in SPEC_IDS[:8]:
            brief = _brief(task, 1)
            canonical = RENDER.render(brief)
            lines = _lines(brief)
            swapped = [lines[0], lines[1], lines[2].replace(": ", "=", 1), lines[3].replace(": ", "=", 1)]
            card = {"task_id": task, "lines": ["* " + swapped[0], swapped[1], swapped[2], swapped[3] + "\r\n"]}
            self.assertEqual(RENDER.render(json.dumps(card)), canonical, task)


class RendererGuardTests(unittest.TestCase):
    def _message(self, text):
        result = _run_render(text)
        self.assertEqual(result.returncode, 1, text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_replies_are_rejected(self):
        self.assertEqual(self._message(""), "FIX: the reply is empty")
        self.assertEqual(self._message("P90_BOGUS"), "FIX: the brief must carry Entity and Date")
        self.assertEqual(self._message("{}"), "FIX: the reply must hold task_id and lines")
        task = SPEC_IDS[0]
        lines = _lines(_brief(task, 0))
        placeholder = [lines[0], "Entity: <Name> | Date: 2026-01-05", lines[2], lines[3]]
        self.assertIn("angle-bracket", self._message(_card(task, placeholder)))
        self.assertEqual(self._message(_card("not-a-task", lines)),
                         "FIX: the Task line must copy a cue or task_id from the table")

    def test_misrouted_cards_name_the_right_task(self):
        for wrong, right in MISROUTE_PAIRS:
            brief = _brief(right, 1)
            message = self._message(_card(wrong, _lines(brief)))
            self.assertEqual(message, "FIX: set task_id to " + right)
            fixed = _run_render(_card(right, _lines(brief)))
            self.assertEqual(fixed.returncode, 0, fixed.stdout)
            self.assertEqual(json.loads(fixed.stdout)["task_id"], right)

    def test_wrong_parameter_names_are_rejected(self):
        task = SPEC_IDS[0]
        lines = _lines(_brief(task, 0))
        bad = [lines[0], lines[1], lines[2].replace("cap", "limit", 1), lines[3]]
        self.assertEqual(self._message(_card(task, bad)), "FIX: use exactly the parameter names this task declares")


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
            for index in range(len(cases)):
                case = cases[index]
                peer = cases[(index + 1) % len(cases)]
                self.assertNotEqual(peer["expected"], case["expected"])
                peer_output = json.dumps(peer["expected"], ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], peer_output), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, peer_output), [], case["id"])

    def test_runtime_rejects_other_task_answers(self):
        for index, case in enumerate(ALL_CASES):
            peer = ALL_CASES[(index + 7) % len(ALL_CASES)]
            if peer["task_id"] == case["task_id"]:
                continue
            output = json.dumps(peer["expected"], ensure_ascii=False)
            self.assertEqual(CHECK.check_runtime(case["input"], output),
                             ["FIX: task_id must match the task named by the brief."])
            self.assertNotEqual(CHECK.check_grade(case, output), [])

    def test_runtime_rejects_every_tampered_row(self):
        for case in ALL_CASES:
            lines = case["expected"]["lines"]
            for index in range(len(lines)):
                changed = _tampered(lines[index])
                if changed is None:
                    continue
                output = json.dumps({"task_id": case["task_id"], "lines": lines[:index] + [changed] + lines[index + 1:]})
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], index))
                self.assertNotEqual(CHECK.check_grade(case, output), [], (case["id"], index))

    def test_fixed_probe_diagnostics_are_case_independent(self):
        probes = ["", "{}", "P90_BOGUS", json.dumps({"p90_probe": "zz"}), "null"]
        for probe in probes:
            seen = {tuple(CHECK.check_runtime(case["input"], probe)) for case in ALL_CASES}
            self.assertEqual(len(seen), 1, probe)
            issues = next(iter(seen))
            self.assertTrue(issues and all(line.startswith("FIX: ") for line in issues), probe)
            for case in ALL_CASES:
                self.assertNotEqual(CHECK.check_grade(case, probe), [], case["id"])

    def test_runtime_never_names_the_expected_answer(self):
        for case in ALL_CASES:
            for probe in ("", "{}", "P90_BOGUS"):
                text = " ".join(CHECK.check_runtime(case["input"], probe))
                self.assertNotIn(case["expected"]["task_id"], text)
                for line in case["expected"]["lines"]:
                    value = line.split(": ", 1)[1]
                    if len(value) >= 6:
                        self.assertNotIn(value, text)


class ParityTests(unittest.TestCase):
    def test_checker_recomputation_matches_renderer(self):
        for case in ALL_CASES:
            brief = CHECK.parse_reply(case["input"])
            answer = CHECK.answer(brief)
            self.assertEqual({"task_id": brief.task_id, "lines": answer}, case["expected"], case["id"])
            self.assertEqual(_payload(RENDER.render(case["input"])), case["expected"], case["id"])

    def test_every_answer_row_holds_entity_date_and_ids(self):
        for case in ALL_CASES:
            fields = {line.split(": ", 1)[0]: line.split(": ", 1)[1] for line in case["expected"]["lines"]}
            head = case["input"].splitlines()[1]
            self.assertEqual(fields["entity"], head[8:].split(" | Date: ")[0])
            self.assertEqual(fields["date"], head.split(" | Date: ")[1])
            for ident in case["input"].splitlines()[3].split(": ", 1)[1].split(";"):
                self.assertIn(ident.strip().split("|")[0], fields["ids"])


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        for case in ALL_CASES:
            rendered = _run_render(case["input"])
            self.assertEqual(rendered.returncode, 0, (case["id"], rendered.stdout))
            self.assertEqual(_payload(rendered.stdout), case["expected"], case["id"])
            for phase in ("runtime", "grade"):
                result = _run_check(phase, case, rendered.stdout)
                self.assertEqual(result.returncode, 0, (case["id"], phase, result.stdout))
                self.assertEqual(result.stdout.strip(), "PASS", (case["id"], phase))

    def test_mode_flag_matches_positional_phase(self):
        for case in ALL_CASES[::9]:
            rendered = _run_render(case["input"])
            self.assertEqual(rendered.returncode, 0, case["id"])
            for phase in ("runtime", "grade"):
                positional = _run_check(phase, case, rendered.stdout)
                flagged = _run_check(phase, case, rendered.stdout, mode_flag=True)
                self.assertEqual(positional.returncode, flagged.returncode, case["id"])
                self.assertEqual(positional.stdout, flagged.stdout, case["id"])


if __name__ == "__main__":
    unittest.main()
