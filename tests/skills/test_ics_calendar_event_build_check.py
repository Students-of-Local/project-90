"""Unit tests for the ics-calendar-event-build renderer and checker.

Proves every dev and held-out brief round-trips through the renderer to its expected
event JSON, that timezone resolution, UTC conversion, recurrence, alarms, escaping,
and folding hold at their boundaries, that the registry and manifest contracts stay
intact, and that realistic broken or wrong artifacts fail the runtime and grade layers.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "ics-calendar-event-build"
SKILL_DIR = ROOT / "skills" / SKILL_ID
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"

CARD_KEYS = (
    "event_id",
    "summary",
    "start_date",
    "start_time",
    "duration_minutes",
    "tz_offset",
    "location",
    "recurrence",
    "recurrence_count",
    "reminder_minutes",
)
RESULT_KEYS = ("event_id", "uid", "dtstart_utc", "dtend_utc", "rrule", "reminder_minutes", "ics")


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _cases(path: Path) -> list[dict[str, Any]]:
    return load_jsonl(path)


def _card_from_brief(text: str) -> dict[str, Any]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            label, value = line.split(":", 1)
            fields[label.strip().lower()] = value.strip()
    return {
        "event_id": fields["event id"],
        "summary": fields["title"],
        "start_date": fields["date"],
        "start_time": fields["start time"],
        "duration_minutes": int(fields["duration minutes"]),
        "tz_offset": fields["time zone"],
        "location": fields.get("location", ""),
        "recurrence": fields.get("recurrence") or "none",
        "recurrence_count": int(fields.get("repeat count") or 0),
        "reminder_minutes": int(fields.get("reminder minutes") or 0),
    }


def _card(**overrides: Any) -> dict[str, Any]:
    base = {
        "event_id": "EVT-9000",
        "summary": "Placeholder planning meeting",
        "start_date": "2030-01-07",
        "start_time": "09:00",
        "duration_minutes": 30,
        "tz_offset": "UTC",
        "location": "Room 0",
        "recurrence": "none",
        "recurrence_count": 0,
        "reminder_minutes": 0,
    }
    base.update(overrides)
    return base


DEV = _cases(SKILL_DIR / "evals" / "dev.jsonl")
HELDOUT = _cases(SKILL_DIR / "evals" / "heldout.jsonl")
ALL = DEV + HELDOUT


class TestStaticContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = _load("ics_calendar_render", RENDERER)
        cls.check = _load("ics_calendar_check", CHECKER)

    def test_security_scan_and_schema_validation(self) -> None:
        report = scan_path(SKILL_DIR, strict=True)
        self.assertEqual(report.findings, [])
        self.assertTrue(report.passed)
        self.assertEqual(validate_skill(SKILL_ID, ROOT), [])

    def test_manifest_contract(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], SKILL_ID)
        self.assertEqual(manifest["domain"], "office-admin")
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertEqual(manifest["fulfills"], [SKILL_ID])
        self.assertEqual(manifest["max_params_b"], 3.0)
        self.assertEqual(manifest["max_attempts"], 3)
        self.assertEqual(manifest["temperature"], 0.0)
        self.assertEqual(manifest["max_tokens"], 768)
        self.assertIs(manifest["think"], False)
        self.assertIs(manifest["runtime_reads_input"], True)
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertGreater(len(manifest["bare_prompt"]), 80)
        self.assertLess(len(manifest["bare_prompt"]), 700)

        schema = manifest["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), set(CARD_KEYS))
        self.assertEqual(set(schema["required"]), set(CARD_KEYS))
        for key in ("duration_minutes", "recurrence_count", "reminder_minutes"):
            self.assertEqual(schema["properties"][key]["type"], "integer")
        for key in ("event_id", "summary", "start_date", "start_time", "tz_offset", "location"):
            self.assertEqual(schema["properties"][key]["type"], "string")
        self.assertEqual(schema["properties"]["recurrence"]["type"], "string")
        self.assertEqual(
            schema["properties"]["recurrence"]["enum"],
            ["none", "daily", "weekly", "monthly", "weekdays"],
        )

    def test_honesty_probes_are_distinct_and_render(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        rendered = []
        for probe in probes:
            self.assertEqual(set(probe), set(CARD_KEYS))
            result, fixes = self.render.compute(probe)
            self.assertEqual(fixes, [])
            assert result is not None
            rendered.append(json.dumps(result, sort_keys=True))
        self.assertNotEqual(rendered[0], rendered[1])

    def test_skill_md_constraints(self) -> None:
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 100)
        self.assertNotIn("```", text)
        self.assertIn("## Resume", text)
        self.assertIn("EVT-0000", text)
        self.assertIn("Placeholder", text)
        for key in CARD_KEYS:
            self.assertIn(key, text)
        for case in HELDOUT:
            for line in case["input"].splitlines():
                if line.strip().startswith(("Title:", "Location:", "Event ID:")):
                    value = line.split(":", 1)[1].strip()
                    if value:
                        self.assertNotIn(value, text)

    def test_renderer_is_pure_and_reads_only_its_argument(self) -> None:
        source = RENDERER.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(RENDERER))
        banned = {
            "os",
            "subprocess",
            "urllib",
            "http",
            "socket",
            "shutil",
            "zipfile",
            "importlib",
            "random",
            "time",
            "requests",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], banned)
            if isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], banned)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, {"eval", "exec", "compile", "getattr", "__import__"})

    def test_eval_shape_and_split_disjointness(self) -> None:
        self.assertEqual(len(DEV), 10)
        self.assertEqual(len(HELDOUT), 18)
        ids = [case["id"] for case in ALL]
        self.assertEqual(len(ids), len(set(ids)))
        inputs = [json.dumps(case["input"], sort_keys=True) for case in ALL]
        self.assertEqual(len(inputs), len(set(inputs)))
        self.assertFalse({case["id"] for case in DEV} & {case["id"] for case in HELDOUT})
        self.assertFalse(
            {json.dumps(c["input"], sort_keys=True) for c in DEV}
            & {json.dumps(c["input"], sort_keys=True) for c in HELDOUT}
        )
        for case in ALL:
            self.assertEqual(set(case["expected"]), set(RESULT_KEYS))

    def test_registry_entry_points_at_the_skill(self) -> None:
        shard = json.loads(
            (ROOT / "registry" / "domains" / "wave-certified-2026-12-13.json").read_text(encoding="utf-8")
        )
        matches = [task for task in shard["tasks"] if task["id"] == SKILL_ID]
        self.assertEqual(len(matches), 1)
        self.assertIn(matches[0]["fulfilled_by"], {SKILL_ID, f"skills/{SKILL_ID}"})
        self.assertEqual(matches[0]["domain"], "office-admin")


class TestRoundTrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = _load("ics_calendar_render_rt", RENDERER)
        cls.check = _load("ics_calendar_check_rt", CHECKER)

    def test_dev_briefs_round_trip_to_expected(self) -> None:
        for case in DEV:
            rendered, fixes = self.render.render_card_json(json.dumps(_card_from_brief(case["input"])))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])

    def test_heldout_briefs_round_trip_to_expected(self) -> None:
        for case in HELDOUT:
            rendered, fixes = self.render.render_card_json(json.dumps(_card_from_brief(case["input"])))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])

    def test_every_expected_passes_runtime_and_grade(self) -> None:
        for case in ALL:
            output = json.dumps(case["expected"], ensure_ascii=False)
            self.assertEqual(self.check.check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(self.check.check_grade(case, output), [], case["id"])


class TestTimezoneAndMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = _load("ics_calendar_render_tz", RENDERER)

    def test_named_zone_aliases(self) -> None:
        cases = {
            "UTC": "20260302T143000Z",
            "GMT": "20260302T143000Z",
            "EST": "20260302T193000Z",
            "EDT": "20260302T183000Z",
            "CST": "20260302T203000Z",
            "CDT": "20260302T193000Z",
            "PST": "20260302T223000Z",
            "PDT": "20260302T213000Z",
            "CET": "20260302T133000Z",
        }
        for zone, want in cases.items():
            result, fixes = self.render.compute(_card(start_date="2026-03-02", start_time="14:30", tz_offset=zone))
            self.assertEqual(fixes, [], zone)
            assert result is not None
            self.assertEqual(result["dtstart_utc"], want, zone)

    def test_numeric_offsets(self) -> None:
        cases = {
            "-05:00": "20260302T193000Z",
            "-04:00": "20260302T183000Z",
            "+01:00": "20260302T133000Z",
            "+05:45": "20260302T084500Z",
            "-03:30": "20260302T180000Z",
            "+00:00": "20260302T143000Z",
            "+14:00": "20260302T003000Z",
            "-10:00": "20260303T003000Z",
        }
        for zone, want in cases.items():
            result, fixes = self.render.compute(
                _card(start_date="2026-03-02", start_time="14:30", tz_offset=zone)
            )
            self.assertEqual(fixes, [], zone)
            assert result is not None
            self.assertEqual(result["dtstart_utc"], want, zone)

    def test_crosses_midnight_forward_and_backward(self) -> None:
        result, fixes = self.render.compute(_card(start_date="2026-03-02", start_time="21:30", tz_offset="-05:00"))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertEqual(result["dtstart_utc"], "20260303T023000Z")
        result, fixes = self.render.compute(_card(start_date="2026-04-15", start_time="06:05", tz_offset="+09:00"))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertEqual(result["dtstart_utc"], "20260414T210500Z")

    def test_crosses_year_boundary(self) -> None:
        result, fixes = self.render.compute(
            _card(start_date="2026-12-31", start_time="22:30", tz_offset="-05:00", duration_minutes=120)
        )
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertEqual(result["dtstart_utc"], "20270101T033000Z")
        self.assertEqual(result["dtend_utc"], "20270101T053000Z")

    def test_duration_crosses_midnight(self) -> None:
        result, fixes = self.render.compute(
            _card(start_date="2026-03-02", start_time="23:30", tz_offset="UTC", duration_minutes=90)
        )
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertEqual(result["dtstart_utc"], "20260302T233000Z")
        self.assertEqual(result["dtend_utc"], "20260303T010000Z")

    def test_leap_day_is_real(self) -> None:
        result, fixes = self.render.compute(_card(start_date="2028-02-29"))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertEqual(result["dtstart_utc"], "20280229T090000Z")

    def test_invalid_dates_and_times_are_rejected(self) -> None:
        for card in (
            _card(start_date="2026-02-30"),
            _card(start_date="2026-13-01"),
            _card(start_time="24:00"),
            _card(start_time="12:60"),
            _card(start_time="9:00"),
        ):
            result, fixes = self.render.compute(card)
            self.assertIsNone(result)
            self.assertTrue(fixes)


class TestRecurrenceAndAlarm(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = _load("ics_calendar_render_rr", RENDERER)

    def test_rrule_shapes(self) -> None:
        cases = {
            "none": None,
            "daily": "FREQ=DAILY;COUNT=4",
            "weekly": "FREQ=WEEKLY;COUNT=4",
            "monthly": "FREQ=MONTHLY;COUNT=4",
            "weekdays": "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;COUNT=4",
        }
        for recurrence, want in cases.items():
            result, fixes = self.render.compute(_card(recurrence=recurrence, recurrence_count=4))
            self.assertEqual(fixes, [], recurrence)
            assert result is not None
            self.assertEqual(result["rrule"], want, recurrence)

    def test_none_ignores_a_stray_count(self) -> None:
        result, fixes = self.render.compute(_card(recurrence="none", recurrence_count=9))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertIsNone(result["rrule"])

    def test_recurring_event_needs_a_count(self) -> None:
        result, fixes = self.render.compute(_card(recurrence="weekly", recurrence_count=0))
        self.assertIsNone(result)
        self.assertTrue(any("recurrence_count" in line for line in fixes))

    def test_uid_and_dtstamp(self) -> None:
        result, fixes = self.render.compute(_card(event_id="EVT-0042"))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertEqual(result["uid"], "EVT-0042@p90.local")
        self.assertIn("DTSTAMP:" + result["dtstart_utc"], result["ics"])

    def test_alarm_present_only_with_a_reminder(self) -> None:
        result, fixes = self.render.compute(_card(reminder_minutes=25))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertIn("BEGIN:VALARM", result["ics"])
        self.assertIn("TRIGGER:-PT25M", result["ics"])
        for reminder in (0, 1, 90):
            result, fixes = self.render.compute(_card(reminder_minutes=reminder))
            self.assertEqual(fixes, [])
            assert result is not None
            self.assertEqual("BEGIN:VALARM" in result["ics"], reminder > 0)
        result, fixes = self.render.compute(_card(reminder_minutes=0))
        assert result is not None
        self.assertNotIn("TRIGGER:", result["ics"])

    def test_empty_location_is_omitted(self) -> None:
        result, fixes = self.render.compute(_card(location=""))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertNotIn("LOCATION:", result["ics"])


class TestEscapingAndFolding(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = _load("ics_calendar_render_esc", RENDERER)

    def test_commas_semicolons_and_backslashes_are_escaped(self) -> None:
        result, fixes = self.render.compute(
            _card(summary="Plan, review; phase 2", location="A\\B")
        )
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertIn("SUMMARY:Plan\\, review\\; phase 2", result["ics"])
        self.assertIn("LOCATION:A\\\\B", result["ics"])

    def test_newlines_are_escaped(self) -> None:
        result, fixes = self.render.compute(_card(location="Floor 1\nRoom 2"))
        self.assertEqual(fixes, [])
        assert result is not None
        self.assertIn("LOCATION:Floor 1\\nRoom 2", result["ics"])
        self.assertNotIn("LOCATION:Floor 1\n", result["ics"])

    def test_every_physical_line_folds_within_the_byte_limit(self) -> None:
        long_summary = "Readiness review " + " ".join(["checkpoint"] * 30)
        result, fixes = self.render.compute(_card(summary=long_summary))
        self.assertEqual(fixes, [])
        assert result is not None
        ics = result["ics"]
        self.assertTrue(ics.endswith("\r\n"))
        self.assertNotIn("\n", ics.replace("\r\n", ""))
        physical = ics.split("\r\n")
        self.assertGreater(len(physical), 14)
        for line in physical:
            self.assertLessEqual(len(line.encode("utf-8")), 75, line)
        unfolded: list[str] = []
        for line in physical[:-1]:
            if line.startswith(" ") and unfolded:
                unfolded[-1] += line[1:]
            else:
                unfolded.append(line)
        self.assertIn("SUMMARY:" + long_summary, unfolded)

    def test_output_is_deterministic(self) -> None:
        card = _card(recurrence="weekdays", recurrence_count=12, reminder_minutes=15)
        first, fixes = self.render.compute(card)
        second, fixes2 = self.render.compute(card)
        self.assertEqual(fixes, [])
        self.assertEqual(fixes2, [])
        self.assertEqual(first, second)


class TestRendererRejects(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = _load("ics_calendar_render_neg", RENDERER)

    def test_empty_and_malformed_input(self) -> None:
        for text in ("", "   ", "<<<P90_MALFORMED>>>", "no json here", "[1, 2]", "{}"):
            result, fixes = self.render.render_text(text)
            self.assertIsNone(result, text)
            self.assertTrue(fixes, text)
            self.assertTrue(all(line.startswith("FIX: ") for line in fixes), text)

    def test_missing_and_extra_keys(self) -> None:
        card = _card()
        del card["summary"]
        result, fixes = self.render.compute(card)
        self.assertIsNone(result)
        self.assertTrue(any("summary" in line for line in fixes))
        card = _card(extra_key="x")
        result, fixes = self.render.compute(card)
        self.assertIsNone(result)
        self.assertTrue(any("extra_key" in line for line in fixes))

    def test_bad_values(self) -> None:
        bad_cards = [
            _card(event_id="EVT 9000"),
            _card(event_id=""),
            _card(summary=""),
            _card(tz_offset="America/New_York"),
            _card(tz_offset="+15:00"),
            _card(duration_minutes=0),
            _card(duration_minutes=-5),
            _card(duration_minutes=True),
            _card(recurrence="biweekly"),
            _card(recurrence_count=-1),
            _card(reminder_minutes=-1),
            _card(reminder_minutes=3.5),
        ]
        for card in bad_cards:
            result, fixes = self.render.compute(card)
            self.assertIsNone(result, card)
            self.assertTrue(fixes, card)

    def test_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.txt"
            raw.write_text(json.dumps(_card()), encoding="utf-8")
            good = subprocess.run(
                [sys.executable, str(RENDERER), "--input", str(raw)], capture_output=True, text=True
            )
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(set(json.loads(good.stdout)), set(RESULT_KEYS))
            raw.write_text("{}", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(RENDERER), "--input", str(raw)], capture_output=True, text=True
            )
            self.assertEqual(bad.returncode, 1)
            self.assertTrue(bad.stdout.startswith("FIX: "))


class TestRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.check = _load("ics_calendar_check_rt2", CHECKER)
        cls.case = DEV[0]
        cls.expected = cls.case["expected"]

    def _output(self, **changes: Any) -> str:
        data = dict(self.expected)
        data.update(changes)
        return json.dumps(data, ensure_ascii=False)

    def test_rejects_parse_and_key_errors(self) -> None:
        for output in ("", "not json", "[]", "{}", json.dumps({"event_id": "x"})):
            self.assertTrue(self.check.check_runtime(self.case["input"], output), output)

    def test_rejects_bad_structure(self) -> None:
        ics = self.expected["ics"]
        broken = {
            "missing_version": ics.replace("VERSION:2.0\r\n", ""),
            "missing_end": ics.replace("END:VCALENDAR", ""),
            "missing_begin": ics.replace("BEGIN:VCALENDAR", ""),
            "bad_line_endings": ics.replace("\r\n", "\n"),
            "overlong_line": ics.replace("SUMMARY:Quarterly planning sync", "SUMMARY:" + "x" * 80),
        }
        for name, body in broken.items():
            self.assertTrue(self.check.check_runtime(self.case["input"], self._output(ics=body)), name)

    def test_rejects_field_mismatches(self) -> None:
        broken = {
            "event_id": "EVT-9999",
            "uid": "EVT-9999@p90.local",
            "dtstart_utc": "20260302T133000Z",
            "dtend_utc": "20260302T143000Z",
            "rrule": "FREQ=DAILY;COUNT=2",
            "reminder_minutes": 5,
        }
        for key, value in broken.items():
            self.assertTrue(self.check.check_runtime(self.case["input"], self._output(**{key: value})), key)

    def test_rejects_a_wrong_start_date(self) -> None:
        self.assertTrue(self.check.check_runtime(self.case["input"], self._output(dtstart_utc="20260303T143000Z")))
        self.assertTrue(self.check.check_runtime(self.case["input"], self._output(dtend_utc="20260302T161500Z")))

    def test_rejects_ungrounded_summary(self) -> None:
        ics = self.expected["ics"].replace("SUMMARY:Quarterly planning sync", "SUMMARY:Fabricated meeting")
        self.assertTrue(self.check.check_runtime(self.case["input"], self._output(ics=ics)))

    def test_accepts_the_expected_output(self) -> None:
        self.assertEqual(self.check.check_runtime(self.case["input"], self._output()), [])


class TestGrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.check = _load("ics_calendar_check_gr", CHECKER)

    def test_accepts_every_expected(self) -> None:
        for case in ALL:
            self.assertEqual(
                self.check.check_grade(case, json.dumps(case["expected"], ensure_ascii=False)), [], case["id"]
            )

    def test_rejects_a_peer_answer(self) -> None:
        for case in DEV[:3]:
            peer = next(other for other in HELDOUT if other["expected"] != case["expected"])
            self.assertTrue(self.check.check_grade(case, json.dumps(peer["expected"], ensure_ascii=False)))

    def test_rejects_a_mutated_ics(self) -> None:
        case = HELDOUT[0]
        data = dict(case["expected"])
        data["ics"] = data["ics"].replace("SUMMARY:", "SUMMARY:Wrong ")
        self.assertTrue(self.check.check_grade(case, json.dumps(data, ensure_ascii=False)))

    def test_rejects_a_missing_expected_field(self) -> None:
        case = dict(DEV[0])
        case["expected"] = {key: value for key, value in case["expected"].items() if key != "uid"}
        self.assertTrue(self.check.check_grade(case, json.dumps(DEV[0]["expected"], ensure_ascii=False)))

    def test_cli_both_phases(self) -> None:
        case = DEV[0]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.txt"
            out.write_text(json.dumps(case["expected"], ensure_ascii=False), encoding="utf-8")
            case_file = Path(tmp) / "case.json"
            case_file.write_text(json.dumps({"id": "runtime", "input": case["input"]}), encoding="utf-8")
            runtime = subprocess.run(
                [sys.executable, str(CHECKER), "runtime", "--case", str(case_file), "--output", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(runtime.returncode, 0, runtime.stdout)
            case_file.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
            grade = subprocess.run(
                [sys.executable, str(CHECKER), "grade", "--case", str(case_file), "--output", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(grade.returncode, 0, grade.stdout)
            out.write_text("{}", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(CHECKER), "grade", "--case", str(case_file), "--output", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertTrue(bad.stdout.startswith("FIX: "))


if __name__ == "__main__":
    unittest.main()
