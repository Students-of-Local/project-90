import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's0167' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s0167_check', _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    'input': 'Shipment SH-1, declared value 1000, duty 5%, tariff 10%.',
    'expected': {
        'shipment_id': 'SH-1', 'currency': 'USD', 'assessed_value': 1000.0,
        'duty_amount': 50.0, 'tariff_amount': 100.0, 'total_payment': 150.0,
    },
}

GOOD = '{"shipment_id": "SH-1", "currency": "USD", "assessed_value": 1000.0, "duty_amount": 50.0, "tariff_amount": 100.0, "total_payment": 150.0}'


class TestS0167Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_fails(self):
        self.assertTrue(chk.check_grade(CASE, '```json\n' + GOOD + '\n```'))

    def test_wrong_total_fails(self):
        bad = GOOD.replace('150.0', '151.0')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace('50.0', '"50.0"')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ''))


if __name__ == '__main__':
    unittest.main()
