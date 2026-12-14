import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "cx-comm-clawback-90d-calc"
TASKS = [
    "cx-comm-clawback-90d-calc",
    "cx-comm-draw-balance-ledger",
    "cx-comm-payroll-export-tie",
    "cx-commit-overage-trueup-sim",
    "cx-community-thread-faq-draft",
    "cx-comp-matrix-source-cite",
    "cx-comp-plan-curve-sim",
    "cx-connector-oauth-sync-alert",
    "cx-consent-optin-jurisdiction",
    "cx-consignment-sellthru-tieout",
    "cx-contact-dedupe-optin-keep",
    "cx-contact-rate-per-order",
    "cx-content-brief-entity-lint",
    "cx-content-l10n-glossary-qa",
    "cx-content-yoy-decay-audit",
    "cx-contract-commit-slip-audit",
    "cx-contraction-vs-churn-split",
    "cx-coppa-minor-purge-check",
    "cx-coterm-add-on-prorate-calc",
    "cx-cpi-renewal-uplift-calc",
]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("cx_comm_render", SKILL / "scripts" / "render.py")
check = _load("cx_comm_check", SKILL / "scripts" / "check.py")
DEV = [
    json.loads(line)
    for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
HELD = [
    json.loads(line)
    for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
ALL = DEV + HELD
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))


def _card(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": lines}, ensure_ascii=False, separators=(",", ":"))


def _expected_json(case):
    return json.dumps(case["expected"], ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _canonical_case(task_id):
    return next(case for case in DEV if case["task_id"] == task_id)


def _lines_of(case):
    return json.loads(case["input"])["lines"]


class TestManifestContract(unittest.TestCase):
    def test_fulfills_and_schema(self):
        self.assertEqual(MANIFEST["fulfills"], TASKS)
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(schema["properties"]["task_id"]["enum"], TASKS)
        self.assertEqual(schema["properties"]["lines"], {"type": "array", "items": {"type": "string"}})
        self.assertEqual(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")

    def test_probes_render_distinct(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        self.assertNotEqual(json.dumps(probes[0], sort_keys=True), json.dumps(probes[1], sort_keys=True))
        rendered = [render.render(json.dumps(probe, separators=(",", ":"))) for probe in probes]
        self.assertEqual(len(set(rendered)), 2)
        for probe, out in zip(probes, rendered):
            self.assertIn(probe["task_id"], TASKS)
            self.assertEqual(json.loads(out)["task_id"], probe["task_id"])

    def test_skill_md_is_compact_ascii(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 85)
        self.assertTrue(all(ord(ch) < 128 for ch in text))
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("unlock", text)
        for task in TASKS:
            self.assertIn(task, text)


class TestParserTolerance(unittest.TestCase):
    def test_bullets_equals_and_heading_lines(self):
        case = _canonical_case("cx-comm-clawback-90d-calc")
        plain = render.render(_card(case["task_id"], _lines_of(case)))
        noisy_lines = ["Clawback brief for review", "task: cx-comm-clawback-90d-calc"]
        for line in _lines_of(case):
            label, value = line.split(":", 1)
            noisy_lines.append("* " + label + "= " + value.strip())
        noisy = render.render(_card(case["task_id"], noisy_lines))
        self.assertEqual(plain, noisy)

    def test_task_lines_are_ignored(self):
        case = _canonical_case("cx-cpi-renewal-uplift-calc")
        lines = ["task_id: cx-cpi-renewal-uplift-calc"]
        lines.extend(_lines_of(case))
        self.assertEqual(render.render(_card(case["task_id"], lines)), _expected_json(case))


class TestFixRecovery(unittest.TestCase):
    def test_angle_placeholder_rejected(self):
        lines = list(_lines_of(_canonical_case("cx-comm-clawback-90d-calc")))
        lines[3] = "deals: <DEAL>|2030-01-01|2030-02-01|100000"
        with self.assertRaises(render.CardError) as caught:
            render.render(_card("cx-comm-clawback-90d-calc", lines))
        self.assertEqual(str(caught.exception), "FIX: copy real data lines from the brief, never angle-bracket placeholders")

    def test_misroute_names_other_task(self):
        other = _canonical_case("cx-contact-dedupe-optin-keep")
        with self.assertRaises(render.CardError) as caught:
            render.render(_card("cx-comm-clawback-90d-calc", _lines_of(other)))
        self.assertIn("cx-contact-dedupe-optin-keep", str(caught.exception))
        self.assertIn("set task_id to", str(caught.exception))

    def test_wrong_label_set_rejected(self):
        lines = ["meta: as_of=2026-01-05|entity=Nowhere", "terms: window_days=90|term_days=365"]
        with self.assertRaises(render.CardError):
            render.render(_card("cx-comm-clawback-90d-calc", lines))

    def test_empty_card_rejected(self):
        with self.assertRaises(render.CardError):
            render.render("")


class TestGrounding(unittest.TestCase):
    def test_cross_case_runtime_rejected(self):
        first = _canonical_case("cx-comm-clawback-90d-calc")
        peer = next(case for case in HELD if case["task_id"] == "cx-comm-clawback-90d-calc")
        peer_output = _expected_json(peer)
        self.assertTrue(check.check_runtime(first["input"], peer_output))
        self.assertTrue(check.check_grade(first, peer_output))

    def test_grounded_output_passes(self):
        case = _canonical_case("cx-cpi-renewal-uplift-calc")
        self.assertEqual(check.check_runtime(case["input"], _expected_json(case)), [])
        self.assertEqual(check.check_grade(case, _expected_json(case)), [])

    def test_tampered_result_rejected(self):
        case = _canonical_case("cx-comm-payroll-export-tie")
        payload = json.loads(_expected_json(case))
        payload["result"]["batch_cents"] = payload["result"]["batch_cents"] + 1
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))
        self.assertTrue(check.check_grade(case, json.dumps(payload)))

    def test_copied_entity_case_mismatch_rejected(self):
        case = _canonical_case("cx-consent-optin-jurisdiction")
        payload = json.loads(_expected_json(case))
        payload["entity"] = payload["entity"].lower()
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))
        self.assertTrue(check.check_grade(case, json.dumps(payload)))


class TestCliRoundTrip(unittest.TestCase):
    def test_all_80_cases(self):
        for case in ALL:
            with tempfile.TemporaryDirectory() as tmp:
                tmpdir = Path(tmp)
                card_path = tmpdir / "card.json"
                case_path = tmpdir / "case.json"
                out_path = tmpdir / "out.json"
                card_path.write_text(case["input"], encoding="utf-8")
                case_path.write_text(json.dumps(case), encoding="utf-8")
                out_path.write_text(_expected_json(case), encoding="utf-8")
                rendered = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(card_path)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(rendered.returncode, 0, case["id"])
                self.assertEqual(rendered.stdout.strip(), _expected_json(case), case["id"])
                for phase in ("runtime", "grade"):
                    graded = subprocess.run(
                        [
                            sys.executable,
                            str(SKILL / "scripts" / "check.py"),
                            phase,
                            "--case",
                            str(case_path),
                            "--output",
                            str(out_path),
                        ],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(graded.returncode, 0, (case["id"], phase, graded.stdout))
                    self.assertEqual(graded.stdout.strip(), "PASS", (case["id"], phase))

    def test_mode_flag_matches_positional(self):
        case = _canonical_case("cx-comp-plan-curve-sim")
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            case_path = tmpdir / "case.json"
            out_path = tmpdir / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(_expected_json(case), encoding="utf-8")
            for phase in ("runtime", "grade"):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(SKILL / "scripts" / "check.py"),
                        "--mode",
                        phase,
                        "--case",
                        str(case_path),
                        "--output",
                        str(out_path),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, (phase, result.stdout))


if __name__ == "__main__":
    unittest.main()
