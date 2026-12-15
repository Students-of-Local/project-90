import copy
import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "ap-three-way-match"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
SPEC_IDS = (
    "ap-three-way-match",
    "ar-aging-buckets",
    "bank-feed-tx-reconcile",
    "bank-ledger-reconcile",
    "contractor-1099-threshold",
    "credit-card-statement-opt",
    "crypto-fifo-cost-basis",
    "debt-payoff-avalanche",
    "deferred-revenue-sched",
    "depreciation-schedule",
    "double-entry-journal",
    "estimated-quarterly-tax",
    "fixed-asset-register-tie",
    "fx-expense-reconcile",
    "gl-account-classify",
    "late-fee-interest-calc",
    "loan-amortization-table",
    "local-eit-lst-tax-prep",
    "medical-bill-itemized-audit",
    "net-worth-rollup",
)


def _load(name):
    spec = importlib.util.spec_from_file_location("ap3wm_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT
BY_TASK = {}
for _case in ALL:
    BY_TASK.setdefault(_case["task_id"], []).append(_case)


def card_of(case):
    return json.loads(case["input"])


def answer_of(case):
    return json.dumps(case["expected"], ensure_ascii=False, separators=(",", ":"))


def case_file(case):
    return json.dumps({"id": case["id"], "input": case["input"], "expected": case["expected"]})


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "ap-three-way-match")
        self.assertEqual(tuple(MANIFEST["fulfills"]), SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertFalse(MANIFEST["think"])
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 448, "think": False})
        self.assertEqual(MANIFEST["verification"]["script"], "scripts/check.py")
        self.assertEqual(MANIFEST["verification"]["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)
        self.assertEqual(MANIFEST["verification"]["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(tuple(schema["properties"]["task_id"]["enum"]), SPEC_IDS)
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 12)

    def test_honesty_probes_are_distinct_and_render(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(json.dumps(probes[0], sort_keys=True), json.dumps(probes[1], sort_keys=True))
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        outputs = []
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertTrue(all(isinstance(line, str) for line in probe["lines"]))
            outputs.append(render(json.dumps(probe)))
        self.assertNotEqual(outputs[0], outputs[1])
        payloads = {case["input"] for case in ALL} | {answer_of(case) for case in ALL}
        for probe in probes:
            self.assertNotIn(json.dumps(probe), payloads)


class ParserTest(unittest.TestCase):
    def test_tolerant_lines_parse(self):
        canonical = card_of(DEV[0])
        noisy = {
            "task_id": "ap-three-way-match",
            "lines": [
                "# Purchase order review",
                "Task: ap-three-way-match",
                "task_id: ap-three-way-match",
                "* " + canonical["lines"][1],
                "- " + canonical["lines"][2].replace(": ", "= ", 1),
                canonical["lines"][3],
                canonical["lines"][4],
            ],
        }
        self.assertEqual(render(json.dumps(noisy)), answer_of(DEV[0]))

    def test_heading_without_separator_is_ignored(self):
        case = DEV[0]
        card = card_of(case)
        card["lines"] = ["Accounting brief"] + card["lines"] + ["End of brief"]
        self.assertEqual(render(json.dumps(card)), answer_of(case))

    def test_duplicate_label_is_rejected(self):
        card = card_of(DEV[0])
        card["lines"] = card["lines"] + [card["lines"][1]]
        with self.assertRaises(CardError):
            render(json.dumps(card))

    def test_every_task_has_a_distinct_signature(self):
        signatures = {task: RENDER.TASK_SIGNATURES[task] for task in SPEC_IDS}
        self.assertEqual(len({frozenset(value) for value in signatures.values()}), 20)
        for task in SPEC_IDS:
            self.assertIn(RENDER.DATA_LABEL[task], signatures[task])


class MisrouteTest(unittest.TestCase):
    def test_swapped_task_id_names_the_other_task(self):
        case = BY_TASK["ar-aging-buckets"][0]
        card = card_of(case)
        card["task_id"] = "ap-three-way-match"
        with self.assertRaises(CardError) as caught:
            render(json.dumps(card))
        self.assertEqual(
            str(caught.exception),
            "FIX: copied lines match ar-aging-buckets keys, set task_id to ar-aging-buckets.",
        )

    def test_misroute_fix_recovers_after_task_id_repair(self):
        case = BY_TASK["net-worth-rollup"][0]
        card = card_of(case)
        card["task_id"] = "bank-ledger-reconcile"
        with self.assertRaises(CardError):
            render(json.dumps(card))
        card["task_id"] = "net-worth-rollup"
        self.assertEqual(render(json.dumps(card)), answer_of(case))

    def test_unknown_task_id_is_rejected(self):
        card = card_of(DEV[0])
        card["task_id"] = "not-a-task"
        with self.assertRaises(CardError):
            render(json.dumps(card))


class GroundingTest(unittest.TestCase):
    def test_runtime_accepts_every_expected_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_runtime_rejects_another_cases_answer(self):
        left = BY_TASK["ap-three-way-match"][0]
        right = BY_TASK["ap-three-way-match"][1]
        self.assertNotEqual(left["expected"], right["expected"])
        issues = check_runtime(left["input"], answer_of(right))
        self.assertTrue(issues)

    def test_runtime_rejects_altered_entity(self):
        case = DEV[0]
        output = copy.deepcopy(case["expected"])
        output["lines"][0] = "entity: SOMETHING-ELSE"
        issues = check_runtime(case["input"], json.dumps(output))
        self.assertIn("FIX: entity must copy the brief Entity line verbatim.", issues)

    def test_runtime_rejects_altered_record_copy(self):
        case = DEV[0]
        output = copy.deepcopy(case["expected"])
        index = output["lines"].index(next(line for line in output["lines"] if line.startswith("records: ")))
        output["lines"][index] = output["lines"][index].replace("|1250|", "|1251|", 1)
        issues = check_runtime(case["input"], json.dumps(output))
        self.assertTrue(any("records" in issue for issue in issues))

    def test_runtime_rejects_altered_parameter_copy(self):
        case = DEV[0]
        output = copy.deepcopy(case["expected"])
        index = output["lines"].index(next(line for line in output["lines"] if line.startswith("params: ")))
        output["lines"][index] = "params: tolerance_cents=3"
        issues = check_runtime(case["input"], json.dumps(output))
        self.assertIn("FIX: params must copy every brief parameter name and value verbatim.", issues)

    def test_runtime_rejects_wrong_record_count(self):
        case = DEV[0]
        output = copy.deepcopy(case["expected"])
        index = output["lines"].index(next(line for line in output["lines"] if line.startswith("record_count: ")))
        output["lines"][index] = "record_count: 99"
        issues = check_runtime(case["input"], json.dumps(output))
        self.assertIn("FIX: record_count must equal the number of brief data records.", issues)

    def test_runtime_rejects_bad_shape_and_empty(self):
        case = DEV[0]
        for bad in ("", "{}", "not json", json.dumps({"task_id": case["task_id"]})):
            with self.subTest(bad=bad):
                self.assertEqual(check_runtime(case["input"], bad), [CHECK._SHAPE_FIX])

    def test_runtime_rejects_broken_domain_tie(self):
        case = next(item for item in ALL if item["task_id"] == "ar-aging-buckets")
        output = copy.deepcopy(case["expected"])
        index = output["lines"].index(next(line for line in output["lines"] if line.startswith("total_cents: ")))
        output["lines"][index] = "total_cents: 1"
        issues = check_runtime(case["input"], json.dumps(output))
        self.assertIn("FIX: total_cents must equal the sum of the five bucket rows.", issues)

    def test_po_over_receipt_and_over_billing_hold_and_cap_accepted(self):
        for order, received, billed, exp_verdict, exp_accepted in (
            (12, 12, 12, "RELEASE", 12270),
            (12, 10, 12, "HOLD", 10270),
            (10, 12, 12, "HOLD", 10270),
            (10, 12, 10, "HOLD", 10270),
        ):
            raw = json.dumps({
                "task_id": "ap-three-way-match",
                "lines": [
                    "Task: ap-three-way-match",
                    "Entity: AP3W-9527",
                    "Date: 2026-12-14",
                    "Params: tolerance_cents=0",
                    f"Lines: L-9527|BOX-8|{order}|1000|{received}|{billed}|1000;L-9528|PEN-9|1|150|1|1|150;L-9529|PEN-8|1|120|1|1|120",
                ],
            })
            rendered = render(raw)
            lines = json.loads(rendered)["lines"]
            self.assertIn(f"verdict: {exp_verdict}", lines)
            self.assertIn(f"accepted_cents: {exp_accepted}", lines)
            self.assertEqual(check_runtime(raw, rendered), [])

    def test_duplicate_po_line_id_rejected_while_distinct_same_sku_allowed(self):
        item = "L-9527|BOX-8|10|1000|10|10|1000"
        tail = "L-9529|PEN-8|1|120|1|1|120"
        distinct_raw = json.dumps({
            "task_id": "ap-three-way-match",
            "lines": [
                "Task: ap-three-way-match",
                "Entity: AP3W-9527",
                "Date: 2026-12-14",
                "Params: tolerance_cents=0",
                "Lines: " + ";".join([item, item.replace("9527", "9528"), tail]),
            ],
        })
        rendered = render(distinct_raw)
        control = json.loads(rendered)
        self.assertIn("verdict: RELEASE", control["lines"])
        self.assertIn("accepted_cents: 20120", control["lines"])
        self.assertEqual(check_runtime(distinct_raw, rendered), [])

        for second in (item, item.replace("BOX-8", "BAG-4")):
            dup_raw = json.dumps({
                "task_id": "ap-three-way-match",
                "lines": [
                    "Task: ap-three-way-match",
                    "Entity: AP3W-9527",
                    "Date: 2026-12-14",
                    "Params: tolerance_cents=0",
                    "Lines: " + ";".join([item, second, tail]),
                ],
            })
            with self.assertRaises(CardError) as ctx:
                render(dup_raw)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))
            forged = copy.deepcopy(control)
            forged["lines"][3] = "rows: L-9527 L-9527 L-9529"
            forged["lines"][5] = "records: " + ";".join([item, second, tail])
            issues = check_runtime(dup_raw, json.dumps(forged))
            self.assertTrue(issues)
            self.assertTrue(issues[0].startswith("FIX:"))

    def test_runtime_rejects_every_numeric_result_mutation(self):
        import re
        for case in DEV:
            exp = case["expected"]
            for idx, line in enumerate(exp["lines"][6:], start=6):
                key, val = line.split(": ", 1)
                if re.fullmatch(r"-?\d+", val):
                    mutated = copy.deepcopy(exp)
                    mutated["lines"][idx] = f"{key}: {int(val) + 1}"
                    with self.subTest(task=case["task_id"], field=key):
                        self.assertTrue(check_runtime(case["input"], json.dumps(mutated)))
                elif re.fullmatch(r"\d+\.\d+", val):
                    mutated = copy.deepcopy(exp)
                    mutated["lines"][idx] = f"{key}: {float(val) + 1.0:.2f}"
                    with self.subTest(task=case["task_id"], field=key):
                        self.assertTrue(check_runtime(case["input"], json.dumps(mutated)))


class GradeTest(unittest.TestCase):
    def test_grade_accepts_every_expected_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_grade_rejects_another_cases_answer(self):
        left = DEV[0]
        right = DEV[1]
        issues = check_grade(left, answer_of(right))
        self.assertTrue(issues)

    def test_grade_rejects_one_cent_drift(self):
        case = next(item for item in ALL if item["task_id"] == "net-worth-rollup")
        output = copy.deepcopy(case["expected"])
        index = output["lines"].index(next(line for line in output["lines"] if line.startswith("net_worth_cents: ")))
        value = int(output["lines"][index].split(": ", 1)[1]) + 1
        output["lines"][index] = "net_worth_cents: " + str(value)
        issues = check_grade(case, json.dumps(output))
        self.assertTrue(issues)

    def test_grade_rejects_malformed_expected(self):
        case = copy.deepcopy(DEV[0])
        case["expected"] = {"task_id": case["task_id"], "lines": []}
        self.assertTrue(check_grade(case, answer_of(DEV[0])))


class EvalInventoryTest(unittest.TestCase):
    def test_split_sizes_and_per_task_coverage(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        for task in SPEC_IDS:
            self.assertEqual(sum(1 for case in DEV if case["task_id"] == task), 1)
            self.assertEqual(sum(1 for case in HELDOUT if case["task_id"] == task), 3)

    def test_every_input_and_expected_is_disjoint(self):
        inputs = [case["input"] for case in ALL]
        expected = [json.dumps(case["expected"], sort_keys=True) for case in ALL]
        self.assertEqual(len(set(inputs)), 80)
        self.assertEqual(len(set(expected)), 80)
        self.assertEqual(len({case["id"] for case in ALL}), 80)

    def test_each_task_renders_a_distinct_answer_shape(self):
        lines_by_task = {}
        for task in SPEC_IDS:
            output = json.loads(render(BY_TASK[task][0]["input"]))
            self.assertEqual(output["task_id"], task)
            self.assertGreaterEqual(len(output["lines"]), 11)
            self.assertLessEqual(len(output["lines"]), 12)
            lines_by_task[task] = tuple(output["lines"][6:])
        self.assertEqual(len({tuple(lines[:1]) for lines in lines_by_task.values()}), 20)


class CliRoundTripTest(unittest.TestCase):
    def _run(self, args):
        return subprocess.run(args, capture_output=True, text=True, timeout=60)

    def test_all_eighty_cases_render_and_check(self):
        with tempfile.TemporaryDirectory() as raw:
            work = Path(raw)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    input_path = work / "input.json"
                    output_path = work / "output.json"
                    case_path = work / "case.json"
                    input_path.write_text(case["input"], encoding="utf-8")
                    case_path.write_text(case_file(case), encoding="utf-8")
                    rendered = self._run([sys.executable, str(SCRIPTS / "render.py"), "--input", str(input_path)])
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    output_path.write_text(rendered.stdout, encoding="utf-8")
                    self.assertEqual(json.loads(rendered.stdout), case["expected"])
                    runtime = self._run([sys.executable, str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(output_path)])
                    self.assertEqual(runtime.returncode, 0, runtime.stdout)
                    self.assertEqual(runtime.stdout.strip(), "PASS")
                    grade = self._run([sys.executable, str(SCRIPTS / "check.py"), "grade", "--case", str(case_path), "--output", str(output_path)])
                    self.assertEqual(grade.returncode, 0, grade.stdout)
                    self.assertEqual(grade.stdout.strip(), "PASS")

    def test_mode_alias_matches_positional_phase(self):
        case = DEV[0]
        with tempfile.TemporaryDirectory() as raw:
            work = Path(raw)
            case_path = work / "case.json"
            output_path = work / "output.json"
            case_path.write_text(case_file(case), encoding="utf-8")
            output_path.write_text(answer_of(case), encoding="utf-8")
            for phase in ("runtime", "grade"):
                positional = self._run([sys.executable, str(SCRIPTS / "check.py"), phase, "--case", str(case_path), "--output", str(output_path)])
                aliased = self._run([sys.executable, str(SCRIPTS / "check.py"), "--mode", phase, "--case", str(case_path), "--output", str(output_path)])
                self.assertEqual(positional.returncode, 0, positional.stdout)
                self.assertEqual(aliased.returncode, 0, aliased.stdout)

    def test_bad_output_exits_one_with_rule_only_fix(self):
        case = DEV[0]
        with tempfile.TemporaryDirectory() as raw:
            work = Path(raw)
            case_path = work / "case.json"
            output_path = work / "output.json"
            case_path.write_text(case_file(case), encoding="utf-8")
            output_path.write_text("{}", encoding="utf-8")
            result = self._run([sys.executable, str(SCRIPTS / "check.py"), "grade", "--case", str(case_path), "--output", str(output_path)])
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.strip(), CHECK._SHAPE_FIX)


if __name__ == "__main__":
    unittest.main()
