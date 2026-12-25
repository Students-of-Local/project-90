import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "leg-compliance-ext-a"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HELD = SKILL / "evals" / "heldout.jsonl"


def run(cmd, inp=None):
    p = subprocess.run(cmd, input=inp, text=True, capture_output=True)
    return p.returncode, p.stdout, p.stderr


def load_jsonl(path):
    rows = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


class TestLegComplianceExtA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmpdir.name)
        cls.dev = load_jsonl(DEV)
        cls.held = load_jsonl(HELD) if HELD.exists() else []

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_eval_counts(self):
        self.assertEqual(len(self.dev), 40)
        dev_ids = {r["id"] for r in self.dev}
        self.assertEqual(len(dev_ids), 40)
        if not HELD.exists():
            self.skipTest("evals/heldout.jsonl withheld from git")
        self.assertEqual(len(self.held), 40)
        held_ids = {r["id"] for r in self.held}
        self.assertEqual(len(held_ids), 40)
        self.assertTrue(dev_ids.isdisjoint(held_ids))
        dev_inputs = {r["input"] for r in self.dev}
        held_inputs = {r["input"] for r in self.held}
        self.assertTrue(dev_inputs.isdisjoint(held_inputs))

    def _grade_case(self, case):
        # Build extraction JSON as the model would
        # We can derive extraction from the case input bullets by using the expected's task_id.
        # But easier: feed the expected rendered output as "output"? No - runtime validates extraction shape.
        # Instead test by constructing the correct extraction from the input.
        extraction = self._extract_from_input(case["input"])
        out_text = json.dumps(extraction, separators=(",", ":"), ensure_ascii=False)
        # runtime check
        case_file = self.tmp / f"case_{case['id']}.json"
        out_file = self.tmp / f"out_{case['id']}.json"
        case_file.write_text(json.dumps(case), encoding="utf-8")
        out_file.write_text(out_text, encoding="utf-8")
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
        self.assertEqual(rc, 0, f"runtime failed for {case['id']}: {so} {se}")
        self.assertIn("PASS", so)
        # grade check
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
        self.assertEqual(rc, 0, f"grade failed for {case['id']}: {so} {se}")
        self.assertIn("PASS", so)
        # also verify render.py produces expected
        rc, so, se = run([sys.executable, str(RENDER)], inp=json.dumps(extraction))
        self.assertEqual(rc, 0, f"render failed for {case['id']}: {so} {se}")
        rendered = json.loads(so.strip())
        self.assertEqual(rendered, case["expected"])

    def _extract_from_input(self, text):
        # parse title to workflow and bullets to fields
        title_to_wf = {
            "Vendor DPA transfer list + DPF registry CSV to active-cert & fallback audit": "leg-dpf-active-cert-verify",
            "NYDFS 23 NYCRR 500 control evidence CSV to April-15 annual filing audit": "leg-nydfs-500-annual-cert",
            "Consumer loan Closing Disclosure CSV to Reg Z APR 1/8% tolerance check": "leg-tila-regz-apr-tolerance",
            "Custodian hold notice log CSV to overdue ack & 90d reminder escalation": "leg-litigation-hold-ack-ledger",
            "Deposition transcript + witness errata sheet CSV to 30-day & delta JSON": "leg-depo-errata-apply-diff",
            "Multi-witness deposition exhibit logs CSV to unified Bates master index": "leg-depo-exhibit-bates-xwalk",
            "Matter UTBMS L100-L500 budget CSV + WIP/billed CSV to accrual variance": "leg-matter-phase-budget-var",
            "Municipal tax-lien certificate CSV to per-diem interest & redemption": "leg-tax-lien-redemption-calc",
            "Parcel GIS buffer CSV (300ft) vs variance mailing list to abutter gap": "leg-zoning-abutter-notice-qa",
            "Public property surplus disposition CSV to reserve, bid & title transfer": "leg-gov-surplus-auction-audit",
            "Planned site layoff roster CSV to federal WARN 60d & state mini-WARN": "leg-warn-act-60d-headcount",
            "Forensic collection chain-of-custody CSV + E01 logs to SHA-256 parity": "leg-ediscovery-custody-hash-qa",
            "Employee equity trade requests CSV + MNPI blackout calendar to clear QA": "leg-insider-window-preclear-qa",
            "Litigation VDR audit log CSV to unauthorized download & AEO-tier check": "leg-litigation-vdr-access-audit",
            "Incident forensic timeline CSV + artifact store to evidence hash-chain QA": "leg-forensic-timeline-hash-link",
            "Trademark search hits CSV + target mark to DuPont confusion triage": "leg-trademark-dupont-triage",
            "Carta/Shareworks stock certificate ledger CSV to Rule 144 legend audit": "leg-stock-ledger-rule144-qa",
            "Pre-split stockholder CSV + split ratio + FMV to post-split & cash-in-lieu": "leg-stock-split-fractional-cash",
            "USPTO Patent Center bibliographic XML vs internal IPMS docket CSV": "leg-patent-center-xml-reconcile",
            "Registered US trademark reg dates CSV to Section 8, 9 & 15 filing .ics": "leg-uspto-tm-sec8-9-15-calc",
        }
        lines = text.splitlines()
        wf = None
        for line in lines:
            for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
                if line.startswith(prefix):
                    title = line[len(prefix):].strip()
                    wf = title_to_wf[title]
                    break
        fields = {}
        for line in lines:
            if line.startswith("- "):
                body = line[2:]
                key, raw = body.split(": ", 1)
                fields[key] = json.loads(raw)
        return {"workflow": wf, "fields": fields}

    def test_dev_cases(self):
        for case in self.dev:
            with self.subTest(case=case["id"]):
                self._grade_case(case)

    def test_heldout_cases(self):
        for case in self.held:
            with self.subTest(case=case["id"]):
                self._grade_case(case)

    def _write_case(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj), encoding="utf-8")
        return p

    def _write_out(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_reject_bad_workflow(self):
        case = self.dev[0]
        bad = {"workflow": "leg-wrong-slug", "fields": self._extract_from_input(case["input"])["fields"]}
        case_file = self._write_case("badwf_case.json", case)
        out_file = self._write_out("badwf_out.json", json.dumps(bad))
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", so)

    def test_reject_missing_key(self):
        case = self.dev[0]
        good = self._extract_from_input(case["input"])
        # remove one key
        k = list(good["fields"].keys())[0]
        del good["fields"][k]
        case_file = self._write_case("miss_case.json", case)
        out_file = self._write_out("miss_out.json", json.dumps(good))
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", so)

    def test_reject_wrong_type(self):
        case = self.dev[0]
        good = self._extract_from_input(case["input"])
        # change a numeric field to string
        for k, v in good["fields"].items():
            if isinstance(v, int):
                good["fields"][k] = str(v)
                break
        case_file = self._write_case("type_case.json", case)
        out_file = self._write_out("type_out.json", json.dumps(good))
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", so)

    def test_reject_tampered_expected(self):
        case = json.loads(json.dumps(self.dev[0]))
        case["expected"]["status"] = "invalid"  # tamper
        good = self._extract_from_input(self.dev[0]["input"])
        case_file = self._write_case("tamper_case.json", case)
        out_file = self._write_out("tamper_out.json", json.dumps(good))
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", so)

    def test_reject_malformed_json(self):
        case = self.dev[0]
        case_file = self._write_case("mal_case.json", case)
        out_file = self._write_out("mal_out.json", "{not json")
        rc, so, se = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", so)


if __name__ == "__main__":
    unittest.main()
