"""Tests for the gov-trv-hackathon-team-track-fit Project 90 skill.

Covers the manifest contract, the four-line brief layout, the twenty dedicated
solvers, tolerant prefix-free parsing, the route hint, malformed cards, the
case-blind runtime layer, the twenty graders, tampering, split disjointness and
the 80-case CLI round trip.
"""

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "gov-trv-hackathon-team-track-fit"

TASK_IDS = (
    "gov-trv-hackathon-team-track-fit",
    "gov-trv-hostel-dorm-bunk-assign",
    "gov-trv-hotel-franchise-royalty-tie",
    "gov-trv-hotel-night-audit-tie",
    "gov-trv-hotel-overbook-walk-cost",
    "gov-trv-housekeeping-credit-board",
    "gov-trv-housing-bureau-multihotel",
    "gov-trv-incidental-valet-lateout",
    "gov-trv-irs-meal-entertain-50pct",
    "gov-trv-longstay-30day-tax-exempt",
    "gov-trv-lost-receipt-affidavit-qa",
    "gov-trv-loyalty-redemption-reimb",
    "gov-trv-marina-slip-loa-draft-fit",
    "gov-trv-mie-provided-meal-deduct",
    "gov-trv-motorcoach-fmcsa-10h-15h",
    "gov-trv-museum-timed-entry-pacing",
    "gov-trv-ota-expedia-comm-reconcile",
    "gov-trv-party-rental-weekend-inv",
    "gov-trv-pos-toast-square-daily-tie",
    "gov-trv-poster-board-grid-assign",
)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("gov_trv_hackathon_team_track_fit_render", _SKILL / "scripts" / "render.py")
check = _load("gov_trv_hackathon_team_track_fit_check", _SKILL / "scripts" / "check.py")


def _cases(name):
    return [
        json.loads(line)
        for line in (_SKILL / "evals" / name).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


MANIFEST = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
DEV = _cases("dev.jsonl")
HELDOUT = _cases("heldout.jsonl")
ALL = DEV + HELDOUT
BY_ID = {case["id"]: case for case in ALL}
BY_TASK = {task_id: [case for case in ALL if case["task_id"] == task_id] for task_id in TASK_IDS}


def card_for(case):
    return {"task_id": case["task_id"], "lines": case["input"].splitlines()}


def result_for(case):
    return render.render_card(card_for(case))


def rendered_text(case):
    return json.dumps(result_for(case), sort_keys=True, separators=(",", ":"))


def expected_text(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


class ManifestTests(unittest.TestCase):
    def test_manifest_lists_all_twenty_tasks_in_spec_order(self):
        self.assertEqual(tuple(MANIFEST["fulfills"]), TASK_IDS)
        enum = MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        self.assertEqual(tuple(enum), TASK_IDS)

    def test_manifest_carries_the_required_flat_keys(self):
        for key in (
            "id", "version", "title", "description", "fulfills", "max_params_b",
            "max_attempts", "temperature", "max_tokens", "think", "runtime_reads_input",
            "checker", "renderer", "output_schema", "honesty_probe_inputs",
            "model_requirements", "sampling", "verification",
        ):
            self.assertIn(key, MANIFEST)
        self.assertEqual(MANIFEST["id"], _SKILL.name)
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

    def test_output_schema_is_flat_and_two_key(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["items"], {"type": "string"})
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_two_honesty_probes_are_distinct_cards_outside_the_corpus(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        dates = {re.search(r"\d{4}-\d{2}-\d{2}", line).group(0) for probe in probes for line in probe["lines"] if re.search(r"\d{4}-\d{2}-\d{2}", line)}
        self.assertIn("2027-04-11", dates)
        self.assertIn("2027-04-19", dates)
        corpus = {case["input"] for case in ALL}
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertEqual(len(probe["lines"]), 4)
            self.assertNotIn("\n".join(probe["lines"]), corpus)
            self.assertEqual(render.render_card(probe)["task_id"], probe["task_id"])
        self.assertNotEqual(render.render_card(probes[0]), render.render_card(probes[1]))

    def test_verification_mirrors_the_contract(self):
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], MANIFEST["checker"])
        self.assertEqual(verification["renderer"], MANIFEST["renderer"])
        self.assertEqual(verification["max_attempts"], MANIFEST["max_attempts"])
        self.assertIs(verification["runtime_reads_input"], MANIFEST["runtime_reads_input"])
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])


class SkillFileTests(unittest.TestCase):
    def test_skill_md_is_ascii_short_and_free_of_format_prose(self):
        text = (_SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(all(ord(ch) < 127 for ch in text))
        self.assertLessEqual(len(text.splitlines()), 85)
        for banned in ("```", "unlock", "\u2013", "\u2014", "Line 1:", "One parameter"):
            self.assertNotIn(banned, text)

    def test_skill_md_table_lists_every_task_and_cue(self):
        text = (_SKILL / "SKILL.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| ([a-z0-9-]+) \| ([a-z0-9 ]+) \|$", text, flags=re.MULTILINE)
        self.assertEqual(tuple(row[0] for row in rows), TASK_IDS)
        for row in rows:
            self.assertEqual(render.CUES[row[0]], row[1])

    def test_keys_and_cues_are_unique(self):
        self.assertEqual(len(set(render.PARAM_KEY.values())), 20)
        self.assertEqual(len(set(render.RECORD_KEY.values())), 20)
        self.assertEqual(len(set(render.CUES.values())), 20)
        for cue in render.CUES.values():
            self.assertIn(len(cue.split()), (3, 4, 5))


class SplitTests(unittest.TestCase):
    def test_splits_hold_one_dev_and_three_heldout_cases_per_task(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        for task_id in TASK_IDS:
            dev = [case for case in DEV if case["task_id"] == task_id]
            held = [case for case in HELDOUT if case["task_id"] == task_id]
            self.assertEqual(len(dev), 1)
            self.assertEqual(len(held), 3)
            self.assertGreaterEqual(len({json.dumps(case["expected"], sort_keys=True) for case in held}), 2)

    def test_dev_and_heldout_inputs_are_disjoint(self):
        dev_inputs = {case["input"] for case in DEV}
        held_inputs = {case["input"] for case in HELDOUT}
        self.assertEqual(len(dev_inputs), len(DEV))
        self.assertEqual(len(held_inputs), len(HELDOUT))
        self.assertFalse(dev_inputs & held_inputs)

    def test_every_brief_is_four_ascii_lines_with_unique_keys(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                text = case["input"]
                self.assertTrue(all(ord(ch) < 127 for ch in text))
                self.assertLessEqual(len(text), 195)
                lines = text.split("\n")
                self.assertEqual(len(lines), 4)
                self.assertTrue(lines[0].startswith("Task: "))
                self.assertRegex(lines[1], r"^Entity: .+ \| Date: \d{4}-\d{2}-\d{2}$")
                task_id = case["task_id"]
                self.assertTrue(lines[2].startswith(render.PARAM_KEY[task_id].capitalize() + ": "))
                self.assertTrue(lines[3].startswith(render.RECORD_KEY[task_id].capitalize() + ": "))
                self.assertEqual(lines[3].count(";"), 2)


class RenderTests(unittest.TestCase):
    def test_every_case_renders_to_the_expected_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(result_for(case), case["expected"])

    def test_twenty_solvers_are_distinct_callables(self):
        self.assertEqual(len(render.SOLVERS), 20)
        self.assertEqual(len({id(fn) for fn in render.SOLVERS.values()}), 20)

    def test_render_is_canonical_compact_json(self):
        text = rendered_text(DEV[0])
        self.assertEqual(text, json.dumps(json.loads(text), sort_keys=True, separators=(",", ":")))
        self.assertNotIn(" ", text.split('"')[0])

    def test_entity_prefix_and_date_label_may_be_dropped(self):
        case = BY_TASK[TASK_IDS[6]][0]
        lines = card_for(case)["lines"]
        lines[1] = lines[1].replace("Entity: ", "").replace(" | Date: ", " | ")
        self.assertEqual(render.render_card({"task_id": case["task_id"], "lines": lines}), case["expected"])

    def test_task_line_may_be_dropped_id_or_bare_cue(self):
        case = BY_TASK[TASK_IDS[11]][1]
        expected = case["expected"]
        base = card_for(case)["lines"]
        variants = [
            base[1:],
            [f"Task: {case['task_id']}", *base[1:]],
            [render.CUES[case["task_id"]], *base[1:]],
        ]
        for lines in variants:
            with self.subTest(lines=lines[0]):
                self.assertEqual(render.render_card({"task_id": case["task_id"], "lines": lines}), expected)

    def test_bullets_blank_lines_and_equals_parameter_are_tolerated(self):
        case = BY_TASK[TASK_IDS[13]][2]
        lines = card_for(case)["lines"]
        key = render.PARAM_KEY[case["task_id"]].capitalize()
        lines[2] = lines[2].replace(f"{key}: ", f"{key}=")
        lines = [""] + [f"- {line}" for line in lines] + ["  "]
        self.assertEqual(render.render_card({"task_id": case["task_id"], "lines": lines}), case["expected"])

    def test_wrong_task_id_hints_the_key_owner(self):
        for index, task_id in enumerate(TASK_IDS):
            other = TASK_IDS[(index + 1) % len(TASK_IDS)]
            case = BY_TASK[task_id][0]
            with self.subTest(task=task_id):
                with self.assertRaises(render.CardError) as caught:
                    render.render_card({"task_id": other, "lines": card_for(case)["lines"]})
                self.assertEqual(str(caught.exception), f"FIX: set task_id to {task_id}")

    def test_invalid_cards_are_rejected(self):
        case = BY_TASK[TASK_IDS[0]][0]
        lines = card_for(case)["lines"]
        bad_cards = [
            {},
            {"task_id": case["task_id"]},
            {"task_id": "gov-trv-unknown", "lines": lines},
            {"task_id": case["task_id"], "lines": "<row>"},
            {"task_id": case["task_id"], "lines": []},
            {"task_id": case["task_id"], "lines": [line.replace("T1,3", "<team>,3") for line in lines]},
            {"task_id": case["task_id"], "lines": lines, "extra": 1},
        ]
        for card in bad_cards:
            with self.subTest(card=card):
                with self.assertRaises(render.CardError):
                    render.render_card(card)

    def test_read_card_rejects_non_json_and_non_objects(self):
        for text in ("", "not json", "[]", "{} trailing"):
            with self.subTest(text=text):
                with self.assertRaises(render.CardError):
                    render.read_card(text)

    def test_cues_route_without_a_task_line_even_when_dates_repeat(self):
        case = BY_TASK[TASK_IDS[16]][2]
        lines = card_for(case)["lines"][1:]
        self.assertEqual(render.render_card({"task_id": case["task_id"], "lines": lines}), case["expected"])


class CheckerTests(unittest.TestCase):
    def test_runtime_accepts_every_expected_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check.check_runtime(case["input"], expected_text(case)), [])

    def test_grade_accepts_every_case(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check.check_grade(case, expected_text(case)), [])

    def test_runtime_rejects_tampered_rows(self):
        case = BY_TASK[TASK_IDS[2]][0]
        for mutate in (
            lambda card: card["lines"].__setitem__(2, "F1: 0.01"),
            lambda card: card["lines"].__setitem__(0, "Entity: Other Inn"),
            lambda card: card["lines"].__setitem__(1, "Date: 2027-12-31"),
            lambda card: card.__setitem__("task_id", TASK_IDS[3]),
        ):
            card = copy.deepcopy(case["expected"])
            mutate(card)
            with self.subTest(mutation=rendered_text(case)[:20]):
                self.assertTrue(check.check_runtime(case["input"], json.dumps(card)))

    def test_runtime_diagnostics_never_name_the_expected_task(self):
        case = BY_TASK[TASK_IDS[4]][1]
        wrong = copy.deepcopy(case["expected"])
        wrong["task_id"] = TASK_IDS[0]
        fixes = check.check_runtime(case["input"], json.dumps(wrong))
        self.assertTrue(fixes)
        self.assertNotIn(case["task_id"], "\n".join(fixes))

    def test_runtime_diagnostics_for_a_fixed_bad_output_do_not_vary_by_case(self):
        outputs = {tuple(check.check_runtime(case["input"], "")) for case in (DEV[0], DEV[7], HELDOUT[42])}
        self.assertEqual(len(outputs), 1)
        outputs = {tuple(check.check_runtime(case["input"], "{}")) for case in (DEV[1], DEV[9])}
        self.assertEqual(len(outputs), 1)

    def test_other_case_output_is_rejected_by_runtime_and_grade(self):
        case = BY_TASK[TASK_IDS[9]][0]
        peer = BY_TASK[TASK_IDS[9]][1]
        self.assertTrue(check.check_runtime(case["input"], expected_text(peer)))
        self.assertTrue(check.check_grade(case, expected_text(peer)))

    def test_grade_rejects_a_tampered_expected_card(self):
        case = copy.deepcopy(BY_ID["dev-gov-trv-pos-toast-square-daily-tie"])
        case["expected"]["lines"][2] = "Net: 999.99"
        self.assertTrue(check.check_grade(case, expected_text(BY_ID["dev-gov-trv-pos-toast-square-daily-tie"])))

    def test_grade_rejects_a_missing_expected(self):
        self.assertTrue(check.check_grade({"input": DEV[0]["input"]}, expected_text(DEV[0])))

    def test_checker_cli_accepts_both_phase_spellings(self):
        case = DEV[0]
        with tempfile.TemporaryDirectory() as raw_dir:
            temp = Path(raw_dir)
            case_path = temp / "case.json"
            out_path = temp / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(expected_text(case), encoding="utf-8")
            positional = subprocess.run(
                [sys.executable, str(_SKILL / "scripts" / "check.py"), "grade", "--case", str(case_path), "--output", str(out_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(positional.returncode, 0, positional.stdout + positional.stderr)
            self.assertEqual(positional.stdout.strip(), "PASS")
            flagged = subprocess.run(
                [sys.executable, str(_SKILL / "scripts" / "check.py"), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(flagged.returncode, 0, flagged.stdout + flagged.stderr)


class CliTests(unittest.TestCase):
    def test_cli_round_trip_all_80_cases(self):
        python = sys.executable
        with tempfile.TemporaryDirectory() as raw_dir:
            temp = Path(raw_dir)
            for index, case in enumerate(ALL):
                with self.subTest(case=case["id"]):
                    card_path = temp / f"card-{index}.json"
                    out_path = temp / f"out-{index}.json"
                    case_path = temp / f"case-{index}.json"
                    card_path.write_text(json.dumps(card_for(case)), encoding="utf-8")
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    rendered = subprocess.run(
                        [python, str(_SKILL / "scripts" / "render.py"), "--input", str(card_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    self.assertEqual(json.loads(rendered.stdout), case["expected"])
                    out_path.write_text(rendered.stdout, encoding="utf-8")
                    runtime = subprocess.run(
                        [python, str(_SKILL / "scripts" / "check.py"), "runtime", "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                    grade = subprocess.run(
                        [python, str(_SKILL / "scripts" / "check.py"), "grade", "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)
                    self.assertEqual(grade.stdout.strip(), "PASS")

    def test_render_cli_rejects_a_malformed_card(self):
        with tempfile.TemporaryDirectory() as raw_dir:
            path = Path(raw_dir) / "bad.json"
            path.write_text("not json", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(_SKILL / "scripts" / "render.py"), "--input", str(path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("FIX:", proc.stdout)

    def test_render_cli_prints_the_route_hint(self):
        case = BY_TASK[TASK_IDS[1]][0]
        wrong = {"task_id": TASK_IDS[2], "lines": card_for(case)["lines"]}
        with tempfile.TemporaryDirectory() as raw_dir:
            path = Path(raw_dir) / "card.json"
            path.write_text(json.dumps(wrong), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(_SKILL / "scripts" / "render.py"), "--input", str(path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout.strip(), f"FIX: set task_id to {TASK_IDS[1]}")


if __name__ == "__main__":
    unittest.main()
