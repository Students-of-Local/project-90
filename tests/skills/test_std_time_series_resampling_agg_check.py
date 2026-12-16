from __future__ import annotations

import importlib.util
import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "std-time-series-resampling-agg"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s35_render_test", SKILL / "scripts" / "render.py")
CHECK = _load("s35_check_test", SKILL / "scripts" / "check.py")


class TestStdTimeSeriesResamplingAgg(unittest.TestCase):
    def _rt(self, tid: str, payload: dict) -> dict:
        req = json.dumps({"task_id": tid, "input": payload}, ensure_ascii=False)
        out = RENDER.render(req)
        parsed = json.loads(out)
        case = {"id": "unit", "input": json.dumps(payload, ensure_ascii=False), "expected": parsed}
        ok_rt, msg_rt = CHECK.check_output("runtime", case, out)
        self.assertTrue(ok_rt, f"runtime {tid}: {msg_rt}")
        ok_gr, msg_gr = CHECK.check_output("grade", case, out)
        self.assertTrue(ok_gr, f"grade {tid}: {msg_gr}")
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

    def test_ts_resample_timezone_and_ffill(self) -> None:
        res = self._rt(
            "std-time-series-resampling-agg",
            {
                "ts_resample": {
                    "csv_text": "timestamp,value\n2026-01-01T02:00:10+02:00,10\n2026-01-01T00:00:50Z,14\n2026-01-01T00:02:05Z,12\n",
                    "interval": "1m",
                    "fill_gaps": True,
                    "ffill": True,
                }
            },
        )
        self.assertEqual(res["bin_count"], 3)
        self.assertEqual(res["gap_count"], 1)
        self.assertEqual(res["bins"][0]["open"], 10.0)
        self.assertEqual(res["bins"][0]["close"], 14.0)
        self.assertTrue(res["bins"][1]["is_ffilled"])
        self.assertEqual(res["bins"][1]["open"], 14.0)

    def test_csv_3nf_and_missingness_math(self) -> None:
        nf = self._rt(
            "std-csv-lookup-normalization-3nf",
            {
                "csv_3nf": {
                    "csv_text": "id,city,state,amt\n1,Boise,ID,5\n2,Austin,TX,8\n3,Boise,ID,3\n",
                    "lookup_columns": ["city", "state"],
                    "fk_name": "loc_id",
                }
            },
        )
        self.assertTrue(nf["lossless_verified"])
        self.assertEqual(nf["lookup_row_count"], 2)
        self.assertEqual(nf["fact_row_count"], 3)

        ma = self._rt(
            "std-data-missingness-mcar-matrix",
            {"missingness_audit": {"csv_text": "a,b\n1,2\nN/A,null\n-999,\n4,5\n"}},
        )
        self.assertEqual(ma["complete_rows"], 2)
        self.assertEqual(ma["co_missing_pairs"][0]["phi"], 1.0)
        self.assertEqual(ma["co_missing_pairs"][0]["jaccard"], 1.0)

    def test_nanoseconds_before_aggregation_and_bounded_values(self):
        def read(body):
            return self._rt("std-time-series-resampling-agg",
                            {"ts_resample": {"interval":"1m","csv_text":"timestamp,value\n"+body}})
        b = read("2021-04-01T01:30:00.000000099+01:00,20\n2021-04-01T00:30:00.000000001Z,1\n")["bins"][0]
        self.assertEqual((b["open"],b["close"]), (1,20))
        for v in ("1e999999", "1_2", "9"*150):
            self.assertEqual(read("2021-04-01T00:00:00Z,"+v)["status"], "invalid")

    def test_strict_csv_and_reserved_name(self):
        for row,fk in [('9,"bad','ref'),('9,"ok"x','ref'),('9,x','k'),('9,x','i')]:
            out = self._rt("std-csv-lookup-normalization-3nf",
                           {"csv_3nf":{"csv_text":"i,k\n"+row,"lookup_columns":["k"],"fk_name":fk}})
            self.assertEqual(out["status"], "invalid")

    def test_missingness_preserves_empty_fields(self):
        out = self._rt("std-data-missingness-mcar-matrix",
                       {"missingness_audit":{"csv_text":"a,b\n,\nN/A,5\n0,0\n"}})
        self.assertEqual(out["row_missing_histogram"], {"0":1,"1":1,"2":1})
        self.assertEqual(out["total_missing_cells"], 3)

    def test_junit_never_silently_ignores_a_failed_case(self):
        bad = "<testcase><failure/></testcase>"
        for inner in ("<testsuite>"+bad+"</testsuite>", "<unknown>"+bad+"</unknown>",
                      "<testcase><failure/><skipped/></testcase>", "<failure/>", "&#xD800;"):
            out = self._rt("std-junit-xml-test-summary",
                           {"junit_xml":{"xml_text":"<testsuite>"+inner+"</testsuite>"}})
            self.assertEqual(out["status"], "invalid")

    def test_junit_xml_reconciliation_and_malformed(self) -> None:
        ok = self._rt(
            "std-junit-xml-test-summary",
            {
                "junit_xml": {
                    "xml_text": '<?xml version="1.0"?><testsuites tests="2" failures="1" errors="0" skipped="0" time="0.30"><!-- note --><testsuite name="s1" tests="2" failures="1" errors="0" skipped="0" time="0.30"><testcase name="a" time="0.10"/><testcase name="b" time="0.20"><failure><![CDATA[x < y]]></failure></testcase></testsuite></testsuites>'
                }
            },
        )
        self.assertTrue(ok["compliant"])
        self.assertEqual(ok["total_tests"], 2)
        self.assertEqual(ok["total_failures"], 1)

        bad = self._rt(
            "std-junit-xml-test-summary",
            {"junit_xml": {"xml_text": "<testsuite a='1' a='2'/>"}},
        )
        self.assertEqual(bad["status"], "invalid")
        self.assertEqual(bad["error"], "BAD_XML")

    def test_mutations_and_malformed_envelopes_rejected(self) -> None:
        rows = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows:
            exp = row["expected"]
            mut = dict(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            ok_rt, _ = CHECK.check_output("runtime", row, json.dumps(mut))
            self.assertFalse(ok_rt)
            ok_gr, _ = CHECK.check_output("grade", row, json.dumps(mut))
            self.assertFalse(ok_gr)

        for bad_req in (
            "bad",
            json.dumps({"task_id": "unknown", "input": {}}),
            '{"task_id":"std-time-series-resampling-agg","input":{"x":NaN}}',
            '{"task_id":"std-time-series-resampling-agg","input":{"ts_resample":1,"ts_resample":2}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_req)

        ok_trail, _ = CHECK.check_output("runtime", rows[0], json.dumps(rows[0]["expected"]) + " extra")
        self.assertFalse(ok_trail)


if __name__ == "__main__":
    unittest.main()
