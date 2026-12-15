import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-robots-txt-rfc9309-eval"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("s03_test_" + name, SCRIPTS / f"{name}.py")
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


class TestStdSuite03Contract(unittest.TestCase):
    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-robots-txt-rfc9309-eval")
        self.assertEqual(len(MANIFEST["fulfills"]), 12)
        self.assertTrue(MANIFEST["runtime_reads_input"])
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        p0 = json.loads(RENDER.render(probes[0]))
        p1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(p0["task_id"], "std-sedol-check-digit")
        self.assertEqual(p1["task_id"], "std-sscc18-gs1-check-digit")
        self.assertNotEqual(p0, p1)

    def test_splits_disjoint_and_zero_proxies(self):
        self.assertGreaterEqual(len(DEV), 36)
        self.assertGreaterEqual(len(HELDOUT), 36)
        dev_in = {c["input"] for c in DEV}
        held_in = {c["input"] for c in HELDOUT}
        self.assertFalse(dev_in & held_in)
        self.assertEqual(len(dev_in), len(DEV))
        self.assertEqual(len(held_in), len(HELDOUT))
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))
        held_counts: dict[str, int] = {}
        for c in HELDOUT:
            t = c["expected"]["task_id"]
            held_counts[t] = held_counts.get(t, 0) + 1
        self.assertEqual(set(held_counts), set(MANIFEST["fulfills"]))
        for t, cnt in held_counts.items():
            self.assertGreaterEqual(cnt, 3, t)
        self.assertTrue(any(c["expected"]["status"] == "needs_more_data" for c in DEV))
        self.assertTrue(any(c["expected"]["status"] == "needs_more_data" for c in HELDOUT))

    def test_all_cases_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    tid = case["expected"]["task_id"]
                    wrapped = f"TASK: {tid}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n"
                    in_path = work / "in.txt"
                    out_path = work / "out.json"
                    case_path = work / "case.json"
                    in_path.write_text(wrapped, encoding="utf-8")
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
        for case in DEV[::3]:
            exp = copy.deepcopy(case["expected"])
            mut = copy.deepcopy(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(mut)), case["id"])

        om_case = next(c for c in DEV if c["id"] == "om-dev-01-valid-histogram-and-counter")
        mut = copy.deepcopy(om_case["expected"])
        mut["has_eof"] = 1
        self.assertTrue(CHECK.check_runtime(om_case["input"], json.dumps(mut)))
        self.assertTrue(CHECK.check_runtime(om_case["input"], '{"task_id":"std-prometheus-openmetrics-lint","x":NaN}'))

    def test_bad_envelope_emits_fix(self):
        for bad in ("", "{}", "TASK: bad-id\nBEGIN_DOC\nx\nEND_DOC", "TASK: std-sedol-check-digit\nBEGIN_DOC\nx"):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))

    def test_adversarial_fresh_edge_cases_across_all_12_standards(self):
        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # 1. robots.txt: equal-length Allow beats Disallow + repeated * safe
        rb = run_both(
            "std-robots-txt-rfc9309-eval",
            "ROBOTS_EVAL\nAGENT: MyBot\nPATH: /a/b/c\n# ROBOTS\nUser-agent: *\nDisallow: /a/b\nAllow: /a/b\nDisallow: /***z",
        )
        self.assertEqual(rb["status"], "valid")
        self.assertTrue(rb["evaluations"][0]["allowed"])

        # 2. security.txt: trailing content after END PGP SIGNATURE rejected + duplicate Expires rejected
        st = run_both(
            "std-security-txt-rfc9116-lint",
            "SECURITY_TXT_AS_OF: 2026-12-14T12:00:00Z\n-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\nContact: https://a.example/s\nExpires: 2027-01-01T00:00:00Z\n-----BEGIN PGP SIGNATURE-----\nabc\n-----END PGP SIGNATURE-----\njunk",
        )
        self.assertEqual(st["status"], "invalid")
        self.assertIn("MALFORMED_PGP_WRAPPER", st["errors"])

        # 3. SIP/SIPS URI: duplicate param rejected, TTL > 255 rejected, leading-zero port rejected
        sip = run_both(
            "std-sip-uri-rfc3261-parse",
            "SIP_URIS\nsip:a@b.example;lr;lr\nsip:a@b.example;ttl=256\nsip:a@b.example:05060",
        )
        self.assertEqual(sip["status"], "invalid")
        self.assertIn("INVALID_SIP_PARAM", sip["errors"])
        self.assertIn("INVALID_SIP_TTL", sip["errors"])
        self.assertIn("INVALID_SIP_PORT", sip["errors"])

        # 4. PURL: scoped npm with @ in namespace + version + duplicate qualifier rejected
        pu = run_both(
            "std-purl-package-url-parse",
            "PURL_LIST\npkg:npm/@scope/pkg@1.2.3\npkg:pypi/req?a=1&a=2",
        )
        self.assertEqual(pu["records"][0]["canonical"], "pkg:npm/%40scope/pkg@1.2.3")
        self.assertEqual(pu["records"][1]["error"], "INVALID_QUALIFIER")

        # 5. PEP 440: full ordering dev < a < b < rc < final < post.dev < post + local
        pep = run_both(
            "std-pep440-version-sort",
            "PEP440_AUDIT\nVERSIONS: 1.0+a, 1.0.post1, 1.0.post1.dev1, 1.0, 1.0rc1, 1.0b1, 1.0a1, 1.0a1.dev1, 1.0.dev1",
        )
        self.assertEqual(
            pep["sorted_versions"],
            ["1.0.dev1", "1.0a1.dev1", "1.0a1", "1.0b1", "1.0rc1", "1.0", "1.0+a", "1.0.post1.dev1", "1.0.post1"],
        )

        # 6. OpenMetrics: +Inf counter rejected, duplicate bucket rejected, reserved __name__ rejected
        om = run_both(
            "std-prometheus-openmetrics-lint",
            'OPENMETRICS\n# TYPE c counter\nc +Inf\n# TYPE h histogram\nh_bucket{le="1"} 2\nh_bucket{le="1"} 2\nh_bucket{le="+Inf"} 2\nm{__priv="x"} 1\n# EOF',
        )
        self.assertEqual(om["status"], "invalid")
        self.assertIn("INVALID_COUNTER_VALUE", om["errors"])
        self.assertIn("DUPLICATE_HISTOGRAM_BUCKET", om["errors"])
        self.assertIn("INVALID_LABEL_NAME", om["errors"])

        # 7. SEDOL: Arabic-Indic digit rejected (re.ASCII)
        sd = run_both("std-sedol-check-digit", "SEDOL_CODES\n026349٤")
        self.assertEqual(sd["status"], "invalid")
        self.assertIn("INVALID_SEDOL_FORMAT", sd["errors"])

        # 8. SSCC-18: Arabic-Indic digit rejected
        ss = run_both("std-sscc18-gs1-check-digit", "SSCC18_CODES\n00376123450000001٨")
        self.assertEqual(ss["status"], "invalid")

        # 9. SNOMED CT: namespace partition 10 too short (< 11 digits) rejected
        sc = run_both("std-snomed-ct-verhoeff-check", "SCTID_CODES\n12345100")
        self.assertEqual(sc["status"], "invalid")
        self.assertIn("MISSING_NAMESPACE", sc["errors"])

        # 10. SEPA: all-zero national ID rejected
        sp = run_both("std-sepa-creditor-id-check", "SEPA_CREDITOR_IDS\nDE98ZZZ00000000")
        self.assertEqual(sp["status"], "invalid")
        self.assertIn("INVALID_SEPA_CID_FORMAT", sp["errors"])

        # 11. SAM UEI: all-digit 12-char string rejected
        fd = run_both("std-sam-uei-duns-cage-parse", "FEDERAL_ENTITY_IDS\nUEI: 123456789012")
        self.assertEqual(fd["status"], "invalid")
        self.assertIn("INVALID_UEI", fd["errors"])

        # 12. Punycode: label > 63 ASCII chars rejected
        pn = run_both("std-punycode-rfc3492-codec", "PUNYCODE_OPS\nENCODE " + ("ü" * 70))
        self.assertEqual(pn["status"], "invalid")
        self.assertIn("LABEL_TOO_LONG", pn["errors"])

    def test_qa_regressions_all_15_suite03_review_findings(self):
        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # 1. Robots.txt RFC 9309 percent-encoding & UTF-8 normalization (keep %2F encoded!)
        for path, rule, allowed in (
            ("/a/%62", "/a/b", False),
            ("/a/b", "/a/%62", False),
            ("/a%2Fb", "/a/b", True),
            ("/caf%C3%A9", "/café", False),
        ):
            r = run_both(
                "std-robots-txt-rfc9309-eval",
                f"ROBOTS_EVAL\nAGENT: ExampleBot\nPATH: {path}\n# ROBOTS\nUser-agent: *\nDisallow: {rule}",
            )
            self.assertEqual(r["evaluations"][0]["allowed"], allowed, (path, rule))

        # 2. SIP: strict IPv6 validation + semicolon inside userinfo allowed
        sip_bad = run_both("std-sip-uri-rfc3261-parse", "SIP_URIS\nsip:a@[1::2::3]\nsip:a@[::::]")
        self.assertEqual(sip_bad["status"], "invalid")
        self.assertTrue(all(not rec["valid"] for rec in sip_bad["records"]))
        sip_ok = run_both("std-sip-uri-rfc3261-parse", "SIP_URIS\nsip:joe;desk@dept.example.org")
        self.assertEqual(sip_ok["status"], "valid")
        self.assertEqual(sip_ok["records"][0]["user"], "joe;desk")

        # 3. PURL: PyPI collapses runs of [-_.]+; qualifier key cannot start with digit
        p1 = run_both("std-purl-package-url-parse", "PURL_LIST\npkg:pypi/Example__Package@1.0")
        self.assertEqual(p1["records"][0]["name"], "example-package")
        p2 = run_both("std-purl-package-url-parse", "PURL_LIST\npkg:generic/example@2?1bad=x")
        self.assertEqual(p2["status"], "invalid")

        # 4. PEP 440: local version ignored in ==/!=, exclusive >/< post/pre exclusion, >=local invalid
        vs = "1.0, 1.0+cpu, 1.0.post1, 1.0.1, 1.1rc1, 1.1, 2.0, 2!1.5"
        self.assertEqual(
            run_both("std-pep440-version-sort", f"PEP440_AUDIT\nSPEC: ==1.0\nVERSIONS: {vs}")["matched_versions"],
            ["1.0", "1.0+cpu"],
        )
        self.assertEqual(
            run_both("std-pep440-version-sort", f"PEP440_AUDIT\nSPEC: !=1.0\nVERSIONS: {vs}")["matched_versions"],
            ["1.0.post1", "1.0.1", "1.1rc1", "1.1", "2.0", "2!1.5"],
        )
        self.assertEqual(
            run_both("std-pep440-version-sort", f"PEP440_AUDIT\nSPEC: >1.0\nVERSIONS: {vs}")["matched_versions"],
            ["1.0.1", "1.1rc1", "1.1", "2.0", "2!1.5"],
        )
        self.assertEqual(
            run_both("std-pep440-version-sort", f"PEP440_AUDIT\nSPEC: <1.1\nVERSIONS: {vs}")["matched_versions"],
            ["1.0", "1.0+cpu", "1.0.post1", "1.0.1"],
        )
        self.assertEqual(
            run_both("std-pep440-version-sort", f"PEP440_AUDIT\nSPEC: >=1.0+cpu\nVERSIONS: {vs}")["status"],
            "invalid",
        )

        # 5. OpenMetrics: duplicate metric series rejected
        om_dup = run_both(
            "std-prometheus-openmetrics-lint",
            'OPENMETRICS\n# TYPE temp gauge\ntemp{room="A"} 11\ntemp{room="A"} 12\n# EOF',
        )
        self.assertEqual(om_dup["status"], "invalid")
        self.assertIn("DUPLICATE_METRIC_SERIES", om_dup["errors"])

        # 6. SEPA: invalid country code ZZ rejected even with valid Mod-97
        sepa_zz = run_both("std-sepa-creditor-id-check", "SEPA_CREDITOR_IDS\nZZ90ABC12700040012")
        self.assertEqual(sepa_zz["status"], "invalid")

    def test_pr272_rfc_and_unhashable_regressions(self):
        import time

        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # 1. RFC 9309 §2.2.1: empty final matching User-agent group allows instead of falling through to '*'
        rb_empty = run_both(
            "std-robots-txt-rfc9309-eval",
            "ROBOTS_EVAL\nAGENT: Googlebot\nPATH: /secret\n# ROBOTS\nUser-agent: *\nDisallow: /\nUser-agent: Googlebot",
        )
        self.assertEqual(rb_empty["status"], "valid")
        self.assertEqual(rb_empty["matched_group"], "googlebot")
        for paths, policy, selected in [
            ("/catalog", "User-agent: *", "*"),
            ("/catalog", "User-agent: AnotherAgent", None),
            ("relative", "User-agent: Guide\nDisallow: /", None),
            ("relative\nPATH: /catalog", "User-agent: Guide", "guide"),
        ]:
            with self.subTest(paths=paths, policy=policy):
                doc = f"ROBOTS_EVAL\nAGENT: Guide\nPATH: {paths}\n# ROBOTS\n{policy}"
                got = run_both("std-robots-txt-rfc9309-eval", doc)
                self.assertEqual(got["matched_group"], selected)
                got["matched_group"] = None if selected else "guide"
                self.assertTrue(CHECK.check_runtime(doc, json.dumps(got)))
        self.assertTrue(rb_empty["evaluations"][0]["allowed"])
        self.assertIsNone(rb_empty["evaluations"][0]["matched_rule"])

        # 2. Bounded/linear wildcard matching (no exponential ReDoS on many '*' wildcards)
        t0 = time.monotonic()
        rb_glob = run_both(
            "std-robots-txt-rfc9309-eval",
            "ROBOTS_EVAL\nAGENT: Bot\nPATH: /" + ("a" * 80) + "\n# ROBOTS\nUser-agent: *\nDisallow: /" + ("a*" * 30) + "b$",
        )
        self.assertLess(time.monotonic() - t0, 0.5)
        self.assertTrue(rb_glob["evaluations"][0]["allowed"])

        # 3. RFC 9116 / RFC 3339 §5.6: lowercase t/z accepted + fractional-second ordering preserved
        st_lo = run_both(
            "std-security-txt-rfc9116-lint",
            "SECURITY_TXT_AS_OF: 2026-06-01t12:00:00.500z\nContact: https://sec.example/report\nExpires: 2026-06-01t12:00:00.500000001z",
        )
        self.assertEqual(st_lo["status"], "valid")
        self.assertTrue(st_lo["expires_valid"])
        st_exp = run_both(
            "std-security-txt-rfc9116-lint",
            "SECURITY_TXT_AS_OF: 2026-06-01T12:00:00.500000001Z\nContact: https://sec.example/report\nExpires: 2026-06-01T12:00:00.500Z",
        )
        self.assertEqual(st_exp["status"], "invalid")
        self.assertIn("EXPIRED_SECURITY_TXT", st_exp["errors"])
        self.assertFalse(st_exp["expires_valid"])
        st_eq = run_both(
            "std-security-txt-rfc9116-lint",
            "SECURITY_TXT_AS_OF: 2026-06-01T12:00:00.5Z\nContact: https://sec.example/report\nExpires: 2026-06-01T12:00:00.500000000Z",
        )
        self.assertIn("EXPIRED_SECURITY_TXT", st_eq["errors"])

        # 4. RFC 3492 vs RFC 5890 §2.3.2.1: raw abc- valid, xn--abc- invalid A-label, xn--mnchen-3ya valid
        pn_raw = run_both("std-punycode-rfc3492-codec", "PUNYCODE_OPS\nDECODE abc-\nDECODE xn--mnchen-3ya")
        self.assertEqual(pn_raw["status"], "valid")
        self.assertEqual(pn_raw["operations"][0]["decoded"], "abc")
        self.assertEqual(pn_raw["operations"][1]["decoded"], "münchen")
        pn_bad = run_both("std-punycode-rfc3492-codec", "PUNYCODE_OPS\nDECODE xn--abc-\nDECODE xn--mnchen-3ya-")
        self.assertEqual(pn_bad["status"], "invalid")
        self.assertFalse(pn_bad["operations"][0]["valid"])
        self.assertFalse(pn_bad["operations"][1]["valid"])

        # 5. Unhashable task_id ([] and {}) safely rejected in both runtime and grade modes
        case_stub = {"input": "SSCC18_CODES\n003700001234567897", "expected": {"task_id": "std-sscc18-gs1-check-digit"}}
        for bad_tid in ([], {}, 123, None, True):
            payload = json.dumps({"task_id": bad_tid})
            rt_errs = CHECK.check_runtime("SSCC18_CODES", payload)
            gr_errs = CHECK.check_grade(case_stub, payload)
            self.assertTrue(rt_errs and rt_errs[0].startswith("FIX:"), bad_tid)
            self.assertTrue(gr_errs and gr_errs[0].startswith("FIX:"), bad_tid)


if __name__ == "__main__":
    unittest.main()
