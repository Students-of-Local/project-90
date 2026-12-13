import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "unit-dim-convert" / "scripts"
)


def _load(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("unit_dim_render", "render.py")
CHECK = _load("unit_dim_check", "check.py")

render_card = RENDER.render_card
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade

CARD = {"value": 3000, "from_unit": "psi", "to_unit": "bar", "precision": 1}
CASE = {
    "id": "t",
    "input": "Work order: hydrostatic test to 3,000 psi, log the result in bar to 1 decimal place.",
    "expected": {
        "value": 3000,
        "from_unit": "psi",
        "to_unit": "bar",
        "converted_value": 206.842718795,
        "formatted": "206.8",
    },
}
EXPECTED_OUTPUT = json.dumps(CASE["expected"])


def _render(card):
    return render_card(json.dumps(card))


class TablesAgreeTests(unittest.TestCase):
    def test_unit_tables_identical(self):
        self.assertEqual(RENDER.UNITS, CHECK.UNITS)

    def test_fraction_math_matches(self):
        value = RENDER.convert(RENDER.F(55), "mph", "km_h")
        self.assertEqual(value, CHECK.convert(CHECK.F(55), "mph", "km_h"))


class RenderTests(unittest.TestCase):
    def test_exact_nist_conversion(self):
        rendered, fixes = _render(CARD)
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertEqual(
            list(payload),
            ["value", "from_unit", "to_unit", "converted_value", "formatted"],
        )
        self.assertAlmostEqual(payload["converted_value"], 206.842718795, delta=1e-6)
        self.assertEqual(payload["formatted"], "206.8")

    def test_temperature_is_affine(self):
        payload = json.loads(
            _render({"value": 134.0, "from_unit": "c", "to_unit": "f", "precision": 1})[
                0
            ]
        )
        self.assertEqual(payload["formatted"], "273.2")

    def test_fuel_economy_is_inverse(self):
        payload = json.loads(
            _render(
                {
                    "value": 8.4,
                    "from_unit": "l_per_100km",
                    "to_unit": "mpgus",
                    "precision": 1,
                }
            )[0]
        )
        self.assertEqual(payload["formatted"], "28.0")

    def test_alias_token_is_accepted(self):
        payload = json.loads(
            _render(
                {"value": 2.35, "from_unit": "$/lb", "to_unit": "$/kg", "precision": 2}
            )[0]
        )
        self.assertEqual(payload["from_unit"], "usd_per_lb")
        self.assertEqual(payload["to_unit"], "usd_per_kg")
        self.assertEqual(payload["formatted"], "5.18")

    def test_incompatible_dimensions_rejected(self):
        rendered, fixes = _render(
            {"value": 5, "from_unit": "kg", "to_unit": "psi", "precision": 2}
        )
        self.assertIsNone(rendered)
        self.assertTrue(any("dimensions must match" in f for f in fixes))

    def test_unknown_unit_rejected(self):
        rendered, fixes = _render(
            {"value": 5, "from_unit": "furlong", "to_unit": "m", "precision": 2}
        )
        self.assertIsNone(rendered)
        self.assertTrue(any("from_unit" in f for f in fixes))

    def test_extra_key_rejected(self):
        rendered, fixes = _render(dict(CARD, answer="206.8"))
        self.assertIsNone(rendered)
        self.assertTrue(any("unknown keys" in f for f in fixes))

    def test_quoted_number_rejected(self):
        rendered, fixes = _render(dict(CARD, value="3,000"))
        self.assertIsNone(rendered)
        self.assertTrue(any("JSON number" in f for f in fixes))

    def test_precision_out_of_range_rejected(self):
        rendered, fixes = _render(dict(CARD, precision=9))
        self.assertIsNone(rendered)
        self.assertTrue(fixes)

    def test_fences_rejected(self):
        rendered, fixes = render_card("```json\n" + json.dumps(CARD) + "\n```")
        self.assertIsNone(rendered)
        self.assertTrue(any("fences" in f for f in fixes))

    def test_empty_and_object_rejected(self):
        self.assertTrue(render_card("")[1])
        self.assertTrue(render_card("{}")[1])


class RuntimeTests(unittest.TestCase):
    def test_expected_output_passes(self):
        self.assertEqual(check_runtime(EXPECTED_OUTPUT), [])

    def test_wrong_converted_value_fails(self):
        broken = dict(CASE["expected"], converted_value=206.8)
        self.assertTrue(check_runtime(json.dumps(broken)))

    def test_wrong_formatted_rounding_fails(self):
        broken = dict(CASE["expected"], formatted="206")
        self.assertTrue(check_runtime(json.dumps(broken)))

    def test_incompatible_units_fail(self):
        broken = dict(CASE["expected"], to_unit="kj")
        self.assertTrue(check_runtime(json.dumps(broken)))

    def test_unknown_token_fails(self):
        broken = dict(CASE["expected"], from_unit="bar_gauge")
        self.assertTrue(check_runtime(json.dumps(broken)))

    def test_malformed_and_empty_fail(self):
        self.assertTrue(check_runtime(""))
        self.assertTrue(check_runtime("```json\n{}\n```"))
        self.assertTrue(check_runtime("psi to bar"))


class GradeTests(unittest.TestCase):
    def test_expected_passes(self):
        self.assertEqual(check_grade(CASE, EXPECTED_OUTPUT), [])

    def test_trailing_newline_passes(self):
        self.assertEqual(check_grade(CASE, EXPECTED_OUTPUT + "\n"), [])

    def test_wrong_value_fails(self):
        broken = dict(CASE["expected"], value=300)
        self.assertTrue(
            any(e.startswith("FAIL") for e in check_grade(CASE, json.dumps(broken)))
        )

    def test_missing_field_fails(self):
        broken = {k: v for k, v in CASE["expected"].items() if k != "formatted"}
        self.assertTrue(check_grade(CASE, json.dumps(broken)))

    def test_extra_field_fails(self):
        broken = dict(CASE["expected"], precision=1)
        self.assertTrue(check_grade(CASE, json.dumps(broken)))

    def test_malformed_output_fails(self):
        self.assertTrue(check_grade(CASE, "3,000 psi is 206.8 bar"))

    def test_cross_case_answer_fails(self):
        other = {
            "value": 1850,
            "from_unit": "lb",
            "to_unit": "kg",
            "converted_value": 839.1458845,
            "formatted": "839.1",
        }
        self.assertTrue(
            any(e.startswith("FAIL") for e in check_grade(CASE, json.dumps(other)))
        )

    def test_right_conversion_wrong_precision_fails(self):
        broken = dict(CASE["expected"], formatted="206.84")
        self.assertTrue(
            any(e.startswith("FAIL") for e in check_grade(CASE, json.dumps(broken)))
        )


if __name__ == "__main__":
    unittest.main()
