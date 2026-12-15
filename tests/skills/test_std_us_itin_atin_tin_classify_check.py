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

    def test_long_iso7064_weighted_sums(self):
        for mod, alphabet in [(11, "0123456789X"), (37, "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ*")]:
            payload = alphabet[:-1] * 2000
            weighted = sum(alphabet.index(c) * pow(2, n, mod)
                           for n, c in enumerate(reversed(payload), 1))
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

    def test_redaction_preserves_counters_and_rejects_key_collisions(self):
        task = "std-card-cvv-track-redact"
        for a, b in [("cvv=123", "cvv=456"), ("cvv=[REDACTED_CVV]", "cvv=123")]:
            for keys in [(a, b), (b, a)]:
                doc = "PCI_REDACT\n" + json.dumps({"event": dict(zip(keys, ["left", "right"]))})
                out = self._checked(task, doc)
                self.assertEqual(out["status"], "invalid")
                self.assertEqual(out["redacted_lines"], [])
                self.assertTrue(CHECK.check_runtime(doc, json.dumps(dict(out, status="valid"))))
        record = {"card_cvv": "017", "cvv_attempt_count": 120, "payment_cvc_timeout_ms": 1234}
        doc = "PCI_REDACT\n" + json.dumps(record)
        out = self._checked(task, doc)
        self.assertEqual(json.loads(out["redacted_lines"][0]), dict(record, card_cvv="[REDACTED_CVV]"))
        self.assertEqual(out["counts"]["cvv"], 1)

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

    def test_pci_structured_escaped_tracks_and_inchi_sublayers(self) -> None:
        import csv
        import io

        def run_pci(line: str) -> tuple[dict, str]:
            doc = "PCI_REDACT\n" + line
            raw_out = RENDER.render(f"TASK: std-card-cvv-track-redact\nBEGIN_DOC\n{doc}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(doc, raw_out), [], f"runtime mismatch on {line!r}: {raw_out}")
            return json.loads(raw_out), doc

        # 1. Nested JSON string + escaped CVV/PAN (security-blast-F1)
        nested_line = json.dumps({"raw": json.dumps({"cvv": 768, "pan": "4242424242424242"})})
        out, doc = run_pci(nested_line)
        self.assertEqual(out["status"], "valid")
        self.assertEqual(out["counts"], {"track1": 0, "track2": 0, "cvv": 1, "pan": 1})
        inner = json.loads(json.loads(out["redacted_lines"][0])["raw"])
        self.assertEqual(inner, {"cvv": "[REDACTED_CVV]", "pan": "****-****-****-4242"})
        # Unchanged sensitive row must be rejected by independent checker
        leaked = dict(out, redacted_lines=[nested_line])
        self.assertTrue(CHECK.check_runtime(doc, json.dumps(leaked)))

        # 2. Snake-case keys + benign lookalikes (security-blast-F2)
        snake_line = 'card_cvv=768 payment_cvc="482" card_security_code=914 acid=123 userid=456 noncvv=789 xsecurity_code=321'
        out_s, doc_s = run_pci(snake_line)
        self.assertEqual(out_s["counts"]["cvv"], 3)
        self.assertEqual(
            out_s["redacted_lines"][0],
            'card_cvv=[REDACTED_CVV] payment_cvc="[REDACTED_CVV]" card_security_code=[REDACTED_CVV] acid=123 userid=456 noncvv=789 xsecurity_code=321',
        )
        self.assertTrue(CHECK.check_runtime(doc_s, json.dumps(dict(out_s, redacted_lines=[snake_line]))))

        # 3. Escaped JSON key, escaped digits, escaped track, prefixed JSON, bracketed plain prefix, trailing zeros
        esc_key = '{"\\u0063vv": "768", "keep": 1}'
        ek_out, ek_doc = run_pci(esc_key)
        self.assertEqual(json.loads(ek_out["redacted_lines"][0]), {"cvv": "[REDACTED_CVV]", "keep": 1})
        self.assertTrue(CHECK.check_runtime(ek_doc, json.dumps(dict(ek_out, redacted_lines=[esc_key]))))

        esc_dig = '{"cvv": "\\u003768"}'
        ed_out, _ = run_pci(esc_dig)
        self.assertEqual(json.loads(ed_out["redacted_lines"][0]), {"cvv": "[REDACTED_CVV]"})

        esc_trk = '{"mag": ";4242424242424242\\u003d270810112345?"}'
        et_out, _ = run_pci(esc_trk)
        self.assertEqual(et_out["counts"]["track2"], 1)
        self.assertEqual(json.loads(et_out["redacted_lines"][0]), {"mag": "[REDACTED_TRACK2]"})

        pref_json = 'tx1={"card": "4242\\t4242\\t4242\\t4242", "ok": true}'
        pj_out, _ = run_pci(pref_json)
        self.assertTrue(pj_out["redacted_lines"][0].startswith("tx1="))
        self.assertEqual(json.loads(pj_out["redacted_lines"][0][4:]), {"card": "****-****-****-4242", "ok": True})

        bracket_log = '[INFO] card: 4242424242424242, status=ok'
        bl_out, _ = run_pci(bracket_log)
        self.assertEqual(bl_out["redacted_lines"][0], '[INFO] card: ****-****-****-4242, status=ok')

        quoted_log = '[INFO] card: "4242424242424242", status=ok'
        ql_out, _ = run_pci(quoted_log)
        self.assertEqual(ql_out["redacted_lines"][0], '[INFO] card: "****-****-****-4242", status=ok')

        trailing_zeros = json.dumps({"msg": "4242424242424242 000000000000"})
        tz_out, _ = run_pci(trailing_zeros)
        self.assertEqual(tz_out["counts"]["pan"], 1)
        self.assertEqual(json.loads(tz_out["redacted_lines"][0]), {"msg": "****-****-****-4242 000000000000"})

        # 4. RFC 4180 CSV with doubled quotes
        csv_row = '1,"cvv=""768""",keep'
        cv_out, _ = run_pci(csv_row)
        self.assertEqual(cv_out["counts"]["cvv"], 1)
        self.assertEqual(next(csv.reader(io.StringIO(cv_out["redacted_lines"][0]), strict=True)), ["1", 'cvv="[REDACTED_CVV]"', "keep"])

        # 5. Truncated tracks followed by '?' in later URL (spec-standards-F2 / security-blast-F3)
        for bad_trk in (
            "tx1=;4532015112830366=28 url=/cb?ok=1",
            "swipe=%B4111111111111111^DOE/JANE url=https://pay.test/?ok=1",
        ):
            bt_out, bt_doc = run_pci(bad_trk)
            self.assertEqual(bt_out["status"], "invalid")
            self.assertIn("UNTERMINATED_TRACK_SENTINEL", bt_out["errors"])
            self.assertIn("[REDACTED_UNTERMINATED_TRACK]", bt_out["redacted_lines"][0])
            self.assertIn("?ok=1", bt_out["redacted_lines"][0])
            self.assertTrue(CHECK.check_runtime(bt_doc, json.dumps(dict(bt_out, redacted_lines=[bad_trk]))))

        # 6. IUPAC InChI isotopic /i and non-standard fixed-H /f sublayers (spec-standards-F3)
        inchi_doc = (
            "INCHI_CHECK\n"
            "InChI=1S/CH4/h1H4/i1+1/h1H3\n"
            "InChI=1/C2H6O/c1-2-3/h3H,2H2,1H3/f/h3H\n"
            "InChI=1S/CH4/i1+1/t1-/h1H3"
        )
        in_raw = RENDER.render(f"TASK: std-inchi-inchikey-validate\nBEGIN_DOC\n{inchi_doc}\nEND_DOC")
        self.assertEqual(CHECK.check_runtime(inchi_doc, in_raw), [])
        in_obj = json.loads(in_raw)
        self.assertEqual([r["valid"] for r in in_obj["records"]], [True, True, False])
        self.assertEqual(in_obj["records"][2]["error"], "INCHI_LAYER_OUT_OF_ORDER")


if __name__ == "__main__":
    unittest.main()
