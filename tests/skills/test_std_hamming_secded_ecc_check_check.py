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

            # 5. NWS Wind Chill (T=0 F, V=15 mph -> -19.40 F) and Heat Index (T=90 F, RH=70% -> 105.51 F)
            wc = render._t_hi_wc('{"temp_f":0,"wind_mph":15}')
            self.assertTrue(wc["wind_chill_applicable"])
            self.assertAlmostEqual(wc["wind_chill_f"], -19.40, places=1)
            hi = render._t_hi_wc('{"temp_f":90,"rh_pct":70}')
            self.assertTrue(hi["heat_index_applicable"])
            self.assertAlmostEqual(hi["heat_index_f"], 105.92, places=1)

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
        self.assertEqual(len(mf["fulfills"]), 16)
        dev = self._load("dev.jsonl")
        held = self._load("heldout.jsonl")
        dev_in = {c["input"].strip() for c in dev}
        held_in = {c["input"].strip() for c in held}
        self.assertEqual(len(dev_in), len(dev))
        self.assertEqual(len(held_in), len(held))
        self.assertTrue(dev_in.isdisjoint(held_in))
        self.assertEqual({c["task_id"] for c in dev}, set(mf["fulfills"]))
        self.assertEqual({c["task_id"] for c in held}, set(mf["fulfills"]))


if __name__ == "__main__":
    unittest.main()
