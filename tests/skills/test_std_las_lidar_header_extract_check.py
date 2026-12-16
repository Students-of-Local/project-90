from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "std-las-lidar-header-extract"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s36_render_test", SKILL / "scripts" / "render.py")
CHECK = _load("s36_check_test", SKILL / "scripts" / "check.py")


class TestStdLasLidarHeaderExtract(unittest.TestCase):
    def _rt(self, tid: str, payload: dict) -> dict:
        req = json.dumps({"task_id": tid, "input": payload}, ensure_ascii=False)
        out = RENDER.render(req)
        parsed = json.loads(out)
        case = {"id": "unit", "input": json.dumps(payload, ensure_ascii=False)}
        ok_rt, msg_rt = CHECK.check_output("runtime", case, out)
        self.assertTrue(ok_rt, f"rt {tid}: {msg_rt}")
        ok_gr, msg_gr = CHECK.check_output("grade", case, out)
        self.assertTrue(ok_gr, f"gr {tid}: {msg_gr}")
        return parsed

    def test_modal_operations_at_current_point(self):
        tid = "std-gerber-rs274x-drill-extract"
        header = "%FSLAX24Y24*%\n%MOMM*%\n%ADD10C,0.25*%\n"

        def run(body):
            return self._rt(tid, {"gerber_drill": {"gerber_text": header + body + "\nM02*"}})

        expected = {"task_id": tid, "status": "valid", "aperture_count": 1,
                    "board_width_mm": 3.0, "board_height_mm": 4.0, "min_aperture_mm": 0.25,
                    "gerber_units": "MM", "draw_count": 3, "flash_count": 2,
                    "drill_hits_by_tool": {}, "min_drill_mm": None, "total_drill_hits": 0}
        self.assertEqual(run("D10*\nX10000Y20000D02*\nD03*\nD01*\nD02*\nX40000D01*\nY-20000D01*\nD03*"), expected)
        self.assertEqual(run("D02*")["status"], "valid")
        for op in ("D01*", "D03*"):
            self.assertEqual(run("D02*\n" + op)["error"], "NO_ACTIVE_APERTURE")
        self.assertEqual(run("D11*\nD02*")["error"], "UNKNOWN_APERTURE")
        self.assertEqual(run("D10*\nX1000000D03*")["error"], "BAD_GERBER_FORMAT")

    def test_las_json_exponent_overflow(self):
        tid = "std-las-lidar-header-extract"
        doc = ('{"las_header":{"version":"1.4","point_format":7,"point_record_length":36,'
               '"scale":[VALUE,1,1],"offset":[0,0,0],"min_xyz":[0,0,0],"max_xyz":[1,1,1]}}')
        expected = {"task_id": tid, "status": "invalid", "error": "BAD_LAS_HEADER"}
        for number in ("1e309", "-1E+999"):
            raw = doc.replace("VALUE", number)
            req = '{"task_id":"' + tid + '","input":' + raw + '}'
            out = RENDER.render(req)
            self.assertEqual(json.loads(out), expected)
            self.assertEqual(RENDER.compute_for_input(tid, raw), expected)
            for mode in ("runtime", "grade"):
                self.assertTrue(CHECK.check_output(mode, {"input": raw, "expected": expected}, out)[0])
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.assertRaises(ValueError):
                RENDER.render(req.replace(number, token))

    def test_xml_comments_and_fragment_whitespace(self):
        tid = "std-svg-path-viewbox-extract"
        for prefix, local in ((" ", True), ("&#9;", True), ("&#xA0;", False), ("&#x2003;", False)):
            text = f'<!----><svg><!----><use href="{prefix}#shape"/></svg><!---->'
            actual = self._rt(tid, {"svg_audit": {"xml_text": text}})
            self.assertEqual(actual["safe"], local)
            self.assertEqual(actual["security_flags"], [] if local else ["UNSAFE_EXTERNAL_HREF"])
        for invalid in ("<!--x--y-->", "<!--x--->", "<!--"):
            self.assertEqual(self._rt(tid, {"svg_audit": {"xml_text": invalid + "<svg/>"}})["error"], "BAD_SVG")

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

    def test_las_midi_svg_gerber_core(self) -> None:
        las = self._rt(
            "std-las-lidar-header-extract",
            {
                "las_header": {
                    "version": "1.4",
                    "point_format": 6,
                    "point_record_length": 30,
                    "legacy_point_count": 5,
                    "extended_point_count": 100,
                    "scale": [0.01, 0.01, 0.01],
                    "offset": [0, 0, 0],
                    "min_xyz": [0, 0, 0],
                    "max_xyz": [10, 20, 30],
                }
            },
        )
        self.assertFalse(las["compliant"])
        self.assertIn("LEGACY_COUNT_NONZERO_FOR_PDRF6_PLUS", las["issues"])

        midi = self._rt(
            "std-midi-smf-track-event-extract",
            {
                "midi_smf": {
                    "ppqn": 480,
                    "events": [
                        {"tick": 0, "type": "set_tempo", "us_per_quarter": 500000},
                        {"tick": 0, "type": "note_on", "channel": 0, "note": 60, "velocity": 80},
                        {"tick": 240, "type": "note_on", "channel": 0, "note": 60, "velocity": 0},
                    ],
                }
            },
        )
        self.assertEqual(midi["matched_notes"], 1)
        self.assertEqual(midi["tempos"][0]["bpm"], 120.0)

        svg = self._rt(
            "std-svg-path-viewbox-extract",
            {"svg_audit": {"xml_text": "<svg viewBox='0 0 10 10'><path d='M0 0' fill='#AbC'/><script/></svg>"}},
        )
        self.assertEqual(svg["colors"], ["#aabbcc"])
        self.assertFalse(svg["safe"])

        gb = self._rt(
            "std-gerber-rs274x-drill-extract",
            {
                "gerber_drill": {
                    "gerber_text": "%FSLAX24Y24*%\n%MOIN*%\n%ADD10C,0.010*%\nD10*\nX000000Y000000D02*\nX010000Y020000D01*\nM02*\n"
                }
            },
        )
        self.assertEqual(gb["board_width_mm"], 25.4)
        self.assertEqual(gb["board_height_mm"], 50.8)

    def test_las_fields_have_finite_bounded_values(self):
        spec = dict(version="1.4", point_format=7, point_record_length=36,
                    scale=[0.01]*3, offset=[0]*3, min_xyz=[0]*3, max_xyz=[20]*3)
        for change in (dict(offset=[10**350,0,0]), dict(point_record_length=65536),
                       dict(extended_point_count=2**64), dict(legacy_point_count=2**32),
                       dict(min_xyz=[-1e308]*3, max_xyz=[1e308]*3)):
            out = self._rt("std-las-lidar-header-extract", {"las_header":dict(spec,**change)})
            self.assertEqual(out["status"], "invalid")

    def test_midi_maximum_delta_and_velocity_zero(self):
        on = dict(type="note_on", tick=0, channel=4, note=67, velocity=22)
        def track(delta):
            events = [on, dict(on,tick=delta,velocity=0)]
            return self._rt("std-midi-smf-track-event-extract", {"midi_smf":{"ppqn":48,"events":events}})
        self.assertEqual(track(0x0FFFFFFF)["matched_notes"], 1)
        self.assertEqual(track(0x10000000)["status"], "invalid")

    def test_svg_local_reference_and_errors(self):
        def inspect(text):
            return self._rt("std-svg-path-viewbox-extract", {"svg_audit":{"xml_text":text}})
        self.assertTrue(inspect('<svg><use href="#local"/></svg>')["safe"])
        for ref in ("../files/other.svg", "img.png", "//example.org/image"):
            self.assertFalse(inspect(f'<svg><image href="{ref}"/></svg>')["safe"])
        for doc in ('<svg width="4"height="5"/>','<svg viewBox="0 0 3,,4"/>','<svg>&#xD800;</svg>'):
            self.assertEqual(inspect(doc)["status"], "invalid")

    def test_gerber_precision_and_malformed_commands(self):
        g = "%FSLAX26Y26*%\n%MOMM*%\n%ADD10C,0.12*%\nD10*\nX49Y0D02*\nX51Y250D01*\nM02*\n"
        def extract(text,drill=None):
            return self._rt("std-gerber-rs274x-drill-extract",
                            {"gerber_drill":{"gerber_text":text,"drill_text":drill}})
        self.assertEqual(extract(g)["board_width_mm"], 0.0)
        self.assertEqual(extract(g)["board_height_mm"], 0.0002)
        for bad in (g+"D10*", g.replace("0.12","1.2.3"), g.replace("C,","R,")):
            self.assertEqual(extract(bad)["status"], "invalid")
        self.assertEqual(extract(g,"M48\nMETRIC\nT01C0.8\n%\nT01\nX.Y2\nM30")["status"], "invalid")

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
            '{"task_id":"std-las-lidar-header-extract","input":{"x":NaN}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad)


if __name__ == "__main__":
    unittest.main()
