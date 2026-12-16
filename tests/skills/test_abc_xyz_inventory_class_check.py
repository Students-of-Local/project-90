"""Unit tests for abc-xyz-inventory-class (4 supply-chain-logistics inventory standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "abc-xyz-inventory-class"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("inv4_render", SKILL / "scripts" / "render.py")
CHECK = _load("inv4_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, json.dumps({"handler": tid, "input": doc}, separators=(",", ":"))


class TestInventoryLogisticsSuite(unittest.TestCase):
    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 20)
        self.assertEqual(len(ho), 24)
        seen: set[str] = set()
        for row in dev + ho:
            raw = row["input"]
            self.assertNotIn(raw, seen)
            seen.add(raw)
            doc = json.loads(raw)
            tid = CHECK.KEY_TO_TASK[next(iter(doc))]
            self.assertEqual(row["task_id"], tid)
            env = f'{{"handler":"{tid}","input":{raw}}}'
            out = RENDER.render(env)
            self.assertEqual(CHECK.check_runtime(raw, out), [], row["id"])
            self.assertEqual(CHECK.check_grade(row, out), [], row["id"])

    def test_mutations_and_strict_envelope_rejections(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        for row in dev:
            raw = row["input"]
            exp = dict(row["expected"])
            bad = dict(exp)
            bad["task_id"] = "warehouse-slotting-velocity" if exp["task_id"] != "warehouse-slotting-velocity" else "abc-xyz-inventory-class"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
        for bad_env in (
            "garbage",
            "{}",
            '{"handler":"abc-xyz-inventory-class"}',
            '{"handler":"abc-xyz-inventory-class","input":{"abc_xyz":{}},"extra":1}',
            '{"handler":"abc-xyz-inventory-class","input":{"abc_xyz":{}},"handler":"abc-xyz-inventory-class"}',
            '{"handler":"abc-xyz-inventory-class","input":{"abc_xyz":{}}}}',
            '{"handler":"cold-chain-temp-audit","input":{"abc_xyz":{}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_csv_quotes_exact_decimals_and_shape_precedence(self) -> None:
        # 1. Exact CSV decimal precision past IEEE-754 float64 (2500.0000000000000001 > 2500 -> Y)
        raw, env = _wrap({"abc_xyz": {"skus_csv": "id,spend_cents,cv_bp\ns1,1000,2500.0000000000000001\n"}})
        out = RENDER.render(env)
        self.assertEqual(json.loads(out)["rows"][0]["xyz"], "Y")
        self.assertEqual(CHECK.check_runtime(raw, out), [])

        # 2. Quoted embedded LF & CRLF roundtrip verbatim in CSV adapters
        for tag in ("A\nB", "A\r\nB", 'x,y"q'):
            raw_j, env_j = _wrap({"abc_xyz": {"skus": [{"id": tag, "spend_cents": 500, "cv_bp": 1250.5}]}})
            q_tag = '"' + tag.replace('"', '""') + '"'
            raw_c, env_c = _wrap({"abc_xyz": {"skus_csv": f"id,spend_cents,cv_bp\r\n{q_tag},500,1250.5\r\n"}})
            self.assertEqual(RENDER.render(env_j), RENDER.render(env_c))
            self.assertEqual(CHECK.check_runtime(raw_c, RENDER.render(env_c)), [])

        # 3. Simultaneously invalid multi-table / scalar+CSV pairs keep shape-first precedence + stray quote/bare CR/exp DoS
        for bad_doc, exp_err in (
            ({"warehouse_slot": {"skus": [], "bins_csv": "x\ny"}}, "bad_shape"),
            ({"warehouse_slot": {"skus_csv": '"', "bins_csv": "x\ny"}}, "bad_shape"),
            ({"cold_chain": {"min_c": 10, "max_c": 2, "end_minute": 0, "readings_csv": "x\ny"}}, "bad_shape"),
            ({"landed_cost": {"basis": "bad", "freight_cents": -1, "items_csv": "x\ny"}}, "bad_shape"),
            ({"abc_xyz": {"skus_csv": 'id,spend_cents,cv_bp\na"b,100,100'}}, "bad_value"),
            ({"abc_xyz": {"skus_csv": "id,spend_cents,cv_bp\na\rb,100,100"}}, "bad_value"),
            ({"abc_xyz": {"skus_csv": "id,spend_cents,cv_bp\ns1,100,1e9999999"}}, "bad_value"),
        ):
            rb, eb = _wrap(bad_doc)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["error"], exp_err)
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"abc_xyz": {"skus": [{"id": "s1", "spend_cents": 1000, "cv_bp": 2000}]}})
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
