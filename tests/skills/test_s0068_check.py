import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0068' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0068_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANS = _load('answer')

FACTS = {
    'store_name': 'Harbor Supply Co',
    'limits': {'void': 50.0, 'refund': 75.0, 'discount': 40.0, 'price_override': 25.0},
    'cash_tolerance': 5.0,
    'escalation_amount': 50.0,
    'exceptions': [
        {'txn_id': 'T-1001', 'exception_type': 'void', 'amount': 62.5, 'approval': 'none'},
        {'txn_id': 'T-1002', 'exception_type': 'refund', 'amount': 75.0, 'approval': 'none'},
        {'txn_id': 'T-1003', 'exception_type': 'discount', 'amount': 120.0, 'approval': 'manager'},
        {'txn_id': 'T-1004', 'exception_type': 'price_override', 'amount': 30.0, 'approval': 'self'},
    ],
    'cash': [
        {'drawer_id': 'D-01', 'expected_cash': 850.0, 'counted_cash': 847.5},
        {'drawer_id': 'D-02', 'expected_cash': 1200.0, 'counted_cash': 1131.25},
        {'drawer_id': 'D-03', 'expected_cash': 400.0, 'counted_cash': 409.0},
        {'drawer_id': 'D-04', 'expected_cash': 600.0, 'counted_cash': 590.0},
    ],
}

INPUT = (
    'Store: Harbor Supply Co\n'
    'T-1001 | VOID | $62.50 | NO APPROVAL\n'
    'T-1002 | REFUND | $75.00 | NO APPROVAL\n'
    'T-1003 | DISCOUNT | $120.00 | approved by manager\n'
    'T-1004 | PRICE OVERRIDE | $30.00 | cashier self-approved\n'
    'D-01 | 850.00 | 847.50\nD-02 | 1,200.00 | 1,131.25\nD-03 | 400.00 | 409.00\nD-04 | 600.00 | 590.00\n'
)


class S0068Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANS.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([r['decision'] for r in e['exception_reviews']],
                         ['missing_approval', 'adherent', 'adherent', 'self_approved'])
        self.assertEqual([r['decision'] for r in e['cash_reviews']],
                         ['within_tolerance', 'shortage_escalate', 'overage_document', 'shortage_document'])
        self.assertAlmostEqual(e['net_variance'], -72.25)
        self.assertEqual(e['overall'], 'escalate')

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(INPUT, self.good), [])

    def _mut(self, fn):
        d = copy.deepcopy(self.expected)
        fn(d)
        return json.dumps(d)

    def test_bad_outputs_fail(self):
        bads = [
            self._mut(lambda d: d.pop('overall')),
            self._mut(lambda d: d.__setitem__('store_name', 'x')),
            self._mut(lambda d: d.__setitem__('net_variance', '-72.25')),
            self._mut(lambda d: d.__setitem__('net_variance', -72.26)),
            self._mut(lambda d: d['exception_reviews'][1].__setitem__('decision', 'missing_approval')),
            self._mut(lambda d: d['cash_reviews'][0].__setitem__('variance', 2.5)),
            self._mut(lambda d: d['cash_reviews'][3].__setitem__('decision', 'shortage_escalate')),
            self._mut(lambda d: d.__setitem__('exception_violation_count', True)),
            self._mut(lambda d: d.__setitem__('overall', 'follow_up')),
            self._mut(lambda d: d['exception_reviews'].pop()),
            self.good + 'x',
            '```json\n' + self.good + '\n```',
            '',
            '{}',
        ]
        for bad in bads:
            self.assertTrue(CHECK.check_grade(self.case, bad), bad[:80])

    def test_runtime_fix_lines(self):
        bad = self._mut(lambda d: d.__setitem__('cash_flag_count', 1))
        fixes = CHECK.check_runtime(INPUT, bad)
        self.assertTrue(fixes and fixes[0].startswith('FIX:'))

    def test_all_clear_and_follow_up(self):
        f = copy.deepcopy(FACTS)
        f['exceptions'] = [{'txn_id': 'A1', 'exception_type': 'void', 'amount': 50.0, 'approval': 'none'}]
        f['cash'] = [{'drawer_id': 'B1', 'expected_cash': 100.0, 'counted_cash': 95.0}]
        self.assertEqual(ANS.answer(f)['overall'], 'all_clear')
        f['cash'] = [{'drawer_id': 'B1', 'expected_cash': 100.0, 'counted_cash': 94.99}]
        r = ANS.answer(f)
        self.assertEqual(r['overall'], 'follow_up')
        self.assertEqual(r['cash_reviews'][0]['decision'], 'shortage_document')


if __name__ == '__main__':
    unittest.main()
