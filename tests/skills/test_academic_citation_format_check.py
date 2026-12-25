"""Comprehensive unit tests for flagship Tier 1 skill academic-citation-format."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "academic-citation-format"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _load("r_academic_citation_format", SKILL_DIR / "scripts" / "render.py")
C = _load("c_academic_citation_format", SKILL_DIR / "scripts" / "check.py")


class TestAcademicCitationFormat(unittest.TestCase):
    def _run_wf(self, wf: str, fields: dict) -> dict:
        out_s = R.render(json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":")))
        return json.loads(out_s)

    def test_all_dev_and_heldout_memos_parse_render_and_grade(self) -> None:
        for split in ("dev", "heldout"):
            rows = [
                json.loads(ln)
                for ln in (SKILL_DIR / "evals" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            self.assertGreaterEqual(len(rows), 40)
            for row in rows:
                self.assertNotIn(row["task_id"], row["input"], msg=f"slug leaked in {row['id']}")
                tid, payload = C._parse_messy_memo(row["input"])
                crlf = row["input"].replace("\n", "\r\n")
                self.assertEqual(C._parse_messy_memo(crlf), (tid, payload), msg=row["id"])
                self.assertEqual(tid, row["task_id"], msg=row["id"])
                out = R.render(json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":")))
                self.assertEqual(C.check_runtime(row["input"], out), [], msg=row["id"])
                self.assertEqual(C.check_grade(row, out), [], msg=row["id"])

    def test_apa6_vs_apa7_edition_rules(self) -> None:
        # 3 authors on 1st mention: APA 7 uses et al., APA 6 lists all 3
        a3 = "Alpha, Ann; Beta, Ben; Gamma, Gil"
        r7 = self._run_wf("acad-cite-journal", {
            "style": "apa-7", "authors": a3, "year": 2023,
            "title": "quantum optics: a review", "journal": "physical review",
            "volume": 12, "issue": 1, "pages": "1-20", "doi": "10.1103/pr.2023.1",
        })
        r6 = self._run_wf("acad-cite-journal", {
            "style": "apa-6", "authors": a3, "year": 2023,
            "title": "quantum optics: a review", "journal": "physical review",
            "volume": 12, "issue": 1, "pages": "1-20", "doi": "10.1103/pr.2023.1",
        })
        self.assertEqual(r7["in_text_parenthetical"], "(Alpha et al., 2023)")
        self.assertEqual(r6["in_text_parenthetical"], "(Alpha, Beta, & Gamma, 2023)")
        self.assertEqual(r6["in_text_narrative"], "Alpha, Beta, and Gamma (2023)")
        self.assertIn("https://doi.org/10.1103/pr.2023.1", r7["reference"])
        self.assertIn("doi:10.1103/pr.2023.1", r6["reference"])

        # 21 authors in APA 7 keeps 19 + ... + 21st; 8 authors in APA 6 keeps 6 + ... + 8th
        a21 = "; ".join(f"Author{i}, First{i}" for i in range(1, 22))
        b7 = self._run_wf("acad-cite-book", {
            "style": "apa-7", "authors": a21, "year": 2024,
            "title": "big collaboration", "publisher": "Science Press", "city": "Boston",
        })
        self.assertFalse(b7["city_included"])
        self.assertIn("Author19, F., ... Author21, F.", b7["reference"])
        self.assertNotIn("Boston", b7["reference"])

        a8 = "; ".join(f"Author{i}, First{i}" for i in range(1, 9))
        b6 = self._run_wf("acad-cite-book", {
            "style": "apa-6", "authors": a8, "year": 2018,
            "title": "medium collaboration", "publisher": "Science Press", "city": "Boston",
        })
        self.assertTrue(b6["city_included"])
        self.assertIn("Author6, F., ... Author8, F.", b6["reference"])
        self.assertIn("Boston: Science Press", b6["reference"])

    def test_chicago_18_vs_17_publisher_city_and_short_note(self) -> None:
        # 1900+ book: Chicago 18 drops city; Chicago 17 keeps city; <1900 book: Chicago 18 keeps city!
        c18_mod = self._run_wf("acad-cite-book", {
            "style": "chicago-18-nb", "authors": "Adams, Grace", "year": 2024,
            "title": "history of bridges: iron and stone", "publisher": "Oxford University Press",
            "city": "Oxford", "page_cited": "42",
        })
        c17_mod = self._run_wf("acad-cite-book", {
            "style": "chicago-17-nb", "authors": "Adams, Grace", "year": 2024,
            "title": "history of bridges: iron and stone", "publisher": "Oxford University Press",
            "city": "Oxford", "page_cited": "42",
        })
        c18_old = self._run_wf("acad-cite-book", {
            "style": "chicago-18-nb", "authors": "Adams, Grace", "year": 1885,
            "title": "history of bridges", "publisher": "John Murray", "city": "London",
        })
        self.assertFalse(c18_mod["city_included"])
        self.assertNotIn("Oxford: Oxford", c18_mod["reference"])
        self.assertTrue(c17_mod["city_included"])
        self.assertIn("Oxford: Oxford University Press", c17_mod["reference"])
        self.assertTrue(c18_old["city_included"])
        self.assertIn("London: John Murray", c18_old["reference"])
        self.assertEqual(c18_mod["short_note"], "Adams, *History of Bridges*, 42.")

    def test_mla_9_vs_8_and_numbered_ranges(self) -> None:
        m9 = self._run_wf("acad-cite-journal", {
            "style": "mla-9", "authors": "Cole, Ava", "year": 2022,
            "title": "lyric form in autumn", "journal": "poetics",
            "volume": 5, "issue": 1, "pages": "10-22", "doi": "10.1000/poet.1", "page_cited": "14",
        })
        m8 = self._run_wf("acad-cite-journal", {
            "style": "mla-8", "authors": "Cole, Ava", "year": 2022,
            "title": "lyric form in autumn", "journal": "poetics",
            "volume": 5, "issue": 1, "pages": "10-22", "doi": "10.1000/poet.1", "page_cited": "14",
        })
        self.assertIn("https://doi.org/10.1000/poet.1", m9["reference"])
        self.assertIn(", doi.org/10.1000/poet.1", m8["reference"])
        self.assertEqual(m9["in_text_parenthetical"], "(Cole 14)")

        rng = self._run_wf("acad-cite-intext", {
            "style": "ieee-2023",
            "entries": "A, X~2020~-~first~1|B, Y~2021~-~first~2|C, Z~2022~-~first~3|D, W~2023~-~first~5",
        })
        self.assertEqual(rng["parenthetical"], "[1]-[3], [5]")

    def test_negative_mutations_and_hardening(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        sample = next(r for r in rows if r["expected"]["status"] == "valid")
        bad = dict(sample["expected"])
        bad["status"] = "invalid"
        self.assertTrue(C.check_runtime(sample["input"], json.dumps(bad)))
        self.assertTrue(C.check_grade(sample, json.dumps(bad)))
        self.assertTrue(C.check_runtime(sample["input"], "not json"))

        task_to_title = {v: k for k, v in C.TITLE_TO_TASK.items()}
        for tid, title in task_to_title.items():
            for body, bad_payload in (
                ("(no details provided)", None),
                ("(empty submission)", {}),
                ("Raw payload note: []", []),
                ('Raw payload note: "str"', "str"),
                ("- __unexpected__: 1", {"__unexpected__": 1}),
            ):
                memo = f"Subject: {title}\nPlease review:\n{body}"
                out = R.render(json.dumps({"workflow": tid, "fields": bad_payload}, separators=(",", ":")))
                self.assertEqual(C.check_runtime(memo, out), [], msg=(tid, body))

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for tid in R.HANDLERS:
            out_null = json.loads(R.render(json.dumps({"workflow": tid, "fields": None}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"workflow": tid, "fields": {}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

    def test_cli_entrypoints_and_probes(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        for pr in mf["verification"]["honesty_probes"]:
            tid, payload = C._parse_messy_memo(pr["input"])
            self.assertIsNotNone(tid)
            out = R.render(json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(pr["input"], out), [])

        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        case = rows[0]
        tid, payload = C._parse_messy_memo(case["input"])
        env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ef, cf, of = tdp / "env.json", tdp / "case.json", tdp / "out.json"
            ef.write_text(env, encoding="utf-8")
            cf.write_text(json.dumps(case), encoding="utf-8")
            pr = subprocess.run(
                [sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(ef)],
                capture_output=True, text=True, check=True,
            )
            of.write_text(pr.stdout, encoding="utf-8")
            for mode in ("runtime", "grade"):
                pc = subprocess.run(
                    [sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(cf), "--output", str(of)],
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(pc.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
