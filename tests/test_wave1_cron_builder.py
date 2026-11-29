"""Unit tests for the Wave 1 `cron-builder` skill, renderer, two-layer checker, and eval splits."""
from __future__ import annotations

import json
import re
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402


class TestWave1CronBuilder(unittest.TestCase):
    skill_dir = ROOT / "skills" / "cron-builder"
    renderer = skill_dir / "scripts" / "render.py"
    checker = skill_dir / "scripts" / "check.py"

    def setUp(self) -> None:
        self.dev_list = load_jsonl(self.skill_dir / "evals" / "dev.jsonl")
        self.heldout_list = load_jsonl(self.skill_dir / "evals" / "heldout.jsonl")
        self.dev = {c["id"]: c for c in self.dev_list}
        self.heldout = {c["id"]: c for c in self.heldout_list}

    def test_manifest_skill_md_and_security_scan(self) -> None:
        errors = validate_skill("cron-builder", ROOT)
        self.assertEqual(errors, [], f"Skill validation failed: {errors}")

        spec = load_skill("cron-builder", ROOT)
        self.assertEqual(spec.manifest["id"], "cron-builder")
        self.assertEqual(spec.manifest["domain"], "devops-sysadmin")
        self.assertEqual(spec.manifest["fulfills"], ["cron-builder"])
        self.assertEqual(spec.manifest["max_params_b"], 3.0)
        self.assertEqual(spec.manifest["max_attempts"], 3)
        self.assertEqual(spec.manifest["think"], False)

        skill_md = spec.skill_md_path.read_text(encoding="utf-8")
        self.assertLessEqual(len(skill_md.splitlines()), 115)
        self.assertNotIn("```", skill_md)

        report = scan_path(self.skill_dir, strict=True)
        self.assertTrue(report.passed, f"Security scan failed: {report.findings}")
        self.assertEqual(report.findings, [])

    def test_eval_splits_counts_disjointness_and_diversity(self) -> None:
        self.assertGreaterEqual(len(self.dev_list), 25)
        self.assertGreaterEqual(len(self.heldout_list), 20)

        dev_ids = {c["id"] for c in self.dev_list}
        ho_ids = {c["id"] for c in self.heldout_list}
        self.assertEqual(len(dev_ids), len(self.dev_list))
        self.assertEqual(len(ho_ids), len(self.heldout_list))
        self.assertEqual(dev_ids & ho_ids, set())

        dev_inputs = {c["input"].strip() for c in self.dev_list}
        ho_inputs = {c["input"].strip() for c in self.heldout_list}
        self.assertEqual(dev_inputs & ho_inputs, set())

        dev_crons = {c["expected"]["cron"] for c in self.dev_list}
        ho_crons = {c["expected"]["cron"] for c in self.heldout_list}
        self.assertEqual(len(dev_crons), len(self.dev_list))
        self.assertEqual(len(ho_crons), len(self.heldout_list))
        self.assertEqual(dev_crons & ho_crons, set())

        skill_md = (self.skill_dir / "SKILL.md").read_text(encoding="utf-8")
        example_crons = set(re.findall(r'"cron":\s*"([^"]+)"', skill_md))
        for m in re.finditer(
            r'\{\s*"minute":\s*"([^"]+)"\s*,\s*"hour":\s*"([^"]+)"\s*,\s*"day_of_month":\s*"([^"]+)"\s*,\s*"month":\s*"([^"]+)"\s*,\s*"day_of_week":\s*"([^"]+)"\s*\}',
            skill_md,
        ):
            example_crons.add(" ".join(m.groups()))
        for line in skill_md.splitlines():
            line_s = line.strip()
            if line_s.startswith("{") and line_s.endswith("}") and "every_n_minutes" in line_s:
                rr = run_renderer(
                    self.renderer,
                    line_s,
                    {"id": "skill-ex", "input": "Anchor UTC: 2026-01-01T00:00:00Z\nSchedule"},
                )
                self.assertTrue(rr.passed, rr.output)
                example_crons.add(json.loads(rr.output)["cron"])
        self.assertGreaterEqual(len(example_crons), 3)
        self.assertEqual(example_crons & dev_crons, set())
        self.assertEqual(example_crons & ho_crons, set())

    def test_renderer_valid_messy_and_canonicalization(self) -> None:
        case = self.dev["dev-05-weekday-standup-fix"]
        payload = {"id": case["id"], "input": case["input"]}

        # Named weekdays, extra whitespace, optional summary omitted
        raw1 = json.dumps({"cron": "  15   9   *   *   Mon-Fri  "})
        res1 = run_renderer(self.renderer, raw1, payload)
        self.assertTrue(res1.passed, res1.output)
        out1 = json.loads(res1.output)
        self.assertEqual(out1["cron"], "15 9 * * 1-5")
        self.assertEqual(out1["anchor_utc"], case["expected"]["anchor_utc"])
        self.assertEqual(out1["next_5_utc"], case["expected"]["next_5_utc"])

        # Named months and Sunday=7 canonicalization
        q_case = self.dev["dev-11-quarterly-first-day"]
        raw2 = json.dumps({"cron": "5 0 1 jan,APR,jul,OCT *", "summary": "Quarterly start"})
        res2 = run_renderer(self.renderer, raw2, {"id": q_case["id"], "input": q_case["input"]})
        self.assertTrue(res2.passed, res2.output)
        out2 = json.loads(res2.output)
        self.assertEqual(out2["cron"], "5 0 1 1,4,7,10 *")
        self.assertEqual(out2["next_5_utc"], q_case["expected"]["next_5_utc"])

        sun_case = self.dev["dev-13-sunday-evening-tz"]
        raw3 = json.dumps({"cron": "45 22 * * 7", "summary": "Sunday backup"})
        res3 = run_renderer(self.renderer, raw3, {"id": sun_case["id"], "input": sun_case["input"]})
        self.assertTrue(res3.passed, res3.output)
        self.assertEqual(json.loads(res3.output)["cron"], "45 22 * * 0")

        # Named 5-field JSON card support
        named_raw = json.dumps(
            {
                "minute": "45",
                "hour": "22",
                "day_of_month": "*",
                "month": "*",
                "day_of_week": "SUN",
            }
        )
        res_named = run_renderer(self.renderer, named_raw, {"id": sun_case["id"], "input": sun_case["input"]})
        self.assertTrue(res_named.passed, res_named.output)
        self.assertEqual(json.loads(res_named.output)["cron"], "45 22 * * 0")
        self.assertEqual(json.loads(res_named.output)["next_5_utc"], sun_case["expected"]["next_5_utc"])

        # Semantic 8-field schedule card support
        sem_raw = json.dumps(
            {
                "every_n_minutes": None,
                "every_n_hours": None,
                "times_utc": ["22:45"],
                "hour_range": None,
                "minutes_in_hour": None,
                "days_of_month": None,
                "months": None,
                "weekdays": ["sun"],
            }
        )
        res_sem = run_renderer(self.renderer, sem_raw, {"id": sun_case["id"], "input": sun_case["input"]})
        self.assertTrue(res_sem.passed, res_sem.output)
        self.assertEqual(json.loads(res_sem.output)["cron"], "45 22 * * 0")
        self.assertEqual(json.loads(res_sem.output)["next_5_utc"], sun_case["expected"]["next_5_utc"])

    def test_renderer_rejects_invalid_inputs(self) -> None:
        case = self.dev["dev-01-heartbeat-10m"]
        payload = {"id": case["id"], "input": case["input"]}

        bad_inputs = [
            ("", "empty"),
            ("```json\n{\"cron\": \"*/10 * * * *\"}\n```", "markdown code fences"),
            ("Sure! {\"cron\": \"*/10 * * * *\"}", "raw JSON object"),
            ("{bad json}", "Invalid JSON"),
            (json.dumps({"summary": "missing cron"}), "Missing required JSON key"),
            (json.dumps({"cron": "@daily"}), "macro"),
            (json.dumps({"cron": "0 */10 * * * *"}), "5 whitespace-separated fields"),
            (json.dumps({"cron": "*/0 * * * *"}), "Step in minute field must be >= 1"),
            (json.dumps({"cron": "0 20-10 * * *"}), "start (20) > end (10)"),
            (json.dumps({"cron": "5/10 * * * *"}), "requires '*' or a range"),
            (json.dumps({"cron": "0 0 30 2 *"}), "Impossible schedule"),
        ]
        for raw, expected_substr in bad_inputs:
            with self.subTest(raw=raw):
                res = run_renderer(self.renderer, raw, payload)
                self.assertFalse(res.passed, f"Expected failure for {raw!r}")
                self.assertIn("FIX:", res.output)
                self.assertIn(expected_substr, res.output)

    def test_checker_runtime_positive_and_negative_cases(self) -> None:
        case = self.dev["dev-01-heartbeat-10m"]
        runtime_case = {"id": case["id"], "input": case["input"]}
        good_out = json.dumps(case["expected"])
        res_ok = run_checker(self.checker, "runtime", runtime_case, good_out)
        self.assertTrue(res_ok.passed, res_ok.output)

        # 1. Markdown fences
        res_fence = run_checker(self.checker, "runtime", runtime_case, f"```json\n{good_out}\n```")
        self.assertFalse(res_fence.passed)
        self.assertIn("markdown code fences", res_fence.output)

        # 2. Bad cron syntax (step 0 and inverted range)
        bad_step = json.dumps({**case["expected"], "cron": "*/0 * * * *"})
        res_step = run_checker(self.checker, "runtime", runtime_case, bad_step)
        self.assertFalse(res_step.passed)
        self.assertIn(">= 1", res_step.output)

        bad_range = json.dumps({**case["expected"], "cron": "0 17-9 * * *"})
        res_range = run_checker(self.checker, "runtime", runtime_case, bad_range)
        self.assertFalse(res_range.passed)
        self.assertIn("start (17) > end (9)", res_range.output)

        # 3. Out-of-range hour (24)
        bad_hour = json.dumps({**case["expected"], "cron": "0 24 * * *"})
        res_hour = run_checker(self.checker, "runtime", runtime_case, bad_hour)
        self.assertFalse(res_hour.passed)
        self.assertIn("out of range", res_hour.output)

        # 4. Wrong next_5_utc (off by 10m and <= anchor)
        wrong_next = list(case["expected"]["next_5_utc"])
        wrong_next[0] = "2026-04-03T14:15:00Z"
        res_wrong_ts = run_checker(
            self.checker,
            "runtime",
            runtime_case,
            json.dumps({**case["expected"], "next_5_utc": wrong_next}),
        )
        self.assertFalse(res_wrong_ts.passed)
        self.assertIn("does not match cron", res_wrong_ts.output)

        le_anchor = ["2026-04-03T14:00:00Z", *case["expected"]["next_5_utc"][:4]]
        res_le = run_checker(
            self.checker,
            "runtime",
            runtime_case,
            json.dumps({**case["expected"], "next_5_utc": le_anchor}),
        )
        self.assertFalse(res_le.passed)
        self.assertIn("strictly after Anchor UTC", res_le.output)

        # 5. Wrong anchor_utc
        res_anchor = run_checker(
            self.checker,
            "runtime",
            runtime_case,
            json.dumps({**case["expected"], "anchor_utc": "2026-04-03T14:00:00Z"}),
        )
        self.assertFalse(res_anchor.passed)
        self.assertIn("anchor_utc", res_anchor.output)

        # 6. Impossible Feb 30 schedule
        feb30 = json.dumps({**case["expected"], "cron": "0 0 30 2 *"})
        res_feb30 = run_checker(self.checker, "runtime", runtime_case, feb30)
        self.assertFalse(res_feb30.passed)
        self.assertIn("Impossible schedule", res_feb30.output)

    def test_all_golden_dev_and_heldout_cases_render_and_grade_pass(self) -> None:
        for split_name, cases in (("dev", self.dev_list), ("heldout", self.heldout_list)):
            for case in cases:
                with self.subTest(split=split_name, case_id=case["id"]):
                    raw_student = json.dumps({"cron": case["expected"]["cron"], "summary": f"Schedule for {case['id']}"})
                    runtime_payload = {"id": case["id"], "input": case["input"]}
                    rendered = run_renderer(self.renderer, raw_student, runtime_payload)
                    self.assertTrue(rendered.passed, f"{case['id']} render failed: {rendered.output}")

                    rt = run_checker(self.checker, "runtime", runtime_payload, rendered.output)
                    self.assertTrue(rt.passed, f"{case['id']} runtime failed: {rt.output}")

                    gr = run_checker(self.checker, "grade", case, rendered.output)
                    self.assertTrue(gr.passed, f"{case['id']} grade failed: {gr.output}")

    def test_grade_equivalence_and_posix_dom_dow_union_semantics(self) -> None:
        # */30 equivalent to 0,30
        anchor = "2026-05-04T00:00:00Z"  # Monday
        synthetic_case = {
            "id": "syn-equiv-30",
            "input": f"Anchor UTC: {anchor}\nRun every 30 minutes.",
            "expected": {
                "cron": "*/30 * * * *",
                "anchor_utc": anchor,
                "next_5_utc": [
                    "2026-05-04T00:30:00Z",
                    "2026-05-04T01:00:00Z",
                    "2026-05-04T01:30:00Z",
                    "2026-05-04T02:00:00Z",
                    "2026-05-04T02:30:00Z",
                ],
            },
        }
        rendered_equiv = run_renderer(
            self.renderer,
            json.dumps({"cron": "0,30 * * * *", "summary": "Every 30m"}),
            {"id": synthetic_case["id"], "input": synthetic_case["input"]},
        )
        self.assertTrue(rendered_equiv.passed, rendered_equiv.output)
        res_equiv = run_checker(self.checker, "grade", synthetic_case, rendered_equiv.output)
        self.assertTrue(res_equiv.passed, res_equiv.output)

        # Wrong cron fails grade even if runtime passes
        rendered_wrong = run_renderer(
            self.renderer,
            json.dumps({"cron": "*/15 * * * *", "summary": "Wrong cadence"}),
            {"id": synthetic_case["id"], "input": synthetic_case["input"]},
        )
        self.assertTrue(rendered_wrong.passed)
        res_wrong = run_checker(self.checker, "grade", synthetic_case, rendered_wrong.output)
        self.assertFalse(res_wrong.passed)
        self.assertIn("not POSIX-equivalent", res_wrong.output)

        # Next 5 fires match on Monday..Friday, but 0 9 * * * != 0 9 * * 1-5
        weekday_case = {
            "id": "syn-weekday-9am",
            "input": f"Anchor UTC: {anchor}\nWeekdays at 09:00 UTC.",
            "expected": {
                "cron": "0 9 * * 1-5",
                "anchor_utc": anchor,
                "next_5_utc": [
                    "2026-05-04T09:00:00Z",
                    "2026-05-05T09:00:00Z",
                    "2026-05-06T09:00:00Z",
                    "2026-05-07T09:00:00Z",
                    "2026-05-08T09:00:00Z",
                ],
            },
        }
        rendered_daily = run_renderer(
            self.renderer,
            json.dumps({"cron": "0 9 * * *"}),
            {"id": weekday_case["id"], "input": weekday_case["input"]},
        )
        self.assertTrue(rendered_daily.passed)
        res_daily = run_checker(self.checker, "grade", weekday_case, rendered_daily.output)
        self.assertFalse(res_daily.passed)
        self.assertIn("not POSIX-equivalent", res_daily.output)

        # Trap: 0 9 1-31 * 1-5 runs every day due to POSIX OR rule, NOT weekdays only!
        rendered_1_31 = run_renderer(
            self.renderer,
            json.dumps({"cron": "0 9 1-31 * 1-5"}),
            {"id": weekday_case["id"], "input": weekday_case["input"]},
        )
        self.assertTrue(rendered_1_31.passed)
        res_1_31 = run_checker(self.checker, "grade", weekday_case, rendered_1_31.output)
        self.assertFalse(res_1_31.passed)
        self.assertIn("not POSIX-equivalent", res_1_31.output)

        # DOM/DOW POSIX union semantics (dev-19: 10th of month OR every Wednesday)
        union_case = self.dev["dev-19-dom-dow-or-union"]
        self.assertEqual(
            union_case["expected"]["next_5_utc"],
            [
                "2026-05-06T08:00:00Z",  # Wed
                "2026-05-10T08:00:00Z",  # Sun 10th
                "2026-05-13T08:00:00Z",  # Wed
                "2026-05-20T08:00:00Z",  # Wed
                "2026-05-27T08:00:00Z",  # Wed
            ],
        )
        # Missing DOM or missing DOW must fail grade
        for bad_union in ("0 8 10 * *", "0 8 * * 3"):
            r_bad = run_renderer(self.renderer, json.dumps({"cron": bad_union}), {"id": union_case["id"], "input": union_case["input"]})
            self.assertTrue(r_bad.passed)
            g_bad = run_checker(self.checker, "grade", union_case, r_bad.output)
            self.assertFalse(g_bad.passed, f"Expected {bad_union!r} to fail grade against OR union")

    def test_leap_year_century_skip_speed(self) -> None:
        t0 = time.perf_counter()
        res = run_renderer(
            self.renderer,
            json.dumps({"cron": "0 0 29 2 *"}),
            {"id": "leap-2100", "input": "Anchor UTC: 2096-03-01T00:00:00Z\nEvery Feb 29 midnight UTC."},
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertTrue(res.passed, res.output)
        data = json.loads(res.output)
        self.assertEqual(
            data["next_5_utc"],
            [
                "2104-02-29T00:00:00Z",
                "2108-02-29T00:00:00Z",
                "2112-02-29T00:00:00Z",
                "2116-02-29T00:00:00Z",
                "2120-02-29T00:00:00Z",
            ],
        )
        self.assertLess(elapsed_ms, 2000.0)


if __name__ == "__main__":
    unittest.main()
