import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0745" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANSWER = _load("answer")

FACTS = {
    "studio": "Harbor Supply Co",
    "purge_before": "2022-01-01",
    "items": [
        {"file_name": "Spring_Flyer.AI", "checksum": "9f2c41", "last_modified": "2023-05-02", "project_status": "delivered", "usage_rights": "cleared"},
        {"file_name": "Dock_Photo_07.JPG", "checksum": "41be77", "last_modified": "2020-11-19", "project_status": "cancelled", "usage_rights": "cleared"},
        {"file_name": "Spring_Flyer_copy.ai", "checksum": "9f2c41", "last_modified": "2023-05-03", "project_status": "delivered", "usage_rights": "cleared"},
        {"file_name": "Logo.final.v2.png", "checksum": "c07d19", "last_modified": "2024-02-10", "project_status": "active", "usage_rights": "restricted"},
        {"file_name": "Client_Mark.svg", "checksum": "d55a02", "last_modified": "2021-03-08", "project_status": "delivered", "usage_rights": "restricted"},
        {"file_name": "readme", "checksum": "aa0001", "last_modified": "2022-01-01", "project_status": "cancelled", "usage_rights": "cleared"},
    ],
}

INPUT_TEXT = (
    "Studio archive log - Harbor Supply Co\n"
    "Purge-before date: 2022-01-01\n"
    "Spring_Flyer.AI | 9f2c41 | 2023-05-02 | delivered | cleared\n"
    "Dock_Photo_07.JPG | 41be77 | 2020-11-19 | cancelled | cleared\n"
    "Spring_Flyer_copy.ai | 9f2c41 | 2023-05-03 | delivered | cleared\n"
    "Logo.final.v2.png | c07d19 | 2024-02-10 | active | restricted\n"
    "Client_Mark.svg | d55a02 | 2021-03-08 | delivered | restricted\n"
    "readme | aa0001 | 2022-01-01 | cancelled | cleared\n"
)


class S0745Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {"input": INPUT_TEXT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        actions = [i["action"] for i in self.expected["items"]]
        self.assertEqual(actions, ["archive", "purge", "remove_duplicate", "keep_active", "archive_restricted", "archive"])
        classes = [i["asset_class"] for i in self.expected["items"]]
        self.assertEqual(classes, ["work_product", "photo", "work_product", "image", "image", "other"])
        self.assertEqual(self.expected["archived_count"], 3)
        self.assertEqual(self.expected["purged_count"], 1)

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(INPUT_TEXT, self.good), [])

    def test_pretty_and_fenced_pass(self):
        pretty = json.dumps(self.expected, indent=2)
        self.assertEqual(CHECK.check_grade(self.case, pretty), [])
        fenced = "`" * 3 + "json\n" + pretty + "\n" + "`" * 3
        self.assertEqual(CHECK.check_grade(self.case, fenced), [])

    def test_whole_float_count_passes(self):
        data = copy.deepcopy(self.expected)
        data["purged_count"] = 1.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(data)), [])

    def test_wrong_action_fails(self):
        data = copy.deepcopy(self.expected)
        data["items"][1]["action"] = "archive"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_wrong_class_fails(self):
        data = copy.deepcopy(self.expected)
        data["items"][0]["asset_class"] = "image"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_wrong_count_fails(self):
        data = copy.deepcopy(self.expected)
        data["archived_count"] = 2
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_string_count_fails(self):
        data = copy.deepcopy(self.expected)
        data["active_count"] = "1"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_bool_count_fails(self):
        data = copy.deepcopy(self.expected)
        data["active_count"] = True
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_dropped_field_fails(self):
        data = copy.deepcopy(self.expected)
        del data["duplicate_count"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_first_text_field_x_fails(self):
        data = copy.deepcopy(self.expected)
        data["studio"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_one_character_change_fails(self):
        data = copy.deepcopy(self.expected)
        data["items"][3]["file_name"] = "Logo.final.v3.png"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_case_change_in_name_fails(self):
        data = copy.deepcopy(self.expected)
        data["items"][0]["file_name"] = "Spring_Flyer.ai"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_item_dropped_fails(self):
        data = copy.deepcopy(self.expected)
        data["items"] = data["items"][:-1]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))

    def test_junk_appended_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " extra"))

    def test_empty_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))

    def test_extra_key_fails(self):
        data = copy.deepcopy(self.expected)
        data["note"] = "ok"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(data)))


if __name__ == "__main__":
    unittest.main()
