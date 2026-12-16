"""Unit tests and independent mathematical/round-trip proofs for Suite 25 (std-polyline-frechet-hausdorff)."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "skills" / "std-polyline-frechet-hausdorff"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s25_render_test", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("s25_check_test", SKILL_DIR / "scripts" / "check.py")


def _run(tid: str, payload: dict) -> dict:
    raw = json.dumps(payload, separators=(",", ":"))
    out = RENDER.render(json.dumps({"task_id": tid, "input": payload}, separators=(",", ":")))
    obj = json.loads(out)
    ok, msg = CHECK.check_output("runtime", {"id": "t", "task_id": tid, "input": raw, "expected": obj}, out)
    assert ok, f"runtime check failed: {msg}"
    return obj


class TestSuite25GeometryEngineering(unittest.TestCase):
    def test_all_dev_and_heldout_round_trip(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), {'dev.jsonl': 32, 'heldout.jsonl': 39}[split])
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

    def test_polyline_rtd_round_trips(self) -> None:
        # Google polyline canonical test vector
        enc = _run("std-polyline5-polyline6-codec", {
            "polyline_codec": {"op": "encode", "precision": 5, "points": [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]}
        })
        self.assertEqual(enc["encoded"], "_p~iF~ps|U_ulLnnqC_mqNvxq`@")
        dec = _run("std-polyline5-polyline6-codec", {"polyline_codec": {"op": "decode", "precision": 5, "encoded": enc["encoded"]}})
        self.assertEqual(dec["points"], [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]])

        # Pt100 RTD negative + positive round trip
        for tc in (-150.0, 0.0, 100.0, 450.0):
            r = _run("std-wheatstone-rtd-pt100-table", {"rtd_pt100": {"op": "temp_to_ohm", "r0_ohm": 100, "temp_c": tc}})
            t_back = _run("std-wheatstone-rtd-pt100-table", {"rtd_pt100": {"op": "ohm_to_temp", "r0_ohm": 100, "ohm": r["ohm"]}})
            self.assertAlmostEqual(t_back["temp_c"], tc, places=2)

    def test_geometry_and_engineering_identities(self) -> None:
        # Frechet >= Hausdorff invariant
        fd = _run("std-polyline-frechet-hausdorff", {
            "polyline_dist": {"mode": "planar", "line_a": [[0, 0], [5, 0], [10, 0]], "line_b": [[10, 1], [5, 1], [0, 1]]}
        })
        self.assertGreaterEqual(fd["frechet"], fd["hausdorff"])
        self.assertAlmostEqual(fd["hausdorff"], 1.0, places=4)
        self.assertAlmostEqual(fd["frechet"], math.hypot(10.0, 1.0), places=3)

        # Tile XYZ <-> TMS flip symmetry
        t1 = _run("std-slippy-xyz-tms-mercator", {"tile_mercator": {"scheme": "xyz", "z": 3, "x": 2, "y": 1}})
        t2 = _run("std-slippy-xyz-tms-mercator", {"tile_mercator": {"scheme": "tms", "z": 3, "x": 2, "y": 6}})
        self.assertEqual(t1["wgs84_bbox"], t2["wgs84_bbox"])
        self.assertEqual(t1["epsg3857_bbox"], t2["epsg3857_bbox"])

    def test_codec_ties_and_malformed_groups(self) -> None:
        for digits in (5, 6):
            delta = 0.5 / 10**digits
            tid = "std-polyline5-polyline6-codec"
            enc = _run(tid, {"polyline_codec": {"op": "encode", "precision": digits,
                                                "points": [[delta, -delta]]}})
            self.assertEqual(enc["encoded"], "A@")
            for bad in ("_??", "???", "??" * 257, "?_", "????_?"):
                dec = _run(tid, {"polyline_codec": {"op": "decode", "precision": digits, "encoded": bad}})
                self.assertEqual(dec["status"], "invalid")

    def test_numeric_limits_and_exact_margin(self) -> None:
        for v in (10**350, 1e-300, False):
            obj = _run("std-transformer-kva-short-circuit", {"xfmr_fault": {
                "phases": 1, "kva": 2, "secondary_volts": 120, "impedance_pct": v}})
            self.assertEqual(obj["status"], "invalid")
        pump = _run("std-pump-affinity-laws-npsh", {"pump_npsh": {
            "rpm_1": 100, "rpm_2": 200, "head_1_m": 10, "flow_1": 10, "power_1_kw": 3,
            "ha_m": 0.3, "hz_m": 0, "hf_m": 0.1, "hvp_m": 0, "npshr_m": 0.2}})
        self.assertEqual(pump["npsh_margin_m"], 0)
        self.assertIs(pump["cavitation_risk"], False)
        self.assertEqual(pump["power_2_kw"], 24)
        # 29-significant-digit NPSHa boundary: exact arithmetic must not lose 1e-12 after 10000 - 10000
        pump_hi = _run("std-pump-affinity-laws-npsh", {"pump_npsh": {
            "rpm_1": 1500, "rpm_2": 1500, "flow_1": 100, "head_1_m": 25, "power_1_kw": 10,
            "ha_m": 10000, "hz_m": 1.000000000001e-12, "hf_m": 10000, "hvp_m": 0, "npshr_m": 1.000000000001e-12,
        }})
        self.assertIs(pump_hi["cavitation_risk"], False)
        self.assertEqual(pump_hi["npsha_m"], 0.0)
        self.assertEqual(pump_hi["npsh_margin_m"], 0.0)

    def test_antipodal_and_rtd_limits(self) -> None:
        for lon in (180, 179.999999):
            res = _run("std-polyline-frechet-hausdorff", {"polyline_dist": {
                "mode": "geodesic", "line_a": [[0, 0]], "line_b": [[0, lon]]}})
            self.assertEqual(res["frechet"], round(math.radians(lon) * 6371008.7714, 4))
        tid = "std-wheatstone-rtd-pt100-table"
        for base in (100, 1000):
            for t in (-200, 850):
                r = _run(tid, {"rtd_pt100": {"op": "temp_to_ohm", "r0_ohm": base, "temp_c": t}})
                inv = _run(tid, {"rtd_pt100": {"op": "ohm_to_temp", "r0_ohm": base, "ohm": r["ohm"]}})
                self.assertAlmostEqual(inv["temp_c"], t, delta=0.001)

    def test_each_result_field_is_checked(self) -> None:
        for line in (SKILL_DIR / "evals/dev.jsonl").read_text().splitlines():
            row = json.loads(line)
            for key, v in row["expected"].items():
                wrong = dict(row["expected"])
                wrong[key] = (int(v) if type(v) is bool else v + 1 if type(v) in (int, float)
                              else v + ["extra"] if isinstance(v, list) else "altered")
                for phase in ("runtime", "grade"):
                    self.assertFalse(CHECK.check_output(phase, row, json.dumps(wrong))[0], key)

    def test_mutations_and_wrong_routes_rejected(self) -> None:
        row = json.loads((SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
        mut = dict(row["expected"])
        mut["status"] = "altered"
        self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
        self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])
        with self.assertRaises(ValueError):
            RENDER.render(json.dumps({"task_id": next(t for t in RENDER.TASKS if t != row["task_id"]), "input": json.loads(row["input"])}))
        with self.assertRaises(ValueError):
            RENDER.render('{"task_id":"std-polyline-frechet-hausdorff","input":{"polyline_dist":{}},"extra":1}')


if __name__ == "__main__":
    unittest.main()
