import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0719' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')
check_grade = check.check_grade

FACTS = {
    'notify_threshold': 2500,
    'lines': [
        {'asset_id': 'AV-1042', 'status': 'degraded', 'estimate': 1800},
        {'asset_id': 'AV-2210', 'status': 'out_of_service', 'estimate': 600},
        {'asset_id': 'AV-3317', 'status': 'operational', 'estimate': 2500},
        {'asset_id': 'AV-4408', 'status': 'degraded', 'estimate': 3200},
        {'asset_id': 'AV-5521', 'status': 'operational', 'estimate': 90},
    ],
}
INPUT = (
    'EQUIPMENT REPAIR LOG - Studio B\n'
    'Policy: repairs estimated at 2500 dollars or more, and units out of service, go to the supervisor.\n'
    'AV-1042 | Camera CCU | Status: degraded | Repair estimate: 1800\n'
    'AV-2210 | Audio mixer | Status: out of service | Repair estimate: 600\n'
    'AV-3317 | Video switcher | Status: in service | Repair estimate: 2500\n'
    'AV-4408 | Projector | Status: degraded | Repair estimate: 3200\n'
    'AV-5521 | Headset | Status: in service | Repair estimate: 90\n'
)
EXPECTED = answer_mod.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


class TestS0719(unittest.TestCase):
    def test_expected_values(self):
        acts = [n['action'] for n in EXPECTED['notifications']]
        self.assertEqual(acts, ['log_only', 'notify_supervisor', 'notify_supervisor', 'notify_supervisor', 'log_only'])
        self.assertEqual(EXPECTED['notify_count'], 3)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check_grade(CASE, '```json\n' + json.dumps(EXPECTED) + '\n```'), [])

    def test_wrong_action_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notifications'][0]['action'] = 'notify_supervisor'
        bad['notify_count'] = 4
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notify_count'] = 2
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad['notify_count']
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notifications'][0]['asset_id'] = 'x'
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notify_count'] = '3'
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad['notify_count'] = True
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = json.dumps(EXPECTED).replace('AV-3317', 'AV-3318')
        self.assertTrue(check_grade(CASE, bad))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + ' junk'))
        self.assertTrue(check_grade(CASE, ''))

    def test_order_swap_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notifications'][0], bad['notifications'][1] = bad['notifications'][1], bad['notifications'][0]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_fix_unknown_asset(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notifications'][0]['asset_id'] = 'ZZ-9'
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any(f.startswith('FIX:') for f in fixes))


if __name__ == '__main__':
    unittest.main()
