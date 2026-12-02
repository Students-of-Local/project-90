import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

ONTIME_INPUT = (
    "Harbor Supply Co - Supplier delivery log, Q3 2025\n"
    "Report: on-time delivery rate\n"
    "PO | Promised | Delivered | Qty ordered | Qty received | Status\n"
    "PO-1041 | 2025-07-03 | 2025-07-02 | 120 | 120 | closed\n"
    "PO-1042 | 2025-07-10 | 2025-07-12 | 80 | 80 | closed\n"
    "PO-1043 | 2025-07-15 | 2025-07-15 | 200 | 190 | closed\n"
    "PO-1044 | 2025-07-22 | 2025-07-30 | 60 | 0 | cancelled\n"
)
ONTIME_FACTS = {
    "company": "Harbor Supply Co",
    "metric": "on_time_delivery_rate",
    "lines": [
        {"ref": "PO-1041", "status": "active", "date_due": "2025-07-03", "date_done": "2025-07-02", "amount_1": 120, "amount_2": 120},
        {"ref": "PO-1042", "status": "active", "date_due": "2025-07-10", "date_done": "2025-07-12", "amount_1": 80, "amount_2": 80},
        {"ref": "PO-1043", "status": "active", "date_due": "2025-07-15", "date_done": "2025-07-15", "amount_1": 200, "amount_2": 190},
        {"ref": "PO-1044", "status": "cancelled", "date_due": "2025-07-22", "date_done": "2025-07-30", "amount_1": 60, "amount_2": 0},
    ],
}
STOCK_INPUT = (
    "Northgate Metals Ltd - Stock report H1 2025 - inventory turns\n"
    "Month | COGS | Ending inventory | Status\n"
    "Jan | 41,000 | 20,000 | closed\nFeb | 38,500 | 18,500 | closed\nMar | 45,000 | 22,500 | closed\n"
)
STOCK_FACTS = {
    "company": "Northgate Metals Ltd",
    "metric": "inventory_turns",
    "lines": [
        {"ref": "Jan", "status": "active", "date_due": "2025-01-01", "date_done": "2025-01-31", "amount_1": 41000, "amount_2": 20000},
        {"ref": "Feb", "status": "active", "date_due": "2025-02-01", "date_done": "2025-02-28", "amount_1": 38500, "amount_2": 18500},
        {"ref": "Mar", "status": "active", "date_due": "2025-03-01", "date_done": "2025-03-31", "amount_1": 45000, "amount_2": 22500},
    ],
}
DEFECT_INPUT = (
    "Brightline Plastics Inc - Final inspection log - defect percentage\n"
    "Lot | Inspected | Defective | Status\n"
    "Lot A7 | 1,200 | 18 | closed\nLot A8 | 950 | 21 | closed\nLot A9 | 1,850 | 31 | voided\n"
)
DEFECT_FACTS = {
    "company": "Brightline Plastics Inc",
    "metric": "defect_percentage",
    "lines": [
        {"ref": "Lot A7", "status": "active", "date_due": "2025-05-02", "date_done": "2025-05-03", "amount_1": 1200, "amount_2": 18},
        {"ref": "Lot A8", "status": "active", "date_due": "2025-05-09", "date_done": "2025-05-09", "amount_1": 950, "amount_2": 21},
        {"ref": "Lot A9", "status": "cancelled", "date_due": "2025-05-16", "date_done": "2025-05-18", "amount_1": 1850, "amount_2": 31},
    ],
}


def make_case(inp, facts):
    return {"input": inp, "expected": ans.answer(facts)}


class RateMetricsCheck(unittest.TestCase):
    def test_answers(self):
        a = ans.answer(ONTIME_FACTS)
        self.assertEqual([r["outcome"] for r in a["rows"]], ["ok", "miss", "ok", "skip"])
        self.assertEqual((a["numerator"], a["denominator"], a["result"]), (2, 3, 66.67))
        s = ans.answer(STOCK_FACTS)
        self.assertEqual((s["numerator"], s["denominator"], s["result"]), (124500, 20333.33, 6.12))
        d = ans.answer(DEFECT_FACTS)
        self.assertEqual((d["numerator"], d["denominator"], d["result"]), (39, 2150, 1.81))

    def test_valid_pass(self):
        for inp, facts in ((ONTIME_INPUT, ONTIME_FACTS), (STOCK_INPUT, STOCK_FACTS), (DEFECT_INPUT, DEFECT_FACTS)):
            case = make_case(inp, facts)
            out = json.dumps(case["expected"])
            self.assertEqual(check.check_runtime(inp, out), [])
            self.assertEqual(check.check_grade(case, out), [])

    def test_bad_outputs_fail(self):
        case = make_case(ONTIME_INPUT, ONTIME_FACTS)
        good = case["expected"]

        def mut(fn):
            o = copy.deepcopy(good)
            fn(o)
            return json.dumps(o)

        bads = [
            "",
            "{}",
            json.dumps(good) + " thanks",
            "```json\n" + json.dumps(good) + "\n```",
            mut(lambda o: o.pop("result")),
            mut(lambda o: o.update(company="x")),
            mut(lambda o: o.update(company="harbor supply co")),
            mut(lambda o: o.update(result="66.67")),
            mut(lambda o: o.update(result=66.66)),
            mut(lambda o: o.update(result=66.68)),
            mut(lambda o: o.update(active_rows=4)),
            mut(lambda o: o.update(active_rows=3.0)),
            mut(lambda o: o["rows"][1].update(outcome="ok")),
            mut(lambda o: o["rows"][3].update(outcome="miss")),
            mut(lambda o: o["rows"][0].update(ref="PO-1049")),
            mut(lambda o: o.update(metric="defect_percentage")),
            mut(lambda o: o.update(numerator=True)),
            mut(lambda o: o.update(extra=1)),
            mut(lambda o: o.update(rows=o["rows"][:3])),
        ]
        for bad in bads:
            self.assertTrue(check.check_grade(case, bad), bad)

    def test_runtime_hints(self):
        out = json.dumps({**ans.answer(ONTIME_FACTS), "result": 50})
        fixes = check.check_runtime(ONTIME_INPUT, out)
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))

    def test_late_day_after_is_miss(self):
        facts = copy.deepcopy(ONTIME_FACTS)
        facts["lines"][2]["date_done"] = "2025-07-16"
        self.assertEqual(ans.answer(facts)["rows"][2]["outcome"], "miss")


if __name__ == "__main__":
    unittest.main()
