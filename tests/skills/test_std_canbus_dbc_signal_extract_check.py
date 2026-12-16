from __future__ import annotations

import importlib.util
import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "std-canbus-dbc-signal-extract"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s37_render_test", SKILL / "scripts" / "render.py")
CHECK = _load("s37_check_test", SKILL / "scripts" / "check.py")


class TestStdCanbusDbcSignalExtract(unittest.TestCase):
    def _rt(self, tid: str, payload: dict) -> dict:
        req = json.dumps({"task_id": tid, "input": payload}, ensure_ascii=False)
        out = RENDER.render(req)
        parsed = json.loads(out)
        case = {"id": "unit", "input": json.dumps(payload, ensure_ascii=False), "expected": parsed}
        ok_rt, msg_rt = CHECK.check_output("runtime", case, out)
        self.assertTrue(ok_rt, f"rt {tid}: {msg_rt}")
        ok_gr, msg_gr = CHECK.check_output("grade", case, out)
        self.assertTrue(ok_gr, f"gr {tid}: {msg_gr}")
        return parsed

    def test_all_eval_rows_roundtrip(self) -> None:
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        tasks = set(manifest["fulfills"])
        self.assertEqual(len(tasks), 4)
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [
                json.loads(line)
                for line in (SKILL / "evals" / split).read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertGreater(len(rows), 0)
            for row in rows:
                exp = row["expected"]
                tid = exp["task_id"]
                self.assertIn(tid, tasks)
                req = json.dumps({"task_id": tid, "input": json.loads(row["input"])}, ensure_ascii=False)
                out = RENDER.render(req)
                self.assertEqual(json.loads(out), exp, f"{split} {row['id']}")
                ok_rt, msg_rt = CHECK.check_output("runtime", row, out)
                self.assertTrue(ok_rt, f"{split} {row['id']} rt: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_output("grade", row, out)
                self.assertTrue(ok_gr, f"{split} {row['id']} gr: {msg_gr}")

    def test_modbus_float32_matches_struct(self) -> None:
        vals = [0.0, 1.0, -1.0, 12.5, -42.25, 3.141593, 1e-10, 1e10, 1e-40]
        for v in vals:
            raw = struct.pack(">f", v)
            got_r = RENDER._decode_f32_be(raw)
            got_c = CHECK._f32(raw)
            ref = struct.unpack(">f", raw)[0]
            self.assertEqual(got_r, ref)
            self.assertEqual(got_c, ref)

    def test_can_dbc_intel_and_motorola_signed_unsigned(self) -> None:
        res = self._rt(
            "std-canbus-dbc-signal-extract",
            {
                "can_dbc": {
                    "dbc_text": 'BO_ 100 TEST: 4 ECU\n SG_ A : 0|16@1+ (1,0) [0|65535] "" X\n SG_ B : 23|16@0- (1,0) [-32768|32767] "" X\n',
                    "frame": {"can_id": 100, "data_hex": "3412FFFE"},
                }
            },
        )
        self.assertEqual(res["signals"]["A"]["raw"], 0x1234)
        self.assertEqual(res["signals"]["B"]["raw"], -2)

    def test_rss_timezone(self) -> None:
        rss = self._rt(
            "std-rss2-rfc822-date-fix",
            {
                "rss2_fix": {
                    "xml_text": "<rss version='2.0'><channel><item><title>A</title><pubDate>01 Jan 26 00:00:00 EST</pubDate></item></channel></rss>"
                }
            },
        )
        self.assertEqual(rss["items"][0]["pub_date_utc"], "2026-01-01T05:00:00Z")

    def test_decoded_dump_rejects_duplicate_fields_and_nonfinite_values(self):
        line = 'SG_ Gauge : 0|8@1+ (1,0) [0|255] "unit" B\n'
        for body in (line*2, line.replace("(1,","(1e308,"), line.replace("[0|","[999|")):
            spec = {"dbc_text":"BO_ 100 A: 1 B\n"+body,"frame":{"can_id":100,"data_hex":"FF"}}
            self.assertEqual(self._rt("std-canbus-dbc-signal-extract", {"can_dbc":spec})["status"], "invalid")

    def test_register_dump_scales_before_rounding(self):
        spec = dict(base_address=0,function_code="04",registers_hex="33D6BF95",
                    map=[dict(name="x",address=0,dtype="float32",scale=1000000)])
        def parse(o):
            return self._rt("std-modbus-register-map-extract", {"modbus_reg":o})
        self.assertEqual(parse(spec)["values"]["x"]["scaled"], 0.1)
        for change in (dict(function_code="01"), dict(base_address=65535)):
            self.assertEqual(parse(dict(spec,**change))["status"],"invalid")

    def test_xspf_utf8_and_encoded_separators(self):
        def read(loc):
            body = f"<playlist version='1' xmlns='http://xspf.org/ns/0/'><trackList><track><location>{loc}</location></track></trackList></playlist>"
            return self._rt("std-xspf-playlist-xml-validate",
                            {"xspf_lint":dict(xml_text=body,media_files=["été 1.flac"])})
        self.assertTrue(read("%C3%A9t%C3%A9%201.flac")["compliant"])
        for path in ("%2e%2e/song", "a%2Fb", "%FF", "%00", "%Z0"):
            self.assertIsNone(read(path)["tracks"][0]["location"])

    def test_rss_invalid_or_duplicate_fields(self):
        good = "<pubDate>1 Jan 2020 10:00 UTC</pubDate>"
        for body in (good*2, good+"<title>&#xD800;</title>",
                     "<pubDate>31 Dec 9999 23:59 -0500</pubDate>"):
            xt = f"<rss version='2.0'><channel><item>{body}</item></channel></rss>"
            self.assertEqual(self._rt("std-rss2-rfc822-date-fix",{"rss2_fix":{"xml_text":xt}})["status"],"invalid")

    def test_mutations_and_malformed_rejected(self) -> None:
        rows = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows:
            exp = row["expected"]
            mut = dict(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
            self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])

        for bad in (
            "nope",
            json.dumps({"task_id": "bad", "input": {}}),
            '{"task_id":"std-canbus-dbc-signal-extract","input":{"x":NaN}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad)


if __name__ == "__main__":
    unittest.main()
