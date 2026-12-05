from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestS0688Check(unittest.TestCase):
    def setUp(self):
        base = Path(__file__).resolve().parents[2] / "skills" / "s0688"
        self.check = _load_module(base / "scripts" / "check.py")
        self.answer = _load_module(base / "scripts" / "answer.py")
        manifest_path = base / "manifest.json"
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    def test_facts_examples_pass_answer_and_check(self):
        examples = self.manifest["facts_examples"]
        for facts in examples:
            expected = self.answer.answer(facts)
            case = {"input": facts, "expected": expected}
            output_str = json.dumps(expected)
            self.assertEqual([], self.check.check_runtime(facts, output_str))
            self.assertEqual([], self.check.check_grade(case, output_str))

    def test_grade_catches_mutations(self):
        facts = self.manifest["facts_examples"][0]
        expected = self.answer.answer(facts)
        case = {"input": facts, "expected": expected}

        # 1. Dropped required field
        bad1 = dict(expected)
        del bad1["course_id"]
        self.assertTrue(self.check.check_grade(case, json.dumps(bad1)))

        # 2. Text field changed
        bad2 = dict(expected)
        bad2["course_id"] = "x"
        self.assertTrue(self.check.check_grade(case, json.dumps(bad2)))

        # 3. Field changed to another type
        bad3 = dict(expected)
        bad3["total_enrolled"] = str(expected["total_enrolled"])
        self.assertTrue(self.check.check_grade(case, json.dumps(bad3)))

        # 4. Number off by small amount
        bad4 = json.loads(json.dumps(expected))
        bad4["records"][0]["attendance_rate_pct"] += 1.0
        self.assertTrue(self.check.check_grade(case, json.dumps(bad4)))

        # 5. Empty output
        self.assertTrue(self.check.check_grade(case, ""))

        # 6. Record status modified
        bad6 = json.loads(json.dumps(expected))
        bad6["records"][0]["overall_record_status"] = "action_required"
        self.assertTrue(self.check.check_grade(case, json.dumps(bad6)))


if __name__ == "__main__":
    unittest.main()
