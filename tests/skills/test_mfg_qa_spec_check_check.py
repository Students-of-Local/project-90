import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "mfg-qa-spec-check" / "scripts"
)
SKILL = SCRIPTS.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("mfg_qa_spec_check_check", SCRIPTS / "check.py")
RENDER = _load("mfg_qa_spec_check_render", SCRIPTS / "render.py")

INPUT = (
    "INCOMING FINAL INSPECTION\n"
    "Part No.: PIN-3341-A\n"
    "Lot No.: LOT-7751\n"
    "Spec: 5.00 mm  \u00b10.05\n"
    "Readings:\n"
    "S-1   5.02\n"
    "S-2   4.94\n"
    "S-3   5.05\n"
)

EXPECTED = {
    "lot_id": "LOT-7751",
    "part_number": "PIN-3341-A",
    "unit": "mm",
    "nominal": "5",
    "tol_plus": "0.05",
    "tol_minus": "0.05",
    "usl": "5.05",
    "lsl": "4.95",
    "samples": [
        {"sample_id": "S-1", "measured": "5.02", "status": "PASS"},
        {"sample_id": "S-2", "measured": "4.94", "status": "OOS_LOW"},
        {"sample_id": "S-3", "measured": "5.05", "status": "PASS"},
    ],
    "pass_count": 2,
    "fail_count": 1,
    "yield_pct": "66.67",
    "mean": "5.0033",
    "min_val": "4.94",
    "max_val": "5.05",
    "lot_disposition": "QUARANTINE",
}

CARD = {
    "lot_id": "LOT-7751",
    "part_number": "PIN-3341-A",
    "nominal": "5",
    "tol_plus": "0.05",
    "tol_minus": "0.05",
    "unit": "mm",
    "measurements": [
        {"sample_id": "S-1", "measured": "5.02"},
        {"sample_id": "S-2", "measured": "4.94"},
        {"sample_id": "S-3", "measured": "5.05"},
    ],
}


def case(expected=None):
    return {"id": "unit", "input": INPUT, "expected": expected or EXPECTED}


def report(**overrides):
    data = json.loads(json.dumps(EXPECTED))
    data.update(overrides)
    return json.dumps(data)


class MfgQaSpecCheckTest(unittest.TestCase):
    def assert_both_rejected(self, output):
        self.assertTrue(
            CHECK.check_runtime(INPUT, output), f"runtime accepted: {output!r}"
        )
        self.assertTrue(
            CHECK.check_grade(case(), output), f"grade accepted: {output!r}"
        )

    def assert_grade_rejected(self, output, expected=None):
        self.assertTrue(
            CHECK.check_grade(case(expected), output), f"grade accepted: {output!r}"
        )

    def test_expected_output_passes(self):
        self.assertEqual(CHECK.check_runtime(INPUT, report()), [])
        self.assertEqual(CHECK.check_grade(case(), report()), [])

    def test_renderer_builds_the_expected_report(self):
        rendered, fixes = RENDER.render(json.dumps(CARD))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered), EXPECTED)

    def test_renderer_splits_plus_minus_and_accepts_negative_magnitude(self):
        card = dict(CARD, tol_plus="\u00b10.05", tol_minus="-0.05")
        rendered, fixes = RENDER.render(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["tol_minus"], "0.05")
        self.assertEqual(CHECK.check_grade(case(), rendered), [])

    def test_renderer_parses_inch_fractions(self):
        card = {
            "lot_id": "JOB-9",
            "part_number": "WALL-C",
            "nominal": "16",
            "tol_plus": "1/2",
            "tol_minus": "1/2",
            "unit": "in",
            "measurements": [
                {"sample_id": "N-1", "measured": "15 5/8"},
                {"sample_id": "N-2", "measured": "16 1/2"},
            ],
        }
        sheet = (
            "FRAMING CHECK\nLot: JOB-9\nItem: WALL-C\n"
            "Spec: 16 in +1/2 / -1/2\nN-1 15 5/8\nN-2 16 1/2\n"
        )
        rendered, fixes = RENDER.render(json.dumps(card))
        self.assertEqual(fixes, [])
        data = json.loads(rendered)
        self.assertEqual(data["usl"], "16.5")
        self.assertEqual(data["samples"][0]["status"], "PASS")
        unit_case = {
            "id": "frac",
            "input": sheet,
            "expected": data,
        }
        self.assertEqual(CHECK.check_grade(unit_case, rendered), [])

    def test_empty_output_fails(self):
        self.assert_both_rejected("")

    def test_json_fence_fails(self):
        self.assert_both_rejected("```json\n" + report() + "\n```")

    def test_truncated_json_fails(self):
        self.assert_both_rejected(report()[:120])

    def test_wrong_measured_value_fails_grade(self):
        broken = json.loads(report())
        broken["samples"][0]["measured"] = "5.03"
        self.assert_both_rejected(json.dumps(broken))

    def test_wrong_status_fails(self):
        broken = json.loads(report())
        broken["samples"][1]["status"] = "PASS"
        broken["pass_count"] = 3
        broken["fail_count"] = 0
        broken["yield_pct"] = "100"
        broken["lot_disposition"] = "ACCEPT"
        self.assert_both_rejected(json.dumps(broken))

    def test_wrong_usl_fails(self):
        self.assert_both_rejected(report(usl="5.06"))

    def test_wrong_yield_fails(self):
        self.assert_both_rejected(report(yield_pct="66.66"))

    def test_wrong_mean_fails(self):
        self.assert_both_rejected(report(mean="5.0032"))

    def test_accept_with_a_failing_sample_fails(self):
        self.assert_both_rejected(report(lot_disposition="ACCEPT"))

    def test_missing_field_fails(self):
        broken = json.loads(report())
        del broken["mean"]
        self.assert_both_rejected(json.dumps(broken))

    def test_extra_field_fails(self):
        self.assert_both_rejected(report(notes="looks fine"))

    def test_extra_sample_fails_grade(self):
        broken = json.loads(report())
        broken["samples"].append(
            {"sample_id": "S-4", "measured": "5.00", "status": "PASS"}
        )
        self.assert_grade_rejected(json.dumps(broken))

    def test_dropped_sample_fails_grade(self):
        broken = json.loads(report())
        broken["samples"] = broken["samples"][:2]
        self.assert_grade_rejected(json.dumps(broken))

    def test_wrong_unit_fails_grade(self):
        self.assert_grade_rejected(report(unit="in"))

    def test_cross_case_answer_fails_grade(self):
        other = dict(EXPECTED)
        other["lot_id"] = "LOT-1122"
        other["part_number"] = "PIN-9999-B"
        self.assert_grade_rejected(report(), expected=other)

    def test_renderer_rejects_a_minimum_only_card(self):
        card = dict(CARD, measurements=[])
        rendered, fixes = RENDER.render(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(fixes)

    def test_renderer_rejects_unparseable_number(self):
        card = dict(CARD, nominal="five")
        rendered, fixes = RENDER.render(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(any("nominal" in line for line in fixes))

    def test_manifest_probes_render_to_distinct_reports(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        rendered = []
        for probe in probes:
            output, fixes = RENDER.render(json.dumps(probe))
            self.assertEqual(fixes, [])
            rendered.append(output)
        self.assertNotEqual(rendered[0], rendered[1])

    def test_renderer_drops_a_parameter_name_from_the_size(self):
        card = dict(CARD, nominal="Ra 3.2", unit="um")
        rendered, fixes = RENDER.render(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["nominal"], "3.2")

    def test_report_phase_rejects_a_transcription_card(self):
        issues = CHECK.check_runtime(INPUT, json.dumps(CARD))
        self.assertTrue(issues)
        self.assertIn("card", issues[0].lower())


if __name__ == "__main__":
    unittest.main()
