import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "hr-resume-rubric-score"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "hr_resume_rubric_score_" + name, SCRIPTS / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _load("check")
RENDER = _load("render")
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
render_card = RENDER.render_card

INPUT = (
    "JOB POSTING\n"
    "Requisition: REQ-0001\n"
    "Title: Test Engineer\n"
    "Minimum years of experience: 4\n"
    "Required skills: Python; SQL\n"
    "Preferred certifications: AWS Certified Developer\n"
    "Work authorization: must be authorized to work in the United States without sponsorship\n"
    "\n"
    "SCORING RUBRIC\n"
    "C1 | weight=40 | mandatory=yes | Meets the minimum years of experience requirement\n"
    "C2 | weight=30 | mandatory=yes | Demonstrates Python experience\n"
    "C3 | weight=20 | mandatory=no | Holds a listed preferred certification\n"
    "C4 | weight=10 | mandatory=no | Is authorized to work in the United States without sponsorship\n"
    "\n"
    "RESUME\n"
    "Avery Stone\n"
    "Portland, OR | avery.stone@example.com\n"
    "\n"
    "SUMMARY\n"
    "Test engineer with 5 years of experience in Python and SQL.\n"
    "\n"
    "SKILLS\n"
    "Python, SQL, pytest\n"
    "\n"
    "APPLICATION\n"
    "Total years of experience: 5\n"
    "Work authorization: Authorized without sponsorship\n"
)

EXPECTED = {
    "candidate_name": "Avery Stone",
    "years_experience": 5,
    "required_skills_found": ["Python", "SQL"],
    "certifications_found": [],
    "work_auth": True,
    "rubric_scores": {
        "C1": {
            "weight": 40,
            "mandatory": True,
            "met": True,
            "evidence": "Total years of experience: 5",
        },
        "C2": {"weight": 30, "mandatory": True, "met": True, "evidence": "Python"},
        "C3": {"weight": 20, "mandatory": False, "met": False, "evidence": ""},
        "C4": {
            "weight": 10,
            "mandatory": False,
            "met": True,
            "evidence": "Work authorization: Authorized without sponsorship",
        },
    },
    "score": 80,
    "max_score": 100,
    "percentage": 80.0,
    "mandatory_gate_passed": True,
    "recommendation": "advance",
}

OTHER_CASE_INPUT = INPUT.replace("Test Engineer", "Staff Nurse").replace(
    "Avery Stone", "Rosa Lind"
)
OTHER_EXPECTED = json.loads(json.dumps(EXPECTED))
OTHER_EXPECTED["candidate_name"] = "Rosa Lind"
OTHER_EXPECTED["rubric_scores"]["C1"]["evidence"] = "Total years of experience: 2"


def make_case(input_text=INPUT, expected=None):
    return {
        "input": input_text,
        "expected": json.loads(json.dumps(expected or EXPECTED)),
    }


def dump(value):
    return json.dumps(value)


class TestHrResumeRubricScoreCheck(unittest.TestCase):
    def setUp(self):
        self.case = make_case()
        self.good = json.loads(json.dumps(EXPECTED))

    def test_valid_record_passes_both_phases(self):
        out = dump(self.good)
        self.assertEqual(check_runtime(INPUT, out), [])
        self.assertEqual(check_grade(self.case, out), [])

    def test_renderer_rebuilds_the_same_record_from_a_card(self):
        card = {
            key: self.good[key]
            for key in (
                "candidate_name",
                "years_experience",
                "required_skills_found",
                "certifications_found",
                "work_auth",
            )
        }
        card["rubric_scores"] = [
            {"criterion_id": cid, **entry}
            for cid, entry in self.good["rubric_scores"].items()
        ]
        rendered, fixes = render_card(dump(card))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered), self.good)

    def test_renderer_accepts_a_map_form_card(self):
        card = {
            key: self.good[key]
            for key in (
                "candidate_name",
                "years_experience",
                "required_skills_found",
                "certifications_found",
                "work_auth",
            )
        }
        card["rubric_scores"] = self.good["rubric_scores"]
        rendered, fixes = render_card(dump(card))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered), self.good)

    def test_renderer_computes_a_rounded_percentage(self):
        card = {
            "candidate_name": "Jordan Pike",
            "years_experience": 6,
            "required_skills_found": [],
            "certifications_found": [],
            "work_auth": True,
            "rubric_scores": [
                {
                    "criterion_id": "C1",
                    "weight": 65,
                    "mandatory": True,
                    "met": True,
                    "evidence": "x",
                },
                {
                    "criterion_id": "C2",
                    "weight": 30,
                    "mandatory": False,
                    "met": False,
                    "evidence": "",
                },
            ],
        }
        rendered, fixes = render_card(dump(card))
        self.assertEqual(fixes, [])
        record = json.loads(rendered)
        self.assertEqual((record["score"], record["max_score"]), (65, 95))
        self.assertEqual(record["percentage"], 68.42)
        self.assertEqual(record["recommendation"], "hold")

    def test_renderer_rejects_invalid_probes(self):
        for bad in ("", "{}", "<<<junk>>>", "```json\n{}\n```", "[]"):
            rendered, fixes = render_card(bad)
            self.assertIsNone(rendered, bad)
            self.assertTrue(fixes, bad)

    def test_wrong_met_decision_fails_grade_only(self):
        bad = json.loads(dump(self.good))
        bad["rubric_scores"]["C3"]["met"] = True
        bad["rubric_scores"]["C3"]["evidence"] = "Python, SQL, pytest"
        bad["score"] = 100
        bad["percentage"] = 100.0
        out = dump(bad)
        self.assertEqual(check_runtime(INPUT, out), [])
        self.assertTrue(check_grade(self.case, out))

    def test_wrong_candidate_name_fails_grade(self):
        bad = json.loads(dump(self.good))
        bad["candidate_name"] = "Avery Stones"
        out = dump(bad)
        self.assertTrue(check_grade(self.case, out))

    def test_cross_case_answer_fails_grade(self):
        self.assertTrue(check_grade(self.case, dump(OTHER_EXPECTED)))

    def test_ungrounded_evidence_fails_runtime(self):
        bad = json.loads(dump(self.good))
        bad["rubric_scores"]["C1"]["evidence"] = "five years of backend work"
        out = dump(bad)
        self.assertTrue(check_runtime(INPUT, out))
        self.assertTrue(check_grade(self.case, out))

    def test_empty_evidence_on_met_criterion_fails(self):
        bad = json.loads(dump(self.good))
        bad["rubric_scores"]["C2"]["evidence"] = ""
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_wrong_weight_fails_runtime(self):
        bad = json.loads(dump(self.good))
        bad["rubric_scores"]["C2"]["weight"] = 35
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_missing_rubric_criterion_fails(self):
        bad = json.loads(dump(self.good))
        del bad["rubric_scores"]["C3"]
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_missing_field_fails(self):
        bad = json.loads(dump(self.good))
        del bad["work_auth"]
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_extra_field_fails(self):
        bad = json.loads(dump(self.good))
        bad["notes"] = "strong candidate"
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_wrong_percentage_fails_runtime(self):
        bad = json.loads(dump(self.good))
        bad["percentage"] = 80.5
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_wrong_recommendation_and_gate_fail_runtime(self):
        bad = json.loads(dump(self.good))
        bad["recommendation"] = "hold"
        self.assertTrue(check_runtime(INPUT, dump(bad)))
        worse = json.loads(dump(self.good))
        worse["mandatory_gate_passed"] = False
        self.assertTrue(check_runtime(INPUT, dump(worse)))

    def test_skill_not_in_posting_fails_runtime(self):
        bad = json.loads(dump(self.good))
        bad["required_skills_found"] = ["Python", "SQL", "Kubernetes"]
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_markdown_fence_and_empty_output_fail(self):
        self.assertTrue(check_grade(self.case, "```json\n" + dump(self.good) + "\n```"))
        self.assertTrue(check_grade(self.case, ""))
        self.assertTrue(check_grade(self.case, "{}"))


if __name__ == "__main__":
    unittest.main()
