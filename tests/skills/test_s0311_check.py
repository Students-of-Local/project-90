import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0311" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

FACTS = {
    "system_name": "Harbor Supply Co",
    "process_name": "Order Fulfillment",
    "entities": [
        {"name": "customer", "columns": [
            {"name": "customer_id", "source_type": "INT", "key_constraint": "primary_key"},
            {"name": "customer_name", "source_type": "VARCHAR", "key_constraint": "no_key"}]},
        {"name": "order_header", "columns": [
            {"name": "order_id", "source_type": "INT", "key_constraint": "primary_key"},
            {"name": "customer_id", "source_type": "INT", "key_constraint": "foreign_key"},
            {"name": "order_date", "source_type": "DATE", "key_constraint": "no_key"},
            {"name": "order_total", "source_type": "DECIMAL", "key_constraint": "no_key"}]},
    ],
    "relationships": [{"child_entity": "order_header", "parent_entity": "customer",
                       "fk_nullability": "not_null", "child_rows": "multiple"}],
    "process_steps": [
        {"name": "Ship Order", "follows": "Pick Order"},
        {"name": "Receive Order", "follows": "(start)"},
        {"name": "Pick Order", "follows": "Receive Order"},
    ],
}
TEXT = (
    "Warehouse documentation request: Harbor Supply Co\n"
    "customer: customer_id INT PRIMARY KEY; customer_name VARCHAR no key\n"
    "order_header: order_id INT PRIMARY KEY; customer_id INT FOREIGN KEY; order_date DATE no key; order_total DECIMAL no key\n"
    "order_header.customer_id -> customer: NOT NULL, many rows per parent\n"
    "Process: Order Fulfillment\nShip Order follows Pick Order\nReceive Order follows (start)\nPick Order follows Receive Order\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.exp}

    def test_answer_values(self):
        flow = self.exp["process_flow"]
        self.assertEqual([s["position"] for s in flow], [3, 1, 2])
        self.assertEqual(flow[0]["step_kind"], "end")
        self.assertEqual(self.exp["entities"][1]["columns"][1]["warehouse_role"], "key")
        self.assertEqual(self.exp["entities"][1]["columns"][3]["warehouse_role"], "measure")

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(chk.check_runtime(TEXT, json.dumps(self.exp)), [])

    def test_bad_outputs_fail(self):
        good = json.dumps(self.exp)
        self.assertTrue(chk.check_grade(self.case, ""))
        self.assertTrue(chk.check_grade(self.case, good + " x"))
        self.assertTrue(chk.check_grade(self.case, "```json\n" + good + "\n```"))
        b = copy.deepcopy(self.exp)
        del b["relationships"]
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))
        b = copy.deepcopy(self.exp)
        b["system_name"] = "x"
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))
        b = copy.deepcopy(self.exp)
        b["process_flow"][0]["position"] = "3"
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))
        b = copy.deepcopy(self.exp)
        b["process_flow"][0]["position"] = 2
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))
        b = copy.deepcopy(self.exp)
        b["entities"][0]["columns"][0]["warehouse_role"] = "measure"
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))
        b = copy.deepcopy(self.exp)
        b["relationships"][0]["parent_link"] = "optional"
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))
        b = copy.deepcopy(self.exp)
        b["process_name"] = "Order Fulfillmenu"
        self.assertTrue(chk.check_grade(self.case, json.dumps(b)))


if __name__ == "__main__":
    unittest.main()
