import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's1134' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s1134_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'job_title': 'Harbor Supply Co Spring Catalog',
    'items': [
        {'item_id': 'P2-01', 'page': 2, 'element': 'Hero photo', 'stage': 'first_proof', 'property': 'image_ppi', 'shown_value': 240, 'required_value': 300, 'feedback': 'approved'},
        {'item_id': 'P2-02', 'page': 2, 'element': 'Body text', 'stage': 'first_proof', 'property': 'font_size_pt', 'shown_value': 10, 'required_value': 10, 'feedback': 'change_requested'},
        {'item_id': 'P3-01', 'page': 3, 'element': 'Banner', 'stage': 'draft', 'property': 'image_ppi', 'shown_value': 72, 'required_value': 300, 'feedback': 'no_comment'},
        {'item_id': 'P3-02', 'page': 3, 'element': 'Cover edge', 'stage': 'final_proof', 'property': 'bleed_mm', 'shown_value': 5, 'required_value': 3, 'feedback': 'approved'},
        {'item_id': 'P4-01', 'page': 4, 'element': 'Text block', 'stage': 'final_proof', 'property': 'margin_mm', 'shown_value': 12.5, 'required_value': 12, 'feedback': 'approved'},
    ],
}
INPUT = (
    'Proof monitor review log - Harbor Supply Co Spring Catalog\n'
    'P2-01 | p.2 | Hero photo | first proof | image resolution (ppi) | monitor 240 | instructions 300 | reviewer: approved\n'
    'P2-02 | p.2 | Body text | first proof | body type size (pt) | monitor 10 | instructions 10 | reviewer: change requested\n'
    'P3-01 | p.3 | Banner | draft | image resolution (ppi) | monitor 72 | instructions 300 | reviewer: no comment\n'
    'P3-02 | p.3 | Cover edge | final proof | bleed (mm) | monitor 5 | instructions 3 | reviewer: approved\n'
    'P4-01 | p.4 | Text block | final proof | inside margin (mm) | monitor 12.5 | instructions 12 | reviewer: approved\n'
)


class TestS1134(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        acts = [i['action'] for i in self.expected['items']]
        self.assertEqual(acts, ['modify_to_spec', 'modify_per_feedback', 'keep', 'keep', 'modify_to_spec'])
        self.assertEqual(self.expected['modification_count'], 3)
        self.assertEqual(self.expected['job_status'], 'needs_revision')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_float_whole_count_passes(self):
        d = json.loads(self.good)
        d['modification_count'] = 3.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' junk'))

    def test_fence_fails(self):
        self.assertTrue(check.check_grade(self.case, '```json\n' + self.good + '\n```'))

    def test_dropped_field_fails(self):
        d = json.loads(self.good)
        del d['job_status']
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_action_fails(self):
        d = json.loads(self.good)
        d['items'][0]['action'] = 'keep'
        d['items'][0]['change'] = 'none'
        d['modification_count'] = 2
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_change_fails(self):
        d = json.loads(self.good)
        d['items'][4]['change'] = 'extend_bleed'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_first_text_x_fails(self):
        d = json.loads(self.good)
        d['job_title'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_type_change_fails(self):
        d = json.loads(self.good)
        d['modification_count'] = '3'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d['modification_count'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_char_change_fails(self):
        d = json.loads(self.good)
        d['items'][1]['item_id'] = 'P2-03'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_inconsistent_status_fails(self):
        d = json.loads(self.good)
        d['job_status'] = 'ready_for_output'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))

    def test_missing_item_fails(self):
        d = json.loads(self.good)
        d['items'] = d['items'][:-1]
        d['modification_count'] = 2
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_all_keep_ready(self):
        facts = {'job_title': 'Quillon Depot Newsletter', 'items': [
            {'item_id': 'N1-01', 'page': 1, 'element': 'Masthead', 'stage': 'final_proof', 'property': 'font_size_pt', 'shown_value': 24, 'required_value': 24, 'feedback': 'approved'},
            {'item_id': 'N1-02', 'page': 1, 'element': 'Lead photo', 'stage': 'final_proof', 'property': 'image_ppi', 'shown_value': 350, 'required_value': 300, 'feedback': 'no_comment'}]}
        out = ans.answer(facts)
        self.assertEqual(out['job_status'], 'ready_for_output')
        self.assertEqual(out['modification_count'], 0)


if __name__ == '__main__':
    unittest.main()
