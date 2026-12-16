from __future__ import annotations

import importlib.util
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "std-dbt-exposures-lineage-yaml"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s45_render_test", SKILL / "scripts" / "render.py")
CHECK = _load("s45_check_test", SKILL / "scripts" / "check.py")


class TestStdDbtExposuresLineageYaml(unittest.TestCase):
    def test_all_eval_rows_roundtrip(self) -> None:
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        tasks = set(manifest["fulfills"])
        self.assertEqual(len(tasks), 6)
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
                self.assertTrue(CHECK.check_output("runtime", row, out)[0], f"{split} {row['id']}")
                self.assertTrue(CHECK.check_output("grade", row, out)[0], f"{split} {row['id']}")

    def test_mutations_and_malformed_rejected(self) -> None:
        rows = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows[:12]:
            exp = row["expected"]
            mut = dict(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
            self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])

        for bad in (
            "nope",
            json.dumps({"task_id": "bad", "input": {}}),
            '{"task_id":"std-dbt-exposures-lineage-yaml","input":{"dbt_exp":{"x":1e309}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad)

    def test_yaml_roundtrip_and_exposure_hardening(self) -> None:
        rows = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows:
            exp = row["expected"]
            if exp["status"] == "valid" and exp.get("yaml"):
                parsed = json.loads(
                    subprocess.check_output(
                        ["ruby", "-ryaml", "-rjson", "-e", "puts YAML.safe_load(STDIN.read).to_json"],
                        input=exp["yaml"].encode("utf-8"),
                    )
                )
                self.assertIsInstance(parsed, dict, row["id"])

        for bad_mail in ("a@bad..domain.org", "a@-host.org", "..a@example.org"):
            r = RENDER.compute(
                "std-dbt-exposures-lineage-yaml",
                {
                    "dbt_exp": {
                        "models": ["m"],
                        "sources": [],
                        "exposures": [{"name": "e", "type": "dashboard", "maturity": "high", "owner_name": "Ops", "owner_email": bad_mail, "depends_on": [{"kind": "ref", "model": "m"}]}],
                    }
                },
            )
            self.assertEqual(r["status"], "invalid", bad_mail)

        ok_pct = RENDER.compute(
            "std-dbt-exposures-lineage-yaml",
            {
                "dbt_exp": {
                    "models": ["m"],
                    "sources": [],
                    "exposures": [{"name": "e", "type": "dashboard", "maturity": "high", "owner_name": "Analytics\nPlatform", "owner_email": "%ops@example.org", "depends_on": [{"kind": "ref", "model": "m"}]}],
                }
            },
        )
        self.assertEqual(ok_pct["status"], "valid")
        self.assertIn('"%ops@example.org"', ok_pct["yaml"])

    def test_snapshot_freshness_type_guards(self) -> None:
        s = RENDER.compute(
            "std-dbt-snapshot-strategy-yaml",
            {"dbt_snap": {"name": "s", "relation": None, "target_schema": None, "unique_key": None, "strategy": "timestamp", "invalidate_hard_deletes": True, "columns": ["id"]}},
        )
        self.assertEqual(s["status"], "invalid")
        f = RENDER.compute(
            "std-dbt-source-freshness-yaml",
            {"dbt_fresh": {"source_name": "src", "database": {}, "schema": {}, "tables": [{"name": "t", "loaded_at_field": "ts", "warn_after": {"count": 1, "period": "hour"}, "error_after": {"count": 2, "period": "hour"}}]}},
        )
        self.assertEqual(f["status"], "invalid")

    def test_utest_coverage_and_yaml_scalars(self) -> None:
        base = {
            "model": "m",
            "output_columns": ["id"],
            "upstream_schemas": {"ref('a')": ["id"], "ref('b')": ["id"]},
            "tests": [{"name": "t1", "given": [{"input": "ref('a')", "rows": [{"id": 1}]}], "expect_rows": [{"id": 1}]}],
        }
        res = RENDER.compute("std-dbt-unit-test-yaml-gen", {"dbt_utest": base})
        self.assertIn("MISSING_UPSTREAM_FIXTURE", res["errors"])

        empty_rows = {
            "model": "m",
            "output_columns": ["id"],
            "upstream_schemas": {"ref('a')": ["id"]},
            "tests": [{"name": "t1", "given": [{"input": "ref('a')", "rows": []}], "expect_rows": [{"id": 1e-8}]}],
        }
        res2 = RENDER.compute("std-dbt-unit-test-yaml-gen", {"dbt_utest": empty_rows})
        self.assertEqual(res2["status"], "valid")
        self.assertIn("rows: []", res2["yaml"])
        self.assertIn("1.0e-08", res2["yaml"])

    def test_mf_reserved_and_odcs_strict_schema(self) -> None:
        bad_odcs = RENDER.compute(
            "std-odcs-data-contract-validate",
            {
                "odcs_lint": {
                    "contract": {
                        "apiVersion": "v3.0.2",
                        "kind": "DataContract",
                        "id": "x",
                        "version": "1.0.0",
                        "status": "active",
                        "unexpectedField": "oops",
                        "schema": [{"name": "t", "properties": [{"name": "id", "physicalType": "int", "primaryKey": True, "primaryKeyPosition": "first", "logicalType": "bogus", "required": 42, "uniquee": True}]}],
                    }
                }
            },
        )
        self.assertEqual(bad_odcs["status"], "invalid")
        for code in ("UNKNOWN_FIELD", "INVALID_KEY_POSITION", "INVALID_LOGICAL_TYPE", "INVALID_CONSTRAINT_FLAG"):
            self.assertIn(code, bad_odcs["errors"])


    def test_optional_contract_metadata_types(self):
        payload = {"apiVersion": "v3.0.2", "kind": "DataContract", "id": "inventory",
                   "version": "2.0.0", "status": "active", "description": {"usage": "audit"},
                   "schema": [{"name": "stock", "properties": [
                       {"name": "sku", "physicalType": "text", "primaryKey": True}]}],
                   "slaProperties": [{"property": "latency", "value": 5, "unit": "minutes"}]}
        tid = CHECK.KEY_TO_TASK["odcs_lint"]
        data = {"odcs_lint": {"contract": payload}}
        good = RENDER.compute(tid, data)
        self.assertEqual(good["status"], "valid")
        table = payload["schema"][0]
        prop = table["properties"][0]
        for obj, key, val in [(payload, "domain", 0), (payload["description"], "purpose", []),
                              (table, "businessName", {}), (prop, "classification", None),
                              (prop, "physicalName", True), (payload["slaProperties"][0], "valueExt", [])]:
            with self.subTest(key=key):
                obj[key] = val
                row = {"input": json.dumps(data)}
                invalid = RENDER.compute(tid, data)
                self.assertEqual(invalid["status"], "invalid")
                self.assertTrue(CHECK.check_output("runtime", row, json.dumps(invalid))[0])
                self.assertFalse(CHECK.check_output("runtime", row, json.dumps(good))[0])
                del obj[key]


    def test_extra_routes_are_rejected_with_actionable_feedback(self):
        for tid, key in RENDER.TASKS.items():
            for value in ({}, None, {"sample": [1, 2]}, {"items": [], "keys": []}):
                request = {"task_id": tid, "input": {key: value, "other": "not echoed"}}
                with self.assertRaisesRegex(ValueError, "Remove every sibling") as exc:
                    RENDER.render(json.dumps(request))
                self.assertIn(repr(key), str(exc.exception))
                self.assertNotIn("not echoed", str(exc.exception))


if __name__ == "__main__":
    unittest.main()
