"""Unit tests and independent invariant proofs for Suite 33 (std-photo-burst-gps-geotag-join)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "skills" / "std-photo-burst-gps-geotag-join"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s33_render_test", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("s33_check_test", SKILL_DIR / "scripts" / "check.py")


def _run(tid: str, payload: dict) -> dict:
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    out = RENDER.render(json.dumps({"task_id": tid, "input": payload}, separators=(",", ":"), ensure_ascii=False))
    obj = json.loads(out)
    ok, msg = CHECK.check_output("runtime", {"id": "t", "task_id": tid, "input": raw, "expected": obj}, out)
    assert ok, f"runtime check failed: {msg}"
    return obj


class TestSuite33DataLibraryOps(unittest.TestCase):
    def test_all_dev_and_heldout_round_trip(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), {"dev.jsonl": 25, "heldout.jsonl": 15}[split])
            for row in rows:
                out = RENDER.render(json.dumps({"task_id": row["task_id"], "input": json.loads(row["input"])}))
                ok_rt, msg_rt = CHECK.check_output("runtime", row, out)
                self.assertTrue(ok_rt, f"{split}:{row['id']} runtime: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_output("grade", row, out)
                self.assertTrue(ok_gr, f"{split}:{row['id']} grade: {msg_gr}")

    def test_antimeridian_geotag_and_holdings_conservation(self) -> None:
        gt = _run("std-photo-burst-gps-geotag-join", {"photo_geotag": {
            "max_gap_seconds": 120,
            "trackpoints": [
                {"time": "2026-01-01T00:00:00Z", "lat": 0.0, "lon": 179.0, "ele": 10.0},
                {"time": "2026-01-01T00:01:00Z", "lat": 0.0, "lon": -179.0, "ele": 30.0},
            ],
            "photos": [{"id": "mid", "time": "2026-01-01T00:00:30Z"}],
        }})
        self.assertTrue(gt["results"][0]["tagged"])
        self.assertEqual(abs(gt["results"][0]["lon"]), 180.0)
        self.assertEqual(gt["results"][0]["ele"], 20.0)

        hl = _run("std-niso-ansi-z39-71-holdings", {"serial_holdings": {"spec": "v.1-v.3, v.3-v.5, v.8"}})
        self.assertEqual(hl["covered_ranges"], [[1, 5], [8, 8]])
        self.assertEqual(hl["missing_ranges"], [[6, 7]])
        self.assertEqual(hl["total_covered"] + hl["total_missing"], 8)

    def test_ns_and_duplicate_photos(self):
        stamp = "2025-03-30T02:00:00.00000000"
        tr = [{"time": stamp + str(i) + "Z", "lat": i, "lon": 12} for i in [9, 1]]
        ph = {"id": "cam", "time": "2025-03-30T03:00:00.000000005+01:00"}
        spec = {"trackpoints": tr, "photos": [ph]}
        def report():
            return _run(RENDER.KEY_TO_TASK["photo_geotag"], {"photo_geotag": spec})
        self.assertEqual(report()["results"][0]["lat"], 5.0)
        spec["max_gap_seconds"] = 7e-9
        self.assertEqual(report()["results"][0]["reason"], "GAP_EXCEEDED")
        spec["photos"].append(ph)
        self.assertEqual(report()["status"], "invalid")

    def test_workbook_quoted_text_tables_and_aliases(self):
        cell = {"ref": "Log!XFD1048576", "formula": '=IF(A1,"#REF!",SUM(Sales[Cost]))'}
        def report():
            return _run(RENDER.KEY_TO_TASK["sheet_audit"], {"sheet_audit": {"sheets": ["Log"], "cells": [cell]}})
        self.assertTrue(report()["compliant"])
        cell["refs"] = ["'LOG'!$xfd$1048576"]
        self.assertTrue(report()["has_cycle"])
        cell["refs"] = ["XFE1"]
        self.assertEqual(report()["status"], "invalid")

    def test_archive_occupied_and_unsafe(self):
        episodes = [{"guid": "s", "title": "Spring", "pub_date": "2024-03-01"}]
        local = [{"guid": "s", "filename": "early.mp3"}, {"guid": "f", "filename": "2024-03-01_Spring.mp3"}]
        def report():
            return _run(RENDER.KEY_TO_TASK["podcast_plan"], {"podcast_plan": {"episodes": episodes, "local_files": local}})
        self.assertEqual(report()["rename_plan"][0]["to"], "2024-03-01_Spring-2.mp3")
        for path in ["../x.mp3", "/archive/x.mp3", "EARLY.MP3", "x.wav"]:
            local[1]["filename"] = path
            self.assertEqual(report()["status"], "invalid")

    def test_duplicate_groups_and_style_text(self):
        text = 'z\t1\tA\nA\t2\tB\nZ\t3\tA\na\t4\tB\nx style="y"\t<i STYLE=foo>ok</i>\tA::C'
        out = _run(RENDER.KEY_TO_TASK["anki_clean"], {"anki_clean": {"tsv_text": text}})
        self.assertEqual(out["duplicate_fronts"], [{"front_key": "a", "rows": [2, 4]}, {"front_key": "z", "rows": [1, 3]}])
        self.assertEqual(out["notes"][-1]["front"], 'x style="y"')
        self.assertEqual(out["notes"][-1]["back"], "<i>ok</i>")

    def test_holdings_reject_missing_parts(self):
        for spec in ["1,,3", ",2", "v.4,", "9" * 5000]:
            self.assertEqual(_run(RENDER.KEY_TO_TASK["serial_holdings"], {"serial_holdings": {"spec": spec}})["status"], "invalid")

    def test_mutations_and_wrong_routes_rejected(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()]
        seen_tids = set()
        for row in rows:
            if row["expected"]["status"] != "valid" or row["task_id"] in seen_tids:
                continue
            seen_tids.add(row["task_id"])
            mut = dict(row["expected"])
            mut["status"] = "invalid"
            self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
            self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])
        self.assertEqual(len(seen_tids), 5)
        with self.assertRaises(ValueError):
            RENDER.render(json.dumps({"task_id": "std-podcast-feed-archive-plan", "input": {"serial_holdings": {"spec": "1990"}}}))
        with self.assertRaises(ValueError):
            RENDER.render('{"task_id":"std-podcast-feed-archive-plan","input":{"podcast_plan":{}},"extra":1}')


if __name__ == "__main__":
    unittest.main()
