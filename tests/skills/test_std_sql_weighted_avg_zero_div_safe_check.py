import importlib.util
import json
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-sql-weighted-avg-zero-div-safe"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"
TASK_ID = "std-sql-weighted-avg-zero-div-safe"


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TestStandaloneSqlDivSafe(unittest.TestCase):
    def _load(self, name: str) -> list[dict]:
        return [json.loads(ln) for ln in (SKILL_DIR / "evals" / name).read_text(encoding="utf-8").splitlines() if ln.strip()]

    def _checked(self, payload, status="valid"):
        def load(script: Path):
            spec = importlib.util.spec_from_file_location("div1_" + script.stem, script)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        render, check = load(RENDER), load(CHECK)
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        prompt = f"TASK: {TASK_ID}\nBEGIN_DOC\n{raw}\nEND_DOC"
        if status == "unroutable":
            with self.assertRaises(ValueError):
                render.render(prompt)
            self.assertTrue(check.check_runtime(raw, json.dumps(render.DISPATCH[TASK_ID](raw))))
            return None
        result = render.render(prompt)
        obj = json.loads(result)
        self.assertEqual(obj["status"], status)
        self.assertEqual(check.check_runtime(raw, result), [])
        target = next(k for k in obj if k not in {"task_id", "status"})
        obj[target] = None
        self.assertTrue(check.check_runtime(raw, json.dumps(obj)))
        return json.loads(result)

    def test_ratio_boundary_regressions(self):
        for query in (
            "SELECT r FROM t GROUP BY r HAVING (SUM(a)+SUM(b))/COUNT(*) > 1",
            "SELECT * FROM t JOIN u ON (a+b)/c > 1",
            "SELECT CASE (a+b)/c WHEN 1 THEN 0 END FROM t",
            "SELECT ALL (a+b)/c FROM t",
            "SELECT NOT (a)/b FROM t",
            "SELECT * FROM t WHERE a BETWEEN (a+b)/c AND 1",
            "SELECT SUM(a) FILTER (WHERE b>0) / COUNT(*) FROM t",
            "SELECT SUM(a) OVER w / b FROM t",
            "SELECT a::double precision / b FROM t",
            "SELECT CASE WHEN b>0 THEN a ELSE 1 END / b FROM t",
            "SELECT a / CASE WHEN b>0 THEN b ELSE 1 END FROM t",
            "SELECT a / NULLIF(b,2,0) FROM t",
            "SELECT a / b / c FROM t",
            "SELECT a / b ) FROM t",
        ):
            with self.subTest(query=query):
                out = self._checked({"div_audit_sql": query}, "invalid")
                self.assertIn(out["error"], ("UNSUPPORTED_DIVISION", "NOT_A_SELECT_QUERY"))

    def test_ratio_qualifiers_and_preserved_text(self):
        query = "SELECT 'x/y', over.a/over.b AS n, SUM(over.a)/COUNT(*) FROM t over /* x/y */"
        out = self._checked({"div_audit_sql": query})
        self.assertEqual(out["rewrites"], 2)
        self.assertEqual(out["rewritten_sql"],
                         "SELECT 'x/y', CAST(over.a AS DOUBLE PRECISION) / NULLIF(over.b, 0) AS n, "
                         "CAST(SUM(over.a) AS DOUBLE PRECISION) / NULLIF(COUNT(*), 0) FROM t over /* x/y */")
        again = self._checked({"div_audit_sql": out["rewritten_sql"]})
        self.assertEqual(again["rewrites"], 0)
        self.assertEqual(again["rewritten_sql"], out["rewritten_sql"])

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

    def test_runtime_rejects_tampering_and_bad_envelopes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            case = self._load("dev.jsonl")[0]
            cf = tdp / "c.json"
            cf.write_text(json.dumps(case), encoding="utf-8")
            bad = dict(case["expected"])
            bad["rewrites"] = 999
            of = tdp / "bad.json"
            of.write_text(json.dumps(bad), encoding="utf-8")
            c = _run([sys.executable, str(CHECK), "runtime", "--case", str(cf), "--output", str(of)])
            self.assertNotEqual(c.returncode, 0)
            for raw_bad in (
                case["input"],
                f"TASK: {TASK_ID}\nBEGIN_DOC\n{case['input']}\nEND_DOC\nEND_DOC\n",
                f"TASK: std-sql-null-three-valued-audit\nBEGIN_DOC\n{case['input']}\nEND_DOC\n",
            ):
                ef = tdp / "bad.env"
                ef.write_text(raw_bad, encoding="utf-8")
                r = _run([sys.executable, str(RENDER), "--input", str(ef)])
                self.assertNotEqual(r.returncode, 0)

    def test_splits_disjoint_and_manifest_complete(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(mf["fulfills"], [TASK_ID])
        dev = self._load("dev.jsonl")
        held = self._load("heldout.jsonl")
        dev_in = {c["input"].strip() for c in dev}
        held_in = {c["input"].strip() for c in held}
        self.assertEqual(len(dev_in), len(dev))
        self.assertEqual(len(held_in), len(held))
        self.assertTrue(dev_in.isdisjoint(held_in))
        self.assertEqual({c["task_id"] for c in dev}, {TASK_ID})
        self.assertEqual({c["task_id"] for c in held}, {TASK_ID})

    def test_structured_requests_are_lossless_and_fail_closed(self) -> None:
        render = runpy.run_path(str(RENDER))["render"]
        check = runpy.run_path(str(CHECK))["check_runtime"]
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        schema = manifest["output_schema"]
        self.assertEqual(schema["properties"]["task_id"]["enum"], [TASK_ID])
        self.assertFalse(schema["additionalProperties"])
        for case in self._load("dev.jsonl"):
            tid, doc = case["task_id"], case["input"]
            request = '{"task_id":' + json.dumps(tid) + ',"input":' + doc + "}"
            answer = render(request)
            self.assertEqual(json.loads(answer), case["expected"])
            self.assertEqual(check(doc, answer), [])
            self.assertEqual(answer, render('{"input":' + doc + ',"task_id":' + json.dumps(tid) + "}"))
        raw = '{"div_audit_sql":"SELECT a / b FROM t"}'
        msg = '{"task_id":"std-sql-weighted-avg-zero-div-safe","input":' + raw + "}"
        for bad in (
            msg + msg,
            "note " + msg,
            msg + " done",
            msg[:-1] + ',"extra":1}',
            msg[:-1] + ',"input":{}}',
            msg.replace('"div_audit_sql":', '"div_audit_sql":"SELECT 1","div_audit_sql":'),
            msg.replace(raw, json.dumps(raw)),
            msg.replace(raw, "{}"),
            msg.replace(TASK_ID, "std-sql-null-three-valued-audit"),
            msg.replace(raw, "null"),
        ):
            with self.assertRaises(ValueError):
                render(bad)

    def test_division_behavior_and_sqlite_execution(self) -> None:
        for raw in ("{}", '{"div_audit_sql":"","div_audit_sql":""}', '{"null_audit_sql":"SELECT 1"}'):
            self._checked(raw, "unroutable")
        sql_lit = "SELECT $tag$a/b$tag$ AS note /* outer /* inner */ a/b */"
        self.assertEqual(self._checked({"div_audit_sql": sql_lit})["rewritten_sql"], sql_lit)
        out_str = self._checked({"div_audit_sql": "SELECT qty/n AS avg, 'a/b' AS u FROM t"})
        self.assertEqual(out_str["rewrites"], 1)
        self.assertIn("'a/b'", out_str["rewritten_sql"])

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE vals(q INT)")
        query = self._checked({"div_audit_sql": "SELECT SUM(COALESCE(q,0))/COUNT(*) FROM vals"})["rewritten_sql"]
        self.assertIn("NULLIF(COUNT(*)", query)
        self.assertEqual(db.execute(query).fetchone(), (None,))
        db.execute("INSERT INTO vals VALUES(3),(NULL)")
        self.assertEqual(db.execute(query).fetchone(), (1.5,))

        db.execute("CREATE TABLE t(a INT, b INT)")
        db.executemany("INSERT INTO t VALUES (?, ?)", [(7, 2), (6, 0)])
        for expr in ("CAST(a AS INTEGER) / NULLIF(b,0)", "a / ABS (b)", "a / NULLIF (b, 0)"):
            out = self._checked({"div_audit_sql": f"SELECT {expr} FROM t ORDER BY a"})
            self.assertEqual(db.execute(out["rewritten_sql"]).fetchall(), [(None,), (3.5,)])

        prefix = "WITH src AS (SELECT 'UPDATE' AS label FROM t) "
        self._checked({"div_audit_sql": prefix + "SELECT * FROM src"})
        for suffix in ("UPDATE t SET x=3", "INSERT INTO t SELECT * FROM src", "DELETE FROM t"):
            self._checked({"div_audit_sql": prefix + suffix}, "invalid")
        for dml in (
            "UPDATE t SET a = NULL WHERE id IN (SELECT id FROM t)",
            "INSERT INTO t(a) SELECT a FROM t",
            "DELETE FROM t WHERE status = 'SELECT'",
        ):
            self._checked({"div_audit_sql": dml}, "invalid")
        for bad_div in (
            "SELECT a::numeric / b FROM t",
            "SELECT a :: numeric / b FROM t",
            "SELECT a / b::numeric FROM t",
            "SELECT a / b ::real FROM t",
            "SELECT a / b[1] FROM t",
            "SELECT a / b [2] FROM t",
            "SELECT SUM(a) / SUM(b) OVER () FROM t",
            "SELECT a / SUM(b) /* note */ OVER () FROM t",
            "SELECT SUM(a) / COUNT(*) FILTER (WHERE b > 0) FROM t",
            "SELECT a / NULLIF(b,1) FROM t",
        ):
            self._checked({"div_audit_sql": bad_div}, "invalid")
        r_nullif = self._checked({"div_audit_sql": "SELECT clicks / NULLIF(impressions, 0) AS ctr FROM ads"})
        self.assertEqual(r_nullif["rewrites"], 1)
        self.assertEqual(r_nullif["rewritten_sql"], "SELECT CAST(clicks AS DOUBLE PRECISION) / NULLIF(impressions, 0) AS ctr FROM ads")
        r_already = self._checked({"div_audit_sql": "SELECT CAST(clicks AS DOUBLE PRECISION) / NULLIF(impressions, 0) FROM ads"})
        self.assertEqual(r_already["rewrites"], 0)

    def test_pr303_r1_review_regressions_and_idempotency(self) -> None:
        # spec-standards-F1: half-safe numerator already CAST to DOUBLE PRECISION must not double-wrap
        half = self._checked({"div_audit_sql": "SELECT CAST(SUM(clicks) AS DOUBLE PRECISION) / impressions FROM ads"})
        self.assertEqual(half["rewrites"], 1)
        self.assertEqual(
            half["rewritten_sql"],
            "SELECT CAST(SUM(clicks) AS DOUBLE PRECISION) / NULLIF(impressions, 0) FROM ads",
        )
        half_again = self._checked({"div_audit_sql": half["rewritten_sql"]})
        self.assertEqual(half_again["rewrites"], 0)
        self.assertEqual(half_again["rewritten_sql"], half["rewritten_sql"])

        # spec-standards-F2 + security-blast-F2: unmatched ')' in WITH must return identical NOT_A_SELECT_QUERY
        for bad_with in (
            "WITH x AS (SELECT 1)) SELECT 1",
            "WITH a AS (SELECT 1)) SELECT 1",
            "WITH a AS (SELECT 1) SELECT 1)",
            "WITH a AS (SELECT 1 SELECT 1",
        ):
            out = self._checked({"div_audit_sql": bad_with}, "invalid")
            self.assertEqual(out["error"], "NOT_A_SELECT_QUERY", bad_with)

        # spec-standards-F3: numerator NULLIF with non-zero sentinel allowed; denominator non-zero still rejected
        num_nullif = self._checked({"div_audit_sql": "SELECT NULLIF(score, -1) / attempts FROM exams"})
        self.assertEqual(num_nullif["rewrites"], 1)
        self.assertEqual(
            num_nullif["rewritten_sql"],
            "SELECT CAST(NULLIF(score, -1) AS DOUBLE PRECISION) / NULLIF(attempts, 0) FROM exams",
        )
        num_nullif_again = self._checked({"div_audit_sql": num_nullif["rewritten_sql"]})
        self.assertEqual(num_nullif_again["rewrites"], 0)
        self.assertEqual(
            self._checked({"div_audit_sql": "SELECT score / NULLIF(attempts, -1) FROM exams"}, "invalid")["error"],
            "UNSUPPORTED_DIVISION",
        )
        self.assertEqual(
            self._checked({"div_audit_sql": "SELECT NULLIF(score) / attempts FROM exams"}, "invalid")["error"],
            "UNSUPPORTED_DIVISION",
        )

        # security-blast-F1: '#' operator in code accepted consistently; quoted literal inside operand rejected consistently
        hash_op = self._checked({"div_audit_sql": "SELECT SUM(a # b) / c FROM t"})
        self.assertEqual(hash_op["rewrites"], 1)
        self.assertEqual(
            hash_op["rewritten_sql"],
            "SELECT CAST(SUM(a # b) AS DOUBLE PRECISION) / NULLIF(c, 0) FROM t",
        )
        quoted_in_op = self._checked({"div_audit_sql": "SELECT SUM(COALESCE(a, '0')) / b FROM t"}, "invalid")
        self.assertEqual(quoted_in_op["error"], "UNSUPPORTED_DIVISION")
        nul_in_sql = self._checked({"div_audit_sql": "SELECT a\x00 / b FROM t"}, "invalid")
        self.assertEqual(nul_in_sql["error"], "UNSUPPORTED_DIVISION")

        # architect-F1: strict idempotency on 1-nested-call inputs (numerator & denominator), while non-wrapper 2-nested stays rejected
        for nested_q in (
            "SELECT SUM(COALESCE(q,0))/COUNT(*) FROM vals",
            "SELECT a / COALESCE(SUM(b), 0) FROM t",
            "SELECT SUM(COALESCE(a, 0)) / COALESCE(SUM(b), 0) FROM t",
        ):
            first = self._checked({"div_audit_sql": nested_q})
            self.assertEqual(first["rewrites"], 1, nested_q)
            second = self._checked({"div_audit_sql": first["rewritten_sql"]})
            self.assertEqual(second["rewrites"], 0, nested_q)
            self.assertEqual(second["rewritten_sql"], first["rewritten_sql"], nested_q)

        for over_nested in (
            "SELECT SUM(ABS(COALESCE(a, 0))) / b FROM t",
            "SELECT a / SUM(ABS(COALESCE(b, 0))) FROM t",
            "SELECT CAST(SUM(ABS(COALESCE(a, 0))) AS DOUBLE PRECISION) / b FROM t",
            "SELECT CAST(SUM(COALESCE(a, 0)) AS INTEGER) / b FROM t",
        ):
            out = self._checked({"div_audit_sql": over_nested}, "invalid")
            self.assertEqual(out["error"], "UNSUPPORTED_DIVISION", over_nested)

        # SQLite execution proof for in-scope rewritten queries including NULLIF(score, -1) and nested idempotent pass
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE exams(score INT, attempts INT)")
        db.executemany("INSERT INTO exams VALUES (?, ?)", [(90, 4), (-1, 2), (50, 0)])
        q_exec = self._checked({"div_audit_sql": "SELECT NULLIF(score, -1) / attempts FROM exams ORDER BY attempts DESC"})["rewritten_sql"]
        self.assertEqual(db.execute(q_exec).fetchall(), [(22.5,), (None,), (None,)])


if __name__ == "__main__":
    unittest.main()
