import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0800' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0800_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANSWER = _load('answer')

INPUT = '''NEURODIAGNOSTIC LAB - STUDY PACKET
Accession: ND-40417   Patient ID: P-20931   Study date: 2026-03-13
Study: NCS (nerve conduction study), left median / right ulnar
Ordering: Dr. Helena Marsh, Harbor Neurology Group - order flag: urgent
Reading: Dr. Tomas Reyes
Directory: Dr. Marsh - prefers secure email
Nerve | Parameter | Result | Reference
Left Median motor | Distal Lat (ms) | 4.9 | <= 4.4
Left Median motor | Amp (mV) | 5.8 | >= 4.0
Left Median motor | CV (m/s) | 41 | >= 49
Right Ulnar motor | Distal Lat (ms) | 3.1 | <= 3.3
Tech log: 09:40 mild movement artifact, trace repeated
'''

FACTS = {
    'accession_no': 'ND-40417', 'patient_id': 'P-20931', 'study_date': '2026-03-13',
    'study_type': 'NCS', 'ordering_physician': 'Dr. Helena Marsh',
    'reading_physician': 'Dr. Tomas Reyes', 'preferred_delivery': 'secure_email',
    'order_urgency': 'urgent',
    'measurements': [
        {'site': 'Left Median motor', 'parameter': 'distal_latency', 'value': 4.9, 'limit': 4.4},
        {'site': 'Left Median motor', 'parameter': 'amplitude', 'value': 5.8, 'limit': 4.0},
        {'site': 'Left Median motor', 'parameter': 'conduction_velocity', 'value': 41, 'limit': 49},
        {'site': 'Right Ulnar motor', 'parameter': 'distal_latency', 'value': 3.1, 'limit': 3.3},
    ],
    'events': [{'clock_time': '09:40', 'category': 'artifact'}],
}

EXPECTED = {
    'accession_no': 'ND-40417', 'patient_id': 'P-20931',
    'ordering_physician': 'Dr. Helena Marsh', 'reading_physician': 'Dr. Tomas Reyes',
    'send_to': 'ordering_physician',
    'measurements': [
        {'site': 'Left Median motor', 'grade': 'mild'},
        {'site': 'Left Median motor', 'grade': 'normal'},
        {'site': 'Left Median motor', 'grade': 'mild'},
        {'site': 'Right Ulnar motor', 'grade': 'normal'},
    ],
    'events': [{'clock_time': '09:40', 'reportable': 'no'}],
    'abnormal_count': 2, 'reportable_event_count': 0, 'study_quality': 'adequate',
    'overall_impression': 'abnormal', 'priority': 'expedited', 'submit_via': 'secure_email',
    'report_due': '2026-03-14',
}

CASE = {'input': INPUT, 'expected': EXPECTED}


def _out(obj):
    return json.dumps(obj)


class TestS0800(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(ANSWER.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, _out(EXPECTED)), [])
        self.assertEqual(CHECK.check_runtime(INPUT, _out(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, '```json\n' + _out(EXPECTED) + '\n```'), [])

    def test_eeg_seizure_case(self):
        facts = {
            'accession_no': 'EG-2207', 'patient_id': 'P-88412', 'study_date': '2026-01-30',
            'study_type': 'EEG', 'ordering_physician': 'Dr. Priya Nand',
            'reading_physician': 'Dr. Wen Okafor', 'preferred_delivery': 'fax',
            'order_urgency': 'routine',
            'measurements': [{'site': 'Posterior alpha', 'parameter': 'dominant_rhythm_frequency', 'value': 9.5, 'limit': 8.0}],
            'events': [{'clock_time': '14:05', 'category': 'normal_variant'},
                       {'clock_time': '14:12', 'category': 'seizure'}],
        }
        exp = ANSWER.answer(facts)
        self.assertEqual(exp['overall_impression'], 'critical')
        self.assertEqual(exp['priority'], 'stat')
        self.assertEqual(exp['submit_via'], 'phone_and_ehr')
        self.assertEqual(exp['send_to'], 'reading_physician')
        self.assertEqual(exp['report_due'], '2026-01-30')

    def test_boundary_grades(self):
        self.assertEqual(ANSWER._grade('distal_latency', 4.4, 4.4), 'normal')
        self.assertEqual(ANSWER._grade('conduction_velocity', 40, 50), 'mild')
        self.assertEqual(ANSWER._grade('conduction_velocity', 25, 50), 'moderate')
        self.assertEqual(ANSWER._grade('conduction_velocity', 24, 50), 'severe')
        self.assertEqual(ANSWER._grade('amplitude', 9.0, 4.0), 'normal')

    def test_wrong_grade_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['measurements'][0]['grade'] = 'moderate'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad['priority']
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_count_as_string_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['abnormal_count'] = '2'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(CHECK.check_grade(CASE, _out(EXPECTED) + ' junk'))
        self.assertTrue(CHECK.check_grade(CASE, ''))

    def test_due_date_wrong_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['report_due'] = '2026-03-16'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_first_text_field_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['accession_no'] = 'x'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_missing_row_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['measurements'] = bad['measurements'][:3]
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_inconsistent_overall_fails_runtime(self):
        bad = copy.deepcopy(EXPECTED)
        bad['overall_impression'] = 'normal'
        self.assertTrue(CHECK.check_runtime(INPUT, _out(bad)))


if __name__ == '__main__':
    unittest.main()
