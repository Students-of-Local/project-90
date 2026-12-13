import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "sql-schema-transform" / "scripts"
)


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("sql_schema_transform_check", "check.py")
RENDER = _load("sql_schema_transform_render", "render.py")

TABLES = {
    "orders": [
        {"order_id": 1, "customer_id": 7, "amount": 100.0, "status": "shipped"},
        {"order_id": 2, "customer_id": 9, "amount": 40.0, "status": "pending"},
        {"order_id": 3, "customer_id": 7, "amount": 60.0, "status": "shipped"},
        {"order_id": 4, "customer_id": 12, "amount": 25.0, "status": "cancelled"},
        {"order_id": 5, "customer_id": 9, "amount": 90.0, "status": "shipped"},
    ],
    "customers": [
        {"id": 7, "name": "Northwind", "region": "West"},
        {"id": 9, "name": "Blue Harbor", "region": "East"},
        {"id": 12, "name": "Cedar Creek", "region": "West"},
    ],
}
INPUT = "TABLES:\n" + json.dumps(TABLES) + "\nQUESTION: analytics request"

FILTER_PLAN = {
    "from_table": "orders",
    "where": [{"col": "status", "op": "=", "value": "shipped"}],
    "select": [
        {"expr": "order_id", "alias": "order_id"},
        {"expr": "amount", "alias": "amount"},
    ],
    "limit": 0,
}
FILTER_ROWS = [[1, 100.0], [3, 60.0], [5, 90.0]]

GROUP_PLAN = {
    "from_table": "orders",
    "group_by": ["customer_id"],
    "select": [
        {"expr": "customer_id", "alias": "customer_id"},
        {"expr": "COUNT(*)", "alias": "count"},
    ],
    "order_by": [{"col": "count", "dir": "desc"}],
    "limit": 0,
}
GROUP_ROWS = [[7, 2], [9, 2], [12, 1]]

JOIN_PLAN = {
    "from_table": "orders",
    "join": {"table": "customers", "left_key": "customer_id", "right_key": "id"},
    "where": [{"col": "region", "op": "=", "value": "West"}],
    "select": [
        {"expr": "name", "alias": "name"},
        {"expr": "amount", "alias": "amount"},
    ],
    "limit": 0,
}
JOIN_ROWS = [["Northwind", 100.0], ["Northwind", 60.0], ["Cedar Creek", 25.0]]

QUALIFIED_JOIN_PLAN = {
    "from_table": "orders",
    "join": {"table": "customers", "left_key": "customer_id", "right_key": "id"},
    "where": [{"col": "customers.region", "op": "=", "value": "West"}],
    "group_by": ["customers.region"],
    "select": [
        {"expr": "customers.region", "alias": "region"},
        {"expr": "SUM(orders.amount)", "alias": "total_amount"},
        {"expr": "COUNT(*)", "alias": "count"},
    ],
    "order_by": [{"col": "total_amount", "dir": "desc"}],
    "limit": 0,
}
QUALIFIED_JOIN_ROWS = [["West", 185.0, 3]]


def artifact(plan):
    normalized, fixes = RENDER._normalize_plan(plan)
    assert normalized is not None, fixes
    return json.dumps(
        {"sql": RENDER.compile_sql(normalized), "plan": normalized}, sort_keys=True
    )


def case(rows, ordered=False):
    return {
        "id": "unit",
        "input": INPUT,
        "expected": {"rows": rows, "ordered": ordered},
    }


class SqlSchemaTransformCheckTest(unittest.TestCase):
    def test_valid_filter_passes(self):
        out = artifact(FILTER_PLAN)
        self.assertEqual(CHECK.check_runtime(INPUT, out), [])
        self.assertEqual(CHECK.check_grade(case(FILTER_ROWS), out), [])

    def test_valid_group_passes(self):
        out = artifact(GROUP_PLAN)
        self.assertEqual(CHECK.check_runtime(INPUT, out), [])
        self.assertEqual(CHECK.check_grade(case(GROUP_ROWS, ordered=True), out), [])

    def test_valid_join_passes(self):
        out = artifact(JOIN_PLAN)
        self.assertEqual(CHECK.check_runtime(INPUT, out), [])
        self.assertEqual(CHECK.check_grade(case(JOIN_ROWS), out), [])

    def test_qualified_join_columns_pass(self):
        out = artifact(QUALIFIED_JOIN_PLAN)
        self.assertEqual(CHECK.check_runtime(INPUT, out), [])
        self.assertEqual(
            CHECK.check_grade(case(QUALIFIED_JOIN_ROWS, ordered=True), out), []
        )

    def test_qualified_column_must_exist(self):
        bad = dict(JOIN_PLAN)
        bad["select"] = [{"expr": "customers.no_such_col", "alias": "name"}]
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))
        self.assertTrue(CHECK.check_grade(case(JOIN_ROWS), json.dumps(bad)))

    def test_qualified_table_must_be_queried(self):
        bad = dict(JOIN_PLAN)
        bad["select"] = [{"expr": "products.name", "alias": "name"}]
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))

    def test_plain_and_qualified_group_key_agree(self):
        plan = {
            "from_table": "orders",
            "join": {
                "table": "customers",
                "left_key": "customer_id",
                "right_key": "id",
            },
            "group_by": ["region"],
            "select": [
                {"expr": "customers.region", "alias": "region"},
                {"expr": "SUM(amount)", "alias": "total"},
            ],
            "limit": 0,
        }
        out = artifact(plan)
        self.assertEqual(CHECK.check_runtime(INPUT, out), [])
        self.assertEqual(
            CHECK.check_grade(case([["West", 185.0], ["East", 130.0]]), out), []
        )

    def test_ungrouped_qualified_select_fails(self):
        plan = {
            "from_table": "orders",
            "join": {
                "table": "customers",
                "left_key": "customer_id",
                "right_key": "id",
            },
            "group_by": ["customers.id"],
            "select": [
                {"expr": "customers.region", "alias": "region"},
                {"expr": "SUM(amount)", "alias": "total"},
            ],
            "limit": 0,
        }
        self.assertTrue(CHECK.check_runtime(INPUT, artifact(plan)))

    def test_qualified_columns_read_their_own_table_when_names_collide(self):
        tables = {
            "lefts": [{"k": 1, "label": "from-left"}],
            "rights": [{"id": 1, "label": "from-right"}],
        }
        input_text = "TABLES:\n" + json.dumps(tables) + "\nQUESTION: join them"
        plan = {
            "from_table": "lefts",
            "join": {"table": "rights", "left_key": "k", "right_key": "id"},
            "select": [
                {"expr": "lefts.label", "alias": "left_label"},
                {"expr": "rights.label", "alias": "right_label"},
                {"expr": "label", "alias": "plain_label"},
            ],
            "limit": 0,
        }
        out = artifact(plan)
        self.assertEqual(CHECK.check_runtime(input_text, out), [])
        self.assertEqual(
            CHECK.check_grade(
                {
                    "id": "unit-collide",
                    "input": input_text,
                    "expected": {
                        "rows": [["from-left", "from-right", "from-left"]],
                        "ordered": False,
                    },
                },
                out,
            ),
            [],
        )

    def test_raw_plan_object_also_grades(self):
        self.assertEqual(
            CHECK.check_grade(case(FILTER_ROWS), json.dumps(FILTER_PLAN)), []
        )

    def test_wrong_filter_value_fails_grade(self):
        bad = dict(FILTER_PLAN)
        bad["where"] = [{"col": "status", "op": "=", "value": "pending"}]
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), artifact(bad)))

    def test_wrong_operator_fails_grade(self):
        bad = dict(FILTER_PLAN)
        bad["where"] = [{"col": "amount", "op": ">", "value": "60"}]
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), artifact(bad)))

    def test_missing_select_column_fails_grade(self):
        bad = dict(FILTER_PLAN)
        bad["select"] = [{"expr": "order_id", "alias": "order_id"}]
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), artifact(bad)))

    def test_extra_select_column_fails_grade(self):
        bad = dict(FILTER_PLAN)
        bad["select"] = FILTER_PLAN["select"] + [
            {"expr": "customer_id", "alias": "customer_id"}
        ]
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), artifact(bad)))

    def test_wrong_order_direction_fails_grade(self):
        bad = dict(GROUP_PLAN)
        bad["order_by"] = [{"col": "count", "dir": "asc"}]
        self.assertTrue(
            CHECK.check_grade(case(GROUP_ROWS, ordered=True), artifact(bad))
        )

    def test_wrong_aggregate_fails_grade(self):
        bad = dict(GROUP_PLAN)
        bad["select"] = [
            {"expr": "customer_id", "alias": "customer_id"},
            {"expr": "SUM(amount)", "alias": "count"},
        ]
        self.assertTrue(
            CHECK.check_grade(case(GROUP_ROWS, ordered=True), artifact(bad))
        )

    def test_cross_case_answer_fails(self):
        # A valid join answer cannot satisfy the filter question's expected rows.
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), artifact(JOIN_PLAN)))

    def test_unknown_table_fails_runtime(self):
        bad = dict(FILTER_PLAN)
        bad["from_table"] = "missing"
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))

    def test_unknown_column_fails_runtime(self):
        bad = dict(FILTER_PLAN)
        bad["where"] = [{"col": "no_such_col", "op": "=", "value": "x"}]
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))

    def test_order_by_non_alias_fails_runtime(self):
        bad = dict(GROUP_PLAN)
        bad["order_by"] = [{"col": "amount", "dir": "desc"}]
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))

    def test_malformed_json_fails(self):
        self.assertTrue(CHECK.check_runtime(INPUT, "{"))
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), "{"))

    def test_code_fence_fails(self):
        fenced = "```json\n" + artifact(FILTER_PLAN) + "\n```"
        self.assertTrue(CHECK.check_runtime(INPUT, fenced))
        self.assertTrue(CHECK.check_grade(case(FILTER_ROWS), fenced))

    def test_missing_sql_in_artifact_fails(self):
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps({"plan": FILTER_PLAN})))
        self.assertTrue(
            CHECK.check_grade(case(FILTER_ROWS), json.dumps({"plan": FILTER_PLAN}))
        )

    def test_duplicate_alias_fails(self):
        bad = dict(FILTER_PLAN)
        bad["select"] = [
            {"expr": "order_id", "alias": "x"},
            {"expr": "amount", "alias": "x"},
        ]
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))

    def test_unordered_ignores_row_order(self):
        reversed_rows = list(reversed(FILTER_ROWS))
        self.assertEqual(
            CHECK.check_grade(case(reversed_rows), artifact(FILTER_PLAN)), []
        )


if __name__ == "__main__":
    unittest.main()
