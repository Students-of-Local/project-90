import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0467"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s0467_check", "scripts/check.py")
ans = _load("s0467_answer", "scripts/answer.py")
check_grade = check.check_grade
check_runtime = check.check_runtime
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))


def render(f):
    out = [f"PROJECT: {f['project']}   SHEET {f['sheet']} {f['revision']}",
           f"{f['panel']} SCHEDULE. Spec: max voltage drop {f['vd_limit_percent']}%",
           "Ckt | Load | VA | Volts | Duty | Breaker | Wire | Run ft"]
    for c in f["circuits"]:
        duty = "CONT" if c["duty"] == "continuous" else "INT"
        out.append(f"{c['circuit_id']} | {c['load']} | {c['load_va']} | {c['volts']} | {duty} | {c['breaker_amps']}A | {c['wire']} | {c['run_ft']}")
    out.append(f"Panel total stated: {f['panel_total_va_stated']} VA")
    out.append(f"ESTIMATE (overhead and profit {f['markup_percent']}%)")
    out.append("Item | Unit | Qty | Dwg qty | Unit price | Book price | Ext")
    for l in f["estimate_lines"]:
        out.append(f"{l['item']} | {l['unit']} | {l['qty']} | {l['dwg_qty']} | {l['unit_price']} | {l['book_price']} | {l['ext_stated']}")
    out.append(f"Subtotal stated {f['subtotal_stated']}. Total stated {f['total_stated']}")
    return "\n".join(out)


def make_case(facts):
    return {"input": render(facts), "expected": ans.answer(facts)}


class S0467Test(unittest.TestCase):
    def setUp(self):
        self.cases = [make_case(f) for f in MANIFEST["facts_examples"]]

    def test_valid_pass(self):
        for case in self.cases:
            self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])

    def test_fenced_valid_passes(self):
        case = self.cases[0]
        self.assertEqual(check_grade(case, "```json\n" + json.dumps(case["expected"]) + "\n```"), [])

    def test_dispositions(self):
        self.assertEqual(self.cases[0]["expected"]["disposition"], "return_for_correction")
        self.assertEqual(self.cases[1]["expected"]["disposition"], "approve")

    def test_first_example_findings(self):
        e = self.cases[0]["expected"]
        self.assertEqual([r["finding"] for r in e["circuit_reviews"]],
                         ["ok", "ok", "voltage_drop_too_high", "ok", "ok", "breaker_too_small_for_load", "ok"])
        self.assertEqual([r["finding"] for r in e["estimate_reviews"]],
                         ["quantity_differs_from_drawing", "ok", "ok", "extension_wrong",
                          "price_differs_from_book", "ok", "ok"])
        self.assertEqual(e["panel_total_finding"], "panel_total_wrong")
        self.assertEqual(e["total_finding"], "total_wrong")

    def test_bad_outputs_fail(self):
        for case in self.cases:
            exp = case["expected"]
            bads = []
            d = json.loads(json.dumps(exp)); del d["disposition"]; bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["project"] = "x"; bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["failed_circuits"] = str(d["failed_circuits"]); bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["corrected_total"] = round(d["corrected_total"] + 0.01, 2); bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["circuit_reviews"][0]["finding"] = "voltage_drop_too_high" if d["circuit_reviews"][0]["finding"] == "ok" else "ok"; bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["estimate_reviews"][-1]["item"] += "s"; bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["subtotal_finding"] = "subtotal_wrong" if d["subtotal_finding"] == "subtotal_correct" else "subtotal_correct"; bads.append(json.dumps(d))
            d = json.loads(json.dumps(exp)); d["circuit_reviews"].pop(); bads.append(json.dumps(d))
            bads.append(json.dumps(exp) + " extra")
            bads.append("")
            for b in bads:
                self.assertTrue(check_grade(case, b), b[:80])

    def test_runtime_consistency(self):
        case = self.cases[0]
        d = json.loads(json.dumps(case["expected"]))
        d["disposition"] = "approve"
        self.assertTrue(check_runtime(case["input"], json.dumps(d)))
        d = json.loads(json.dumps(case["expected"]))
        d["failed_lines"] = 0
        self.assertTrue(check_runtime(case["input"], json.dumps(d)))

    def test_schema_matches_answer_keys(self):
        props = MANIFEST["output_schema"]["properties"]
        for case in self.cases:
            self.assertEqual(set(props), set(case["expected"]))


if __name__ == "__main__":
    unittest.main()
