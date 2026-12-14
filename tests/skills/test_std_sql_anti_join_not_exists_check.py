"""Unit and live SQLite execution tests for Suite 23 (std-sql-anti-join-not-exists)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "skills" / "std-sql-anti-join-not-exists"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s23_render_test", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("s23_check_test", SKILL_DIR / "scripts" / "check.py")


def _synth(tid: str, payload: dict) -> dict:
    wrapped = json.dumps({"task_id": tid, "input": payload}, separators=(",", ":"))
    out_text = RENDER.render(wrapped)
    obj = json.loads(out_text)
    ok, msg = CHECK.check_output(
        "runtime",
        {"id": "t", "task_id": tid, "input": json.dumps(payload, separators=(",", ":")), "expected": obj},
        out_text,
    )
    assert ok, f"runtime check failed: {msg}"
    return obj


class TestSuite23SqlSynthesis(unittest.TestCase):
    def test_all_dev_and_heldout_round_trip(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()]
            self.assertGreaterEqual(len(rows), 48)
            for row in rows:
                wrapped = json.dumps({"task_id": row["task_id"], "input": json.loads(row["input"])})
                out = RENDER.render(wrapped)
                ok_rt, msg_rt = CHECK.check_output("runtime", row, out)
                self.assertTrue(ok_rt, f"{split}:{row['id']} runtime: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_output("grade", row, out)
                self.assertTrue(ok_gr, f"{split}:{row['id']} grade: {msg_gr}")

    def test_live_sqlite_anti_join_null_safe(self) -> None:
        res = _synth("std-sql-anti-join-not-exists", {
            "anti_join": {"parent_table": "users", "child_table": "orders", "parent_key": "uid", "child_key": "user_id", "select_cols": ["uid", "name"]}
        })
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE users(uid INT, name TEXT);
            CREATE TABLE orders(oid INT, user_id INT);
            INSERT INTO users VALUES (1,'Ann'),(2,'Bob'),(3,'Cal');
            INSERT INTO orders VALUES (10,1),(11,NULL);
        """)
        rows = con.execute(res["sql"]).fetchall()
        self.assertEqual(rows, [(2, "Bob"), (3, "Cal")])

    def test_live_sqlite_batch_delete(self) -> None:
        res = _synth("std-sql-batch-chunk-delete-sql", {
            "batch_delete": {"table": "events", "pk_col": "id", "ts_col": "ts", "cutoff_iso": "2025-05-01T00:00:00Z", "chunk_size": 2}
        })
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE events(id INT PRIMARY KEY, ts TEXT);
            INSERT INTO events VALUES (1,'2025-01-01T00:00:00Z'),(2,'2025-02-01T00:00:00Z'),
                                      (3,'2025-03-01T00:00:00Z'),(4,'2025-06-01T00:00:00Z');
        """)
        con.execute(res["sql"])
        self.assertEqual([r[0] for r in con.execute("SELECT id FROM events ORDER BY id")], [3, 4])
        con.execute(res["sql"])
        self.assertEqual([r[0] for r in con.execute("SELECT id FROM events ORDER BY id")], [4])
        con.execute(res["sql"])
        self.assertEqual([r[0] for r in con.execute("SELECT id FROM events ORDER BY id")], [4])

    def test_live_sqlite_calendar_spine_leap_year(self) -> None:
        res = _synth("std-sql-calendar-spine-left-join", {
            "calendar_spine": {"table": "hits", "date_col": "d", "metric_col": "n", "start_date": "2024-02-28", "end_date": "2024-03-01"}
        })
        self.assertEqual(res["day_count"], 3)
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE hits(d TEXT, n INT);
            INSERT INTO hits VALUES ('2024-02-28', 5), ('2024-02-28', 7), ('2024-03-01', 3);
        """)
        self.assertEqual(con.execute(res["sql"]).fetchall(), [("2024-02-28", 12), ("2024-02-29", 0), ("2024-03-01", 3)])

    def test_live_sqlite_pareto_8020(self) -> None:
        res = _synth("std-sql-cumulative-pareto-8020", {
            "pareto_spec": {"table": "sales", "item_col": "sku", "revenue_col": "amt"}
        })
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE sales(sku TEXT, amt INT);
            INSERT INTO sales VALUES ('S1',80),('S2',15),('S3',5);
        """)
        self.assertEqual(con.execute(res["sql"]).fetchall(), [("S1", 80, 80.0, "A"), ("S2", 15, 95.0, "B"), ("S3", 5, 100.0, "C")])

    def test_live_sqlite_masking_view(self) -> None:
        res = _synth("std-sql-data-masking-view-gen", {
            "masking_view": {
                "source_table": "users",
                "view_name": "users_masked",
                "public_cols": ["id"],
                "pii_rules": {"email": "mask_email", "dob": "truncate_month", "tok": "redact_token"},
            }
        })
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE users(id INT, email TEXT, dob TEXT, tok TEXT);
            INSERT INTO users VALUES (1,'alice@example.org','1990-07-19','secret99'),(2,'no_at',NULL,NULL);
        """)
        con.execute(res["sql"])
        rows = con.execute("SELECT id, dob, email, tok FROM users_masked ORDER BY id").fetchall()
        self.assertEqual(rows, [(1, "1990-07-01", "***@example.org", "REDACTED_8"), (2, None, "***", None)])

    def test_live_sqlite_dedup_and_first_last(self) -> None:
        res_d = _synth("std-sql-dedup-latest-tiebreak", {
            "dedup_spec": {"table": "cdc", "natural_keys": ["k"], "updated_col": "u", "seq_col": "s", "deleted_col": "d"}
        })
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE cdc(k TEXT, u INT, s INT, d INT, val TEXT);
            INSERT INTO cdc VALUES ('A',10,1,0,'old'),('A',10,2,1,'del'),('A',10,2,0,'win');
        """)
        self.assertEqual(con.execute(res_d["sql"]).fetchall(), [("A", 10, 2, 0, "win", 1)])

        res_f = _synth("std-sql-first-last-value-frame", {
            "first_last_frame": {"table": "pts", "partition_col": "p", "order_col": "t", "value_col": "v"}
        })
        con.executescript("CREATE TABLE pts(p TEXT, t INT, v INT); INSERT INTO pts VALUES ('X',1,10),('X',2,20),('X',3,30);")
        self.assertEqual(con.execute(res_f["sql"]).fetchall(), [("X", 1, 10, 10, 30), ("X", 2, 20, 10, 30), ("X", 3, 30, 10, 30)])

    def test_live_sqlite_reconcile_and_funnel(self) -> None:
        res_r = _synth("std-sql-full-outer-reconcile", {
            "reconcile_spec": {"left_table": "lt", "right_table": "rt", "key_col": "k", "compare_cols": ["v1", "v2"]}
        })
        con = sqlite3.connect(":memory:")
        con.executescript("""
            CREATE TABLE lt(k INT, v1 INT, v2 TEXT);
            CREATE TABLE rt(k INT, v1 INT, v2 TEXT);
            INSERT INTO lt VALUES (1,10,NULL),(2,20,'a'),(3,30,'x');
            INSERT INTO rt VALUES (1,10,NULL),(2,20,'b'),(4,40,'z');
        """)
        self.assertEqual(
            con.execute(res_r["sql"]).fetchall(),
            [(1, "matched"), (2, "value_mismatch"), (3, "left_only"), (4, "right_only")],
        )

        res_fn = _synth("std-sql-funnel-ordered-steps", {
            "funnel_spec": {"table": "ev", "user_col": "u", "event_col": "e", "ts_col": "t", "steps": ["s_a", "s_b", "s_c"], "window_seconds": 100}
        })
        con.executescript("""
            CREATE TABLE ev(u INT, e TEXT, t INT);
            INSERT INTO ev VALUES
                (1,'s_a',10),(1,'s_b',50),(1,'s_c',100),
                (2,'s_a',10),(2,'s_b',50),(2,'s_c',200),
                (3,'s_b',5),(3,'s_a',10);
        """)
        self.assertEqual(con.execute(res_fn["sql"]).fetchall(), [(3, 2, 1)])

    def test_live_sqlite_gaps_intervals_overlap_keyset_vwap_ntile_pivot(self) -> None:
        con = sqlite3.connect(":memory:")
        # Gaps & islands (date + duplicates)
        res_g = _synth("std-sql-gaps-and-islands", {"gaps_islands": {"table": "days", "group_col": "g", "seq_col": "d", "seq_kind": "date"}})
        con.executescript("CREATE TABLE days(g TEXT, d TEXT); INSERT INTO days VALUES ('A','2026-01-01'),('A','2026-01-01'),('A','2026-01-02'),('A','2026-01-05');")
        self.assertEqual(con.execute(res_g["sql"]).fetchall(), [("A", "2026-01-01", "2026-01-02", 2), ("A", "2026-01-05", "2026-01-05", 1)])

        # Interval merge (nested + touching + gap)
        res_m = _synth("std-sql-interval-coalesce-merge", {"interval_merge": {"table": "iv", "account_col": "a", "start_col": "s", "end_col": "e"}})
        con.executescript("CREATE TABLE iv(a TEXT, s INT, e INT); INSERT INTO iv VALUES ('X',1,10),('X',2,4),('X',10,15),('X',20,25);")
        self.assertEqual(con.execute(res_m["sql"]).fetchall(), [("X", 1, 15), ("X", 20, 25)])

        # Half-open overlap (touching excluded)
        res_o = _synth("std-sql-interval-overlap-detect", {"interval_overlap": {"table": "bk", "id_col": "id", "resource_col": "r", "start_col": "s", "end_col": "e"}})
        con.executescript("CREATE TABLE bk(id INT, r TEXT, s INT, e INT); INSERT INTO bk VALUES (1,'R1',0,10),(2,'R1',10,20),(3,'R1',5,15),(4,'R2',5,15);")
        self.assertEqual(con.execute(res_o["sql"]).fetchall(), [("R1", 1, 3), ("R1", 2, 3)])

        # Keyset cursor pagination
        res_k = _synth("std-sql-keyset-cursor-pagination", {"keyset_page": {"table": "rows_t", "sort_col": "ts", "id_col": "id", "direction": "ASC", "page_size": 2}})
        con.executescript("CREATE TABLE rows_t(ts INT, id INT); INSERT INTO rows_t VALUES (1,1),(1,2),(1,3),(2,1);")
        self.assertEqual(con.execute(res_k["sql"], {"cursor_sort": 1, "cursor_id": 1}).fetchall(), [(1, 2), (1, 3)])

        # Moving VWAP (with zero-qty NULLIF)
        res_v = _synth("std-sql-moving-weighted-vwap", {"vwap_spec": {"table": "tr", "symbol_col": "sym", "ts_col": "ts", "id_col": "id", "price_col": "px", "qty_col": "qty", "window_trades": 2}})
        con.executescript("CREATE TABLE tr(sym TEXT, ts INT, id INT, px REAL, qty REAL); INSERT INTO tr VALUES ('A',1,1,10.0,0.0),('A',2,2,20.0,3.0),('A',3,3,30.0,1.0);")
        self.assertEqual(con.execute(res_v["sql"]).fetchall(), [("A", 1, 1, None), ("A", 2, 2, 20.0), ("A", 3, 3, 22.5)])

        # NTILE buckets
        res_n = _synth("std-sql-ntile-quartile-buckets", {"ntile_spec": {"table": "lat", "id_col": "id", "metric_col": "ms", "buckets": 2}})
        con.executescript("CREATE TABLE lat(id INT, ms INT); INSERT INTO lat VALUES (1,10),(2,20),(3,30),(4,40);")
        self.assertEqual(con.execute(res_n["sql"]).fetchall(), [(1, 2, 10, 20, 30), (2, 2, 30, 40, 70)])

        # Conditional pivot
        res_p = _synth("std-sql-pivot-conditional-agg", {"pivot_spec": {"table": "rev", "group_col": "g", "pivot_col": "q", "measure_col": "v", "values": ["Q1", "Q2"]}})
        con.executescript("CREATE TABLE rev(g TEXT, q TEXT, v INT); INSERT INTO rev VALUES ('East','Q1',10),('East','Q1',5),('West','Q2',7);")
        self.assertEqual(con.execute(res_p["sql"]).fetchall(), [("East", 15, 0), ("West", 0, 7)])

    def test_mutations_and_wrong_routes_rejected(self) -> None:
        row = json.loads((SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
        mut = dict(row["expected"])
        mut["sql"] = mut["sql"].replace("NOT EXISTS", "EXISTS")
        ok, _ = CHECK.check_output("runtime", row, json.dumps(mut))
        self.assertFalse(ok)
        ok_g, _ = CHECK.check_output("grade", row, json.dumps(mut))
        self.assertFalse(ok_g)
        with self.assertRaises(ValueError):
            RENDER.render(json.dumps({"task_id": "std-sql-ntile-quartile-buckets", "input": json.loads(row["input"])}))
        with self.assertRaises(ValueError):
            RENDER.render(json.dumps({"task_id": row["task_id"], "input": json.loads(row["input"]), "extra": 1}))
        with self.assertRaises(ValueError):
            RENDER.render('{"task_id":"std-sql-anti-join-not-exists","task_id":"std-sql-anti-join-not-exists","input":{"anti_join":{}}}')


if __name__ == "__main__":
    unittest.main()
