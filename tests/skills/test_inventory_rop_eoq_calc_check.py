"""Unit tests for the inventory-rop-eoq-calc renderer and checker.

Proves every dev and held-out card round-trips through the deterministic engine,
that the EOQ, cost, safety-stock, reorder-point, and reorder-decision math is
exact, and that realistic broken or wrong outputs fail the runtime and grade.
"""

import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "inventory-rop-eoq-calc"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"
BASE_KEYS = (
    "sku",
    "annual_demand",
    "order_cost",
    "holding_cost_per_unit",
    "lead_time_days",
    "daily_demand_std",
    "service_level_pct",
    "on_hand",
    "on_order",
)
DERIVED_KEYS = (
    "eoq",
    "orders_per_year",
    "annual_ordering_cost",
    "annual_holding_cost",
    "daily_demand",
    "z_score",
    "safety_stock",
    "reorder_point",
    "inventory_position",
    "needs_reorder",
    "recommended_order_qty",
)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("inventory_rop_eoq_render", SCRIPTS / "render.py")
CHECK = _load("inventory_rop_eoq_check", SCRIPTS / "check.py")

render = RENDER.render
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def _rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _card(**overrides):
    base = {
        "sku": "SKU-9001",
        "annual_demand": 10000,
        "order_cost": 50,
        "holding_cost_per_unit": 2,
        "lead_time_days": 9,
        "daily_demand_std": 5,
        "service_level_pct": 95,
        "on_hand": 200,
        "on_order": 50,
    }
    base.update(overrides)
    return json.dumps(base)


def _card_from_expected(expected):
    return json.dumps({key: expected[key] for key in BASE_KEYS})


DEV_CASE = _rows(DEV)[3]
HELD_CASE = _rows(HELDOUT)[0]
DEV_OUTPUT = json.dumps(DEV_CASE["expected"])


class RoundTripTests(unittest.TestCase):
    def test_all_dev_and_heldout_cases_round_trip(self):
        rows = _rows(DEV) + _rows(HELDOUT)
        self.assertEqual(len(rows), 28)
        for case in rows:
            rendered, fixes = render(_card_from_expected(case["expected"]))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])
            self.assertEqual(check_runtime(case["input"], rendered), [], case["id"])
            self.assertEqual(check_grade(case, rendered), [], case["id"])

    def test_heldout_outputs_are_distinct(self):
        rendered = {render(_card_from_expected(c["expected"]))[0] for c in _rows(HELDOUT)}
        self.assertEqual(len(rendered), 18)


class RenderMathTests(unittest.TestCase):
    def test_hand_computed_plan(self):
        rendered, fixes = render(_card())
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertEqual(payload["eoq"], 707)
        self.assertEqual(payload["orders_per_year"], 14.14)
        self.assertEqual(payload["annual_ordering_cost"], 707.21)
        self.assertEqual(payload["annual_holding_cost"], 707)
        self.assertEqual(payload["daily_demand"], 27.3973)
        self.assertEqual(payload["z_score"], 1.6449)
        self.assertEqual(payload["safety_stock"], 25)
        self.assertEqual(payload["reorder_point"], 272)
        self.assertEqual(payload["inventory_position"], 250)
        self.assertIs(payload["needs_reorder"], True)
        self.assertEqual(payload["recommended_order_qty"], 707)

    def test_rounding_of_order_count_and_costs(self):
        rendered, _ = render(
            _card(annual_demand=1000, order_cost=10, holding_cost_per_unit=1, lead_time_days=4, daily_demand_std=0, on_hand=0, on_order=0)
        )
        payload = json.loads(rendered)
        self.assertEqual(payload["eoq"], 141)
        self.assertEqual(payload["orders_per_year"], 7.09)
        self.assertEqual(payload["annual_ordering_cost"], 70.92)
        self.assertEqual(payload["annual_holding_cost"], 70.5)
        self.assertEqual(payload["daily_demand"], 2.7397)

    def test_safety_stock_rounds_up(self):
        rendered, _ = render(_card(daily_demand_std=2, lead_time_days=2))
        self.assertEqual(json.loads(rendered)["safety_stock"], 5)

    def test_zero_std_gives_zero_safety_stock(self):
        rendered, _ = render(_card(daily_demand_std=0, lead_time_days=30))
        payload = json.loads(rendered)
        self.assertEqual(payload["safety_stock"], 0)
        self.assertEqual(payload["z_score"], 1.6449)

    def test_every_service_level_uses_its_pinned_z(self):
        for pct, z in ((90, 1.2816), (95, 1.6449), (97.5, 1.96), (98, 2.0537), (99, 2.3263)):
            rendered, fixes = render(_card(service_level_pct=pct))
            self.assertEqual(fixes, [], pct)
            self.assertEqual(json.loads(rendered)["z_score"], z, pct)

    def test_eoq_never_below_one(self):
        rendered, fixes = render(_card(annual_demand=1, order_cost=1, holding_cost_per_unit=100, lead_time_days=1, daily_demand_std=0, on_hand=0, on_order=0))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertEqual(payload["eoq"], 1)
        self.assertEqual(payload["recommended_order_qty"], 1)

    def test_reorder_boundary_is_inclusive(self):
        rendered, _ = render(_card())
        payload = json.loads(rendered)
        rop = payload["reorder_point"]
        on_hand = rop - payload["on_order"]
        rendered, _ = render(_card(on_hand=on_hand))
        payload = json.loads(rendered)
        self.assertEqual(payload["inventory_position"], rop)
        self.assertIs(payload["needs_reorder"], True)
        self.assertEqual(payload["recommended_order_qty"], payload["eoq"])

    def test_position_above_reorder_point_recommends_nothing(self):
        rendered, _ = render(_card())
        rop = json.loads(rendered)["reorder_point"]
        rendered, _ = render(_card(on_hand=rop + 1))
        payload = json.loads(rendered)
        self.assertIs(payload["needs_reorder"], False)
        self.assertEqual(payload["recommended_order_qty"], 0)

    def test_reorder_point_uses_the_rounded_daily_demand(self):
        rendered, _ = render(_card(annual_demand=10000, lead_time_days=9))
        payload = json.loads(rendered)
        self.assertEqual(payload["daily_demand"], 27.3973)
        self.assertEqual(payload["reorder_point"], 272)

    def test_inventory_position_adds_on_hand_and_on_order(self):
        rendered, _ = render(_card(on_hand=321, on_order=79))
        self.assertEqual(json.loads(rendered)["inventory_position"], 400)

    def test_omitted_defaults_match_explicit_defaults(self):
        implicit = json.loads(_card())
        for key in ("daily_demand_std", "service_level_pct", "on_order"):
            implicit.pop(key)
        rendered, fixes = render(json.dumps(implicit))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertEqual(payload["daily_demand_std"], 0)
        self.assertEqual(payload["service_level_pct"], 95)
        self.assertEqual(payload["on_order"], 0)
        self.assertEqual(payload["safety_stock"], 0)

    def test_integral_numbers_stay_integers(self):
        payload = json.loads(render(_card(annual_demand=366, on_hand=0, on_order=0))[0])
        self.assertIsInstance(payload["annual_demand"], int)
        self.assertIsInstance(payload["holding_cost_per_unit"], int)
        self.assertIsInstance(payload["daily_demand"], float)


class RenderRejectTests(unittest.TestCase):
    def assertRejected(self, raw, needle):
        rendered, fixes = render(raw)
        self.assertIsNone(rendered)
        self.assertTrue(any(needle in fix for fix in fixes), fixes)

    def test_empty_input(self):
        self.assertRejected("", "empty")

    def test_empty_object(self):
        self.assertRejected("{}", "missing")

    def test_code_fences(self):
        self.assertRejected("```json\n" + _card() + "\n```", "fences")

    def test_unknown_key(self):
        card = json.loads(_card())
        card["eoq"] = 707
        self.assertRejected(json.dumps(card), "unexpected")

    def test_missing_required_key(self):
        card = json.loads(_card())
        card.pop("holding_cost_per_unit")
        self.assertRejected(json.dumps(card), "missing")

    def test_quoted_number(self):
        card = json.loads(_card())
        card["annual_demand"] = "10000"
        self.assertRejected(json.dumps(card), "JSON number")

    def test_unsupported_service_level(self):
        self.assertRejected(_card(service_level_pct=96), "service_level_pct")

    def test_negative_holding_cost(self):
        self.assertRejected(_card(holding_cost_per_unit=-2), "holding_cost_per_unit")

    def test_zero_order_cost(self):
        self.assertRejected(_card(order_cost=0), "order_cost")

    def test_negative_on_hand(self):
        self.assertRejected(_card(on_hand=-1), "on_hand")

    def test_non_finite_number(self):
        raw = _card().replace('"annual_demand": 10000', '"annual_demand": 1e999')
        self.assertRejected(raw, "finite")

    def test_boolean_number(self):
        self.assertRejected(_card(lead_time_days=True), "JSON number")


class RuntimeTests(unittest.TestCase):
    def test_valid_artifact_passes(self):
        self.assertEqual(check_runtime(DEV_CASE["input"], DEV_OUTPUT), [])

    def test_trailing_newline_passes(self):
        self.assertEqual(check_runtime(DEV_CASE["input"], DEV_OUTPUT + "\n"), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(DEV_CASE["input"], ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(DEV_CASE["input"], "```\n" + DEV_OUTPUT + "\n```"))

    def test_prose_wrapped_output_fails(self):
        self.assertTrue(check_runtime(DEV_CASE["input"], "The plan is " + DEV_OUTPUT))

    def test_missing_derived_field_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken.pop("reorder_point")
        self.assertTrue(any("missing" in err for err in check_runtime(DEV_CASE["input"], json.dumps(broken))))

    def test_extra_field_fails(self):
        broken = dict(DEV_CASE["expected"], supplier="Acme")
        self.assertTrue(any("unexpected" in err for err in check_runtime(DEV_CASE["input"], json.dumps(broken))))

    def test_wrong_derived_total_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken["annual_holding_cost"] = broken["annual_holding_cost"] + 1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("annual_holding_cost" in err for err in errors))

    def test_wrong_reorder_decision_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken["needs_reorder"] = not broken["needs_reorder"]
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("needs_reorder" in err for err in errors))

    def test_wrong_recommended_quantity_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken["recommended_order_qty"] = broken["recommended_order_qty"] + 1
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("recommended_order_qty" in err for err in errors))

    def test_float_where_integer_belongs_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken["eoq"] = float(broken["eoq"])
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("eoq" in err for err in errors))

    def test_unsupported_service_level_fails(self):
        broken = dict(DEV_CASE["expected"], service_level_pct=96)
        errors = check_runtime(DEV_CASE["input"], json.dumps(broken))
        self.assertTrue(any("service_level_pct" in err for err in errors))


class GradeTests(unittest.TestCase):
    def test_exact_answer_passes(self):
        self.assertEqual(check_grade(DEV_CASE, DEV_OUTPUT), [])

    def test_trailing_newline_passes(self):
        self.assertEqual(check_grade(DEV_CASE, DEV_OUTPUT + "\n"), [])

    def test_heldout_answer_passes(self):
        self.assertEqual(check_grade(HELD_CASE, json.dumps(HELD_CASE["expected"])), [])

    def test_wrong_sku_fails(self):
        broken = dict(DEV_CASE["expected"], sku="SKU-0000")
        errors = check_grade(DEV_CASE, json.dumps(broken))
        self.assertTrue(any("sku" in err for err in errors))

    def test_wrong_base_field_fails(self):
        broken = dict(DEV_CASE["expected"], annual_demand=DEV_CASE["expected"]["annual_demand"] + 1000)
        errors = check_grade(DEV_CASE, json.dumps(broken))
        self.assertTrue(errors)

    def test_every_derived_field_is_compared(self):
        for key in DERIVED_KEYS:
            broken = dict(DEV_CASE["expected"])
            value = broken[key]
            broken[key] = (not value) if isinstance(value, bool) else value + 1
            errors = check_grade(DEV_CASE, json.dumps(broken))
            self.assertTrue(any(key in err for err in errors), (key, errors))

    def test_cross_case_answer_fails(self):
        other = _rows(HELDOUT)[1]
        errors = check_grade(DEV_CASE, json.dumps(other["expected"]))
        self.assertTrue(errors)

    def test_missing_field_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken.pop("z_score")
        errors = check_grade(DEV_CASE, json.dumps(broken))
        self.assertTrue(errors)

    def test_inconsistent_expected_card_fails(self):
        broken = dict(DEV_CASE["expected"])
        broken["eoq"] = broken["eoq"] + 1
        case = dict(DEV_CASE, expected=broken)
        errors = check_grade(case, DEV_OUTPUT)
        self.assertTrue(any("self-consistent" in err for err in errors), errors)

    def test_malformed_output_fails(self):
        self.assertTrue(check_grade(DEV_CASE, "<html>plan</html>"))


if __name__ == "__main__":
    unittest.main()
