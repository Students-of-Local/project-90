import tempfile
import os
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "prop-ins-edu-gov-ext-a"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HELD = SKILL / "evals" / "heldout.jsonl"


def run(cmd, inp=None):
    p = subprocess.run(cmd, input=inp, text=True, capture_output=True)
    return p


def load_cases(path):
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def extract_json_from_memo(case):
    # build raw extraction JSON from memo bullets (ground truth for runtime check)
    # parse bullets like the checker does
    fields = {}
    for ln in case["input"].splitlines():
        if ln.startswith("- "):
            body = ln[2:]
            key, value_text = body.split(": ", 1)
            fields[key.strip()] = json.loads(value_text)
    # title -> workflow
    title = None
    for ln in case["input"].splitlines():
        s = ln.strip()
        for pfx in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if s.startswith(pfx):
                title = s[len(pfx):].strip()
    mapping = {
        "Graded language-reader passage + CEFR lexicon CSV to A1-C2 level coverage": "gov-edu-cefr-ipa-passage-audit",
        "Sponsored-project journal cost-transfers CSV to >90-day & unallowable gate": "gov-edu-cost-transfer-90d-check",
        "University subaward ledger CSV to single-audit risk tier & FFATA >$30k report": "gov-edu-subrecipient-ffata-audit",
        "Active grant GL balance & encumbrances CSV to burn-rate & NCE carryforward": "gov-edu-grant-nce-burn-forecast",
        "Human-subjects study payment ledger CSV to $600 IRS 1099-NEC threshold rollup": "gov-edu-participant-comp-600-1099",
        "Graduate student milestone & funding-guarantee CSV to annual review status": "gov-edu-grad-annual-progress-chk",
        "Youth-program staff & volunteer roster CSV to FBI/criminal/reporter clearance": "gov-np-youth-clearance-reporter",
        "Monthly sustainer transaction CSV to active MRR, failed-card churn & cohort tie": "gov-np-recurring-donor-mrr-churn",
        "Restricted grant ledger + tagged expense CSV to ASC 958 net-asset release tie": "gov-np-restricted-net-asset-rel",
        "Honor/memorial donations CSV to family-notification dispatch & ack parity": "gov-np-tribute-memorial-card-log",
        "Church nursery/youth room volunteer shift CSV to Two-Adult Rule & clearance QA": "gov-np-two-adult-youth-rule-chk",
        "Choir/orchestra member SATB voice-part roster & sheet-music folder log to QA": "gov-np-choir-folder-part-roster",
        "Church/nonprofit 15-passenger van driver & vehicle inspection CSV to safety gate": "gov-np-church-van-driver-cdl-mvr",
        "Youth league registrations, fee-waiver proofs & jersey sizes CSV to order BOM": "gov-np-youth-rec-scholarship-kit",
        "Senior center congregate meal sign-in CSV + Title III-C grant rate to claim": "gov-np-title3c-senior-meal-bill",
        "Community tool/toy-library checkouts CSV to overdue fines & repair-hold QA": "gov-np-tool-library-loan-ledger",
        "Civic club/Rotary/association member dues CSV to renewal invoice & lapse roll": "gov-np-civic-club-dues-grace",
        "Civic/board ranked-choice ballot CSV to round-by-round IRV elimination tally": "gov-np-ranked-choice-irv-tally",
        "Volunteer trail-crew tool-checkout & milepost work-log CSV to RTP grant match": "gov-np-trail-crew-tool-grant-log",
        "Municipal/state lobbyist registration & quarterly spend CSV to threshold audit": "gov-pub-lobbyist-quarterly-audit",
    }
    return {"workflow": mapping[title], "fields": fields}


class TestPropInsEduGovExtA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = load_cases(DEV)
        cls.held = load_cases(HELD) if HELD.exists() else []

    def test_counts(self):
        self.assertEqual(len(self.dev), 40)
        if not HELD.exists():
            self.skipTest("evals/heldout.jsonl withheld from git")
        self.assertEqual(len(self.held), 40)

    def _grade_case(self, case):
        extraction = extract_json_from_memo(case)
        render_input = json.dumps(extraction, separators=(",", ":"), sort_keys=True)
        r = run([sys.executable, str(RENDER)], inp=render_input)
        self.assertEqual(r.returncode, 0, msg=f"render failed for {case['id']}: {r.stderr}")
        rendered = r.stdout.strip()
        # grade mode
        case_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_file.write_text(json.dumps(case), encoding="utf-8")
            out_file.write_text(rendered, encoding="utf-8")
            g = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(g.returncode, 0, msg=f"grade failed for {case['id']}: {g.stdout} {g.stderr}")
            self.assertIn("PASS", g.stdout)
            # runtime mode on raw extraction JSON
            out_file.write_text(json.dumps(extraction, separators=(",", ":"), sort_keys=True), encoding="utf-8")
            rt = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(rt.returncode, 0, msg=f"runtime failed for {case['id']}: {rt.stdout} {rt.stderr}")
            self.assertIn("PASS", rt.stdout)
        finally:
            if case_file.exists():
                case_file.unlink()
            if out_file.exists():
                out_file.unlink()

    def test_dev_cases(self):
        for case in self.dev:
            with self.subTest(case=case["id"]):
                self._grade_case(case)

    def test_heldout_cases(self):
        for case in self.held:
            with self.subTest(case=case["id"]):
                self._grade_case(case)

    def _write_temp(self, name, content):
        p = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_{name}"
        p.write_text(content, encoding="utf-8")
        return p

    def test_runtime_rejects_bad_workflow(self):
        case = self.dev[0]
        extraction = extract_json_from_memo(case)
        extraction["workflow"] = "gov-edu-cost-transfer-90d-check"
        case_file = self._write_temp(".tmp_case2.json", json.dumps(case))
        out_file = self._write_temp(".tmp_out2.json", json.dumps(extraction))
        try:
            p = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("FIX:", p.stdout)
        finally:
            case_file.unlink(missing_ok=True)
            out_file.unlink(missing_ok=True)

    def test_runtime_rejects_missing_key(self):
        case = self.dev[0]
        extraction = extract_json_from_memo(case)
        # remove a key
        del extraction["fields"]["passage_id"]
        case_file = self._write_temp(".tmp_case3.json", json.dumps(case))
        out_file = self._write_temp(".tmp_out3.json", json.dumps(extraction))
        try:
            p = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("FIX:", p.stdout)
        finally:
            case_file.unlink(missing_ok=True)
            out_file.unlink(missing_ok=True)

    def test_runtime_rejects_wrong_type(self):
        case = self.dev[0]
        extraction = extract_json_from_memo(case)
        extraction["fields"]["a1_hits"] = "18"  # should be int
        case_file = self._write_temp(".tmp_case4.json", json.dumps(case))
        out_file = self._write_temp(".tmp_out4.json", json.dumps(extraction))
        try:
            p = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("FIX:", p.stdout)
        finally:
            case_file.unlink(missing_ok=True)
            out_file.unlink(missing_ok=True)

    def test_grade_rejects_tampered_expected(self):
        case = json.loads(json.dumps(self.dev[0]))
        extraction = extract_json_from_memo(case)
        render_input = json.dumps(extraction, separators=(",", ":"), sort_keys=True)
        r = run([sys.executable, str(RENDER)], inp=render_input)
        rendered = json.loads(r.stdout.strip())
        rendered["dominant_level"] = "C2"  # tamper
        case_file = self._write_temp(".tmp_case5.json", json.dumps(case))
        out_file = self._write_temp(".tmp_out5.json", json.dumps(rendered, sort_keys=True))
        try:
            p = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(p.returncode, 0)
            self.assertTrue("FAIL" in p.stdout or "FIX" in p.stdout)
        finally:
            case_file.unlink(missing_ok=True)
            out_file.unlink(missing_ok=True)

    def test_runtime_rejects_malformed_json(self):
        case = self.dev[0]
        case_file = self._write_temp(".tmp_case6.json", json.dumps(case))
        out_file = self._write_temp(".tmp_out6.json", "{not json")
        try:
            p = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("FIX:", p.stdout)
        finally:
            case_file.unlink(missing_ok=True)
            out_file.unlink(missing_ok=True)

    def test_renderer_bad_shape_unknown_workflow(self):
        bad = json.dumps({"workflow": "nope", "fields": {}})
        r = run([sys.executable, str(RENDER)], inp=bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FIX:", r.stdout)

    def test_renderer_missing_fields(self):
        inp = json.dumps({"workflow": "gov-edu-cost-transfer-90d-check", "fields": {"transfer_id": "X"}}, sort_keys=True)
        r = run([sys.executable, str(RENDER)], inp=inp)
        self.assertEqual(r.returncode, 0)
        obj = json.loads(r.stdout.strip())
        self.assertEqual(obj["status"], "needs_more_data")
        self.assertIn("missing", obj)
        self.assertEqual(obj["missing"], sorted(obj["missing"]))


if __name__ == "__main__":
    unittest.main()
