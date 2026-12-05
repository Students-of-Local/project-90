import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0715' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

FACTS = {
    'home_team': 'Harbor Hawks',
    'away_team': 'Granite Ridge',
    'foul_limit': 5,
    'home_wins_before': 6,
    'home_losses_before': 3,
    'away_wins_before': 4,
    'away_losses_before': 5,
    'home_players': [
        {'name': 'Dan Ortiz', 'free_throws': 2, 'two_pointers': 3, 'three_pointers': 1, 'fouls': 5},
        {'name': 'Lee Park', 'free_throws': 0, 'two_pointers': 2, 'three_pointers': 0, 'fouls': 2},
    ],
    'away_players': [
        {'name': 'Sam Rowe', 'free_throws': 4, 'two_pointers': 2, 'three_pointers': 2, 'fouls': 3},
        {'name': 'Ty Brandt', 'free_throws': 1, 'two_pointers': 1, 'three_pointers': 0, 'fouls': 4},
    ],
}

TIE_FACTS = {
    'home_team': 'Cedar Falls Comets',
    'away_team': 'Mill Creek Bears',
    'foul_limit': 6,
    'home_wins_before': 10,
    'home_losses_before': 2,
    'away_wins_before': 3,
    'away_losses_before': 9,
    'home_players': [
        {'name': 'Ava Lindqvist', 'free_throws': 3, 'two_pointers': 4, 'three_pointers': 2, 'fouls': 2},
        {'name': 'Marcus Doyle', 'free_throws': 1, 'two_pointers': 2, 'three_pointers': 0, 'fouls': 6},
    ],
    'away_players': [
        {'name': 'Priya Nair', 'free_throws': 5, 'two_pointers': 3, 'three_pointers': 2, 'fouls': 1},
        {'name': 'Joe Kimball', 'free_throws': 0, 'two_pointers': 1, 'three_pointers': 1, 'fouls': 3},
    ],
}


def make_case(facts):
    return {'input': 'scoresheet text', 'expected': answer_mod.answer(facts)}


class S0715Check(unittest.TestCase):
    def test_expected_values(self):
        exp = answer_mod.answer(FACTS)
        self.assertEqual(exp['home_total'], 15)
        self.assertEqual(exp['away_total'], 17)
        self.assertEqual(exp['result'], 'away_win')
        self.assertEqual(exp['home_record'], {'wins': 6, 'losses': 4})
        self.assertEqual(exp['away_record'], {'wins': 5, 'losses': 5})
        self.assertEqual(exp['home_players'][0]['fouled_out'], 'yes')
        self.assertEqual(exp['away_players'][0]['top_scorer'], 'yes')

    def test_tie(self):
        exp = answer_mod.answer(TIE_FACTS)
        self.assertEqual(exp['result'], 'tie')
        self.assertEqual(exp['home_record'], {'wins': 10, 'losses': 2})
        self.assertEqual(exp['home_players'][0]['top_scorer'], 'yes')
        self.assertEqual(exp['away_players'][0]['top_scorer'], 'yes')

    def test_valid_pass(self):
        for facts in (FACTS, TIE_FACTS):
            case = make_case(facts)
            self.assertEqual(check.check_grade(case, json.dumps(case['expected'])), [])
            self.assertEqual(check.check_runtime(case['input'], json.dumps(case['expected'])), [])

    def test_whole_float_ok(self):
        case = make_case(FACTS)
        out = json.dumps(case['expected']).replace('"home_total": 15', '"home_total": 15.0')
        self.assertEqual(check.check_grade(case, out), [])

    def test_bad_outputs_fail(self):
        case = make_case(FACTS)
        exp = case['expected']

        def mutated(fn):
            o = copy.deepcopy(exp)
            fn(o)
            return json.dumps(o)

        bads = [
            '',
            '{}',
            json.dumps(exp) + ' extra',
            '```json\n' + json.dumps(exp) + '\n```',
            mutated(lambda o: o.pop('margin')),
            mutated(lambda o: o.__setitem__('home_total', 16)),
            mutated(lambda o: o.__setitem__('home_total', '15')),
            mutated(lambda o: o.__setitem__('result', 'x')),
            mutated(lambda o: o.__setitem__('result', 'home_win')),
            mutated(lambda o: o['home_record'].__setitem__('wins', 7)),
            mutated(lambda o: o['home_players'][0].__setitem__('name', 'x')),
            mutated(lambda o: o['home_players'][0].__setitem__('fouled_out', 'no')),
            mutated(lambda o: o['away_players'][1].__setitem__('top_scorer', 'yes')),
            mutated(lambda o: o['away_players'][0].__setitem__('points', True)),
            mutated(lambda o: o['home_players'].pop()),
            mutated(lambda o: o.__setitem__('extra', 1)),
            mutated(lambda o: o['home_players'][1].__setitem__('name', 'Lee Par')),
        ]
        for bad in bads:
            self.assertTrue(check.check_grade(case, bad), bad)

    def test_runtime_consistency(self):
        case = make_case(FACTS)
        o = copy.deepcopy(case['expected'])
        o['margin'] = 5
        fixes = check.check_runtime(case['input'], json.dumps(o))
        self.assertTrue(any(f.startswith('FIX:') for f in fixes))


if __name__ == '__main__':
    unittest.main()
