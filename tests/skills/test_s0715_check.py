import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0715' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0715_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'game_number': 'G-2210',
    'home_team': 'Harbor Supply Co',
    'away_team': 'Northgate Wolves',
    'players': [
        {'name': 'Ana Lopez', 'team': 'home'},
        {'name': 'Ben Ito', 'team': 'home'},
        {'name': 'Cy Dunn', 'team': 'away'},
        {'name': 'Dee Moore', 'team': 'away'},
    ],
    'events': [
        {'period': 2, 'player': 'Cy Dunn', 'event': 'three_point'},
        {'period': 1, 'player': 'Ana Lopez', 'event': 'two_point'},
        {'period': 1, 'player': 'Ben Ito', 'event': 'foul'},
        {'period': 2, 'player': 'Ben Ito', 'event': 'foul'},
        {'period': 3, 'player': 'Ben Ito', 'event': 'foul'},
        {'period': 3, 'player': 'Ana Lopez', 'event': 'free_throw'},
        {'period': 4, 'player': 'Ben Ito', 'event': 'foul'},
        {'period': 4, 'player': 'Ben Ito', 'event': 'foul'},
        {'period': 4, 'player': 'Dee Moore', 'event': 'free_throw'},
        {'period': 4, 'player': 'Ana Lopez', 'event': 'free_throw_missed'},
    ],
}

INPUT = (
    'Scorebook G-2210. Home: Harbor Supply Co. Visitor: Northgate Wolves.\n'
    'Home roster: Ana Lopez, Ben Ito\nVisitor roster: Cy Dunn, Dee Moore\nLog:\n'
    'Q2 Cy Dunn 3-pt FG\nQ1 Ana Lopez field goal\nQ1 Ben Ito PF\nQ2 Ben Ito PF\n'
    'Q3 Ben Ito PF\nQ3 Ana Lopez FT made\nQ4 Ben Ito PF\nQ4 Ben Ito PF\n'
    'Q4 Dee Moore FT made\nQ4 Ana Lopez FT missed\n'
)


class TestS0715(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e['home_points'], 3)
        self.assertEqual(e['away_points'], 4)
        self.assertEqual(e['winner'], 'away')
        self.assertEqual(e['home_fouls'], 5)
        self.assertTrue(e['players'][1]['fouled_out'])
        self.assertTrue(e['players'][2]['top_scorer'])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' x'))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad['margin']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_game_number_changed(self):
        bad = copy.deepcopy(self.expected)
        bad['game_number'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_winner(self):
        bad = copy.deepcopy(self.expected)
        bad['winner'] = 'home'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(self.expected)
        bad['home_points'] = '3'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['players'][0]['fouled_out'] = 'false'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_value_off_consistent(self):
        bad = copy.deepcopy(self.expected)
        bad['players'][1]['fouls'] = 4
        bad['players'][1]['fouled_out'] = False
        bad['home_fouls'] = 4
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missed_ft_counted_as_point(self):
        bad = copy.deepcopy(self.expected)
        bad['players'][0]['points'] += 1
        bad['home_points'] += 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_totals_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad['margin'] = 9
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_fenced_valid(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])


if __name__ == '__main__':
    unittest.main()
