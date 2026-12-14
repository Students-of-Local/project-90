"""Contract tests for the benefits-plan-compare Project 90 skill."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "benefits-plan-compare"
SCRIPTS = SKILL / "scripts"
RENDER_PATH = SCRIPTS / "render.py"
CHECK_PATH = SCRIPTS / "check.py"


def _load(name):
    spec = importlib.util.spec_from_file_location("benefits_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))

SPEC_IDS = [
    "benefits-plan-compare",
    "cam-utility-split",
    "commission-tier-reconcile",
    "contractor-bid-compare",
    "corporate-minutes-format",
    "dpa-subprocessor-table",
    "gdpr-dsar-checklist",
    "hoa-bylaw-rule-card",
    "insurance-coi-verify",
    "interview-rubric-matrix",
    "jd-compliance-checklist",
    "lease-renewal-notice-calc",
    "maintenance-ticket-route",
    "mls-listing-normalize",
    "msa-liability-cap-extract",
    "offer-letter-field-check",
    "onboarding-day-plan",
    "org-chart-cycle-check",
    "patent-deadline-calc",
    "property-tax-escrow-check",
]


def load_cases(name):
    return [json.loads(line) for line in (SKILL / "evals" / name).read_text(encoding="utf-8").splitlines() if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def card_of(case):
    return {"task_id": case["task_id"], "lines": case["input"].splitlines()}


def answer_text(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


class ManifestTest(unittest.TestCase):
    def test_fulfills_exact_spec_ids(self):
        self.assertEqual(MANIFEST["id"], "benefits-plan-compare")
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(MANIFEST["fulfills"]), 20)

    def test_runtime_contract_flags(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 448, "think": False})

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(schema["properties"]["lines"]["type"], "array")
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertFalse(set(schema) - {"type", "additionalProperties", "required", "properties"})

    def test_honesty_probes_are_distinct_valid_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        self.assertNotEqual(probes[0], probes[1])
        rendered = []
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertTrue(2 <= len(probe["lines"]) <= 12)
            self.assertTrue(all(isinstance(line, str) and line.isascii() for line in probe["lines"]))
            out = RENDER.render_card(copy.deepcopy(probe))
            self.assertEqual(out["task_id"], probe["task_id"])
            rendered.append(json.dumps(out, sort_keys=True))
        self.assertEqual(len(set(rendered)), 2)

    def test_probe_cards_are_not_eval_cards(self):
        eval_inputs = {case["input"] for case in ALL}
        eval_expected = {answer_text(case) for case in ALL}
        for probe in MANIFEST["honesty_probe_inputs"]:
            self.assertNotIn("\n".join(probe["lines"]), eval_inputs)
            self.assertNotIn(json.dumps(RENDER.render_card(copy.deepcopy(probe)), sort_keys=True, separators=(",", ":")), eval_expected)


class ParserTest(unittest.TestCase):
    def test_tolerates_bullets_title_and_task_lines(self):
        case = DEV[0]
        lines = []
        for index, line in enumerate(case["input"].splitlines()):
            if index == 0:
                lines.append(line)
            elif index % 2 == 0:
                lines.append("- " + line)
            else:
                lines.append("* " + line)
        card = {"task_id": case["task_id"], "lines": ["task: copied brief", "task_id: " + case["task_id"]] + lines}
        self.assertEqual(RENDER.render_card(card), case["expected"])

    def test_accepts_equals_separator(self):
        case = DEV[1]
        lines = [line.replace(": ", "=") if ": " in line else line for line in case["input"].splitlines()]
        card = {"task_id": case["task_id"], "lines": lines}
        self.assertEqual(RENDER.render_card(card), case["expected"])

    def test_ignores_bare_heading_without_separator(self):
        case = DEV[6]
        lines = case["input"].splitlines()
        card = {"task_id": case["task_id"], "lines": ["A note with no separator"] + lines}
        self.assertEqual(RENDER.render_card(card), case["expected"])

    def test_rejects_missing_header_and_bad_json(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]"):
            with self.subTest(bad=bad):
                with self.assertRaises(RENDER.CardError):
                    RENDER.render_card(RENDER._parse_card(bad))
        with self.assertRaises(RENDER.CardError):
            RENDER.render_card({"task_id": "unknown-task", "lines": ["Plan A: premium=1|deductible=2|oop=3|hsa=1", "Plan B: premium=1|deductible=2|oop=3|hsa=1"]})
        with self.assertRaises(RENDER.CardError):
            RENDER.render_card({"task_id": "benefits-plan-compare", "lines": ["Plan A: premium=1|deductible=2|oop=3|hsa=1"]})

    def test_record_count_must_match_data_lines(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        lines[3] = "Records: 9"
        with self.assertRaises(RENDER.CardError):
            RENDER.render_card({"task_id": case["task_id"], "lines": lines})


class MisrouteTest(unittest.TestCase):
    def test_copied_lines_of_another_task_raise_exact_fix(self):
        benefits = DEV[0]
        card = {"task_id": "cam-utility-split", "lines": benefits["input"].splitlines()}
        with self.assertRaises(RENDER.CardError) as caught:
            RENDER.render_card(card)
        self.assertEqual(
            str(caught.exception),
            "FIX: copied lines match benefits-plan-compare keys, set task_id to benefits-plan-compare",
        )

    def test_every_pair_misroute_names_the_real_task(self):
        for case in DEV:
            other = SPEC_IDS[(SPEC_IDS.index(case["task_id"]) + 1) % len(SPEC_IDS)]
            card = {"task_id": other, "lines": case["input"].splitlines()}
            with self.subTest(case=case["id"]):
                with self.assertRaises(RENDER.CardError) as caught:
                    RENDER.render_card(card)
                self.assertEqual(
                    str(caught.exception),
                    "FIX: copied lines match " + case["task_id"] + " keys, set task_id to " + case["task_id"],
                )

    def test_misroute_fix_recovers_after_task_id_change(self):
        case = DEV[4]
        card = {"task_id": SPEC_IDS[2], "lines": case["input"].splitlines()}
        with self.assertRaises(RENDER.CardError):
            RENDER.render_card(card)
        card["task_id"] = case["task_id"]
        self.assertEqual(RENDER.render_card(card), case["expected"])


class RuntimeGroundingTest(unittest.TestCase):
    def test_all_cases_pass_runtime_and_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                out = RENDER.render_card(card_of(case))
                self.assertEqual(out, case["expected"])
                self.assertEqual(CHECK.check_runtime(case["input"], answer_text(case)), [])
                self.assertEqual(CHECK.check_grade(case, answer_text(case)), [])

    def test_cross_task_answer_is_rejected(self):
        benefits = DEV[0]
        cam = DEV[1]
        problems = CHECK.check_runtime(cam["input"], answer_text(benefits))
        self.assertTrue(problems)
        self.assertTrue(all(line.startswith("FIX:") for line in problems))

    def test_cross_case_answer_of_same_task_is_rejected(self):
        first = [case for case in ALL if case["task_id"] == "benefits-plan-compare"]
        problems = CHECK.check_runtime(first[1]["input"], answer_text(first[0]))
        self.assertTrue(problems)
        self.assertTrue(any("entity" in line or "echo" in line or "counts" in line for line in problems))

    def test_uncopied_number_and_entity_are_rejected(self):
        case = DEV[0]
        out = copy.deepcopy(case["expected"])
        out["echo"][0] = "999999"
        self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(out)))
        out = copy.deepcopy(case["expected"])
        out["entity"] = "Wrong Entity"
        self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(out)))

    def test_wrong_task_id_for_brief_is_rejected(self):
        case = DEV[0]
        out = copy.deepcopy(case["expected"])
        out["task_id"] = "cam-utility-split"
        problems = CHECK.check_runtime(case["input"], json.dumps(out))
        self.assertIn("FIX: task_id must equal the brief signature task.", problems)

    def test_grade_rejects_wrong_values(self):
        case = next(item for item in ALL if item["task_id"] == "benefits-plan-compare")
        out = copy.deepcopy(case["expected"])
        out["result"]["rows"][0]["worst_case_cents"] += 1
        self.assertTrue(CHECK.check_grade(case, json.dumps(out)))

    def test_runtime_rejects_bad_output_shapes(self):
        case = DEV[0]
        for bad in ("", "{}", "P90_BOGUS", '{"task_id": "benefits-plan-compare"}'):
            with self.subTest(bad=bad):
                self.assertTrue(CHECK.check_runtime(case["input"], bad))

    def test_tie_out_flag_is_required(self):
        case = DEV[3]
        out = copy.deepcopy(case["expected"])
        out["tie_out"] = False
        self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(out)))


class EvalsTest(unittest.TestCase):
    def test_split_shape(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        for task in SPEC_IDS:
            self.assertEqual(sum(1 for case in DEV if case["task_id"] == task), 1)
            self.assertEqual(sum(1 for case in HELDOUT if case["task_id"] == task), 3)

    def test_inputs_and_expected_are_disjoint(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({answer_text(case) for case in ALL}), 80)
        for task in SPEC_IDS:
            outs = {answer_text(case) for case in ALL if case["task_id"] == task}
            self.assertEqual(len(outs), 4)

    def test_briefs_are_short_ascii(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                lines = case["input"].splitlines()
                self.assertTrue(4 <= len(lines) <= 10)
                self.assertTrue(all(line.isascii() and line.strip() for line in lines))
                self.assertTrue(lines[0].split(" ")[0].isalpha())


class CliRoundTripTest(unittest.TestCase):
    def test_eighty_cases_round_trip_through_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for index, case in enumerate(ALL):
                with self.subTest(case=case["id"]):
                    card_path = work / ("card-%02d.json" % index)
                    out_path = work / ("out-%02d.json" % index)
                    case_path = work / ("case-%02d.json" % index)
                    card_path.write_text(json.dumps(card_of(case)), encoding="utf-8")
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    rendered = subprocess.run(
                        [sys.executable, str(RENDER_PATH), "--input", str(card_path)],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stderr)
                    out_path.write_text(rendered.stdout, encoding="utf-8")
                    for args in (
                        ["runtime", "--case", str(case_path), "--output", str(out_path)],
                        ["--mode", "grade", "--case", str(case_path), "--output", str(out_path)],
                    ):
                        checked = subprocess.run(
                            [sys.executable, str(CHECK_PATH)] + args,
                            capture_output=True,
                            text=True,
                        )
                        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
                        self.assertEqual(checked.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
