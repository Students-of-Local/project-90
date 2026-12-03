import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0511" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

FACTS = {
    "map_title": "Cedar Ridge Trail Survey",
    "product": "thematic_map",
    "paper_width_cm": 20,
    "ground_width_km": 4.2,
    "points": [
        {"name": "Ridge Gate", "lon_deg": 117, "lon_min": 32, "lon_sec": 15, "lon_hem": "west",
         "lat_deg": 34, "lat_min": 10, "lat_sec": 30, "lat_hem": "north", "elevation_m": 410, "edit": "new"},
        {"name": "Mill Spring", "lon_deg": 117, "lon_min": 30, "lon_sec": 0, "lon_hem": "west",
         "lat_deg": 34, "lat_min": 12, "lat_sec": 45, "lat_hem": "north", "elevation_m": 655, "edit": "revise"},
        {"name": "Old Quarry", "lon_deg": 117, "lon_min": 28, "lon_sec": 30, "lon_hem": "west",
         "lat_deg": 34, "lat_min": 11, "lat_sec": 0, "lat_hem": "north", "elevation_m": 520, "edit": "remove"},
    ],
}
INPUT = (
    "MAP PRODUCTION JOB SHEET\nTitle: Cedar Ridge Trail Survey\nDeliverable: thematic map\n"
    "Frame width on sheet: 20 cm\nGround width to cover: 4.2 km\n"
    "Ridge Gate | 117\u00b032'15\" W | 34\u00b010'30\" N | 410 m | new point\n"
    "Mill Spring | 117\u00b030'00\" W | 34\u00b012'45\" N | 655 m | revise\n"
    "Old Quarry | 117\u00b028'30\" W | 34\u00b011'00\" N | 520 m | remove\n"
)

FACTS2 = {
    "map_title": "Harbor Supply Co Site Diagram",
    "product": "schematic_diagram",
    "paper_width_cm": 18,
    "ground_width_km": 1.5,
    "points": [
        {"name": "Gate A", "lon_deg": 12, "lon_min": 30, "lon_sec": 0, "lon_hem": "east",
         "lat_deg": 41, "lat_min": 54, "lat_sec": 0, "lat_hem": "south", "elevation_m": 12, "edit": "new"},
        {"name": "Tank Farm", "lon_deg": 12, "lon_min": 31, "lon_sec": 30, "lon_hem": "east",
         "lat_deg": 41, "lat_min": 53, "lat_sec": 30, "lat_hem": "south", "elevation_m": 8, "edit": "revise"},
    ],
}
INPUT2 = (
    "Title: Harbor Supply Co Site Diagram\nDeliverable: schematic diagram\n"
    "Gate A | 12\u00b030'00\" E | 41\u00b054'00\" S | 12 m | new point\n"
    "Tank Farm | 12\u00b031'30\" E | 41\u00b053'30\" S | 8 m | correct\n"
)


def make_case(facts, text):
    return {"input": text, "expected": ans.answer(facts)}


class TestS0511(unittest.TestCase):
    def setUp(self):
        self.case = make_case(FACTS, INPUT)
        self.case2 = make_case(FACTS2, INPUT2)

    def test_answer_values(self):
        e = self.case["expected"]
        self.assertEqual(e["scale_denominator"], 25000)
        self.assertEqual(e["scale_bar_1km_cm"], 4)
        self.assertEqual(e["contour_interval_m"], 20)
        self.assertEqual(e["points"][0]["longitude_dd"], -117.5375)
        self.assertEqual(e["points"][2]["latitude_dd"], 34.1833)
        self.assertEqual(e["points"][2]["action"], "delete_from_map")
        self.assertEqual(e["points"][0]["utm_zone"], 11)
        e2 = self.case2["expected"]
        self.assertEqual(e2["points"][1]["latitude_dd"], -41.8917)
        self.assertEqual(e2["points"][0]["utm_zone"], 33)
        self.assertEqual(e2["scale_denominator"], 0)

    def test_valid_passes(self):
        for c in (self.case, self.case2):
            out = json.dumps(c["expected"])
            self.assertEqual(chk.check_grade(c, out), [])
            self.assertEqual(chk.check_runtime(c["input"], out), [])

    def test_integer_valued_float_passes(self):
        e = copy.deepcopy(self.case["expected"])
        e["scale_denominator"] = 25000.0
        self.assertEqual(chk.check_grade(self.case, json.dumps(e)), [])

    def _bad(self, mutate, case=None):
        case = case or self.case
        e = copy.deepcopy(case["expected"])
        mutate(e)
        return json.dumps(e)

    def test_wrong_scale_fails(self):
        out = self._bad(lambda e: e.__setitem__("scale_denominator", 50000))
        self.assertTrue(chk.check_grade(self.case, out))

    def test_wrong_contour_fails(self):
        out = self._bad(lambda e: e.__setitem__("contour_interval_m", 50))
        self.assertTrue(chk.check_grade(self.case, out))

    def test_sign_error_fails(self):
        def m(e):
            e["points"][0]["longitude_dd"] = 117.5375
        self.assertTrue(chk.check_grade(self.case, self._bad(m)))

    def test_rounding_off_by_one_fails(self):
        def m(e):
            e["points"][2]["latitude_dd"] = 34.1834
        self.assertTrue(chk.check_grade(self.case, self._bad(m)))

    def test_wrong_action_fails(self):
        def m(e):
            e["points"][2]["action"] = "update_on_map"
        self.assertTrue(chk.check_grade(self.case, self._bad(m)))

    def test_dropped_point_fails(self):
        def m(e):
            e["points"].pop()
        self.assertTrue(chk.check_grade(self.case, self._bad(m)))

    def test_dropped_field_fails(self):
        def m(e):
            del e["layout"]
        self.assertTrue(chk.check_grade(self.case, self._bad(m)))

    def test_title_x_fails(self):
        out = self._bad(lambda e: e.__setitem__("map_title", "x"))
        self.assertTrue(chk.check_grade(self.case, out))

    def test_type_change_fails(self):
        out = self._bad(lambda e: e.__setitem__("scale_denominator", "25000"))
        self.assertTrue(chk.check_grade(self.case, out))
        out = self._bad(lambda e: e.__setitem__("scale_denominator", True))
        self.assertTrue(chk.check_grade(self.case, out))

    def test_wrong_layout_fails(self):
        out = self._bad(lambda e: e.__setitem__("layout", "profile_chart"))
        self.assertTrue(chk.check_grade(self.case, out))

    def test_schematic_nonzero_scale_fails(self):
        out = self._bad(lambda e: e.__setitem__("scale_denominator", 25000), self.case2)
        self.assertTrue(chk.check_grade(self.case2, out))

    def test_junk_and_empty_fail(self):
        good = json.dumps(self.case["expected"])
        self.assertTrue(chk.check_grade(self.case, good + " extra"))
        self.assertTrue(chk.check_grade(self.case, "```json\n" + good + "\n```"))
        self.assertTrue(chk.check_grade(self.case, ""))
        self.assertTrue(chk.check_grade(self.case, "[]"))

    def test_extra_key_fails(self):
        out = self._bad(lambda e: e.__setitem__("note", "hi"))
        self.assertTrue(chk.check_grade(self.case, out))

    def test_one_char_change_fails(self):
        good = json.dumps(self.case["expected"])
        bad = good.replace("Ridge Gate", "Ridge Gatf", 1)
        self.assertTrue(chk.check_grade(self.case, bad))
        bad = good.replace("-117.5375", "-117.5376", 1)
        self.assertTrue(chk.check_grade(self.case, bad))

    def test_edge_scale_equal_allowed(self):
        f = copy.deepcopy(FACTS)
        f["ground_width_km"] = 5
        self.assertEqual(ans.answer(f)["scale_denominator"], 25000)
        f["ground_width_km"] = 5.1
        self.assertEqual(ans.answer(f)["scale_denominator"], 50000)


if __name__ == "__main__":
    unittest.main()
