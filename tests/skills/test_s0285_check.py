import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0285' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0285_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

INPUT = (
    'SYSTEM HANDOFF NOTES - Harbor Supply Co Order Gateway - release v2.4.1\n'
    '[E01] We decided to put the billing queue in front of the ledger.\n'
    '[E02] Interface contract for order intake: JSON over HTTPS.\n'
    '[E03] Prerequisite: java 17 runtime on every host.\n'
    '[E04] Install step: run the installer for the gateway package.\n'
    '[E05] Known issue: slow first login; workaround is to retry.\n'
)
FACTS = {
    'system_name': 'Harbor Supply Co Order Gateway',
    'release_label': 'v2.4.1',
    'entries': [
        {'entry_id': 'E01', 'subject': 'billing queue', 'kind': 'architecture_decision'},
        {'entry_id': 'E02', 'subject': 'order intake', 'kind': 'interface_contract'},
        {'entry_id': 'E03', 'subject': 'java 17 runtime', 'kind': 'prerequisite'},
        {'entry_id': 'E04', 'subject': 'gateway package', 'kind': 'install_step'},
        {'entry_id': 'E05', 'subject': 'slow first login', 'kind': 'known_issue'},
    ],
}


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def bad(self, mutate):
        obj = copy.deepcopy(self.expected)
        mutate(obj)
        return json.dumps(obj)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_expected_values(self):
        self.assertEqual(self.expected['design_count'], 2)
        self.assertEqual(self.expected['install_count'], 2)
        self.assertEqual(self.expected['info_count'], 1)
        self.assertEqual(self.expected['missing_documents'], [])

    def test_missing_document_case(self):
        facts = {'system_name': 'Quillon Depot Scheduler', 'release_label': 'v1.0.3',
                 'entries': [{'entry_id': 'A1', 'subject': 'x', 'kind': 'install_step'},
                             {'entry_id': 'A2', 'subject': 'y', 'kind': 'support_contact'}]}
        exp = ans.answer(facts)
        self.assertEqual(exp['missing_documents'], ['design_specification'])
        src = 'Quillon Depot Scheduler v1.0.3 [A1] [A2]'
        self.assertEqual(check.check_grade({'input': src, 'expected': exp}, json.dumps(exp)), [])

    def test_bad_outputs_fail(self):
        def drop(o):
            del o['items']

        def first_text(o):
            o['system'] = 'x'

        def wrong_type(o):
            o['design_count'] = '2'

        def wrong_section(o):
            o['items'][3]['section'] = 'before_you_begin'

        def wrong_doc(o):
            o['items'][0]['document'] = 'system_information'
            o['items'][0]['section'] = 'contacts'

        def swap(o):
            o['items'][0], o['items'][1] = o['items'][1], o['items'][0]

        def drop_item(o):
            o['items'].pop()

        def bad_missing(o):
            o['missing_documents'] = ['system_information']

        def bool_count(o):
            o['info_count'] = True

        def char(o):
            o['release'] = 'v2.4.2'

        for m in (drop, first_text, wrong_type, wrong_section, wrong_doc, swap, drop_item,
                  bad_missing, bool_count, char):
            self.assertTrue(check.check_grade(self.case, self.bad(m)), m.__name__)

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_grade(self.case, '{}'))

    def test_whole_float_count_ok(self):
        o = copy.deepcopy(self.expected)
        o['design_count'] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])
        o['design_count'] = 2.5
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))


if __name__ == '__main__':
    unittest.main()
