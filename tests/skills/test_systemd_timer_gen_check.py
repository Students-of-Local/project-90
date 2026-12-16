from __future__ import annotations

import configparser
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "systemd-timer-gen"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


render_mod = _load("suite56_render", SKILL_DIR / "scripts" / "render.py")
check_mod = _load("suite56_check", SKILL_DIR / "scripts" / "check.py")


def _run_pair(task_id: str, key: str, spec: dict):
    inp = {key: spec}
    inp_text = json.dumps(inp, separators=(",", ":"), ensure_ascii=True)
    env_text = json.dumps({"task_id": task_id, "input": inp}, separators=(",", ":"), ensure_ascii=True)
    out_text = render_mod.render(env_text)
    ok_rt, msg_rt = check_mod.check_runtime(inp_text, out_text)
    return json.loads(out_text), ok_rt, msg_rt


class TestSuite56(unittest.TestCase):
    def test_literal_percent_in_mount_paths(self) -> None:
        spec = dict(what="files.example.org:/share/%H", where="/srv/weekly-%n",
                    fs_type="nfs4", options="ro", timeout_idle_sec=90, description="Reports")
        out, ok, _ = _run_pair("sec-systemd-mount-unit", "sd_mount", spec)
        self.assertTrue(ok)
        self.assertEqual(out["where_canonical"], spec["where"])
        self.assertIn("What=files.example.org:/share/%%H\n", out["mount_unit"])
        raw = json.dumps({"sd_mount": spec})
        for kind in ("mount", "automount"):
            self.assertEqual(out[kind + "_filename"], r"srv-weekly\x2d\x25n." + kind)
            key = kind + "_unit"
            self.assertIn("Where=/srv/weekly-%%n\n", out[key])
            broken = {**out, key: out[key].replace("%%n", "%n")}
            self.assertFalse(check_mod.check_runtime(raw, json.dumps(broken))[0])

    def test_working_directory_and_write_access_use_the_same_literal_path(self) -> None:
        spec = dict(name="report", description="Reports", user="report", exec_start="/usr/bin/true",
                    working_directory="/srv/%n/100%", restart="no", restart_sec=1, hardening=True)
        out, ok, _ = _run_pair("systemd-unit-gen", "sd_unit", spec)
        self.assertTrue(ok)
        for directive in ("WorkingDirectory", "ReadWritePaths"):
            line = directive + "=/srv/%%n/100%%"
            self.assertIn(line, out["service_unit"].splitlines())
            broken = {**out, "service_unit": out["service_unit"].replace(line, line.replace("%%", "%"))}
            self.assertFalse(check_mod.check_runtime(json.dumps({"sd_unit": spec}), json.dumps(broken))[0])

    def test_all_eval_cases_pass_and_mutations_fail(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            lines = (SKILL_DIR / "evals" / split).read_text(encoding="utf-8").splitlines()
            self.assertGreater(len(lines), 0)
            for line in lines:
                case = json.loads(line)
                native = json.loads(case["input"])
                key = next(iter(native))
                tid = render_mod.KEY_TO_TASK[key]
                env = json.dumps({"task_id": tid, "input": native}, separators=(",", ":"), ensure_ascii=True)
                rendered = render_mod.render(env)
                self.assertEqual(json.loads(rendered), case["expected"], case["id"])
                ok_rt, _ = check_mod.check_runtime(case["input"], rendered)
                self.assertTrue(ok_rt, case["id"])
                ok_gr, _ = check_mod.check_grade(case, rendered)
                self.assertTrue(ok_gr, case["id"])

                for field, val in case["expected"].items():
                    mut = copy.deepcopy(case["expected"])
                    if type(val) is bool:
                        mut[field] = not val
                    elif type(val) is int:
                        mut[field] = val + 1
                    elif type(val) is str:
                        mut[field] = val + "_x"
                    elif type(val) is list:
                        mut[field] = val + ["MUT"]
                    else:
                        mut[field] = "MUT"
                    mut_text = json.dumps(mut, separators=(",", ":"), ensure_ascii=True)
                    ok_mrt, msg_mrt = check_mod.check_runtime(case["input"], mut_text)
                    self.assertFalse(ok_mrt, f"{case['id']} runtime accepted {field} mutation")
                    self.assertTrue(msg_mrt.startswith("FIX:"))
                    ok_mgr, msg_mgr = check_mod.check_grade(case, mut_text)
                    self.assertFalse(ok_mgr, f"{case['id']} grade accepted {field} mutation")
                    self.assertTrue(msg_mgr.startswith("FIX:"))

    def test_live_systemd_escape_and_calendar_and_ini_parity(self) -> None:
        if shutil.which("systemd-escape"):
            for path in ("/mnt/data-backups", "/var/lib/my app/vol_1", "/.hidden", "/mnt/.hidden", "/srv/nfs/a+b@c=d:e_f.g", "/a/b/"):
                out, ok, _ = _run_pair("sec-systemd-mount-unit", "sd_mount", {
                    "what": "10.0.0.1:/export/vol", "where": path, "fs_type": "nfs4",
                    "options": "ro", "timeout_idle_sec": 60, "description": "Test mount",
                })
                self.assertTrue(ok, path)
                self.assertEqual(out["status"], "valid", path)
                want_m = subprocess.check_output(["systemd-escape", "--path", "--suffix=mount", path], text=True).strip()
                want_a = subprocess.check_output(["systemd-escape", "--path", "--suffix=automount", path], text=True).strip()
                self.assertEqual(out["mount_filename"], want_m, path)
                self.assertEqual(out["automount_filename"], want_a, path)
                for unit_txt in (out["mount_unit"], out["automount_unit"]):
                    cp = configparser.ConfigParser(interpolation=None)
                    cp.read_string(unit_txt)
                    self.assertIn("Unit", cp)

        # Reject invalid IPv4 host in NFS/CIFS and impossible dates in OnCalendar
        for bad_what in ("999.999.999.999:/export", "01.02.03.04:/export", "host.123:/export"):
            out, ok, _ = _run_pair("sec-systemd-mount-unit", "sd_mount", {
                "what": bad_what, "where": "/mnt/test", "fs_type": "nfs4",
                "options": "ro", "timeout_idle_sec": 60, "description": "Bad host",
            })
            self.assertTrue(ok, bad_what)
            self.assertEqual(out["errors"], ["INVALID_WHAT_SOURCE"], bad_what)

        for bad_cal in ("*-02-31 00:00:00 UTC", "2025-02-29 00:00:00 UTC", "Mon 2028-02-29 12:30:00 UTC", "Wed..Fri 2028-02-29 07:00:00 UTC", "Sun 2028-02-28,29 07:00:00 UTC", "Sun..Tue *-*-* 09:00:00 UTC", "*-*-* *:*/15:00 UTC"):
            out, ok, _ = _run_pair("systemd-timer-gen", "sd_timer", {
                "name": "badcal", "description": "Bad cal", "exec_start": "/usr/bin/true",
                "on_calendar": bad_cal, "persistent": True, "randomized_delay_sec": 0,
            })
            self.assertTrue(ok, bad_cal)
            self.assertEqual(out["errors"], ["INVALID_ON_CALENDAR"], bad_cal)

        # Regressions: trailing backslash in INI fields, unbalanced ExecStart quotes, dir-as-exe/device
        for bad_cmd in ('/usr/bin/true "unfinished', "/usr/bin/true 'unfinished", "/usr/bin/true/"):
            out, ok, _ = _run_pair("systemd-unit-gen", "sd_unit", {
                "name": "qtest", "description": "Ok", "exec_start": bad_cmd,
                "working_directory": "/srv/app", "user": "app", "restart": "no", "restart_sec": 5, "hardening": False,
            })
            self.assertTrue(ok, bad_cmd)
            self.assertEqual(out["status"], "invalid", bad_cmd)

        for bad_desc in ("Job\\", "Tail\\  "):
            out, ok, _ = _run_pair("systemd-timer-gen", "sd_timer", {
                "name": "dtest", "description": bad_desc, "exec_start": "/usr/bin/true",
                "on_calendar": "daily", "persistent": True, "randomized_delay_sec": 0,
            })
            self.assertTrue(ok, bad_desc)
            self.assertEqual(out["status"], "invalid", bad_desc)

        out_dev, ok_dev, _ = _run_pair("sec-systemd-mount-unit", "sd_mount", {
            "what": "/dev/sda1/", "where": "/mnt/disk", "fs_type": "ext4",
            "options": "ro", "timeout_idle_sec": 60, "description": "Disk",
        })
        self.assertTrue(ok_dev)
        self.assertEqual(out_dev["status"], "invalid")

        if shutil.which("systemd-analyze"):
            for good_cal in ("daily", "hourly", "Mon..Fri *-*-* 03:15:00 UTC", "*-*-* *:00/15:00 UTC", "2024-02-29 00:00:00 UTC"):
                out, ok, _ = _run_pair("systemd-timer-gen", "sd_timer", {
                    "name": "goodcal", "description": "Good cal", "exec_start": "/usr/bin/true",
                    "on_calendar": good_cal, "persistent": True, "randomized_delay_sec": 30,
                })
                self.assertTrue(ok, good_cal)
                self.assertEqual(out["status"], "valid", good_cal)
                proc = subprocess.run(["systemd-analyze", "calendar", "--iterations=1", good_cal], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_admonition_comments_indented_and_tab_fence(self) -> None:
        # Tab after closing fence passes; HTML comment and indented code hide bogus admonitions
        md = "~~~text\n:::bogus\n~~~\t\n<!--\n:::bad\n> [!FAKE]\n-->\n    :::indented\n\n:::tip\nValid tip.\n:::\n"
        out, ok, _ = _run_pair("ops-docs-markdown-admonition-lint", "md_admon", {"markdown": md})
        self.assertTrue(ok)
        self.assertTrue(out["compliant"])
        self.assertEqual(out["directive_count"], 1)
        self.assertEqual(out["github_alert_count"], 0)

        # Docusaurus :::note[Title], nested, class, indented/code-span <!--, quoted fenced code in alert
        for sample, want_dc, want_gc, want_ok in [
            (":::note[Overview]\nVisible text\n:::", 1, 0, True),
            ("::::tip[Guide]\n:::note[Read this]\nA\n:::\n::::", 2, 0, True),
            (":::info[Info]{.extra}\nParagraph\n:::", 1, 0, True),
            ("    <!--\n\n:::tip\nVisible\n:::", 1, 0, True),
            ("`<!--`\n\n:::note\nOK\n:::", 1, 0, True),
            ("> [!NOTE]\n> ~~~\n> [!BOGUS]\n> ~~~", 0, 1, True),
        ]:
            out_s, ok_s, _ = _run_pair("ops-docs-markdown-admonition-lint", "md_admon", {"markdown": sample})
            self.assertTrue(ok_s, sample)
            self.assertEqual((out_s["directive_count"], out_s["github_alert_count"], out_s["compliant"]), (want_dc, want_gc, want_ok), sample)

    def test_shape_fuzzing_zero_exceptions_and_runtime_parity(self) -> None:
        # Fuzz every field of one valid case per task with hostile JSON types
        samples = [json.loads(line) for line in (SKILL_DIR / "evals" / "dev.jsonl").read_text().splitlines()][:25]
        first_per_key = {}
        for c in samples:
            if c["expected"]["status"] == "valid":
                n = json.loads(c["input"])
                k = next(iter(n))
                first_per_key.setdefault(k, (c["task_id"], n[k]))
        hostile = [None, True, False, 0, -1, 1.5, "", " ", [], {}, {"x": 1}]
        for k, (tid, base_spec) in first_per_key.items():
            for field in list(base_spec.keys()):
                for val in hostile:
                    mut = copy.deepcopy(base_spec)
                    mut[field] = val
                    out, ok, msg = _run_pair(tid, k, mut)
                    self.assertTrue(ok, f"{k}.{field}={val!r}: {msg}")
                    self.assertIn(out["status"], ("valid", "invalid", "needs_more_data"))

    def test_wrong_routes_and_malformed_envelopes(self) -> None:
        for env in [
            "not json",
            '{"task_id":"systemd-timer-gen","input":{"sd_unit":{}}}',
            '{"task_id":"unknown","input":{"sd_timer":{}}}',
            '{"task_id":"systemd-timer-gen","input":{"sd_timer":{}},"extra":1}',
        ]:
            with self.assertRaises(ValueError):
                render_mod.render(env)


if __name__ == "__main__":
    unittest.main()
