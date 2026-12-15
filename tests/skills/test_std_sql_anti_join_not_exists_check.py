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
            self.assertEqual(set(RENDER.TASKS), {case["task_id"] for case in rows})
            self.assertEqual(len(RENDER.TASKS), 10)
            for task in RENDER.TASKS:
                outcomes = {case["expected"]["status"] for case in rows if case["task_id"] == task}
                self.assertEqual(outcomes, {"valid", "invalid", "needs_more_data"})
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
        self.addCleanup(con.close)
        con.executescript("""
            CREATE TABLE users(uid INT, name TEXT);
            CREATE TABLE orders(oid INT, user_id INT);
            INSERT INTO users VALUES (1,'Ann'),(2,'Bob'),(3,'Cal');
            INSERT INTO orders VALUES (10,1),(11,NULL);
        """)
        rows = con.execute(res["sql"]).fetchall()
        self.assertEqual(rows, [(2, "Bob"), (3, "Cal")])

    def test_live_sqlite_calendar_spine_leap_year(self) -> None:
        res = _synth("std-sql-calendar-spine-left-join", {
            "calendar_spine": {"table": "hits", "date_col": "d", "metric_col": "n", "start_date": "2024-02-28", "end_date": "2024-03-01"}
        })
        self.assertEqual(res["day_count"], 3)
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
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
        self.addCleanup(con.close)
        con.executescript("""
            CREATE TABLE sales(sku TEXT, amt INT);
            INSERT INTO sales VALUES ('S1',80),('S2',15),('S3',5);
        """)
        self.assertEqual(con.execute(res["sql"]).fetchall(), [("S1", 80, 80.0, "A"), ("S2", 15, 95.0, "B"), ("S3", 5, 100.0, "C")])

    def test_live_sqlite_first_last(self) -> None:
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        res_f = _synth("std-sql-first-last-value-frame", {
            "first_last_frame": {"table": "pts", "partition_col": "p", "order_col": "t", "value_col": "v"}
        })
        con.executescript("CREATE TABLE pts(p TEXT, t INT, v INT); INSERT INTO pts VALUES ('X',1,10),('X',2,20),('X',3,30);")
        self.assertEqual(con.execute(res_f["sql"]).fetchall(), [("X", 1, 10, 10, 30), ("X", 2, 20, 10, 30), ("X", 3, 30, 10, 30)])

    def test_live_sqlite_gaps_intervals_overlap_keyset_vwap_ntile(self) -> None:
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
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

    def test_booking_column_collision(self) -> None:
        for resource in ("LEFT_ID", "right_id"):
            result = _synth("std-sql-interval-overlap-detect", {
                "interval_overlap": {"table": "rooms", "id_col": "booking", "resource_col": resource,
                                     "start_col": "ts1", "end_col": "ts2"}
            })
            self.assertEqual(result["status"], "invalid")

    def test_sql_mutations_fail_in_every_route(self) -> None:
        seen = set()
        for line in (SKILL_DIR / "evals/dev.jsonl").read_text().splitlines():
            case = json.loads(line)
            if case["expected"]["status"] == "valid":
                seen.add(case["task_id"])
                altered = json.dumps(dict(case["expected"], sql="SELECT 1;"))
                for phase in ("runtime", "grade"):
                    self.assertFalse(CHECK.check_output(phase, case, altered)[0])
        self.assertEqual(seen, set(RENDER.TASKS))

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

    def test_vwap_output_alias_collision_rejected_and_sqlite_verified(self) -> None:
        import sqlite3

        # Reject any vwap_spec input column colliding case-insensitively with output alias 'vwap'
        for field in ("symbol_col", "ts_col", "id_col", "price_col", "qty_col"):
            for alias_variant in ("vwap", "VWAP", "Vwap"):
                spec = {
                    "table": "trades",
                    "symbol_col": "sym",
                    "ts_col": "seq",
                    "id_col": "tid",
                    "price_col": "px",
                    "qty_col": "qty",
                    "window_trades": 2,
                }
                spec[field] = alias_variant
                inp_obj = {"vwap_spec": spec}
                raw = json.dumps(inp_obj)
                res = _synth("std-sql-moving-weighted-vwap", inp_obj)
                self.assertEqual(res["status"], "invalid", (field, alias_variant, res))
                self.assertEqual(res["error"], "BAD_VWAP_SPEC")
                case = {"task_id": "std-sql-moving-weighted-vwap", "input": raw, "expected": res}
                self.assertTrue(CHECK.check_output("runtime", case, json.dumps(res))[0])
                # Forged valid output for colliding spec must be rejected by independent checker
                forged = {
                    "sql": (
                        f"SELECT {spec['symbol_col']}, {spec['ts_col']}, {spec['id_col']}, "
                        f"ROUND(CAST(SUM({spec['price_col']} * {spec['qty_col']}) OVER (PARTITION BY {spec['symbol_col']} ORDER BY {spec['ts_col']} ASC, {spec['id_col']} ASC ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) AS REAL) / "
                        f"NULLIF(SUM({spec['qty_col']}) OVER (PARTITION BY {spec['symbol_col']} ORDER BY {spec['ts_col']} ASC, {spec['id_col']} ASC ROWS BETWEEN 1 PRECEDING AND CURRENT ROW), 0), 6) AS vwap "
                        f"FROM trades ORDER BY {spec['symbol_col']} ASC, {spec['ts_col']} ASC, {spec['id_col']} ASC;"
                    ),
                    "status": "valid",
                    "task_id": "std-sql-moving-weighted-vwap",
                    "window_trades": 2,
                }
                self.assertFalse(CHECK.check_output("runtime", case, json.dumps(forged))[0])

        # Valid non-colliding vwap_spec executes on real SQLite with unique labels and preserved order
        valid_inp = {
            "vwap_spec": {
                "table": "trades",
                "symbol_col": "sym",
                "ts_col": "seq",
                "id_col": "tid",
                "price_col": "px",
                "qty_col": "qty",
                "window_trades": 2,
            }
        }
        valid_res = _synth("std-sql-moving-weighted-vwap", valid_inp)
        self.assertEqual(valid_res["status"], "valid")
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE trades(sym TEXT, seq INTEGER, tid INTEGER, px REAL, qty REAL)")
        con.executemany("INSERT INTO trades VALUES (?,?,?,?,?)", [
            ("A", 1, 10, 100.0, 1.0),
            ("A", 2, 11, 10.0, 9.0),
        ])
        cur = con.execute(valid_res["sql"])
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        self.assertEqual(cols, ["sym", "seq", "tid", "vwap"])
        self.assertEqual(rows, [("A", 1, 10, 100.0), ("A", 2, 11, 19.0)])


if __name__ == "__main__":
    unittest.main()
