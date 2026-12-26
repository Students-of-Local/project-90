import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ops-office-comms-ext-b"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HOLD = SKILL / "evals" / "heldout.jsonl"


def _load(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _render(extraction: dict) -> str:
    p = subprocess.run(
        [sys.executable, str(RENDER)],
        input=json.dumps(extraction, separators=(",", ":")),
        text=True,
        capture_output=True,
        check=False,
    )
    if p.returncode != 0:
        raise AssertionError(p.stderr or p.stdout)
    return p.stdout.strip()


def _check(mode: str, case: dict, output_text: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as td:
        case_path = Path(td) / "case.json"
        out_path = Path(td) / "out.txt"
        case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(CHECK), "--mode", mode, "--case", str(case_path), "--output", str(out_path)],
            text=True,
            capture_output=True,
            check=False,
        )


def _extract_from_input(text: str) -> dict:
    # build the raw extraction JSON the model would produce
    title = ""
    for line in text.splitlines():
        for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if line.startswith(prefix):
                title = line[len(prefix):].strip()
                break
        if title:
            break
    mapping = {
        "5v5 shot-attempt CSV (SOG/missed/blocked) to Corsi %, Fenwick % & PDO": "ops-fit-hockey-corsi-fenwick",
        "Swiss chess round pairings & score CSV to rematch & color-streak audit": "ops-fit-chess-swiss-pairing-qa",
        "Ski GPS track CSV (elevation, mph, state) to net vertical ft & run log": "ops-fit-ski-vert-run-summary",
        "Tide high/low CSV + current knots + route nm to slack-window launch .ics": "ops-fit-paddle-kayak-tide-plan",
        "Daily morning HRV rMSSD & RHR CSV to 30d rolling baseline z-score flags": "ops-fit-sleep-hrv-recovery-z",
        "Athlete mass kg + daily meal log CSV to g/kg protein & bolus distribution": "ops-fit-protein-per-kg-audit",
        "Endurance gel/drink mix inventory CSV to hourly carb, sodium & ratio QA": "ops-fit-hydration-electrolyte-cap",
        "Weekend league games CSV + referee cert/conflict list to clean schedule": "ops-fit-referee-assign-conflict",
        "Swim meet event final places CSV + point table to team score standings": "ops-fit-swim-meet-hytek-score",
        "Runner qualifying times CSV + corral caps to pace-sorted wave plan": "ops-fit-marathon-wave-corral",
        "Run telemetry CSV (speed m/s, cadence spm, GCT ms) to stride length CSV": "ops-fit-running-cadence-stride",
        "Group river paddle roster + boat weights + PFD sizes to float-plan CSV": "ops-fit-kayak-pfds-trip-safety",
        "Course elevation profile km + target marathon clock to GAP wristband CSV": "ops-fit-marathon-pacing-band",
        "OPML subscription export + HTTP probe CSV to dead feed & duplicate QA": "ops-web-rss-opml-dead-feed-audit",
        "arXiv OAI-PMH XML records to validated ID, category & author CSV": "ops-web-arxiv-metadata-oai-pmh",
        "PubMed XML article dump to PMID, DOI, MeSH descriptor ID & date CSV": "ops-web-pubmed-pmid-mesh-extract",
        "ClinicalTrials.gov study JSON export to NCT-ID, phase & enrollment CSV": "ops-web-clinicaltrials-status-csv",
        "Wayback Machine CDX CSV + target date to closest HTTP-200 snapshot URL": "ops-web-wayback-cdx-snapshot-pick",
        "Site crawler HTTP redirect trace CSV to multi-hop, loop & 4xx report": "ops-web-http-redirect-chain-csv",
        "SERP top-10 JSONL snapshots across keywords to domain share & rank CSV": "ops-web-serp-competitor-domain",
    }
    wf = mapping[title]
    fields = {}
    saw_empty = False
    for line in text.splitlines():
        if line.strip() == "(empty submission)":
            saw_empty = True
            continue
        if not line.startswith("- "):
            continue
        key, raw = line[2:].split(": ", 1)
        raw = raw.strip()
        if raw == "(no details provided)":
            fields[key] = None
        else:
            fields[key] = json.loads(raw)
    if saw_empty and not fields:
        return {"workflow": wf, "fields": {}}
    return {"workflow": wf, "fields": fields}


class OpsOfficeCommsExtBCheckTests(unittest.TestCase):
    def test_dev_cases_render_and_grade(self):
        for case in _load(DEV):
            extraction = _extract_from_input(case["input"])
            rendered = _render(extraction)
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])
            # runtime on raw extraction
            r = _check("runtime", case, json.dumps(extraction, separators=(",", ":")))
            self.assertEqual(r.returncode, 0, case["id"] + "\n" + r.stdout + r.stderr)
            # grade on raw extraction (checker computes expected)
            g = _check("grade", case, json.dumps(extraction, separators=(",", ":")))
            self.assertEqual(g.returncode, 0, case["id"] + "\n" + g.stdout + g.stderr)
            # grade on rendered output
            g2 = _check("grade", case, rendered)
            self.assertEqual(g2.returncode, 0, case["id"] + "\n" + g2.stdout + g2.stderr)

    def test_heldout_cases_render_and_grade(self):
        if not HOLD.is_file():
            self.skipTest("heldout.jsonl withheld")
        for case in _load(HOLD):
            extraction = _extract_from_input(case["input"])
            rendered = _render(extraction)
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])
            r = _check("runtime", case, json.dumps(extraction, separators=(",", ":")))
            self.assertEqual(r.returncode, 0, case["id"] + "\n" + r.stdout + r.stderr)
            g = _check("grade", case, rendered)
            self.assertEqual(g.returncode, 0, case["id"] + "\n" + g.stdout + g.stderr)

    def test_runtime_rejects_bad_workflow(self):
        case = _load(DEV)[0]
        bad = {"workflow": "ops-fit-hockey-corsi-fenwick-wrong", "fields": {}}
        r = _check("runtime", case, json.dumps(bad))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FIX:", r.stdout + r.stderr)

    def test_runtime_rejects_missing_key(self):
        case = _load(DEV)[0]
        extraction = _extract_from_input(case["input"])
        del extraction["fields"]["sog_for"]
        r = _check("runtime", case, json.dumps(extraction, separators=(",", ":")))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FIX:", r.stdout)

    def test_runtime_rejects_wrong_type(self):
        case = _load(DEV)[0]
        extraction = _extract_from_input(case["input"])
        extraction["fields"]["sog_for"] = "30"  # should be int
        r = _check("runtime", case, json.dumps(extraction, separators=(",", ":")))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FIX:", r.stdout)

    def test_grade_rejects_tampered_expected(self):
        case = dict(_load(DEV)[0])
        extraction = _extract_from_input(case["input"])
        case["expected"] = dict(case["expected"])
        case["expected"]["corsi_pct_bp"] = 9999
        r = _check("grade", case, json.dumps(extraction, separators=(",", ":")))
        self.assertNotEqual(r.returncode, 0)

    def test_runtime_rejects_malformed_json(self):
        case = _load(DEV)[0]
        r = _check("runtime", case, "{not json")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FIX:", r.stdout)


if __name__ == "__main__":
    unittest.main()
