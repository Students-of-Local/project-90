import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-us-itin-atin-tin-classify"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("s11_ids_test_" + name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("render")
CHECK = _load("check")


def _load_jsonl(name: str) -> list[dict]:
    return [json.loads(ln) for ln in (EVALS / name).read_text(encoding="utf-8").splitlines() if ln.strip()]


DEV = _load_jsonl("dev.jsonl")
HELDOUT = _load_jsonl("heldout.jsonl")
ALL = DEV + HELDOUT


class TestSuite11IdentifiersContract(unittest.TestCase):
    def _checked(self, task: str, doc: str) -> dict:
        out = RENDER.render(f"TASK: {task}\nBEGIN_DOC\n{doc}\nEND_DOC")
        self.assertEqual(CHECK.check_runtime(doc, out), [])
        return json.loads(out)

    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-us-itin-atin-tin-classify")
        self.assertEqual(len(MANIFEST["fulfills"]), 15)
        self.assertNotIn("std-card-cvv-track-redact", MANIFEST["fulfills"])
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])
        probes = MANIFEST["verification"]["honesty_probes"]
        self.assertEqual(len(probes), 2)
        p0 = json.loads(RENDER.render(probes[0]))
        p1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(p0["task_id"], "std-cas-rn-check-digit")
        self.assertEqual(p1["task_id"], "std-clabe-mexican-bank-check")
        self.assertNotEqual(p0, p1)

    def test_splits_disjoint_and_zero_proxies(self):
        self.assertGreaterEqual(len(DEV), 45)
        self.assertGreaterEqual(len(HELDOUT), 45)
        dev_in = {c["input"] for c in DEV}
        held_in = {c["input"] for c in HELDOUT}
        self.assertFalse(dev_in & held_in)
        self.assertEqual(len(dev_in), len(DEV))
        self.assertEqual(len(held_in), len(HELDOUT))
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))
        for split in (DEV, HELDOUT):
            counts: dict[str, int] = {}
            for c in split:
                tid = c["expected"]["task_id"]
                counts[tid] = counts.get(tid, 0) + 1
            self.assertEqual(set(counts.keys()), set(MANIFEST["fulfills"]))
            for tid, n in counts.items():
                self.assertGreaterEqual(n, 3, tid)

    def test_all_cases_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    tid = case["expected"]["task_id"]
                    in_path = work / "in.txt"
                    out_path = work / "out.json"
                    case_path = work / "case.json"
                    in_path.write_bytes(f"TASK: {tid}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n".encode("utf-8"))
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    r = subprocess.run(
                        [sys.executable, str(SCRIPTS / "render.py"), "--input", str(in_path)],
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    out_path.write_text(r.stdout, encoding="utf-8")
                    self.assertEqual(json.loads(r.stdout), case["expected"])
                    for mode_args in (["runtime"], ["--mode", "runtime"], ["grade"], ["--mode", "grade"]):
                        c = subprocess.run(
                            [sys.executable, str(SCRIPTS / "check.py"), *mode_args, "--case", str(case_path), "--output", str(out_path)],
                            capture_output=True,
                            text=True,
                            timeout=30,
                        )
                        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
                        self.assertEqual(c.stdout.strip(), "PASS")

    def test_leading_comments_preserve_route(self):
        for case in DEV:
            doc = " # batch\r\n\r\n# source\n" + case["input"]
            for task in MANIFEST["fulfills"]:
                output = RENDER.render(f"TASK: {task}\nBEGIN_DOC\n{doc}\nEND_DOC")
                issues = CHECK.check_runtime(doc, output)
                if task == case["task_id"]:
                    self.assertEqual(issues, [], case["id"])
                    self.assertEqual(json.loads(output), case["expected"])
                else:
                    self.assertTrue(issues, (case["id"], task))

    def test_runtime_rejects_tampering_and_double_envelopes(self):
        for case in DEV:
            exp = copy.deepcopy(case["expected"])
            mut = copy.deepcopy(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(mut)), case["id"])
        self.assertTrue(CHECK.check_runtime("CAS_RN\n7732-18-5", '{"task_id":[]}'))
        self.assertTrue(CHECK.check_runtime("PCI_REDACT\ncvv=768", '{"task_id":"std-card-cvv-track-redact"}'))
        for bad in (
            "",
            "TASK: bogus\nBEGIN_DOC\nx\nEND_DOC",
            "TASK: std-card-cvv-track-redact\nBEGIN_DOC\nPCI_REDACT\ncvv=768\nEND_DOC",
            "TASK: std-cas-rn-check-digit\nBEGIN_DOC\nCAS_RN\n7732-18-5\nEND_DOC\nextra\nEND_DOC",
        ):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))

    def test_long_iso7064_weighted_sums(self):
        for mod, alphabet in [(11, "0123456789X"), (37, "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ*")]:
            payload = alphabet[:-1] * 2000
            weighted = sum(alphabet.index(c) * pow(2, n, mod) for n, c in enumerate(reversed(payload), 1))
            expected = alphabet[(1 - weighted) % mod]
            doc = f"ISO7064_CALC\nSYSTEM: MOD_{mod}_2\nOP: COMPUTE\n{payload}"
            result = self._checked("std-iso7064-mod97-10-calc", doc)
            self.assertEqual(result["records"][0]["check"], expected)
            result["records"][0]["check"] = alphabet[(1 + alphabet.index(expected)) % mod]
            self.assertTrue(CHECK.check_runtime(doc, json.dumps(result)))

    def test_mod97_canonical_boundaries(self):
        for payload, suffix in [("97", "98"), ("65", "97"), ("0", "98"), ("1" * 4400, None)]:
            if suffix is None:
                rem = 0
                for digit in payload:
                    rem = (rem * 10 + int(digit)) % 97
                suffix = f"{98 - rem * 100 % 97:02d}"
            with self.subTest(length=len(payload), suffix=suffix):
                task = "std-iso7064-mod97-10-calc"
                doc = "ISO7064_CALC\nSYSTEM: MOD_97_10\nOP: "
                out = self._checked(task, doc + "COMPUTE\n" + payload)
                self.assertEqual(out["records"][0]["check"], suffix)
                self.assertEqual(self._checked(task, doc + "VERIFY\n" + payload + suffix)["status"], "valid")
                for wrong in ("00", "01"):
                    self.assertEqual(self._checked(task, doc + "VERIFY\n" + payload + wrong)["status"], "invalid")

    def test_mod3736_compute_verify_and_tampering(self):
        comp_doc = "ISO7064_CALC\nSYSTEM: MOD_37_36\nOP: COMPUTE\nA12425GABC1234002\n0\nZ9"
        comp_obj = self._checked("std-iso7064-mod97-10-calc", comp_doc)
        self.assertEqual(comp_obj["status"], "valid")
        full_codes = [r["protected"] for r in comp_obj["records"]]
        bad_code = full_codes[0][:-1] + ("0" if full_codes[0][-1] != "0" else "1")
        ver_doc = f"ISO7064_CALC\nSYSTEM: MOD_37_36\nOP: VERIFY\n{full_codes[0]}\n{bad_code}"
        ver_obj = self._checked("std-iso7064-mod97-10-calc", ver_doc)
        self.assertEqual([r["valid"] for r in ver_obj["records"]], [True, False])
        tampered = copy.deepcopy(ver_obj)
        tampered["records"][1]["valid"] = True
        self.assertTrue(CHECK.check_runtime(ver_doc, json.dumps(tampered)))

    def test_canonical_vectors_and_security_invariants(self):
        # US TIN never leaks raw digits
        tin_raw = "US_TIN_CLASS\n912-75-4321\n945-93-8811\n123-45-6789"
        tin_str = RENDER.render(f"TASK: std-us-itin-atin-tin-classify\nBEGIN_DOC\n{tin_raw}\nEND_DOC")
        self.assertNotIn("912-75", tin_str)
        self.assertNotIn("123-45", tin_str)
        tin = json.loads(tin_str)
        self.assertEqual([r["classification"] for r in tin["records"]], ["ITIN", "ATIN", "SSN"])

        self.assertEqual(self._checked("std-in-gstin-pan-ifsc-check", "IN_TAX_IDS\n27AAPFU0939F1ZV")["status"], "valid")
        self.assertEqual(self._checked("std-bic-iso6346-container", "ISO6346_BOX\nCSQU3054383")["status"], "valid")
        self.assertEqual(self._checked("std-clabe-mexican-bank-check", "MX_CLABE\n032180000118359719")["status"], "valid")
        self.assertEqual(self._checked("std-cas-rn-check-digit", "CAS_RN\n7732-18-5")["status"], "valid")
        self.assertEqual(self._checked("std-ec-number-einecs-check", "EC_CHEMICAL\n231-791-2")["status"], "valid")

        # Non-ASCII lookalike rejected before upper()
        self.assertEqual(self._checked("std-uk-utr-nino-iban-check", "UK_TAX_IDS\n\u00df 12 34 56 A")["status"], "invalid")
        self.assertEqual(self._checked("std-uk-postcode-bs7666-parse", "UK_POSTCODE\n\u00df1A 1AA")["status"], "invalid")

        # Verhoeff & Damm transposition detection
        vd = self._checked("std-verhoeff-damm-check-digit", "VERHOEFF_DAMM\nALGO: VERHOEFF\nOP: VERIFY\n2363\n2633")
        self.assertEqual([r["valid"] for r in vd["records"]], [True, False])
        dm = self._checked("std-verhoeff-damm-check-digit", "VERHOEFF_DAMM\nALGO: DAMM\nOP: VERIFY\n5724\n5274")
        self.assertEqual([r["valid"] for r in dm["records"]], [True, False])

    def test_inchi_sublayers_and_reconnected_r_layer(self):
        inchi_doc = (
            "INCHI_CHECK\n"
            "InChI=1S/CH4/h1H4/i1+1/h1H3\n"
            "InChI=1/C2H6O/c1-2-3/h3H,2H2,1H3/f/h3H\n"
            "InChI=1S/CH4/i1+1/t1-/h1H3\n"
            "InChI=1/C2H4O2.Na/c1-2(3)4;/h1H3,(H,3,4);/q;+1/p-1/rC2H3NaO2/c1-2(3)4-5/h1H3"
        )
        in_obj = self._checked("std-inchi-inchikey-validate", inchi_doc)
        self.assertEqual([r["valid"] for r in in_obj["records"]], [True, True, False, True])
        self.assertEqual(in_obj["records"][2]["error"], "INCHI_LAYER_OUT_OF_ORDER")


if __name__ == "__main__":
    unittest.main()
