"""Unit tests for ops-csv-pivot-spec-tieout (15 office operations standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "ops-csv-pivot-spec-tieout"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("ops15c_render", SKILL / "scripts" / "render.py")
CHECK = _load("ops15c_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, json.dumps({"handler": tid, "input": doc}, separators=(",", ":"))


class TestOpsCsvPivotSpecTieout(unittest.TestCase):
    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 66)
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
            bad["task_id"] = "ops-xlsx-merged-cell-unfill" if exp["task_id"] != "ops-xlsx-merged-cell-unfill" else "ops-csv-pivot-spec-tieout"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
        for bad_env in (
            "garbage",
            "{}",
            '{"handler":"ops-xlsx-merged-cell-unfill"}',
            '{"handler":"ops-xlsx-merged-cell-unfill","input":{"merged_unfill":{}},"extra":1}',
            '{"handler":"ops-xlsx-merged-cell-unfill","input":{"merged_unfill":{}},"handler":"ops-xlsx-merged-cell-unfill"}',
            '{"handler":"ops-xlsx-merged-cell-unfill","input":{"merged_unfill":{}}}}',
            '{"handler":"ops-csv-pivot-spec-tieout","input":{"merged_unfill":{}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_domain_and_boundary_invariants(self) -> None:
        # 13-month KPI series verifies YoY and TTM exactness
        periods = [{"ym": f"2025-{m:02d}", "value": 100} for m in range(1, 13)] + [{"ym": "2026-01", "value": 150}]
        raw_k, env_k = _wrap({"kpi_mom_yoy": {"periods": periods}})
        rk = json.loads(RENDER.render(env_k))
        self.assertEqual(rk["series"][11]["ttm_sum"], 1200)
        self.assertIsNone(rk["series"][11]["yoy_bp"])
        self.assertEqual(rk["series"][12]["yoy_bp"], 5000)
        self.assertEqual(rk["series"][12]["ttm_sum"], 1250)
        self.assertEqual(CHECK.check_runtime(raw_k, json.dumps(rk)), [])

        # Exact half-up FX tie: 1001 * 0.50 = 500.5 -> 501
        raw_f, env_f = _wrap({"expense_fx_conv": {
            "rates": [{"date": "2026-05-01", "currency": "EUR", "usd_per_unit": "0.5"}],
            "expenses": [{"expense_id": "E1", "date": "2026-05-01", "currency": "EUR", "minor_units": 1001}],
        }})
        self.assertEqual(json.loads(RENDER.render(env_f))["converted"][0]["usd_cents"], 501)
        self.assertEqual(CHECK.check_runtime(raw_f, RENDER.render(env_f)), [])

        # Unhashable & bool & 4500-digit int safety
        for bad_doc in (
            {"visitor_log_qa": {"curfew_min": 1000, "events": [{"event_id": "e1", "badge_id": "B1", "kind": ["in"], "minute": 10}]}},
            {"csv_pivot_tieout": {"rows": [{"row_key": "A", "col_key": "B", "amount_cents": True}]}},
            {"xlsx_cond_fmt": {"rules": [{"rule_id": "R1", "priority": 1, "range": "A1:A65", "stop_if_true": True}]}},
        ):
            rb, eb = _wrap(bad_doc)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])
        huge_raw = '{"csv_pivot_tieout":{"rows":[{"row_key":"A","col_key":"B","amount_cents":' + ("9" * 4500) + '}]}}'
        huge_env = f'{{"handler":"ops-csv-pivot-spec-tieout","input":{huge_raw}}}'
        huge_out = RENDER.render(huge_env)
        self.assertEqual(json.loads(huge_out)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(huge_raw, huge_out), [])

    def test_delimiters_fx_exponents_hierarchy_and_optional_modes(self) -> None:
        # Composite delimiter rejections
        for bad_doc in (
            {"csv_pivot_tieout": {"rows": [{"row_key": "a|b", "col_key": "c", "amount_cents": 1}, {"row_key": "a", "col_key": "b|c", "amount_cents": 2}]}},
            {"xlsx_cond_fmt": {"rules": [{"rule_id": "a|b", "priority": 1, "range": "A1:B2", "stop_if_true": True}]}},
            {"lms_comp_qa": {"as_of_date": "2026-06-01", "courses": [{"course_id": "c:1", "due_after_hire_days": 10, "valid_days": 365}], "employees": [{"emp_id": "E1", "dept": "Ops", "hire_date": "2025-01-01"}], "completions": []}},
            {"lms_comp_qa": {"as_of_date": "2026-06-01", "courses": [{"course_id": "C1", "due_after_hire_days": 10, "valid_days": 365}], "employees": [{"emp_id": "e:1", "dept": "Ops", "hire_date": "2025-01-01"}], "completions": []}},
        ):
            rb, eb = _wrap(bad_doc)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

        # Pivot include_stats counts & exact rational averages (fractional & negative)
        raw_p, env_p = _wrap({"csv_pivot_tieout": {
            "include_stats": True,
            "rows": [
                {"row_key": "A", "col_key": "X", "amount_cents": 1},
                {"row_key": "A", "col_key": "X", "amount_cents": 2},
                {"row_key": "B", "col_key": "X", "amount_cents": -4},
            ],
        }})
        rp = json.loads(RENDER.render(env_p))
        self.assertEqual(rp["cell_counts"], {"A|X": 2, "B|X": 1})
        self.assertEqual(rp["cell_avgs_cents"], {"A|X": "3/2", "B|X": "-4"})
        self.assertEqual(rp["row_avgs_cents"], {"A": "3/2", "B": "-4"})
        self.assertEqual(rp["col_avgs_cents"], {"X": "-1/3"})
        self.assertEqual(rp["grand_avg_cents"], "-1/3")
        self.assertEqual(CHECK.check_runtime(raw_p, json.dumps(rp)), [])

        # FX ISO-4217 exponents (JPY=0, KWD=3) and USD rate=1 enforcement
        raw_fx, env_fx = _wrap({"expense_fx_conv": {
            "rates": [
                {"date": "2026-07-01", "currency": "USD", "usd_per_unit": "1"},
                {"date": "2026-07-01", "currency": "JPY", "usd_per_unit": "0.01"},
                {"date": "2026-07-01", "currency": "KWD", "usd_per_unit": "3"},
            ],
            "expenses": [
                {"expense_id": "E1", "date": "2026-07-01", "currency": "JPY", "minor_units": 1000},
                {"expense_id": "E2", "date": "2026-07-01", "currency": "KWD", "minor_units": 1000},
            ],
        }})
        rfx = json.loads(RENDER.render(env_fx))
        self.assertEqual(rfx["converted"], [{"expense_id": "E1", "usd_cents": 1000}, {"expense_id": "E2", "usd_cents": 300}])
        self.assertEqual(rfx["total_usd_cents"], 1300)
        self.assertEqual(CHECK.check_runtime(raw_fx, json.dumps(rfx)), [])
        for bad_fx in (
            {"expense_fx_conv": {"rates": [{"date": "2026-07-01", "currency": "ZZZ", "usd_per_unit": "1"}], "expenses": [{"expense_id": "E1", "date": "2026-07-01", "currency": "ZZZ", "minor_units": 10}]}},
            {"expense_fx_conv": {"rates": [{"date": "2026-07-01", "currency": "USD", "usd_per_unit": "2"}], "expenses": [{"expense_id": "E1", "date": "2026-07-01", "currency": "USD", "minor_units": 10}]}},
        ):
            rb, eb = _wrap(bad_fx)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

        # Merged unfill hierarchical reset vs independent mode
        raw_hu, env_hu = _wrap({"merged_unfill": {
            "hierarchical": True, "fill_cols": [0, 1],
            "rows": [["North", "Detroit", 1], ["South", None, 2]],
        }})
        ohu = RENDER.render(env_hu)
        self.assertEqual(json.loads(ohu)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(raw_hu, ohu), [])

        raw_hu2, env_hu2 = _wrap({"merged_unfill": {
            "hierarchical": True, "fill_cols": [1, 0],
            "rows": [["Detroit", "North", 1], [None, "South", 2]],
        }})
        ohu2 = RENDER.render(env_hu2)
        self.assertEqual(json.loads(ohu2)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(raw_hu2, ohu2), [])

        # Optional archive expiry dates & handbook effective dates + non-bool rejection
        raw_ar, env_ar = _wrap({"archive_retent": {
            "include_expiry_dates": True, "as_of_date": "2024-03-05",
            "retention_days": {"C": 2},
            "documents": [{"doc_id": "D1", "doc_class": "C", "created_date": "2024-02-28", "legal_hold": True}],
        }})
        rar = json.loads(RENDER.render(env_ar))
        self.assertEqual(rar["expiry_dates"], {"D1": "2024-03-01"})
        self.assertEqual(CHECK.check_runtime(raw_ar, json.dumps(rar)), [])

        raw_hb, env_hb = _wrap({"handbook_diff": {
            "include_dates": True,
            "old_sections": [{"section_id": "A", "effective_date": "2025-01-01", "value_num": 1}],
            "new_sections": [{"section_id": "A", "effective_date": "2026-01-01", "value_num": 2}, {"section_id": "B", "effective_date": "2026-02-01", "value_num": 3}],
        }})
        rhb = json.loads(RENDER.render(env_hb))
        self.assertEqual(rhb["added_effective_dates"], {"B": "2026-02-01"})
        self.assertEqual(rhb["modified_sections"][0]["old_effective_date"], "2025-01-01")
        self.assertEqual(rhb["modified_sections"][0]["new_effective_date"], "2026-01-01")
        self.assertEqual(CHECK.check_runtime(raw_hb, json.dumps(rhb)), [])

        for bad_opt in (
            {"csv_pivot_tieout": {"include_stats": 1, "rows": [{"row_key": "A", "col_key": "B", "amount_cents": 1}]}},
            {"merged_unfill": {"hierarchical": "yes", "fill_cols": [0], "rows": [["A", 1]]}},
            {"archive_retent": {"include_expiry_dates": None, "as_of_date": "2026-01-01", "retention_days": {"C": 1}, "documents": [{"doc_id": "D1", "doc_class": "C", "created_date": "2026-01-01", "legal_hold": False}]}},
            {"handbook_diff": {"include_dates": "true", "old_sections": [{"section_id": "A", "effective_date": "2026-01-01", "value_num": 1}], "new_sections": [{"section_id": "A", "effective_date": "2026-01-01", "value_num": 1}]}},
        ):
            rb, eb = _wrap(bad_opt)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"merged_unfill": {"fill_cols": [0], "rows": [["A", 1], ["", 2]]}})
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
