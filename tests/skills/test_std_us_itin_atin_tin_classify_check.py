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
    spec = importlib.util.spec_from_file_location("s11_test_" + name, SCRIPTS / f"{name}.py")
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


class TestSuite11Contract(unittest.TestCase):
    def test_support_export_roundtrip(self):
        task = "std-card-cvv-track-redact"
        for card in ["\t".join(["4242"] * 4), "\u00a0".join(["4242"] * 4), int("4242" * 4)]:
            fields = {"ticket": "QA-042", "note": "Café", "amount": 12.75, "card": card, "cvv": 768}
            doc = "PCI_REDACT\n" + json.dumps(fields)
            report = self._checked(task, doc)
            self.assertEqual(json.loads(report["redacted_lines"][0]), {
                **fields, "card": "****-****-****-4242", "cvv": "[REDACTED_CVV]"})
            self.assertEqual(report["findings_total"], 2)

    def _checked(self, task, doc):
        out = RENDER.render(f"TASK: {task}\nBEGIN_DOC\n{doc}\nEND_DOC")
        self.assertEqual(CHECK.check_runtime(doc, out), [])
        return json.loads(out)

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

    def test_synthetic_support_logs(self):
        task = "std-card-cvv-track-redact"
        for i, label in enumerate(['"cvv": "869"', "cvc2='869'", "security code: 869", "CID 8694"]):
            with self.subTest(index=i):
                doc = "PCI_REDACT\nref=X12 " + label + " ok"
                out = self._checked(task, doc)
                self.assertNotIn("869", json.dumps(out))
                self.assertEqual(out["counts"]["cvv"], 1)
                self.assertTrue(out["redacted_lines"][0].startswith("ref=X12 "))
                self.assertTrue(out["redacted_lines"][0].endswith(" ok"))
                out["redacted_lines"] = [doc.split("\n")[1]]
                self.assertTrue(CHECK.check_runtime(doc, json.dumps(out)))

    def test_mask_adjacent_fields_and_unicode_spacing(self):
        task = "std-card-cvv-track-redact"
        pan = "4242" * 4
        for i, line in enumerate(["7 " + pan, pan + " 7", pan + " " + pan,
                                  "\t".join(["4242"] * 4), "\u00a0".join(["4242"] * 4)]):
            with self.subTest(index=i):
                out = self._checked(task, "PCI_REDACT\n" + line)
                self.assertEqual(out["counts"]["pan"], 2 if i == 2 else 1)
                self.assertNotIn(pan, "".join(c for c in json.dumps(out) if c.isdigit()))
        safe = "ref 7 boxes 12 invoice 345, order 0001"
        self.assertEqual(self._checked(task, "PCI_REDACT\n" + safe)["redacted_lines"], [safe])

    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-us-itin-atin-tin-classify")
        self.assertEqual(len(MANIFEST["fulfills"]), 16)
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])
        probes = MANIFEST["verification"]["honesty_probes"]
        self.assertEqual(len(probes), 2)
        p0 = json.loads(RENDER.render(probes[0]))
        p1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(p0["task_id"], "std-cas-rn-check-digit")
        self.assertEqual(p1["task_id"], "std-clabe-mexican-bank-check")
        self.assertNotEqual(p0, p1)

    def test_splits_disjoint_and_zero_proxies(self):
        self.assertGreaterEqual(len(DEV), 48)
        self.assertGreaterEqual(len(HELDOUT), 48)
        dev_in = {c["input"] for c in DEV}
        held_in = {c["input"] for c in HELDOUT}
        self.assertFalse(dev_in & held_in)
        self.assertEqual(len(dev_in), len(DEV))
        self.assertEqual(len(held_in), len(HELDOUT))
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))
        for split in (DEV, HELDOUT):
            counts = {}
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

    def test_runtime_rejects_tampering_and_double_envelopes(self):
        for case in DEV:
            exp = copy.deepcopy(case["expected"])
            mut = copy.deepcopy(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(mut)), case["id"])
        self.assertTrue(CHECK.check_runtime("CAS_RN\n7732-18-5", '{"task_id":[]}'))
        for bad in (
            "",
            "TASK: bogus\nBEGIN_DOC\nx\nEND_DOC",
            "TASK: std-cas-rn-check-digit\nBEGIN_DOC\nCAS_RN\n7732-18-5\nEND_DOC\nextra\nEND_DOC",
        ):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))

    def test_canonical_vectors_and_security_invariants(self):
        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # US TIN never leaks raw digits
        tin_raw = "US_TIN_CLASS\n912-75-4321\n945-93-8811\n123-45-6789"
        tin_str = RENDER.render(f"TASK: std-us-itin-atin-tin-classify\nBEGIN_DOC\n{tin_raw}\nEND_DOC")
        self.assertNotIn("912-75", tin_str)
        self.assertNotIn("123-45", tin_str)
        tin = json.loads(tin_str)
        self.assertEqual([r["classification"] for r in tin["records"]], ["ITIN", "ATIN", "SSN"])

        # GSTIN 27AAPFU0939F1ZV, ISO 6346 CSQU3054383, CLABE 032180000118359719, Water CAS 7732-18-5 & EC 231-791-2
        self.assertEqual(run_both("std-in-gstin-pan-ifsc-check", "IN_TAX_IDS\n27AAPFU0939F1ZV")["status"], "valid")
        self.assertEqual(run_both("std-bic-iso6346-container", "ISO6346_BOX\nCSQU3054383")["status"], "valid")
        self.assertEqual(run_both("std-clabe-mexican-bank-check", "MX_CLABE\n032180000118359719")["status"], "valid")
        self.assertEqual(run_both("std-cas-rn-check-digit", "CAS_RN\n7732-18-5")["status"], "valid")
        self.assertEqual(run_both("std-ec-number-einecs-check", "EC_CHEMICAL\n231-791-2")["status"], "valid")

        # Non-ASCII lookalike rejected before upper()
        self.assertEqual(run_both("std-uk-utr-nino-iban-check", "UK_TAX_IDS\nß 12 34 56 A")["status"], "invalid")
        self.assertEqual(run_both("std-uk-postcode-bs7666-parse", "UK_POSTCODE\nß1A 1AA")["status"], "invalid")

        # Verhoeff & Damm transposition detection
        vd = run_both("std-verhoeff-damm-check-digit", "VERHOEFF_DAMM\nALGO: VERHOEFF\nOP: VERIFY\n2363\n2633")
        self.assertEqual([r["valid"] for r in vd["records"]], [True, False])
        dm = run_both("std-verhoeff-damm-check-digit", "VERHOEFF_DAMM\nALGO: DAMM\nOP: VERIFY\n5724\n5274")
        self.assertEqual([r["valid"] for r in dm["records"]], [True, False])

        # PCI redaction strips all secrets
        pci_out = RENDER.render("TASK: std-card-cvv-track-redact\nBEGIN_DOC\nPCI_REDACT\nlog ;4111111111111111=2708101? cvv=777\nEND_DOC")
        self.assertNotIn("4111111111111111", pci_out)
        self.assertNotIn("777", pci_out)


if __name__ == "__main__":
    unittest.main()
