import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "adc-lsb-quant-error-table"
SCRIPTS = SKILL / "scripts"
EVALS = SKILL / "evals"


def _load(name):
    spec = importlib.util.spec_from_file_location("hardware_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS

MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def card_of(case):
    return json.loads(case["input"])


def answer_of(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "adc-lsb-quant-error-table")
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(len(set(MANIFEST["fulfills"])), 20)
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"]["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["model_requirements"]["lfm3_head"], "LFM3-1.7B")
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 448, "think": False})
        self.assertEqual(MANIFEST["verification"]["script"], "scripts/check.py")
        self.assertEqual(MANIFEST["verification"]["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertLessEqual(schema["properties"]["lines"]["maxItems"], 10)

    def test_honesty_probes_are_two_tasks_that_render_distinct(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        outs = [render(json.dumps(probe)) for probe in probes]
        self.assertEqual(len(set(outs)), 2)
        for probe, out in zip(probes, outs):
            self.assertEqual(json.loads(out)["task_id"], probe["task_id"])

    def test_skill_md_is_short_ascii_and_fenceless(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 85)
        self.assertTrue(text.isascii())
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("unlock", text.lower())
        self.assertIn("NEVER copy words from this table into lines[]; copy ONLY the brief's real data lines verbatim.", text)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)

    def test_every_task_id_has_a_cue_row(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for task_id in TASK_IDS:
            self.assertIn("| " + task_id + " |", text)


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(json.loads(render(case["input"])), case["expected"])

    def test_every_answer_is_a_two_key_canonical_card(self):
        for case in ALL:
            out = render(case["input"])
            self.assertLessEqual(len(json.loads(out)["lines"]), 10)
            self.assertEqual(out, json.dumps(json.loads(out), sort_keys=True, separators=(",", ":")))

    def test_each_brief_matches_exactly_one_signature(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                pairs = RENDER._parse_lines(card_of(case)["lines"])
                self.assertEqual(RENDER.matched_tasks(pairs), [case["task_id"]])

    def test_parser_tolerates_bullets_equals_and_headings(self):
        case = DEV[0]
        card = card_of(case)
        want = render(case["input"])
        variants = [
            ["## Task card"] + ["- " + line for line in card["lines"]],
            ["* " + line for line in card["lines"]],
            ["task_id: ignored"] + ["- " + line for line in card["lines"]],
            [line.replace(": ", "=", 1) for line in card["lines"]],
        ]
        for lines in variants:
            with self.subTest(lines=lines):
                self.assertEqual(render(json.dumps({"task_id": card["task_id"], "lines": lines})), want)

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "adc-lsb-quant-error-table"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(bad)

    def test_renderer_rejects_angle_bracket_placeholders(self):
        card = card_of(DEV[0])
        lines = ["adc_bits: <bits>"] + card["lines"][1:]
        with self.assertRaises(CardError) as caught:
            render(json.dumps({"task_id": card["task_id"], "lines": lines}))
        self.assertEqual(str(caught.exception), "copy real data lines from the brief, never angle-bracket placeholders")

    def test_misroute_fix_names_the_other_task(self):
        card = card_of(DEV[0])
        wrong = {"task_id": "api-quota-overage-impact", "lines": card["lines"]}
        with self.assertRaises(CardError) as caught:
            render(json.dumps(wrong))
        self.assertEqual(
            str(caught.exception),
            "copied lines match adc-lsb-quant-error-table keys, set task_id to adc-lsb-quant-error-table",
        )

    def test_domain_tie_outs_hold(self):
        for case in ALL:
            values = dict(line.split(": ", 1) for line in case["expected"]["lines"])
            if case["task_id"] == "adc-lsb-quant-error-table":
                bits = int(values["adc_bits"])
                self.assertEqual(int(values["max_code"]) + 1, 1 << bits)
            elif case["task_id"] == "api-quota-overage-impact":
                self.assertLessEqual(int(values["over_calls"]), int(values["total_calls"]))
                self.assertEqual(
                    int(values["throttled"]),
                    0 if values["throttled_ids"] == "NONE" else len(values["throttled_ids"].split(",")),
                )
            elif case["task_id"] == "aql-sampling-plan-lookup":
                self.assertEqual(int(values["re"]), int(values["ac"]) + 1)
            elif case["task_id"] == "deck-joist-footing-takeoff":
                self.assertEqual(int(values["hangers"]), 2 * int(values["joists"]))
            elif case["task_id"] == "electrical-box-fill-nec":
                parts = sum(Decimal(values[key]) for key in ("conductor_vol", "clamp_vol", "device_vol", "ground_vol"))
                self.assertEqual(parts, Decimal(values["total_cu_in"]))
            elif case["task_id"] == "flsa-overtime-regular-rate":
                self.assertEqual(
                    int(values["gross_cents"]),
                    int(values["straight_cents"]) + int(values["bonus_cents"]) + int(values["ot_premium_cents"]),
                )
            elif case["task_id"] == "injection-mold-cycle-cost":
                parts = sum(Decimal(values[key]) for key in ("material_cents_per_part", "machine_cents_per_part", "tooling_cents_per_part"))
                self.assertLessEqual(abs(parts - Decimal(values["unit_cost_cents"])), Decimal("0.002"))


class RuntimeTest(unittest.TestCase):
    def test_all_cases_pass_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_runtime_rejects_the_unrendered_input_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_runtime(case["input"], case["input"]), [])

    def test_runtime_rejects_empty_and_malformed_output(self):
        case = DEV[0]
        for bad in ("", "{}", "[]", "not json", '{"task_id": "adc-lsb-quant-error-table"}'):
            with self.subTest(bad=bad):
                self.assertNotEqual(check_runtime(case["input"], bad), [])

    def test_runtime_rejects_wrong_task_id_and_peer_output(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["task_id"] = "api-quota-overage-impact"
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])
        peer = next(c for c in HELDOUT if c["task_id"] != case["task_id"])
        self.assertNotEqual(check_runtime(case["input"], json.dumps(peer["expected"])), [])

    def test_runtime_rejects_another_case_of_the_same_task(self):
        for case in ALL:
            peer = next(c for c in ALL if c["task_id"] == case["task_id"] and c["id"] != case["id"])
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_runtime(case["input"], json.dumps(peer["expected"])), [])

    def test_runtime_rejects_mutated_value_and_case_change(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["lines"][0] = broken["lines"][0].partition(": ")[0] + ": 9999"
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])
        broken = copy.deepcopy(case["expected"])
        label, _, value = broken["lines"][-1].partition(": ")
        broken["lines"][-1] = label + ": " + value.upper()
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_rejects_angle_bracket_output(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["lines"][0] = "lsb_mv: <value>"
        self.assertEqual(
            check_runtime(case["input"], json.dumps(broken)),
            ["FIX: copy real data lines from the brief, never angle-bracket placeholders"],
        )

    def test_runtime_diagnostics_name_no_answer_value(self):
        case = DEV[0]
        issues = check_runtime(case["input"], case["input"])
        text = "\n".join(issues)
        for line in case["expected"]["lines"]:
            self.assertNotIn(line, text)

    def test_misroute_runtime_fix_is_rule_only(self):
        card = card_of(DEV[0])
        wrong = {"task_id": "api-quota-overage-impact", "lines": card["lines"]}
        issues = check_runtime(json.dumps(wrong), render(DEV[0]["input"]))
        self.assertEqual(
            issues,
            ["FIX: copied lines match adc-lsb-quant-error-table keys, set task_id to adc-lsb-quant-error-table"],
        )


class GradeTest(unittest.TestCase):
    def test_all_cases_pass_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_grade_rejects_another_cases_answer(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 7) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertNotEqual(check_grade(case, answer_of(peer)), [])

    def test_grade_rejects_mutated_expected(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            label, _, value = broken["lines"][-1].partition(": ")
            broken["lines"][-1] = label + ": " + value + "X"
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_grade(case, json.dumps(broken)), [])

    def test_grade_rejects_wrong_expected_task_id(self):
        case = DEV[0]
        peer = next(c for c in ALL if c["task_id"] != case["task_id"])
        fake = {"input": case["input"], "expected": peer["expected"]}
        self.assertNotEqual(check_grade(fake, answer_of(case)), [])


class CorpusTest(unittest.TestCase):
    def test_corpus_shape(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertEqual(len(ALL), 80)
        self.assertEqual(len({c["id"] for c in ALL}), 80)
        self.assertEqual(len({c["input"] for c in ALL}), 80)
        self.assertEqual(len({answer_of(c) for c in ALL}), 80)

    def test_every_task_has_one_dev_and_three_heldout_cases(self):
        for task in TASK_IDS:
            self.assertEqual(sum(1 for c in DEV if c["task_id"] == task), 1, task)
            self.assertEqual(sum(1 for c in HELDOUT if c["task_id"] == task), 3, task)
            self.assertEqual(len({answer_of(c) for c in HELDOUT if c["task_id"] == task}), 3, task)

    def test_input_cards_are_short_ascii_key_value_rows(self):
        for case in ALL:
            card = card_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertTrue(3 <= len(card["lines"]) <= 4)
                self.assertLessEqual(sum(len(line) for line in card["lines"]), 220)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertTrue(all(": " in line for line in card["lines"]))
                self.assertEqual(card["task_id"], case["task_id"])


class CliRoundTripTest(unittest.TestCase):
    def test_eighty_case_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index, case in enumerate(ALL):
                case_path = root / f"case_{index}.json"
                card_path = root / f"card_{index}.json"
                out_path = root / f"out_{index}.json"
                case_path.write_text(json.dumps({"input": case["input"], "expected": case["expected"]}), encoding="utf-8")
                card_path.write_text(case["input"], encoding="utf-8")
                rendered = subprocess.run(
                    [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card_path)],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                out_path.write_text(rendered.stdout, encoding="utf-8")
                for phase in (["runtime"], ["grade"], ["--mode", "grade"]):
                    checked = subprocess.run(
                        [sys.executable, str(SCRIPTS / "check.py"), *phase, "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, timeout=30,
                    )
                    self.assertEqual(checked.returncode, 0, f"{case['id']} {phase}: {checked.stdout}{checked.stderr}")
                    self.assertEqual(checked.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
