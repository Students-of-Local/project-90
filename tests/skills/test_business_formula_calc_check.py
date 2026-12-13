import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "business-formula-calc"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render_mod = _load(SKILL_DIR / "scripts" / "render.py", "business_formula_render")
check_mod = _load(SKILL_DIR / "scripts" / "check.py", "business_formula_check")

DEV_CASES = [
    json.loads(line)
    for line in (SKILL_DIR / "evals" / "dev.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
    if line.strip()
]
HELDOUT_CASES = [
    json.loads(line)
    for line in (SKILL_DIR / "evals" / "heldout.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
    if line.strip()
]
BY_ID = {case["id"]: case for case in DEV_CASES}

PRORATION = BY_ID["dev-proration-days"]
USER_FORMULA = BY_ID["dev-user-formula"]


def card_from_case(case):
    request = json.loads(case["input"])
    expected = case["expected"]
    return json.dumps(
        {
            "expression": expected["expression"],
            "bindings": request["inputs"],
            "round": request.get("round"),
            "unit": request.get("currency", request.get("unit")),
            "assumptions": expected["assumptions"],
        }
    )


def output_from_case(case):
    return render_mod.render(card_from_case(case))


def object_from_case(case):
    expected = case["expected"]
    return {
        "expression": expected["expression"],
        "value": expected["value"],
        "unit": expected["unit"],
        "steps": expected["steps"],
        "assumptions": expected["assumptions"],
    }


class TestBusinessFormulaCalc(unittest.TestCase):
    def test_every_dev_case_renders_and_passes_both_phases(self):
        for case in DEV_CASES:
            out = output_from_case(case)
            parsed = json.loads(out)
            self.assertEqual(parsed["value"], case["expected"]["value"], case["id"])
            self.assertEqual(
                check_mod.check_runtime(case["input"], out), [], case["id"]
            )
            self.assertEqual(check_mod.check_grade(case, out), [], case["id"])

    def test_expected_objects_pass_runtime_and_grade(self):
        for case in DEV_CASES:
            out = json.dumps(object_from_case(case))
            self.assertEqual(
                check_mod.check_runtime(case["input"], out), [], case["id"]
            )
            self.assertEqual(check_mod.check_grade(case, out), [], case["id"])

    def test_heldout_expected_objects_pass_runtime_and_grade(self):
        for case in HELDOUT_CASES:
            out = json.dumps(object_from_case(case))
            self.assertEqual(
                check_mod.check_runtime(case["input"], out), [], case["id"]
            )
            self.assertEqual(check_mod.check_grade(case, out), [], case["id"])

    def test_generator_reproduces_heldout_and_splits_are_disjoint(self):
        generator_path = (
            ROOT / "scripts" / "eval_generators" / "business-formula-calc.py"
        )
        spec = importlib.util.spec_from_file_location(
            "business_formula_generator", generator_path
        )
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)

        self.assertEqual(generator.generate_cases(), HELDOUT_CASES)
        self.assertEqual(len(HELDOUT_CASES), 20)
        dev_inputs = {case["input"].strip() for case in DEV_CASES}
        heldout_inputs = {case["input"].strip() for case in HELDOUT_CASES}
        self.assertEqual(dev_inputs & heldout_inputs, set())

    def test_wrong_value_fails(self):
        bad = object_from_case(PRORATION)
        bad["value"] = 1545.22
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], out))
        self.assertTrue(check_mod.check_grade(PRORATION, out))

    def test_unbound_variable_fails(self):
        bad = object_from_case(PRORATION)
        bad["expression"] = "annual * dayz / 365"
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], out))
        self.assertTrue(check_mod.check_grade(PRORATION, out))

    def test_forbidden_function_fails(self):
        bad = object_from_case(PRORATION)
        bad["expression"] = "OPEN(annual) * days / 365"
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], out))
        self.assertTrue(check_mod.check_grade(PRORATION, out))

    def test_user_formula_replaced_fails(self):
        bad = object_from_case(USER_FORMULA)
        bad["expression"] = "unit_price + freight / qty"
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(USER_FORMULA["input"], out))
        self.assertTrue(check_mod.check_grade(USER_FORMULA, out))

    def test_bare_number_expression_fails(self):
        bad = object_from_case(PRORATION)
        bad["expression"] = "1545.21"
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], out))
        self.assertTrue(check_mod.check_grade(PRORATION, out))

    def test_wrong_unit_fails(self):
        bad = object_from_case(PRORATION)
        bad["unit"] = "EUR"
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], out))
        self.assertTrue(check_mod.check_grade(PRORATION, out))

    def test_inconsistent_step_fails(self):
        bad = object_from_case(PRORATION)
        bad["steps"] = [{"label": "annual + days", "value": 12048}]
        out = json.dumps(bad)
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], out))
        self.assertTrue(check_mod.check_grade(PRORATION, out))

    def test_fence_and_extra_key_fail(self):
        good = json.dumps(object_from_case(PRORATION))
        fenced = "```json\n" + good + "\n```"
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], fenced))
        bad = object_from_case(PRORATION)
        bad["note"] = "extra"
        self.assertTrue(check_mod.check_runtime(PRORATION["input"], json.dumps(bad)))

    def test_date_difference_card_renders(self):
        card = json.dumps(
            {
                "expression": "annual * DAYS(end, start) / 365",
                "bindings": {
                    "annual": 18000,
                    "start": "2026-03-01",
                    "end": "2026-04-15",
                },
                "round": "2dp",
                "unit": "USD",
                "assumptions": ["A 365-day year."],
            }
        )
        parsed = json.loads(render_mod.render(card))
        self.assertEqual(parsed["value"], 2219.18)
        self.assertEqual(parsed["unit"], "USD")

    def test_rounding_follows_the_card(self):
        card = json.dumps(
            {
                "expression": "subtotal * tax_pct / 100",
                "bindings": {"subtotal": 2480, "tax_pct": 8.25},
                "round": "0dp",
                "unit": "USD",
                "assumptions": ["Tax applies to the full subtotal."],
            }
        )
        self.assertEqual(json.loads(render_mod.render(card))["value"], 205.0)

    def test_renderer_rejects_bad_cards(self):
        bad_cards = [
            "",
            "not json",
            json.dumps({"bindings": {"annual": 12000}}),
            json.dumps(
                {"expression": "annual * dayz / 365", "bindings": {"annual": 12000}}
            ),
            json.dumps({"expression": "annual + days", "bindings": {"annual": 12000}}),
            json.dumps(
                {"expression": "annual", "bindings": {"annual": "not a number"}}
            ),
            json.dumps(
                {"expression": "annual * days / 365", "bindings": {"annual": 12000}}
            ),
            json.dumps({"expression": "__import__('os').getcwd()", "bindings": {}}),
        ]
        for card in bad_cards:
            with self.assertRaises(render_mod.CalcError, msg=card):
                render_mod.render(card)


if __name__ == "__main__":
    unittest.main()
