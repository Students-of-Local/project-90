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
                     waypoints=[dict(ts="on", pt=[0, 180]), dict(ts="off", pt=[0, 0])])
        self.assertEqual(self.verify_sample("corridor_check", query)["out_of_corridor_timestamps"], ["off"])
        query["corridor"] = [[0, 0], [0, 10]]
        self.verify_sample("corridor_check", query, "invalid")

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
        self.assertEqual(len(held), 48)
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
