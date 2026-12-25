"""Unit tests for Tier 1 unstructured memo extraction skill academic-bibliography-manage."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "academic-bibliography-manage"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _load("r_academic_bibliography_manage", SKILL_DIR / "scripts" / "render.py")
C = _load("c_academic_bibliography_manage", SKILL_DIR / "scripts" / "check.py")


def _run_wf(wf: str, fields: object) -> dict:
    return json.loads(R.render(json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"))))


class TestAcademicBibliographyManage(unittest.TestCase):
    def test_all_dev_and_heldout_memos_parse_render_grade_and_crlf(self) -> None:
        for split in ("dev", "heldout"):
            rows = [
                json.loads(ln)
                for ln in (SKILL_DIR / "evals" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            self.assertGreaterEqual(len(rows), 32, msg=split)
            for row in rows:
                self.assertNotIn(row["task_id"], row["input"], msg=f"slug leaked in {split}/{row['id']}")
                tid, payload = C._parse_messy_memo(row["input"])
                self.assertEqual(tid, row["task_id"], msg=f"{split}/{row['id']}")
                crlf = row["input"].replace("\n", "\r\n")
                self.assertEqual(C._parse_messy_memo(crlf), (tid, payload), msg=f"CRLF {split}/{row['id']}")
                env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(row["input"], out), [], msg=f"rt {split}/{row['id']}")
                self.assertEqual(C.check_grade(row, out), [], msg=f"gr {split}/{row['id']}")

    def test_negative_mutations_fail_check(self) -> None:
        rows = [
            json.loads(ln)
            for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        sample = next(r for r in rows if r["expected"]["status"] == "valid")
        bad = dict(sample["expected"])
        bad["status"] = "invalid"
        self.assertTrue(C.check_runtime(sample["input"], json.dumps(bad)))
        self.assertTrue(C.check_grade(sample, json.dumps(bad)))
        self.assertTrue(C.check_runtime(sample["input"], "not json"))
        self.assertTrue(C.check_runtime(sample["input"], json.dumps({"workflow": "bad-slug", "fields": {}})))
        self.assertTrue(C.check_runtime(sample["input"], json.dumps({"task_id": "acad-bib-citekey-generate", "status": "valid"})))

    def test_hardening_bad_shapes_and_null_equals_empty(self) -> None:
        task_to_title = {v: k for k, v in C.TITLE_TO_TASK.items()}
        for tid, title in task_to_title.items():
            out_null = _run_wf(tid, None)
            out_empty = _run_wf(tid, {})
            self.assertEqual(out_null["status"], "needs_more_data", msg=tid)
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)
            for body, bad_payload in (
                ("(no details provided)", None),
                ("(empty submission)", {}),
                ("Raw payload note: []", []),
                ('Raw payload note: "str"', "str"),
                ("- __unexpected__: 1", {"__unexpected__": 1}),
            ):
                memo = f"Subject: {title}\nPlease review:\n{body}"
                env = json.dumps({"workflow": tid, "fields": bad_payload}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(memo, out), [], msg=(tid, body))

    def test_identifier_check_digits_and_conversions(self) -> None:
        # ISBN-10 with X check digit -> ISBN-13
        r10 = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "isbn-10", "identifier": "0-8044-2957-X"})
        self.assertTrue(r10["valid"])
        self.assertTrue(r10["check_digit_ok"])
        self.assertEqual(r10["normalized"], "080442957X")
        self.assertEqual(r10["converted"], "9780804429573")

        # Round-trip ISBN-13 (978) -> ISBN-10
        r13 = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "isbn-13", "identifier": "978-0-8044-2957-3"})
        self.assertTrue(r13["valid"])
        self.assertEqual(r13["converted"], "080442957X")

        # ISBN-13 with 979 prefix has no ISBN-10 equivalent -> converted is None
        r979 = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "isbn-13", "identifier": "979-10-325-0001-9"})
        self.assertTrue(r979["valid"])
        self.assertIsNone(r979["converted"])

        # Bad ISBN-10 check digit
        r10_bad = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "isbn-10", "identifier": "0-8044-2957-9"})
        self.assertFalse(r10_bad["valid"])
        self.assertFalse(r10_bad["check_digit_ok"])
        self.assertIsNone(r10_bad["normalized"])

        # ISSN valid (with X) & invalid
        issn_ok = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "issn", "identifier": "2434-561X"})
        self.assertTrue(issn_ok["valid"])
        self.assertEqual(issn_ok["normalized"], "2434-561X")
        issn_bad = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "issn", "identifier": "2434-5619"})
        self.assertFalse(issn_bad["valid"])

        # ORCID ISO 7064 Mod 11-2 valid (with X and digit) & invalid
        orc_x = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "orcid", "identifier": "0000-0002-1694-233X"})
        self.assertTrue(orc_x["valid"])
        self.assertEqual(orc_x["normalized"], "https://orcid.org/0000-0002-1694-233X")
        orc_bad = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "orcid", "identifier": "0000-0002-1694-2331"})
        self.assertFalse(orc_bad["valid"])

        # DOI & arXiv
        doi_ok = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "auto", "identifier": "doi:10.1038/Nature12373"})
        self.assertEqual(doi_ok["id_type"], "doi")
        self.assertEqual(doi_ok["normalized"], "https://doi.org/10.1038/nature12373")
        self.assertIsNone(doi_ok["check_digit_ok"])
        ax_bad = _run_wf("acad-bib-doi-isbn-validate", {"id_type": "arxiv", "identifier": "2413.00001"})
        self.assertFalse(ax_bad["valid"])

    def test_apa6_vs_apa7_intext_bijection(self) -> None:
        bib = "Alpha, A. & Beta, B. & Gamma, C. & Delta, D. | 2022"
        # First mention with et al.: valid in APA 7, violation in APA 6
        c_et = "Alpha et al., 2022"
        r7 = _run_wf("acad-bib-intext-audit", {"style": "apa-7", "intext_citations": c_et, "bibliography": bib})
        r6 = _run_wf("acad-bib-intext-audit", {"style": "apa-6", "intext_citations": c_et, "bibliography": bib})
        self.assertTrue(r7["clean_bijection"])
        self.assertFalse(r6["clean_bijection"])
        self.assertEqual(r6["etal_edition_violations"], ["Alpha et al., 2022: unexpected et al."])

        # First mention full + second mention et al.: valid in APA 6, violation in APA 7
        c_seq = "Alpha, Beta, Gamma, & Delta, 2022 ; Alpha et al., 2022"
        r6_ok = _run_wf("acad-bib-intext-audit", {"style": "apa-6", "intext_citations": c_seq, "bibliography": bib})
        r7_bad = _run_wf("acad-bib-intext-audit", {"style": "apa-7", "intext_citations": c_seq, "bibliography": bib})
        self.assertTrue(r6_ok["clean_bijection"])
        self.assertFalse(r7_bad["clean_bijection"])
        self.assertEqual(r7_bad["etal_edition_violations"], ["Alpha, Beta, Gamma, & Delta, 2022: expected et al."])

    def test_bibtex_ris_roundtrip_and_lint(self) -> None:
        ris_in = "TY  - JOUR | AU  - Vega, Sofia | AU  - Park, Jin | PY  - 2024 | TI  - Adaptive Graph Kernels | JO  - Machine Learning Letters | VL  - 9 | IS  - 2 | SP  - 101 | EP  - 118 | DO  - 10.1234/agk24 | ER  -"
        r_ris = _run_wf("acad-bib-ris-convert", {"ris_text": ris_in, "style": "apa-7"})
        self.assertEqual(r_ris["status"], "valid")
        self.assertEqual(r_ris["citekey"], "vega2024adaptive")
        # Feed generated BibTeX back into bibtex lint & convert
        r_bib = _run_wf("acad-bib-bibtex-lint-convert", {"bibtex": r_ris["bibtex"], "style": "apa-7"})
        self.assertTrue(r_bib["lint_pass"])
        self.assertEqual(r_bib["lint_findings"], [])
        self.assertEqual(r_bib["formatted_citation"], r_ris["formatted_citation"])
        self.assertEqual(r_bib["csl_entry"]["page"], "101-118")
        self.assertIn("SP  - 101", r_bib["ris_record"])
        self.assertIn("EP  - 118", r_bib["ris_record"])

    def test_sorting_disambiguation_3em_dash_and_citekey_collisions(self) -> None:
        r_fmt = _run_wf("acad-bib-format-list", {
            "style": "chicago",
            "use_3em_dash": True,
            "entries": "Reed, Maya | 2023 | Zebra Patterns | Oak Press ; Reed, Maya | 2023 | The Acorn Ledger | Oak Press",
        })
        self.assertEqual(r_fmt["resolved_edition"], "chicago-18-nb")
        self.assertTrue(r_fmt["used_3em_dash"])
        self.assertEqual(r_fmt["disambiguated_years"], ["2023a", "2023b"])
        self.assertTrue(r_fmt["entries"][0].startswith("Reed, Maya. The Acorn Ledger."))
        self.assertTrue(r_fmt["entries"][1].startswith("---. Zebra Patterns."))

        # Citekey overflow (>26 collisions) returns too_many_collisions
        taken = " ; ".join(["reed2023zebra"] + [f"reed2023zebra{c}" for c in "abcdefghijklmnopqrstuvwxyz"])
        r_ov = _run_wf("acad-bib-citekey-generate", {
            "entries": "Reed, Maya | 2023 | Zebra Patterns",
            "existing_keys": taken,
        })
        self.assertEqual(r_ov["status"], "invalid")
        self.assertEqual(r_ov["error"], "too_many_collisions")

    def test_manifest_honesty_probes_and_cli_entrypoints(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        for probe_obj in mf["verification"]["honesty_probes"]:
            tid, payload = C._parse_messy_memo(probe_obj["input"])
            self.assertIsNotNone(tid)
            out = R.render(json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        case = rows[0]
        tid, payload = C._parse_messy_memo(case["input"])
        env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ef, cf, of = tdp / "env.json", tdp / "case.json", tdp / "out.json"
            ef.write_text(env, encoding="utf-8")
            cf.write_text(json.dumps(case), encoding="utf-8")
            pr = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(ef)], capture_output=True, text=True, check=True)
            of.write_text(pr.stdout, encoding="utf-8")
            for mode in ("runtime", "grade"):
                pc = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(cf), "--output", str(of)], capture_output=True, text=True, check=True)
                self.assertEqual(pc.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
