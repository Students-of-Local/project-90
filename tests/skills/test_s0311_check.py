import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0311" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0311_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANSWER = _load("answer")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime

FACTS = {
    "process_name": "Harbor Supply Co Order Intake",
    "columns": [
        {"table_name": "customer_account", "column_name": "account_id", "sql_type": "integer", "key_role": "primary_key", "nullability": "required"},
        {"table_name": "customer_account", "column_name": "opened_on", "sql_type": "date", "key_role": "plain", "nullability": "optional"},
        {"table_name": "sales_order", "column_name": "account_id", "sql_type": "integer", "key_role": "foreign_key", "nullability": "required"},
        {"table_name": "sales_order", "column_name": "order_total", "sql_type": "decimal", "key_role": "plain", "nullability": "required"},
        {"table_name": "sales_order", "column_name": "is_rush", "sql_type": "boolean", "key_role": "plain", "nullability": "optional"},
    ],
    "relationships": [
        {"parent_table": "customer_account", "child_table": "sales_order", "fk_uniqueness": "not_unique", "fk_nullability": "required"},
    ],
    "process_steps": [
        {"step_name": "Pack Order", "lane": "Warehouse Team", "sequence_no": 30},
        {"step_name": "Receive Order", "lane": "Sales Desk", "sequence_no": 10},
        {"step_name": "Check Stock", "lane": "Warehouse Team", "sequence_no": 20},
    ],
}

INPUT = (
    "Harbor Supply Co Order Intake - data model\n"
    "customer_account.account_id BIGINT PK NOT NULL\n"
    "customer_account.opened_on DATE nullable, no key\n"
    "sales_order.account_id INT FK NOT NULL -> customer_account, many rows per parent\n"
    "sales_order.order_total DECIMAL(10,2) NOT NULL, no key\n"
    "sales_order.is_rush BOOLEAN nullable, no key\n"
    "Seq 30 | Pack Order | Warehouse Team\n"
    "Seq 10 | Receive Order | Sales Desk\n"
    "Seq 20 | Check Stock | Warehouse Team\n"
)


class S0311Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        flow = {r["step_name"]: r for r in self.expected["process_flow"]}
        self.assertEqual(flow["Receive Order"]["lane_change"], "start")
        self.assertEqual(flow["Check Stock"]["lane_change"], "handoff")
        self.assertEqual(flow["Pack Order"]["flow_position"], 3)
        self.assertEqual(flow["Pack Order"]["lane_change"], "same_lane")
        classes = [m["column_class"] for m in self.expected["metadata"]]
        self.assertEqual(classes, ["key", "time", "key", "measure", "attribute"])
        self.assertEqual(self.expected["relationships"][0]["cardinality"], "one_to_many")
        self.assertEqual(self.expected["relationships"][0]["parent_participation"], "mandatory")

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_row_order_does_not_matter(self):
        data = json.loads(self.good)
        data["metadata"].reverse()
        data["process_flow"].reverse()
        self.assertEqual(check_grade(self.case, json.dumps(data)), [])

    def test_whole_float_position_ok(self):
        data = json.loads(self.good)
        data["process_flow"][0]["flow_position"] = float(data["process_flow"][0]["flow_position"])
        self.assertEqual(check_grade(self.case, json.dumps(data)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(self.case, self.good + " x"))

    def test_dropped_field_fails(self):
        data = json.loads(self.good)
        del data["relationships"]
        self.assertTrue(check_grade(self.case, json.dumps(data)))
        data = json.loads(self.good)
        del data["metadata"][0]["required"]
        self.assertTrue(check_grade(self.case, json.dumps(data)))

    def test_first_text_field_x_fails(self):
        data = json.loads(self.good)
        data["process_name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(data)))

    def test_type_change_fails(self):
        data = json.loads(self.good)
        data["process_flow"][0]["flow_position"] = str(data["process_flow"][0]["flow_position"])
        self.assertTrue(check_grade(self.case, json.dumps(data)))
        data = json.loads(self.good)
        data["process_flow"][0]["flow_position"] = True
        self.assertTrue(check_grade(self.case, json.dumps(data)))

    def test_one_char_change_fails(self):
        data = json.loads(self.good)
        data["metadata"][3]["column_name"] = "order_totals"
        self.assertTrue(check_grade(self.case, json.dumps(data)))
        data = json.loads(self.good)
        data["process_name"] = "Harbor Supply Co Order intake"
        self.assertTrue(check_grade(self.case, json.dumps(data)))

    def test_wrong_classification_fails(self):
        data = json.loads(self.good)
        data["metadata"][4]["column_class"] = "measure"
        self.assertTrue(check_grade(self.case, json.dumps(data)))
        data = json.loads(self.good)
        data["relationships"][0]["cardinality"] = "one_to_one"
        self.assertTrue(check_grade(self.case, json.dumps(data)))
        data = json.loads(self.good)
        for r in data["process_flow"]:
            if r["step_name"] == "Check Stock":
                r["lane_change"] = "same_lane"
        self.assertTrue(check_grade(self.case, json.dumps(data)))

    def test_runtime_flags_bad_enum_and_name(self):
        data = json.loads(self.good)
        data["metadata"][0]["column_class"] = "dimension"
        data["relationships"][0]["child_table"] = "Sales_Order"
        fixes = check_runtime(INPUT, json.dumps(data))
        self.assertTrue(any("column_class" in f for f in fixes))
        self.assertTrue(any("child_table" in f for f in fixes))

    def test_runtime_flags_bad_positions(self):
        data = json.loads(self.good)
        for r in data["process_flow"]:
            if r["step_name"] == "Pack Order":
                r["flow_position"] = 30
        self.assertTrue(check_runtime(INPUT, json.dumps(data)))

    def test_examples_run(self):
        manifest = json.loads((ROOT.parent / "manifest.json").read_text(encoding="utf-8"))
        for facts in manifest["facts_examples"]:
            out = ANSWER.answer(facts)
            self.assertEqual(set(out), set(CHECK.TOP_KEYS))
            self.assertEqual(len(out["process_flow"]), len(facts["process_steps"]))


if __name__ == "__main__":
    unittest.main()
