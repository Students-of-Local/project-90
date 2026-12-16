"""Unit tests for gov-edu-waitlist-priority-order (4 education-study standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "gov-edu-waitlist-priority-order"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("edu4_render", SKILL / "scripts" / "render.py")
CHECK = _load("edu4_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, json.dumps({"handler": tid, "input": doc}, separators=(",", ":"))


class TestEducationLearningWaveSuite(unittest.TestCase):
    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 20)
        self.assertEqual(len(ho), 24)
        seen: set[str] = set()
        for row in dev + ho:
            raw = row["input"]
            self.assertNotIn(raw, seen)
            seen.add(raw)
            doc = json.loads(raw)
            tid = CHECK.KEY_TO_TASK[next(iter(doc))]
            self.assertEqual(row["task_id"], tid)
            env = f'{{"handler":"{tid}","input":{raw}}}'
            out = RENDER.render(env)
            self.assertEqual(CHECK.check_runtime(raw, out), [], row["id"])
            self.assertEqual(CHECK.check_grade(row, out), [], row["id"])

    def test_mutations_and_strict_envelope_rejections(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        for row in dev:
            raw = row["input"]
            exp = dict(row["expected"])
            bad = dict(exp)
            bad["task_id"] = "rubric-score-tally" if exp["task_id"] != "rubric-score-tally" else "gov-edu-waitlist-priority-order"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
        for bad_env in (
            "garbage",
            "{}",
            '{"handler":"rubric-score-tally"}',
            '{"handler":"rubric-score-tally","input":{"rubric_tally":{}},"extra":1}',
            '{"handler":"rubric-score-tally","input":{"rubric_tally":{}},"handler":"rubric-score-tally"}',
            '{"handler":"rubric-score-tally","input":{"rubric_tally":{}}}}',
            '{"handler":"gov-edu-waitlist-priority-order","input":{"rubric_tally":{}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_csv_parsers_credit_hold_default_leech_and_precision(self) -> None:
        # 1. Waitlist credit_hold disqualifies in BOTH named-object and CSV modes
        raw, env = _wrap({"waitlist_order": {
            "seats": 2,
            "applicants_csv": "id,senior,major,applied,conflict,eligible,credit_hold\ns1,true,true,1,false,true,true\ns2,false,true,2,false,true,false\ns3,true,true,3,false,false,false\n",
        }})
        out = RENDER.render(env)
        y = json.loads(out)
        self.assertEqual(y["offers"], ["s2"])
        self.assertEqual(y["skipped"], ["s1", "s3"])
        self.assertEqual(y["unfilled"], 1)
        self.assertEqual(CHECK.check_runtime(raw, out), [])

        # 2. Default Anki leech threshold flags >=8 (exclusive threshold 7)
        raw, env = _wrap({"anki_leech": {"cards": [
            {"id": "c7", "tags": ["Bio :: Cell_Wall"], "lapses": 7, "mastered": False, "suspended": False},
            {"id": "c8", "tags": ["Bio::Cell-Wall"], "lapses": 8, "mastered": False, "suspended": False},
        ]}})
        out = RENDER.render(env)
        y = json.loads(out)
        self.assertEqual(y["leeches"], ["c8"])
        self.assertEqual(y["tags_by_id"]["c7"], ["bio::cell-wall"])
        self.assertEqual(CHECK.check_runtime(raw, out), [])

        # 3. Rubric exact unrounded cutoff and tiny addend rounding
        raw, env = _wrap({"rubric_tally": {
            "criteria": [{"id": "a", "score": 0.0000005, "maximum": 1}, {"id": "b", "score": 1e-140, "maximum": 1}],
            "penalty": 0,
            "bands": [{"grade": "Pass", "floor": 0.000025}, {"grade": "Fail", "floor": 0}],
        }})
        out = RENDER.render(env)
        y = json.loads(out)
        self.assertEqual(y["earned"], 0.000001)
        self.assertEqual(y["grade"], "Pass")
        self.assertEqual(CHECK.check_runtime(raw, out), [])

        # 4. Strict CSV rejection on malformed quotes (including stray unquoted quotes), ragged rows, bad booleans, duplicate mode, and shape-first mixed invalid precedence
        for bad_doc in (
            {"waitlist_order": {"seats": 1, "applicants_csv": "id,senior,major,applied,conflict,eligible\n\"unclosed,true,true,1,false,true"}},
            {"waitlist_order": {"seats": 1, "applicants_csv": "id,senior,major,applied,conflict,eligible\na\"b,true,true,1,false,true"}},
            {"waitlist_order": {"seats": 1, "applicants_csv": "id,senior,major,applied,conflict,eligible\na,true,true,1,false"}},
            {"waitlist_order": {"seats": 1, "applicants": [], "applicants_csv": "id,senior,major,applied,conflict,eligible\na,true,true,1,false,true"}},
            {"exam_credits": {"results_csv": "kind,exam,score\nAP,Calc,05", "rules": [{"kind": "AP", "exam": "Calc", "minimum": 3, "course": "M1", "credits": 4}]}},
            {"anki_leech": {"cards_csv": "id,tags,lapses,mastered,suspended\nc1,A::B;;C::D,1,false,false"}},
            {"waitlist_order": {"seats": 1, "applicants": [{"id": None, "senior": True, "major": False, "applied": 1, "conflict": False, "eligible": True}, {}]}},
            {"rubric_tally": {"criteria": [{"id": "a", "score": None, "maximum": 1}, {}], "bands": [{"grade": "D", "floor": 0}], "penalty": 0}},
        ):
            rb, eb = _wrap(bad_doc)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"waitlist_order": {"seats": 1, "applicants": [{"id": "u1", "senior": True, "major": True, "applied": 5, "conflict": False, "eligible": True}]}})
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "in.txt"
            outp = Path(td) / "out.txt"
            casep = Path(td) / "case.json"
            inp.write_text(env, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(inp)],
                capture_output=True, text=True, check=True,
            )
            outp.write_text(proc.stdout, encoding="utf-8")
            casep.write_text(json.dumps({"id": "cli1", "input": raw, "expected": json.loads(proc.stdout)}), encoding="utf-8")
            for mode in ("runtime", "grade"):
                cproc = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "check.py"), mode, "--case", str(casep), "--output", str(outp)],
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(cproc.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
