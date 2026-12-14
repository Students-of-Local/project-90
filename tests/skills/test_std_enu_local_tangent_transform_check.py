"""Unit tests and physical/geodesic identity proofs for Suite 27 (std-enu-local-tangent-transform)."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "skills" / "std-enu-local-tangent-transform"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s27_render_test", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("s27_check_test", SKILL_DIR / "scripts" / "check.py")


def _run(tid: str, payload: dict) -> dict:
    raw = json.dumps(payload, separators=(",", ":"))
    out = RENDER.render(json.dumps({"task_id": tid, "input": payload}, separators=(",", ":")))
    obj = json.loads(out)
    ok, msg = CHECK.check_output("runtime", {"id": "t", "task_id": tid, "input": raw, "expected": obj}, out)
    assert ok, f"runtime check failed: {msg}"
    return obj


class TestSuite27EngineeringScience(unittest.TestCase):
    def test_all_dev_and_heldout_round_trip(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()]
            self.assertGreaterEqual(len(rows), 48)
            for row in rows:
                out = RENDER.render(json.dumps({"task_id": row["task_id"], "input": json.loads(row["input"])}))
                ok_rt, msg_rt = CHECK.check_output("runtime", row, out)
                self.assertTrue(ok_rt, f"{split}:{row['id']} runtime: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_output("grade", row, out)
                self.assertTrue(ok_gr, f"{split}:{row['id']} grade: {msg_gr}")

    def test_enu_orthogonality_and_vincenty_round_trip(self) -> None:
        enu = _run("std-enu-local-tangent-transform", {"enu_transform": {"origin_lat": 40.0, "origin_lon": -80.0, "dx_m": 300.0, "dy_m": -400.0, "dz_m": 500.0}})
        self.assertAlmostEqual(enu["slant_range_m"], math.sqrt(300.0 ** 2 + 400.0 ** 2 + 500.0 ** 2), places=3)

        inv = _run("std-geodesic-vincenty-dist-az", {"vincenty_geo": {"op": "inverse", "lat1": 40.440625, "lon1": -79.995886, "lat2": 41.878114, "lon2": -87.629798}})
        drc = _run("std-geodesic-vincenty-dist-az", {"vincenty_geo": {"op": "direct", "lat1": 40.440625, "lon1": -79.995886, "azimuth_deg": inv["forward_azimuth_deg"], "distance_m": inv["distance_m"]}})
        self.assertAlmostEqual(drc["lat2"], 41.878114, places=4)
        self.assertAlmostEqual(drc["lon2"], -87.629798, places=4)
        self.assertAlmostEqual(drc["back_azimuth_deg"], inv["back_azimuth_deg"], places=2)

    def test_physics_identities(self) -> None:
        # HWE exact equilibrium => chi2 == 0, p_value == 1, f_is == 0
        hwe = _run("std-hardy-weinberg-chi-square", {"hwe_test": {"n_aa": 25, "n_ab": 50, "n_bb": 25}})
        self.assertEqual(hwe["chi_square"], 0.0)
        self.assertEqual(hwe["p_value"], 1.0)
        self.assertEqual(hwe["f_is"], 0.0)

        # Optics Fresnel energy conservation R + T == 1 and TIR
        opt = _run("std-optics-snell-fresnel-thinlens", {"optics_calc": {"mode": "refraction", "n1": 1.0, "n2": 1.5, "theta_i_deg": 30.0}})
        self.assertAlmostEqual(opt["r_unpol"] + opt["t_unpol"], 1.0, places=6)
        tir = _run("std-optics-snell-fresnel-thinlens", {"optics_calc": {"mode": "refraction", "n1": 1.5, "n2": 1.0, "theta_i_deg": 60.0}})
        self.assertTrue(tir["tir"])
        self.assertEqual(tir["r_unpol"], 1.0)

        # IIR biquad lowpass DC gain == 1, Nyquist gain == 0, stable
        bq = _run("std-iir-biquad-bilinear-coeffs", {"iir_biquad": {"filter_type": "lowpass", "fs_hz": 48000, "fc_hz": 1000, "q": 0.707107}})
        self.assertTrue(bq["stable"])
        self.assertAlmostEqual(bq["dc_gain"], 1.0, places=4)
        self.assertAlmostEqual(bq["nyquist_gain"], 0.0, places=4)

        # FDA Vitamin D round-trip
        vd = _run("std-fda-dietary-supplement-iu-mcg", {"fda_iu": {"nutrient": "vitamin_d", "op": "iu_to_metric", "value": 1000}})
        self.assertEqual(vd["metric_value"], 25.0)
        vb = _run("std-fda-dietary-supplement-iu-mcg", {"fda_iu": {"nutrient": "vitamin_d", "op": "metric_to_iu", "value": 25.0}})
        self.assertEqual(vb["iu_value"], 1000.0)

    def test_mutations_and_wrong_routes_rejected(self) -> None:
        row = json.loads((SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
        mut = dict(row["expected"])
        mut["east_m"] = round(mut["east_m"] + 0.1, 4)
        self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
        self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])
        with self.assertRaises(ValueError):
            RENDER.render(json.dumps({"task_id": "std-photometry-lux-lumen-candela", "input": json.loads(row["input"])}))
        with self.assertRaises(ValueError):
            RENDER.render('{"task_id":"std-enu-local-tangent-transform","input":{"enu_transform":{}},"extra":1}')


if __name__ == "__main__":
    unittest.main()
