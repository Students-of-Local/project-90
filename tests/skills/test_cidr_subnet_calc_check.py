import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "cidr-subnet-calc"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("s04_test_" + name, SCRIPTS / f"{name}.py")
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


class TestSuite04Contract(unittest.TestCase):
    def _checked(self, tid, doc):
        output = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{doc}\nEND_DOC")
        self.assertEqual(CHECK.check_runtime(doc, output), [])
        return json.loads(output)

    def test_lei_token_boundaries(self):
        token = "254900OPPU84GM83MG36"
        for invalid in (token + "-BAD", "REF-" + token, token + "-001"):
            with self.subTest(invalid=invalid):
                doc = "LEI_FILING\nCounterparty LEI: " + invalid
                out = self._checked("lei-validate-extract", doc)
                self.assertEqual((out["total"], out["valid_count"]), (1, 0))
                self.assertEqual(out["records"][0]["lei"], invalid)
                self.assertEqual(self._checked("lei-validate-extract", "LEI_FILING\nRef " + invalid)["total"], 0)
                distinct = self._checked("lei-validate-extract", doc + "\nAlso (" + token + ")")
                self.assertEqual((distinct["total"], distinct["valid_count"]), (2, 1))

    def test_oversized_decimal_fields(self):
        digits = "9" * 4301
        for tid, doc, err in [
            ("cidr-subnet-calc", "CIDR_PLAN\nBLOCK: 1.2.3." + digits + "/24", "INVALID_CIDR_BLOCK"),
            ("cidr-subnet-calc", "CIDR_PLAN\nBLOCK: 1.2.3.4/" + digits, "INVALID_CIDR_BLOCK"),
            ("cidr-subnet-calc", "CIDR_PLAN\nBLOCK: 192.0.2.0/24\nSUBNET: app " + digits, "INVALID_SUBNET_REQUEST"),
            ("ipv6-canonical-text", "IPV6_LITERALS\n::1/" + digits, "INVALID_IPV6_PREFIX"),
            ("ipv6-canonical-text", "IPV6_LITERALS\n::ffff:1.2.3." + digits, "INVALID_IPV6_LITERAL"),
        ]:
            with self.subTest(err=err):
                out = self._checked(tid, doc)
                self.assertEqual(out["status"], "invalid")
                self.assertIn(err, out["errors"])

    def test_range_and_roundtrip_guards(self):
        plan = self._checked("cidr-subnet-calc", "CIDR_PLAN\nBLOCK: 192.0.2.0/24\nSUBNET: a 7\nSUBNET: b 5")
        a, b = plan["vlsm_allocations"]
        self.assertTrue(CHECK._consistent(plan))
        b["network"] = a["network"]
        self.assertFalse(CHECK._consistent(plan))
        item = self._checked("ipv6-canonical-text", "IPV6_LITERALS\n2001:db8::2")
        item["records"][0]["canonical"] = "2001:db8::1"
        self.assertFalse(CHECK._consistent(item))

    def test_comment_prefixed_route(self):
        doc = "   # export\r\n\r\n # second\r\nCIDR_PLAN\r\nBLOCK: 192.0.2.0/24"
        self.assertEqual(self._checked("cidr-subnet-calc", doc)["status"], "valid")
        for tid in MANIFEST["fulfills"][1:]:
            output = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{doc}\nEND_DOC")
            self.assertTrue(CHECK.check_runtime(doc, output))
        for tid in ([], {}):
            self.assertTrue(CHECK.check_runtime(doc, json.dumps({"task_id": tid})))

    def test_labeled_issn(self):
        for label in ("ISSN: ", "ISSN-L:", "ISSN-L : ", "ISSN "):
            with self.subTest(label=label):
                out = self._checked("issn-check-digit", "ISSN_RECORDS\n" + label + "0317-8471")
                self.assertEqual(out["valid_count"], 1)
                self.assertEqual(out["records"][0]["canonical"], "0317-8471")

    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "cidr-subnet-calc")
        self.assertEqual(len(MANIFEST["fulfills"]), 12)
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])
        probes = MANIFEST["verification"]["honesty_probes"]
        self.assertEqual(len(probes), 2)
        p0 = json.loads(RENDER.render(probes[0]))
        p1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(p0["task_id"], "cidr-subnet-calc")
        self.assertEqual(p1["task_id"], "isbn-10-13-convert")
        self.assertNotEqual(p0, p1)

    def test_splits_disjoint_and_zero_proxies(self):
        self.assertEqual(len(DEV), 36)
        self.assertEqual(len(HELDOUT), 60)
        dev_in = {c["input"] for c in DEV}
        held_in = {c["input"] for c in HELDOUT}
        self.assertFalse(dev_in & held_in)
        self.assertEqual(len(dev_in), len(DEV))
        self.assertEqual(len(held_in), len(HELDOUT))
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))
        for split, size in ((DEV, 3), (HELDOUT[:36], 3), (HELDOUT[36:], 2)):
            counts = {}
            for c in split:
                tid = c["expected"]["task_id"]
                counts[tid] = counts.get(tid, 0) + 1
            self.assertEqual(set(counts.keys()), set(MANIFEST["fulfills"]))
            for tid, n in counts.items():
                self.assertEqual(n, size, tid)

    def test_all_96_cases_cli_round_trip(self):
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

    def test_runtime_rejects_tampering_and_bool_int_swaps(self):
        for case in DEV:
            exp = copy.deepcopy(case["expected"])
            mut = copy.deepcopy(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(mut)), case["id"])

        cidr_case = DEV[0]
        mut_bool = copy.deepcopy(cidr_case["expected"])
        mut_bool["block"]["host_bits_nonzero"] = 0
        self.assertTrue(CHECK.check_runtime(cidr_case["input"], json.dumps(mut_bool)))
        self.assertTrue(CHECK.check_runtime(cidr_case["input"], '{"task_id":"cidr-subnet-calc","x":NaN}'))

    def test_bad_envelope_emits_fix_with_valid_ids(self):
        for bad in ("", "{}", "TASK: bogus\nBEGIN_DOC\nx\nEND_DOC", "TASK: cidr-subnet-calc\nBEGIN_DOC\nx"):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))
        with self.assertRaises(RENDER.EnvelopeError) as ctx:
            RENDER.render("TASK: bogus\nBEGIN_DOC\nx\nEND_DOC")
        self.assertIn("cidr-subnet-calc", str(ctx.exception))

    def test_adversarial_edge_cases_all_12_standards(self):
        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # 1. CIDR: /32 host route, /31 RFC 3021 P2P, leading-zero octet rejected
        c32 = run_both("cidr-subnet-calc", "CIDR_PLAN\nBLOCK: 203.0.113.9/32")
        self.assertEqual(c32["block"]["usable_hosts"], 1)
        self.assertEqual(c32["block"]["first_usable"], "203.0.113.9")
        c_oct = run_both("cidr-subnet-calc", "CIDR_PLAN\nBLOCK: 010.0.0.0/24")
        self.assertEqual(c_oct["status"], "invalid")

        # 2. IPv6: never compress single :0:, tie-break leftmost, ::ffff:v4
        v6 = run_both("ipv6-canonical-text", "IPV6_LITERALS\n2001:db8:0:1:1:1:1:1\n2001:db8:0:0:1:0:0:1\n::ffff:0c00:0201")
        self.assertEqual(v6["records"][0]["canonical"], "2001:db8:0:1:1:1:1:1")
        self.assertEqual(v6["records"][1]["canonical"], "2001:db8::1:0:0:1")
        self.assertEqual(v6["records"][2]["canonical"], "::ffff:12.0.2.1")

        # 3. MAC: UAA/LAA + unicast/multicast/broadcast + EUI-64 bit flip
        mc = run_both("mac-eui48-normalize", "MAC_ADDRESSES\n00:0c:29:12:34:56")
        self.assertEqual(mc["records"][0]["admin"], "uaa")
        self.assertEqual(mc["records"][0]["modified_eui64"], "02:0c:29:ff:fe:12:34:56")
        self.assertEqual(mc["records"][0]["link_local_ipv6"], "fe80::20c:29ff:fe12:3456")

        # 4. ISBN: 979 has null isbn10; non-ASCII digit rejected
        ib = run_both("isbn-10-13-convert", "ISBN_RECORDS\n979-10-323-0569-0\n0-306-40615-٢")
        self.assertTrue(ib["records"][0]["valid"])
        self.assertIsNone(ib["records"][0]["isbn10"])
        self.assertFalse(ib["records"][1]["valid"])

        # 5. ISSN: lowercase x normalized to uppercase X + EAN-13 977
        is_r = run_both("issn-check-digit", "ISSN_RECORDS\n2434-561x")
        self.assertEqual(is_r["records"][0]["canonical"], "2434-561X")
        self.assertTrue(is_r["records"][0]["ean13"].startswith("977243456100"))

        # 6. GTIN: 8-digit pads to 14 digits
        gt = run_both("gtin-check-digit", "GTIN_CODES\n96385074")
        self.assertEqual(gt["records"][0]["gtin14"], "00000096385074")

        # 7. IBAN: check digits 00/01/99 rejected
        bn = run_both("iban-normalize-validate", "IBAN_RECORDS\nNO0086011117947\nNO9986011117947")
        self.assertEqual(bn["status"], "invalid")
        self.assertEqual(bn["valid_count"], 0)

        # 8. ISIN: XS international allowed, unknown ZZ rejected
        isn = run_both("isin-check-digit", "ISIN_CODES\nXS0123456781\nZZ0123456781")
        self.assertTrue(isn["records"][0]["valid"])
        self.assertFalse(isn["records"][1]["valid"])

        # 9. LEI: 20-digit pure number not falsely extracted; Apple ISO 17442:2020 LEI accepted
        le = run_both("lei-validate-extract", "LEI_FILING\nAccount 12345678901234567890 held by HWUPKR0MPOU8FGXBT394.")
        self.assertEqual(le["total"], 1)
        self.assertEqual(le["valid_count"], 1)

        # 10. NPI: starts with 3 rejected even if Luhn matches
        np = run_both("npi-check-digit", "NPI_RECORDS\n3234567891")
        self.assertEqual(np["records"][0]["error"], "INVALID_NPI_PREFIX")

        # 11. NDC: bare 10-digit rejected as ambiguous
        nd = run_both("ndc-10-to-11", "NDC_CODES\n0002759701")
        self.assertEqual(nd["records"][0]["error"], "AMBIGUOUS_UNHYPHENATED_NDC")

        # 12. ISO week date: 2100 is NOT a leap year; 2020 had 53 ISO weeks
        iw = run_both("iso-week-date", "ISO_WEEK_DATES\nGREGORIAN 2100-02-29\nWEEK 2020-W53-5")
        self.assertFalse(iw["records"][0]["valid"])
        self.assertTrue(iw["records"][1]["valid"])
        self.assertEqual(iw["records"][1]["gregorian"], "2021-01-01")

    def test_preflight_regressions_ipv6_issnl_iban_bban(self):
        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # Embedded non-mapped IPv4 (NAT64 64:ff9b::/96) preserved
        v6 = run_both("ipv6-canonical-text", "IPV6_LITERALS\n64:ff9b::192.0.2.128/96")
        self.assertEqual(v6["status"], "valid")
        self.assertEqual(v6["records"][0]["canonical"], "64:ff9b::192.0.2.128/96")

        # ISSN-L prefix accepted
        il = run_both("issn-check-digit", "ISSN_RECORDS\nISSN-L 0378-5955")
        self.assertEqual(il["status"], "valid")
        self.assertEqual(il["records"][0]["canonical"], "0378-5955")

        # Valid Mod-97 but invalid per-country BBAN structure rejected (DE non-digit, GB all-digit)
        ib_de = run_both("iban-normalize-validate", "IBAN_RECORDS\nDE57A70400440532013000")
        self.assertEqual(ib_de["status"], "invalid")
        ib_gb = run_both("iban-normalize-validate", "IBAN_RECORDS\nGB43123412345678901234")
        self.assertEqual(ib_gb["status"], "invalid")

    def test_strict_envelope_rejects_chatter_and_duplicates(self):
        sample = next(c for c in DEV if c["id"] == "npi-dev-01-valid")
        tid = sample["expected"]["task_id"]
        good = f"TASK: {tid}\nBEGIN_DOC\n{sample['input']}\nEND_DOC"
        self.assertEqual(json.loads(RENDER.render(good)), sample["expected"])
        self.assertEqual(json.loads(RENDER.render(good.replace("\n", "\r\n") + "\r\n")), sample["expected"])
        for bad in (
            "explanation\n" + good,
            good + "\nnotes",
            good + "\nnotes\nEND_DOC",
            good + "\n" + good,
            good.replace("BEGIN_DOC", "BEGIN_DOC\nBEGIN_DOC"),
            good.replace("BEGIN_DOC", f"TASK: {tid}\nBEGIN_DOC"),
            good.rsplit("\n", 1)[0],
        ):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
