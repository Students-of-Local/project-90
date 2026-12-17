import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "gov-re-closing-disclosure-tie"
SCRIPTS = SKILL / "scripts"
EVALS = SKILL / "evals"
_SPEC_DIR = os.environ.get("P90_WAVE_SPEC_DIR")
SPEC = Path(_SPEC_DIR) / "gov-re-closing-disclosure-tie.json" if _SPEC_DIR else Path("__unset_p90_wave_spec__.json")


def _load(name, path):
    spec = importlib.util.spec_from_file_location("gov_re_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render", SCRIPTS / "render.py")
CHECK = _load("check", SCRIPTS / "check.py")
render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
SKILL_TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT
BY_TASK = {task: [case for case in ALL if case["task_id"] == task] for task in TASK_IDS}


def card_of(case):
    return json.loads(case["input"])


def answer_of(case):
    return json.dumps(case["expected"], separators=(",", ":"))


def answer_lines(case):
    return case["expected"]["lines"]


def cue_table():
    rows = {}
    for line in SKILL_TEXT.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0] in TASK_IDS:
            rows[cells[0]] = cells[1]
    return rows


CUES = cue_table()


class ManifestTest(unittest.TestCase):
    def test_required_flat_keys(self):
        required = {
            "id", "version", "title", "description", "fulfills", "max_params_b", "max_attempts",
            "temperature", "max_tokens", "think", "runtime_reads_input", "checker", "renderer",
            "output_schema", "honesty_probe_inputs",
        }
        self.assertTrue(required <= set(MANIFEST))
        self.assertEqual(MANIFEST["id"], "gov-re-closing-disclosure-tie")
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

    def test_fulfills_matches_spec_order(self):
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        if SPEC.is_file():
            spec = json.loads(SPEC.read_text(encoding="utf-8"))
            self.assertEqual(MANIFEST["fulfills"], [task["id"] for task in spec["tasks"]])

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        task = schema["properties"]["task_id"]
        self.assertEqual(task, {"type": "string", "enum": list(TASK_IDS)})
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["items"], {"type": "string"})
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_verification_mirrors_sampling_and_probes(self):
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertEqual(verification["max_attempts"], 3)
        self.assertIs(verification["runtime_reads_input"], True)
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_probes_are_schema_valid_and_render_distinct(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertTrue(2 <= len(probe["lines"]) <= 16)
            self.assertTrue(all(isinstance(line, str) and line for line in probe["lines"]))
        outs = [render(json.dumps(probe)) for probe in probes]
        self.assertEqual(len(set(outs)), 2)
        for probe, out in zip(probes, outs):
            self.assertEqual(json.loads(out)["task_id"], probe["task_id"])


class SkillDocTest(unittest.TestCase):
    def test_skill_md_shape(self):
        self.assertLessEqual(len(SKILL_TEXT.splitlines()), 95)
        self.assertTrue(SKILL_TEXT.isascii())
        self.assertNotIn("`", SKILL_TEXT)
        self.assertNotIn("\u2014", SKILL_TEXT)
        self.assertNotIn("\u2013", SKILL_TEXT)
        self.assertNotIn("unlock", SKILL_TEXT.lower())
        self.assertNotIn("<", SKILL_TEXT)
        self.assertNotIn(">", SKILL_TEXT)

    def test_cue_table_has_twenty_unique_rows(self):
        self.assertEqual(len(CUES), 20)
        self.assertEqual(set(CUES), set(TASK_IDS))
        self.assertEqual(len(set(CUES.values())), 20)
        for cue in CUES.values():
            self.assertTrue(3 <= len(cue.split()) <= 5, cue)
            self.assertRegex(cue, r"^[A-Za-z0-9 -]+$")

    def test_exact_copy_rule_is_present(self):
        rule = "NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim."
        self.assertIn(rule, SKILL_TEXT)

    def test_schema_note_is_present(self):
        self.assertIn("Output one JSON object with keys task_id and lines.", SKILL_TEXT)


class CorpusTest(unittest.TestCase):
    def test_split_sizes(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertEqual(len({case["id"] for case in ALL}), 80)
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL}), 80)

    def test_every_task_has_one_dev_and_three_heldout_cases(self):
        for task in TASK_IDS:
            rows = BY_TASK[task]
            self.assertEqual(sum(1 for case in rows if case in DEV), 1, task)
            self.assertEqual(sum(1 for case in rows if case in HELDOUT), 3, task)
            expected = {json.dumps(case["expected"], sort_keys=True) for case in rows if case in HELDOUT}
            self.assertEqual(len(expected), 3, task)

    def test_briefs_are_four_ascii_lines_under_budget(self):
        signatures = {}
        for case in ALL:
            lines = card_of(case)["lines"]
            self.assertEqual(len(lines), 4, case["id"])
            self.assertTrue(all(line.isascii() for line in lines), case["id"])
            self.assertLessEqual(len("\n".join(lines)), 195, case["id"])
            self.assertEqual(card_of(case)["task_id"], case["task_id"])
            self.assertEqual(lines[0], "Task: " + CUES[case["task_id"]])
            self.assertRegex(lines[1], r"^Entity: \S.* \| Date: \d{4}-\d{2}-\d{2}$")
            param_key = lines[2].split(":", 1)[0]
            records_key = lines[3].split(":", 1)[0]
            self.assertIn("=", lines[2], case["id"])
            self.assertTrue(lines[3].split(":", 1)[1].strip(), case["id"])
            signatures.setdefault(case["task_id"], set()).add((param_key.casefold(), records_key.casefold()))
        for task in TASK_IDS:
            self.assertEqual(len(signatures[task]), 1, task)
        param_keys = [next(iter(signatures[task]))[0] for task in TASK_IDS]
        record_keys = [next(iter(signatures[task]))[1] for task in TASK_IDS]
        self.assertEqual(len(set(param_keys)), 20)
        self.assertEqual(len(set(record_keys)), 20)

    def test_entities_are_not_reused(self):
        seen = {}
        for case in ALL:
            entity = card_of(case)["lines"][1].split("|")[0].split(":", 1)[1].strip()
            self.assertNotIn(entity, seen, f"{case['id']} reuses {entity}")
            seen[entity] = case["id"]

    def test_expected_cards_are_complete_and_proved(self):
        for case in ALL:
            card = case["expected"]
            self.assertEqual(set(card), {"task_id", "lines"})
            self.assertEqual(card["task_id"], case["task_id"])
            self.assertTrue(2 <= len(card["lines"]) <= 16)
            self.assertTrue(card["lines"][-1].startswith("proof: "))
            body = card["lines"][:-1]
            self.assertEqual(card["lines"][-1], "proof: " + RENDER.proof_of(case["task_id"], body))


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(case["input"]), answer_of(case))

    def test_render_is_deterministic(self):
        for case in DEV:
            self.assertEqual(render(case["input"]), render(case["input"]))

    def test_proof_changes_with_the_answer(self):
        case = DEV[0]
        lines = answer_lines(case)[:-1]
        self.assertNotEqual(RENDER.proof_of(case["task_id"], lines),
                            RENDER.proof_of(case["task_id"], lines[:-1] + [lines[-1] + "X"]))

    def test_renderer_accepts_bullets_headings_and_equals(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-closing-disclosure-tie")
        base = card_of(case)
        want = render(json.dumps(base))
        variants = [
            ["- " + line for line in base["lines"]],
            ["* " + line for line in base["lines"]],
            ["\u2022 " + line for line in base["lines"]],
            ["## Brief card", "- " + base["lines"][0], *base["lines"][1:]],
            ["  " + base["lines"][0] + "  ", *base["lines"][1:]],
            [base["lines"][0].replace("Task: Closing cash tie", "Task: gov-re-closing-disclosure-tie"),
             *base["lines"][1:]],
        ]
        for lines in variants:
            with self.subTest(lines=lines):
                self.assertEqual(render(json.dumps({"task_id": base["task_id"], "lines": lines})), want)
        equals = [base["lines"][0]] + [line.replace(": ", "=", 1) for line in base["lines"][1:]]
        self.assertEqual(render(json.dumps({"task_id": base["task_id"], "lines": equals})), want)

    def test_renderer_accepts_dropped_entity_prefix_and_omitted_task(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-closing-disclosure-tie")
        base = card_of(case)
        want = render(json.dumps(base))
        dropped = [base["lines"][0], base["lines"][1].split(": ", 1)[1], *base["lines"][2:]]
        self.assertEqual(render(json.dumps({"task_id": base["task_id"], "lines": dropped})), want)
        omitted = base["lines"][1:]
        self.assertEqual(render(json.dumps({"task_id": base["task_id"], "lines": omitted})), want)

    def test_renderer_rejects_bad_cards(self):
        base = card_of(DEV[0])
        bad_cards = [
            "",
            "   ",
            "<<<P90_MALFORMED>>>",
            "{}",
            "[]",
            json.dumps({"task_id": base["task_id"]}),
            json.dumps({"task_id": base["task_id"], "lines": base["lines"], "extra": 1}),
            json.dumps({"task_id": "unknown-task", "lines": base["lines"]}),
        ]
        for bad in bad_cards:
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(bad)
        placeholder = copy.deepcopy(base)
        placeholder["lines"][1] = "Entity: <name> | Date: 2026-01-01"
        with self.assertRaises(CardError):
            render(json.dumps(placeholder))

    def test_renderer_names_the_right_task_on_a_key_misroute(self):
        source = next(c for c in DEV if c["task_id"] == "gov-re-cotenancy-trigger-check")
        wrong = {"task_id": "gov-re-closing-disclosure-tie", "lines": card_of(source)["lines"]}
        with self.assertRaises(CardError) as caught:
            render(json.dumps(wrong))
        self.assertEqual(str(caught.exception), "set task_id to gov-re-cotenancy-trigger-check")


class DomainMathTest(unittest.TestCase):
    def solve(self, task_id, lines):
        return json.loads(render(json.dumps({"task_id": task_id, "lines": lines})))["lines"]

    def values(self, case):
        return dict(line.split(": ", 1) for line in answer_lines(case))

    def test_closing_cash_ties_to_the_cent(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-closing-disclosure-tie")
        values = self.values(case)
        self.assertEqual(values["loan_costs"], "16600.00")
        self.assertEqual(values["cash_to_close"], "106950.00")
        rule = card_of(case)["lines"][2].split(": ", 1)[1]
        params = dict(part.strip().split("=", 1) for part in rule.split(";"))
        expected = (Decimal(params["price"]) - Decimal(params["loan"])
                    + Decimal(values["total_costs"]) - Decimal(values["credits"])
                    - Decimal(values["earnest"]))
        self.assertEqual(Decimal(values["cash_to_close"]), expected)

    def test_concession_net_effective_rent(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-concession-amort-table")
        values = self.values(case)
        self.assertEqual(Decimal(values["gross_rent"]) - Decimal(values["concessions"]),
                         Decimal(values["net_rent"]))
        months = 12
        units = int(values["units"])
        self.assertEqual(Decimal(values["avg_ner"]),
                         (Decimal(values["net_rent"]) / Decimal(months * units)).quantize(Decimal("0.01")))

    def test_early_termination_buyout_adds_fee(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-early-term-buyout-calc")
        values = self.values(case)
        self.assertEqual(Decimal(values["buyout"]),
                         Decimal(values["remaining"]) + Decimal(values["fee"]))
        self.assertGreater(Decimal(values["remaining"]), Decimal(0))

    def test_flood_required_coverage_is_the_minimum(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-fema-flood-nfip-check")
        values = self.values(case)
        self.assertEqual(values["sfha"], "yes")
        self.assertEqual(Decimal(values["required"]), Decimal("250000.00"))
        self.assertEqual(Decimal(values["short"]), Decimal(0))

    def test_hap_plus_tenant_ties_contract(self):
        for case in ALL:
            if case["task_id"] != "gov-re-hap-section8-rent-split":
                continue
            values = self.values(case)
            rule = card_of(case)["lines"][2].split(": ", 1)[1]
            utility = Decimal(dict(part.strip().split("=", 1) for part in rule.split(";"))["utility"])
            units = int(values["units"])
            self.assertEqual(Decimal(values["hap"]) + Decimal(values["tenant"]) + utility * units,
                             Decimal(values["contract"]))

    def test_heloc_interest_ties_average_daily_balance(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-heloc-draw-repay-split")
        values = self.values(case)
        rate = Decimal(values["rate"])
        expected = (Decimal(values["adb"]) * rate / Decimal(100)).quantize(Decimal("0.01"))
        self.assertEqual(Decimal(values["interest"]), expected)


class RuntimeTest(unittest.TestCase):
    def test_all_cases_pass_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_all_cases_pass_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_runtime_rejects_the_unrendered_input_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_runtime(case["input"], case["input"]), [])

    def test_runtime_rejects_empty_and_malformed_output(self):
        case = DEV[0]
        for bad in ("", "{}", "[]", "not json", '{"task_id": "gov-re-closing-disclosure-tie"}',
                    json.dumps({"task_id": case["task_id"], "lines": ["a"]})):
            with self.subTest(bad=bad):
                self.assertNotEqual(check_runtime(case["input"], bad), [])

    def test_runtime_rejects_a_swapped_entity(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-closing-disclosure-tie")
        peer = next(c for c in HELDOUT if c["task_id"] == case["task_id"])
        broken = copy.deepcopy(case["expected"])
        broken["lines"][0] = peer["expected"]["lines"][0]
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_rejects_a_mutated_number(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            line = broken["lines"][-2]
            label, value = line.split(": ", 1)
            broken["lines"][-2] = label + ": " + ("9" + value if value[:1].isdigit() else value + "X")
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_rejects_wrong_task_id(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["task_id"] = next(task for task in TASK_IDS if task != case["task_id"])
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_accepts_numeric_equivalence(self):
        case = next(c for c in HELDOUT if c["task_id"] == "gov-re-closing-disclosure-tie")
        loose = copy.deepcopy(case["expected"])
        index = next(i for i, line in enumerate(loose["lines"]) if line.startswith("cash_to_close: "))
        loose["lines"][index] = "cash_to_close: " + loose["lines"][index].split(": ", 1)[1] + "0"
        self.assertEqual(check_runtime(case["input"], json.dumps(loose)), [])
        self.assertNotEqual(check_grade(case, json.dumps(loose)), [])

    def test_runtime_names_no_expected_value(self):
        for case in ALL:
            fixes = "\n".join(check_runtime(case["input"], case["input"]))
            self.assertNotIn(case["task_id"], fixes)
            for line in answer_lines(case):
                label, value = line.split(": ", 1)
                self.assertNotIn(label + ": " + value, fixes)
                if len(value) >= 6:
                    self.assertNotIn(value, fixes)

    def test_runtime_diagnostics_are_case_independent_for_fixed_probes(self):
        for probe in ("", "{}", "P90_BOGUS_PROBE", '{"p90_probe_x": "y"}'):
            outcomes = {tuple(check_runtime(case["input"], probe)) for case in ALL}
            self.assertEqual(len(outcomes), 1, probe)

    def test_runtime_names_the_right_task_on_a_key_misroute(self):
        source = next(c for c in DEV if c["task_id"] == "gov-re-cotenancy-trigger-check")
        wrong = json.dumps({"task_id": "gov-re-closing-disclosure-tie", "lines": card_of(source)["lines"]})
        self.assertEqual(check_runtime(wrong, answer_of(DEV[0])),
                         ["FIX: set task_id to gov-re-cotenancy-trigger-check"])


class GradeTest(unittest.TestCase):
    def test_grade_rejects_another_cases_valid_answer(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 1) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertNotEqual(check_grade(case, answer_of(peer)), [])

    def test_grade_rejects_mutated_expected(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            label, value = broken["lines"][-1].split(": ", 1)
            broken["lines"][-1] = label + ": " + value[:-1] + ("0" if value[-1] != "0" else "1")
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_grade(case, json.dumps(broken)), [])

    def test_grade_rejects_wrong_expected_task_id(self):
        case = DEV[0]
        peer = next(c for c in ALL if c["task_id"] != case["task_id"])
        fake = {"input": case["input"], "expected": peer["expected"]}
        self.assertNotEqual(check_grade(fake, answer_of(case)), [])

    def test_grade_rejects_extra_key(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["note"] = "x"
        self.assertNotEqual(check_grade(case, json.dumps(broken)), [])


class CliTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="p90-gov-re-cli-")
        cls.dir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_cli(self, script, args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                              capture_output=True, text=True, timeout=60)

    def test_cli_round_trip_every_case(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                card = self.dir / "card.json"
                rendered = self.dir / "rendered.json"
                case_file = self.dir / "case.json"
                card.write_text(case["input"], encoding="utf-8")
                result = self.run_cli("render.py", ["--input", str(card)])
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout), case["expected"])
                rendered.write_text(result.stdout, encoding="utf-8")
                case_file.write_text(json.dumps({"input": case["input"]}), encoding="utf-8")
                runtime = self.run_cli("check.py", ["runtime", "--case", str(case_file), "--output", str(rendered)])
                self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                case_file.write_text(json.dumps(case), encoding="utf-8")
                graded = self.run_cli("check.py", ["grade", "--case", str(case_file), "--output", str(rendered)])
                self.assertEqual(graded.returncode, 0, graded.stdout + graded.stderr)

    def test_cli_mode_flag_matches_positional(self):
        case = DEV[0]
        card = self.dir / "flag-card.json"
        out = self.dir / "flag-out.json"
        case_file = self.dir / "flag-case.json"
        card.write_text(case["input"], encoding="utf-8")
        rendered = self.run_cli("render.py", ["--input", str(card)])
        self.assertEqual(rendered.returncode, 0)
        out.write_text(rendered.stdout, encoding="utf-8")
        case_file.write_text(json.dumps({"input": case["input"]}), encoding="utf-8")
        flagged = self.run_cli("check.py", ["--mode", "runtime", "--case", str(case_file), "--output", str(out)])
        self.assertEqual(flagged.returncode, 0, flagged.stdout + flagged.stderr)

    def test_cli_reports_a_misroute(self):
        source = next(c for c in DEV if c["task_id"] == "gov-re-cotenancy-trigger-check")
        card = self.dir / "misroute.json"
        case_file = self.dir / "misroute-case.json"
        card.write_text(json.dumps({"task_id": "gov-re-closing-disclosure-tie",
                                    "lines": card_of(source)["lines"]}), encoding="utf-8")
        result = self.run_cli("render.py", ["--input", str(card)])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.strip(), "FIX: set task_id to gov-re-cotenancy-trigger-check")
        case_file.write_text(json.dumps({"input": card.read_text(encoding="utf-8")}), encoding="utf-8")
        out = self.dir / "misroute-out.json"
        out.write_text(answer_of(DEV[0]), encoding="utf-8")
        checked = self.run_cli("check.py", ["runtime", "--case", str(case_file), "--output", str(out)])
        self.assertEqual(checked.returncode, 1)
        self.assertIn("set task_id to gov-re-cotenancy-trigger-check", checked.stdout)


if __name__ == "__main__":
    unittest.main()
