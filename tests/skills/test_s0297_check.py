import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0297' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

INPUT = (
    'Web Ops Log - Harbor Supply Co Portal\n'
    '1. INC-4012 | Checkout service | Investigating since 09:10 | customer-facing | full outage\n'
    '2. INC-4009 | Order search | Resolved 14:40, fix confirmed | customer-facing | slow responses (degraded)\n'
    '3. CHG-221 | Staff wiki | Scheduled change, Sat 22:00 | internal only | no user impact\n'
    '4. REL-87 | Mobile app | Deployed v5.2 | customer-facing | no disruption\n'
    '5. CHG-230 | Login page | planned maintenance Sun 01:00 | public site | site down for 30 min\n'
    '6. INC-4020 | Image CDN | Investigating | customer-facing | no user impact\n'
    '7. CHG-231 | Search | Scheduled change | customer-facing | no user impact\n'
)
FACTS = {
    'site_name': 'Harbor Supply Co Portal',
    'entries': [
        {'ticket': 'INC-4012', 'system': 'Checkout service', 'kind': 'incident_open', 'audience': 'public', 'impact': 'outage'},
        {'ticket': 'INC-4009', 'system': 'Order search', 'kind': 'incident_resolved', 'audience': 'public', 'impact': 'degraded'},
        {'ticket': 'CHG-221', 'system': 'Staff wiki', 'kind': 'planned_change', 'audience': 'internal', 'impact': 'none'},
        {'ticket': 'REL-87', 'system': 'Mobile app', 'kind': 'released_update', 'audience': 'public', 'impact': 'none'},
        {'ticket': 'CHG-230', 'system': 'Login page', 'kind': 'planned_change', 'audience': 'public', 'impact': 'outage'},
        {'ticket': 'INC-4020', 'system': 'Image CDN', 'kind': 'incident_open', 'audience': 'public', 'impact': 'none'},
        {'ticket': 'CHG-231', 'system': 'Search', 'kind': 'planned_change', 'audience': 'public', 'impact': 'none'},
    ],
}
EXPECTED = ans.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        n = EXPECTED['notices']
        self.assertEqual(n[0]['notice_type'], 'problem_alert')
        self.assertEqual(n[1]['channel'], 'status_banner')
        self.assertEqual(n[2]['notice_type'], 'no_notice')
        self.assertEqual(n[3]['notice_type'], 'update_notice')
        self.assertEqual(n[4]['channel'], 'email_and_banner')
        self.assertEqual(n[5]['notice_type'], 'no_notice')
        self.assertEqual(n[6]['channel'], 'release_notes')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(CASE, '```json\n' + json.dumps(EXPECTED) + '\n```'), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + ' done'))

    def test_wrong_site(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['site'] = 'x'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_decision(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notices'][2]['notice_type'] = 'change_announcement'
        bad['notices'][2]['channel'] = 'release_notes'
        bad['notices'][2]['urgency'] = 'advance'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_channel_same_type(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notices'][0]['channel'] = 'status_banner'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_combo(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notices'][3]['channel'] = 'email_and_banner'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_dropped_field(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad['notices'][0]['urgency']
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad2 = json.loads(json.dumps(EXPECTED))
        del bad2['notices']
        self.assertTrue(check.check_grade(CASE, json.dumps(bad2)))

    def test_wrong_type(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notices'][0]['ticket'] = 1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_char_change(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notices'][1]['ticket'] = 'INC-4008'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_notice(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['notices'].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
