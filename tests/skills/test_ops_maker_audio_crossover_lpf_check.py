from __future__ import annotations

import copy
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-maker-audio-crossover-lpf"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("fmt10g_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("fmt10g_check", SKILL_DIR / "scripts" / "check.py")


class OpsMakerAudioCrossoverLpfTests(unittest.TestCase):
    def _all_cases(self) -> list[dict]:
        rows = []
        for split in ("dev.jsonl", "heldout.jsonl"):
            for line in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rows.append(json.loads(line))
        return rows

    def test_splits_render_and_check_parity(self) -> None:
        dev = [json.loads(x) for x in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        held = [json.loads(x) for x in (SKILL_DIR / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertEqual(len(dev), 38)
        self.assertGreaterEqual(len(held), 32)
        all_rows = dev + held
        self.assertEqual(len({r["input"] for r in all_rows}), len(all_rows))
        for case in all_rows:
            obj = json.loads(case["input"])
            key = next(iter(obj.keys()))
            tid = CHECK.KEY_TO_TASK[key]
            env = f"TASK: {tid}\nBEGIN_DOC\n{case['input']}\nEND_DOC"
            out_text = RENDER.render(env)
            out_obj = json.loads(out_text)
            self.assertTrue(CHECK._strict_eq(out_obj, case["expected"]), f"mismatch on {case['id']}")
            self.assertEqual(CHECK.check_runtime(case["input"], out_text), [])
            self.assertEqual(CHECK.check_grade(case, out_text), [])
            for other_tid in CHECK.EVALUATORS:
                if other_tid == tid:
                    continue
                with self.assertRaises(ValueError):
                    RENDER.render(f"TASK: {other_tid}\nBEGIN_DOC\n{case['input']}\nEND_DOC")
                wrong = dict(out_obj, task_id=other_tid)
                self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(wrong)))

    def test_mutations_and_envelope_rejections(self) -> None:
        for case in self._all_cases():
            exp = case["expected"]
            for k, v in exp.items():
                mut = copy.deepcopy(exp)
                if type(v) is bool:
                    mut[k] = 1 if v else 0
                elif type(v) is int:
                    mut[k] = v + 1
                elif type(v) is float:
                    mut[k] = v + 0.01
                elif isinstance(v, str):
                    mut[k] = v + "_x"
                elif isinstance(v, list):
                    mut[k] = v + ["__mut__"]
                else:
                    mut[k] = "__mut__"
                txt = json.dumps(mut)
                self.assertTrue(CHECK.check_runtime(case["input"], txt), f"runtime accepted mut {case['id']}.{k}")
                self.assertTrue(CHECK.check_grade(case, txt), f"grade accepted mut {case['id']}.{k}")
        for bad_env in (
            "",
            "TASK: ops-maker-audio-crossover-lpf\n{\"crossover_lpf\":{}}\nEND_DOC",
            "TASK: ops-maker-audio-crossover-lpf\nBEGIN_DOC\n{\"crossover_lpf\":{},\"crossover_lpf\":{}}\nEND_DOC",
            "TASK: ops-maker-audio-crossover-lpf\nBEGIN_DOC\n{\"crossover_lpf\":{\"r_ohm\":NaN}}\nEND_DOC",
            "TASK: ops-maker-dolly-focal-hyperfocal\nBEGIN_DOC\n{\"hyperfocal\":{}}\nEND_DOC",
            "TASK: ops-maker-stepper-vref-tmc-calc\nBEGIN_DOC\n{\"tmc_vref\":{}}\nEND_DOC",
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_registry_extensions_and_fuzzing(self) -> None:
        def _all_finite(x):
            if isinstance(x, float):
                return math.isfinite(x)
            if isinstance(x, dict):
                return all(_all_finite(v) for v in x.values())
            if isinstance(x, list):
                return all(_all_finite(v) for v in x)
            return True

        # 1. Linkwitz-Riley 2nd-order crossover + reject order 1 LR
        lr2 = json.loads(RENDER.render('TASK: ops-maker-audio-crossover-lpf\nBEGIN_DOC\n{"crossover_lpf":{"r_ohm":8,"fc_hz":2000,"order":2,"alignment":"linkwitz_riley"}}\nEND_DOC'))
        self.assertEqual(lr2["topology"], "linkwitz_riley_2nd")
        lr1 = json.loads(RENDER.render('TASK: ops-maker-audio-crossover-lpf\nBEGIN_DOC\n{"crossover_lpf":{"r_ohm":8,"fc_hz":2000,"order":1,"alignment":"linkwitz_riley"}}\nEND_DOC'))
        self.assertEqual(lr1["status"], "invalid")

        # 2. Timelapse shutter safety & battery pack count
        tl = json.loads(RENDER.render('TASK: ops-maker-camera-timelapse-plan\nBEGIN_DOC\n{"timelapse_plan":{"event_duration_min":60,"clip_duration_sec":30,"fps":30,"raw_mb_per_frame":25,"max_shutter_sec":2,"shots_per_battery":400}}\nEND_DOC'))
        self.assertTrue(tl["shutter_safe"])
        self.assertEqual(tl["battery_packs_needed"], 3)

        # 3. Kiln glaze SG water dilution
        gz = json.loads(RENDER.render('TASK: ops-maker-ceramics-kiln-shrink\nBEGIN_DOC\n{"kiln_shrink":{"shrinkage_pct":12,"mode":"wet_to_fired","dimensions_mm":{"h":100},"glaze_sg":{"current_sg":1.55,"target_sg":1.45,"volume_ml":1000}}}\nEND_DOC'))
        self.assertEqual(gz["glaze_adjustment"]["action"], "add_water")
        self.assertEqual(gz["glaze_adjustment"]["water_add_ml"], 222.2)

        # 4. Coax frequency curve interpolation
        cx = json.loads(RENDER.render('TASK: ops-maker-coax-cable-loss-db\nBEGIN_DOC\n{"coax_loss":{"tx_watts":50,"cable_length_ft":100,"freq_mhz":146,"loss_curve_db_per_100ft":[{"freq_mhz":100,"db_per_100ft":1.2},{"freq_mhz":200,"db_per_100ft":1.8}],"antenna_gain_dbi":6,"connector_loss_db":0.5}}\nEND_DOC'))
        self.assertEqual(cx["interpolated_loss_db_per_100ft"], 1.476)
        self.assertEqual(cx["feedline_loss_db"], 1.476)

        # 5. Fiber exact 3 dB safety margin boundary (headroom 0.0 -> pass, -0.001 -> fail)
        f_ok = json.loads(RENDER.render('TASK: ops-maker-fiber-attenuation-budget\nBEGIN_DOC\n{"fiber_budget":{"length_km":10,"fiber_loss_db_per_km":1.0,"splice_count":10,"splice_loss_db":0.1,"connector_pairs":2,"connector_loss_db":0.5,"tx_power_dbm":-5,"rx_sensitivity_dbm":-20,"safety_margin_db":3}}\nEND_DOC'))
        self.assertEqual((f_ok["headroom_db"], f_ok["pass_budget"]), (0.0, True))
        f_no = json.loads(RENDER.render('TASK: ops-maker-fiber-attenuation-budget\nBEGIN_DOC\n{"fiber_budget":{"length_km":10.01,"fiber_loss_db_per_km":1.0,"splice_count":10,"splice_loss_db":0.1,"connector_pairs":2,"connector_loss_db":0.5,"tx_power_dbm":-5,"rx_sensitivity_dbm":-20,"safety_margin_db":3}}\nEND_DOC'))
        self.assertFalse(f_no["pass_budget"])

        # 6. Exact boardfoot repeating fraction sum
        bf = json.loads(RENDER.render('TASK: ops-maker-wood-boardfoot-cost\nBEGIN_DOC\n{"boardfoot_cost":{"pieces":[{"id":"p1","thickness_in":1,"width_in":1,"length_in":16,"qty":9}],"waste_pct":0,"price_per_bdft":10}}\nEND_DOC'))
        self.assertEqual((bf["net_bdft"], bf["gross_bdft"], bf["order_bdft"], bf["order_cost_usd"]), (1.0, 1.0, 1, 10.0))

        # 7. Extreme small floats & type fuzzing
        tiny = [5e-324, sys.float_info.min, 1e-100, 1e-35, 1e-9, -1, 0, True, False, None, "x", [], {}]
        sample_valid = {
            "crossover_lpf": {"r_ohm": 8, "fc_hz": 2000, "order": 2, "alignment": "linkwitz_riley"},
            "timelapse_plan": {"event_duration_min": 60, "clip_duration_sec": 30, "fps": 30, "raw_mb_per_frame": 25, "max_shutter_sec": 2, "shots_per_battery": 400},
            "candle_wax": {"jar_fill_ml": 250, "wax_sg": 0.9, "fragrance_pct": 8, "jar_count": 10},
            "kiln_shrink": {"shrinkage_pct": 12, "mode": "wet_to_fired", "dimensions_mm": {"h": 150, "d": 100}, "glaze_sg": {"current_sg": 1.5, "target_sg": 1.4, "volume_ml": 500}},
            "coax_loss": {"tx_watts": 50, "cable_length_ft": 100, "loss_db_per_100ft": 1.5, "antenna_gain_dbi": 6, "connector_loss_db": 0.5},
            "fiber_budget": {"length_km": 10, "fiber_loss_db_per_km": 0.35, "splice_count": 4, "splice_loss_db": 0.1, "connector_pairs": 2, "connector_loss_db": 0.5, "tx_power_dbm": -3, "rx_sensitivity_dbm": -20, "safety_margin_db": 3},
            "mitre_bevel": {"sides": 4, "tilt_deg": 20},
            "boardfoot_cost": {"pieces": [{"id": "a", "thickness_in": 1, "width_in": 6, "length_in": 48, "qty": 4}], "waste_pct": 15, "price_per_bdft": 8.5},
        }
        for key, base in sample_valid.items():
            tid = CHECK.KEY_TO_TASK[key]
            for fkey in base:
                for tv in tiny:
                    cand = copy.deepcopy(base)
                    cand[fkey] = tv
                    raw_in = json.dumps({key: cand}, separators=(",", ":"))
                    r_out = json.loads(RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw_in}\nEND_DOC"))
                    c_tid, c_out = CHECK.recompute(raw_in)
                    self.assertEqual(c_tid, tid)
                    self.assertTrue(CHECK._strict_eq(r_out, c_out), f"fuzz parity fail {key}.{fkey}={tv!r}")
                    self.assertTrue(_all_finite(r_out), f"non-finite {r_out}")
                    self.assertEqual(CHECK.check_runtime(raw_in, json.dumps(r_out)), [])

    def test_cli_entrypoints(self) -> None:
        sample = json.loads((SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
        tid = sample["expected"]["task_id"]
        env = f"TASK: {tid}\nBEGIN_DOC\n{sample['input']}\nEND_DOC\n"
        with tempfile.TemporaryDirectory() as td:
            inpath = Path(td) / "in.txt"
            inpath.write_text(env, encoding="utf-8")
            r = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(inpath)], text=True, capture_output=True, check=True)
            cpath = Path(td) / "case.json"
            opath = Path(td) / "out.txt"
            cpath.write_text(json.dumps(sample), encoding="utf-8")
            opath.write_text(r.stdout, encoding="utf-8")
            for mode in ("runtime", "grade"):
                p = subprocess.run(
                    [sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(cpath), "--output", str(opath)],
                    text=True, capture_output=True, check=True,
                )
                self.assertEqual(p.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
