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
            self.assertEqual(len(rows), {'dev.jsonl': 32, 'heldout.jsonl': 24}[split])
            self.assertEqual(set(RENDER.TASKS), {r["task_id"] for r in rows})
            for task in RENDER.TASKS:
                self.assertEqual({r["expected"]["status"] for r in rows if r["task_id"] == task},
                                 {"valid", "invalid", "needs_more_data"})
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

    def test_position_boundary_before_rounding(self):
        for x, want in [(0.05, True), (0.0500000002, False), (0.0499999998, True)]:
            pos = _run("std-gdt-true-position-bonus", {"gdt_pos": {
                "dx": x, "dy": 0, "stated_tol": 0.1, "mmc_size": 1,
                "lmc_size": 2, "measured_size": 1.1}})
            self.assertIs(pos["passed"], want)
            self.assertIs(pos["margin"] >= 0, want)
        for feature, mmc, lmc in (("hole", 10, 11), ("shaft", 11, 10)):
            for modifier in ("MMC", "LMC"):
                pos = _run("std-gdt-true-position-bonus", {"gdt_pos": {
                    "feature_type": feature, "modifier": modifier, "dx": 0.3, "dy": 0,
                    "mmc_size": mmc, "lmc_size": lmc, "measured_size": 10.5, "stated_tol": 0.1}})
                self.assertIs(pos["passed"], True)
                self.assertEqual(pos["margin"], 0)

    def test_limits_and_cancellation(self):
        gum = _run("std-measurement-uncertainty-gum", {
            "gum_uncert": {"type_a_samples": [9e14, 9e14 + 0.125]}})
        self.assertEqual(gum["type_a_u"], 0.0625)
        hx = _run("std-heat-exchanger-lmtd-ntu", {"hx_lmtd": {
            "th_in_c": 200, "th_out_c": 190, "tc_in_c": 40, "tc_out_c": 50.000000002,
            "c_hot_w_k": 100000, "c_cold_w_k": 100000}})
        self.assertEqual(hx["lmtd_k"], 150)
        self.assertAlmostEqual(hx["ua_w_k"], 6666.6667, places=4)
        for theta in (1e-7, 180, 360):
            photo = _run("std-photometry-lux-lumen-candela", {"photometry": {
                "lumens": 1, "beam_angle_deg": theta, "distance_m": 1}})
            self.assertGreater(photo["solid_angle_sr"], 0)
            self.assertAlmostEqual(photo["solid_angle_sr"] * photo["candela"], 1, delta=0.001)
        for bad in (10**350, 1e-300, False):
            photo = _run("std-photometry-lux-lumen-candela", {"photometry": {
                "lumens": 1, "beam_angle_deg": bad, "distance_m": 1}})
            self.assertEqual(photo["status"], "invalid")

    def test_bearing_wrap_and_poles(self):
        pole = _run("std-geodesic-vincenty-dist-az", {"vincenty_geo": {
            "op": "inverse", "lat1": 90, "lon1": 13, "lat2": 90, "lon2": -80}})
        self.assertEqual((pole["distance_m"], pole["forward_azimuth_deg"], pole["back_azimuth_deg"]), (0, 0, 0))
        north = _run("std-enu-local-tangent-transform", {"enu_transform": {
            "origin_lat": 0, "origin_lon": 0, "dx_m": 0, "dy_m": -1e-8, "dz_m": 1}})
        self.assertEqual(north["azimuth_deg"], 0)

    def test_hydraulics_and_resistor_bounds(self):
        flow = _run("std-hydrology-manning-open-channel", {"manning_flow": {
            "bottom_width_m": 4, "depth_m": 2, "slope_m_per_m": 0.01, "manning_n": 0.02}})
        self.assertEqual(flow["hydraulic_radius_m"], 1)
        self.assertEqual(flow["discharge_m3_s"], 40)
        amp = _run("std-opamp-gain-noise-stability", {"opamp_calc": {
            "topology": "inverting", "r1_ohm": 1000, "r2_ohm": 5000, "tol_pct": 1}})
        self.assertEqual(amp["gain_min"], round(-5050 / 990, 6))
        self.assertEqual(amp["gain_max"], round(-4950 / 1010, 6))

    def test_every_returned_field_checked(self):
        for line in (SKILL_DIR / "evals/dev.jsonl").read_text().splitlines():
            row = json.loads(line)
            for key, v in row["expected"].items():
                bad = dict(row["expected"])
                bad[key] = (int(v) if type(v) is bool else v + 1 if type(v) in (int, float)
                            else "altered")
                for phase in ("runtime", "grade"):
                    self.assertFalse(CHECK.check_output(phase, row, json.dumps(bad))[0], key)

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
