import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-hamming-secded-ecc-check"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TestSuite18EngineeringPhysicsStandards(unittest.TestCase):
    def _load(self, name: str) -> list[dict]:
        return [json.loads(ln) for ln in (SKILL_DIR / "evals" / name).read_text(encoding="utf-8").splitlines() if ln.strip()]

    def test_all_cases_cli_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            for split in ("dev.jsonl", "heldout.jsonl"):
                for case in self._load(split):
                    env_file = tdp / f"{case['id']}.env"
                    env_file.write_text(f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n", encoding="utf-8")
                    r = _run([sys.executable, str(RENDER), "--input", str(env_file)])
                    self.assertEqual(r.returncode, 0, f"{case['id']}: {r.stdout} {r.stderr}")
                    out_file = tdp / f"{case['id']}.out"
                    out_file.write_text(r.stdout, encoding="utf-8")
                    case_file = tdp / f"{case['id']}.case.json"
                    case_file.write_text(json.dumps(case), encoding="utf-8")
                    for mode in ("runtime", "grade"):
                        c = _run([sys.executable, str(CHECK), mode, "--case", str(case_file), "--output", str(out_file)])
                        self.assertEqual(c.returncode, 0, f"{case['id']} {mode}: {c.stdout}")

    def test_published_reference_vectors(self) -> None:
        sys.path.insert(0, str(SKILL_DIR / "scripts"))
        try:
            import render  # type: ignore

            # 1. SECDED round-trip: encode, single-bit flip repair, double-bit detection
            enc = render._t_hamming('{"hamming_mode":"encode","data_bits":"1011"}')
            cw = enc["codeword"]
            dec0 = render._t_hamming(json.dumps({"hamming_mode": "decode", "codeword": cw}))
            self.assertEqual(dec0["error_class"], "no_error")
            self.assertEqual(dec0["corrected_data"], "1011")
            # flip bit 5
            f1 = cw[:5] + ("1" if cw[5] == "0" else "0") + cw[6:]
            dec1 = render._t_hamming(json.dumps({"hamming_mode": "decode", "codeword": f1}))
            self.assertEqual(dec1["error_class"], "single_bit_corrected")
            self.assertEqual(dec1["flipped_bit_index"], 5)
            self.assertEqual(dec1["corrected_data"], "1011")
            # flip bits 2 and 5
            f2 = list(cw)
            f2[2] = "1" if f2[2] == "0" else "0"
            f2[5] = "1" if f2[5] == "0" else "0"
            dec2 = render._t_hamming(json.dumps({"hamming_mode": "decode", "codeword": "".join(f2)}))
            self.assertEqual(dec2["error_class"], "double_bit_error")
            self.assertIsNone(dec2["corrected_data"])

            # 2. SI/IEC prefix parsing
            si = render._t_si_units('{"si_units":["4.5 kHz","16 MiB"]}')
            self.assertEqual(si["status"], "valid")
            self.assertEqual(si["items"][0]["base_value"], "4500")
            self.assertEqual(si["items"][1]["base_value"], "16777216")

            # 3. Excel 1900 fictional leap day serial 60 & 1904 1462-day offset
            e60 = render._t_excel_date('{"excel_epoch":1900,"serial":60}')
            self.assertEqual(e60["iso"], "1900-02-29")
            self.assertTrue(e60["fictional_1900_leap_day"])
            e1900 = render._t_excel_date('{"excel_epoch":1900,"iso":"2023-01-01"}')
            e1904 = render._t_excel_date('{"excel_epoch":1904,"iso":"2023-01-01"}')
            self.assertEqual(e1900["serial"] - e1904["serial"], 1462.0)

            # 4. Exact percentage/ratio/bps conservation
            pc = render._t_pct('{"rates":["12.5%","0.125","1250 bps"]}')
            self.assertEqual(pc["status"], "valid")
            for item in pc["rates"]:
                self.assertEqual(item["ratio"], "0.125")
                self.assertEqual(item["percent"], "12.5")
                self.assertEqual(item["bps"], "1250")

            # 6. Exact FFT Hann window coherent gain = 0.5, ENBW = 1.5
            ff = render._t_fft('{"sample_rate_hz":48000,"fft_size":1024,"window":"hann","tones_hz":[1500]}')
            self.assertAlmostEqual(ff["coherent_gain"], 0.5, places=6)
            self.assertAlmostEqual(ff["enbw_bins"], 1.5, places=6)
        finally:
            sys.path.pop(0)

    def test_runtime_rejects_tampering_and_bad_envelopes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            case = self._load("dev.jsonl")[0]
            cf = tdp / "c.json"
            cf.write_text(json.dumps(case), encoding="utf-8")
            bad = dict(case["expected"])
            bad["codeword_len"] = 99
            of = tdp / "bad.json"
            of.write_text(json.dumps(bad), encoding="utf-8")
            c = _run([sys.executable, str(CHECK), "runtime", "--case", str(cf), "--output", str(of)])
            self.assertNotEqual(c.returncode, 0)
            for raw_bad in (
                case["input"],
                f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\nEND_DOC\n",
                f"TASK: std-si-prefix-unit-parse\nBEGIN_DOC\n{case['input']}\nEND_DOC\n",
            ):
                ef = tdp / "bad.env"
                ef.write_text(raw_bad, encoding="utf-8")
                r = _run([sys.executable, str(RENDER), "--input", str(ef)])
                self.assertNotEqual(r.returncode, 0)

    def test_splits_disjoint_and_manifest_complete(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(mf["fulfills"]), 8)
        dev = self._load("dev.jsonl")
        held = self._load("heldout.jsonl")
        dev_in = {c["input"].strip() for c in dev}
        held_in = {c["input"].strip() for c in held}
        self.assertEqual(len(dev_in), len(dev))
        self.assertEqual(len(held_in), len(held))
        self.assertTrue(dev_in.isdisjoint(held_in))
        self.assertEqual({c["task_id"] for c in dev}, set(mf["fulfills"]))
        self.assertEqual({c["task_id"] for c in held}, set(mf["fulfills"]))

    def _verify(self, task, raw, status):
        if not isinstance(raw, str):
            raw = json.dumps(raw)
        with tempfile.TemporaryDirectory() as td:
            source, case, answer = [Path(td) / f for f in ("source", "case", "answer")]
            source.write_text(f"TASK: {task}\nBEGIN_DOC\n{raw}\nEND_DOC\n", encoding="utf-8")
            case.write_text(json.dumps({"input": raw}), encoding="utf-8")
            cmd = [sys.executable, str(CHECK), "runtime", "--case", str(case), "--output", str(answer)]
            r = _run([sys.executable, str(RENDER), "--input", str(source)])
            self.assertEqual(r.returncode, 0, r.stdout)
            obj = json.loads(r.stdout)
            self.assertEqual(obj["status"], status)
            answer.write_text(r.stdout, encoding="utf-8")
            self.assertEqual(_run(cmd).returncode, 0)
            bad = dict(obj, status="valid" if status != "valid" else "invalid")
            answer.write_text(json.dumps(bad), encoding="utf-8")
            self.assertNotEqual(_run(cmd).returncode, 0)
            return obj


    def test_exact_decimals_and_invalid_grouping(self):
        from fractions import Fraction
        q = "std-fixed-point-qformat-convert"
        data = self._verify(q, {"q_m": 1, "q_n": 63, "raw_int": 1}, "valid")
        self.assertEqual(Fraction(data["real_value"]), Fraction(1, 2**63))
        data = self._verify(q, '{"q_m":3,"q_n":0,"value":0.50000000000000000001}', "valid")
        self.assertEqual(data["raw_int"], 1)
        digits = "12345678901234567890123456789123456789"
        for task, key, item, field, sub, expected in [
            ("std-percentage-ratio-normalize", "rates", digits + " bp", "rates", "bps", digits),
            ("std-scientific-eng-num-normalize", "num_strings", digits, "values", "canonical", digits),
            ("std-si-prefix-unit-parse", "si_units", digits + " kHz", "items", "base_value", digits + "000"),
        ]:
            self.assertEqual(self._verify(task, {key: [item]}, "valid")[field][0][sub], expected)
        for bad in ("1__2", "1 2", "1e10000"):
            self._verify("std-scientific-eng-num-normalize", {"num_strings": [bad]}, "invalid")
        for bad in ("1e309 Hz", "1e-400 Hz"):
            self._verify("std-si-prefix-unit-parse", {"si_units": [bad]}, "invalid")

    def test_last_excel_day_and_midnight_carry(self):
        for epoch, last in [(1900, 2958465), (1904, 2957003)]:
            for offset in [1, 0.99999999]:
                self._verify("std-excel-serial-date-convert", {"excel_epoch": epoch, "serial": last + offset}, "invalid")
            data = self._verify("std-excel-serial-date-convert", {"excel_epoch": epoch, "serial": last}, "valid")
            self.assertEqual(data["iso"], "9999-12-31")

    def test_boundaries(self):
        task = "std-signal-fft-bin-nyquist-calc"
        data = self._verify(task, {"sample_rate_hz": 700, "fft_size": 7, "tones_hz": [350]}, "valid")
        self.assertEqual(data["tones"][0]["nearest_bin"], 3)
        self._verify(task, {"sample_rate_hz": 5e-324, "fft_size": 4}, "invalid")
        self._verify("std-hamming-secded-ecc-check", {"hamming_mode": "encode", "data_bits": "1", "codeword": "0000"}, "invalid")
        self._verify("std-conduction-convection-rvalue", {"geometry": "planar", "t_in_c": 10, "t_out_c": 20,
                                                          "layers": [[1e300, 1e-100]]}, "invalid")

    def test_missing_duplicate_and_conflicting_task_cues(self):
        with tempfile.TemporaryDirectory() as td:
            source, case, answer = [Path(td) / f for f in ("source", "case", "answer")]
            task = "std-percentage-ratio-normalize"
            for raw in ("{}", '{"rates":[],"rates":[]}', '{"rates":[],"serial":1,"excel_epoch":1904}'):
                source.write_text(f"TASK: {task}\nBEGIN_DOC\n{raw}\nEND_DOC\n", encoding="utf-8")
                case.write_text(json.dumps({"input": raw}), encoding="utf-8")
                answer.write_text(json.dumps({"task_id": task, "status": "needs_more_data", "error": "EMPTY_RATE_LIST"}), encoding="utf-8")
                self.assertNotEqual(_run([sys.executable, str(RENDER), "--input", str(source)]).returncode, 0)
                cmd = [sys.executable, str(CHECK), "runtime", "--case", str(case), "--output", str(answer)]
                self.assertNotEqual(_run(cmd).returncode, 0)


if __name__ == "__main__":
    unittest.main()
