import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0339' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'pool_octet2': 42,
    'segments': [
        {'name': 'Front Office', 'vlan_id': 10, 'hosts': 50, 'growth_percent': 10},
        {'name': 'Warehouse Scanners', 'vlan_id': 20, 'hosts': 120, 'growth_percent': 20},
        {'name': 'Guest WiFi', 'vlan_id': 30, 'hosts': 12, 'growth_percent': 25},
        {'name': 'Printers', 'vlan_id': 40, 'hosts': 5, 'growth_percent': 0},
    ],
    'devices': [
        {'hostname': 'SW-2F-01', 'device_type': 'switch', 'scope': 'lan', 'mode': 'install', 'ports_total': 24, 'ports_used': 18},
        {'hostname': 'RTR-EDGE-1', 'device_type': 'router', 'scope': 'wan', 'mode': 'test', 'ports_total': 8, 'ports_used': 3},
    ],
}

INPUT = (
    'LAN/WAN INSTALLATION WORK ORDER - Harbor Supply Co\n'
    'Address pool: 10.42.0.0/16\n'
    'Front Office | 10 | 50 | 10%\n'
    'Warehouse Scanners | 20 | 120 | 20%\n'
    'Guest WiFi | 30 | 12 | 25%\n'
    'Printers | 40 | 5 | 0%\n'
    'SW-2F-01 | switch | LAN | 24 | 18 | install\n'
    'RTR-EDGE-1 | router | WAN | 8 | 3 | test\n'
)


class S0339Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_known_values(self):
        s = {x['name']: x for x in self.expected['segments']}
        self.assertEqual(s['Warehouse Scanners']['network_octet3'], 0)
        self.assertEqual(s['Front Office']['network_octet3'], 1)
        self.assertEqual(s['Guest WiFi']['network_octet4'], 64)
        self.assertEqual(s['Printers']['gateway_octet4'], 97)
        self.assertEqual(s['Front Office']['prefix_length'], 26)
        d = self.expected['devices']
        self.assertEqual(d[1]['profile'], 'wan_uplink')
        self.assertEqual(d[1]['spare_ports'], 5)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' x'))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad['segments'][0]['usable_hosts']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_number_fails(self):
        bad = json.loads(self.good)
        bad['segments'][2]['network_octet4'] = 65
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(self.good)
        bad['segments'][0]['vlan_id'] = '10'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(self.good)
        bad['segments'][0]['name'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_bad_profile_fails(self):
        bad = json.loads(self.good)
        bad['devices'][1]['profile'] = 'inter_vlan_routing'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_overlap_runtime_fix(self):
        bad = json.loads(self.good)
        bad['segments'][0]['network_octet3'] = 0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_rounding_up(self):
        facts = {
            'pool_octet2': 17,
            'segments': [{'name': 'Lab', 'vlan_id': 110, 'hosts': 30, 'growth_percent': 12.5}],
            'devices': [{'hostname': 'HUB-A1', 'device_type': 'hub', 'scope': 'lan', 'mode': 'test', 'ports_total': 12, 'ports_used': 12}],
        }
        out = ans.answer(facts)
        self.assertEqual(out['segments'][0]['usable_hosts'], 62)
        self.assertEqual(out['devices'][0]['spare_ports'], 0)


if __name__ == '__main__':
    unittest.main()
