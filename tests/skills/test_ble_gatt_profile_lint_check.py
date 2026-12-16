"""Comprehensive BLE GATT, live git-interpret-trailers, archive index, and 3-2-1 backup tests for Suite 53."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ble-gatt-profile-lint"


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load_mod("suite53_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load_mod("suite53_check", SKILL_DIR / "scripts" / "check.py")


def _run_case(key: str, spec: dict) -> dict:
    tid = CHECK.KEY_TO_TASK[key]
    raw = {key: spec}
    txt = json.dumps(raw, separators=(",", ":"), ensure_ascii=True)
    out = RENDER.compute(tid, raw)
    out_txt = json.dumps(out, separators=(",", ":"), ensure_ascii=True)
    ok_r, msg_r = CHECK.check_runtime(txt, out_txt)
    assert ok_r, f"runtime disagreement for {key}: {msg_r} | out={out}"
    ok_g, msg_g = CHECK.check_grade({"input": txt, "expected": out}, out_txt)
    assert ok_g, f"grade disagreement for {key}: {msg_g}"
    return out


class TestSuite53HardwareGitArchiveBackup(unittest.TestCase):
    def test_evals_exact_agreement_and_mutations(self) -> None:
        all_tasks = list(CHECK.KEY_TO_TASK.values())
        for split in ("dev.jsonl", "heldout.jsonl"):
            lines = (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()
            self.assertGreater(len(lines), 0)
            for line in lines:
                case = json.loads(line)
                raw = json.loads(case["input"])
                rendered = RENDER.compute(case["task_id"], raw)
                self.assertEqual(rendered, case["expected"], f"{split}:{case['id']}")
                out_txt = json.dumps(rendered, separators=(",", ":"), ensure_ascii=True)
                self.assertTrue(CHECK.check_runtime(case["input"], out_txt)[0], case["id"])
                self.assertTrue(CHECK.check_grade(case, out_txt)[0], case["id"])

                for field, val in rendered.items():
                    if isinstance(val, str):
                        mut_val = val + "_X"
                    elif type(val) is int:
                        mut_val = val + 1
                    elif isinstance(val, bool):
                        mut_val = not val
                    elif isinstance(val, list):
                        mut_val = ["__MUT__"]
                    elif isinstance(val, dict):
                        mut_val = {"__MUT__": 1}
                    else:
                        mut_val = "MUTATED"
                    mut = dict(rendered, **{field: mut_val})
                    mut_txt = json.dumps(mut, separators=(",", ":"), ensure_ascii=True)
                    self.assertFalse(CHECK.check_runtime(case["input"], mut_txt)[0], f"{case['id']}:{field}")
                    self.assertFalse(CHECK.check_grade(case, mut_txt)[0], f"{case['id']}:{field}")

                for other_tid in all_tasks:
                    if other_tid != case["task_id"]:
                        wrong = dict(rendered, task_id=other_tid)
                        self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(wrong))[0])

    def test_ble_gatt_uuids_bitmasks_and_mtu(self) -> None:
        out = _run_case(
            "ble_gatt",
            {
                "att_mtu": 23,
                "services": [
                    {
                        "uuid": "0x180D",
                        "handle": 1,
                        "characteristics": [
                            {"uuid": "2A37", "handle": 2, "properties": ["read", "notify"], "max_value_bytes": 20},
                            {"uuid": "2A38", "handle": 4, "properties": ["read", "write"], "max_value_bytes": 512},
                        ],
                    }
                ],
            },
        )
        self.assertEqual(out["status"], "valid", out)
        c0 = out["services"][0]["characteristics"][0]
        self.assertEqual(c0["uuid"], "00002A37-0000-1000-8000-00805F9B34FB")
        self.assertEqual(c0["bitmask"], 0x12)
        self.assertTrue(c0["requires_cccd"])
        # Notify payload 21 > att_mtu - 3 (20) rejected
        self.assertEqual(
            _run_case(
                "ble_gatt",
                {"att_mtu": 23, "services": [{"uuid": "180D", "handle": 1, "characteristics": [{"uuid": "2A37", "handle": 2, "properties": ["notify"], "max_value_bytes": 21}]}]},
            )["errors"],
            ["PAYLOAD_EXCEEDS_ATT_MTU"],
        )
        # Signed write MTU-15 (ATT 3.4.5.4) including mixed properties
        self.assertEqual(
            _run_case("ble_gatt", {"att_mtu": 23, "services": [{"uuid": "180D", "handle": 1, "characteristics": [{"uuid": "2A37", "handle": 2, "properties": ["auth_signed_write", "read", "notify"], "max_value_bytes": 8}]}]})["status"],
            "valid",
        )
        self.assertEqual(
            _run_case("ble_gatt", {"att_mtu": 23, "services": [{"uuid": "180D", "handle": 1, "characteristics": [{"uuid": "2A37", "handle": 2, "properties": ["auth_signed_write", "read", "notify"], "max_value_bytes": 9}]}]})["errors"],
            ["PAYLOAD_EXCEEDS_ATT_MTU"],
        )
        # Non-RFC4122 version/variant 128-bit UUID rejected
        self.assertEqual(
            _run_case(
                "ble_gatt",
                {"att_mtu": 23, "services": [{"uuid": "550e8400-e29b-01d4-0716-446655440000", "handle": 1, "characteristics": [{"uuid": "2A37", "handle": 2, "properties": ["read"], "max_value_bytes": 1}]}]},
            )["errors"],
            ["INVALID_UUID"],
        )

    def test_git_trailers_live_git_interpret_trailers(self) -> None:
        out = _run_case(
            "git_trailers",
            {
                "co_authors": [{"name": "Jane Doe", "email": "jane@example.com"}],
                "signed_off_by": [{"name": "John Roe", "email": "john@example.com"}],
                "reviewed_by": [{"name": "Pat Wu", "email": "pat@example.com"}],
                "fixes": ["#42", "org/proj#99"],
            },
        )
        self.assertEqual(out["status"], "valid", out)
        msg = "Subject line\n\n" + out["trailer_block"] + "\n"
        parsed = subprocess.check_output(["git", "interpret-trailers", "--parse"], input=msg, text=True).strip().splitlines()
        self.assertEqual(parsed, out["trailers"])
        # Dot-atom / DNS / newline email rejections
        for bad_em in (".a@ex.org", "a.@ex.org", "a..b@ex.org", "a@-h.org", "a@h-.org", "x" * 65 + "@ex.org", "a@" + "z" * 64 + ".org", "a@ex.org\nX: 1"):
            self.assertEqual(
                _run_case("git_trailers", {"co_authors": [{"name": "K", "email": bad_em}], "signed_off_by": [], "reviewed_by": [], "fixes": []})["errors"],
                ["INVALID_EMAIL"],
                bad_em,
            )

    def test_archive_index_traversal_and_special_files(self) -> None:
        tar_s = (
            "drwxr-xr-x root/root 0 2026-01-01 00:00 pkg/\n"
            "-rw-r--r-- root/root 100 2026-01-01 00:00 pkg/ok.py\n"
            "-rwxr-xr-x root/root 200 2026-01-01 00:00 pkg/tool\n"
            "-rw-r--r-- root/root 300 2026-01-01 00:00 /var/outside/data.txt\n"
            "lrwxrwxrwx root/root 0 2026-01-01 00:00 pkg/lnk -> ../../secret\n"
        )
        out = _run_case("arc_index", {"format": "tar", "listing": tar_s})
        self.assertEqual(out["status"], "valid", out)
        self.assertFalse(out["safe_to_extract"])
        self.assertEqual(out["file_count"], 3)
        self.assertEqual(sum(out["by_type"].values()), out["file_count"])
        self.assertEqual(out["zip_slip_paths"], ["/var/outside/data.txt", "pkg/lnk"])
        self.assertEqual(out["executable_paths"], ["pkg/tool"])
        self.assertEqual(out["symlinks"], ["pkg/lnk"])
        # TAR uppercase S/T do not confer execute bits; whitespace-only paths rejected
        for perm, exp_exec in (("-rwSr--r--", False), ("-rw-r-Sr--", False), ("-rw-r--r-T", False), ("-rwsr--r--", True), ("-rw-r--r-t", True)):
            o = _run_case("arc_index", {"format": "tar", "listing": f"{perm} u/g 9 2025-05-02 14:30 report.txt"})
            self.assertEqual(bool(o["executable_paths"]), exp_exec, perm)
        self.assertEqual(_run_case("arc_index", {"format": "tar", "listing": "-rw-r--r-- u/g 9 2025-05-02 14:30    "})["errors"], ["MALFORMED_LISTING"])
        # Full unzip -l listing with closing separator + footer reconciliation
        full_zip = "Archive:  t.zip\n  Length      Date    Time    Name\n---------  ---------- -----   ----\n        0  2026-01-01 00:00   data/\n       10  2026-01-01 00:00   data/a b.csv\n---------                     -------\n       10                     2 files\n"
        oz = _run_case("arc_index", {"format": "unzip", "listing": full_zip})
        self.assertEqual(oz["status"], "valid")
        self.assertEqual(oz["file_count"], 1)
        self.assertEqual(oz["total_bytes"], 10)
        self.assertEqual(_run_case("arc_index", {"format": "unzip", "listing": full_zip.replace("2 files", "3 files")})["errors"], ["MALFORMED_LISTING"])

    def test_backup_321_gregorian_age_and_compliance(self) -> None:
        out = _run_case(
            "bak_321",
            {
                "as_of_date": "2024-03-01",
                "max_test_age_days": 1,
                "datasets": [
                    {
                        "name": "leap",
                        "critical": True,
                        "copies": [
                            {"id": "1", "media": "ssd", "location": "a", "offsite": False, "last_verified": "2024-02-29"},
                            {"id": "2", "media": "nas", "location": "b", "offsite": False, "last_verified": "2024-02-28"},
                            {"id": "3", "media": "cloud_object", "location": "c", "offsite": True, "last_verified": None},
                        ],
                    }
                ],
            },
        )
        self.assertEqual(out["status"], "valid", out)
        self.assertTrue(out["all_critical_compliant"])
        self.assertEqual(out["datasets"][0]["min_verified_age_days"], 1)
        # Non-printable / non-ASCII dataset names, copy IDs, locations rejected
        for k_bad in (("db\nlogs", "c1", "desk"), ("docs", "c\01", "desk"), ("docs", "c1", "s\u00eet\u00e9")):
            dn, ci, lo = k_bad
            self.assertEqual(
                _run_case("bak_321", {"as_of_date": "2024-03-01", "max_test_age_days": 1, "datasets": [{"name": dn, "critical": True, "copies": [{"id": ci, "media": "ssd", "location": lo, "offsite": False, "last_verified": None}]}]})["status"],
                "invalid",
                k_bad,
            )

    def test_malformed_shapes_and_strict_json(self) -> None:
        for key in CHECK.KEY_TO_TASK:
            for bad in [None, [], 123, True, {"extra": 1}]:
                out = _run_case(key, bad)
                self.assertIn(out["status"], ("needs_more_data", "invalid"))
        self.assertFalse(CHECK.check_runtime('{"ble_gatt":{"att_mtu":23,"services":[]}}', '{"task_id":"ble-gatt-profile-lint","task_id":"ble-gatt-profile-lint"}')[0])
        self.assertFalse(CHECK.check_runtime('{"ble_gatt":{"att_mtu":23,"services":[]}}', '{"task_id":NaN}')[0])


if __name__ == "__main__":
    unittest.main()
