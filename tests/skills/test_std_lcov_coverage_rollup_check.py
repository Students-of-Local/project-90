import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-lcov-coverage-rollup"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("std_suite01_" + name, SCRIPTS / (name + ".py"))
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


class TestStdInteropSuite01(unittest.TestCase):
    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-lcov-coverage-rollup")
        self.assertEqual(len(MANIFEST["fulfills"]), 10)
        self.assertEqual(tuple(MANIFEST["fulfills"]), RENDER.TASK_IDS)
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        out0 = json.loads(RENDER.render(probes[0]))
        out1 = json.loads(RENDER.render(probes[1]))
        self.assertNotEqual(out0, out1)

    def test_splits_disjoint_and_zero_four_line_proxies(self):
        self.assertGreaterEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 30)
        self.assertFalse({c["input"] for c in DEV} & {c["input"] for c in HELDOUT})
        for tid in RENDER.TASK_IDS:
            self.assertGreaterEqual(sum(1 for c in DEV if c["task_id"] == tid), 2)
            self.assertEqual(sum(1 for c in HELDOUT if c["task_id"] == tid), 3)
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))

    def test_all_50_cases_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    envelope = f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n"
                    in_p = work / "in.txt"
                    out_p = work / "out.json"
                    case_p = work / "case.json"
                    in_p.write_text(envelope, encoding="utf-8")
                    case_p.write_text(json.dumps(case), encoding="utf-8")
                    r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--input", str(in_p)], capture_output=True, text=True, timeout=30)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    out_p.write_text(r.stdout, encoding="utf-8")
                    self.assertEqual(json.loads(r.stdout), case["expected"])
                    for mode_args in (["runtime"], ["--mode", "runtime"], ["grade"], ["--mode", "grade"]):
                        chk = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), *mode_args, "--case", str(case_p), "--output", str(out_p)], capture_output=True, text=True, timeout=30)
                        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
                        self.assertEqual(chk.stdout.strip(), "PASS")

    def test_misroute_emits_recovery_fix(self):
        case = DEV[0]
        bad_env = f"TASK: std-logfmt-kv-parse\nBEGIN_DOC\n{case['input']}\nEND_DOC\n"
        with self.assertRaises(RENDER.CardError) as ctx:
            RENDER.render(bad_env)
        self.assertIn("std-lcov-coverage-rollup", str(ctx.exception))

    def test_runtime_rejects_tampered_outputs(self):
        for case in DEV:
            tampered = copy.deepcopy(case["expected"])
            tampered["status"] = "tampered_status"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(tampered)))

    def test_adversarial_domain_regressions(self):
        # 1. LCOV impossible branch coverage (>100%) and unclosed SF section
        lcov_imp = "SF:a.py\nDA:1,0\nDA:2,4\nLF:2\nLH:1\nBRF:3\nBRH:4\nend_of_record"
        out = json.loads(RENDER.render(f"TASK: std-lcov-coverage-rollup\nBEGIN_DOC\n{lcov_imp}\nEND_DOC"))
        self.assertEqual(out["status"], "mismatch")
        self.assertEqual(CHECK.check_runtime(lcov_imp, json.dumps(out)), [])

        lcov_unclosed = "SF:lost.py\nDA:1,0\nSF:a.py\nDA:1,1\nLF:1\nLH:1\nend_of_record"
        out = json.loads(RENDER.render(f"TASK: std-lcov-coverage-rollup\nBEGIN_DOC\n{lcov_unclosed}\nEND_DOC"))
        self.assertEqual(out["status"], "mismatch")
        self.assertEqual(len(out["files"]), 2)
        self.assertEqual(CHECK.check_runtime(lcov_unclosed, json.dumps(out)), [])

        # 2. Logfmt blank-line bijection & strict bool vs int rejection in runtime
        lf_doc = 'n=1\n\nmsg="oops'
        out = json.loads(RENDER.render(f"TASK: std-logfmt-kv-parse\nBEGIN_DOC\n{lf_doc}\nEND_DOC"))
        self.assertEqual(out["line_count"], 3)
        self.assertEqual(out["errors"], [{"line": 3, "code": "UNTERMINATED_QUOTE"}])
        lf_bool = 'event=save n=1 dry_run msg="a \\"quote\\""'
        out_b = json.loads(RENDER.render(f"TASK: std-logfmt-kv-parse\nBEGIN_DOC\n{lf_bool}\nEND_DOC"))
        mut_b = copy.deepcopy(out_b)
        mut_b["records"][0].update(n=True, dry_run=1)
        self.assertTrue(CHECK.check_runtime(lf_bool, json.dumps(mut_b)))

        # 3. SPDX disallowed conjunct & duplicate conflicting tags
        for hdr in (
            "ALLOWED_SPDX: MIT\n=== foo.c ===\n// Copyright 2021-2025 Example\n// SPDX-License-Identifier: MIT AND GPL-3.0-only",
            "ALLOWED_SPDX: MIT\n=== foo.c ===\n// Copyright 2021-2025 Example\n// SPDX-License-Identifier: MIT\n// SPDX-License-Identifier: Apache-2.0",
        ):
            out = json.loads(RENDER.render(f"TASK: std-license-header-copyright-audit\nBEGIN_DOC\n{hdr}\nEND_DOC"))
            self.assertEqual(out["compliant"], 0)
            self.assertEqual(CHECK.check_runtime(hdr, json.dumps(out)), [])

        # 4. Logrotate negative retention & bounded sequence expansion
        for rot in (
            "AS_OF: 2026-12-14\nRETENTION_DAYS: -1\napp-2026-12-08.log.gz",
            "AS_OF: 2026-12-14\nRETENTION_DAYS: 5\napp.log.9999999.gz",
        ):
            out = json.loads(RENDER.render(f"TASK: std-log-rotation-archive-manifest\nBEGIN_DOC\n{rot}\nEND_DOC"))
            self.assertEqual(out["status"], "invalid")
            self.assertEqual(out["prune"], [])
            self.assertEqual(CHECK.check_runtime(rot, json.dumps(out)), [])

        # 5. LaTeX commented cites ignored
        tex = "% TEX\n% \\cite{ghost}\nSee \\parencite[7]{oak}.\n% BIB\n@book{oak, title={Trees}}"
        out = json.loads(RENDER.render(f"TASK: std-latex-aux-bbl-cite-extract\nBEGIN_DOC\n{tex}\nEND_DOC"))
        self.assertEqual(out["cited"], ["oak"])
        self.assertEqual(out["status"], "clean")

        # 6. Statute bare CFR, trailing sentence period, and comma Fed. Reg. pages
        body = "See 12 CFR 1026.2, 12 C.F.R. § 1026.2., and 88 Fed. Reg. 12,345."
        out = json.loads(RENDER.render(f"TASK: std-legislation-statute-cite-extract\nBEGIN_DOC\nMEMO\n{body}\nEND_DOC"))
        self.assertEqual([c["raw"] for c in out["citations"]], ["12 CFR 1026.2", "12 C.F.R. § 1026.2", "88 Fed. Reg. 12,345"])
        for c in out["citations"]:
            self.assertEqual(body[c["start"]:c["end"]], c["raw"])

        # 7. MT700 conflicting duplicate :32B:
        mt = ":20:LC127\n:31D:281231PARIS\n:32B:EUR350,50\n:32B:EUR820,50"
        out = json.loads(RENDER.render(f"TASK: std-letter-of-credit-mt700-extract\nBEGIN_DOC\n{mt}\nEND_DOC"))
        self.assertEqual(out["status"], "invalid")
        self.assertIn("DUPLICATE_TAG", out["errors"])


if __name__ == "__main__":
    unittest.main()
