import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0730' / 'scripts'


def load(name):
    spec = importlib.util.spec_from_file_location('s0730_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = load('check')
key = load('answer')

FACTS = {
    'roll': 'Roll A014',
    'roll_prefix': 'KJ23',
    'fps': 24,
    'clips': [
        {'clip': 'A014_C001', 'key_in': 'KJ23 0456+08', 'key_out': 'KJ23 0461+03', 'tc_in': '01:02:03:10', 'tc_out': '01:02:06:13'},
        {'clip': 'A014_C002', 'key_in': 'KJ23 0470+17', 'key_out': 'KJ23 0475+02', 'tc_in': '01:02:10:00', 'tc_out': '01:02:14:00'},
        {'clip': 'A014_C003', 'key_in': 'KJ24 0480+00', 'key_out': 'KJ24 0483+08', 'tc_in': '01:03:00:00', 'tc_out': '01:03:02:08'},
        {'clip': 'A014_C004', 'key_in': 'KJ23 0490+04', 'key_out': 'KJ23 0492+04', 'tc_in': '01:04:10:05', 'tc_out': '01:04:11:29'},
    ],
}


def make_input(f):
    lines = ['ROLL LOG - ' + f['roll'], 'Edge prefix: %s   Frame rate: %d fps' % (f['roll_prefix'], f['fps'])]
    for c in f['clips']:
        lines.append(' | '.join([c['clip'], c['key_in'], c['key_out'], c['tc_in'], c['tc_out']]))
    return chr(10).join(lines)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.exp = key.answer(FACTS)
        self.case = {'input': make_input(FACTS), 'expected': self.exp}

    def test_expected_values(self):
        c = self.exp['clips']
        self.assertEqual((c[0]['key_frames'], c[0]['tc_frames']), (75, 75))
        self.assertEqual(c[1]['key_check'], 'bad_frame')
        self.assertEqual(c[2]['key_check'], 'wrong_prefix')
        self.assertEqual(c[2]['length_check'], 'match')
        self.assertEqual(c[3]['tc_check'], 'bad_field')
        self.assertEqual(self.exp['error_count'], 3)
        self.assertEqual(self.exp['reel_verdict'], 'has_flags')

    def test_valid_passes(self):
        self.assertEqual(checker.check_grade(self.case, json.dumps(self.exp)), [])
        fenced = '```json' + chr(10) + json.dumps(self.exp) + chr(10) + '```'
        self.assertEqual(checker.check_grade(self.case, fenced), [])

    def test_empty_and_junk(self):
        self.assertTrue(checker.check_grade(self.case, ''))
        self.assertTrue(checker.check_grade(self.case, json.dumps(self.exp) + ' done'))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.exp)
        del bad['error_count']
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_text_field_x(self):
        bad = copy.deepcopy(self.exp)
        bad['roll'] = 'x'
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = copy.deepcopy(self.exp)
        bad['fps'] = '24'
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad['clips'][0]['key_frames'] = True
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.exp)
        bad['clips'][1]['clip'] = 'A014_C009'
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad['clips'][0]['tc_frames'] = 76
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_wrong_verdict_is_flagged_at_runtime(self):
        bad = copy.deepcopy(self.exp)
        bad['clips'][2]['clip_verdict'] = 'verified'
        self.assertTrue(checker.check_runtime(self.case['input'], json.dumps(bad)))
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_all_verified_case(self):
        facts = {
            'roll': 'Roll B007 Harbor Supply Co', 'roll_prefix': 'RT05', 'fps': 25,
            'clips': [
                {'clip': 'B007_C010', 'key_in': 'RT05 1200+04', 'key_out': 'RT05 1203+04', 'tc_in': '10:00:00:00', 'tc_out': '10:00:01:23'},
                {'clip': 'B007_C011', 'key_in': 'RT05 1210+10', 'key_out': 'RT05 1211+14', 'tc_in': '10:00:30:05', 'tc_out': '10:00:31:00'},
            ],
        }
        exp = key.answer(facts)
        self.assertEqual(exp['reel_verdict'], 'all_verified')
        self.assertEqual(exp['error_count'], 0)
        case = {'input': make_input(facts), 'expected': exp}
        self.assertEqual(checker.check_grade(case, json.dumps(exp)), [])
        bad = copy.deepcopy(exp)
        bad['reel_verdict'] = 'has_flags'
        self.assertTrue(checker.check_grade(case, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
