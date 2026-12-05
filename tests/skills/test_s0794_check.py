import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0794" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "report_id": "ACC-20417",
    "dose_alert_mgy": 500,
    "procedures": [
        {"procedure_name": "CT-Guided Lung Biopsy", "status": "completed", "finding": "suspicious",
         "complication": "none", "contrast_ml": 0, "dose_mgy": 120.5},
        {"procedure_name": "Renal Artery Angiogram", "status": "aborted", "finding": "indeterminate",
         "complication": "minor", "contrast_ml": 80, "dose_mgy": 560.0},
        {"procedure_name": "Liver Biopsy", "status": "cancelled", "finding": "not_assessed",
         "complication": "none", "contrast_ml": 0, "dose_mgy": 0},
    ],
}
INPUT = (
    "Accession ACC-20417 | Dose alert level: 500 mGy\n"
    "1. CT-Guided Lung Biopsy - technically successful. Contrast 0 mL.\n"
    "2. Renal Artery Angiogram - stopped early. Contrast 80 mL.\n"
    "3. Liver Biopsy - not performed.\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_expected_values(self):
        e = self.exp
        self.assertEqual(e["performed_count"], 2)
        self.assertEqual(e["contrast_total_ml"], 80)
        self.assertEqual([p["follow_up"] for p in e["procedures"]],
                         ["tumor_board", "repeat_imaging", "reschedule"])
        self.assertEqual(e["procedures"][1]["dose_flag"], "above_alert")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_bad_outputs_fail(self):
        bad = []
        d = json.loads(self.good)
        del d["performed_count"]
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["report_id"] = "x"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["contrast_total_ml"] = "80"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["contrast_total_ml"] = 81
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["procedures"][0]["dose_flag"] = "above_alert"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["procedures"][1]["outcome"] = "no_complication"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["procedures"] = d["procedures"][:2]
        bad.append(json.dumps(d))
        bad.append(self.good + " junk")
        bad.append(self.good[:-2] + "}")
        bad.append("")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b)

    def test_runtime_catches_follow_up(self):
        d = json.loads(self.good)
        d["procedures"][0]["follow_up"] = "routine"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
