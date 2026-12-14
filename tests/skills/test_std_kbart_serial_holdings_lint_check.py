import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-kbart-serial-holdings-lint"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("kbart_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("render")
CHECK = _load("check")


def _load_jsonl(name: str) -> list[dict]:
    return [json.loads(line) for line in (EVALS / name).read_text(encoding="utf-8").splitlines() if line.strip()]


DEV = _load_jsonl("dev.jsonl")
HELDOUT = _load_jsonl("heldout.jsonl")
ALL = DEV + HELDOUT


class TestKbartContract(unittest.TestCase):
    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-kbart-serial-holdings-lint")
        self.assertEqual(MANIFEST["fulfills"], ["std-kbart-serial-holdings-lint"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        out0 = json.loads(RENDER.render(probes[0]))
        out1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(out0["status"], "valid")
        self.assertEqual(out1["status"], "invalid")
        self.assertNotEqual(out0, out1)

    def test_splits_disjoint_and_realistic_tsv(self):
        self.assertGreaterEqual(len(DEV), 8)
        self.assertGreaterEqual(len(HELDOUT), 16)
        dev_in = {c["input"] for c in DEV}
        held_in = {c["input"] for c in HELDOUT}
        self.assertFalse(dev_in & held_in)
        self.assertEqual(len(dev_in), len(DEV))
        self.assertEqual(len(held_in), len(HELDOUT))
        for case in ALL:
            self.assertFalse(case["input"].startswith("Task:"))

    def test_all_cases_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    wrapped = f"BEGIN_TSV\n{case['input']}\nEND_TSV\n" if case["input"] else "BEGIN_TSV\nEND_TSV\n"
                    in_path = work / "in.txt"
                    out_path = work / "out.json"
                    case_path = work / "case.json"
                    in_path.write_text(wrapped, encoding="utf-8")
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--input", str(in_path)], capture_output=True, text=True, timeout=30)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    out_path.write_text(r.stdout, encoding="utf-8")
                    self.assertEqual(json.loads(r.stdout), case["expected"])
                    for mode_args in (["runtime"], ["--mode", "runtime"], ["grade"], ["--mode", "grade"]):
                        c = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), *mode_args, "--case", str(case_path), "--output", str(out_path)], capture_output=True, text=True, timeout=30)
                        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
                        self.assertEqual(c.stdout.strip(), "PASS")

    def test_runtime_rejects_tampered_reports(self):
        case = DEV[0]
        exp = copy.deepcopy(case["expected"])
        for mut in (
            {**exp, "status": "invalid"},
            {**exp, "valid_rows": 0, "invalid_rows": 1},
            {**exp, "total_rows": 2},
            {**exp, "errors": [{"row": 1, "field": "title_url", "code": "INVALID_TITLE_URL"}]},
        ):
            issues = CHECK.check_runtime(case["input"], json.dumps(mut))
            self.assertTrue(issues)

    def test_bad_card_shapes_emit_fix(self):
        for bad in ("", "{}", "not-tsv", "BEGIN_TSV\nno-end", "no-begin\nEND_TSV"):
            with self.assertRaises(RENDER.CardError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))

    def test_needs_more_data_cases_present(self):
        self.assertTrue(any(c["expected"]["status"] == "needs_more_data" for c in DEV))
        self.assertTrue(any(c["expected"]["status"] == "needs_more_data" for c in HELDOUT))

    def test_url_port_bounds_and_query_without_slash(self):
        header = "\t".join(RENDER.KBART_COLUMNS)
        for url, expected_status in (
            ("https://press.example/record/QOP", "valid"),
            ("HTTPS://press.example/record/QOP", "valid"),
            ("hTtP://press.example/record/QOP", "valid"),
            ("https://press.example:443/record/QOP", "valid"),
            ("https://press.example:65535/record", "valid"),
            ("https://press.example?title=QOP", "valid"),
            ("https://press.example#volume", "valid"),
            ("https://press.example/record%20QOP", "valid"),
            ("https://press.example/title?name=A%26B&issue=1#overview", "valid"),
            ("https://press.example:0/record", "invalid"),
            ("https://press.example:65536/record/QOP", "invalid"),
            ("https://press.example:99999/record/QOP", "invalid"),
            ("https://press.example/record%ZZ", "invalid"),
            ("https://press.example/record%", "invalid"),
            ("https://press.example/record?x=%0", "invalid"),
            ("https://press.example/record#one#two", "invalid"),
            ("https://press.example/<record>", "invalid"),
            ('https://press.example/"title"', "invalid"),
            ("https://press.example/record bad", "invalid"),
            ("https://-bad.example/record", "invalid"),
            ("https://user:pass@press.example/record", "invalid"),
        ):
            cols = [""] * 25
            cols[0] = "Quarterly of Parks"
            cols[1] = "0378-5955"
            cols[3] = "2024-02-29"
            cols[6] = "2025-05"
            cols[9] = url
            cols[11] = "QOP"
            cols[13] = "fulltext"
            cols[15] = "North Park"
            cols[16] = "Serial"
            cols[24] = "P"
            raw = header + "\n" + "\t".join(cols)
            rendered = RENDER.render(f"BEGIN_TSV\n{raw}\nEND_TSV")
            self.assertEqual(json.loads(rendered)["status"], expected_status, url)
            self.assertEqual(CHECK.check_runtime(raw, rendered), [], url)
            wrong_status = "invalid" if expected_status == "valid" else "valid"
            wrong_report = json.loads(rendered)
            wrong_report["status"] = wrong_status
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(wrong_report)), url)


if __name__ == "__main__":
    unittest.main()
