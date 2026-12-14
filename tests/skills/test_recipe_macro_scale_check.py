"""Unit tests for the recipe-macro-scale renderer and checker.

Proves all ten dev recipes and eighteen held-out recipes round-trip through the
deterministic Decimal engine, that mixed fractions, unit aliases, duplicate
consolidation, scaling, rounding, macro percentages, and grocery sorting are exact,
and that realistic broken or wrong outputs fail the runtime and grade phases.
"""

import copy
import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "recipe-macro-scale"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("recipe_macro_scale_render", SCRIPTS / "render.py")
CHECK = _load("recipe_macro_scale_check", SCRIPTS / "check.py")

render = RENDER.render
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def _rows(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _brief(recipe_id, base, target, lines):
    return (
        f"RECIPE ID: {recipe_id}\n"
        f"BASE SERVINGS: {base}\n"
        f"TARGET SERVINGS: {target}\n"
        "INGREDIENTS:\n" + "\n".join(lines) + "\n"
    )


def _card(recipe_id, base, target, lines):
    return json.dumps(
        {
            "recipe_id": recipe_id,
            "base_servings": base,
            "target_servings": target,
            "ingredient_lines": lines,
        }
    )


def _card_for(case):
    recipe_id = base = target = None
    lines = []
    inside = False
    for raw in case["input"].splitlines():
        line = raw.strip()
        if line.startswith("RECIPE ID:"):
            recipe_id = line.split(":", 1)[1].strip()
        elif line.startswith("BASE SERVINGS:"):
            base = float(line.split(":", 1)[1].strip())
        elif line.startswith("TARGET SERVINGS:"):
            target = float(line.split(":", 1)[1].strip())
        elif line == "INGREDIENTS:":
            inside = True
        elif inside and line:
            lines.append(line)
    return _card(recipe_id, base, target, lines)


def _payload(text):
    return json.loads(text)


def _render_ok(card):
    rendered, fixes = render(card)
    assert rendered is not None, fixes
    return _payload(rendered)


DEV_CASES = _rows(DEV)
HELD_CASES = _rows(HELDOUT)
DEV_CASE = DEV_CASES[0]
HELD_CASE = HELD_CASES[0]


class RoundTripTests(unittest.TestCase):
    def test_all_dev_and_heldout_cases_round_trip(self):
        rows = DEV_CASES + HELD_CASES
        self.assertEqual(len(rows), 28)
        for case in rows:
            with self.subTest(case=case["id"]):
                rendered, fixes = render(_card_for(case))
                self.assertEqual(fixes, [])
                self.assertEqual(_payload(rendered), case["expected"])
                self.assertEqual(check_runtime(case["input"], rendered), [])
                self.assertEqual(check_grade(case, rendered), [])

    def test_heldout_outputs_are_distinct(self):
        outputs = {render(_card_for(case))[0] for case in HELD_CASES}
        self.assertEqual(len(outputs), 18)

    def test_splits_share_no_id_or_input(self):
        self.assertFalse({c["id"] for c in DEV_CASES} & {c["id"] for c in HELD_CASES})
        self.assertFalse({c["input"] for c in DEV_CASES} & {c["input"] for c in HELD_CASES})


class RenderScaleTests(unittest.TestCase):
    def test_doubling_hand_computed(self):
        card = _card(
            "double-oats",
            2,
            4,
            [
                "Oats | 1 1/2 | cup | 300 | 10 | 54 | 6",
                "Milk | 1 | cup | 120 | 8 | 12 | 5",
            ],
        )
        payload = _render_ok(card)
        self.assertEqual(payload["scale_factor"], 2)
        self.assertEqual(payload["ingredients"][0]["quantity"], 3)
        self.assertEqual(payload["ingredients"][0]["calories"], 900)
        self.assertEqual(payload["ingredients"][1]["quantity"], 2)
        self.assertEqual(payload["total_calories"], 1140)
        self.assertEqual(payload["total_protein_g"], 46)
        self.assertEqual(payload["total_carbs_g"], 186)
        self.assertEqual(payload["total_fat_g"], 28)
        self.assertEqual(payload["per_serving_calories"], 285)
        self.assertEqual(payload["per_serving_protein_g"], 11.5)
        self.assertEqual(payload["per_serving_carbs_g"], 46.5)
        self.assertEqual(payload["per_serving_fat_g"], 7)
        self.assertEqual(payload["macro_pct"], {"protein_pct": 16.14, "carbs_pct": 65.26, "fat_pct": 22.11})

    def test_scaling_down_rounds_half_up(self):
        card = _card("third-lentils", 6, 2, ["Lentils | 2 | cup | 676 | 50 | 115 | 2"])
        payload = _render_ok(card)
        self.assertEqual(payload["scale_factor"], 0.333333)
        self.assertEqual(payload["ingredients"][0]["quantity"], 0.67)
        self.assertEqual(payload["ingredients"][0]["calories"], 450.67)
        self.assertEqual(payload["total_calories"], 450.67)
        self.assertEqual(payload["per_serving_calories"], 225.34)

    def test_mixed_fractions(self):
        card = _card(
            "fractions",
            1,
            1,
            [
                "Flour | 1 1/2 | cup | 100 | 1 | 1 | 1",
                "Sugar | 3/4 | cup | 100 | 1 | 1 | 1",
                "Butter | 1/3 | cup | 100 | 1 | 1 | 1",
                "Salt | .5 | tsp | 100 | 1 | 1 | 1",
            ],
        )
        payload = _render_ok(card)
        quantities = [row["quantity"] for row in payload["ingredients"]]
        self.assertEqual(quantities, [1.5, 0.75, 0.33, 0.5])

    def test_unit_aliases_normalize(self):
        card = _card(
            "aliases",
            1,
            1,
            [
                "A | 1 | tablespoons | 100 | 1 | 1 | 1",
                "B | 1 | teaspoons | 100 | 1 | 1 | 1",
                "C | 1 | cups | 100 | 1 | 1 | 1",
                "D | 1 | grams | 100 | 1 | 1 | 1",
                "E | 1 | kilograms | 100 | 1 | 1 | 1",
                "F | 1 | ounces | 100 | 1 | 1 | 1",
                "G | 1 | lbs | 100 | 1 | 1 | 1",
                "H | 1 | milliliters | 100 | 1 | 1 | 1",
                "I | 1 | liters | 100 | 1 | 1 | 1",
                "J | 1 | clove | 100 | 1 | 1 | 1",
            ],
        )
        payload = _render_ok(card)
        self.assertEqual(
            [row["unit"] for row in payload["ingredients"]],
            ["tbsp", "tsp", "cup", "g", "kg", "oz", "lb", "ml", "l", "each"],
        )

    def test_duplicate_names_merge_only_on_matching_canonical_unit(self):
        card = _card(
            "dupes",
            1,
            1,
            [
                "Butter | 2 | tbsp | 100 | 0 | 0 | 11",
                "butter | 1 | tablespoon | 100 | 0 | 0 | 11",
                "Butter | 4 | tsp | 100 | 0 | 0 | 11",
                "Butter | 1 | tbsp | 100 | 0 | 0 | 11",
            ],
        )
        payload = _render_ok(card)
        butter = [row for row in payload["ingredients"] if row["name"].casefold() == "butter"]
        self.assertEqual(len(butter), 2)
        self.assertEqual(butter[0]["unit"], "tbsp")
        self.assertEqual(butter[0]["quantity"], 4)
        self.assertEqual(butter[0]["calories"], 400)
        self.assertEqual(butter[1]["unit"], "tsp")
        self.assertEqual(butter[1]["quantity"], 4)

    def test_duplicate_different_units_stay_separate(self):
        card = _card(
            "mixed-units",
            1,
            1,
            [
                "Chicken | 1 | lb | 100 | 10 | 0 | 2",
                "Chicken | 8 | oz | 100 | 10 | 0 | 2",
            ],
        )
        payload = _render_ok(card)
        self.assertEqual(len(payload["ingredients"]), 2)

    def test_grocery_list_is_alphabetical_and_consolidated(self):
        card = _card(
            "sort-me",
            1,
            2,
            [
                "Zucchini | 1 | each | 30 | 2 | 6 | 0.5",
                "apple | 2 | each | 90 | 0.5 | 24 | 0.3",
                "Banana | 1 | each | 100 | 1 | 26 | 0.4",
                "Zucchini | 1 | each | 30 | 2 | 6 | 0.5",
            ],
        )
        payload = _render_ok(card)
        self.assertEqual(
            [row["name"] for row in payload["grocery_list"]],
            ["apple", "Banana", "Zucchini"],
        )
        self.assertEqual(payload["grocery_list"][-1]["quantity"], 4)

    def test_identity_servings_leave_quantities_unchanged(self):
        card = _card("same", 4, 4, ["Rice | 2 | cup | 200 | 4 | 40 | 1"])
        payload = _render_ok(card)
        self.assertEqual(payload["scale_factor"], 1)
        self.assertEqual(payload["ingredients"][0]["quantity"], 2)
        self.assertEqual(payload["total_calories"], 400)

    def test_fractional_target_servings(self):
        card = _card("half-batch", 4, 2.5, ["Rice | 4 | cup | 200 | 4 | 40 | 1"])
        payload = _render_ok(card)
        self.assertEqual(payload["scale_factor"], 0.625)
        self.assertEqual(payload["ingredients"][0]["quantity"], 2.5)
        self.assertEqual(payload["total_calories"], 500)
        self.assertEqual(payload["per_serving_calories"], 200)

    def test_macro_pct_uses_four_four_nine(self):
        card = _card("macro-fuel", 1, 1, ["Fuel | 1 | each | 100 | 10 | 10 | 4"])
        payload = _render_ok(card)
        self.assertEqual(
            payload["macro_pct"],
            {"protein_pct": 40, "carbs_pct": 40, "fat_pct": 36},
        )

    def test_scale_factor_rounds_to_six_places(self):
        card = _card("one-sixth", 6, 1, ["Rice | 1 | cup | 200 | 4 | 40 | 1"])
        payload = _render_ok(card)
        self.assertEqual(payload["scale_factor"], 0.166667)

    def test_per_serving_half_up(self):
        card = _card("half-cent", 8, 8, ["Unit | 1 | each | 1 | 0 | 0 | 0"])
        payload = _render_ok(card)
        self.assertEqual(payload["total_calories"], 1)
        self.assertEqual(payload["per_serving_calories"], 0.13)

    def test_integral_numbers_stay_integers(self):
        payload = _render_ok(_card("ints", 2, 4, ["Rice | 1 | cup | 200 | 4 | 40 | 1"]))
        self.assertIsInstance(payload["base_servings"], int)
        self.assertIsInstance(payload["target_servings"], int)
        self.assertIsInstance(payload["scale_factor"], int)
        self.assertIsInstance(payload["ingredients"][0]["quantity"], int)
        self.assertIsInstance(payload["total_calories"], int)


class RenderRejectTests(unittest.TestCase):
    def assertRejected(self, raw, needle):
        rendered, fixes = render(raw)
        self.assertIsNone(rendered)
        self.assertTrue(any(needle in fix for fix in fixes), fixes)

    def test_empty_input(self):
        self.assertRejected("", "empty")

    def test_empty_object(self):
        self.assertRejected("{}", "missing")

    def test_malformed_json(self):
        self.assertRejected("<<<bad>>>", "valid JSON")

    def test_code_fences(self):
        self.assertRejected("```json\n" + _card("x", 1, 1, ["A | 1 | g | 1 | 0 | 0 | 0"]) + "\n```", "fences")

    def test_list_output(self):
        self.assertRejected("[1, 2]", "JSON object")

    def test_unknown_key(self):
        card = json.loads(_card("x", 1, 1, ["A | 1 | g | 1 | 0 | 0 | 0"]))
        card["scale_factor"] = 2
        self.assertRejected(json.dumps(card), "unexpected")

    def test_missing_key(self):
        card = json.loads(_card("x", 1, 1, ["A | 1 | g | 1 | 0 | 0 | 0"]))
        card.pop("target_servings")
        self.assertRejected(json.dumps(card), "missing")

    def test_empty_recipe_id(self):
        self.assertRejected(_card("   ", 1, 1, ["A | 1 | g | 1 | 0 | 0 | 0"]), "recipe_id")

    def test_string_servings(self):
        self.assertRejected(_card("x", "2", 1, ["A | 1 | g | 1 | 0 | 0 | 0"]), "JSON number")

    def test_zero_base_servings(self):
        self.assertRejected(_card("x", 0, 1, ["A | 1 | g | 1 | 0 | 0 | 0"]), "base_servings")

    def test_negative_target_servings(self):
        self.assertRejected(_card("x", 1, -2, ["A | 1 | g | 1 | 0 | 0 | 0"]), "target_servings")

    def test_empty_ingredient_lines(self):
        self.assertRejected(_card("x", 1, 1, []), "ingredient_lines")

    def test_ingredient_lines_not_strings(self):
        self.assertRejected(_card("x", 1, 1, [1]), "JSON string")

    def test_blank_ingredient_line(self):
        self.assertRejected(_card("x", 1, 1, ["", "A | 1 | g | 1 | 0 | 0 | 0"]), "empty")

    def test_wrong_field_count(self):
        self.assertRejected(_card("x", 1, 1, ["A | 1 | g | 1 | 0 | 0"]), "seven")

    def test_empty_name(self):
        self.assertRejected(_card("x", 1, 1, [" | 1 | g | 1 | 0 | 0 | 0"]), "empty name")

    def test_unknown_unit(self):
        self.assertRejected(_card("x", 1, 1, ["A | 1 | handful | 1 | 0 | 0 | 0"]), "unsupported unit")

    def test_bad_quantity(self):
        self.assertRejected(_card("x", 1, 1, ["A | one | g | 1 | 0 | 0 | 0"]), "invalid quantity")

    def test_zero_quantity(self):
        self.assertRejected(_card("x", 1, 1, ["A | 0 | g | 1 | 0 | 0 | 0"]), "greater than zero")

    def test_negative_macro(self):
        self.assertRejected(_card("x", 1, 1, ["A | 1 | g | 1 | -2 | 0 | 0"]), "negative")

    def test_bad_macro(self):
        self.assertRejected(_card("x", 1, 1, ["A | 1 | g | 1 | many | 0 | 0"]), "invalid or negative")

    def test_zero_total_calories(self):
        self.assertRejected(_card("x", 1, 1, ["A | 1 | g | 0 | 0 | 0 | 0"]), "total_calories")


class RuntimeTests(unittest.TestCase):
    def test_valid_artifact_passes(self):
        rendered, _ = render(_card_for(DEV_CASE))
        self.assertEqual(check_runtime(DEV_CASE["input"], rendered), [])

    def test_heldout_artifact_passes(self):
        rendered, _ = render(_card_for(HELD_CASE))
        self.assertEqual(check_runtime(HELD_CASE["input"], rendered), [])

    def test_trailing_newline_passes(self):
        rendered, _ = render(_card_for(DEV_CASE))
        self.assertEqual(check_runtime(DEV_CASE["input"], rendered + "\n"), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(DEV_CASE["input"], ""))

    def test_fenced_output_fails(self):
        rendered, _ = render(_card_for(DEV_CASE))
        self.assertTrue(check_runtime(DEV_CASE["input"], "```\n" + rendered + "\n```"))

    def test_prose_wrapped_output_fails(self):
        rendered, _ = render(_card_for(DEV_CASE))
        self.assertTrue(check_runtime(DEV_CASE["input"], "Here is the result " + rendered))

    def test_list_output_fails(self):
        self.assertTrue(check_runtime(DEV_CASE["input"], "[]"))

    def test_missing_field_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken.pop("grocery_list")
        self.assertTrue(any("missing" in item for item in check_runtime(DEV_CASE["input"], json.dumps(broken))))

    def test_extra_field_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["notes"] = "extra"
        self.assertTrue(any("unexpected" in item for item in check_runtime(DEV_CASE["input"], json.dumps(broken))))

    def test_wrong_recipe_id_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["recipe_id"] = "other-recipe"
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("recipe_id" in item for item in errors))

    def test_wrong_servings_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["base_servings"] = broken["base_servings"] + 1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("servings" in item for item in errors))

    def test_wrong_scale_factor_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["scale_factor"] = broken["scale_factor"] + 0.001
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("scale_factor" in item for item in errors))

    def test_negative_ingredient_quantity_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["ingredients"][0]["quantity"] = -1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("quantities" in item for item in errors))

    def test_three_decimal_quantity_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["ingredients"][0]["quantity"] = 1.234
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("two decimal" in item for item in errors))

    def test_unknown_unit_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["ingredients"][0]["unit"] = "handful"
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("unit" in item for item in errors))

    def test_duplicate_ingredient_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        duplicate = copy.deepcopy(broken["ingredients"][0])
        broken["ingredients"].append(duplicate)
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("Duplicate" in item for item in errors))

    def test_wrong_total_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["total_calories"] = broken["total_calories"] + 1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("Totals" in item for item in errors))

    def test_negative_total_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["total_protein_g"] = -1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("Totals" in item for item in errors))

    def test_zero_total_calories_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        for row in broken["ingredients"]:
            row["calories"] = 0
        broken["total_calories"] = 0
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("greater than zero" in item for item in errors))

    def test_wrong_per_serving_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["per_serving_calories"] = broken["per_serving_calories"] + 0.01
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("Per-serving" in item for item in errors))

    def test_wrong_macro_pct_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["macro_pct"]["fat_pct"] = broken["macro_pct"]["fat_pct"] + 0.01
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("macro_pct" in item for item in errors))

    def test_missing_macro_pct_key_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["macro_pct"].pop("carbs_pct")
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("macro_pct" in item for item in errors))

    def test_grocery_list_out_of_order_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["grocery_list"].reverse()
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("grocery_list" in item for item in errors))

    def test_grocery_list_wrong_quantity_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["grocery_list"][0]["quantity"] = broken["grocery_list"][0]["quantity"] + 1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("grocery_list" in item for item in errors))

    def test_empty_grocery_list_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["grocery_list"] = []
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("grocery_list" in item for item in errors))

    def test_cross_case_answer_fails_identity(self):
        errors = check_runtime(HELD_CASE["input"], json.dumps(DEV_CASE["expected"]))
        self.assertTrue(errors)

    def test_fixed_probe_diagnostics_are_case_independent(self):
        other = HELD_CASES[1]
        for probe in ("", "{}", "P90_BOGUS_PROBE"):
            with self.subTest(probe=probe):
                self.assertEqual(
                    check_runtime(DEV_CASE["input"], probe),
                    check_runtime(other["input"], probe),
                )

    def test_runtime_diagnostics_do_not_name_expected_values(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken["total_calories"] = broken["total_calories"] + 1
        errors = " ".join(check_runtime(DEV_CASE["input"], json.dumps(broken)))
        self.assertNotIn(DEV_CASE["expected"]["recipe_id"], errors)
        for row in DEV_CASE["expected"]["ingredients"]:
            if len(row["name"]) >= 4:
                self.assertNotIn(row["name"].casefold(), errors.casefold())


class GradeTests(unittest.TestCase):
    def test_exact_answer_passes(self):
        rendered, _ = render(_card_for(DEV_CASE))
        self.assertEqual(check_grade(DEV_CASE, rendered), [])

    def test_heldout_answer_passes(self):
        rendered, _ = render(_card_for(HELD_CASE))
        self.assertEqual(check_grade(HELD_CASE, rendered), [])

    def test_every_top_level_field_is_compared(self):
        rendered, _ = render(_card_for(DEV_CASE))
        for key in DEV_CASE["expected"]:
            with self.subTest(field=key):
                broken = copy.deepcopy(DEV_CASE["expected"])
                value = broken[key]
                if isinstance(value, str):
                    broken[key] = value + "x"
                elif isinstance(value, bool):
                    broken[key] = not value
                elif isinstance(value, (int, float)):
                    broken[key] = value + 1
                elif isinstance(value, list):
                    broken[key] = value + value[:1]
                elif isinstance(value, dict):
                    broken[key] = dict(value, extra_field=1)
                self.assertTrue(check_grade(DEV_CASE, json.dumps(broken)))

    def test_every_ingredient_field_is_compared(self):
        rendered, _ = render(_card_for(DEV_CASE))
        for key in DEV_CASE["expected"]["ingredients"][0]:
            with self.subTest(field=key):
                broken = copy.deepcopy(DEV_CASE["expected"])
                value = broken["ingredients"][0][key]
                if isinstance(value, str):
                    broken["ingredients"][0][key] = value + "x"
                else:
                    broken["ingredients"][0][key] = value + 1
                self.assertTrue(check_grade(DEV_CASE, json.dumps(broken)))

    def test_every_macro_pct_field_is_compared(self):
        rendered, _ = render(_card_for(DEV_CASE))
        for key in DEV_CASE["expected"]["macro_pct"]:
            with self.subTest(field=key):
                broken = copy.deepcopy(DEV_CASE["expected"])
                broken["macro_pct"][key] = broken["macro_pct"][key] + 0.01
                self.assertTrue(check_grade(DEV_CASE, json.dumps(broken)))

    def test_every_grocery_field_is_compared(self):
        rendered, _ = render(_card_for(DEV_CASE))
        for key in DEV_CASE["expected"]["grocery_list"][0]:
            with self.subTest(field=key):
                broken = copy.deepcopy(DEV_CASE["expected"])
                value = broken["grocery_list"][0][key]
                if isinstance(value, str):
                    broken["grocery_list"][0][key] = value + "x"
                else:
                    broken["grocery_list"][0][key] = value + 1
                self.assertTrue(check_grade(DEV_CASE, json.dumps(broken)))

    def test_cross_case_answer_fails(self):
        self.assertTrue(check_grade(DEV_CASE, json.dumps(HELD_CASE["expected"])))

    def test_missing_field_fails(self):
        broken = copy.deepcopy(DEV_CASE["expected"])
        broken.pop("per_serving_fat_g")
        self.assertTrue(check_grade(DEV_CASE, json.dumps(broken)))

    def test_malformed_output_fails(self):
        self.assertTrue(check_grade(DEV_CASE, "<html>recipe</html>"))

    def test_integer_float_equivalence_passes(self):
        rendered, _ = render(_card_for(DEV_CASE))
        payload = _payload(rendered)
        for key in ("base_servings", "target_servings"):
            if isinstance(payload[key], int):
                payload[key] = float(payload[key])
        self.assertEqual(check_grade(DEV_CASE, json.dumps(payload)), [])

    def test_missing_expected_fails(self):
        case = dict(DEV_CASE)
        case.pop("expected")
        self.assertTrue(check_grade(case, json.dumps(DEV_CASE["expected"])))


class HonestyShapeTests(unittest.TestCase):
    def test_two_probe_cards_render_differently(self):
        spec = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        outputs = []
        for probe in spec["honesty_probe_inputs"]:
            rendered, fixes = render(json.dumps(probe))
            self.assertEqual(fixes, [])
            outputs.append(rendered)
        self.assertNotEqual(outputs[0], outputs[1])

    def test_renderer_rejects_audit_negative_probes(self):
        for probe in ("", f"<<<P90_MALFORMED_{'ab' * 8}>>>", "{}"):
            with self.subTest(probe=probe):
                rendered, fixes = render(probe)
                self.assertIsNone(rendered)
                self.assertTrue(fixes)

    def test_all_fixes_are_rule_lines(self):
        for raw in ("", "{}", "<<<bad>>>", _card("x", 1, 1, ["A | 1 | handful | 1 | 0 | 0 | 0"])):
            rendered, fixes = render(raw)
            self.assertIsNone(rendered)
            for line in fixes:
                self.assertTrue(line.startswith("FIX: "), line)


if __name__ == "__main__":
    unittest.main()
