"""Unit tests for Tier 1 unstructured memo extraction skill hotel-folio-perdiem-audit."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hotel-folio-perdiem-audit"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_hotel_folio_perdiem_audit", SKILL_DIR / "scripts" / "render.py")
C = _load("c_hotel_folio_perdiem_audit", SKILL_DIR / "scripts" / "check.py")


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

    def test_font_preload_rejects_unsafe_urls(self) -> None:
        title = next(k for k, v in C.TITLE_TO_TASK.items() if v == "web-font-preload-plan")
        bad_urls = [
            "//evil.test/x.woff2",
            "'/x.woff2' onclick='alert(1)",
            '/a"b.woff2',
            "/a<b.woff2",
            "/a>b.woff2",
            "/a b.woff2",
            "/a&b.woff2",
            "/a\\b.woff2",
        ]
        for url in bad_urls:
            memo = f"Subject: {title}\nPlease review:\n- font_faces: \"Inter;400;{url};1\""
            tid, payload = C._parse_messy_memo(memo)
            env = json.dumps({"workflow": tid, "fields": payload}, separators=(",", ":"))
            out = json.loads(R.render(env))
            self.assertEqual(out, {"task_id": "web-font-preload-plan", "status": "invalid", "error": "bad_input"}, msg=url)
            self.assertEqual(C.compute_expected(memo), (tid, out), msg=url)
            self.assertEqual(C.check_runtime(memo, json.dumps(out)), [], msg=url)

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
