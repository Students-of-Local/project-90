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


check = _load("check")
ans = _load("answer")

FACTS = {
    "stale_before": "2024-03-01",
    "files": [
        {"file_name": "Harbor Supply Co Logo Final.ai", "kind": "final artwork", "last_modified": "2024-02-11", "approval": "signed off", "license": "owned"},
        {"file_name": "Harbor Supply Co Banner v2.psd", "kind": "working draft", "last_modified": "2024-01-20", "approval": "awaiting sign-off", "license": "owned"},
        {"file_name": "Harbor Supply Co Banner v2 copy.psd", "kind": "duplicate copy", "last_modified": "2024-04-02", "approval": "awaiting sign-off", "license": "owned"},
        {"file_name": "Dock Photo 0412.jpg", "kind": "photo", "last_modified": "2024-04-12", "approval": "awaiting sign-off", "license": "license expired"},
        {"file_name": "Brochure Cover Final.pdf", "kind": "final artwork", "last_modified": "2024-05-01", "approval": "awaiting sign-off", "license": "licensed"},
        {"file_name": "Equal Day Draft.indd", "kind": "working draft", "last_modified": "2024-03-01", "approval": "signed off", "license": "licensed"},
        {"file_name": "team_portrait_07.tif", "kind": "photo", "last_modified": "2023-11-02", "approval": "signed off", "license": "owned"},
    ],
}

INPUT = "Policy: drafts before 2024-03-01 stale.\n" + "\n".join(
    "| %s | %s |" % (f["file_name"], f["kind"]) for f in FACTS["files"]
)


class TestS0745(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        acts = [(x["action"], x["folder"]) for x in e["files"]]
        self.assertEqual(acts, [
            ("archive", "finals"), ("archive", "source_files"), ("delete", "none"),
            ("hold_for_rights", "none"), ("keep_active", "none"), ("keep_active", "none"),
            ("archive", "photos")])
        self.assertEqual((e["archived_count"], e["deleted_count"], e["held_count"], e["kept_active_count"]), (3, 1, 1, 2))

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_float_whole_ok(self):
        d = json.loads(self.good)
        d["archived_count"] = float(d["archived_count"])
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        d = json.loads(self.good)
        del d["held_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_first_text_x(self):
        d = json.loads(self.good)
        d["files"][0]["file_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_type_change(self):
        d = json.loads(self.good)
        d["archived_count"] = str(d["archived_count"])
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["deleted_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_action(self):
        d = json.loads(self.good)
        d["files"][3]["action"] = "archive"
        d["files"][3]["folder"] = "photos"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change(self):
        d = json.loads(self.good)
        d["files"][1]["file_name"] = d["files"][1]["file_name"].replace("v2", "v3", 1)
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["kept_active_count"] += 1
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_reordered(self):
        d = json.loads(self.good)
        d["files"][0], d["files"][1] = d["files"][1], d["files"][0]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_missing_row(self):
        d = json.loads(self.good)
        d["files"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
