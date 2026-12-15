"""Unit tests for ops-xlsx-circular-ref-dag (15 office, publishing & document QA standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "ops-xlsx-circular-ref-dag"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("doc15a_render", SKILL / "scripts" / "render.py")
CHECK = _load("doc15a_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, json.dumps({"handler": tid, "input": doc}, separators=(",", ":"))


class TestOpsXlsxCircularRefDag(unittest.TestCase):
    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 62)
        self.assertGreaterEqual(len(ho), 60)
        seen: set[str] = set()
        for row in dev + ho:
            raw = row["input"]
            self.assertNotIn(raw, seen)
            seen.add(raw)
            doc = json.loads(raw)
            tid = CHECK.KEY_TO_TASK[next(iter(doc))]
            env = f'{{"handler":"{tid}","input":{raw}}}'
            out = RENDER.render(env)
            self.assertEqual(CHECK.check_runtime(raw, out), [], row["id"])
            self.assertEqual(CHECK.check_grade(row, out), [], row["id"])

    def test_mutations_and_strict_envelope_rejections(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        for row in dev[:16]:
            raw = row["input"]
            exp = dict(row["expected"])
            bad = dict(exp)
            bad["task_id"] = "ops-docx-footnote-numbering-qa" if exp["task_id"] != "ops-docx-footnote-numbering-qa" else "ops-xlsx-circular-ref-dag"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
            for k, v in list(exp.items()):
                if type(v) is bool:
                    mut = dict(exp)
                    mut[k] = int(v)
                    self.assertTrue(CHECK.check_runtime(raw, json.dumps(mut)))
                    break
                if type(v) is int and k != "task_id":
                    mut = dict(exp)
                    mut[k] = v + 1
                    self.assertTrue(CHECK.check_runtime(raw, json.dumps(mut)))
                    break
        self.assertTrue(CHECK.check_runtime("{}", "not json"))
        self.assertTrue(CHECK.check_runtime("{}", "[]"))
        for bad_env in (
            "garbage",
            "{}",
            '{"handler":"ops-docx-footnote-numbering-qa"}',
            '{"handler":"ops-docx-footnote-numbering-qa","input":{"docx_footnotes":{}},"extra":1}',
            '{"handler":"ops-docx-footnote-numbering-qa","input":{"docx_footnotes":{}},"handler":"ops-docx-footnote-numbering-qa"}',
            '{"handler":"ops-docx-footnote-numbering-qa","input":{"docx_footnotes":{}}}}',
            '{"handler":"ops-xlsx-circular-ref-dag","input":{"docx_footnotes":{}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_graph_geometry_hamilton_and_cross_product_invariants(self) -> None:
        # Cycle members only (D1 depends on cycle A1<->B1; D1 must NOT be in cycle_cells)
        raw_c, env_c = _wrap({"xlsx_cycle_dag": {"cells": [
            {"cell": "A1", "deps": ["B1"]},
            {"cell": "B1", "deps": ["A1"]},
            {"cell": "D1", "deps": ["B1"]},
        ]}})
        rc = json.loads(RENDER.render(env_c))
        self.assertTrue(rc["has_cycle"])
        self.assertEqual(rc["cycle_cells"], ["A1", "B1"])
        self.assertEqual(CHECK.check_runtime(raw_c, json.dumps(rc)), [])

        # Touching edges do NOT overlap in PDF redaction / tab order
        raw_t, env_t = _wrap({"pdf_redact_scan": {
            "spans": [{"span_id": "s1", "page": 1, "text": "Edge", "x0": 0, "y0": 0, "x1": 50, "y1": 20}],
            "black_rects": [{"rect_id": "r1", "page": 1, "x0": 50, "y0": 0, "x1": 100, "y1": 20}],
        }})
        rt = json.loads(RENDER.render(env_t))
        self.assertTrue(rt["pass_all"])
        self.assertEqual(CHECK.check_runtime(raw_t, json.dumps(rt)), [])

        # Hamilton largest-remainder tie-break (lexicographic dept) and exact tie-out
        raw_h, env_h = _wrap({"lease_sqft_alloc": {
            "common_sqft": 5, "monthly_rent_cents": 100, "monthly_cam_cents": 0,
            "departments": [
                {"dept": "Zulu", "headcount": 1, "dedicated_sqft": 10},
                {"dept": "Alpha", "headcount": 1, "dedicated_sqft": 10},
                {"dept": "Mid", "headcount": 1, "dedicated_sqft": 10},
            ],
        }})
        rh = json.loads(RENDER.render(env_h))
        self.assertEqual([a["common_sqft_share"] for a in rh["allocations"]], [2, 2, 1])
        self.assertEqual([a["monthly_cost_cents"] for a in rh["allocations"]], [34, 33, 33])
        self.assertTrue(rh["cost_tieout_ok"] and rh["sqft_tieout_ok"])
        self.assertEqual(CHECK.check_runtime(raw_h, json.dumps(rh)), [])

        # Exact cross-product boundary for GSA cap (10001 / 4 > 2500 -> False; 10000 / 4 == 2500 -> True)
        raw_g, env_g = _wrap({"catering_perdiem": {
            "headcount": 4, "dietary_counts": {"std": 4},
            "subtotal_cents": 10000, "tax_cents": 0, "tip_cents": 0, "delivery_cents": 0, "gsa_cap_cents": 2500,
        }})
        rg = json.loads(RENDER.render(env_g))
        self.assertTrue(rg["within_gsa_cap"])
        self.assertEqual(CHECK.check_runtime(raw_g, json.dumps(rg)), [])

        # Exact Hamilton weights: largest share (A=5714, rem 2/7) != largest residual (C=1428, rem 4/7)
        raw_p, env_p = _wrap({"pct_sum_qa": {"groups": [{"group_id": "W7", "items": [
            {"item_id": "A", "pct_bp": 5714, "weight": 4},
            {"item_id": "B", "pct_bp": 2857, "weight": 2},
            {"item_id": "C", "pct_bp": 1428, "weight": 1},
        ]}]}})
        rp = json.loads(RENDER.render(env_p))
        g0 = rp["group_results"][0]
        self.assertEqual(g0["adjust_item_id"], "C")
        self.assertEqual(g0["hamilton_target_bp"], {"A": 5714, "B": 2857, "C": 1429})
        self.assertEqual(g0["hamilton_deltas_bp"], {"A": 0, "B": 0, "C": 1})
        self.assertEqual(CHECK.check_runtime(raw_p, json.dumps(rp)), [])

        # Rounded-only negative guard: drift (+8000) > max share (6000) must not suggest a negative adjustment
        raw_ng, env_ng = _wrap({"pct_sum_qa": {"groups": [{"group_id": "OV", "items": [
            {"item_id": "X", "pct_bp": 6000}, {"item_id": "Y", "pct_bp": 6000}, {"item_id": "Z", "pct_bp": 6000},
        ]}]}})
        rng = json.loads(RENDER.render(env_ng))
        self.assertIsNone(rng["group_results"][0]["adjust_item_id"])
        self.assertEqual(CHECK.check_runtime(raw_ng, json.dumps(rng)), [])

        # Excel bounds: XFD1048576 valid; XFD1048577, XFE1, A1:A65 invalid
        raw_okx, env_okx = _wrap({"xlsx_cycle_dag": {"cells": [{"cell": "XFD1048576", "deps": ["A1048576"]}]}})
        self.assertEqual(json.loads(RENDER.render(env_okx))["status"], "valid")
        self.assertEqual(CHECK.check_runtime(raw_okx, RENDER.render(env_okx)), [])
        for bad_c in (
            {"xlsx_cycle_dag": {"cells": [{"cell": "XFD1048577", "deps": []}]}},
            {"xlsx_cycle_dag": {"cells": [{"cell": "XFE1", "deps": []}]}},
            {"xlsx_cycle_dag": {"cells": [{"cell": "B1", "deps": ["A1:A65"]}]}},
            {"doc_fig_tbl_ref": {"captions": [{"kind": ["Figure"], "num": 1}], "references": []}},
            {"doc_fig_tbl_ref": {"captions": [{"kind": "Figure", "num": 1}], "references": [{"kind": {}, "num": 1}]}},
        ):
            rb, eb = _wrap(bad_c)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

        # Exact half-up utilization rounding: 1/3 -> 3333 bp, 2/3 -> 6667 bp, 1/2 -> 5000 bp
        raw_u, env_u = _wrap({"timesheet_util": {
            "ot_threshold_min": 2400,
            "entries": [
                {"employee": "E1", "category": "billable", "minutes": 1},
                {"employee": "E1", "category": "internal", "minutes": 2},
                {"employee": "E2", "category": "billable", "minutes": 2},
                {"employee": "E2", "category": "internal", "minutes": 1},
            ],
        }})
        ru = json.loads(RENDER.render(env_u))
        self.assertEqual([e["billable_bp"] for e in ru["employees"]], [3333, 6667])
        self.assertEqual(CHECK.check_runtime(raw_u, json.dumps(ru)), [])

    def test_adversarial_shapes_and_huge_ints(self) -> None:
        cases = [
            {"xlsx_cycle_dag": [1, 2]},
            {"docx_footnotes": {"markers": [True], "definitions": [1]}},
            {"pct_sum_qa": {"groups": [{"group_id": "G", "items": [{"item_id": "A", "pct_bp": True}]}]}},
            {"catering_perdiem": {"headcount": True, "dietary_counts": {"a": 1}, "subtotal_cents": 10, "tax_cents": 0, "tip_cents": 0, "delivery_cents": 0, "gsa_cap_cents": 100}},
        ]
        for doc in cases:
            raw, env = _wrap(doc)
            out = RENDER.render(env)
            self.assertEqual(json.loads(out)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(raw, out), [])
        huge_raw = '{"docx_footnotes":{"markers":[' + ("9" * 4500) + '],"definitions":[1]}}'
        huge_env = f'{{"handler":"ops-docx-footnote-numbering-qa","input":{huge_raw}}}'
        huge_out = RENDER.render(huge_env)
        self.assertEqual(json.loads(huge_out)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(huge_raw, huge_out), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"docx_footnotes": {"markers": [1, 2], "definitions": [1, 2]}})
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "in.txt"
            outp = Path(td) / "out.txt"
            casep = Path(td) / "case.json"
            inp.write_text(env, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(inp)],
                capture_output=True, text=True, check=True,
            )
            outp.write_text(proc.stdout, encoding="utf-8")
            casep.write_text(json.dumps({"id": "cli1", "input": raw, "expected": json.loads(proc.stdout)}), encoding="utf-8")
            for mode in ("runtime", "grade"):
                cproc = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "check.py"), mode, "--case", str(casep), "--output", str(outp)],
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(cproc.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
