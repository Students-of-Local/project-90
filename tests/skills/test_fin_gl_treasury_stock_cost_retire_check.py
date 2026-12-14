import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "fin-gl-treasury-stock-cost-retire"
_TASK_IDS = {
    "fin-gl-treasury-stock-cost-retire",
    "fin-gl-warrant-liab-asc815-mtm",
    "fin-gl-safe-note-series-a-conv",
    "fin-gl-payroll-benefit-clearing",
    "fin-gl-401k-match-trueup-accrual",
    "fin-gl-sales-draw-recovery-je",
    "fin-gl-royalty-advance-recoup",
    "fin-gl-construction-poc-cie-bie",
    "fin-gl-oil-gas-jib-partner-bill",
    "fin-gl-crypto-asu2023-08-fv-je",
    "fin-gl-staking-reward-basis-je",
    "fin-gl-revolver-undrawn-fee-je",
    "fin-gl-asc250-prior-restate-je",
    "fin-gl-discontinued-ops-asc205",
    "fin-gl-restructuring-asc420-roll",
}
_ROW_MONEY = {
    "fin-gl-treasury-stock-cost-retire": ("cost_removed", "0.01"),
    "fin-gl-warrant-liab-asc815-mtm": ("fair_value", "0.01"),
    "fin-gl-safe-note-series-a-conv": ("shares", "0.000001"),
    "fin-gl-payroll-benefit-clearing": ("withheld", "0.01"),
    "fin-gl-401k-match-trueup-accrual": ("annual_match", "0.01"),
    "fin-gl-sales-draw-recovery-je": ("applied", "0.01"),
    "fin-gl-royalty-advance-recoup": ("recouped", "0.01"),
    "fin-gl-construction-poc-cie-bie": ("earned_revenue", "0.01"),
    "fin-gl-oil-gas-jib-partner-bill": ("cost_share", "0.01"),
    "fin-gl-crypto-asu2023-08-fv-je": ("fair_value", "0.01"),
    "fin-gl-staking-reward-basis-je": ("income", "0.01"),
    "fin-gl-revolver-undrawn-fee-je": ("interest", "0.01"),
    "fin-gl-asc250-prior-restate-je": ("net", "0.01"),
    "fin-gl-discontinued-ops-asc205": ("pretax", "0.01"),
    "fin-gl-restructuring-asc420-roll": ("recognized", "0.01"),
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("fin_gl_treasury_render", _SKILL / "scripts" / "render.py")
check = _load("fin_gl_treasury_check", _SKILL / "scripts" / "check.py")

DEV_CASES = [json.loads(line) for line in (_SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELDOUT_CASES = [json.loads(line) for line in (_SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _card(case):
    return json.loads(case["input"])


def _compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _first_numeric(mapping):
    for key, value in mapping.items():
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            return key, value
    raise AssertionError("no numeric field")


class RoundTripTests(unittest.TestCase):
    def test_every_task_has_dev_and_three_heldout_cases(self):
        for task_id in _TASK_IDS:
            dev = [case for case in DEV_CASES if case["task_id"] == task_id]
            held = [case for case in HELDOUT_CASES if case["task_id"] == task_id]
            self.assertEqual(len(dev), 1, task_id)
            self.assertEqual(len(held), 3, task_id)

    def test_splits_are_disjoint(self):
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 60)
        self.assertEqual(len({case["input"] for case in ALL_CASES}), 60)

    def test_all_sixty_cases_round_trip(self):
        for case in ALL_CASES:
            output = render.render(case["input"])
            self.assertEqual(output, _compact(case["expected"]), case["id"])
            self.assertEqual(check.check_runtime("", output), [], case["id"])
            self.assertEqual(check.check_grade(case, output), [], case["id"])

    def test_expected_card_passes_as_positive_reference(self):
        for case in ALL_CASES:
            output = _compact(case["expected"])
            self.assertEqual(check.check_runtime("", output), [], case["id"])
            self.assertEqual(check.check_grade(case, output), [], case["id"])

    def test_renderer_is_deterministic(self):
        case = ALL_CASES[0]
        self.assertEqual(render.render(case["input"]), render.render(case["input"]))

    def test_fifteen_distinct_solver_functions(self):
        self.assertEqual(len(render.SOLVERS), 15)
        self.assertEqual(set(render.SOLVERS), _TASK_IDS)
        self.assertEqual(len({id(fn) for fn in render.SOLVERS.values()}), 15)
        for task_id, fn in render.SOLVERS.items():
            self.assertTrue(fn.__name__.startswith("_solve_"), task_id)

    def test_fifteen_distinct_grade_functions(self):
        self.assertEqual(len(check.GRADERS), 15)
        self.assertEqual(set(check.GRADERS), _TASK_IDS)
        self.assertEqual(len({id(fn) for fn in check.GRADERS.values()}), 15)

    def test_every_proof_value_is_zero(self):
        for case in ALL_CASES:
            for key, value in case["expected"]["proof"].items():
                self.assertEqual(value, 0.0, f"{case['id']} {key}")


class RendererInputTests(unittest.TestCase):
    def test_empty_reply_rejected(self):
        with self.assertRaises(render.CardError) as caught:
            render.render("")
        self.assertTrue(str(caught.exception).startswith("FIX:") or "empty" in str(caught.exception).lower())

    def test_non_json_reply_rejected(self):
        with self.assertRaises(render.CardError):
            render.render("not a card")

    def test_unknown_task_id_rejected(self):
        card = _card(ALL_CASES[0])
        card["task_id"] = "fin-gl-unknown-task"
        with self.assertRaises(render.CardError):
            render.render(json.dumps(card))

    def test_missing_records_rejected(self):
        card = _card(ALL_CASES[0])
        card["records"] = []
        with self.assertRaises(render.CardError):
            render.render(json.dumps(card))

    def test_non_array_params_rejected(self):
        card = _card(ALL_CASES[0])
        card["params"] = "method: fifo"
        with self.assertRaises(render.CardError):
            render.render(json.dumps(card))

    def test_bad_date_rejected(self):
        card = _card(ALL_CASES[0])
        card["as_of_date"] = "31/31/2026"
        with self.assertRaises(render.CardError):
            render.render(json.dumps(card))

    def test_empty_entity_rejected(self):
        card = _card(ALL_CASES[0])
        card["entity"] = "  "
        with self.assertRaises(render.CardError):
            render.render(json.dumps(card))

    def test_extra_key_rejected(self):
        card = _card(ALL_CASES[0])
        card["totals"] = {}
        with self.assertRaises(render.CardError):
            render.render(json.dumps(card))

    def test_pipe_record_in_params_is_routed_and_deduplicated(self):
        for case in ALL_CASES:
            card = _card(case)
            moved = card["records"][0]
            card["params"] = [*card["params"], moved, moved]
            self.assertEqual(render.render(json.dumps(card)), _compact(case["expected"]), case["id"])

    def test_cli_exit_codes(self):
        case = ALL_CASES[0]
        with tempfile.TemporaryDirectory() as tmp:
            card_file = Path(tmp) / "card.json"
            card_file.write_text(case["input"], encoding="utf-8")
            good = subprocess.run(
                [sys.executable, str(_SKILL / "scripts" / "render.py"), "--input", str(card_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stdout.strip(), _compact(case["expected"]))
            bad_file = Path(tmp) / "bad.json"
            bad_file.write_text("", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(_SKILL / "scripts" / "render.py"), "--input", str(bad_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("FIX:", bad.stdout)
            self.assertNotIn("Traceback", bad.stdout + bad.stderr)


class RuntimeFailureTests(unittest.TestCase):
    def test_runtime_rejects_malformed_output(self):
        for text in ("", "{}", "P90_BOGUS_payload", "{", "[]", '{"task_id": "x"}'):
            self.assertNotEqual(check.check_runtime("", text), [], repr(text))

    def test_runtime_rejects_tampered_totals(self):
        for case in ALL_CASES:
            data = copy.deepcopy(case["expected"])
            key, value = _first_numeric(data["totals"])
            data["totals"][key] = value + 1 if isinstance(value, int) else round(value + 0.01, 6)
            self.assertNotEqual(check.check_runtime("", _compact(data)), [], f"{case['id']} {key}")

    def test_runtime_rejects_tampered_row_math(self):
        for case in ALL_CASES:
            data = copy.deepcopy(case["expected"])
            key, step = _ROW_MONEY[case["task_id"]]
            value = check.Decimal(str(data["rows"][0][key])) + check.Decimal(step)
            data["rows"][0][key] = float(value)
            self.assertNotEqual(check.check_runtime("", _compact(data)), [], f"{case['id']} {key}")

    def test_runtime_rejects_false_proof(self):
        for case in ALL_CASES:
            data = copy.deepcopy(case["expected"])
            key = next(iter(data["proof"]))
            data["proof"][key] = 1.0
            self.assertNotEqual(check.check_runtime("", _compact(data)), [], f"{case['id']} {key}")

    def test_runtime_rejects_bad_task_enum(self):
        data = copy.deepcopy(ALL_CASES[0]["expected"])
        data["task_id"] = "fin-gl-unknown-task"
        self.assertNotEqual(check.check_runtime("", _compact(data)), [])


class GradeFailureTests(unittest.TestCase):
    def test_grade_rejects_another_case_output(self):
        for index, case in enumerate(ALL_CASES):
            other = ALL_CASES[(index + 1) % len(ALL_CASES)]
            self.assertNotEqual(check.check_grade(case, _compact(other["expected"])), [], case["id"])

    def test_grade_rejects_task_id_mismatch(self):
        case = ALL_CASES[0]
        data = copy.deepcopy(case["expected"])
        data["task_id"] = "fin-gl-staking-reward-basis-je"
        self.assertNotEqual(check.check_grade(case, _compact(data)), [], case["id"])

    def test_grade_rejects_changed_as_of_date(self):
        case = ALL_CASES[0]
        data = copy.deepcopy(case["expected"])
        data["as_of_date"] = "1999-01-01"
        self.assertNotEqual(check.check_grade(case, _compact(data)), [], case["id"])

    def test_grade_rejects_changed_entity(self):
        case = ALL_CASES[0]
        data = copy.deepcopy(case["expected"])
        data["entity"] = "Some Other Entity LLC"
        self.assertNotEqual(check.check_grade(case, _compact(data)), [], case["id"])

    def test_checker_cli_exit_codes(self):
        case = ALL_CASES[0]
        output = _compact(case["expected"])
        with tempfile.TemporaryDirectory() as tmp:
            case_file = Path(tmp) / "case.json"
            out_file = Path(tmp) / "out.txt"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            out_file.write_text(output, encoding="utf-8")
            for phase in ("runtime", "grade"):
                good = subprocess.run(
                    [sys.executable, str(_SKILL / "scripts" / "check.py"), phase, "--case", str(case_file), "--output", str(out_file)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(good.returncode, 0, f"{phase} {good.stdout} {good.stderr}")
                self.assertIn("PASS", good.stdout)
            out_file.write_text("{}", encoding="utf-8")
            for phase in ("runtime", "grade"):
                bad = subprocess.run(
                    [sys.executable, str(_SKILL / "scripts" / "check.py"), phase, "--case", str(case_file), "--output", str(out_file)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(bad.returncode, 1, phase)
                self.assertIn("FIX:", bad.stdout)
                self.assertNotIn("Traceback", bad.stdout + bad.stderr)


class ManifestTests(unittest.TestCase):
    def test_manifest_fulfills_all_fifteen_tasks(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["fulfills"]), _TASK_IDS)
        self.assertEqual(manifest["runtime_reads_input"], False)
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertEqual(set(manifest["output_schema"]["properties"]["task_id"]["enum"]), _TASK_IDS)
        self.assertEqual(manifest["output_schema"]["additionalProperties"], False)
        self.assertEqual(set(manifest["output_schema"]["required"]), {"task_id", "as_of_date", "entity", "params", "records"})

    def test_honesty_probes_render_distinct_valid_cards(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertEqual(len({probe["task_id"] for probe in probes}), 2)
        outputs = []
        for probe in probes:
            output = render.render(json.dumps(probe))
            self.assertEqual(check.check_runtime("", output), [])
            outputs.append(output)
        self.assertEqual(len(set(outputs)), 2)

    def test_honesty_probes_are_disjoint_from_eval_inputs(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        probe_text = {_compact(probe) for probe in manifest["honesty_probe_inputs"]}
        self.assertEqual(len(probe_text), 2)
        for case in ALL_CASES:
            self.assertNotIn(_compact(_card(case)), probe_text)

    def test_probe_records_match_expected_shape(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        for probe in manifest["honesty_probe_inputs"]:
            self.assertEqual(set(probe), {"task_id", "as_of_date", "entity", "params", "records"})
            self.assertIsInstance(probe["params"], list)
            self.assertIsInstance(probe["records"], list)
            self.assertTrue(all(isinstance(item, str) for item in probe["records"]))


class FieldRuleTests(unittest.TestCase):
    def test_all_row_amounts_are_exact_precision(self):
        for case in ALL_CASES:
            for row in case["expected"]["rows"]:
                for key, value in row.items():
                    if isinstance(value, float):
                        self.assertEqual(check.Decimal(str(value)).quantize(check.Q8), check.Decimal(str(value)), f"{case['id']} {key}")

    def test_benefits_rows_are_fixed_order(self):
        for case in ALL_CASES:
            if case["task_id"] == "fin-gl-payroll-benefit-clearing":
                self.assertEqual([row["benefit"] for row in case["expected"]["rows"]], ["medical", "dental", "401k", "hsa"])

    def test_working_interest_percentages_sum_to_one_hundred(self):
        for case in ALL_CASES:
            if case["task_id"] == "fin-gl-oil-gas-jib-partner-bill":
                total = sum(check.Decimal(str(row["wi_pct"])) for row in case["expected"]["rows"])
                self.assertEqual(total, check.Decimal("100"))

    def test_safe_cap_table_ownership_sums_to_one_hundred(self):
        for case in ALL_CASES:
            if case["task_id"] == "fin-gl-safe-note-series-a-conv":
                totals = case["expected"]["totals"]
                total = sum(check.Decimal(str(totals[key])) for key in ("safe_ownership_pct", "series_a_ownership_pct", "founders_pct"))
                self.assertEqual(total, check.Decimal("100"))


if __name__ == "__main__":
    unittest.main()
