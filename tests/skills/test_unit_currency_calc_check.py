import importlib.util
import json
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "unit-currency-calc" / "scripts"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_mod = _load("unit_currency_calc_check", _SKILL / "check.py")
render_mod = _load("unit_currency_calc_render", _SKILL / "render.py")
check_runtime = check_mod.check_runtime
check_grade = check_mod.check_grade

MILES_INPUT = "Convert 12.5 mi to km. Round to 2 decimals."
MILES_CASE = {
    "input": MILES_INPUT,
    "expected": {
        "value": 20.12,
        "unit": "km",
        "steps": [{"op": "12.5 mi to km", "value": 20.12, "unit": "km"}],
    },
}
MILES_OK = json.dumps(
    {
        "value": 20.12,
        "unit": "km",
        "steps": [{"op": "12.5 mi to km", "value": 20.12, "unit": "km"}],
    }
)

FX_INPUT = {
    "expr": "Convert 250 USD to EUR using the supplied rate. Round to 2 decimals.",
    "round": "2dp",
    "currency": {"code": "EUR", "rate": 0.92},
}
FX_CASE = {
    "input": FX_INPUT,
    "expected": {
        "value": 230,
        "unit": "EUR",
        "steps": [{"op": "currency at supplied rate 0.92", "value": 230, "unit": "EUR"}],
    },
}
FX_OK = json.dumps(
    {
        "value": 230,
        "unit": "EUR",
        "steps": [
            {"op": "currency at supplied rate 0.92", "value": 230, "unit": "EUR"}
        ],
    }
)

INT_INPUT = "What is 18% of 249? Round to the nearest whole number."
INT_CASE = {
    "input": INT_INPUT,
    "expected": {
        "value": 45,
        "unit": None,
        "steps": [{"op": "18% of 249", "value": 45, "unit": None}],
    },
}


class TestUnitCurrencyCalcCheck(unittest.TestCase):
    def test_valid_conversion_passes(self):
        self.assertEqual(check_runtime(MILES_INPUT, MILES_OK), [])
        self.assertEqual(check_grade(MILES_CASE, MILES_OK), [])

    def test_valid_supplied_fx_passes(self):
        self.assertEqual(check_runtime(FX_INPUT, FX_OK), [])
        self.assertEqual(check_grade(FX_CASE, FX_OK), [])

    def test_wrong_factor_fails_grade(self):
        # 12.5 mi is 20.1168 km; using the reverse factor gives a wrong but well-formed value.
        out = json.dumps(
            {
                "value": 7.77,
                "unit": "km",
                "steps": [{"op": "12.5 mi to km", "value": 7.77, "unit": "km"}],
            }
        )
        self.assertEqual(check_runtime(MILES_INPUT, out), [])
        self.assertTrue(check_grade(MILES_CASE, out))

    def test_ignored_rounding_fails_runtime(self):
        out = json.dumps(
            {
                "value": 20.1168,
                "unit": "km",
                "steps": [{"op": "12.5 mi to km", "value": 20.1168, "unit": "km"}],
            }
        )
        problems = check_runtime(MILES_INPUT, out)
        self.assertTrue(any("decimal places" in line for line in problems))

    def test_missing_unit_fails_grade(self):
        out = json.dumps(
            {
                "value": 20.12,
                "unit": None,
                "steps": [{"op": "12.5 mi to km", "value": 20.12, "unit": None}],
            }
        )
        self.assertEqual(check_runtime(MILES_INPUT, out), [])
        self.assertTrue(check_grade(MILES_CASE, out))

    def test_invented_fx_rate_fails_grade(self):
        out = json.dumps(
            {
                "value": 227.5,
                "unit": "EUR",
                "steps": [
                    {
                        "op": "currency at supplied rate 0.91",
                        "value": 227.5,
                        "unit": "EUR",
                    }
                ],
            }
        )
        self.assertEqual(check_runtime(FX_INPUT, out), [])
        self.assertTrue(check_grade(FX_CASE, out))

    def test_int_rounding_violation_fails_runtime(self):
        out = json.dumps(
            {
                "value": 44.82,
                "unit": None,
                "steps": [{"op": "18% of 249", "value": 44.82, "unit": None}],
            }
        )
        self.assertEqual(
            check_grade(INT_CASE, out),
            [
                'FIX: Round the final value to a whole number; "value" still has decimals.'
            ],
        )

    def test_wrong_unit_word_fails_runtime(self):
        out = json.dumps(
            {
                "value": 20.12,
                "unit": "kilometers",
                "steps": [
                    {"op": "12.5 mi to km", "value": 20.12, "unit": "kilometers"}
                ],
            }
        )
        self.assertTrue(check_runtime(MILES_INPUT, out))

    def test_extra_key_fails_runtime(self):
        out = json.dumps(
            {
                "value": 20.12,
                "unit": "km",
                "note": "converted",
                "steps": [{"op": "12.5 mi to km", "value": 20.12, "unit": "km"}],
            }
        )
        self.assertTrue(check_runtime(MILES_INPUT, out))

    def test_last_step_mismatch_fails_runtime(self):
        out = json.dumps(
            {
                "value": 20.12,
                "unit": "km",
                "steps": [{"op": "12.5 mi to km", "value": 20.2, "unit": "km"}],
            }
        )
        self.assertTrue(check_runtime(MILES_INPUT, out))

    def test_multi_action_needs_two_steps(self):
        case = {
            "input": "Convert 12.5 mi to km, then add 7% tax. Round to 2 decimals.",
            "expected": {
                "value": 21.52,
                "unit": "km",
                "steps": [
                    {"op": "12.5 mi to km", "value": 20.12, "unit": "km"},
                    {"op": "+7% change", "value": 21.52, "unit": "km"},
                ],
            },
        }
        out = json.dumps(
            {
                "value": 21.52,
                "unit": "km",
                "steps": [{"op": "12.5 mi to km", "value": 21.52, "unit": "km"}],
            }
        )
        self.assertTrue(check_runtime(case["input"], out))

    def test_fenced_or_empty_output_fails(self):
        self.assertTrue(check_grade(MILES_CASE, ""))
        self.assertTrue(check_grade(MILES_CASE, "```json\n" + MILES_OK + "\n```"))


class TestUnitCurrencyCalcEngine(unittest.TestCase):
    def _run(self, card):
        rule = render_mod._rounding_rule(card.get("round"))
        result, problem = render_mod._evaluate(card, rule)
        self.assertIsNone(problem)
        return result

    def test_chained_conversion_is_consistent(self):
        result = self._run(
            {
                "round": "2dp",
                "ops": [
                    {"op": "convert", "value": 12.5, "from": "mi", "to": "km"},
                    {"op": "percent_change", "pct": 7},
                ],
            }
        )
        self.assertAlmostEqual(result["value"], 21.52, places=6)
        self.assertEqual(result["unit"], "km")
        self.assertEqual(len(result["steps"]), 2)
        self.assertAlmostEqual(result["steps"][-1]["value"], result["value"], places=6)

    def test_decimal_and_binary_prefixes_stay_distinct(self):
        result = self._run(
            {
                "round": "2dp",
                "ops": [{"op": "convert", "value": 8, "from": "GB", "to": "GiB"}],
            }
        )
        self.assertAlmostEqual(result["value"], 7.45, places=6)
        self.assertEqual(result["unit"], "GiB")

    def test_unknown_unit_is_rejected(self):
        rule = render_mod._rounding_rule("2dp")
        _result, problem = render_mod._evaluate(
            {
                "round": "2dp",
                "ops": [{"op": "convert", "value": 3, "from": "smoot", "to": "km"}],
            },
            rule,
        )
        self.assertIsNotNone(problem)


if __name__ == "__main__":
    unittest.main()
