"""Unit tests for ops-personal-life-qa-suite (unstructured extraction)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-personal-life-qa-suite"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _load("r_ops_personal_life_qa_suite", SKILL_DIR / "scripts" / "render.py")
C = _load("c_ops_personal_life_qa_suite", SKILL_DIR / "scripts" / "check.py")


def _rows(name: str) -> list[dict]:
    p = SKILL_DIR / "evals" / name
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


class TestOpsPersonalLifeQaSuite(unittest.TestCase):
    def test_all_dev_and_heldout_cases(self) -> None:
        dev = _rows("dev.jsonl")
        held = _rows("heldout.jsonl")
        self.assertEqual(len(dev), 40)
        self.assertEqual(len(held), 40)
        seen = set()
        for row in dev + held:
            self.assertNotIn(row["id"], seen)
            seen.add(row["id"])
            self.assertNotIn(row["task_id"], row["input"], msg=row["id"])
            # parse memo into model-style extraction
            title = C.extract_title(row["input"])
            self.assertIsNotNone(title, msg=row["id"])
            wf = C.TITLE_MAP[title]
            self.assertEqual(wf, row["task_id"], msg=row["id"])
            fields, errs = C.parse_bullets(row["input"])
            if fields is None:
                # raw non-object case represented as {} in extraction expectation? should not occur in our evals
                fields = {}
            self.assertEqual(errs, [], msg=row["id"])
            env = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"), ensure_ascii=False)
            out = R.render(env)
            self.assertEqual(C.check_runtime(row["input"], env), [], msg=row["id"])
            self.assertEqual(C.check_grade(row, env), [], msg=row["id"])
            # also ensure render output matches expected
            self.assertEqual(json.loads(out), row["expected"], msg=row["id"])

    def test_negative_runtime_rejections(self) -> None:
        row = next(r for r in _rows("dev.jsonl") if r["expected"].get("status") == "valid")
        title = C.extract_title(row["input"])
        wf = C.TITLE_MAP[title]
        fields, _ = C.parse_bullets(row["input"])
        good = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"), ensure_ascii=False)

        # bad workflow
        bad_wf = json.dumps({"workflow": "ops-omni-spoken-NOT-REAL", "fields": fields}, separators=(",", ":"))
        self.assertTrue(C.check_runtime(row["input"], bad_wf))

        # missing key
        missing = dict(fields)
        first_key = list(missing.keys())[0]
        del missing[first_key]
        bad_missing = json.dumps({"workflow": wf, "fields": missing}, separators=(",", ":"), ensure_ascii=False)
        self.assertTrue(C.check_runtime(row["input"], bad_missing))

        # wrong type for a known field
        wrong_type = dict(fields)
        # flip first int/bool/str field type
        flipped = False
        schema = C.SCHEMA[wf]
        for k, v in wrong_type.items():
            if schema.get(k) == "int":
                wrong_type[k] = str(v)
                flipped = True
                break
            if schema.get(k) == "str":
                wrong_type[k] = 123
                flipped = True
                break
            if schema.get(k) == "bool":
                wrong_type[k] = "true"
                flipped = True
                break
        self.assertTrue(flipped)
        bad_type = json.dumps({"workflow": wf, "fields": wrong_type}, separators=(",", ":"), ensure_ascii=False)
        self.assertTrue(C.check_runtime(row["input"], bad_type))

        # tampered expected / grade mismatch
        tampered = dict(row)
        tampered["expected"] = dict(row["expected"])
        tampered["expected"]["status"] = "invalid" if row["expected"].get("status") == "valid" else "valid"
        self.assertTrue(C.check_grade(tampered, good))

        # malformed JSON
        self.assertTrue(C.check_runtime(row["input"], "{not json"))

    def test_manifest_honesty_probes(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        probes = mf["verification"]["honesty_probes"]
        self.assertTrue(probes)
        for probe in probes:
            title = C.extract_title(probe["input"])
            wf = C.TITLE_MAP[title]
            fields, _ = C.parse_bullets(probe["input"])
            if fields is None:
                fields = {}
            env = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"), ensure_ascii=False)
            out = R.render(env)
            self.assertEqual(json.loads(out), probe["expected"])
            self.assertEqual(C.check_runtime(probe["input"], env), [])

    def test_cli_entrypoints(self) -> None:
        row = _rows("dev.jsonl")[0]
        title = C.extract_title(row["input"])
        wf = C.TITLE_MAP[title]
        fields, _ = C.parse_bullets(row["input"])
        env = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"), ensure_ascii=False)
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            inp = tdp / "in.json"
            outp = tdp / "out.json"   # model extraction output
            casep = tdp / "case.json"
            inp.write_text(env, encoding="utf-8")
            outp.write_text(env, encoding="utf-8")
            casep.write_text(json.dumps(row), encoding="utf-8")
            r = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(inp)], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r.stdout), row["expected"])
            for mode in ("runtime", "grade"):
                c = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(casep), "--output", str(outp)], capture_output=True, text=True, check=True)
                self.assertEqual(c.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
