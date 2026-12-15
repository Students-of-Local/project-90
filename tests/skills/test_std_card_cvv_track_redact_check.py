import copy
import csv
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-card-cvv-track-redact"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("s11_redact_test_" + name, SCRIPTS / f"{name}.py")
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
TASK = "std-card-cvv-track-redact"


class TestCardCvvTrackRedactContract(unittest.TestCase):
    def _checked(self, doc: str) -> dict:
        out = RENDER.render(f"TASK: {TASK}\nBEGIN_DOC\n{doc}\nEND_DOC")
        self.assertEqual(CHECK.check_runtime(doc, out), [])
        return json.loads(out)

    def _run_pci(self, line: str) -> tuple[dict, str]:
        doc = f"PCI_REDACT\n{line}"
        return self._checked(doc), doc

    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], TASK)
        self.assertEqual(MANIFEST["fulfills"], [TASK])
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])
        self.assertIn("synthetic", MANIFEST["scope"].lower())
        probes = MANIFEST["verification"]["honesty_probes"]
        self.assertEqual(len(probes), 2)
        p0 = json.loads(RENDER.render(probes[0]))
        p1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(p0["task_id"], TASK)
        self.assertEqual(p1["task_id"], TASK)
        self.assertNotEqual(p0, p1)

    def test_splits_disjoint_and_zero_proxies(self):
        self.assertGreaterEqual(len(DEV), 5)
        self.assertGreaterEqual(len(HELDOUT), 10)
        dev_in = {c["input"] for c in DEV}
        held_in = {c["input"] for c in HELDOUT}
        self.assertFalse(dev_in & held_in)
        self.assertEqual(len(dev_in), len(DEV))
        self.assertEqual(len(held_in), len(HELDOUT))
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))
            self.assertEqual(c["expected"]["task_id"], TASK)

    def test_all_cases_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    in_path = work / "in.txt"
                    out_path = work / "out.json"
                    case_path = work / "case.json"
                    in_path.write_bytes(f"TASK: {TASK}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n".encode("utf-8"))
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
            self.assertEqual(self._checked(doc), case["expected"], case["id"])

    def test_runtime_rejects_tampering_and_double_envelopes(self):
        for case in DEV:
            exp = copy.deepcopy(case["expected"])
            mut = copy.deepcopy(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(mut)), case["id"])
        self.assertTrue(CHECK.check_runtime("PCI_REDACT\ncvv=768", '{"task_id":[]}'))
        self.assertTrue(CHECK.check_runtime("PCI_REDACT\ncvv=768", '{"task_id":"std-cas-rn-check-digit"}'))
        for bad in (
            "",
            "TASK: bogus\nBEGIN_DOC\nx\nEND_DOC",
            "TASK: std-cas-rn-check-digit\nBEGIN_DOC\nCAS_RN\n7732-18-5\nEND_DOC",
            f"TASK: {TASK}\nBEGIN_DOC\nPCI_REDACT\ncvv=768\nEND_DOC\nextra\nEND_DOC",
        ):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))

    def test_support_export_roundtrip(self):
        for card in ["\t".join(["4242"] * 4), "\u00a0".join(["4242"] * 4), int("4242" * 4)]:
            fields = {"ticket": "QA-042", "note": "Caf\u00e9", "amount": 12.75, "card": card, "cvv": 768}
            report, _ = self._run_pci(json.dumps(fields))
            self.assertEqual(
                json.loads(report["redacted_lines"][0]),
                {**fields, "card": "****-****-****-4242", "cvv": "[REDACTED_CVV]"},
            )
            self.assertEqual(report["findings_total"], 2)

    def test_synthetic_support_logs(self):
        for i, label in enumerate(['"cvv": "869"', "cvc2='869'", "security code: 869", "CID 8694"]):
            with self.subTest(index=i):
                out, doc = self._run_pci("ref=X12 " + label + " ok")
                self.assertNotIn("869", json.dumps(out))
                self.assertEqual(out["counts"]["cvv"], 1)
                self.assertTrue(out["redacted_lines"][0].startswith("ref=X12 "))
                self.assertTrue(out["redacted_lines"][0].endswith(" ok"))
                out["redacted_lines"] = [doc.split("\n")[1]]
                self.assertTrue(CHECK.check_runtime(doc, json.dumps(out)))

    def test_mask_adjacent_fields_and_unicode_spacing(self):
        pan = "4242" * 4
        for i, line in enumerate(["7 " + pan, pan + " 7", pan + " " + pan, "\t".join(["4242"] * 4), "\u00a0".join(["4242"] * 4)]):
            with self.subTest(index=i):
                out, _ = self._run_pci(line)
                self.assertEqual(out["counts"]["pan"], 2 if i == 2 else 1)
                self.assertNotIn(pan, "".join(c for c in json.dumps(out) if c.isdigit()))
        safe = "ref 7 boxes 12 invoice 345, order 0001"
        self.assertEqual(self._run_pci(safe)[0]["redacted_lines"], [safe])

    def test_redaction_preserves_counters_and_rejects_key_collisions(self):
        for a, b in [("cvv=123", "cvv=456"), ("cvv=[REDACTED_CVV]", "cvv=123")]:
            for keys in [(a, b), (b, a)]:
                out, doc = self._run_pci(json.dumps({"event": dict(zip(keys, ["left", "right"]))}))
                self.assertEqual(out["status"], "invalid")
                self.assertEqual(out["redacted_lines"], [])
                self.assertTrue(CHECK.check_runtime(doc, json.dumps(dict(out, status="valid"))))
        record = {"card_cvv": "017", "cvv_attempt_count": 120, "payment_cvc_timeout_ms": 1234}
        out, _ = self._run_pci(json.dumps(record))
        self.assertEqual(json.loads(out["redacted_lines"][0]), dict(record, card_cvv="[REDACTED_CVV]"))
        self.assertEqual(out["counts"]["cvv"], 1)

    def test_pci_structured_escaped_tracks_and_csv(self):
        nested_line = json.dumps({"raw": json.dumps({"cvv": 768, "pan": "4242424242424242"})})
        out, doc = self._run_pci(nested_line)
        self.assertEqual(out["counts"], {"track1": 0, "track2": 0, "cvv": 1, "pan": 1})
        inner = json.loads(json.loads(out["redacted_lines"][0])["raw"])
        self.assertEqual(inner, {"cvv": "[REDACTED_CVV]", "pan": "****-****-****-4242"})
        self.assertTrue(CHECK.check_runtime(doc, json.dumps(dict(out, redacted_lines=[nested_line]))))

        snake_line = 'card_cvv=768 payment_cvc="482" card_security_code=914 acid=123 userid=456 noncvv=789 xsecurity_code=321'
        out_s, doc_s = self._run_pci(snake_line)
        self.assertEqual(out_s["counts"]["cvv"], 3)
        self.assertEqual(
            out_s["redacted_lines"][0],
            'card_cvv=[REDACTED_CVV] payment_cvc="[REDACTED_CVV]" card_security_code=[REDACTED_CVV] acid=123 userid=456 noncvv=789 xsecurity_code=321',
        )
        self.assertTrue(CHECK.check_runtime(doc_s, json.dumps(dict(out_s, redacted_lines=[snake_line]))))

        esc_key = '{"\\u0063vv": "768", "keep": 1}'
        ek_out, ek_doc = self._run_pci(esc_key)
        self.assertEqual(json.loads(ek_out["redacted_lines"][0]), {"cvv": "[REDACTED_CVV]", "keep": 1})
        self.assertTrue(CHECK.check_runtime(ek_doc, json.dumps(dict(ek_out, redacted_lines=[esc_key]))))

        esc_dig = '{"cvv": "\\u003768"}'
        self.assertEqual(json.loads(self._run_pci(esc_dig)[0]["redacted_lines"][0]), {"cvv": "[REDACTED_CVV]"})

        esc_trk = '{"mag": ";4242424242424242\\u003d270810112345?"}'
        et_out, _ = self._run_pci(esc_trk)
        self.assertEqual(et_out["counts"]["track2"], 1)
        self.assertEqual(json.loads(et_out["redacted_lines"][0]), {"mag": "[REDACTED_TRACK2]"})

        pref_json = 'tx1={"card": "4242\\t4242\\t4242\\t4242", "ok": true}'
        pj_out, _ = self._run_pci(pref_json)
        self.assertTrue(pj_out["redacted_lines"][0].startswith("tx1="))
        self.assertEqual(json.loads(pj_out["redacted_lines"][0][4:]), {"card": "****-****-****-4242", "ok": True})

        bracket_log = '[INFO] card: 4242424242424242, status=ok'
        self.assertEqual(self._run_pci(bracket_log)[0]["redacted_lines"][0], '[INFO] card: ****-****-****-4242, status=ok')

        trailing_zeros = json.dumps({"msg": "4242424242424242 000000000000"})
        tz_out, _ = self._run_pci(trailing_zeros)
        self.assertEqual(tz_out["counts"]["pan"], 1)
        self.assertEqual(json.loads(tz_out["redacted_lines"][0]), {"msg": "****-****-****-4242 000000000000"})

        csv_row = '1,"cvv=""768""",keep'
        cv_out, _ = self._run_pci(csv_row)
        self.assertEqual(cv_out["counts"]["cvv"], 1)
        self.assertEqual(next(csv.reader(io.StringIO(cv_out["redacted_lines"][0]), strict=True)), ["1", 'cvv="[REDACTED_CVV]"', "keep"])

        for bad_trk in (
            "tx1=;4532015112830366=28 url=/cb?ok=1",
            "swipe=%B4111111111111111^DOE/JANE url=https://pay.test/?ok=1",
        ):
            bt_out, bt_doc = self._run_pci(bad_trk)
            self.assertEqual(bt_out["status"], "invalid")
            self.assertIn("UNTERMINATED_TRACK_SENTINEL", bt_out["errors"])
            self.assertIn("[REDACTED_UNTERMINATED_TRACK]", bt_out["redacted_lines"][0])
            self.assertIn("?ok=1", bt_out["redacted_lines"][0])
            self.assertTrue(CHECK.check_runtime(bt_doc, json.dumps(dict(bt_out, redacted_lines=[bad_trk]))))

    def test_round2_embedded_json_escaped_csv_long_int_and_linear_cost(self):
        tail_line = 'tx1={"card": "4242\\t4242\\t4242\\t4242", "\\u0063vv": ["768"], "ok": true} note=demo'
        out_t, doc_t = self._run_pci(tail_line)
        self.assertEqual(out_t["counts"]["pan"], 1)
        self.assertEqual(out_t["counts"]["cvv"], 1)
        self.assertTrue(out_t["redacted_lines"][0].startswith("tx1="))
        self.assertTrue(out_t["redacted_lines"][0].endswith(" note=demo"))
        self.assertEqual(
            json.loads(out_t["redacted_lines"][0][4:-10]),
            {"card": "****-****-****-4242", "cvv": ["[REDACTED_CVV]"], "ok": True},
        )
        self.assertTrue(CHECK.check_runtime(doc_t, json.dumps(dict(out_t, redacted_lines=[tail_line]))))

        sur_line = 'tx1={"note":"KEEP\\ud800","cvv":768} note=demo'
        out_sur, _ = self._run_pci(sur_line)
        self.assertEqual(out_sur["status"], "invalid")
        self.assertEqual(out_sur["errors"], ["AMBIGUOUS_OR_UNSAFE_JSON"])
        self.assertEqual(out_sur["redacted_lines"], [])

        esc_json = 'raw="{\\"cvv\\":\\"768\\",\\"ok\\":true}" keep=1'
        out_ej, doc_ej = self._run_pci(esc_json)
        self.assertEqual(out_ej["counts"]["cvv"], 1)
        decoded_str = json.loads(out_ej["redacted_lines"][0][4:-7])
        self.assertEqual(json.loads(decoded_str), {"cvv": "[REDACTED_CVV]", "ok": True})
        self.assertTrue(CHECK.check_runtime(doc_ej, json.dumps(dict(out_ej, redacted_lines=[esc_json]))))

        esc_kv = 'msg="cvv=\\"768\\""'
        out_ekv, doc_ekv = self._run_pci(esc_kv)
        self.assertEqual(out_ekv["counts"]["cvv"], 1)
        self.assertEqual(json.loads(out_ekv["redacted_lines"][0][4:]), 'cvv="[REDACTED_CVV]"')
        self.assertTrue(CHECK.check_runtime(doc_ekv, json.dumps(dict(out_ekv, redacted_lines=[esc_kv]))))

        spaced_csv = '1, "cvv=""768""", keep'
        out_sc, doc_sc = self._run_pci(spaced_csv)
        self.assertEqual(out_sc["counts"]["cvv"], 1)
        self.assertEqual(
            next(csv.reader(io.StringIO(out_sc["redacted_lines"][0]), strict=True, skipinitialspace=True)),
            ["1", 'cvv="[REDACTED_CVV]"', "keep"],
        )
        self.assertTrue(CHECK.check_runtime(doc_sc, json.dumps(dict(out_sc, redacted_lines=[spaced_csv]))))

        single_csv = '"{""cvv"":""768"",""ok"":true}"'
        out_one, doc_one = self._run_pci(single_csv)
        self.assertEqual(out_one["counts"]["cvv"], 1)
        cell_one = next(csv.reader(io.StringIO(out_one["redacted_lines"][0]), strict=True))[0]
        self.assertEqual(json.loads(cell_one), {"cvv": "[REDACTED_CVV]", "ok": True})
        self.assertTrue(CHECK.check_runtime(doc_one, json.dumps(dict(out_one, redacted_lines=[single_csv]))))

        big_int = '{"pad":' + ("9" * 4301) + ',"\\u0063vv":"768"}'
        out_bi, doc_bi = self._run_pci(big_int)
        self.assertEqual(out_bi["status"], "invalid")
        self.assertEqual(out_bi["errors"], ["AMBIGUOUS_OR_UNSAFE_JSON"])
        self.assertEqual(out_bi["redacted_lines"], [])
        self.assertTrue(CHECK.check_runtime(doc_bi, json.dumps(dict(out_bi, status="valid", redacted_lines=[big_int], errors=[]))))

        nested_cvv = '{"cvv": {"value": "768", "retry_count": 300}, "payment_cvc": [{"value": 615}]}'
        out_nc, doc_nc = self._run_pci(nested_cvv)
        self.assertEqual(out_nc["counts"]["cvv"], 2)
        self.assertEqual(
            json.loads(out_nc["redacted_lines"][0]),
            {"cvv": {"value": "[REDACTED_CVV]", "retry_count": 300}, "payment_cvc": [{"value": "[REDACTED_CVV]"}]},
        )
        self.assertTrue(CHECK.check_runtime(doc_nc, json.dumps(dict(out_nc, redacted_lines=[nested_cvv]))))

        noisy = "a" + (" {x}" * 5000)
        t0 = time.monotonic()
        out_noisy, _ = self._run_pci(noisy)
        self.assertLess(time.monotonic() - t0, 1.0)
        self.assertEqual(out_noisy["redacted_lines"][0], noisy)

        two_pans = "4242 4242 4242 4242 4242 4242 4242 4242"
        out_tp, _ = self._run_pci(two_pans)
        self.assertEqual(out_tp["counts"]["pan"], 2)
        self.assertEqual(out_tp["redacted_lines"][0], "****-****-****-4242 ****-****-****-4242")

        task_log = "TASK: payment_auth card=4242424242424242 cvv=768"
        out_tl, _ = self._run_pci(task_log)
        self.assertEqual(out_tl["counts"]["pan"], 1)
        self.assertEqual(out_tl["counts"]["cvv"], 1)
        self.assertEqual(out_tl["redacted_lines"][0], "TASK: payment_auth card=****-****-****-4242 cvv=[REDACTED_CVV]")


    def test_mixed_fields_preserve_code_context(self):
        for line,count in [
            (r'cvv="768\n"', 1), (r'card_cvc="\u003768"', 1), (r'cid="\"768\""', 1),
            ('cvv={"value":"768"}', 1), ('payment_cvc=["615","741"]', 2),
            ('{"cvv":{"count":768,"ms":415,"request_count":777,"delay_ms":888}}', 2),
            (json.dumps({"cvv":json.dumps({"value":"768"})}), 1),
            (json.dumps({json.dumps({"cvv":{"value":768}}):"abc"}), 1),
            (r'tx|{"\u0063vv":"768"}', 1), ('req=({"cvv":{"value":"768"}})', 1),
        ]:
            with self.subTest(line=line):
                out, doc = self._run_pci(line)
                self.assertEqual(out["status"], "valid")
                self.assertEqual(out["counts"]["cvv"], count)
                masked = out["redacted_lines"][0]
                self.assertEqual(masked.count("[REDACTED_CVV]"), count)
                if "delay_ms" in line:
                    self.assertEqual(json.loads(masked)["cvv"]["delay_ms"], 888)
                    self.assertEqual(json.loads(masked)["cvv"]["request_count"], 777)
                self.assertTrue(CHECK._pci_output_has_leak([line]))
                self.assertTrue(CHECK.check_runtime(doc, json.dumps(dict(out, redacted_lines=[line]))))

    def test_quoted_csv_boundaries_and_json_precedence(self):
        for label in ["1", "[INFO]", "{tag}", "[42]"]:
            for padding in ["", " ", "\t"]:
                line = label + ', ' + '"{""cvv"":{""value"":""768""}}"' + padding + ', alpha'
                with self.subTest(label=label, padding=padding):
                    out, _ = self._run_pci(line)
                    cells = next(csv.reader(out["redacted_lines"], strict=True))
                    self.assertEqual(cells[0::2], [label, "alpha"])
                    self.assertEqual(json.loads(cells[1]), {"cvv":{"value":"[REDACTED_CVV]"}})
                    self.assertTrue(CHECK._pci_output_has_leak([line]))
        self.assertEqual(self._run_pci('[1,"a",3]')[0]["redacted_lines"], ['[1,"a",3]'])
        self.assertEqual(self._run_pci('1,"{""cvv"":123,""cvv"":456}" ,a')[0]["redacted_lines"], [])

    def test_grouped_card_boundaries(self):
        for prefix in ["cid=", "record 1700000001 ", "ref 2 ", "batch 17-"]:
            for sep in [" ", "-"]:
                line = prefix + sep.join(["4242"] * 4)
                out, _ = self._run_pci(line)
                self.assertEqual(out["counts"]["pan"], 1)
                self.assertTrue(out["redacted_lines"][0].endswith("****-****-****-4242"))
                self.assertNotIn("4242" + sep, out["redacted_lines"][0])
        self.assertTrue(CHECK._pci_output_has_leak(["****-****-****-4242-4242-4242-4242"]))

    def test_shared_span_budget_and_large_fields(self):
        for line in ['row,"' + 'q' * (csv.field_size_limit() + 1) + '",end',
                     'event=' + '[1, ' * 40 + 'pending']:
            with self.subTest(size=len(line)):
                out, _ = self._run_pci(line)
                self.assertEqual(out["errors"], ["AMBIGUOUS_OR_UNSAFE_JSON"])
                self.assertEqual(out["redacted_lines"], [])
        text = "item=[1, pending"
        self.assertEqual(self._run_pci(text)[0]["redacted_lines"], [text])

    def test_container_depth_and_nonfinite_arrays(self):
        for value in ['"ok"', '1']:
            for depth in (63, 64, 65):
                line = '{"a":' * depth + value + '}' * depth
                out, _ = self._run_pci(line)
                self.assertEqual(out["redacted_lines"], [line] if depth <= 64 else [])
        for line in ["[NaN]", "[Infinity]", '[NaN,{"cvv":123}]']:
            self.assertEqual(self._run_pci(line)[0]["redacted_lines"], [])


if __name__ == "__main__":
    unittest.main()
