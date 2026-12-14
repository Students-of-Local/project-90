import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-sql-postgres-explain-json-diff"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TestSuite19SqlEngineeringStandards(unittest.TestCase):
    def _load(self, name: str) -> list[dict]:
        return [json.loads(ln) for ln in (SKILL_DIR / "evals" / name).read_text(encoding="utf-8").splitlines() if ln.strip()]

    def test_all_cases_cli_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            for split in ("dev.jsonl", "heldout.jsonl"):
                for case in self._load(split):
                    env_file = tdp / f"{case['id']}.env"
                    env_file.write_text(f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n", encoding="utf-8")
                    r = _run([sys.executable, str(RENDER), "--input", str(env_file)])
                    self.assertEqual(r.returncode, 0, f"{case['id']}: {r.stdout} {r.stderr}")
                    out_file = tdp / f"{case['id']}.out"
                    out_file.write_text(r.stdout, encoding="utf-8")
                    case_file = tdp / f"{case['id']}.case.json"
                    case_file.write_text(json.dumps(case), encoding="utf-8")
                    for mode in ("runtime", "grade"):
                        c = _run([sys.executable, str(CHECK), mode, "--case", str(case_file), "--output", str(out_file)])
                        self.assertEqual(c.returncode, 0, f"{case['id']} {mode}: {c.stdout}")

    def test_sqlite_strict_ddl_executes_in_sqlite3(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            for case in self._load(split):
                if case["task_id"] == "std-sql-sqlite-strict-table-ddl" and case["expected"]["status"] == "valid":
                    con = sqlite3.connect(":memory:")
                    try:
                        con.execute("PRAGMA foreign_keys = OFF;")
                        con.execute(case["expected"]["strict_ddl"])
                    finally:
                        con.close()

    def test_sql_lexer_constraints_and_edge_cases(self) -> None:
        sys.path.insert(0, str(SKILL_DIR / "scripts"))
        try:
            import render  # type: ignore

            # Inclusive nested plan hits, reject null Plans and fractional blocks
            p_ok = render._t_explain_diff(json.dumps({
                "plan_before": {"Execution Time": 1.0, "Plan": {"Node Type": "Aggregate", "Shared Hit Blocks": 0, "Plans": []}},
                "plan_after": {"Execution Time": 1.0, "Plan": {"Node Type": "Aggregate", "Shared Hit Blocks": 6, "Plans": [{"Node Type": "Seq Scan", "Relation Name": "t", "Shared Hit Blocks": 6}]}},
            }))
            self.assertEqual(p_ok["shared_hit_blocks_delta"], 6)
            p_null = render._t_explain_diff(json.dumps({
                "plan_before": {"Execution Time": 1.0, "Plan": {"Node Type": "Aggregate", "Plans": []}},
                "plan_after": {"Execution Time": 1.0, "Plan": {"Node Type": "Aggregate", "Plans": None}},
            }))
            self.assertEqual(p_null["status"], "invalid")

            # Comments stripped, duplicate declarations rejected, 3-tx deadlock cycle caught
            dep_c = render._t_dep_order(json.dumps({"dep_ddl": "-- CREATE TABLE ghost (c INT);\nCREATE TABLE real_t (id INT);"}))
            self.assertEqual(dep_c["create_order"], ["real_t"])
            dep_dup = render._t_dep_order(json.dumps({"dep_ddl": "CREATE TABLE t (x INT); CREATE TABLE t (y INT);"}))
            self.assertEqual(dep_dup["status"], "invalid")
            dlk3 = render._t_deadlock(json.dumps({"tx_blocks": ["UPDATE a SET x=1; UPDATE b SET x=1;", "UPDATE b SET x=1; UPDATE c SET x=1;", "UPDATE c SET x=1; UPDATE a SET x=1;"]}))
            self.assertTrue(dlk3["deadlock_risk"])

            # SELECT * with JOIN ON, USING, comma-join verified in live sqlite3
            schema = "CREATE TABLE a(id INT, val TEXT); CREATE TABLE b(id INT, label TEXT);"
            for q in ("SELECT * FROM a JOIN b ON a.id=b.id", "SELECT * FROM a LEFT JOIN b USING(id)", "SELECT * FROM a,b"):
                res = render._t_star_expand(json.dumps({"schema_ddl": schema, "star_sql": q}))
                self.assertEqual(res["status"], "valid")
                con = sqlite3.connect(":memory:")
                try:
                    con.executescript(schema)
                    self.assertEqual([d[0] for d in con.execute(q).description], [d[0] for d in con.execute(res["expanded_sql"]).description])
                finally:
                    con.close()

            # SQLite STRICT preserves FK, composite PK, CHECK, UNIQUE
            for tc in ("FOREIGN KEY (qty) REFERENCES parent(id)", "PRIMARY KEY (id, qty)", "CHECK (qty >= 0)", "UNIQUE (id, qty)"):
                res = render._t_sqlite_strict(json.dumps({"sqlite_loose_ddl": f"CREATE TABLE t(id INTEGER, qty INTEGER, {tc});"}))
                self.assertEqual(res["status"], "valid")
                con = sqlite3.connect(":memory:")
                try:
                    con.execute("CREATE TABLE parent(id INTEGER PRIMARY KEY)")
                    con.execute(res["strict_ddl"])
                finally:
                    con.close()

            # String literals untouched, compact a=NULL -> a IS NULL, TIMESTAMP(3) WITH TIME ZONE clean, reverse_angle clean
            self.assertEqual(render._t_null_audit(json.dumps({"null_audit_sql": "SELECT 'x=NULL' AS s"}))["rewritten_sql"], "SELECT 'x=NULL' AS s")
            self.assertIn("a IS NULL", render._t_null_audit(json.dumps({"null_audit_sql": "SELECT * FROM x WHERE a=NULL"}))["rewritten_sql"])
            self.assertFalse(render._t_money_fix(json.dumps({"money_audit_sql": "CREATE TABLE t(reverse_angle REAL);"}))["flagged_columns"])
            self.assertFalse(render._t_tz_audit(json.dumps({"tz_audit_sql": "CREATE TABLE t(c TIMESTAMP(3) WITH TIME ZONE);"}))["has_tz_issues"])
            div_res = render._t_div_safe(json.dumps({"div_audit_sql": "SELECT qty/n AS avg, 'a/b' AS u FROM t"}))
            self.assertEqual(div_res["rewrites"], 1)
            self.assertIn("'a/b'", div_res["rewritten_sql"])
        finally:
            sys.path.pop(0)

    def test_runtime_rejects_tampering_and_bad_envelopes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            case = self._load("dev.jsonl")[0]
            cf = tdp / "c.json"
            cf.write_text(json.dumps(case), encoding="utf-8")
            bad = dict(case["expected"])
            bad["total_time_ms_delta"] = 9999.0
            of = tdp / "bad.json"
            of.write_text(json.dumps(bad), encoding="utf-8")
            c = _run([sys.executable, str(CHECK), "runtime", "--case", str(cf), "--output", str(of)])
            self.assertNotEqual(c.returncode, 0)
            for raw_bad in (
                case["input"],
                f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\nEND_DOC\n",
                f"TASK: std-sql-null-three-valued-audit\nBEGIN_DOC\n{case['input']}\nEND_DOC\n",
            ):
                ef = tdp / "bad.env"
                ef.write_text(raw_bad, encoding="utf-8")
                r = _run([sys.executable, str(RENDER), "--input", str(ef)])
                self.assertNotEqual(r.returncode, 0)

    def test_splits_disjoint_and_manifest_complete(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(mf["fulfills"]), 16)
        dev = self._load("dev.jsonl")
        held = self._load("heldout.jsonl")
        dev_in = {c["input"].strip() for c in dev}
        held_in = {c["input"].strip() for c in held}
        self.assertEqual(len(dev_in), len(dev))
        self.assertEqual(len(held_in), len(held))
        self.assertTrue(dev_in.isdisjoint(held_in))
        self.assertEqual({c["task_id"] for c in dev}, set(mf["fulfills"]))
        self.assertEqual({c["task_id"] for c in held}, set(mf["fulfills"]))


if __name__ == "__main__":
    unittest.main()
