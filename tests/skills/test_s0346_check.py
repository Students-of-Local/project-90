import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0346" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "site": "Harbor Supply Co",
    "ticket_id": "CHG-20417",
    "completed_date": "2026-03-14",
    "existing_doc_revision": 4,
    "devices": [
        {"hostname": "SW-ACC-03", "mgmt_ip": "10.20.1.13", "device_type": "switch", "change": "replaced"},
        {"hostname": "AP-WH-07", "mgmt_ip": "10.20.5.27", "device_type": "access_point", "change": "installed"},
        {"hostname": "FW-EDGE-01", "mgmt_ip": "10.20.0.1", "device_type": "firewall", "change": "verified"},
    ],
}
INPUT = (
    "CHANGE TICKET CHG-20417 - Site: Harbor Supply Co\n"
    "Completed: 2026-03-14   Doc on file: rev 4\n"
    "- SW-ACC-03 (L2 switch) 10.20.1.13 - swapped after port failure\n"
    "- AP-WH-07 (access point) 10.20.5.27 - new install in warehouse\n"
    "- FW-EDGE-01 (firewall) 10.20.0.1 - verified only\n"
)


def make_case(facts=FACTS, text=INPUT):
    return {"input": text, "expected": ans.answer(facts)}


class TestS0346(unittest.TestCase):
    def setUp(self):
        self.case = make_case()
        self.good = json.dumps(self.case["expected"])

    def test_expected_values(self):
        e = self.case["expected"]
        self.assertEqual(e["doc_mode"], "revision_update")
        self.assertEqual(e["new_revision"], 5)
        self.assertEqual(e["review_due_date"], "2026-09-14")
        self.assertEqual(e["entries"][1]["diagram_change"], True)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(self.case["input"], self.good), [])

    def test_new_document_clamped_date(self):
        facts = {
            "site": "Northgate Clinic", "ticket_id": "NET-881", "completed_date": "2025-11-30",
            "existing_doc_revision": 0,
            "devices": [{"hostname": "R-CORE-01", "mgmt_ip": "192.168.10.1", "device_type": "router", "change": "installed"}],
        }
        text = "Ticket NET-881 Site: Northgate Clinic Completed 2025-11-30 Doc on file: none\nR-CORE-01 router 192.168.10.1 new install"
        c = make_case(facts, text)
        self.assertEqual(c["expected"]["review_due_date"], "2026-02-28")
        self.assertEqual(c["expected"]["doc_mode"], "new_document")
        self.assertEqual(check.check_grade(c, json.dumps(c["expected"])), [])

    def test_no_update(self):
        facts = dict(FACTS)
        facts["devices"] = [FACTS["devices"][2]]
        c = make_case(facts, INPUT)
        self.assertEqual(c["expected"]["doc_mode"], "no_update_needed")
        self.assertEqual(c["expected"]["new_revision"], 4)

    def _bad(self, mutate):
        d = json.loads(self.good)
        mutate(d)
        return json.dumps(d)

    def test_bad_outputs_fail(self):
        cases = [
            "",
            self.good + " extra",
            "```json\n" + self.good + "\n```",
            self._bad(lambda d: d.pop("new_revision")),
            self._bad(lambda d: d.__setitem__("site", "x")),
            self._bad(lambda d: d.__setitem__("new_revision", "5")),
            self._bad(lambda d: d.__setitem__("new_revision", 6)),
            self._bad(lambda d: d.__setitem__("review_due_date", "2026-09-15")),
            self._bad(lambda d: d.__setitem__("doc_mode", "new_document")),
            self._bad(lambda d: d["entries"][0].__setitem__("doc_action", "add_entry")),
            self._bad(lambda d: d["entries"][1].__setitem__("diagram_change", "true")),
            self._bad(lambda d: d["entries"][1].__setitem__("diagram_change", False)),
            self._bad(lambda d: d["entries"][0].__setitem__("hostname", "SW-ACC-04")),
            self._bad(lambda d: d["entries"][0].__setitem__("section", "routing")),
            self._bad(lambda d: d["entries"].reverse()),
            self._bad(lambda d: d.__setitem__("added_count", 2)),
            self._bad(lambda d: d.__setitem__("extra", 1)),
        ]
        for bad in cases:
            self.assertTrue(check.check_grade(self.case, bad), bad[:80])


if __name__ == "__main__":
    unittest.main()
