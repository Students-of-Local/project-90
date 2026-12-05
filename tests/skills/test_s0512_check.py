import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0512' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0512_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'study_area': 'Marlow County',
    'parent_area': 'Tessen State',
    'required_theme': 'hydrography',
    'min_year': 2015,
    'max_scale_denominator': 24000,
    'datasets': [
        {'title': 'Tessen Hydro Layers 2019', 'publisher': 'Tessen Dept of Natural Resources', 'access_point': 'https://gis.tessen.example/hydro', 'theme': 'hydrography', 'coverage_area': 'Tessen State', 'year': 2019, 'scale_denominator': 24000, 'format': 'file_geodatabase', 'access': 'open_download', 'status': 'current'},
        {'title': 'Marlow Creek Survey Atlas', 'publisher': 'Marlow County Surveyor', 'access_point': 'Surveyor Office, Marlow County Annex', 'theme': 'hydrography', 'coverage_area': 'Marlow County', 'year': 2012, 'scale_denominator': 12000, 'format': 'shapefile', 'access': 'request_form', 'status': 'current'},
        {'title': 'Orrin County Streams', 'publisher': 'Orrin County GIS', 'access_point': 'https://maps.orrin.example/streams', 'theme': 'hydrography', 'coverage_area': 'Orrin County', 'year': 2020, 'scale_denominator': 24000, 'format': 'shapefile', 'access': 'open_download', 'status': 'current'},
        {'title': 'Marlow Road Centerlines', 'publisher': 'Marlow County Roads', 'access_point': 'https://roads.marlow.example/cl', 'theme': 'roads', 'coverage_area': 'Marlow County', 'year': 2020, 'scale_denominator': 5000, 'format': 'shapefile', 'access': 'open_download', 'status': 'retired'},
        {'title': 'National Hydro Overview', 'publisher': 'Federal Mapping Bureau', 'access_point': 'https://fmb.example/hydro-overview', 'theme': 'hydrography', 'coverage_area': 'Tessen State', 'year': 2022, 'scale_denominator': 100000, 'format': 'geopackage', 'access': 'api_service', 'status': 'current'},
        {'title': 'Marlow Lakes Paper Map', 'publisher': 'Marlow County Surveyor', 'access_point': 'Surveyor Office, Marlow County Annex', 'theme': 'hydrography', 'coverage_area': 'Marlow County', 'year': 2021, 'scale_denominator': 10000, 'format': 'pdf_map', 'access': 'request_form', 'status': 'current'},
        {'title': 'Marlow Lidar Flow Lines', 'publisher': 'Marlow County Surveyor', 'access_point': 'Surveyor Office, Marlow County Annex', 'theme': 'hydrography', 'coverage_area': 'Marlow County', 'year': 2015, 'scale_denominator': 5000, 'format': 'geopackage', 'access': 'paid_license', 'status': 'current'},
    ],
}

DOC = 'Data Request DR-14, Marlow County Floodplain Study.\n' + '\n'.join(
    str(i + 1) + '. ' + d['title'] + ' | ' + d['access_point'] for i, d in enumerate(FACTS['datasets'])
)


class S0512Check(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': DOC, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        fits = [r['fit'] for r in self.expected['results']]
        self.assertEqual(fits, ['suitable', 'too_old', 'wrong_area', 'retired', 'too_coarse', 'no_gis_format', 'suitable'])
        self.assertEqual(self.expected['suitable_count'], 2)
        self.assertEqual(self.expected['results'][6]['obtain_route'], 'paid_license')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(DOC, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' done'))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad['suitable_count']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_fit(self):
        bad = copy.deepcopy(self.expected)
        bad['results'][1]['fit'] = 'suitable'
        bad['results'][1]['obtain_route'] = 'request_form'
        bad['suitable_count'] = 3
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_route_only(self):
        bad = copy.deepcopy(self.expected)
        bad['results'][0]['obtain_route'] = 'api_service'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(self.expected)
        bad['suitable_count'] = str(bad['suitable_count'])
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2['suitable_count'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_title_changed(self):
        bad = copy.deepcopy(self.expected)
        bad['results'][0]['title'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered(self):
        bad = copy.deepcopy(self.expected)
        bad['results'][0], bad['results'][1] = bad['results'][1], bad['results'][0]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_entry(self):
        bad = copy.deepcopy(self.expected)
        bad['results'] = bad['results'][:-1]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = self.good.replace('too_old', 'too_olx', 1)
        self.assertTrue(check.check_grade(self.case, bad))

    def test_none_suitable(self):
        facts = copy.deepcopy(FACTS)
        facts['datasets'] = facts['datasets'][1:6]
        exp = ans.answer(facts)
        self.assertEqual(exp['search_outcome'], 'none_suitable')
        self.assertEqual(exp['suitable_count'], 0)
        case = {'input': DOC, 'expected': exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])


if __name__ == '__main__':
    unittest.main()
