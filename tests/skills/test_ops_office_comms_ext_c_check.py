import tempfile
import os
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ops-office-comms-ext-c"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def run(cmd, input_text=None):
    return subprocess.run(cmd, input=input_text, text=True, capture_output=True)


def load_jsonl(path):
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.strip():
            lines.append(json.loads(raw))
    return lines


class OpsOfficeCommsExtCTest(unittest.TestCase):
    def test_dev_cases(self):
        for case in load_jsonl(DEV):
            extraction = self._extract_json(case)
            r = run([sys.executable, str(RENDER)], input_text=extraction)
            self.assertEqual(r.returncode, 0, msg=f"render failed {case['id']}: {r.stderr}")
            rendered = r.stdout.strip()
            self.assertEqual(json.loads(rendered), case["expected"], msg=case["id"])
            # runtime on extraction
            case_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_case.json"
            out_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_out.json"
            try:
                case_file.write_text(json.dumps(case), encoding="utf-8")
                out_file.write_text(extraction, encoding="utf-8")
                c = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(c.returncode, 0, msg=f"runtime failed {case['id']}: {c.stdout}{c.stderr}")
                self.assertIn("PASS", c.stdout)
                # grade on rendered output
                out_file.write_text(rendered, encoding="utf-8")
                g = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(g.returncode, 0, msg=f"grade failed {case['id']}: {g.stdout}{g.stderr}")
                self.assertIn("PASS", g.stdout)
            finally:
                if case_file.exists():
                    case_file.unlink()
                if out_file.exists():
                    out_file.unlink()

    def test_heldout_cases(self):
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl withheld")
        for case in load_jsonl(HELDOUT):
            extraction = self._extract_json(case)
            r = run([sys.executable, str(RENDER)], input_text=extraction)
            self.assertEqual(r.returncode, 0, msg=f"render failed {case['id']}: {r.stderr}")
            rendered = r.stdout.strip()
            self.assertEqual(json.loads(rendered), case["expected"], msg=case["id"])
            case_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_case_h.json"
            out_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_out_h.json"
            try:
                case_file.write_text(json.dumps(case), encoding="utf-8")
                out_file.write_text(extraction, encoding="utf-8")
                c = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(c.returncode, 0, msg=f"runtime failed {case['id']}: {c.stdout}{c.stderr}")
                out_file.write_text(rendered, encoding="utf-8")
                g = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(g.returncode, 0, msg=f"grade failed {case['id']}: {g.stdout}{g.stderr}")
            finally:
                if case_file.exists():
                    case_file.unlink()
                if out_file.exists():
                    out_file.unlink()

    def test_negative_bad_workflow(self):
        case = load_jsonl(DEV)[0]
        bad = json.dumps({"workflow": "ops-web-nope", "fields": {}}, separators=(",", ":"))
        self._assert_runtime_reject(case, bad)

    def test_negative_missing_key(self):
        case = load_jsonl(DEV)[0]
        obj = json.loads(self._extract_json(case))
        # remove one key
        first = next(iter(obj["fields"].keys()))
        del obj["fields"][first]
        self._assert_runtime_reject(case, json.dumps(obj, separators=(",", ":")))

    def test_negative_wrong_type(self):
        case = load_jsonl(DEV)[0]
        obj = json.loads(self._extract_json(case))
        # flip a string to int or vice versa
        k = next(iter(obj["fields"].keys()))
        v = obj["fields"][k]
        obj["fields"][k] = 999 if not isinstance(v, int) else "wrong"
        self._assert_runtime_reject(case, json.dumps(obj, separators=(",", ":")))

    def test_negative_tampered_expected(self):
        case = load_jsonl(DEV)[0]
        extraction = self._extract_json(case)
        r = run([sys.executable, str(RENDER)], input_text=extraction)
        self.assertEqual(r.returncode, 0)
        rendered = json.loads(r.stdout.strip())
        rendered["tampered"] = True
        tampered_case = dict(case)
        tampered_case["expected"] = rendered
        # but grade should compare to expected in case - so tamper case expected differently
        bad_case = dict(case)
        bad_expected = dict(case["expected"])
        bad_expected["status"] = "invalid" if bad_expected.get("status") != "invalid" else "valid"
        bad_case["expected"] = bad_expected
        case_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_case_bad.json"
        out_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_out_bad.json"
        try:
            case_file.write_text(json.dumps(bad_case), encoding="utf-8")
            out_file.write_text(r.stdout.strip(), encoding="utf-8")
            g = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(g.returncode, 0)
            self.assertIn("FIX:", g.stdout + g.stderr)
        finally:
            if case_file.exists():
                case_file.unlink()
            if out_file.exists():
                out_file.unlink()

    def test_negative_malformed_json(self):
        case = load_jsonl(DEV)[0]
        self._assert_runtime_reject(case, "{not json")

    def _extract_json(self, case):
        # Build extraction JSON from the case input bullets deterministically for tests
        title = None
        for line in case["input"].splitlines():
            for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
                if line.startswith(prefix):
                    title = line[len(prefix):].strip()
        mapping = {
            "Software BOM package list + OSV JSON advisories to affected version CSV": "ops-web-osv-cve-package-match",
            "Federal Register API/JSON rules feed to agency, FR cite & due-date CSV": "ops-web-federal-register-docket",
            "USPTO TSDR XML/JSON records to serial #, Nice classes & renewal CSV": "ops-web-uspto-trademark-status",
            "SEC Form 4 XML filings to insider P/S/A trade, price & share-post CSV": "ops-web-sec-form4-insider-csv",
            "FEC Schedule A/B contribution CSV to donor cap & subtotal tie-out": "ops-web-fec-campaign-filing-sum",
            "Procurement RFP notice texts to solicitation ID, NAICS & deadline CSV": "ops-web-public-bid-rfp-matrix",
            "Job listing JSON batch (hourly/monthly/annual) to annualized USD CSV": "ops-web-job-posting-salary-norm",
            "Cleaned property comp listings JSON to median $/sqft & distance CSV": "ops-web-real-estate-comp-table",
            "Flight search itinerary JSONL to total minutes, stops & $/hr rank CSV": "ops-web-flight-fare-calendar-csv",
            "Vendor API changelog texts to deprecation dates & sunset countdown CSV": "ops-web-changelog-vendor-diff",
            "Wikidata SPARQL query CSV to QID/PID syntax, dup-entity & null-label QA": "ops-web-wikidata-sparql-csv-qa",
            "Complex HTML <table> with colspan/rowspan to flat rectangular CSV": "ops-web-html-table-rowspan-norm",
            "Model eval JSON reports (MMLU/HumanEval/etc) to zero-drift score CSV": "ops-web-benchmark-leaderboard",
            "Cleaned CPU/GPU/NVMe spec sheets to normalized TDP W, GB & $/TB CSV": "ops-web-hardware-spec-sheet-csv",
            "Model provider pricing pages text to normalized $/1M token matrix CSV": "ops-web-llm-api-pricing-matrix",
            "Lighthouse JSON reports across URLs to LCP/INP/CLS budget scorecard CSV": "ops-web-lighthouse-cwv-budget",
            "Access-log crawler requests CSV + robots.txt to crawl-waste % report": "ops-web-robots-crawl-budget-map",
            "Weekly category chart snapshots JSON to rank delta & streak tracker CSV": "ops-web-feed-podcast-chart-diff",
            "Foundation grant JSON profiles + org profile to eligible deadline CSV": "ops-web-grant-database-eligibility",
            "NOAA/Open-Meteo daily CSV export to monthly Tmin/Tmax/precip & HDD/CDD": "ops-web-weather-climate-normals",
        }
        wf = mapping[title]
        fields = {}
        for line in case["input"].splitlines():
            if not line.startswith("- "):
                continue
            key, raw = line[2:].split(": ", 1)
            if raw == "(empty submission)":
                val = {}
            elif raw == "(no details provided)":
                val = None
            else:
                val = json.loads(raw)
            fields[key] = val
        return json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"), ensure_ascii=False)

    def _assert_runtime_reject(self, case, bad_output):
        case_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_case_neg.json"
        out_file = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}__tmp_out_neg.json"
        try:
            case_file.write_text(json.dumps(case), encoding="utf-8")
            out_file.write_text(bad_output, encoding="utf-8")
            c = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertNotEqual(c.returncode, 0)
            self.assertIn("FIX:", c.stdout + c.stderr)
        finally:
            if case_file.exists():
                case_file.unlink()
            if out_file.exists():
                out_file.unlink()


if __name__ == "__main__":
    unittest.main()
