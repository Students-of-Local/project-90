import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-aba-routing-check-digit"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("s10_test_" + name, SCRIPTS / f"{name}.py")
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


class TestSuite10Contract(unittest.TestCase):
    def test_bad_percent_is_a_record_error(self):
        tid = "std-doi-syntax-normalize"
        raw = "DOI_NORM\n10.9001/part%ﬀa\n10.9001/x%fﬀ\n10.9001/%c3%a9"
        text = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
        rows = json.loads(text)["records"]
        self.assertEqual([r["error"] for r in rows], ["INVALID_DOI_SYNTAX"] * 2 + [None])
        self.assertEqual(rows[2]["suffix"], "é")
        self.assertEqual(CHECK.check_runtime(raw, text), [])

    def test_wrong_route_cannot_guess_needs_more_data(self):
        fake = json.dumps(dict(task_id="std-imo-ship-number-check", records=[],
                               status="needs_more_data", errors=["NO_IMO_NUMBERS"]))
        for raw in ("# export\nABA_ROUTING\n021000021", "# comment", "UNKNOWN\nvalue", ""):
            self.assertTrue(CHECK.check_runtime(raw, fake))
        self.assertEqual(CHECK.check_runtime("# export\nIMO_SHIP\n# none", fake), [])

    def test_gs_at_record_edges_is_data(self):
        for template, expected in (("{}0109506000134352", "invalid"), ("0109506000134352{}", "invalid"),
                                   ("10HI{}21OK", "valid"), ("{}", "invalid")):
            for separator in ("\x1d", "<GS>"):
                line = template.format(separator)
                doc = "GS1_128\n" + line
                text = RENDER.render(f"TASK: std-gs1-128-ai-parse\nBEGIN_DOC\n{doc}\nEND_DOC")
                result = json.loads(text)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["records"][0]["raw"], line)
                self.assertEqual(CHECK.check_runtime(doc, text), [])

    def test_malformed_utf8_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "raw"
            path.write_bytes(b"\xff\xfe")
            result = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--input", str(path)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(result.stdout.startswith("FIX:"))
            self.assertEqual(result.stderr, "")

    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-aba-routing-check-digit")
        self.assertEqual(len(MANIFEST["fulfills"]), 16)
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])
        probes = MANIFEST["verification"]["honesty_probes"]
        self.assertEqual(len(probes), 2)
        p0 = json.loads(RENDER.render(probes[0]))
        p1 = json.loads(RENDER.render(probes[1]))
        self.assertEqual(p0["task_id"], "std-aba-routing-check-digit")
        self.assertEqual(p1["task_id"], "std-imo-ship-number-check")
        self.assertNotEqual(p0, p1)

    def test_splits_disjoint_and_zero_proxies(self):
        self.assertEqual(len(DEV), 48)
        self.assertEqual(len(HELDOUT), 80)
        for batch, count in ((HELDOUT[:48], 3), (HELDOUT[48:], 2)):
            for tid in MANIFEST["fulfills"]:
                rows = [x for x in batch if x["expected"]["task_id"] == tid]
                self.assertEqual(len(rows), count)
                statuses = {x["expected"]["status"] for x in rows}
                self.assertEqual(statuses, {"valid", "invalid", "needs_more_data"} if count == 3 else {"valid", "invalid"})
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
        for bad in (
            "",
            "TASK: bogus\nBEGIN_DOC\nx\nEND_DOC",
            "TASK: std-aba-routing-check-digit\nBEGIN_DOC\nABA_ROUTING\n021000021\nEND_DOC\nextra\nEND_DOC",
        ):
            with self.assertRaises(RENDER.EnvelopeError) as ctx:
                RENDER.render(bad)
            self.assertTrue(str(ctx.exception).startswith("FIX:"))

    def test_canonical_real_world_vectors(self):
        def run_both(tid: str, raw: str) -> dict:
            out = RENDER.render(f"TASK: {tid}\nBEGIN_DOC\n{raw}\nEND_DOC")
            self.assertEqual(CHECK.check_runtime(raw, out), [], f"Disagreement on {tid}")
            return json.loads(out)

        # IBM & Apple OpenFIGI + Apple/MSFT CUSIP + Accenture CINS
        figi = run_both("std-figi-openfigi-check-digit", "OPENFIGI_ID\nBBG000BLNNH6\nBBG000B9XRY4")
        self.assertEqual(figi["status"], "valid")
        cusip = run_both("std-cusip-cins-check-digit", "CUSIP_CINS\n037833100\n594918104\nG1151C101")
        self.assertEqual(cusip["status"], "valid")
        self.assertEqual([r["kind"] for r in cusip["records"]], ["CUSIP", "CUSIP", "CINS"])

        # Official V-ISAN + ISWC + ISNI
        isan = run_both("std-isan-eidr-validate", "ISAN_EIDR\nISAN 0000-0001-8947-0000-8-0000-0000-D")
        self.assertEqual(isan["status"], "valid")
        self.assertEqual(isan["records"][0]["kind"], "V-ISAN")
        iswc = run_both("std-iswc-iso15707-check", "ISWC_CODE\nT-034.524.680-1")
        self.assertEqual(iswc["status"], "valid")
        isni = run_both("std-isni-check-digit", "ISNI_ID\n000000012146438X")
        self.assertEqual(isni["status"], "valid")

        # UPC-A <-> UPC-E lossless roundtrip
        upc = run_both("std-upca-upce-expand-check", "UPC_CODEC\n042100005264\n04252614")
        self.assertEqual(upc["records"][0]["upce"], "04252614")
        self.assertEqual(upc["records"][1]["upca"], "042100005264")

        # ATO ABN & ASIC ACN
        au = run_both("std-au-abn-acn-tfn-check", "AU_ABN_ACN\n51 824 753 556\n004 085 616")
        self.assertEqual(au["status"], "valid")
        self.assertEqual([r["kind"] for r in au["records"]], ["ABN", "ACN"])

        # Preflight regressions: digit FIGI prefix, non-ASCII ß lookalike, DOI query/fragment/encoding, non-str task_id
        for bad_figi in ("4BG12X3ZW013", "55G12X3ZW015", "B4G12X3ZW011"):
            r = run_both("std-figi-openfigi-check-digit", f"OPENFIGI_ID\n{bad_figi}")
            self.assertEqual(r["status"], "invalid", bad_figi)
        bic_nonascii = run_both("std-bic-swift-iso9362-parse", "SWIFT_BIC\nßBCDEFF")
        self.assertEqual(bic_nonascii["status"], "invalid")
        doi_res = run_both(
            "std-doi-syntax-normalize",
            "DOI_NORM\nhttps://doi.org/10.9988/ch%231\nhttps://dx.doi.org/10.9988/item?ref=abc#top\ndoi:10.9988/ab%25cd\nhttps://doi.org/10.9988/caf%C3%A9\nhttps://doi.org/10.9988/part%3Fkey",
        )
        self.assertEqual(doi_res["status"], "valid")
        self.assertEqual([x["resolver_url"] for x in doi_res["records"]], [
            "https://doi.org/10.9988/ch%231",
            "https://doi.org/10.9988/item",
            "https://doi.org/10.9988/ab%25cd",
            "https://doi.org/10.9988/caf%C3%A9",
            "https://doi.org/10.9988/part%3Fkey",
        ])
        self.assertTrue(CHECK.check_runtime("ABA_ROUTING\n021000021", '{"task_id":[]}'))


if __name__ == "__main__":
    unittest.main()
