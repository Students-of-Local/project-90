import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0276' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0276_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

INPUT = (
    'CHANGE REQUEST CR-4471 - Harbor Supply Co Order Portal\n'
    'Requirement: discount of 10% on orders of $400.00 or more (currently 5% on $500.00 or more). '
    'Flat shipping fee $8.00.\n'
    'TC-01 | $450.00 | $413.00\nTC-02 | $600.00 | $578.00\nTC-03 | $300.00 | $308.00\nTC-04 | $500.00 | $508.00\n'
)

FACTS = {
    'change_id': 'CR-4471',
    'system_name': 'Harbor Supply Co Order Portal',
    'adjustment_kind': 'discount',
    'old_percent': 5,
    'new_percent': 10,
    'old_threshold': 500,
    'new_threshold': 400,
    'shipping_fee': 8,
    'tests': [
        {'test_id': 'TC-01', 'subtotal': 450, 'observed_total': 413},
        {'test_id': 'TC-02', 'subtotal': 600, 'observed_total': 578},
        {'test_id': 'TC-03', 'subtotal': 300, 'observed_total': 308},
        {'test_id': 'TC-04', 'subtotal': 500, 'observed_total': 508},
    ],
}


class TestS0276(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}

    def test_hand_worked_answer(self):
        e = self.expected
        self.assertEqual([r['expected_total'] for r in e['results']], [413.0, 548.0, 308.0, 458.0])
        self.assertEqual([r['cause'] for r in e['results']],
                         ['none', 'old_rule_applied', 'none', 'adjustment_missing'])
        self.assertEqual(e['decision'], 'hold')
        self.assertEqual((e['tests_failed'], e['tests_at_or_above_threshold'], e['tests_below_threshold']), (2, 3, 1))

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_surcharge_and_other_causes(self):
        facts = copy.deepcopy(FACTS)
        facts['adjustment_kind'] = 'surcharge'
        facts['tests'] = [
            {'test_id': 'TC-01', 'subtotal': 450, 'observed_total': 503.0},
            {'test_id': 'TC-02', 'subtotal': 300, 'observed_total': 338.0},
            {'test_id': 'TC-03', 'subtotal': 300, 'observed_total': 300.0},
            {'test_id': 'TC-04', 'subtotal': 400, 'observed_total': 448.0},
        ]
        e = ans.answer(facts)
        self.assertEqual([r['expected_total'] for r in e['results']], [503.0, 308.0, 308.0, 448.0])
        self.assertEqual([r['cause'] for r in e['results']],
                         ['none', 'adjustment_wrongly_applied', 'other_mismatch', 'none'])

    def test_needs_more_tests_and_approve(self):
        facts = copy.deepcopy(FACTS)
        facts['tests'] = [{'test_id': 'TC-01', 'subtotal': 450, 'observed_total': 413}]
        self.assertEqual(ans.answer(facts)['decision'], 'needs_more_tests')
        facts['tests'].append({'test_id': 'TC-03', 'subtotal': 300, 'observed_total': 308})
        self.assertEqual(ans.answer(facts)['decision'], 'approve')

    def test_bad_outputs_fail(self):
        good = self.expected
        bads = []
        b = copy.deepcopy(good); del b['decision']; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['change_id'] = 'x'; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['tests_run'] = '4'; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['results'][1]['expected_total'] = 578.0; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['results'][3]['cause'] = 'other_mismatch'; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['decision'] = 'approve'; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['results'][0]['expected_total'] = 413.01; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b['system_name'] = 'Harbor Supply Co Order Portal2'; bads.append(json.dumps(b))
        bads.append(json.dumps(good) + ' done')
        bads.append('```json\n' + json.dumps(good) + '\n```')
        bads.append('')
        for bad in bads:
            self.assertTrue(check.check_grade(self.case, bad), bad[:60])

    def test_runtime_consistency(self):
        b = copy.deepcopy(self.expected)
        b['results'][0]['result'] = 'fail'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(b)))


if __name__ == '__main__':
    unittest.main()
