"""Unit tests and independent invariant proofs for Suite 32 (std-music-m3u8-pls-playlist-sync)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "skills" / "std-music-m3u8-pls-playlist-sync"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s32_render_test", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("s32_check_test", SKILL_DIR / "scripts" / "check.py")


def _run(tid: str, payload: dict) -> dict:
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    out = RENDER.render(json.dumps({"task_id": tid, "input": payload}, separators=(",", ":"), ensure_ascii=False))
    obj = json.loads(out)
    ok, msg = CHECK.check_output("runtime", {"id": "t", "task_id": tid, "input": raw, "expected": obj}, out)
    assert ok, f"runtime check failed: {msg}"
    return obj


class TestSuite32SyncMediaOps(unittest.TestCase):
    def test_all_dev_and_heldout_round_trip(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows),20 if split == "dev.jsonl" else 12)
            for row in rows:
                out = RENDER.render(json.dumps({"task_id": row["task_id"], "input": json.loads(row["input"])}))
                ok_rt, msg_rt = CHECK.check_output("runtime", row, out)
                self.assertTrue(ok_rt, f"{split}:{row['id']} runtime: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_output("grade", row, out)
                self.assertTrue(ok_gr, f"{split}:{row['id']} grade: {msg_gr}")

    def test_retention_hold_precedence(self) -> None:
        ret = _run("std-archival-retention-schedule", {"retention_eval": {
            "eval_date": "2026-06-01",
            "rules": [{"record_type": "x", "retain_years": 1, "disposition": "destroy"}],
            "records": [
                {"id": "a", "record_type": "x", "trigger_date": "2020-01-01", "legal_hold": True},
                {"id": "b", "record_type": "x", "trigger_date": "2020-01-01", "legal_hold": False},
            ],
        }})
        self.assertEqual(ret["action_counts"], {"destroy": 1, "hold": 1, "retain": 0, "transfer_archive": 0})

    def test_playlist_seconds_and_relative_paths(self):
        def audit(text):
            return _run("std-music-m3u8-pls-playlist-sync",{"playlist_sync":{"playlist_text":text,
                         "library_paths":["dir/a.mp3"]}})
        for text in ["\ufeff#EXTM3U\n#EXTINF:10,a\n./dir/a.mp3\n#EXTINF:7,b\nb.mp3",
                     "[playlist]\nLength2=7\nFile2=b.mp3\nFile1=dir/a.mp3\nLength1=10\nNumberOfEntries=2"]:
            out = audit(text)
            self.assertEqual(out["total_seconds"],17)
            self.assertEqual(out["missing_tracks"],["b.mp3"])
            self.assertEqual(out["found_tracks"],["dir/a.mp3"])
        for text in ["#EXTM3U\n#EXTINF:8,a\na\n#EXTINF:9,b", "#EXTM3U\n#EXTINF:1,a\n#EXTINF:2,b\na",
                     "#EXTM3U\n#EXTINF:2,x\nhttps://example.org/x", "[playlist]\nFile1=a\nFile1=b\nLength1=10",
                     "[playlist]\nFile1=a\nLength2=10", "[playlist]\nNumberOfEntries=2\nFile1=a\nLength1=10"]:
            self.assertEqual(audit(text)["status"],"invalid")

    def test_comic_inventory(self):
        def audit(entries):
            return _run("std-comic-cbz-cbr-archive-lint",{"cbz_lint":{"entries":entries}})
        for entries in [["ComicInfo.xml"],["a.jpg","./a.jpg"],["ComicInfo.xml","Comicinfo.xml","a.jpg"]]:
            self.assertEqual(audit(entries)["status"],"invalid")
        output = audit(["2.png","10.png","1.png","._a.jpg"])
        self.assertEqual(output["natural_page_order"],["1.png","2.png","10.png"])
        self.assertEqual(output["junk_files"],["._a.jpg"])
        self.assertFalse(output["compliant"])

    def test_duplicate_labels(self):
        def audit(labels):
            return _run("std-controlled-vocab-skos-lint",{"skos_lint":{
                "top_concepts":["x","y"],"concepts":[{"id":k,"pref_labels":labels} for k in "xy"]}})
        self.assertEqual(audit({"EN":"a","en":"b"})["status"],"invalid")
        labels = audit({"en":"Hello","fr":"Salut"})["duplicate_pref_labels"]
        self.assertEqual([d["lang"] for d in labels],["en","fr"])
        self.assertTrue(all(d["concepts"]==["x","y"] for d in labels))

    def test_retention_calendar(self):
        def audit(start):
            return _run("std-archival-retention-schedule",{"retention_eval":{
                "eval_date":"2025-02-28","rules":[dict(record_type="r",retain_years=1,disposition="transfer_archive")],
                "records":[dict(id="id1",record_type="r",trigger_date=start)]}})
        self.assertEqual(audit("9999-01-01")["status"],"invalid")
        self.assertEqual(audit("2024-02-29")["decisions"][0]["expiration_date"],"2025-02-28")

    def test_skos_asymmetry(self):
        sk = _run("std-controlled-vocab-skos-lint", {"skos_lint": {
            "top_concepts": ["a"],
            "concepts": [
                {"id": "a", "pref_labels": {"en": "Root"}, "narrower": ["b"]},
                {"id": "b", "pref_labels": {"en": "Child"}},
            ],
        }})
        self.assertFalse(sk["compliant"])
        self.assertIn("ASYMMETRIC_BROADER_NARROWER", sk["issues"])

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
        self.assertEqual(seen_tids,set(RENDER.TASKS))
        with self.assertRaises(ValueError):
            RENDER.render(json.dumps({"task_id": "std-comic-cbz-cbr-archive-lint", "input": {"skos_lint": {}}}))
        with self.assertRaises(ValueError):
            RENDER.render('{"task_id":"std-music-m3u8-pls-playlist-sync","input":{"playlist_sync":{}},"extra":1}')


if __name__ == "__main__":
    unittest.main()
