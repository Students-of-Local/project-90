"""Unit tests for Tier 1 unstructured extraction skill academic-grammar-mechanics-lint."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "academic-grammar-mechanics-lint"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _load("r_academic_grammar_mechanics_lint", SKILL_DIR / "scripts" / "render.py")
C = _load("c_academic_grammar_mechanics_lint", SKILL_DIR / "scripts" / "check.py")


def _run_both(wf: str, fields: dict) -> dict:
    env = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"))
    out_r = json.loads(R.render(env))
    out_c = C._ORACLE.evaluate(wf, fields)
    assert out_r == out_c, f"parity mismatch for {wf}: {out_r} != {out_c}"
    return out_r


class TestAcademicGrammarMechanicsLint(unittest.TestCase):
    def test_all_dev_and_heldout_memos_parse_render_and_grade(self) -> None:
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
                crlf = row["input"].replace("\n", "\r\n")
                self.assertEqual(C._parse_memo(crlf), (tid, payload), msg=row["id"])
                self.assertEqual(tid, row["task_id"], msg=row["id"])
                env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(row["input"], out), [], msg=row["id"])
                self.assertEqual(C.check_grade(row, out), [], msg=row["id"])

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
        self.assertTrue(C.check_runtime(sample["input"], ""))
        self.assertTrue(C.check_runtime(sample["input"], "{}"))

    def test_hardening_bad_shapes_and_types(self) -> None:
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
                env = json.dumps({"workflow": tid, "fields": bad_payload}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(memo, out), [], msg=(tid, body))

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for tid in R.HANDLERS:
            out_null = json.loads(R.render(json.dumps({"workflow": tid, "fields": None}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"workflow": tid, "fields": {}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

    def test_non_ascii_and_bool_as_int_rejected(self) -> None:
        self.assertEqual(_run_both("acad-gram-article-agreement", {"text": "\u00b2"})["error"], "bad_text")
        self.assertEqual(_run_both("acad-gram-acronym-audit", {"text": "DNA test.", "min_uses": True})["error"], "bad_min_uses")
        self.assertEqual(_run_both("acad-gram-readability-metrics", {"text": "One test.", "long_threshold": False})["error"], "bad_threshold")

    def test_wf1_phonetic_articles_and_confusables(self) -> None:
        clean_ok = _run_both(
            "acad-gram-article-agreement",
            {
                "text": (
                    "An hour with an honest heir and an honor herb preceded an MBA, an HTML file, "
                    "an SQL query, an NSF grant, an MRI, an FDA review, an LLM, a URL, a university, "
                    "a European lab, a one-sided test, a uniform, a unique user, and a useful guide."
                )
            },
        )
        self.assertTrue(clean_ok["clean"], msg=clean_ok["findings"])

        dirty = _run_both(
            "acad-gram-article-agreement",
            {
                "text": (
                    "The the author used a LLM and an uniform rule, i.e. it's role will effect the outcome "
                    "while principle authors must site the prior work."
                )
            },
        )
        rules = [f["rule"] for f in dirty["findings"]]
        self.assertIn("repeated_word", rules)
        self.assertIn("wrong_article", rules)
        self.assertIn("latin_abbrev", rules)
        self.assertIn("confusable", rules)
        self.assertIn("an LLM", dirty["corrected_text"])
        self.assertIn("a uniform", dirty["corrected_text"])
        self.assertIn("i.e.,", dirty["corrected_text"])
        self.assertIn("its role", dirty["corrected_text"])
        self.assertIn("will affect the", dirty["corrected_text"])
        self.assertIn("principal authors", dirty["corrected_text"])
        self.assertIn("cite the", dirty["corrected_text"])

    def test_wf2_us_vs_uk_punctuation_and_oxford_comma(self) -> None:
        us = _run_both(
            "acad-gram-punctuation-style",
            {"style": "apa", "text": 'Samples held alpha, beta and gamma, consequently, labels read "raw".'},
        )
        self.assertEqual(us["resolved_edition"], "apa-7")
        self.assertEqual([f["rule"] for f in us["findings"]], ["missing_oxford_comma", "comma_splice", "quote_punct_us"])

        uk = _run_both(
            "acad-gram-punctuation-style",
            {"style": "general-uk", "text": 'Samples held alpha, beta and gamma with label "raw."'},
        )
        self.assertEqual(uk["resolved_edition"], "general-uk")
        self.assertEqual([f["rule"] for f in uk["findings"]], ["quote_punct_uk"])

        delims = _run_both(
            "acad-gram-punctuation-style",
            {"style": "general-us", "text": 'Check [item and "open  text..'},
        )
        drules = {f["rule"] for f in delims["findings"]}
        self.assertEqual(drules, {"unbalanced_delim", "double_space", "dup_punct"})

    def test_wf3_number_rules_across_four_manuals(self) -> None:
        apa = _run_both("acad-gram-number-rules", {"style": "apa-7", "text": "9 tests ran across 5 cm at 3% with fifteen tubes and 4 rats."})
        self.assertEqual([f["rule"] for f in apa["findings"]], ["sentence_start_numeral", "use_numeral", "spell_out_number"])

        chi = _run_both("acad-gram-number-rules", {"style": "chicago-18", "text": "We filed 88 notes and one hundred five charts."})
        self.assertEqual([f["rule"] for f in chi["findings"]], ["spell_out_number", "use_numeral"])

        mla = _run_both("acad-gram-number-rules", {"style": "mla-9", "text": "He cited 200 essays, 1000 pages, and one hundred twenty-four plays."})
        self.assertEqual([f["rule"] for f in mla["findings"]], ["spell_out_number", "spell_out_number", "use_numeral"])

        ieee = _run_both("acad-gram-number-rules", {"style": "ieee-2023", "text": "We clocked 5 runs with twelve nodes and four V bias."})
        self.assertEqual([f["rule"] for f in ieee["findings"]], ["spell_out_number", "use_numeral", "use_numeral"])

    def test_wf4_heading_case_styles_and_acronyms(self) -> None:
        apa_t = _run_both("acad-gram-heading-case", {"style": "apa-7", "mode": "title", "heading": "tracking DNA damage with follow-up: from lab to clinic"})
        self.assertEqual(apa_t["formatted"], "Tracking DNA Damage With Follow-Up: From Lab to Clinic")

        mla_t = _run_both("acad-gram-heading-case", {"style": "mla-9", "mode": "title", "heading": "tracking DNA damage with follow-up study over time"})
        self.assertEqual(mla_t["formatted"], "Tracking DNA Damage with Follow-up Study over Time")

        sent = _run_both("acad-gram-heading-case", {"style": "chicago-18", "mode": "sentence", "heading": "Analyzing HTTP Traffic: A Comparative Study"})
        self.assertEqual(sent["formatted"], "Analyzing HTTP traffic: A comparative study")

    def test_wf5_acronym_audit_rules(self) -> None:
        res = _run_both(
            "acad-gram-acronym-audit",
            {"text": "WHO met in Section IV. Direct Neutron Assay (DNAS) ran. Direct Neutron Assay (DNAS) repeated. Rapid Noise Filter (RNAF) ran once."},
        )
        self.assertEqual(res["undefined_acronyms"], ["WHO"])
        self.assertEqual(res["redundant_definitions"], ["DNAS"])
        self.assertEqual(res["underused_acronyms"], ["DNAS", "RNAF"])
        self.assertFalse(res["clean"])

    def test_wf6_passive_vs_predicate_adjectives_and_wordiness(self) -> None:
        adj = _run_both(
            "acad-gram-passive-wordiness",
            {"text": "Students were interested, excited, located nearby, based locally, tired, aware, and related."},
        )
        self.assertEqual(adj["passive_spans"], [])
        self.assertTrue(adj["clean"])

        wordy = _run_both(
            "acad-gram-passive-wordiness",
            {"text": "In spite of the fact that samples were quickly analyzed for the purpose of review, drafts were written."},
        )
        self.assertEqual(wordy["passive_spans"], ["were quickly analyzed", "were written"])
        self.assertEqual(wordy["concise_text"], "Although samples were quickly analyzed for review, drafts were written.")

    def test_wf7_sv_agreement_data_and_latin_plurals(self) -> None:
        apa = _run_both("acad-gram-sv-agreement", {"style": "apa-7", "text": "The data is skewed and the analyses was slow."})
        self.assertEqual([f["rule"] for f in apa["findings"]], ["sv_data_plural", "sv_latin_plural"])

        mla = _run_both("acad-gram-sv-agreement", {"style": "mla-9", "text": "The data is skewed and the analyses was slow."})
        self.assertEqual([f["rule"] for f in mla["findings"]], ["sv_latin_plural"])

    def test_wf8_readability_exact_integer_math(self) -> None:
        # 2 words, 1 sentence, 2 syllables:
        # avg_wps_x10 = 20, avg_spw_x100 = 100
        # fk_x10 = div_he(39*4 + 1180*2 - 1559*2, 20) = div_he(156 + 2360 - 3118, 20) = div_he(-602, 20) = -30
        res = _run_both("acad-gram-readability-metrics", {"text": "Cats run."})
        self.assertEqual(res["word_count"], 2)
        self.assertEqual(res["sentence_count"], 1)
        self.assertEqual(res["paragraph_count"], 1)
        self.assertEqual(res["avg_words_per_sentence_x10"], 20)
        self.assertEqual(res["avg_syllables_per_word_x100"], 100)
        self.assertEqual(res["fk_grade_x10"], -30)
        self.assertEqual(res["lexical_diversity_bps"], 10000)
        self.assertEqual(res["long_sentences"], [])

    def test_manifest_honesty_probes_execute(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        probes = mf["verification"]["honesty_probes"]
        self.assertTrue(probes)
        for probe_obj in probes:
            tid, payload = C._parse_messy_memo(probe_obj["input"])
            self.assertIsNotNone(tid)
            env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
            out = R.render(env)
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

    def test_cli_entrypoints(self) -> None:
        rows = [
            json.loads(ln)
            for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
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

    def test_tier3_parity_and_boundary_regressions(self) -> None:
        # F1/F2: USB and unified/unification parity
        self.assertTrue(_run_both("acad-gram-article-agreement", {"text": "Plug in a USB drive."})["clean"])
        self.assertTrue(_run_both("acad-gram-article-agreement", {"text": "We built a unified model and a unification proof."})["clean"])

        # F3: nested unclosed delimiter stack parity
        p_res = _run_both("acad-gram-punctuation-style", {"style": "apa-7", "text": "(  (a)"})
        self.assertEqual([f["rule"] for f in p_res["findings"]], ["unbalanced_delim", "double_space"])
        b_res = _run_both("acad-gram-punctuation-style", {"style": "apa-7", "text": "[  [a]"})
        self.assertEqual([f["rule"] for f in b_res["findings"]], ["unbalanced_delim", "double_space"])

        # F4: back-to-back leading clutter phrases preserve sentence-initial capitalization
        pw = _run_both("acad-gram-passive-wordiness", {"text": "It is important to note that in order to run, we test."})
        self.assertEqual(pw["concise_text"], "To run, we test.")

        # security-blast-F1: schema-invalid runtime outputs return FIX list without TypeError
        memo_ag = "Subject: Manuscript grammar audit for repeated words, phonetic articles, and academic confusables\nPlease review:\n- text: A clean sentence."
        memo_ps = "Subject: Style-manual punctuation check for Oxford comma, US/UK quotes, comma splices, and delimiters\nPlease review:\n- style: apa-7\n- text: Clean text."
        for memo, bad_json in (
            (memo_ag, '{"task_id":"acad-gram-article-agreement","status":"needs_more_data","missing":null}'),
            (memo_ag, '{"task_id":"acad-gram-article-agreement","status":"needs_more_data","missing":[{}]}'),
            (memo_ps, '{"task_id":"acad-gram-punctuation-style","status":"valid","resolved_edition":"apa-7","findings":null,"finding_count":0}'),
            (memo_ps, '{"task_id":"acad-gram-punctuation-style","status":"valid","resolved_edition":"apa-7","findings":[],"finding_count":"bad"}'),
        ):
            res = C.check_runtime(memo, bad_json)
            self.assertTrue(res and res[0].startswith("FIX:"), msg=(bad_json, res))

        # security-blast-F4: non-finite float falls back to raw string
        self.assertEqual(C._decode_bullet_value("1.0e500"), "1.0e500")

        # architect-F1: explicit mirrored lexicon parity between render.py and check.py
        o = C._ORACLE
        self.assertEqual(R._CONSONANT_ACRONYMS, o.CONS_INITIALISMS)
        self.assertEqual(R._SPOKEN_WORD_ACRONYMS, o.WORD_ACRONYMS)
        self.assertEqual(set(R._SILENT_H_PREFIXES), set(o.SILENT_H_STEMS))
        self.assertEqual(set(R._YOO_PREFIXES), set(o.HARD_U_STEMS))
        self.assertEqual(R._ONE_CONSONANT_WORDS, o.W_SOUND_ONE)
        self.assertEqual(R._INTRO_NON_SERIES, o.NON_LIST_STARTERS)
        self.assertEqual(R._CLAUSE_STARTERS, o.SUBJECT_PRONOUNS)
        self.assertEqual(R._UNIT_TOKENS, o.MEASUREMENT_UNITS)
        self.assertEqual(R._LABEL_PREV, o.NUMBERED_LABELS)
        self.assertEqual(R._HEADING_MINOR_SHORT, o.SHORT_MINORS)
        self.assertEqual(R._HEADING_MINOR_MLA, o.MLA_MINORS)
        self.assertEqual(R._HEADING_MINOR_CHICAGO, o.CHICAGO_MINORS)
        self.assertEqual(R._IGNORED_ACRO, o.SKIP_ABBR)
        self.assertEqual(R._PREDICATE_ADJ_EXCLUDE, o.ADJECTIVE_EXCL)
        self.assertEqual(R._IRREG_PARTICIPLES, o.IRREGULAR_PP)
        self.assertEqual(R._WORDINESS_MAP, dict(o.CLUTTER_PHRASES))
        self.assertEqual(R._QUANT_SKIP_NOUNS, o.COLLECTIVE_QUANT)
        self.assertEqual(R._PUNCT_STYLES, o.PUNCT_EDITIONS)
        self.assertEqual(R._NUM_STYLES, o.MANUAL_EDITIONS)
        self.assertEqual(R._SV_STYLES, o.SV_EDITIONS)
        self.assertEqual(R._PLUR_TO_SING, o.TO_SINGULAR)
        self.assertEqual(R._SING_TO_PLUR, o.TO_PLURAL)

        # R2/R4 spec-standards-F1/F2/F4: all 8 dotted numbered labels, comma-grouped thousands, >=100000 sentence start
        for style, txt in (
            ("apa-7", "See Fig. 2 for details."),
            ("chicago-18", "See p. 4."),
            ("mla-9", "See pp. 12."),
            ("apa-7", "See Ch. 3 for background."),
            ("apa-7", "See Sec. 4 for methods."),
            ("ieee-2023", "Item No. 5 passed."),
            ("chicago-18", "Read Vol. 1 first."),
            ("apa-7", "See Eq. 2 for details."),
            ("apa-7", "We tested 1,250 samples."),
            ("apa-7", "100000 tests ran."),
        ):
            out = _run_both("acad-gram-number-rules", {"style": style, "text": txt})
            self.assertTrue(out["clean"], msg=(style, txt, out))
        self.assertEqual(set(R._DOTTED_LABELS), set(o.DOTTED_LABELS))
        self.assertTrue(set(R._DOTTED_LABELS).issubset(R._LABEL_PREV))
        self.assertTrue(set(o.DOTTED_LABELS).issubset(o.NUMBERED_LABELS))
        mla_1k = _run_both("acad-gram-number-rules", {"style": "mla-9", "text": "She read 1,000 books."})
        self.assertEqual(mla_1k["findings"], [{"rule": "spell_out_number", "span": "1,000", "suggestion": "one thousand"}])

        # R3 spec-standards-F1/F2/F4 & architect-F1: negative boundary assertions
        s_noun = _run_both("acad-gram-number-rules", {"style": "apa-7", "text": "We ended the study. 4 rats ran."})
        self.assertEqual(s_noun["findings"], [{"rule": "sentence_start_numeral", "span": "4", "suggestion": "Four"}])
        for style, txt, exp_span, exp_sug in (
            ("apa-7", "The sample size was 5.", "5", "five"),
            ("apa-7", "The count was 5, not 6.", "5", "five"),
            ("mla-9", "She read 1,000.", "1,000", "one thousand"),
            ("apa-7", "Results held in 3 labs.", "3", "three"),
            ("chicago-18", "Errors appeared in 45 cases.", "45", "forty-five"),
            ("mla-9", "Gaps appeared in 200 essays.", "200", "two hundred"),
            ("ieee-2023", "Drift occurred in 5 runs.", "5", "five"),
        ):
            out = _run_both("acad-gram-number-rules", {"style": style, "text": txt})
            self.assertTrue(out["findings"], msg=(style, txt, out))
            self.assertEqual(out["findings"][0], {"rule": "spell_out_number", "span": exp_span, "suggestion": exp_sug}, msg=(style, txt, out))

        # R3 security-blast-F1: overflowed float inside JSON rejected at parse time
        with self.assertRaises(ValueError):
            R._parse_json('{"text":1.0e500}')
        with self.assertRaises(ValueError):
            C._decode_strict('{"text":1.0e500}')

        # R4 security-blast-F2: conflicting positional phase and --mode exit 1
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            cf, of = tdp / "case.json", tdp / "out.json"
            cf.write_text("{}", encoding="utf-8")
            of.write_text("{}", encoding="utf-8")
            pc = subprocess.run(
                [sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "grade", "--mode", "runtime", "--case", str(cf), "--output", str(of)],
                capture_output=True, text=True,
            )
            self.assertEqual(pc.returncode, 1)
            self.assertIn("FIX:", pc.stdout)

        # R4 spec-standards-F4: chicago-18 down/like/past, "--" separator, min_uses/long_threshold bounds
        chi = _run_both("acad-gram-heading-case", {"style": "chicago-18", "mode": "title", "heading": "walking down like past--a note"})
        self.assertEqual(chi["formatted"], "Walking down like past--A Note")
        self.assertEqual(_run_both("acad-gram-acronym-audit", {"min_uses": 1, "text": "We use DNA (DNA)."})["status"], "invalid")
        self.assertEqual(_run_both("acad-gram-acronym-audit", {"min_uses": 11, "text": "We use DNA (DNA)."})["status"], "invalid")
        self.assertEqual(_run_both("acad-gram-acronym-audit", {"min_uses": 2, "text": "We use DNA (DNA). DNA helps."})["underused_acronyms"], [])
        self.assertEqual(_run_both("acad-gram-acronym-audit", {"min_uses": 10, "text": "We use DNA (DNA). DNA helps."})["underused_acronyms"], ["DNA"])
        self.assertEqual(_run_both("acad-gram-readability-metrics", {"long_threshold": 9, "text": "One two three."})["status"], "invalid")
        self.assertEqual(_run_both("acad-gram-readability-metrics", {"long_threshold": 81, "text": "One two three."})["status"], "invalid")
        eq_thr = _run_both("acad-gram-readability-metrics", {"long_threshold": 10, "text": "A b c d e f g h i j."})
        self.assertEqual(eq_thr["long_sentences"], [])
        gt_thr = _run_both("acad-gram-readability-metrics", {"long_threshold": 10, "text": "A b c d e f g h i j k."})
        self.assertEqual(len(gt_thr["long_sentences"]), 1)
        gt80 = _run_both("acad-gram-readability-metrics", {"long_threshold": 80, "text": " ".join(["word"] * 80) + "."})
        self.assertEqual(gt80["long_sentences"], [])


if __name__ == "__main__":
    unittest.main()
