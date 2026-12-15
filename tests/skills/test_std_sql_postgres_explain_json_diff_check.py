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
        import importlib.util

        spec = importlib.util.spec_from_file_location("suite19_renderer", RENDER)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        render = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(render)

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
        self.assertEqual(len(mf["fulfills"]), 15)
        dev = self._load("dev.jsonl")
        held = self._load("heldout.jsonl")
        dev_in = {c["input"].strip() for c in dev}
        held_in = {c["input"].strip() for c in held}
        self.assertEqual(len(dev_in), len(dev))
        self.assertEqual(len(held_in), len(held))
        self.assertTrue(dev_in.isdisjoint(held_in))
        self.assertEqual({c["task_id"] for c in dev}, set(mf["fulfills"]))
        self.assertEqual({c["task_id"] for c in held}, set(mf["fulfills"]))


    def _checked(self, index, payload, status="valid"):
        import importlib.util

        def load(script):
            spec = importlib.util.spec_from_file_location("suite19_" + script.stem, script)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        render, check = load(RENDER), load(CHECK)
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        task = json.loads((SKILL_DIR / "manifest.json").read_text())["fulfills"][index]
        prompt = f"TASK: {task}\nBEGIN_DOC\n{raw}\nEND_DOC"
        if status == "unroutable":
            with self.assertRaises(ValueError):
                render.render(prompt)
            self.assertTrue(check.check_runtime(raw, json.dumps(render.DISPATCH[task](raw))))
            return
        result = render.render(prompt)
        obj = json.loads(result)
        self.assertEqual(obj["status"], status)
        self.assertEqual(check.check_runtime(raw, result), [])
        target = next(k for k in obj if k not in {"task_id", "status"})
        obj[target] = None
        self.assertTrue(check.check_runtime(raw, json.dumps(obj)))
        return json.loads(result)

    def test_reject_missing_and_ambiguous_routes(self):
        for raw in ("{}", '{"dep_ddl":"","dep_ddl":""}', '{"dep_ddl":"","tx_blocks":[]}', '{"div_audit_sql":"SELECT a/b FROM t"}'):
            self._checked(1, raw, "unroutable")

    def test_sqlite_rows_survive_expansion(self):
        schema = "CREATE TABLE a(id INTEGER, x TEXT); CREATE TABLE b(id INTEGER, y TEXT);"
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript(schema + "INSERT INTO a VALUES(1,'a'),(2,'b'); INSERT INTO b VALUES(2,'c'),(3,'d');")
        for kind in ("LEFT", "RIGHT", "FULL"):
            sql = f"SELECT DISTINCT * FROM a {kind} JOIN b USING(id) ORDER BY id"
            rew = self._checked(4, {"schema_ddl": schema, "star_sql": sql})["expanded_sql"]
            self.assertNotIn("*", rew)
            if kind == "LEFT" or sqlite3.sqlite_version_info >= (3, 39, 0):
                self.assertEqual(db.execute(rew).fetchall(), db.execute(sql).fetchall())
        for kind in ("RIGHT", "FULL"):
            sql = f"SELECT a.*, b.* FROM a {kind} JOIN b USING(id) ORDER BY id"
            # On the right-only row SQLite 3.53 returns 3 for a.id and 3.54 returns NULL.
            result = self._checked(4, {"schema_ddl": schema, "star_sql": sql}, "invalid")
            self.assertEqual(result["error"], "UNSUPPORTED_PROJECTION")
            if sqlite3.sqlite_version_info >= (3, 39, 0):
                unmatched = [row for row in db.execute(sql) if row[2] == 3]
                self.assertIn(unmatched, [[(3, None, 3, "d")], [(None, None, 3, "d")]])
        for kind in ("INNER", "LEFT", "RIGHT", "FULL"):
            if kind in ("RIGHT", "FULL") and sqlite3.sqlite_version_info < (3, 39, 0):
                continue
            for projection, condition in [
                ("a.*, b.*", "ON a.id=b.id"),
                ("b.*", "USING(id)"),
                ("*" if kind in ("RIGHT", "FULL") else "a.*, b.*", "USING(id)"),
            ]:
                sql = f"SELECT {projection} FROM a {kind} JOIN b {condition} ORDER BY coalesce(a.id,b.id)"
                actual = self._checked(4, {"schema_ddl": schema, "star_sql": sql})["expanded_sql"]
                self.assertNotIn("*", actual)
                self.assertEqual(db.execute(actual).fetchall(), db.execute(sql).fetchall())
        for join in ("RiGhT /* join */ OUTER", "FULL OUTER"):
            sql = f"SELECT r.*, L.* FROM a AS l {join} JOIN b r USING (id)"
            result = self._checked(4, {"schema_ddl": schema, "star_sql": sql}, "invalid")
            self.assertEqual(result["error"], "UNSUPPORTED_PROJECTION")
        ddl = "CREATE TABLE IF NOT EXISTS t(k TEXT PRIMARY KEY, v INTEGER\nNOT NULL) WITHOUT ROWID;"
        strict = self._checked(7, {"sqlite_loose_ddl": ddl})["strict_ddl"]
        db.execute(strict)
        db.execute(strict)
        self.assertEqual(db.execute("PRAGMA table_list('t')").fetchone()[4:6], (1, 1))
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO t VALUES ('key', NULL)")

    def test_sql_structure_ignores_text(self):
        for i, key, literal in [(12, "null", "x=NULL"), (13, "money", "price FLOAT"),
                                (14, "tz", "CURRENT_DATE")]:
            sql = "SELECT $tag$" + literal + "$tag$ AS note /* outer /* inner */ " + literal + " */"
            self.assertEqual(self._checked(i, {key + "_audit_sql": sql})["rewritten_sql"], sql)
        d = self._checked(3, {"tx_blocks": ["SELECT 'UPDATE x SET a=1; UPDATE y SET a=2;';",
                                           "UPDATE y SET a=2; UPDATE x SET a=1;"]})
        self.assertFalse(d["deadlock_risk"])
        ddl = "CREATE TABLE t(x TEXT DEFAULT 'NOT NULL');"
        self.assertTrue(self._checked(5, {"arrow_ddl": ddl})["fields"][0]["nullable"])
        self.assertIn("Option<", self._checked(6, {"rust_ddl": ddl})["fields"][0]["rust_type"])
        self.assertEqual(self._checked(2, {"fk_audit_ddl": "CREATE TABLE t(x TEXT DEFAULT 'REFERENCES a(id)');"})["unindexed_fks"], [])

    def test_range_precision_and_name_collisions(self):
        raw = '{"check_rules":[{"kind":"range","column":"n","min":0.1000000000000000000001}]}'
        self.assertIn("0.1000000000000000000001", self._checked(8, raw)["constraints"][0])
        self._checked(8, raw.replace("}]}", ',"max":0.1}]}'), "invalid")
        self._checked(11, {"index_predicates": [{"table": name, "column": "t", "op": "@>"} for name in ("a", "A")]}, "invalid")
        self._checked(9, {"partition_spec": {"table": "t"*60, "pk": "id", "partition_key": "ts",
                                               "start_month": "2026-01", "months": 2}}, "invalid")
        policy = self._checked(10, {"rls_spec": {"ddl": "CREATE TABLE docs.t(tenant_id INT);", "tenant_column": "tenant_id"}})
        self.assertIn("CREATE POLICY t_tenant_isolation ON docs.t", policy["statements"][2])

    def test_rewrites_preserve_type_modifiers(self):
        ts = self._checked(14, {"tz_audit_sql": "CREATE TABLE t(ts TIMESTAMP(3) WITHOUT TIME ZONE);"})
        self.assertIn("TIMESTAMPTZ(3)", ts["rewritten_sql"])
        money = self._checked(13, {"money_audit_sql": "CREATE TABLE t(price FLOAT(24));"})
        self.assertEqual(money["rewritten_sql"], "CREATE TABLE t(price DECIMAL(18,2));")


    def test_preserved_projection_literals_and_cte_statement_kinds(self):
        sql = "SELECT 'FROM, JOIN' AS label, t.* FROM t"
        out = self._checked(4, {"schema_ddl": "CREATE TABLE t(x INT);", "star_sql": sql})
        db = sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE t(x INT)")
            db.execute("INSERT INTO t VALUES (13)")
            self.assertEqual(db.execute(out["expanded_sql"]).fetchall(), [("FROM, JOIN", 13)])
        finally:
            db.close()
        for idx, name in enumerate(("null", "money", "tz"), 12):
            prefix = "WITH src AS (SELECT 'UPDATE' AS label FROM t) "
            key = name + "_audit_sql"
            self._checked(idx, {key: prefix + "SELECT * FROM src"})
            for suffix in ("UPDATE t SET x=3", "INSERT INTO t SELECT * FROM src", "DELETE FROM t"):
                self._checked(idx, {key: prefix + suffix}, "invalid")

    def test_rust_names_and_r2_advisories(self):
        for ddl in ("obj(self INT, self_ TEXT)", "obj(crate INT, crate_ INT)", "self(v INT)", "_123(a INT)", "obj(_ INT)"):
            self._checked(6, {"rust_ddl": "CREATE TABLE " + ddl}, "invalid")

        # 1. Compact SELECT* and SELECT'local', *
        r_cmp1 = self._checked(4, {"schema_ddl": "CREATE TABLE users (id INT, email TEXT);", "star_sql": "SELECT* FROM users"})
        self.assertEqual(r_cmp1["expanded_columns"], ["id", "email"])
        self.assertEqual(r_cmp1["expanded_sql"], "SELECT id, email FROM users")
        r_cmp2 = self._checked(4, {"schema_ddl": "CREATE TABLE t (id INT);", "star_sql": "SELECT'local', * FROM t"})
        self.assertEqual(r_cmp2["expanded_columns"], ["'local'", "id"])

        # 2. Compound SELECT wildcard and multi-statement star_sql fail closed
        for bad_star in (
            "SELECT * FROM a UNION SELECT * FROM b",
            "SELECT * FROM a EXCEPT SELECT * FROM b",
            "SELECT * FROM a INTERSECT SELECT * FROM b",
            "SELECT * FROM a; SELECT * FROM a;",
            "SELECT * FROM a; DROP TABLE a;",
        ):
            r_bad = self._checked(
                4,
                {"schema_ddl": "CREATE TABLE a (id INT, x TEXT); CREATE TABLE b (id INT, y TEXT);", "star_sql": bad_star},
                "invalid",
            )
            self.assertEqual(r_bad["error"], "INVALID_SELECT_SQL")
        # Single trailing semicolon remains valid
        r_semi = self._checked(4, {"schema_ddl": "CREATE TABLE a (id INT);", "star_sql": "SELECT * FROM a;"})
        self.assertEqual(r_semi["expanded_columns"], ["id"])

        # 3. Rust error precedence: MALFORMED_DDL before UNSUPPORTED_SQL_TYPE in both render and check
        for ddl in (
            "CREATE TABLE obj (x GEOMETRY, self INT, self_ TEXT);",
            "CREATE TABLE obj (x GEOMETRY, _ INT);",
        ):
            r_rust_err = self._checked(6, {"rust_ddl": ddl}, "invalid")
            self.assertEqual(r_rust_err["error"], "MALFORMED_DDL")

        # 4. Money audit ALTER TABLE ... ALTER [COLUMN] <col> [SET DATA] TYPE <float>
        r_alt1 = self._checked(13, {"money_audit_sql": "ALTER TABLE sales ALTER COLUMN total_price TYPE DOUBLE PRECISION;"})
        self.assertTrue(r_alt1["has_float_money"])
        self.assertEqual(r_alt1["flagged_columns"], ["total_price"])
        self.assertEqual(r_alt1["rewritten_sql"], "ALTER TABLE sales ALTER COLUMN total_price TYPE DECIMAL(18,2);")
        r_alt2 = self._checked(13, {"money_audit_sql": "ALTER TABLE sales ALTER unit_cost SET DATA TYPE FLOAT8;"})
        self.assertEqual(r_alt2["flagged_columns"], ["unit_cost"])
        self.assertEqual(r_alt2["rewritten_sql"], "ALTER TABLE sales ALTER unit_cost SET DATA TYPE DECIMAL(18,2);")
        r_alt_non = self._checked(13, {"money_audit_sql": "ALTER TABLE sales ALTER COLUMN weight TYPE DOUBLE PRECISION;"})
        self.assertFalse(r_alt_non["has_float_money"])
        self.assertEqual(r_alt_non["rewritten_sql"], "ALTER TABLE sales ALTER COLUMN weight TYPE DOUBLE PRECISION;")

        # 5. Unbalanced CTE parentheses fail closed identically in render and check
        for idx, key in ((12, "null_audit_sql"), (13, "money_audit_sql"), (14, "tz_audit_sql")):
            for bad_cte in (
                "WITH a AS (SELECT 1)) SELECT * FROM a",
                "WITH a AS ((SELECT 1) SELECT * FROM a",
            ):
                self._checked(idx, {key: bad_cte}, "invalid")

    def test_pr302_r1_eight_review_notes_regressions(self) -> None:
        # 1. spec-standards-F1: SELECT DISTINCT* and ALL* expand properly
        r_dist = self._checked(4, {"schema_ddl": "CREATE TABLE a (id INT, x TEXT);", "star_sql": "SELECT DISTINCT* FROM a"})
        self.assertEqual(r_dist["expanded_columns"], ["id", "x"])
        self.assertEqual(r_dist["expanded_sql"], "SELECT DISTINCT id, x FROM a")
        r_all = self._checked(4, {"schema_ddl": "CREATE TABLE a (id INT);", "star_sql": "SELECT ALL* FROM a"})
        self.assertEqual(r_all["expanded_sql"], "SELECT ALL id FROM a")

        # 2. spec-standards-F2: parenthesized ON predicate accepted; subquery in FROM/JOIN still rejected
        r_onp = self._checked(
            4,
            {
                "schema_ddl": "CREATE TABLE a (id INT); CREATE TABLE b (id INT);",
                "star_sql": "SELECT * FROM a JOIN b ON (a.id = b.id)",
            },
        )
        self.assertEqual(r_onp["expanded_columns"], ["a.id", "b.id"])
        self._checked(
            4,
            {
                "schema_ddl": "CREATE TABLE a (id INT);",
                "star_sql": "SELECT * FROM (SELECT id FROM a) sub",
            },
            "invalid",
        )

        # 3. security-blast-F1: CREATE INDEX ON table(col) without whitespace before '('
        r_idx = self._checked(
            2,
            {
                "fk_audit_ddl": "CREATE TABLE teams(id INT PRIMARY KEY); CREATE TABLE members(id INT PRIMARY KEY, team_id INT REFERENCES teams(id)); CREATE INDEX ix_m_team ON members(team_id);",
            },
        )
        self.assertEqual(r_idx["unindexed_fks"], [])

        # 4. security-blast-F2: nested CAST(CAST(raw_ts AS TEXT) AS TIMESTAMP) detects outer naive TIMESTAMP
        r_cast = self._checked(14, {"tz_audit_sql": "SELECT CAST(CAST(raw_ts AS TEXT) AS TIMESTAMP) FROM logs"})
        self.assertTrue(r_cast["has_tz_issues"])
        self.assertEqual(r_cast["findings"], ["NAIVE_TIMESTAMP"])
        self.assertEqual(r_cast["rewritten_sql"], "SELECT CAST(CAST(raw_ts AS TEXT) AS TIMESTAMPTZ) FROM logs")

        # 5. security-blast-F3: deeply nested Arrow array type fails closed without RecursionError
        r_arr_deep = self._checked(5, {"arrow_ddl": "CREATE TABLE t (x INT" + "[]" * 1200 + ");"}, "invalid")
        self.assertEqual(r_arr_deep["error"], "UNSUPPORTED_SQL_TYPE")

        # 6. architect-F1: leading/trailing extra statements rejected and IF NOT EXISTS bound to table header
        r_sq_lead = self._checked(
            7,
            {"sqlite_loose_ddl": "CREATE INDEX IF NOT EXISTS ix ON t(id); CREATE TABLE t (id INTEGER PRIMARY KEY, name VARCHAR(32));"},
            "invalid",
        )
        self.assertEqual(r_sq_lead["error"], "MALFORMED_DDL")
        self._checked(5, {"arrow_ddl": "DROP TABLE x; CREATE TABLE t (id INT);"}, "invalid")
        self._checked(5, {"arrow_ddl": "CREATE TABLE t (id INT); DROP TABLE t;"}, "invalid")
        self._checked(6, {"rust_ddl": "DROP TABLE x; CREATE TABLE t (id INT);"}, "invalid")
        self._checked(6, {"rust_ddl": "CREATE TABLE t (id INT); DROP TABLE t;"}, "invalid")
        self._checked(10, {"rls_spec": {"ddl": "DROP TABLE x; CREATE TABLE t (org_id BIGINT);", "tenant_column": "org_id"}}, "invalid")
        self._checked(10, {"rls_spec": {"ddl": "CREATE TABLE t (org_id BIGINT); DROP TABLE t;", "tenant_column": "org_id"}}, "invalid")

        # 7. architect-F2: CREATE VIEW with column list included; unmatched CREATE statements fail closed
        r_vw = self._checked(
            1,
            {"dep_ddl": "CREATE TABLE orders (id INT PRIMARY KEY); CREATE VIEW v_orders (order_id) AS SELECT id FROM orders;"},
        )
        self.assertEqual(r_vw["create_order"], ["orders", "v_orders"])
        self.assertEqual(r_vw["drop_order"], ["v_orders", "orders"])
        for bad_dep in (
            "CREATE TABLE orders (id INT PRIMARY KEY); CREATE MATERIALIZED VIEW mv_orders AS SELECT id FROM orders;",
            "CREATE TEMP TABLE tmp_orders (id INT PRIMARY KEY);",
        ):
            r_bad_dep = self._checked(1, {"dep_ddl": bad_dep}, "invalid")
            self.assertEqual(r_bad_dep["error"], "MALFORMED_DDL")

        # 8. architect-F3: RLS policy name exceeding 63-byte NAMEDATALEN fails closed with IDENTIFIER_TOO_LONG
        r_rls_long = self._checked(
            10,
            {"rls_spec": {"ddl": "CREATE TABLE " + "a" * 50 + " (id BIGINT, org_id BIGINT NOT NULL);", "tenant_column": "org_id"}},
            "invalid",
        )
        self.assertEqual(r_rls_long["error"], "IDENTIFIER_TOO_LONG")

    def test_structured_requests_are_lossless_and_fail_closed(self):
        import runpy
        render = runpy.run_path(str(RENDER))["render"]
        check = runpy.run_path(str(CHECK))["check_runtime"]
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text())
        schema = manifest["output_schema"]
        self.assertEqual(schema["properties"]["task_id"]["enum"], manifest["fulfills"])
        self.assertFalse(schema["additionalProperties"])
        for case in self._load("dev.jsonl"):
            tid, doc = case["task_id"], case["input"]
            request = '{"task_id":' + json.dumps(tid) + ',"input":' + doc + '}'
            answer = render(request)
            self.assertEqual(json.loads(answer), case["expected"])
            self.assertEqual(check(doc, answer), [])
            self.assertEqual(answer, render('{"input":' + doc + ',"task_id":' + json.dumps(tid) + '}'))
        value = "0.100000000000000000000001"
        raw = '{"check_rules":[{"kind":"range","column":"size","min":' + value + '}]}'
        msg = '{"task_id":"std-sql-check-constraint-synth","input":' + raw + '}'
        self.assertIn(value, render(msg))
        self.assertTrue(check(raw, render(msg.replace(value, "0.1"))))
        for bad in (msg + msg, "note " + msg, msg + " done", msg[:-1] + ',"extra":1}',
                    msg[:-1] + ',"input":{}}', msg.replace('"min":', '"min":1,"min":'),
                    msg.replace(raw, json.dumps(raw)), msg.replace(raw, "{}"),
                    msg.replace("std-sql-check-constraint-synth", "std-sql-select-star-expand"),
                    msg.replace(value, "Infinity"), msg.replace(raw, "null")):
            with self.assertRaises(ValueError):
                render(bad)

    def test_review_and_semantic_regressions(self) -> None:
        import time

        # 1. NULL audit: compound NOT (...) preserved in SQLite, atomic string literal rewritten, DML rejected
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript(
            "CREATE TABLE t(id INTEGER PRIMARY KEY, a INT, b INT, status TEXT);"
            "INSERT INTO t VALUES (1,1,1,'open'),(2,1,2,'closed'),(3,2,0,NULL),(4,NULL,1,'open');"
        )
        for q in (
            "SELECT id FROM t WHERE NOT (a = 1 AND b = 1) ORDER BY id",
            "SELECT id FROM t WHERE NOT (a = 1 OR b IS NULL) ORDER BY id",
            "SELECT id FROM t WHERE NOT (a = COALESCE(b, 1)) ORDER BY id",
        ):
            r = self._checked(12, {"null_audit_sql": q})
            self.assertEqual(r["rewritten_sql"], q)
            self.assertEqual(db.execute(r["rewritten_sql"]).fetchall(), db.execute(q).fetchall())
        r_str = self._checked(12, {"null_audit_sql": "SELECT id FROM t WHERE NOT (status = 'closed')"})
        self.assertEqual(r_str["findings"], ["NEGATED_NULLABLE_EQ"])
        self.assertEqual(r_str["rewritten_sql"], "SELECT id FROM t WHERE status IS DISTINCT FROM 'closed'")
        for dml in (
            "UPDATE t SET a = NULL WHERE id IN (SELECT id FROM t)",
            "INSERT INTO t(a) SELECT a FROM t",
            "DELETE FROM t WHERE status = 'SELECT'",
        ):
            self._checked(12, {"null_audit_sql": dml}, "invalid")

        # 2. TZ audit: column named timestamp untouched; type positions rewritten
        for clean_tz in (
            "CREATE TABLE logs (timestamp TIMESTAMPTZ, event_id INT);",
            "SELECT id, timestamp FROM logs;",
            "CREATE TABLE measurements (id INT, timestamp TEXT);",
        ):
            r_tz = self._checked(14, {"tz_audit_sql": clean_tz})
            self.assertFalse(r_tz["has_tz_issues"])
            self.assertEqual(r_tz["rewritten_sql"], clean_tz)
        r_tz2 = self._checked(14, {"tz_audit_sql": "CREATE TABLE logs (timestamp TIMESTAMP);"})
        self.assertEqual(r_tz2["rewritten_sql"], "CREATE TABLE logs (timestamp TIMESTAMPTZ);")
        r_tz3 = self._checked(14, {"tz_audit_sql": "SELECT ts::TIMESTAMP, CAST(ts AS TIMESTAMP(6)), TIMESTAMP '2026-01-01' FROM logs;"})
        self.assertEqual(r_tz3["rewritten_sql"], "SELECT ts::TIMESTAMPTZ, CAST(ts AS TIMESTAMPTZ(6)), TIMESTAMPTZ '2026-01-01' FROM logs;")

        # 4. Money audit: precision+scale, SELECT CAST/::, alias safety
        r_m1 = self._checked(13, {"money_audit_sql": "CREATE TABLE sales (id INT, price FLOAT(10, 2));"})
        self.assertEqual(r_m1["rewritten_sql"], "CREATE TABLE sales (id INT, price DECIMAL(18,2));")
        r_m2 = self._checked(13, {"money_audit_sql": "SELECT CAST(total_price AS DOUBLE PRECISION), unit_cost::FLOAT8 FROM sales"})
        self.assertEqual(r_m2["flagged_columns"], ["total_price", "unit_cost"])
        self.assertEqual(r_m2["rewritten_sql"], "SELECT CAST(total_price AS DECIMAL(18,2)), unit_cost::DECIMAL(18,2) FROM sales")
        r_m3 = self._checked(13, {"money_audit_sql": "SELECT total_price REAL FROM sales"})
        self.assertFalse(r_m3["has_float_money"])
        self.assertEqual(r_m3["rewritten_sql"], "SELECT total_price REAL FROM sales")

        # 5. SELECT * expand: literals in ON, multi-col USING, dotted schema.*, error precedence
        sc = "CREATE TABLE a (id INT, org_id INT, note TEXT); CREATE TABLE b (id INT, org_id INT, y TEXT);"
        r_st1 = self._checked(4, {"schema_ddl": sc, "star_sql": "SELECT * FROM a JOIN b ON a.id = b.id AND a.note = 'USING (id)'"})
        self.assertEqual(r_st1["expanded_columns"], ["a.id", "a.org_id", "a.note", "b.id", "b.org_id", "b.y"])
        r_st2 = self._checked(4, {"schema_ddl": sc, "star_sql": "SELECT * FROM a JOIN b USING (id, org_id)"})
        self.assertEqual(r_st2["expanded_columns"], ["id", "org_id", "a.note", "b.y"])
        r_st3 = self._checked(4, {"schema_ddl": "CREATE TABLE app.orders (id INT, total INT);", "star_sql": "SELECT app.orders.* FROM app.orders"})
        self.assertEqual(r_st3["expanded_columns"], ["app.orders.id", "app.orders.total"])
        r_st_err = self._checked(4, {"schema_ddl": "CREATE TABLE a (id INT);", "star_sql": "SELECT * FROM missing_tbl JOIN 123bad ON missing_tbl.id = 123bad.id"}, "invalid")
        self.assertEqual(r_st_err["error"], "UNSUPPORTED_FROM_CLAUSE")

        # 6. FK audit: O(V*(V+E)) on 15-table clique, UNIQUE + CONCURRENTLY/USING btree index coverage
        clique_parts = []
        for i in range(15):
            fks = ", ".join(f"r{j} INT REFERENCES t{j}(id)" for j in range(15) if j != i)
            clique_parts.append(f"CREATE TABLE t{i} (id INT PRIMARY KEY, {fks});")
        t0 = time.monotonic()
        r_clq = self._checked(2, {"fk_audit_ddl": " ".join(clique_parts)})
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertTrue(r_clq["fk_cycles"])
        r_uq = self._checked(2, {"fk_audit_ddl": "CREATE TABLE teams (id INT PRIMARY KEY); CREATE TABLE members (id INT PRIMARY KEY, team_id INT UNIQUE REFERENCES teams(id));"})
        self.assertEqual(r_uq["unindexed_fks"], [])
        r_bt = self._checked(2, {"fk_audit_ddl": "CREATE TABLE teams (id INT PRIMARY KEY); CREATE TABLE members (id INT PRIMARY KEY, team_id INT REFERENCES teams(id)); CREATE INDEX CONCURRENTLY ix_m_team ON members USING btree (team_id);"})
        self.assertEqual(r_bt["unindexed_fks"], [])

        # 7. View dep order, dollar-quoted CREATE TABLE + DOUBLE PRECISION[], Rust keywords/types, SQLite STRICT, Partition, EXPLAIN Bitmap Index Scan, Deadlock JOIN+ONLY, newline ident
        r_dep = self._checked(1, {"dep_ddl": "CREATE TABLE orders (id INT, a INT, b INT); CREATE VIEW v_orders AS SELECT a, b FROM orders ORDER BY a, b;"})
        self.assertEqual(r_dep["create_order"], ["orders", "v_orders"])
        r_arr = self._checked(5, {"arrow_ddl": "CREATE TABLE t (id INT, note TEXT DEFAULT $q$a)b$q$, vals DOUBLE PRECISION[], extra INT, CHECK (note <> 'PRIMARY KEY (extra)'));"})
        self.assertEqual([f["name"] for f in r_arr["fields"]], ["id", "note", "vals", "extra"])
        self.assertEqual(r_arr["fields"][2]["arrow"], {"type": "list", "item": {"type": "float64"}})
        self.assertTrue(r_arr["fields"][3]["nullable"])
        r_rs = self._checked(6, {"rust_ddl": "CREATE TABLE node (self TEXT NOT NULL, super INT, crate BOOLEAN NOT NULL);"})
        self.assertIn("pub self_: String,", r_rs["rust_code"])
        self.assertIn("pub super_: Option<i32>,", r_rs["rust_code"])
        self.assertIn("pub crate_: bool,", r_rs["rust_code"])
        self.assertNotIn("r#self", r_rs["rust_code"])
        self._checked(6, {"rust_ddl": "CREATE TABLE _ (id INT);"}, "invalid")
        self._checked(6, {"rust_ddl": "CREATE TABLE t (vals NUMERIC(10,2)[]);"}, "invalid")
        self._checked(6, {"rust_ddl": "CREATE TABLE t (bad NUMERIC_BOGUS);"}, "invalid")
        self._checked(7, {"sqlite_loose_ddl": "CREATE TABLE t (id INT) WITHOUT ROWID;"}, "invalid")
        self._checked(7, {"sqlite_loose_ddl": "CREATE TABLE t (id INT PRIMARY KEY AUTOINCREMENT);"}, "invalid")
        r_sq = self._checked(7, {"sqlite_loose_ddl": "CREATE TABLE t (id INTEGER PRIMARY KEY, x TEXT) WITHOUT ROWID, STRICT;"})
        self.assertTrue(r_sq["strict_ddl"].endswith("STRICT, WITHOUT ROWID;"))
        r_pt = self._checked(9, {"partition_spec": {"table": "events", "pk": "id", "partition_key": "ts", "start_month": "bad", "months": 0}}, "invalid")
        self.assertEqual(r_pt["error"], "INVALID_MONTH_COUNT")
        self._checked(9, {"partition_spec": {"table": "events\n", "pk": "id", "partition_key": "ts", "start_month": "2026-01", "months": 1}}, "invalid")
        self._checked(11, {"index_predicates": [{"table": "docs\n", "column": "meta", "op": "@>"}]}, "invalid")
        r_exp = self._checked(0, {
            "plan_before": {"Execution Time": 10.0, "Plan": {"Node Type": "Seq Scan", "Relation Name": "events"}},
            "plan_after": {"Execution Time": 2.0, "Plan": {"Node Type": "Bitmap Heap Scan", "Relation Name": "events", "Plans": [
                {"Node Type": "BitmapAnd", "Plans": [
                    {"Node Type": "Bitmap Index Scan", "Index Name": "idx_a"},
                    {"Node Type": "Bitmap Index Scan", "Index Name": "idx_b"},
                ]}
            ]}},
        })
        self.assertEqual(r_exp["scan_node_changes"], [{"relation": "events", "before": "Seq Scan", "after": "Bitmap Heap Scan"}])
        r_dlk1 = self._checked(3, {"tx_blocks": ["BEGIN; SELECT id FROM a JOIN b ON a.id = b.id FOR UPDATE; COMMIT;", "BEGIN; UPDATE b SET x=1; UPDATE a SET x=1; COMMIT;"]})
        self.assertTrue(r_dlk1["deadlock_risk"])
        r_dlk2 = self._checked(3, {"tx_blocks": ["BEGIN; UPDATE ONLY a SET x=1; UPDATE b SET x=1; COMMIT;", "BEGIN; UPDATE b SET x=1; UPDATE a SET x=1; COMMIT;"]})
        self.assertTrue(r_dlk2["deadlock_risk"])
        self.assertEqual(r_dlk2["tx_lock_orders"][0], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
