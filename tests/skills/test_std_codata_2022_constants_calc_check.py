"""Contract, physics identity, and adversarial unit tests for Suite 21 (std-codata-2022-constants-calc)."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-codata-2022-constants-calc"
RENDER_PY = SKILL_DIR / "scripts" / "render.py"
CHECK_PY = SKILL_DIR / "scripts" / "check.py"

import importlib.util


def _load_script(path):
    spec = importlib.util.spec_from_file_location("suite21_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


chk = _load_script(CHECK_PY)
rnd = _load_script(RENDER_PY)


def _run_py(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args], text=True, capture_output=True, check=False)


class TestSuite21PhysicsAndEngineering(unittest.TestCase):
    def verify_sample(self, key, spec, status="valid"):
        task = rnd.KEY_TO_TASK[key]
        data = {key: spec}
        answer = rnd.render(json.dumps({"task_id": task, "input": data}))
        self.assertFalse(chk.check_runtime(json.dumps(data), answer))
        obj = json.loads(answer)
        self.assertEqual(obj["status"], status)
        json.dumps(obj, allow_nan=False)
        return obj

    def test_numeric_limits_and_stable_roots(self):
        self.verify_sample("codata_calc", dict(mode="photon", frequency_hz=10**350), "invalid")
        self.verify_sample("ucum_dim", dict(lhs="m" + "7"*4400, rhs="m"), "invalid")
        self.verify_sample("reliability_calc", dict(mode="mtbf", unit_hours=[3], failures=10**350), "invalid")
        ans = self.verify_sample("reliability_calc", dict(mode="weibull", eta=1, beta=200, t=1000))
        self.assertEqual(ans["reliability_at_t"], 0)
        ans = self.verify_sample("buffer_ph", dict(mode="weak_acid", pka=0, concentration_m=1e-18))
        self.assertEqual(ans["ph"], 18)

    def test_weather_thresholds(self):
        rows = self.verify_sample("weather_thermal", {"records": [
            {"temp_f": 20, "wind_mph": 3},
            {"temp_f": 20, "wind_mph": 4},
            {"temp_f": 80, "rh_pct": 10},
        ]})["records"]
        self.assertIsNone(rows[0]["wind_chill_f"])
        self.assertIsNotNone(rows[1]["wind_chill_f"])
        self.assertEqual(rows[2]["heat_index_f"], 79.085)

    def test_date_line_and_projection_limits(self):
        query = dict(mode="geodesic", buffer_m=5, corridor=[[0, 179.98], [0, -179.98]],
                     waypoints=[dict(ts="on", pt=[0, 180]), dict(ts="off", pt=[0, 179.90])])
        self.assertEqual(self.verify_sample("corridor_check", query)["out_of_corridor_timestamps"], ["off"])
        # Non-local geodesic waypoint rejected (prevents flat-plane cross-pole distortion)
        far_wp = dict(mode="geodesic", buffer_m=700000, corridor=[[84.5, 0.0], [84.5, 0.1]],
                      waypoints=[dict(ts="w1", pt=[89.5, 180.0])])
        self.assertEqual(self.verify_sample("corridor_check", far_wp, "invalid")["error"], "NOT_LOCAL_CORRIDOR")
        far_eq = dict(mode="geodesic", buffer_m=5, corridor=[[0, 179.98], [0, -179.98]],
                      waypoints=[dict(ts="off", pt=[0, 0])])
        self.assertEqual(self.verify_sample("corridor_check", far_eq, "invalid")["error"], "NOT_LOCAL_CORRIDOR")
        query["corridor"] = [[0, 0], [0, 10]]
        self.verify_sample("corridor_check", query, "invalid")

    def test_review280_precision_and_cancellation_regressions(self):
        # 1. baro_altitude exact half-even ties (field_elevation_ft=7825 and -1475)
        b1 = self.verify_sample("baro_altitude", dict(field_elevation_ft=7825, altimeter_inhg=29.92, oat_c=0))
        self.assertEqual(b1["isa_temp_c"], -0.494)
        self.assertEqual(b1["isa_deviation_c"], 0.494)
        b2 = self.verify_sample("baro_altitude", dict(field_elevation_ft=-1475, altimeter_inhg=29.92, oat_c=0))
        self.assertEqual(b2["isa_temp_c"], 17.92)
        self.assertEqual(b2["isa_deviation_c"], -17.92)
        # 2. decay_activity exact integer half-lives
        d1 = self.verify_sample("decay_activity", dict(half_life_s=7, initial_activity_bq=1, elapsed_s=63))
        self.assertEqual(d1["remaining_fraction"], 0.00195312)
        # 3. orbital_kepler cancellation-free high eccentricity & extreme Hohmann ratio
        o1 = self.verify_sample("orbital_kepler", dict(mode="ellipse", mu_km3_s2=1e20, semi_major_axis_km=1, eccentricity=0.9999999999999999))
        self.assertGreater(o1["v_apoapsis_km_s"], 74.0)
        o2 = self.verify_sample("orbital_kepler", dict(mode="ellipse", mu_km3_s2=1e20, semi_major_axis_km=1, eccentricity=0.9999990463256836))
        self.assertEqual(o2["v_apoapsis_km_s"], 6905341.306387)
        o3 = self.verify_sample("orbital_kepler", dict(mode="hohmann", mu_km3_s2=1e40, r1_km=1, r2_km=1e20))
        self.assertLess(o3["dv2_km_s"], 10000000000.0)
        # 4. rocket_stages exact mass accumulation at 1e16 payload
        rk = self.verify_sample("rocket_stages", dict(payload_kg=1e16, stages=[
            dict(dry_kg=1, prop_kg=1, isp_s=300, thrust_n=1000),
            dict(dry_kg=1, prop_kg=1, isp_s=300, thrust_n=1000),
        ]))
        self.assertEqual(rk["liftoff_mass_kg"], 10000000000000004.0)
        # 5. geohash negative tiny latitude stays in Southern Hemisphere
        gh = self.verify_sample("geohash_op", dict(lat=-1e-15, lon=0.0, precision=5))
        self.assertEqual(gh["geohash"], "kpbpb")
        # 6. survey_traverse exact cardinal closure & decimal subtraction precision
        sq = self.verify_sample("survey_traverse", dict(courses=[
            dict(azimuth_deg=0, distance=10000),
            dict(azimuth_deg=90, distance=10000),
            dict(azimuth_deg=180, distance=10000),
            dict(azimuth_deg=270, distance=10000),
        ]))
        self.assertIsNone(sq["precision_denominator"])
        self.assertEqual(sq["linear_misclosure"], 0.0)
        sq2 = self.verify_sample("survey_traverse", dict(courses=[
            dict(azimuth_deg=0, distance=100.00001),
            dict(azimuth_deg=90, distance=100),
            dict(azimuth_deg=180, distance=100),
            dict(azimuth_deg=270, distance=100),
        ]))
        self.assertEqual(sq2["precision_denominator"], 40000001.0)
        # 7. weather_thermal & pcb_impedance boundary parity
        self.verify_sample("weather_thermal", dict(records=[dict(temp_f=0.0012326259613126358, wind_mph=5)]))
        self.verify_sample("pcb_impedance", dict(geometry="microstrip", er=4.2, w_mil=4, t_mil=1, h_mil=0.9534717225189544))

    def test_half_even_system_reliability(self):
        report = self.verify_sample("reliability_calc", dict(mode="system", k=1, n=3, component_r=0.045))
        # 1 - (191 / 200)**3 = 0.129016125, exactly halfway.
        self.assertEqual(report["k_of_n_reliability"], 0.12901612)
        for probability in (0, 1):
            report = self.verify_sample("reliability_calc", dict(mode="system", k=100, n=100, component_r=probability))
            self.assertEqual(report["k_of_n_reliability"], probability)

    def test_large_finite_values_and_scaled_tail(self):
        orbit = self.verify_sample("orbital_kepler", dict(mu_km3_s2=1, semi_major_axis_km=1e32, eccentricity=0))
        self.assertAlmostEqual(orbit["period_s"] / 1e48, 2 * math.pi, places=13)
        board = self.verify_sample("pcb_impedance", dict(geometry="stripline", er=1e45, w_mil=5, t_mil=1, b_mil=12))
        self.assertEqual(board["e_eff"], 1e45)
        square = self.verify_sample("survey_traverse", dict(courses=[
            dict(distance=1e45, azimuth_deg=a) for a in (0, 90, 180, 270)]))
        self.assertEqual(square["perimeter"], 4e45)
        self.assertIsNone(square["precision_denominator"])
        for elapsed, expected in ((1101, 3.6810759e-282), (1301, 0.0)):
            report = self.verify_sample("decay_activity", dict(half_life_s=1, initial_activity_bq=1e50, elapsed_s=elapsed))
            self.assertEqual(report["remaining_activity_bq"], expected)

    def test_pressure_unit_conflict(self):
        result = self.verify_sample("baro_altitude", dict(
            field_elevation_m=590, altimeter_inhg=30.17, altimeter_hpa=1021, oat_c=5), "invalid")
        self.assertEqual(result["error"], "CONFLICTING_PRESSURE_UNITS")

    def test_invalid_nested_inputs(self):
        cases = [
            ("rocket_stages", dict(payload_kg=22, stages=[None]), "BAD_STAGE_OBJ"),
            ("survey_traverse", dict(courses=[
                dict(distance=27, azimuth_deg=90), dict(distance=13, azimuth_deg=180),
                dict(distance=27, azimuth_deg=270)], interior_angles_deg=[90, 90]), "BAD_INTERIOR_ANGLES"),
            ("corridor_check", dict(mode="geodesic", corridor=[[39, -83], [39.1, -83]],
                buffer_m=18, waypoints=[dict(ts="13:45", pt=[39.8, -83])]), "NOT_LOCAL_CORRIDOR"),
            ("entity_similarity", dict(threshold=0.8, pairs=[dict(a="Maple", b="  ")]), "BAD_NAME_LENGTH"),
        ]
        for key, data, error in cases:
            with self.subTest(key=key):
                self.assertEqual(self.verify_sample(key, data, "invalid")["error"], error)

    def test_ambiguous_inputs(self):
        self.verify_sample("geohash_op", dict(lat=0, lon=0, geohash="s"), "invalid")
        self.verify_sample("reliability_calc", dict(mode="system", series_reliabilities=[0.4], n=2), "invalid")
        self.verify_sample("decay_activity", dict(half_life_s=2, initial_activity_bq=64,
                                                elapsed_s=6, exposure_rate_1=1), "invalid")

    def test_unicode_and_bounded_names(self):
        for a, b in (("東京", "京都"), ("абв", "вгд"), ("!!!", "???")):
            ans = self.verify_sample("entity_similarity", dict(threshold=0.9, pairs=[dict(a=a, b=b)]))
            self.assertEqual(ans["pairs"][0]["token_jaccard"], 0)
        for name in ("", " ", "z"*257):
            self.verify_sample("entity_similarity", dict(threshold=0.9, pairs=[dict(a=name, b="x")]), "invalid")

    def test_manifest_schema_and_disjoint_splits(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["fulfills"]), 16)
        self.assertEqual(set(manifest["fulfills"]), set(rnd.TASKS))
        self.assertEqual(set(manifest["fulfills"]), set(chk.TASKS))
        self.assertEqual(manifest["output_schema"]["properties"]["task_id"]["enum"], manifest["fulfills"])
        self.assertFalse(manifest["output_schema"]["additionalProperties"])

        dev = [json.loads(l) for l in (SKILL_DIR / "evals/dev.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        held = [json.loads(l) for l in (SKILL_DIR / "evals/heldout.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(held), 80)
        self.assertEqual(len({row["id"] for row in held}), 80)
        for batch, count in ((held[:48], 3), (held[48:], 2)):
            for task in manifest["fulfills"]:
                rows = [row for row in batch if row["task_id"] == task]
                self.assertEqual(len(rows), count)
                self.assertTrue({"valid", "invalid"} <= {row["expected"]["status"] for row in rows})
        self.assertTrue({r["input"].strip() for r in dev}.isdisjoint({r["input"].strip() for r in held}))

    def test_all_cases_cli_round_trip_both_envelopes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            for split in ("dev.jsonl", "heldout.jsonl"):
                rows = [json.loads(l) for l in (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines() if l.strip()]
                for row in rows:
                    tid = row["task_id"]
                    for req in (
                        '{"task_id":' + json.dumps(tid) + ',"input":' + row["input"] + "}",
                        f"TASK: {tid}\nBEGIN_DOC\n{row['input']}\nEND_DOC\n",
                    ):
                        rf = tdp / "raw.txt"
                        cf = tdp / "case.json"
                        of = tdp / "out.json"
                        rf.write_text(req, encoding="utf-8")
                        r = _run_py(RENDER_PY, "--input", str(rf))
                        self.assertEqual(r.returncode, 0, f"{row['id']} failed: {r.stdout}")
                        cf.write_text(json.dumps(row), encoding="utf-8")
                        of.write_text(r.stdout.strip(), encoding="utf-8")
                        rt = _run_py(CHECK_PY, "runtime", "--case", str(cf), "--output", str(of))
                        self.assertEqual(rt.returncode, 0, f"{row['id']} runtime: {rt.stdout}")
                        gr = _run_py(CHECK_PY, "--mode", "grade", "--case", str(cf), "--output", str(of))
                        self.assertEqual(gr.returncode, 0, f"{row['id']} grade: {gr.stdout}")

    def test_published_physics_and_geodesy_identities(self) -> None:
        # Known geohash vector: (57.64911, 10.40744) precision 11 -> u4pruydqqvj
        gh = json.loads(rnd.render('{"task_id":"std-geohash-encode-decode-bbox","input":{"geohash_op":{"lat":57.64911,"lon":10.40744,"precision":11}}}'))
        self.assertEqual(gh["geohash"], "u4pruydqqvj")
        # Known Jaro-Winkler: MARTHA vs MARHTA -> Jaro=0.944444..., prefix=3 -> 0.961111
        sim = json.loads(rnd.render('{"task_id":"std-entity-jaro-winkler-match","input":{"entity_similarity":{"threshold":0.9,"pairs":[{"a":"MARTHA","b":"MARHTA"}]}}}'))
        self.assertAlmostEqual(sim["pairs"][0]["jaro_winkler"], 0.961111, places=5)
        # Closed Bowditch traverse returns exactly to start station
        trv = json.loads(rnd.render('{"task_id":"std-surveying-traverse-compass-rule","input":{"survey_traverse":{"start_northing":100,"start_easting":200,"courses":[{"distance":100,"azimuth_deg":0},{"distance":100,"azimuth_deg":90},{"distance":100,"azimuth_deg":180},{"distance":100.5,"azimuth_deg":270}]}}}'))
        self.assertAlmostEqual(trv["balanced_stations"][-1]["northing"], 100.0, places=5)
        self.assertAlmostEqual(trv["balanced_stations"][-1]["easting"], 200.0, places=5)
        # UCUM Joule == kg.m2/s2 == N.m == W.s == V.C
        for rhs in ("kg.m2/s2", "N.m", "W.s", "V.C"):
            res = json.loads(rnd.render('{"task_id":"std-si-ucum-dimensional-check","input":{"ucum_dim":{"lhs":"J","rhs":"' + rhs + '"}}}'))
            self.assertTrue(res["consistent"], rhs)

    def test_wrong_route_tampering_and_structured_corruptions(self) -> None:
        dev = [json.loads(l) for l in (SKILL_DIR / "evals/dev.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        seen_t: set[str] = set()
        for row in dev:
            tid = row["task_id"]
            if tid in seen_t or row["expected"]["status"] != "valid":
                continue
            seen_t.add(tid)
            tampered = dict(row["expected"])
            tampered["status"] = "invalid"
            self.assertTrue(chk.check_runtime(row["input"], json.dumps(tampered)))
            for other in rnd.TASKS:
                if other == tid:
                    continue
                with self.assertRaises(ValueError):
                    rnd.render('{"task_id":' + json.dumps(other) + ',"input":' + row["input"] + "}")
        # Structured JSON corruptions
        base = '{"task_id":"std-si-ucum-dimensional-check","input":{"ucum_dim":{"lhs":"N","rhs":"kg.m/s2"}}}'
        for bad in (base + base, "note " + base, base + " end", base[:-1] + ',"extra":1}', base.replace('"lhs":', '"lhs":"N","lhs":')):
            with self.assertRaises(ValueError):
                rnd.render(bad)


if __name__ == "__main__":
    unittest.main()
