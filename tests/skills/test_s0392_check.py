import importlib.util
import json
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / 'skills' / 's0392' / 'scripts' / 'check.py'
spec = importlib.util.spec_from_file_location('s0392_check', CHECK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    'mark': 'F1', 'element': 'footing', 'length_ft': 6, 'width_ft': 4,
    'thickness_in': 18, 'count': 8, 'concrete_psi': '4000', 'rebar': '#5',
    'volume_cuft': 288.0, 'volume_cuyd': 10.67,
}
INPUT = ('Sheet S-2. Footing F1 is 6 ft long, 4 ft wide and 18 in deep. '
         'Quantity: 8. Concrete 4000 psi, #5 bars.')
CASE = {'input': INPUT, 'expected': EXPECTED}


def dump(d):
    return json.dumps(d)


class TestS0392(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(check_grade(CASE, dump(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, dump(EXPECTED)), [])

    def test_valid_float_dims(self):
        out = dict(EXPECTED, length_ft=6.0, volume_cuft=288.0)
        self.assertEqual(check_grade(CASE, dump(out)), [])

    def test_dropped_field(self):
        for k in EXPECTED:
            bad = {x: v for x, v in EXPECTED.items() if x != k}
            self.assertTrue(check_grade(CASE, dump(bad)))

    def test_first_text_x(self):
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, mark='x'))))

    def test_wrong_types(self):
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, count='8'))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, count=True))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, volume_cuyd='10.67'))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, concrete_psi=4000))))

    def test_one_char_change(self):
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, volume_cuyd=10.68))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, volume_cuft=289.0))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, rebar='#6'))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, mark='F2'))))
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, thickness_in=19))))

    def test_junk_and_empty(self):
        self.assertTrue(check_grade(CASE, dump(EXPECTED) + ' junk'))
        self.assertTrue(check_grade(CASE, ''))
        self.assertTrue(check_grade(CASE, '```json\n' + dump(EXPECTED) + '\n```'))

    def test_extra_key(self):
        self.assertTrue(check_grade(CASE, dump(dict(EXPECTED, note='x'))))

    def test_forgot_count(self):
        bad = dict(EXPECTED, volume_cuft=36.0, volume_cuyd=1.33)
        self.assertTrue(check_grade(CASE, dump(bad)))
        self.assertTrue(check_runtime(INPUT, dump(bad)))


if __name__ == '__main__':
    unittest.main()
