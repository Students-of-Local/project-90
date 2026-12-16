from __future__ import annotations

import copy
import csv
import importlib.util
import io
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fixed-width-to-csv"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


render_mod = _load("suite60_render", SKILL_DIR / "scripts" / "render.py")
check_mod = _load("suite60_check", SKILL_DIR / "scripts" / "check.py")


def _run_pair(task_id: str, key: str, spec: dict):
    inp = {key: spec}
    inp_text = json.dumps(inp, separators=(",", ":"), ensure_ascii=True)
    env_text = json.dumps({"task_id": task_id, "input": inp}, separators=(",", ":"), ensure_ascii=True)
    out_text = render_mod.render(env_text)
    ok_rt, msg_rt = check_mod.check_runtime(inp_text, out_text)
    return json.loads(out_text), ok_rt, msg_rt


class TestSuite60(unittest.TestCase):
    def test_all_eval_cases_pass_and_mutations_fail(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            lines = (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()
            self.assertGreater(len(lines), 0)
            for line in lines:
                case = json.loads(line)
                native = json.loads(case["input"])
                key = next(iter(native))
                tid = render_mod.KEY_TO_TASK[key]
                env = json.dumps({"task_id": tid, "input": native}, separators=(",", ":"), ensure_ascii=True)
                rendered = render_mod.render(env)
                self.assertEqual(json.loads(rendered), case["expected"], case["id"])
                ok_rt, _ = check_mod.check_runtime(case["input"], rendered)
                self.assertTrue(ok_rt, case["id"])
                ok_gr, _ = check_mod.check_grade(case, rendered)
                self.assertTrue(ok_gr, case["id"])

                for field, val in case["expected"].items():
                    mut = copy.deepcopy(case["expected"])
                    if type(val) is bool:
                        mut[field] = not val
                    elif type(val) is int:
                        mut[field] = val + 1
                    elif type(val) is str:
                        mut[field] = val + "_x"
                    elif type(val) is list:
                        mut[field] = val + ["MUT"]
                    elif type(val) is dict:
                        mut[field] = {"MUT": 1}
                    else:
                        mut[field] = "MUT"
                    mut_text = json.dumps(mut, separators=(",", ":"), ensure_ascii=True)
                    ok_mrt, msg_mrt = check_mod.check_runtime(case["input"], mut_text)
                    self.assertFalse(ok_mrt, f"{case['id']} runtime accepted {field} mutation")
                    self.assertTrue(msg_mrt.startswith("FIX:"))
                    ok_mgr, msg_mgr = check_mod.check_grade(case, mut_text)
                    self.assertFalse(ok_mgr, f"{case['id']} grade accepted {field} mutation")
                    self.assertTrue(msg_mgr.startswith("FIX:"))

    def test_fixed_width_and_csv_roundtrip_edges(self) -> None:
        # Single empty column record preserves [""] via ""\r\n
        out, ok, msg = _run_pair("fixed-width-to-csv", "fw_csv", {
            "columns": [{"name": "a", "start": 1, "end": 4, "type": "str", "scale": 0}],
            "raw_text": "    \n",
        })
        self.assertTrue(ok, msg)
        self.assertEqual(list(csv.reader(io.StringIO(out["csv"], newline=""), strict=True)), [["a"], [""]])

        # Implied decimal negative zero normalizes cleanly, rejects decimal point inside implied_decimal
        out2, ok2, _ = _run_pair("fixed-width-to-csv", "fw_csv", {
            "columns": [{"name": "amt", "start": 1, "end": 6, "type": "implied_decimal", "scale": 2}],
            "raw_text": "-00000\n000005\n",
        })
        self.assertTrue(ok2)
        self.assertEqual([r["amt"] for r in out2["records"]], ["0.00", "0.05"])

        out_bad, ok_b, _ = _run_pair("fixed-width-to-csv", "fw_csv", {
            "columns": [{"name": "amt", "start": 1, "end": 6, "type": "implied_decimal", "scale": 2}],
            "raw_text": "012.34\n",
        })
        self.assertTrue(ok_b)
        self.assertEqual(out_bad["status"], "invalid")

    def test_wkt_geojson_lossless_and_bounds(self) -> None:
        # Exact round-trip between WKT and GeoJSON including -0.0 normalization
        out_w, ok_w, msg_w = _run_pair("wkt-geojson-convert", "wkt_geo", {
            "source_format": "wkt", "payload": "SRID=4326;\nPOLYGON ((-0.0 0, 10.5 0, 10.5 10.5, 0 10.5, 0 0))",
        })
        self.assertTrue(ok_w, msg_w)
        self.assertEqual(out_w["status"], "valid")
        out_g, ok_g, msg_g = _run_pair("wkt-geojson-convert", "wkt_geo", {
            "source_format": "geojson", "payload": out_w["geojson"],
        })
        self.assertTrue(ok_g, msg_g)
        self.assertEqual(out_g["wkt"], out_w["wkt"])

        # Reject out-of-range lon/lat, degenerate ring, 3D coords, non-binary64-lossless coords, and 1e309
        for bad in [
            {"source_format": "wkt", "payload": "POINT (181 0)"},
            {"source_format": "wkt", "payload": "POINT (0 -91)"},
            {"source_format": "wkt", "payload": "POINT (10 20 30)"},
            {"source_format": "wkt", "payload": "POLYGON ((0 0, 0 0, 0 0, 0 0))"},
            {"source_format": "wkt", "payload": "POINT (0.1234567890123456789 0)"},
            {"source_format": "geojson", "payload": {"type": "Point", "coordinates": [True, 0]}},
        ]:
            out_b, ok_b, _ = _run_pair("wkt-geojson-convert", "wkt_geo", bad)
            self.assertTrue(ok_b)
            self.assertEqual(out_b["status"], "invalid", bad)

        with self.assertRaises(ValueError):
            render_mod.render('{"task_id":"wkt-geojson-convert","input":{"wkt_geo":{"source_format":"geojson","payload":{"type":"Point","coordinates":[1e309,0]}}}}')

    def test_rebase_and_mailmap_edges(self) -> None:
        # Mailmap DNS 63-char label boundary and redundant alias rejection
        ok63_out, ok63, _ = _run_pair("sw-git-mailmap-dedupe", "mailmap_gen", {
            "identities": [{"canonical_name": "Ada", "canonical_email": "ada@" + "x" * 63 + ".org", "aliases": []}],
        })
        self.assertTrue(ok63)
        self.assertEqual(ok63_out["status"], "valid")

        bad64_out, ok64, _ = _run_pair("sw-git-mailmap-dedupe", "mailmap_gen", {
            "identities": [{"canonical_name": "Ada", "canonical_email": "ada@" + "x" * 64 + ".org", "aliases": []}],
        })
        self.assertTrue(ok64)
        self.assertEqual(bad64_out["status"], "invalid")

        red_out, ok_r, _ = _run_pair("sw-git-mailmap-dedupe", "mailmap_gen", {
            "identities": [{"canonical_name": "Ada", "canonical_email": "ada@x.org", "aliases": [{"name": "Ada", "email": "ADA@X.ORG"}]}],
        })
        self.assertTrue(ok_r)
        self.assertEqual(red_out["status"], "invalid")

        # Rebase prefix match vs exact match and orphan before target
        out_rb, ok_rb, _ = _run_pair("sw-git-rebase-todo-squash", "rebase_plan", {
            "commits": [
                {"sha": "1000001", "subject": "fixup! feat: later"},
                {"sha": "1000002", "subject": "feat: later"},
                {"sha": "1000003", "subject": "feat: add auth middleware"},
                {"sha": "1000004", "subject": "squash! feat: add auth"},
            ],
        })
        self.assertTrue(ok_rb)
        self.assertEqual(out_rb["orphan_autosquash_shas"], ["1000001"])
        self.assertEqual(out_rb["reordered_count"], 1)
        self.assertEqual([e["sha"] for e in out_rb["todo_entries"]], ["1000001", "1000002", "1000003", "1000004"])
        self.assertEqual(out_rb["todo_entries"][3]["action"], "squash")

    def test_shape_fuzzing_zero_exceptions(self) -> None:
        samples = [json.loads(line) for line in (SKILL_DIR / "evals" / "dev.jsonl").read_text().splitlines()]
        first_per_key = {}
        for c in samples:
            if c["expected"]["status"] == "valid":
                n = json.loads(c["input"])
                k = next(iter(n))
                first_per_key.setdefault(k, (c["task_id"], n[k]))
        hostile = [None, True, False, 0, -1, 1.5, "", " ", [], {}, {"x": 1}]
        for k, (tid, base_spec) in first_per_key.items():
            for field in list(base_spec.keys()):
                for val in hostile:
                    mut = copy.deepcopy(base_spec)
                    mut[field] = val
                    out, ok, msg = _run_pair(tid, k, mut)
                    self.assertTrue(ok, f"{k}.{field}={val!r}: {msg}")
                    self.assertIn(out["status"], ("valid", "invalid", "needs_more_data"))

    def test_wrong_routes_and_malformed_envelopes(self) -> None:
        for env in [
            "not json",
            '{"task_id":"fixed-width-to-csv","input":{"wkt_geo":{}}}',
            '{"task_id":"unknown","input":{"fw_csv":{}}}',
            '{"task_id":"fixed-width-to-csv","input":{"fw_csv":{}},"extra":1}',
        ]:
            with self.assertRaises(ValueError):
                render_mod.render(env)

    def test_review60_regressions(self) -> None:
        # Collinear zero-area polygon rings (WKT & GeoJSON) and 29+ digit WKT values rejected
        for shape in (
            "POLYGON ((0 0,1 1,2 2,0 0))",
            "POLYGON ((0 0,0 1,0 2,0 0))",
            "MULTIPOLYGON (((0 0,1 1,2 2,0 0)))",
            "POINT (1.00000000000000000000000000001 2)",
            "POINT (10 0.10000000000000000000000000001)",
        ):
            out, ok, msg = _run_pair("wkt-geojson-convert", "wkt_geo", {"source_format": "wkt", "payload": shape})
            self.assertTrue(ok, msg)
            self.assertEqual(out["status"], "invalid", shape)
        for typ, coords in [("Polygon", [[[0, 0], [1, 1], [2, 2], [0, 0]]]), ("MultiPolygon", [[[[0, 0], [1, 1], [2, 2], [0, 0]]]])]:
            out, ok, msg = _run_pair("wkt-geojson-convert", "wkt_geo", {"source_format": "geojson", "payload": {"type": typ, "coordinates": coords}})
            self.assertTrue(ok, msg)
            self.assertEqual(out["status"], "invalid", typ)

        # Git autosquash: ambiguous SHA prefix stays orphan pick, nested fixup!/squash! strips chain, subject beats SHA
        out_amb, ok_a, _ = _run_pair("sw-git-rebase-todo-squash", "rebase_plan", {"commits": [
            {"sha": "abcdef01", "subject": "one"},
            {"sha": "abcdef02", "subject": "two"},
            {"sha": "ccccccc", "subject": "fixup! abcdef0"},
        ]})
        self.assertTrue(ok_a)
        self.assertEqual(out_amb["todo_entries"][-1]["action"], "pick")

        for pfx in ("fixup!", "squash!"):
            out_n, ok_n, _ = _run_pair("sw-git-rebase-todo-squash", "rebase_plan", {"commits": [
                {"sha": "1111111", "subject": "one"},
                {"sha": "2222222", "subject": "two"},
                {"sha": "3333333", "subject": f"{pfx} fixup! one"},
            ]})
            self.assertTrue(ok_n)
            self.assertEqual(out_n["todo_entries"][1]["sha"], "3333333")

            out_s, ok_s, _ = _run_pair("sw-git-rebase-todo-squash", "rebase_plan", {"commits": [
                {"sha": "1111111", "subject": "one"},
                {"sha": "2222222", "subject": "1111111"},
                {"sha": "3333333", "subject": f"{pfx} 1111111"},
            ]})
            self.assertTrue(ok_s)
            self.assertEqual(out_s["todo_entries"][-1]["sha"], "3333333")

            # Unambiguous SHA beats partial subject prefix (exact > unambiguous SHA > subject prefix)
            out_sp, ok_sp, _ = _run_pair("sw-git-rebase-todo-squash", "rebase_plan", {"commits": [
                {"sha": "1111111", "subject": "one"},
                {"sha": "2222222", "subject": "1111111 extended"},
                {"sha": "3333333", "subject": f"{pfx} 1111111"},
            ]})
            self.assertTrue(ok_sp)
            self.assertEqual(out_sp["todo_entries"][1]["sha"], "3333333")


if __name__ == "__main__":
    unittest.main()
