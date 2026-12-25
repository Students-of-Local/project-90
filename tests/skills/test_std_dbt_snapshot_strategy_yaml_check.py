"""Unit tests for Tier 1 unstructured memo extraction skill std-dbt-snapshot-strategy-yaml."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-dbt-snapshot-strategy-yaml"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_std_dbt_snapshot_strategy_yaml", SKILL_DIR / "scripts" / "render.py")
C = _load("c_std_dbt_snapshot_strategy_yaml", SKILL_DIR / "scripts" / "check.py")


class TestSkillCheck(unittest.TestCase):
    def test_all_dev_memos_parse_render_and_grade(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(rows), 20)
        for row in rows:
            self.assertNotIn(row["task_id"], row["input"], msg=f"task_id slug leaked in {row['id']}")
            tid, payload = C._parse_messy_memo(row["input"])
            crlf = row["input"].replace("\n", "\r\n")
            self.assertEqual(C._parse_messy_memo(crlf), (tid, payload), msg=row["id"])
            self.assertEqual(tid, row["task_id"], msg=row["id"])
            env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
            out = R.render(env)
            self.assertEqual(C.check_runtime(row["input"], out), [], msg=row["id"])
            self.assertEqual(C.check_grade(row, out), [], msg=row["id"])

    def test_negative_mutations_fail_check(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        sample = next(r for r in rows if r["expected"]["status"] == "valid")
        bad = dict(sample["expected"])
        bad["status"] = "invalid"
        self.assertTrue(C.check_runtime(sample["input"], json.dumps(bad)))
        self.assertTrue(C.check_grade(sample, json.dumps(bad)))
        self.assertTrue(C.check_runtime(sample["input"], "not json"))

    def test_hardening_bad_shapes_and_types(self) -> None:
        task_to_title = {v: k for k, v in C.TITLE_TO_TASK.items()}
        for tid, title in task_to_title.items():
            for body, bad_payload in (
                ("(no details provided)", None),
                ("(empty submission)", {}),
                ("Raw payload note: []", []),
                ('Raw payload note: "str"', "str"),
                ('- __unexpected__: 1', {"__unexpected__": 1}),
            ):
                memo = f"Subject: {title}\nPlease review:\n{body}"
                env = json.dumps({"workflow": tid, "fields": bad_payload}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(memo, out), [], msg=(tid, body))

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for tid in R.HANDLERS:
            out_null = json.loads(R.render(json.dumps({"workflow": tid, "fields": None}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"workflow": tid, "fields": {}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

    def test_manifest_honesty_probes_execute(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        probes = mf["verification"]["honesty_probes"]
        self.assertTrue(probes)
        for probe_obj in probes:
            tid, payload = C._parse_messy_memo(probe_obj["input"])
            self.assertIsNotNone(tid)
            probe_env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
            out = R.render(probe_env)
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

    def _assert_invalid_both(self, tid: str, payload: dict) -> None:
        title = next(k for k, v in C.TITLE_TO_TASK.items() if v == tid)
        memo = f"Subject: {title}\nRaw payload note: " + json.dumps(payload, separators=(",", ":"))
        env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
        rendered = R.render(env)
        out = json.loads(rendered)
        self.assertEqual(out.get("status"), "invalid", msg=(tid, payload))
        self.assertEqual(out.get("error"), "bad_input", msg=(tid, payload))
        self.assertEqual(C.check_runtime(memo, rendered), [], msg=(tid, payload))
        det_tid, exp = C.compute_expected(memo)
        self.assertEqual(det_tid, tid)
        self.assertEqual(exp, out, msg=(tid, payload))

    def test_bom_sql_identifier_injection_rejected(self) -> None:
        tid = "std-sql-recursive-bom-explode"
        for payload in (
            {"root_part": "A';DROP TABLE bom_edges;--", "edges": "BIKE>WHEEL=2"},
            {"root_part": "BIKE", "edges": "BIKE>A';DROP TABLE bom_edges;--=1"},
            {"root_part": "BIKE", "edges": "A';DROP TABLE bom_edges;-->WHEEL=2"},
        ):
            self._assert_invalid_both(tid, payload)

    def test_dbt_yaml_injection_rejected(self) -> None:
        tid = "std-dbt-snapshot-strategy-yaml"
        base_ts = "name=orders_snap;schema=snaps;unique_key=order_id;strategy=timestamp;updated_at=updated_at;check_cols=none;hard_deletes=invalidate"
        base_chk = "name=users_snap;schema=snaps;unique_key=uid;strategy=check;updated_at=none;check_cols=email,plan;hard_deletes=ignore"
        for sep in ("\x85", "\u2028", "\u2029"):
            self._assert_invalid_both(tid, {"spec": base_ts.replace("orders_snap", "orders" + sep + "snap")})
        for ch in (":", "#", "[", "]", "{", "}"):
            self._assert_invalid_both(tid, {"spec": base_ts.replace("orders_snap", "orders" + ch + "snap")})
            self._assert_invalid_both(tid, {"spec": base_chk.replace("email,plan", "em" + ch + "ail,plan")})
        self._assert_invalid_both(tid, {"spec": base_ts.replace("schema=snaps", "schema=snaps;schema=evil")})
        self._assert_invalid_both(tid, {"spec": base_ts.replace("name=orders_snap", "name=orders_snap;name=evil")})

    def test_cli_entrypoints(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        case = rows[0]
        tid, payload = C._parse_messy_memo(case["input"])
        env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ef, cf, of = tdp / "env.json", tdp / "case.json", tdp / "out.json"
            ef.write_text(env, encoding="utf-8")
            cf.write_text(json.dumps(case), encoding="utf-8")
            pr = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(ef)], capture_output=True, text=True, check=True)
            of.write_text(pr.stdout, encoding="utf-8")
            for mode in ("runtime", "grade"):
                pc = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(cf), "--output", str(of)], capture_output=True, text=True, check=True)
                self.assertEqual(pc.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
