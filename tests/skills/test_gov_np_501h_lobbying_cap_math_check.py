import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "gov-np-501h-lobbying-cap-math"
SCRIPTS = SKILL / "scripts"

TASKS = [
    "gov-np-501h-lobbying-cap-math",
    "gov-np-990-sched-a-33pct-test",
    "gov-np-990-sched-b-5k-redact",
    "gov-np-990-sched-g-event-net",
    "gov-np-990-sched-j-exec-comp",
    "gov-np-990-sched-o-gov-check",
    "gov-np-990-tier-threshold-select",
    "gov-np-990pf-5pct-payout-math",
    "gov-np-animal-shelter-intake-fee",
    "gov-np-annual-meeting-ballot-dedup",
    "gov-np-annual-tithe-250-stmt",
    "gov-np-appeal-mail-suppress-list",
    "gov-np-assoc-ceu-pdh-attendance",
    "gov-np-benevolence-fund-cap-audit",
    "gov-np-bequest-expectancy-log",
    "gov-np-bike-coop-earnabike-log",
    "gov-np-blood-drive-slot-break",
    "gov-np-board-termlimit-quorum",
    "gov-np-booster-concession-split",
    "gov-np-building-campaign-loan-tie",
]


def _load(name):
    spec = importlib.util.spec_from_file_location("gov_np_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("render")
check = _load("check")
DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
BY_TASK = {task: [case for case in ALL if case["task_id"] == task] for task in TASKS}


def card_of(case):
    return json.dumps(
        {"task_id": case["task_id"], "lines": case["input"].splitlines()},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def expected_text(case):
    return json.dumps(case["expected"], ensure_ascii=False, separators=(",", ":"))


def out_kv(case, key):
    for line in case["expected"]["lines"][4:]:
        head, sep, value = line.partition("=")
        if sep and head == key:
            return value
    raise AssertionError("missing " + key)


def row_kv(case, rid, key):
    prefix = rid + ": "
    for line in case["expected"]["lines"][4:]:
        if line.startswith(prefix):
            for part in line[len(prefix):].split():
                head, sep, value = part.partition("=")
                if sep and head == key:
                    return value
    raise AssertionError("missing " + rid + "." + key)


def run_cli(args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=60)


class TestInventory(unittest.TestCase):
    def test_counts_disjointness_and_shape(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual(len({case["id"] for case in ALL}), 80)
        self.assertFalse({case["id"] for case in DEV} & {case["id"] for case in HELD})
        self.assertFalse({case["input"] for case in DEV} & {case["input"] for case in HELD})
        counts = Counter(case["task_id"] for case in HELD)
        for task in TASKS:
            self.assertEqual(counts[task], 3, task)
            self.assertEqual(sum(1 for case in DEV if case["task_id"] == task), 1, task)
            distinct = {json.dumps(case["expected"], sort_keys=True) for case in HELD if case["task_id"] == task}
            self.assertEqual(len(distinct), 3, task)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL}), 80)

    def test_every_brief_is_four_ascii_lines_under_195(self):
        cues = set()
        for case in ALL:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(case["input"]), 195, case["id"])
            self.assertTrue(all(ord(ch) < 128 for ch in case["input"]), case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertIn(": ", lines[2], case["id"])
            self.assertIn(": ", lines[3], case["id"])
            cues.add(lines[0])
        self.assertEqual(len(cues), 20)

    def test_param_and_record_keys_are_unique_per_task(self):
        param_keys = {line.split(":", 1)[0] for case in DEV for line in [case["input"].splitlines()[2]]}
        record_keys = {line.split(":", 1)[0] for case in DEV for line in [case["input"].splitlines()[3]]}
        self.assertEqual(len(param_keys), 20)
        self.assertEqual(len(record_keys), 20)
        self.assertEqual(set(render.PARAM_KEYS.values()), set(TASKS))
        self.assertEqual(set(render.ROW_KEYS.values()), set(TASKS))
        self.assertEqual(set(check.PARAM_KEYS.values()), set(TASKS))
        self.assertEqual(set(check.ROW_KEYS.values()), set(TASKS))

    def test_expected_is_grounded_in_the_brief(self):
        for case in ALL:
            lines = case["input"].splitlines()
            expected = case["expected"]
            self.assertEqual(expected["task_id"], case["task_id"], case["id"])
            self.assertEqual(expected["lines"][:4], lines, case["id"])
            self.assertEqual(expected["proof"], render.proof_of(expected["lines"]), case["id"])
            self.assertLessEqual(len(expected["lines"]), 16, case["id"])

    def test_every_task_has_a_solver_and_a_grade(self):
        self.assertEqual(len(render.SOLVERS), 20)
        self.assertEqual(len(set(render.SOLVERS.values())), 20)
        self.assertEqual(len(check.SOLVERS), 20)
        self.assertEqual(len(check.GRADERS), 20)
        self.assertEqual(len(set(check.GRADERS.values())), 20)
        self.assertEqual(set(render.SOLVERS), set(TASKS))
        self.assertEqual(set(check.GRADERS), set(TASKS))


class TestManifestAndSkill(unittest.TestCase):
    def test_manifest_flat_contract(self):
        for key in (
            "id", "version", "title", "description", "fulfills", "max_params_b",
            "max_attempts", "temperature", "max_tokens", "think", "runtime_reads_input",
            "checker", "renderer", "output_schema", "honesty_probe_inputs",
        ):
            self.assertIn(key, MANIFEST, key)
        self.assertEqual(MANIFEST["id"], "gov-np-501h-lobbying-cap-math")
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["fulfills"], TASKS)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertFalse(MANIFEST["think"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})

    def test_output_schema_is_flat_two_key(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], TASKS)
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["items"], {"type": "string"})
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_verification_mirrors_probes(self):
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertEqual(verification["max_attempts"], 3)
        self.assertTrue(verification["runtime_reads_input"])
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASKS)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)

    def test_skill_md_limits(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 105)
        self.assertTrue(all(ord(ch) < 128 for ch in text))
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("unlock", text.lower())
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        rows = [line for line in text.splitlines() if line.startswith("| gov-np-")]
        self.assertEqual(len(rows), 20)
        for task in TASKS:
            self.assertIn(task, text)
        for case in DEV:
            cue = case["input"].splitlines()[0][len("Task: "):]
            self.assertIn("| " + cue + " |", text)


class TestRenderer(unittest.TestCase):
    def test_renderer_matches_every_expected(self):
        for case in ALL:
            self.assertEqual(render.render(card_of(case)), expected_text(case), case["id"])

    def test_renderer_rejects_bad_cards(self):
        case = DEV[0]
        with self.assertRaises(render.BriefError):
            render.render("")
        with self.assertRaises(render.BriefError):
            render.render("{}")
        with self.assertRaises(render.BriefError):
            render.render("not json at all")
        extra = json.loads(card_of(case))
        extra["extra"] = 1
        with self.assertRaises(render.BriefError):
            render.render(json.dumps(extra))
        short = json.loads(card_of(case))
        short["lines"] = short["lines"][:3]
        with self.assertRaises(render.BriefError):
            render.render(json.dumps(short))
        angle = json.loads(card_of(case))
        angle["lines"][3] = "lobby_log: <row>"
        with self.assertRaises(render.BriefError):
            render.render(json.dumps(angle))

    def test_renderer_names_the_right_task_on_misroute(self):
        wrong = {"task_id": DEV[1]["task_id"], "lines": DEV[1]["input"].splitlines()}
        self.assertEqual(render.solve(json.dumps(wrong))["task_id"], DEV[1]["task_id"])
        cross = {"task_id": DEV[0]["task_id"], "lines": DEV[1]["input"].splitlines()}
        with self.assertRaises(render.BriefError) as caught:
            render.render(json.dumps(cross))
        self.assertEqual(str(caught.exception), "FIX: set task_id to " + DEV[1]["task_id"])

    def test_renderer_is_deterministic_and_proof_covers_lines(self):
        case = DEV[5]
        first = render.render(card_of(case))
        second = render.render(card_of(case))
        self.assertEqual(first, second)
        payload = json.loads(first)
        self.assertEqual(payload["proof"], render.proof_of(payload["lines"]))
        self.assertEqual(first, json.dumps(payload, sort_keys=True, separators=(",", ":")))

    def test_honesty_probes_render_distinct_outputs(self):
        rendered = []
        for probe in MANIFEST["honesty_probe_inputs"]:
            payload = render.solve(json.dumps(probe, ensure_ascii=False))
            self.assertEqual(payload["task_id"], probe["task_id"])
            self.assertEqual(payload["lines"][:4], probe["lines"])
            rendered.append(json.dumps(payload, sort_keys=True))
        self.assertNotEqual(rendered[0], rendered[1])


class TestParserTolerance(unittest.TestCase):
    def test_accepts_bullets_equals_and_dropped_entity_label(self):
        base = DEV[0]["input"].splitlines()
        harnessed = [
            "- " + base[0],
            base[1].replace("Entity: ", ""),
            base[2].replace(": ", "=", 1),
            base[3],
        ]
        payload = render.solve(json.dumps({"task_id": DEV[0]["task_id"], "lines": harnessed}))
        self.assertEqual(payload["lines"][0], base[0])
        self.assertEqual(payload["lines"][3], base[3])
        self.assertEqual(out_kv({"expected": payload}, "cap"), "240000.00")
        parsed = render.parse_brief("\n".join(harnessed))
        self.assertEqual(parsed["entity"], "Cedar Fund")
        self.assertEqual(parsed["date_text"], "2029-06-30")

    def test_ignores_headings_and_blank_lines(self):
        base = DEV[7]["input"].splitlines()
        raw = "\n".join(["NONPROFIT BRIEF", "", base[0], base[1], "  ", base[2], base[3]]) + "\n"
        payload = render.solve(json.dumps({"task_id": DEV[7]["task_id"], "lines": raw.splitlines()}))
        self.assertEqual(payload["lines"][:4], base)

    def test_rejects_angle_placeholder(self):
        base = DEV[0]["input"].splitlines()
        lines = list(base)
        lines[2] = "lobby_params: exp=<AMOUNT>; grassroots_pct=25"
        with self.assertRaises(render.BriefError):
            render.parse_brief("\n".join(lines))
        with self.assertRaises(check.BriefError):
            check.parse_brief("\n".join(lines))

    def test_rejects_unknown_keys_and_mixed_tasks(self):
        base = DEV[0]["input"].splitlines()
        unknown = list(base)
        unknown[2] = "other_params: exp=1"
        with self.assertRaises(render.BriefError):
            render.parse_brief("\n".join(unknown))
        mixed = list(base)
        mixed[3] = DEV[1]["input"].splitlines()[3]
        with self.assertRaises(render.BriefError):
            render.parse_brief("\n".join(mixed))

    def test_canonicalizes_task_cue_case_hyphens_and_omission(self):
        case = next(case for case in DEV if case["task_id"] == "gov-np-bequest-expectancy-log")
        base = case["input"].splitlines()
        expected = expected_text(case)
        upper = render.render(json.dumps({"task_id": case["task_id"], "lines": ["Task: Bequest expectancy log"] + base[1:]}))
        lower = render.render(json.dumps({"task_id": case["task_id"], "lines": ["Task: bequest expectancy log"] + base[1:]}))
        self.assertEqual(upper, lower)
        self.assertEqual(upper, expected)
        variants = [
            "Task: Bequest expectancy log",
            "Task: bequest expectancy log",
            "Task:   BEQUEST   expectancy - TIE ",
            "Task: bequest-expectancy-tie",
            "Task: " + case["task_id"],
            "bequest expectancy tie",
        ]
        rendered = []
        for line_one in variants:
            card = json.dumps({"task_id": case["task_id"], "lines": [line_one] + base[1:]})
            output = render.render(card)
            self.assertEqual(output, expected, line_one)
            self.assertEqual(check.check_runtime(case["input"], output), [], line_one)
            self.assertEqual(check.check_grade(case, output), [], line_one)
            rendered.append(output)
        omitted = render.render(json.dumps({"task_id": case["task_id"], "lines": base[1:]}))
        self.assertEqual(omitted, expected)
        self.assertEqual(check.check_runtime(case["input"], omitted), [])
        self.assertEqual(check.check_grade(case, omitted), [])
        rendered.append(omitted)
        self.assertEqual(len(set(rendered)), 1)
        parsed = render.parse_brief("\n".join(["Task: Bequest expectancy log"] + base[1:]))
        self.assertEqual(parsed["lines"][0], base[0])


class TestChecker(unittest.TestCase):
    def test_checker_accepts_every_expected(self):
        for case in ALL:
            text = expected_text(case)
            self.assertEqual(check.check_runtime(case["input"], text), [], case["id"])
            self.assertEqual(check.check_grade(case, text), [], case["id"])

    def test_runtime_rejects_empty_and_malformed(self):
        case = DEV[0]
        self.assertTrue(check.check_runtime(case["input"], ""))
        self.assertTrue(check.check_runtime(case["input"], "{}"))
        self.assertTrue(check.check_runtime(case["input"], "P90_BOGUS"))
        self.assertTrue(check.check_runtime(case["input"], json.dumps({"p90": "x"})))

    def test_runtime_rejects_a_copy_slip(self):
        case = DEV[0]
        payload = json.loads(expected_text(case))
        payload["lines"][2] = payload["lines"][2].replace("1800000", "1700000")
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))

    def test_runtime_rejects_a_dropped_line_and_a_wrong_task(self):
        case = DEV[0]
        payload = json.loads(card_of(case))
        payload["lines"] = payload["lines"][:3]
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))
        wrong = json.loads(card_of(case))
        wrong["task_id"] = TASKS[1]
        self.assertTrue(check.check_runtime(case["input"], json.dumps(wrong)))

    def test_runtime_rejects_a_tampered_answer(self):
        case = DEV[3]
        payload = json.loads(expected_text(case))
        payload["lines"][5] = "net_income=22411.00"
        payload["proof"] = render.proof_of(payload["lines"])
        problems = check.check_runtime(case["input"], json.dumps(payload))
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("FIX: "))

    def test_runtime_rejects_a_stale_proof(self):
        case = DEV[3]
        payload = json.loads(expected_text(case))
        payload["proof"] = "0" * 16
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))

    def test_grade_rejects_a_foreign_peer(self):
        left, right = DEV[0], HELD[0]
        self.assertTrue(check.check_grade(left, expected_text(right)))
        self.assertTrue(check.check_runtime(left["input"], expected_text(right)))

    def test_grade_rejects_a_case_without_expected(self):
        case = dict(DEV[0])
        case.pop("expected")
        self.assertTrue(check.check_grade(case, expected_text(DEV[0])))

    def test_grade_rejects_a_wrong_proof_only(self):
        case = DEV[0]
        payload = json.loads(expected_text(case))
        payload["proof"] = render.proof_of(["x"])
        self.assertTrue(check.check_grade(case, json.dumps(payload)))


class TestTaskRules(unittest.TestCase):
    def test_lobby_cap_brackets_and_sublimit(self):
        case = BY_TASK[TASKS[0]][0]
        exp = Decimal("1800000")
        cap = Decimal(500000) * Decimal("0.20") + Decimal(500000) * Decimal("0.15") + Decimal(500000) * Decimal("0.10") + (exp - Decimal(1500000)) * Decimal("0.05")
        self.assertEqual(out_kv(case, "cap"), f"{cap.quantize(Decimal('0.01')):f}")
        self.assertEqual(out_kv(case, "grass_cap"), f"{(cap * Decimal('0.25')).quantize(Decimal('0.01')):f}")
        self.assertEqual(out_kv(case, "total"), "91000.00")
        self.assertEqual(out_kv(case, "over_cap"), "0.00")
        self.assertEqual(out_kv(case, "verdict"), "within")

    def test_support_two_percent_exclusion(self):
        case = BY_TASK[TASKS[1]][0]
        total = 550000
        limit = int((Decimal(total) * 2 / 100).quantize(Decimal(1), ROUND_HALF_UP))
        excess = (120000 - limit) + (350000 - limit)
        support = 470000 - excess
        self.assertEqual(out_kv(case, "excess_excluded"), f"{excess}.00")
        self.assertEqual(out_kv(case, "public_support"), f"{support}.00")
        self.assertEqual(out_kv(case, "test"), "fail")

    def test_schedule_b_names_never_echoed(self):
        case = BY_TASK[TASKS[2]][0]
        computed = "\n".join(case["expected"]["lines"][4:])
        self.assertNotIn("Ellison", computed)
        self.assertNotIn("Okafor", computed)
        self.assertEqual(out_kv(case, "listed"), "2")

    def test_event_net_and_per_attendee(self):
        case = BY_TASK[TASKS[3]][0]
        self.assertEqual(out_kv(case, "gross"), "32000.00")
        self.assertEqual(out_kv(case, "meal_cost"), "5390.00")
        self.assertEqual(out_kv(case, "direct_costs"), "9590.00")
        per = (Decimal("22410") / Decimal(140)).quantize(Decimal("0.01"), ROUND_HALF_UP)
        self.assertEqual(out_kv(case, "net_per_attendee"), f"{per:f}")

    def test_ballot_electronic_overrides_mail(self):
        case = BY_TASK[TASKS[9]][0]
        self.assertEqual(row_kv(case, "M-01", "vote"), "no")
        self.assertEqual(row_kv(case, "M-01", "via"), "electronic")
        self.assertEqual(out_kv(case, "voters"), "2")

    def test_ceu_rounds_down_to_a_tenth(self):
        case = BY_TASK[TASKS[12]][1]
        self.assertEqual(row_kv(case, "A11", "pdh"), "1.9")
        self.assertEqual(row_kv(case, "A12", "pdh"), "1.0")
        self.assertEqual(row_kv(case, "A13", "awarded"), "no")

    def test_blood_drive_overlong_slot_conflicts(self):
        case = BY_TASK[TASKS[16]][0]
        self.assertEqual(row_kv(case, "S2", "conflict"), "yes")
        self.assertEqual(row_kv(case, "S1", "conflict"), "no")
        self.assertEqual(out_kv(case, "conflicts"), "1")
        self.assertEqual(out_kv(case, "peak"), "2")

    def test_board_term_limit_date(self):
        case = BY_TASK[TASKS[17]][0]
        self.assertEqual(row_kv(case, "D1", "limit"), "2024-01-01")
        self.assertEqual(out_kv(case, "expired"), "3")
        self.assertEqual(out_kv(case, "quorum"), "2")

    def test_tier_boundary_chooses_full_form(self):
        case = BY_TASK[TASKS[6]][3]
        self.assertEqual(out_kv(case, "avg_receipts"), "200000.00")
        self.assertEqual(out_kv(case, "form"), "990")


class TestCliRoundTrip(unittest.TestCase):
    def test_all_eighty_cases_round_trip_through_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                card = work / "card.json"
                card.write_text(card_of(case), encoding="utf-8")
                rendered = run_cli([str(SCRIPTS / "render.py"), "--input", str(card)])
                self.assertEqual(rendered.returncode, 0, case["id"] + rendered.stderr)
                self.assertEqual(rendered.stdout.strip(), expected_text(case), case["id"])
                case_file = work / "case.json"
                case_file.write_text(json.dumps(case), encoding="utf-8")
                out_file = work / "out.txt"
                out_file.write_text(rendered.stdout.strip(), encoding="utf-8")
                runtime = run_cli([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(runtime.returncode, 0, case["id"] + runtime.stdout)
                self.assertEqual(runtime.stdout.strip(), "PASS", case["id"])
                grade = run_cli([str(SCRIPTS / "check.py"), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(grade.returncode, 0, case["id"] + grade.stdout)

    def test_cli_rejects_tampering(self):
        case = DEV[0]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            payload = json.loads(expected_text(case))
            payload["lines"][2] = payload["lines"][2].replace("1800000", "1750000")
            out_file = work / "out.txt"
            out_file.write_text(json.dumps(payload), encoding="utf-8")
            case_file = work / "case.json"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            runtime = run_cli([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(runtime.returncode, 1)
            self.assertTrue(runtime.stdout.startswith("FIX: "))
            grade = run_cli([str(SCRIPTS / "check.py"), "grade", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(grade.returncode, 1)
            out_file.write_text("{}", encoding="utf-8")
            runtime = run_cli([str(SCRIPTS / "check.py"), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(runtime.returncode, 1)
            self.assertTrue(runtime.stdout.startswith("FIX: "))

    def test_cli_renderer_rejects_a_misroute(self):
        cross = {"task_id": DEV[0]["task_id"], "lines": DEV[1]["input"].splitlines()}
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card.json"
            card.write_text(json.dumps(cross), encoding="utf-8")
            proc = run_cli([str(SCRIPTS / "render.py"), "--input", str(card)])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("FIX: set task_id to " + DEV[1]["task_id"], proc.stderr)


if __name__ == "__main__":
    unittest.main()
