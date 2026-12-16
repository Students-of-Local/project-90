from __future__ import annotations

import copy
import importlib.util
import ipaddress
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-bigquery-clustering-ddl"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("_render_std_bigquery_clustering_ddl", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("_check_std_bigquery_clustering_ddl", SKILL_DIR / "scripts" / "check.py")


class TestStdBigQueryClusteringDdl(unittest.TestCase):
    def _iter_cases(self, split: str):
        p = SKILL_DIR / "evals" / f"{split}.jsonl"
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                yield json.loads(line)

    def test_all_eval_cases_pass_render_runtime_and_grade(self) -> None:
        for split in ("dev", "heldout"):
            for case in self._iter_cases(split):
                req = json.dumps({"task_id": case["task_id"], "input": json.loads(case["input"])}, separators=(",", ":"))
                rendered = RENDER.render(req)
                self.assertEqual(json.loads(rendered), case["expected"], f"{split}:{case['id']}")
                ok_rt, msg_rt = CHECK.check_runtime(case["input"], rendered)
                self.assertTrue(ok_rt, f"runtime failed {split}:{case['id']}: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_grade(case, rendered)
                self.assertTrue(ok_gr, f"grade failed {split}:{case['id']}: {msg_gr}")

    def test_ip_canonicalizer_matches_stdlib_ipaddress(self) -> None:
        valid_ips = [
            "0.0.0.0", "127.0.0.1", "192.0.2.15", "255.255.255.255",
            "::", "::1", "2001:0db8:0000:0000:0000:0000:0000:0001",
            "2001:db8:0:1:0:0:0:1", "fe80:0:0:0:1:0:0:1",
            "2001:0db8:0000:0001:0000:0000:0000:0001",
            "::ffff:192.0.2.1", "0:0:0:0:0:ffff:198.51.100.4",
            "2001:db8::192.0.2.4", "2001:DB8:1:0:0:2:0:0",
            "1:2:3:4:5:6:7:8", "ABCD:00EF::0001",
        ]
        for ip in valid_ips:
            expected = str(ipaddress.ip_address(ip))
            self.assertEqual(RENDER._canonical_ip(ip), expected, ip)
            self.assertEqual(CHECK._canon_ip_independent(ip), expected, ip)

        invalid_ips = [
            "", "192.0.2.256", "010.0.0.1", "192.0.2", "192.0.2.1.5",
            "fe80::1%eth0", "2001:db8::1::2", "1:2:3:4:5:6:7::8",
            "192.0.2.4::", "2001:db8:192.0.2.4::", "1::2::3",
            "2001:db8:gggg::1", " 192.0.2.1", "192.0.2.1 ", "not-an-ip",
            "::ffff:999.0.0.1", "1:2:3:4:5:6:7:8:9", "192.0.2.010",
        ]
        for bad in invalid_ips:
            self.assertIsNone(RENDER._canonical_ip(bad), bad)
            self.assertIsNone(CHECK._canon_ip_independent(bad), bad)

    def test_review46_regressions_bq_ch_x509(self) -> None:
        # BQ: duplicate comma in DDL rejected at runtime
        bq_spec = {
            "bq_ddl": {
                "table": "logs.entries",
                "columns": [{"name": "day_key", "type": "DATE"}, {"name": "city", "type": "STRING"}],
                "partition": {"column": "day_key", "granularity": "DAY"},
                "filters": [{"column": "city", "op": "eq", "selectivity": 0.2}],
            }
        }
        out = RENDER.compute("std-bigquery-clustering-ddl", bq_spec)
        self.assertEqual(out["status"], "valid")
        bad_comma = dict(out, ddl=out["ddl"].replace(",\n", ",,\n", 1))
        self.assertFalse(CHECK.check_runtime(json.dumps(bq_spec), json.dumps(bad_comma))[0])

        # BQ: case collision, reserved prefixes, bare SQL keyword
        for col_name in ("CITY", "city", "_PARTITIONTIME", "_TABLE_SUFFIX", "select"):
            spec_bad = copy.deepcopy(bq_spec)
            spec_bad["bq_ddl"]["columns"].append({"name": col_name, "type": "STRING"})
            res = RENDER.compute("std-bigquery-clustering-ddl", spec_bad)
            self.assertEqual(res["status"], "invalid", col_name)
            self.assertTrue(CHECK.check_runtime(json.dumps(spec_bad), json.dumps(res))[0])

        # CH: signed Int32/Int64 rejected as version column
        for vtype in ("Int32", "Int64", "String"):
            ch_bad = {
                "ch_ddl": {
                    "table": "app.news",
                    "columns": [{"name": "day_key", "type": "Date"}, {"name": "rev", "type": vtype}, {"name": "article", "type": "UUID"}],
                    "version_column": "rev",
                    "partition_by": "day_key",
                    "order_by": ["article"],
                }
            }
            res = RENDER.compute("std-clickhouse-replacing-mergetree", ch_bad)
            self.assertEqual(res["status"], "invalid", vtype)
            self.assertIn("INVALID_VERSION_TYPE", res["errors"])
            self.assertTrue(CHECK.check_runtime(json.dumps(ch_bad), json.dumps(res))[0])

        # X.509: IPv4 before :: rejected in both render and check
        for bad_ip in ("192.0.2.4::", "2001:db8:192.0.2.4::"):
            x_bad = {
                "x509_lint": {
                    "subject": {"CN": "files.example.org"},
                    "san_dns": ["files.example.org"],
                    "san_ips": [bad_ip],
                    "basic_constraints": {"ca": False},
                    "key_usage": ["digitalSignature"],
                }
            }
            res = RENDER.compute("std-csr-subject-san-lint", x_bad)
            self.assertEqual(res["status"], "invalid", bad_ip)
            self.assertIn("INVALID_SAN_IP", res["errors"])
            self.assertTrue(CHECK.check_runtime(json.dumps(x_bad), json.dumps(res))[0])

    def test_mutations_and_wrong_routes_fail_both_phases(self) -> None:
        for case in self._iter_cases("dev"):
            exp = copy.deepcopy(case["expected"])
            bad_tid = copy.deepcopy(exp)
            bad_tid["task_id"] = "std-wrong-task"
            self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(bad_tid))[0])
            self.assertFalse(CHECK.check_grade(case, json.dumps(bad_tid))[0])

            bad_st = copy.deepcopy(exp)
            bad_st["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(bad_st))[0])
            self.assertFalse(CHECK.check_grade(case, json.dumps(bad_st))[0])

            if exp["status"] == "valid":
                for field in ("ddl", "partition_expr", "engine", "common_name"):
                    if field in exp and isinstance(exp[field], str):
                        mut = copy.deepcopy(exp)
                        mut[field] = exp[field] + "X"
                        self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(mut))[0])
                        self.assertFalse(CHECK.check_grade(case, json.dumps(mut))[0])

    def test_edge_cases_shapes_and_strict_json(self) -> None:
        for bad_json in ('{"a":NaN}', '{"a":Infinity}', '{"a":1,"a":2}', ''):
            with self.assertRaises(ValueError):
                RENDER.strict_json_loads(bad_json)
            with self.assertRaises(ValueError):
                CHECK._loads_strict(bad_json)

        probes = [
            ("std-bigquery-clustering-ddl", {"bq_ddl": {"table": ["x"], "columns": [{"name": {}, "type": [], "not_null": 1}], "partition": {"column": {}, "granularity": []}, "filters": [{"column": [], "op": {}, "selectivity": 10**400}]}}),
            ("std-clickhouse-replacing-mergetree", {"ch_ddl": {"table": "a.b", "columns": [{"name": "c", "type": "String", "low_cardinality": 1}], "version_column": [], "partition_by": {}, "order_by": [{}]}}),
            ("std-csr-subject-san-lint", {"x509_lint": {"subject": {"CN": [], "C": {}}, "san_dns": [{}], "san_ips": [{}], "basic_constraints": {"ca": 1, "pathlen": True}, "key_usage": [{}]}}),
        ]
        for tid, payload in probes:
            req = json.dumps({"task_id": tid, "input": payload})
            out = RENDER.render(req)
            ok_rt, msg = CHECK.check_runtime(json.dumps(payload), out)
            self.assertTrue(ok_rt, f"probe failed for {tid}: {msg} out={out}")

        ch_ver_in_ob = RENDER.compute("std-clickhouse-replacing-mergetree", {"ch_ddl": {
            "table": "db.t", "columns": [{"name": "dt", "type": "Date"}, {"name": "v", "type": "UInt64"}],
            "version_column": "v", "partition_by": "dt", "order_by": ["dt", "v"],
        }})
        self.assertIn("VERSION_IN_ORDER_BY", ch_ver_in_ob["errors"])

        ku_both = RENDER.compute("std-csr-subject-san-lint", {"x509_lint": {
            "subject": {"CN": "a.example.org"}, "san_dns": ["a.example.org"], "san_ips": [],
            "basic_constraints": {"ca": False}, "key_usage": ["keyAgreement", "encipherOnly", "decipherOnly"],
        }})
        self.assertIn("INVALID_KEY_USAGE_COMBO", ku_both["errors"])

    def test_cli_entrypoints_and_uniform_runtime_diagnostic(self) -> None:
        case = next(self._iter_cases("dev"))
        with tempfile.TemporaryDirectory() as td:
            req_p = Path(td) / "req.json"
            case_p = Path(td) / "case.json"
            out_p = Path(td) / "out.json"
            bad_p = Path(td) / "bad.json"
            req_p.write_text(json.dumps({"task_id": case["task_id"], "input": json.loads(case["input"])}), encoding="utf-8")
            case_p.write_text(json.dumps(case), encoding="utf-8")

            r = subprocess.run([sys.executable, str(SKILL_DIR / "scripts/render.py"), "--input", str(req_p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out_p.write_text(r.stdout.strip(), encoding="utf-8")

            c_ok = subprocess.run([sys.executable, str(SKILL_DIR / "scripts/check.py"), "runtime", "--case", str(case_p), "--output", str(out_p)], capture_output=True, text=True)
            self.assertEqual(c_ok.returncode, 0, c_ok.stdout + c_ok.stderr)

            bad_p.write_text('{"task_id":"std-wrong"}', encoding="utf-8")
            c_bad = subprocess.run([sys.executable, str(SKILL_DIR / "scripts/check.py"), "runtime", "--case", str(case_p), "--output", str(bad_p)], capture_output=True, text=True)
            self.assertEqual(c_bad.returncode, 1)
            self.assertEqual(c_bad.stdout.strip(), CHECK.UNIFORM_RUNTIME_FIX)


if __name__ == "__main__":
    unittest.main()
