"""Unit tests for ops-media-book-spine-cover-calc (9 media/maker QA standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "ops-media-book-spine-cover-calc"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("fmt10j_render", SKILL / "scripts" / "render.py")
CHECK = _load("fmt10j_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, f'{{"input":{raw},"task_id":"{tid}"}}'


class TestOpsMediaBookSpineCoverCalc(unittest.TestCase):
    def test_pages_per_inch_and_sheet_caliper_agree(self) -> None:
        trim = {"trim_width_in": 6, "trim_height_in": 9, "page_count": 320}
        expected = {
            "task_id": SKILL.name, "status": "valid", "sheets": 160,
            "spine_width_in": 0.8, "spine_width_pt": 57.6,
            "wrap_width_in": 13.05, "wrap_width_pt": 939.6,
            "wrap_height_in": 9.25, "wrap_height_pt": 666.0,
        }
        for stock in ({"ppi": 400}, {"caliper_in": 0.005}):
            raw, env = _wrap({"book_spine": {**trim, **stock}})
            out = RENDER.render(env)
            self.assertEqual(json.loads(out), expected)
            self.assertEqual(CHECK.check_runtime(raw, out), [])
            half = json.dumps(dict(expected, spine_width_in=0.4, spine_width_pt=28.8,
                                   wrap_width_in=12.65, wrap_width_pt=910.8))
            self.assertTrue(CHECK.check_runtime(raw, half))
            self.assertTrue(CHECK.check_grade({"input": raw, "expected": expected}, half))

    def test_round_points_from_exact_spine_width(self) -> None:
        raw, env = _wrap({"book_spine": {"trim_width_in": 6, "trim_height_in": 9,
                                         "page_count": 2, "ppi": 142, "bleed_in": 0}})
        out = RENDER.render(env)
        self.assertEqual(CHECK.check_runtime(raw, out), [])
        self.assertEqual(json.loads(out)["spine_width_pt"], 1.01)
        self.assertEqual(json.loads(out)["wrap_width_in"], 12.0141)

    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 36)
        self.assertEqual(len(ho), 51)
        seen: set[str] = set()
        for row in dev + ho:
            raw = row["input"]
            self.assertNotIn(raw, seen)
            seen.add(raw)
            doc = json.loads(raw)
            tid = CHECK.KEY_TO_TASK[next(iter(doc))]
            env = f'{{"input":{raw},"task_id":"{tid}"}}'
            out = RENDER.render(env)
            self.assertEqual(CHECK.check_runtime(raw, out), [], row["id"])
            self.assertEqual(CHECK.check_grade(row, out), [], row["id"])

    def test_mutations_and_wrong_routes_fail(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        for row in dev[:12]:
            raw = row["input"]
            exp = dict(row["expected"])
            bad = dict(exp)
            bad["task_id"] = "ops-maker-soap-lye-saponify" if exp["task_id"] != "ops-maker-soap-lye-saponify" else "ops-media-book-spine-cover-calc"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
            for k, v in list(exp.items()):
                if type(v) is bool:
                    mut = dict(exp)
                    mut[k] = int(v)
                    self.assertTrue(CHECK.check_runtime(raw, json.dumps(mut)))
                    break
                if type(v) is int and k != "task_id":
                    mut = dict(exp)
                    mut[k] = v + 1
                    self.assertTrue(CHECK.check_runtime(raw, json.dumps(mut)))
                    break
        self.assertTrue(CHECK.check_runtime("{}", "not json"))
        self.assertTrue(CHECK.check_runtime("{}", "[]"))
        with self.assertRaises(ValueError):
            RENDER.render("garbage")

    def test_smpte_df_bijection_and_domain_boundaries(self) -> None:
        # SMPTE 29.97 DF exact drop boundaries: 1799 -> 00:00:59;29, 1800 -> 00:01:00;02, 17982 -> 00:10:00;00
        expected_29 = {
            0: "00:00:00;00",
            1799: "00:00:59;29",
            1800: "00:01:00;02",
            17981: "00:09:59;29",
            17982: "00:10:00;00",
            17983: "00:10:00;01",
            2589407: "23:59:59;29",
        }
        for idx, want in expected_29.items():
            raw, env = _wrap({"smpte_tc": {"frame_index": idx, "fps_mode": "29.97", "drop_frame": True}})
            res = json.loads(RENDER.render(env))
            self.assertEqual(res["timecode"], want)
            self.assertEqual(CHECK.check_runtime(raw, json.dumps(res)), [])

        # SMPTE 59.94 DF exact drop boundaries: 3599 -> 00:00:59;59, 3600 -> 00:01:00;04, 35964 -> 00:10:00;00
        for idx, want in ((3599, "00:00:59;59"), (3600, "00:01:00;04"), (35964, "00:10:00;00"), (5178815, "23:59:59;59")):
            raw, env = _wrap({"smpte_tc": {"frame_index": idx, "fps_mode": "59.94", "drop_frame": True}})
            res = json.loads(RENDER.render(env))
            self.assertEqual(res["timecode"], want)
            self.assertEqual(CHECK.check_runtime(raw, json.dumps(res)), [])

        # Soap lye exact 25% and 40% concentration boundaries
        # 100g olive -> 13.5g NaOH at 0% superfat. 25% conc -> water = 40.5g; 40% conc -> water = 20.25g
        for water, want_ok in ((40.5, True), (40.51, False), (20.25, True), (20.24, False)):
            raw, env = _wrap({"soap_lye": {
                "lye_type": "NaOH", "superfat_pct": 0, "water_g": water,
                "oils": [{"name": "olive", "weight_g": 100}],
            }})
            res = json.loads(RENDER.render(env))
            self.assertEqual(res["lye_conc_ok"], want_ok)
            self.assertEqual(CHECK.check_runtime(raw, json.dumps(res)), [])

        # Heatset insert minimum depth & boss OD never round down below minimum
        for ilen, wall, want_depth, want_od in (
            (4.121, 1.231, 5.13, 6.47),
            (4.120, 1.230, 5.12, 6.46),
            (5.0001, 1.0001, 6.01, 6.01),
        ):
            raw_h, env_h = _wrap({"heatset_boss": {
                "thread_size": "M3", "hole_type": "straight",
                "insert_length_mm": ilen, "min_wall_mm": wall,
            }})
            rh = json.loads(RENDER.render(env_h))
            self.assertEqual(rh["min_hole_depth_mm"], want_depth)
            self.assertEqual(rh["min_boss_od_mm"], want_od)
            self.assertGreaterEqual(rh["min_hole_depth_mm"], ilen + 1.0)
            self.assertGreaterEqual(rh["min_boss_od_mm"], 4.0 + 2.0 * wall)
            self.assertEqual(CHECK.check_runtime(raw_h, json.dumps(rh)), [])

        # Unicode line-separator preservation in JSON string values
        raw_u = json.dumps({"vo_wpm": {"cues": [{"id": "u1", "text": "Line\u2028break\u2029here\u0085ok", "slot_seconds": 5}]}}, ensure_ascii=False)
        env_u = f'{{"input":{raw_u},"task_id":"ops-media-voiceover-script-wpm"}}'
        out_u = RENDER.render(env_u)
        self.assertEqual(json.loads(out_u)["status"], "valid")
        self.assertEqual(CHECK.check_runtime(raw_u, out_u), [])

    def test_adversarial_shapes_and_extreme_numbers(self) -> None:
        cases = [
            {"book_spine": None},
            {"book_spine": [1, 2]},
            {"book_spine": {"trim_width_in": 6, "trim_height_in": 9, "page_count": 200, "caliper_in": 0.004, "bleed_in": 5e-324}},
            {"cmyk_tac": {"tac_cap_pct": True, "samples": [{"page": 1, "x_mm": 0, "y_mm": 0, "c": 50, "m": 50, "y": 50, "k": 50}]}},
            {"smpte_tc": {"frame_index": 100, "fps_mode": "29.97", "drop_frame": 1}},
            {"heatset_boss": {"thread_size": ["M3"], "hole_type": {"a": 1}, "insert_length_mm": 5, "min_wall_mm": 1.6}},
            {"soap_lye": {"lye_type": "NaOH", "superfat_pct": 1e-100, "water_g": 200, "oils": [{"name": "olive", "weight_g": 500}]}},
        ]
        for doc in cases:
            raw, env = _wrap(doc)
            out = RENDER.render(env)
            obj = json.loads(out)
            self.assertIn(obj["status"], ("invalid", "needs_more_data"))
            self.assertEqual(CHECK.check_runtime(raw, out), [])
        huge_raw = '{"book_spine":{"trim_width_in":6,"trim_height_in":9,"page_count":' + ("8" * 4500) + ',"caliper_in":0.004}}'
        huge_env = f'{{"input":{huge_raw},"task_id":"ops-media-book-spine-cover-calc"}}'
        huge_out = RENDER.render(huge_env)
        self.assertEqual(json.loads(huge_out)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(huge_raw, huge_out), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"heatset_boss": {"thread_size": "M3", "hole_type": "straight", "insert_length_mm": 5.7, "min_wall_mm": 1.6}})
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
