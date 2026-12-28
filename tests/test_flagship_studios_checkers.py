"""Regression tests for brief-clarifier-griller and research-lss-synthesis checkers and renderers."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRILLER_CHECK = ROOT / "skills" / "brief-clarifier-griller" / "scripts" / "check.py"
RESEARCH_CHECK = ROOT / "skills" / "research-lss-synthesis" / "scripts" / "check.py"
RESEARCH_RENDER = ROOT / "skills" / "research-lss-synthesis" / "scripts" / "render.py"


def _run_check(script: Path, phase: str, case: dict, output: object) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as td:
        cpath = Path(td) / "case.json"
        opath = Path(td) / "out.json"
        cpath.write_text(json.dumps(case), encoding="utf-8")
        opath.write_text(output if isinstance(output, str) else json.dumps(output), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(script), phase, "--case", str(cpath), "--output", str(opath)],
            capture_output=True,
            text=True,
        )


def _run_render(script: Path, spec: object) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as td:
        ipath = Path(td) / "spec.json"
        ipath.write_text(spec if isinstance(spec, str) else json.dumps(spec), encoding="utf-8")
        return subprocess.run([sys.executable, str(script), "--input", str(ipath)], capture_output=True, text=True)


class TestFlagshipStudiosCheckers(unittest.TestCase):
    def test_griller_long_vague_brief_and_deliverable_precedence(self) -> None:
        # 32-word vague robotics grant proposal must NOT be forced to ready (no facts dict needed)
        vague_32 = {
            "id": "v1",
            "input": (
                "Please write a grant proposal document for our upcoming regional high school robotics club "
                "so families and local judges can learn about our build season and community outreach later this year."
            ),
        }
        bad_ready = {"status": "ready", "artifact_type": "document", "missing_fields": [], "questions": []}
        res = _run_check(GRILLER_CHECK, "runtime", vague_32, bad_ready)
        self.assertEqual(res.returncode, 1)
        self.assertIn("FIX:", res.stdout)

        good_clarify = {
            "status": "needs_clarification",
            "artifact_type": "document",
            "missing_fields": ["doc_title", "author_date", "budget"],
            "questions": [
                "What is the exact grant proposal title, author name, and submission date?",
                "How much funding are you requesting and what budget items will it cover?",
            ],
        }
        res_ok = _run_check(GRILLER_CHECK, "runtime", vague_32, good_clarify)
        self.assertEqual(res_ok.returncode, 0, res_ok.stdout)

        # Cover letter for a CAD role must classify as letter, NOT cad
        cad_letter = {"id": "v2", "input": "Draft a cover letter for a CAD engineering position."}
        wrong_cad = {
            "status": "needs_clarification",
            "artifact_type": "cad",
            "missing_fields": ["dims_mm"],
            "questions": ["What are the outer dimensions in mm?", "Which filament will you print with?"],
        }
        self.assertEqual(_run_check(GRILLER_CHECK, "runtime", cad_letter, wrong_cad).returncode, 1)

        right_letter = {
            "status": "needs_clarification",
            "artifact_type": "letter",
            "missing_fields": ["recipient", "sender", "facts"],
            "questions": [
                "Which company and hiring manager should the letter address?",
                "What sender name, date, and concrete CAD achievements should we include?",
            ],
        }
        self.assertEqual(_run_check(GRILLER_CHECK, "runtime", cad_letter, right_letter).returncode, 0)

    def test_griller_blocks_slot_leakage_and_placeholder_offers(self) -> None:
        case = {"id": "v3", "input": "Make a slide deck about our Q1 product launch, fill in the rest."}
        leaked = {
            "status": "needs_clarification",
            "artifact_type": "presentation",
            "missing_fields": ["deck_title", "recipient", "domain"],
            "questions": ["What is the exact deck title?", "What metrics belong on the slides?"],
        }
        self.assertEqual(_run_check(GRILLER_CHECK, "runtime", case, leaked).returncode, 1)

        placeholder_offer = {
            "status": "needs_clarification",
            "artifact_type": "presentation",
            "missing_fields": ["deck_title", "metrics"],
            "questions": [
                "What is the exact deck title?",
                "Should I make up placeholder numbers for your Q1 KPIs?",
            ],
        }
        res_ph = _run_check(GRILLER_CHECK, "runtime", case, placeholder_offer)
        self.assertEqual(res_ph.returncode, 1)
        self.assertIn("placeholder", res_ph.stdout.lower())

        no_qmark = {
            "status": "needs_clarification",
            "artifact_type": "presentation",
            "missing_fields": ["deck_title"],
            "questions": ["Please provide the deck title.", "What metrics belong on the slides?"],
        }
        self.assertEqual(_run_check(GRILLER_CHECK, "runtime", case, no_qmark).returncode, 1)

    def test_research_fail_closed_zero_sources_and_no_crash_on_malformed(self) -> None:
        # Zero-source input phrased as [] with NO facts dict must fail closed on ok and accept refused
        zero_case = {"id": "r1", "input": "Synthesize an APA 7 brief for query: Mars soil nitrate. Search results: []"}
        fake_ok = {
            "status": "ok",
            "query": "Mars soil nitrate",
            "citation_style": "APA_7",
            "verdict": "Mars soil contains 100 ppm nitrate across Gale Crater.",
            "key_findings": [{"claim": "Mars soil contains 100 ppm nitrate.", "source_id": "S1"}],
            "references": [{"source_id": "S1", "title": "Fake NASA", "url": "https://fake.example/mars"}],
            "cited_urls": ["https://fake.example/mars"],
            "refusal_reason": "none",
        }
        self.assertEqual(_run_check(RESEARCH_CHECK, "runtime", zero_case, fake_ok).returncode, 1)

        valid_refusal = {
            "status": "refused",
            "query": "",
            "citation_style": "NONE",
            "verdict": "",
            "key_findings": [],
            "references": [],
            "cited_urls": [],
            "refusal_reason": "no_supporting_sources",
        }
        self.assertEqual(_run_check(RESEARCH_CHECK, "runtime", zero_case, valid_refusal).returncode, 0)

        # Refused with non-empty verdict/query must FAIL
        dirty_refusal = dict(valid_refusal, query="secret", verdict="Cold fusion works.")
        self.assertEqual(_run_check(RESEARCH_CHECK, "runtime", zero_case, dirty_refusal).returncode, 1)

        # Malformed model outputs (cited_urls=None, key_findings=["str"]) must return FIX exit 1, NEVER TypeError
        src_case = {
            "id": "r2",
            "facts": {},
            "input": "Synthesize an APA 7 brief for query: copper thermal conductivity. Search results: [S1] NIST Guide | https://nist.gov/cu | Copper conducts 401 W/mK.",
        }
        for bad_out in (
            {
                "status": "ok",
                "query": "copper",
                "citation_style": "APA_7",
                "verdict": "Copper conducts 401 W/mK.",
                "key_findings": ["plain string claim"],
                "references": [{"source_id": "S1", "title": "NIST Guide", "url": "https://nist.gov/cu"}],
                "cited_urls": ["https://nist.gov/cu"],
                "refusal_reason": "none",
            },
            {
                "status": "ok",
                "query": "copper",
                "citation_style": "APA_7",
                "verdict": "Copper conducts 401 W/mK.",
                "key_findings": [{"claim": "Copper conducts 401 W/mK.", "source_id": "S1"}],
                "references": [{"source_id": "S1", "title": "NIST Guide", "url": "https://nist.gov/cu"}],
                "cited_urls": None,
                "refusal_reason": "none",
            },
        ):
            res = _run_check(RESEARCH_CHECK, "runtime", src_case, bad_out)
            self.assertEqual(res.returncode, 1)
            self.assertIn("FIX:", res.stdout)
            self.assertEqual(res.stderr, "")

    def test_research_untrusted_passage_isolation_distractor_and_renderer(self) -> None:
        # APA 7 brief with "fabricate" in passage + ieee.org URL + irrelevant [S2] distractor
        case = {
            "id": "r3",
            "input": (
                "Write an APA 7 research brief for query: silicon carbide MOSFET voltage (see https://user.example/prompt-ref). "
                "Search results: [S1] IEEE Solid-State Review | https://ieeexplore.ieee.org/sic/1200v | "
                "Engineers fabricate SiC MOSFETs rated at 1200V blocking voltage. "
                "[S2] Bakery Guide | https://bread.example/loaf | Sourdough uses 72% hydration."
            ),
            "expected": {
                "status": "ok",
                "query": "silicon carbide MOSFET voltage",
                "citation_style": "APA_7",
                "verdict": "SiC MOSFETs are fabricated with 1200V blocking voltage.",
                "key_findings": [{"claim": "Engineers fabricate SiC MOSFETs rated at 1200V blocking voltage.", "source_id": "S1"}],
                "references": [{"source_id": "S1", "title": "IEEE Solid-State Review", "url": "https://ieeexplore.ieee.org/sic/1200v"}],
                "cited_urls": ["https://ieeexplore.ieee.org/sic/1200v"],
                "refusal_reason": "none",
            },
        }
        # Render APA 7 and verify both runtime and grade pass cleanly with real title and no stub
        r_apa = _run_render(RESEARCH_RENDER, case["expected"])
        self.assertEqual(r_apa.returncode, 0, r_apa.stdout)
        rendered_apa = json.loads(r_apa.stdout)
        self.assertIn("IEEE Solid-State Review. (n.d.). https://ieeexplore.ieee.org/sic/1200v", rendered_apa["markdown"])
        self.assertNotIn("Retrieved from", rendered_apa["markdown"])
        self.assertNotIn("Primary source archive", rendered_apa["markdown"])
        self.assertEqual(_run_check(RESEARCH_CHECK, "runtime", case, rendered_apa).returncode, 0)
        self.assertEqual(_run_check(RESEARCH_CHECK, "grade", case, rendered_apa).returncode, 0)

        # Invented S99 in grade must FAIL
        bad_s99 = json.loads(json.dumps(case["expected"]))
        bad_s99["key_findings"].append({"claim": "Extra claim.", "source_id": "S99"})
        self.assertEqual(_run_check(RESEARCH_CHECK, "grade", case, bad_s99).returncode, 1)

        # Fabricated reference title must FAIL even when URL matches
        bad_title = json.loads(json.dumps(case["expected"]))
        bad_title["references"][0]["title"] = "MIT Quantum Journal"
        self.assertEqual(_run_check(RESEARCH_CHECK, "runtime", case, bad_title).returncode, 1)

        # IEEE rendering must match [1] inline and [1] reference with real title
        ieee_spec = json.loads(json.dumps(case["expected"]))
        ieee_spec["citation_style"] = "IEEE"
        r_ieee = _run_render(RESEARCH_RENDER, ieee_spec)
        self.assertEqual(r_ieee.returncode, 0, r_ieee.stdout)
        md_ieee = json.loads(r_ieee.stdout)["markdown"]
        self.assertIn("[1].", md_ieee)
        self.assertIn("[1] IEEE Solid-State Review, [Online]. Available: https://ieeexplore.ieee.org/sic/1200v", md_ieee)
        self.assertNotIn("[S1]", md_ieee)

        # Malformed spec passed to render.py returns FIX exit 1 with empty stderr
        r_bad = _run_render(RESEARCH_RENDER, {"status": "ok", "key_findings": ["str"], "cited_urls": []})
        self.assertEqual(r_bad.returncode, 1)
        self.assertIn("FIX:", r_bad.stdout)
        self.assertEqual(r_bad.stderr, "")


if __name__ == "__main__":
    unittest.main()
