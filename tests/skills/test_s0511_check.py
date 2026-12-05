import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0511' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'map_title': 'Alder Creek Trail Map',
    'original_scale_denominator': 24000,
    'new_scale_denominator': 50000,
    'route_length_mm': 125,
    'contour_interval_m': 20,
    'stations': [
        {'name': 'Camp Ridge Gauge', 'lon_deg': 118, 'lon_min': 30, 'lon_hemisphere': 'west',
         'lat_deg': 46, 'lat_min': 15, 'lat_hemisphere': 'north', 'elevation_m': 1240},
        {'name': 'Alder Ford', 'lon_deg': 118, 'lon_min': 12, 'lon_hemisphere': 'west',
         'lat_deg': 46, 'lat_min': 9, 'lat_hemisphere': 'north', 'elevation_m': 1105},
        {'name': 'Pine Saddle', 'lon_deg': 117, 'lon_min': 58, 'lon_hemisphere': 'west',
         'lat_deg': 46, 'lat_min': 2, 'lat_hemisphere': 'north', 'elevation_m': 1300},
    ],
}

INPUT = (
    'MAP REVISION JOB SHEET\n'
    'Title: Alder Creek Trail Map\n'
    'Existing sheet scale 1:24000, reissue at 1:50000\n'
    'Contour interval 20 m\n'
    'Trail route measured on existing sheet: 125 mm\n'
    'Camp Ridge Gauge | 118 deg 30 min W | 46 deg 15 min N | 1240 m\n'
    'Alder Ford | 118 deg 12 min W | 46 deg 9 min N | 1105 m\n'
    'Pine Saddle | 117 deg 58 min W | 46 deg 2 min N | 1300 m\n'
)


class S0511Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e['scale_change'], 'reduce')
        self.assertEqual(e['route_length_new_mm'], 60)
        self.assertEqual(e['route_ground_m'], 3000)
        self.assertEqual(e['profile_axis_bottom_m'], 1100)
        self.assertEqual(e['profile_axis_top_m'], 1320)
        self.assertEqual([s['utm_zone'] for s in e['stations']], [11, 11, 11])
        self.assertEqual([s['latitude_band'] for s in e['stations']], ['T', 'T', 'T'])
        self.assertEqual([s['contour_class'] for s in e['stations']], ['intermediate', 'between', 'index'])
        self.assertEqual([s['rise_from_previous_m'] for s in e['stations']], [0, -135, 195])

    def test_east_south(self):
        f = copy.deepcopy(FACTS)
        f['stations'][0].update({'lon_deg': 151, 'lon_min': 12, 'lon_hemisphere': 'east',
                                 'lat_deg': 33, 'lat_min': 52, 'lat_hemisphere': 'south'})
        r = ans.answer(f)['stations'][0]
        self.assertEqual(r['utm_zone'], 56)
        self.assertEqual(r['latitude_band'], 'H')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_float_whole_ok(self):
        o = copy.deepcopy(self.expected)
        o['route_ground_m'] = 3000.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_fence(self):
        self.assertTrue(check.check_grade(self.case, '```json\n' + json.dumps(self.expected) + '\n```'))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + ' x'))

    def test_dropped_field(self):
        o = copy.deepcopy(self.expected)
        del o['route_ground_m']
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        del o['stations'][1]['utm_zone']
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_first_text_x(self):
        o = copy.deepcopy(self.expected)
        o['map_title'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_types(self):
        o = copy.deepcopy(self.expected)
        o['route_length_new_mm'] = '60'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['route_length_new_mm'] = 60.4
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['stations'][0]['utm_zone'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_one_char_changes(self):
        o = copy.deepcopy(self.expected)
        o['stations'][2]['name'] = 'Pine Saddlf'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['route_ground_m'] = 3001
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['stations'][1]['contour_class'] = 'index'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['stations'][1]['rise_from_previous_m'] = -134
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_scale_change(self):
        o = copy.deepcopy(self.expected)
        o['scale_change'] = 'enlarge'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_missing_station(self):
        o = copy.deepcopy(self.expected)
        o['stations'] = o['stations'][:2]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))


if __name__ == '__main__':
    unittest.main()
