import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0555" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "site_name": "Miller Creek Farm",
    "image_id": "UAV_0612_B4",
    "world_a": 0.00002,
    "world_e": -0.00002,
    "world_c": -93.612,
    "world_f": 42.0345,
    "tolerance_deg": 0.0003,
    "zones": [
        {"zone_id": "Z1", "col_min": 100, "col_max": 140, "row_min": 50, "row_max": 90,
         "lat_deg": 42, "lat_min": 1.986, "lat_hem": "north", "lon_deg": 93, "lon_min": 36.5772,
         "lon_hem": "west", "fix_quality": "rtk_fixed"},
        {"zone_id": "Z2", "col_min": 300, "col_max": 320, "row_min": 200, "row_max": 260,
         "lat_deg": 42, "lat_min": 1.92, "lat_hem": "north", "lon_deg": 93, "lon_min": 36.348,
         "lon_hem": "west", "fix_quality": "dgps"},
        {"zone_id": "Z3", "col_min": 50, "col_max": 70, "row_min": 280, "row_max": 300,
         "lat_deg": 42, "lat_min": 1.7, "lat_hem": "north", "lon_deg": 93, "lon_min": 36.3,
         "lon_hem": "west", "fix_quality": "no_fix"},
    ],
}

INPUT = (
    "Site: Miller Creek Farm   Image: UAV_0612_B4\n"
    "World file:\n0.00002\n0.0\n0.0\n-0.00002\n-93.612000\n42.034500\n"
    "Acceptance tolerance: 0.0003 deg\n"
    "Z1 cols 100-140 rows 50-90\nZ2 cols 300-320 rows 200-260\nZ3 cols 50-70 rows 280-300\n"
    "Z1 N 42 01.9860 W 093 36.5772 RTK fixed\nZ2 N 42 01.9200 W 093 36.3480 DGPS\n"
    "Z3 N 42 01.7000 W 093 36.3000 no fix\n"
)


class TestS0555(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_expected_values(self):
        z = self.expected["zones"]
        self.assertEqual([x["status"] for x in z], ["confirmed", "offset", "unusable_fix"])
        self.assertAlmostEqual(z[0]["image_lon"], -93.6096, places=6)
        self.assertAlmostEqual(z[0]["gps_lon"], -93.60962, places=6)
        self.assertAlmostEqual(z[1]["max_offset_deg"], 0.0021, places=6)
        self.assertAlmostEqual(z[2]["gps_lat"], 42.028333, places=6)

    def test_valid_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(check.check_grade(self.case, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])

    def test_southern_hemisphere(self):
        facts = copy.deepcopy(FACTS)
        facts.update({"world_a": 0.00005, "world_e": -0.00005, "world_c": 148.25, "world_f": -34.8})
        facts["zones"] = [{"zone_id": "Low NDVI 1", "col_min": 10, "col_max": 25, "row_min": 40,
                           "row_max": 61, "lat_deg": 34, "lat_min": 47.8, "lat_hem": "south",
                           "lon_deg": 148, "lon_min": 15.0, "lon_hem": "east", "fix_quality": "gps"}]
        res = answer_mod.answer(facts)["zones"][0]
        self.assertAlmostEqual(res["image_lat"], -34.802525, places=6)
        self.assertAlmostEqual(res["image_lon"], 148.250875, places=6)
        self.assertAlmostEqual(res["gps_lat"], -34.796667, places=6)
        self.assertAlmostEqual(res["gps_lon"], 148.25, places=6)

    def _bad(self, mutate):
        obj = copy.deepcopy(self.expected)
        mutate(obj)
        return json.dumps(obj)

    def test_bad_outputs_fail(self):
        bads = [
            "",
            json.dumps(self.expected) + " extra",
            self._bad(lambda o: o.pop("zones")),
            self._bad(lambda o: o.update(site_name="x")),
            self._bad(lambda o: o.update(image_id="UAV_0612_B5")),
            self._bad(lambda o: o["zones"][0].update(zone_id="x")),
            self._bad(lambda o: o["zones"][0].update(image_lat="42.0331")),
            self._bad(lambda o: o["zones"][0].update(image_lon=-93.609601)),
            self._bad(lambda o: o["zones"][0].update(gps_lon=93.60962)),
            self._bad(lambda o: o["zones"][1].update(status="confirmed")),
            self._bad(lambda o: o["zones"][2].update(status="offset")),
            self._bad(lambda o: o["zones"][1].update(max_offset_deg=True)),
            self._bad(lambda o: o["zones"].pop()),
            self._bad(lambda o: o["zones"].reverse()),
            self._bad(lambda o: o["zones"][0].pop("status")),
        ]
        for b in bads:
            self.assertTrue(check.check_grade(self.case, b), b[:80])

    def test_runtime_internal_consistency(self):
        o = copy.deepcopy(self.expected)
        o["zones"][1]["max_offset_deg"] = 0.5
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
