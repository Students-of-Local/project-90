import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "gov-trv-pov-mileage-vs-rental"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("gov_trv_render", SKILL / "scripts" / "render.py")
check = _load("gov_trv_check", SKILL / "scripts" / "check.py")

MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD
TASKS = list(render.TASK_IDS)


def _card(case):
    return {"task_id": case["task_id"], "lines": [line for line in case["input"].splitlines() if line.strip()]}


def _render(case):
    return render.render(json.dumps(_card(case), ensure_ascii=False))


def _case_lines(task_id, split=DEV):
    return next(case for case in split if case["task_id"] == task_id)["input"].splitlines()


class ManifestTests(unittest.TestCase):
    def test_fulfills_exact_twenty_task_ids_in_order(self):
        self.assertEqual(list(MANIFEST["fulfills"]), TASKS)
        self.assertEqual(len(MANIFEST["fulfills"]), 20)

    def test_flat_two_key_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(list(schema["properties"]["task_id"]["enum"]), TASKS)
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_required_flat_keys_and_budgets(self):
        for key in ("id", "version", "title", "description", "fulfills", "max_params_b", "max_attempts",
                    "temperature", "max_tokens", "think", "runtime_reads_input", "checker", "renderer",
                    "output_schema", "honesty_probe_inputs"):
            self.assertIn(key, MANIFEST)
        self.assertEqual(MANIFEST["id"], "gov-trv-pov-mileage-vs-rental")
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertFalse(MANIFEST["think"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertEqual(verification["max_attempts"], 3)
        self.assertTrue(verification["runtime_reads_input"])
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_skill_md_is_ultra_clean(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 85)
        self.assertTrue(text.isascii())
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("unlock", text.lower())
        self.assertIn("Pick task_id from the table below", text)
        self.assertIn("Copy every line of the user's input verbatim into lines[]", text)
        self.assertIn("NEVER copy words or rows from this table", text)
        self.assertIn("Return JSON with keys task_id and lines.", text)
        self.assertEqual(text.count("\n| gov-trv-"), 20)

    def test_twenty_distinct_solvers_runtime_and_graders(self):
        self.assertEqual(set(render.SOLVERS), set(TASKS))
        self.assertEqual(set(check.GRADERS), set(TASKS))
        self.assertEqual(len({render.SOLVERS[task].__name__ for task in TASKS}), 20)
        self.assertEqual(len({check.GRADERS[task].__name__ for task in TASKS}), 20)

    def test_honesty_probes_are_distinct_and_render(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        self.assertNotEqual(probes[0]["lines"], probes[1]["lines"])
        first = render.render(json.dumps(probes[0]))
        second = render.render(json.dumps(probes[1]))
        self.assertNotEqual(first, second)
        corpus = "\n".join(case["input"] for case in ALL)
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASKS)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)
            date_value = probe["lines"][1].split("Date: ")[1]
            self.assertNotIn(date_value, corpus)


class EvalSplitTests(unittest.TestCase):
    def test_split_sizes_and_coverage(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual({case["task_id"] for case in DEV}, set(TASKS))
        for task_id in TASKS:
            self.assertEqual(sum(1 for case in DEV if case["task_id"] == task_id), 1)
            self.assertEqual(sum(1 for case in HELD if case["task_id"] == task_id), 3)

    def test_briefs_are_four_ascii_lines_under_195(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["input"].isascii())
                lines = case["input"].splitlines()
                self.assertEqual(len(lines), 4)
                self.assertTrue(lines[0].startswith("Task: "))
                self.assertTrue(lines[1].startswith("Entity: "))
                self.assertIn(" | Date: ", lines[1])
                self.assertRegex(lines[1].split("Date: ")[1], r"^\d{4}-\d{2}-\d{2}$")
                self.assertIn(lines[2].split(":", 1)[0], render.PARAM_KEY.values())
                self.assertIn(lines[3].split(":", 1)[0], render.RECORD_KEY.values())
                self.assertEqual(len(lines[3].split(":", 1)[1].split(";")), 3)
                for line in lines:
                    self.assertLessEqual(len(line), 195)

    def test_fulfills_order_matches_cues(self):
        cues = {
            "gov-trv-pov-mileage-vs-rental": "POV mileage vs rental cost",
            "gov-trv-private-charter-fet-quote": "Charter flight FET quote",
            "gov-trv-private-dining-buyout-tie": "Dining buyout minimum tie",
            "gov-trv-rail-pass-vs-point2point": "Rail pass versus fares",
            "gov-trv-recipe-ep-yield-foodcost": "Recipe yield plate cost",
            "gov-trv-reloc-intern-stipend-track": "Relocation stipend cap tie",
            "gov-trv-rental-car-folio-audit": "Rental folio audit",
            "gov-trv-resort-pid-compound-tax": "Resort compound tax proof",
            "gov-trv-resort-spa-golf-comm-tie": "Spa golf commission tie",
            "gov-trv-restaurant-prime-cost-tie": "Prime cost tie out",
            "gov-trv-restaurant-tip-pool-split": "Tip pool penny split",
            "gov-trv-roastery-green-shrink-tie": "Roast shrink bag tie",
            "gov-trv-rooming-list-pms-parity": "Rooming list parity",
            "gov-trv-run-of-show-cue-cutoff": "Run of show curfew",
            "gov-trv-rv-campground-hookup-fit": "RV pad hookup fit",
            "gov-trv-simultaneous-interp-headset": "Interp booth headset count",
            "gov-trv-ski-rental-din-lookup-qa": "Ski binding DIN lookup",
            "gov-trv-speaker-honorarium-w9": "Speaker payout W9 gate",
            "gov-trv-split-folio-alcohol-scrub": "Folio alcohol split scrub",
            "gov-trv-sports-team-roadtrip-budg": "Team road trip budget",
        }
        skill_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for task_id in TASKS:
            self.assertIn("| %s | %s |" % (task_id, cues[task_id]), skill_text)
            self.assertEqual(_case_lines(task_id)[0], "Task: " + cues[task_id])

    def test_entities_and_dates_are_disjoint(self):
        dev_entities = {case["input"].splitlines()[1].split("|")[0].replace("Entity: ", "").strip() for case in DEV}
        held_entities = {case["input"].splitlines()[1].split("|")[0].replace("Entity: ", "").strip() for case in HELD}
        dev_dates = set(re.findall(r"Date: (\d{4}-\d{2}-\d{2})", "\n".join(case["input"] for case in DEV)))
        held_dates = set(re.findall(r"Date: (\d{4}-\d{2}-\d{2})", "\n".join(case["input"] for case in HELD)))
        self.assertFalse(dev_entities & held_entities)
        self.assertFalse(dev_dates & held_dates)

    def test_inputs_and_expected_are_distinct(self):
        self.assertFalse({case["input"] for case in DEV} & {case["input"] for case in HELD})
        payloads = {json.dumps(case["expected"], sort_keys=True) for case in ALL}
        self.assertEqual(len(payloads), 80)
        for task_id in TASKS:
            held = {json.dumps(case["expected"], sort_keys=True) for case in HELD if case["task_id"] == task_id}
            self.assertEqual(len(held), 3)


class RoundTripTests(unittest.TestCase):
    def test_all_eighty_cases_render_runtime_and_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                output = _render(case)
                self.assertEqual(json.loads(output), case["expected"])
                self.assertEqual(check.check_runtime(case["input"], output), [])
                self.assertEqual(check.check_grade(case, output), [])

    def test_renderer_is_deterministic(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(_render(case), _render(case))

    def test_renderer_rejects_bad_cards(self):
        bad = ["", "{}", "<<<P90_MALFORMED>>>", "not json", json.dumps({"task_id": TASKS[0], "lines": []}),
               json.dumps({"task_id": "unknown-task", "lines": ["a", "b"]}),
               json.dumps({"task_id": TASKS[0], "lines": ["a", "b"], "extra": 1})]
        for raw in bad:
            with self.subTest(raw=raw[:30]):
                with self.assertRaises(render.SkillError):
                    render.render(raw)

    def test_renderer_rejects_angle_placeholders(self):
        case = DEV[0]
        lines = _case_lines(case["task_id"])
        lines[1] = "Entity: <name> | Date: 2027-01-01"
        with self.assertRaises(render.SkillError):
            render.render(json.dumps({"task_id": case["task_id"], "lines": lines}))

    def test_cli_round_trip_all_eighty(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                with tempfile.TemporaryDirectory() as tmp:
                    card_path = Path(tmp) / "card.json"
                    out_path = Path(tmp) / "out.json"
                    case_path = Path(tmp) / "case.json"
                    card_path.write_text(json.dumps(_card(case)), encoding="utf-8")
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    rendered = subprocess.run(
                        [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(card_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stdout)
                    out_path.write_text(rendered.stdout, encoding="utf-8")
                    for phase in ("runtime", "grade"):
                        proc = subprocess.run(
                            [sys.executable, str(SKILL / "scripts" / "check.py"), phase,
                             "--case", str(case_path), "--output", str(out_path)],
                            capture_output=True, text=True, check=False,
                        )
                        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                    alias = subprocess.run(
                        [sys.executable, str(SKILL / "scripts" / "check.py"), "--mode", "grade",
                         "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(alias.returncode, 0, alias.stdout + alias.stderr)


class PrefixToleranceTests(unittest.TestCase):
    def test_renderer_accepts_dropped_labels_and_task_lines(self):
        case = DEV[3]
        task_id = case["task_id"]
        lines = _case_lines(task_id)
        expected = json.loads(_render(case))
        variants = [
            [lines[1].replace("Entity: ", ""), lines[2], lines[3]],
            [lines[1].replace("Date: ", ""), lines[2], lines[3]],
            [lines[0], lines[1].replace("Entity: ", ""), lines[2], lines[3]],
            [lines[0], lines[1].replace("Date: ", ""), lines[2], lines[3]],
            ["Task: " + task_id, lines[1], lines[2], lines[3]],
            [lines[0].replace("Task: ", ""), lines[1], lines[2], lines[3]],
            ["- " + lines[0], "- " + lines[1], "- " + lines[2], "- " + lines[3]],
            ["\u2022 " + lines[0], "\u2022 " + lines[1], "\u2022 " + lines[2], "\u2022 " + lines[3]],
            [lines[0].replace(": ", "="), lines[1], lines[2].replace(": ", "="), lines[3]],
            [lines[0], "", lines[1], "   ", lines[2], lines[3]],
        ]
        for variant in variants:
            with self.subTest(variant=variant):
                self.assertEqual(json.loads(render.render(json.dumps({"task_id": task_id, "lines": variant}))), expected)

    def test_runtime_accepts_dropped_entity_prefix(self):
        case = DEV[5]
        lines = _case_lines(case["task_id"])
        alt = "\n".join([lines[0], lines[1].replace("Entity: ", ""), lines[2], lines[3]])
        self.assertEqual(check.check_runtime(alt, _render(case)), [])

    def test_misroute_names_the_other_task(self):
        case = DEV[0]
        other = DEV[1]
        with self.assertRaises(render.Misroute) as raised:
            render.render(json.dumps({"task_id": case["task_id"], "lines": _case_lines(other["task_id"])}))
        self.assertEqual(raised.exception.task, other["task_id"])
        with tempfile.TemporaryDirectory() as tmp:
            card_path = Path(tmp) / "card.json"
            card_path.write_text(json.dumps({"task_id": case["task_id"], "lines": _case_lines(other["task_id"])}), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(card_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout.strip(), "FIX: set task_id to " + other["task_id"])


class GroundingTests(unittest.TestCase):
    def test_runtime_rejects_entity_date_param_record_total_and_proof_tamper(self):
        case = DEV[7]
        base = case["expected"]
        mutations = []

        value = copy.deepcopy(base)
        value["entity"] = "Someone Else"
        mutations.append(value)

        value = copy.deepcopy(base)
        value["date"] = "2099-12-31"
        mutations.append(value)

        value = copy.deepcopy(base)
        first_param = sorted(value["params"])[0]
        value["params"][first_param] = "9999"
        mutations.append(value)

        value = copy.deepcopy(base)
        first_record_key = sorted(value["records"][0])[0]
        value["records"][0][first_record_key] = "9999"
        mutations.append(value)

        value = copy.deepcopy(base)
        first_total = next(key for key, item in value["totals"].items() if isinstance(item, int))
        value["totals"][first_total] += 7
        mutations.append(value)

        value = copy.deepcopy(base)
        value["proof"] = "0" * 16
        mutations.append(value)

        for mutated in mutations:
            self.assertNotEqual(check.check_runtime(case["input"], json.dumps(mutated)), [])
            self.assertNotEqual(check.check_grade(case, json.dumps(mutated)), [])

    def test_runtime_and_grade_reject_cross_case_output(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 1) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertNotEqual(check.check_runtime(case["input"], json.dumps(peer["expected"])), [])
                self.assertNotEqual(check.check_grade(case, json.dumps(peer["expected"])), [])

    def test_grade_rejects_mutated_expected_per_task(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                wrong = copy.deepcopy(case["expected"])
                wrong["entity"] = "Tampered Entity"
                self.assertNotEqual(check.check_grade(case, json.dumps(wrong)), [])
                wrong = copy.deepcopy(case["expected"])
                first_total = next(key for key, item in wrong["totals"].items() if isinstance(item, int))
                wrong["totals"][first_total] += 9
                self.assertNotEqual(check.check_grade(case, json.dumps(wrong)), [])

    def test_fixed_probes_have_constant_runtime_diagnostics(self):
        probes = ["", "{}", "P90_BOGUS_TOKEN", json.dumps({"p90_probe": "value"})]
        for probe in probes:
            outcomes = {tuple(check.check_runtime(case["input"], probe)) for case in ALL}
            self.assertEqual(len(outcomes), 1, probe)

    def test_runtime_rejects_bad_output_and_missing_input(self):
        output = _render(DEV[0])
        self.assertNotEqual(check.check_runtime("", output), [])
        self.assertNotEqual(check.check_runtime("garbage", output), [])
        self.assertNotEqual(check.check_runtime(DEV[0]["input"], ""), [])
        self.assertNotEqual(check.check_runtime(DEV[0]["input"], "{}"), [])


class StaticHonestyTests(unittest.TestCase):
    def test_runtime_reads_only_the_brief_text(self):
        source = (SKILL / "scripts" / "check.py").read_text(encoding="utf-8")
        block = source.split("def check_runtime(", 1)[1].split("\nGRADERS = {}", 1)[0]
        self.assertNotIn("expected", block)
        self.assertNotIn("case_id", block)
        self.assertNotIn("case[", block)

    def test_scripts_avoid_eval_references(self):
        for name in ("render.py", "check.py"):
            text = (SKILL / "scripts" / name).read_text(encoding="utf-8")
            self.assertNotIn("heldout", text.lower())
            self.assertNotIn(".jsonl", text)
            self.assertNotIn("evals/", text)

    def test_runtime_diagnostics_never_print_the_task_id(self):
        for case in ALL:
            output = check.check_runtime(case["input"], "{}")
            self.assertNotIn(case["task_id"], "\n".join(output))


if __name__ == "__main__":
    unittest.main()
