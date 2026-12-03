"""Factory skills run an input-grounded runtime checker: the factory sets runtime_reads_input in every family manifest.

spec.md tells the teacher that check_runtime(input, output) sees the input and the answer. Without the flag the
runner sends an empty input, and a checker that compares the answer with the input rejects right answers.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from unittest import mock

from p90.backends import ChatResponse, ModelInfo
from p90.factory.author import Author, evaluate_dev
from p90.factory.grade import check_protocol
from p90.factory.queue import QUEUE_STAGES, DeterministicGate, OlderSpec, QueueError
from p90.honesty import HonestyFinding, audit_skill_honesty
from p90.script_runner import CHECK_DRIVER
from tests.factory_family_fixtures import CHECK_PY, FAMILY_ID, context, reply, test_sandbox
from tests.test_factory_grader import CHECKER_AUDIT, SKILL, Harness, rows, write_jsonl
from tests.test_factory_router import FAKE

MANIFEST_PATH = f"{SKILL}/manifest.json"
HAIKU = "claude-haiku-5-5"
INPUT_LINE = re.compile(r"name: (\S+); count: (\d+)")

# A runtime layer that compares the answer with the input, as spec.md rule 3 lets a factory checker do.
GROUNDED_CHECK = CHECK_PY.replace('''def check_runtime(case_input, output):
    try:''', '''def check_runtime(case_input, output):
    if not case_input:
        return ["FIX: The input is missing."]
    try:''').replace('''    return fixes


def check_grade''', '''    if not fixes and f"name: {data['name']};" not in case_input:
        fixes.append("FIX: Copy the name from the input exactly.")
    return fixes


def check_grade''')
# A runtime layer that names the expected answer in its FIX: line.
LEAKY_CHECK = CHECK_PY.replace('''    return fixes


def check_grade''', '''    found = re.search(r"name: (\\S+); count: (\\d+)", case_input or "")
    if not fixes and found and data != {"name": found.group(1), "count": int(found.group(2))}:
        fixes.append(f"FIX: The answer is name={found.group(1)} count={found.group(2)}.")
    return fixes


def check_grade''').replace("import json\n", "import json\nimport re\n")
# A runtime layer that echoes the input's name in its FIX: line: that names the answer, though the input has it too.
ECHO_CHECK = CHECK_PY.replace('''    return fixes


def check_grade''', '''    found = re.search(r"name: (\\S+);", case_input or "")
    if not fixes and found and data["name"] != found.group(1):
        fixes.append(f"FIX: Copy the name '{found.group(1)}' exactly.")
    return fixes


def check_grade''').replace("import json\n", "import json\nimport re\n")


class StudentAnswersRight:
    """The student: the right JSON for the case input in the prompt; told to fix it, it changes the answer, as a
    small model does when a runtime FIX: line says a right answer is wrong."""

    def __init__(self, **_kw) -> None:
        pass

    def inspect_model(self, model: str) -> ModelInfo:
        return ModelInfo(model, "openai", "http://student.invalid", 1.7, "Q4_K_M", 1.1)

    def chat(self, *, messages, **_kw) -> ChatResponse:
        name, count = INPUT_LINE.search(next(m["content"] for m in messages if m["role"] == "user")).groups()
        if messages[-1]["role"] == "user" and "FIX:" in messages[-1]["content"]:
            name += "-fixed"
        return ChatResponse(json.dumps({"name": name, "count": int(count)}), "", 8, 8, 1.0, 10.0)


class RuntimeInput(Harness):
    """The harness spec commit is a family whose spec ran before the factory set the flag."""

    def setUp(self) -> None:
        super().setUp()
        self.runs: list[set[str]] = []
        self.flags: list[object] = []  # runtime_reads_input on disk at each dev evaluation
        self.checker_audit.side_effect = CHECKER_AUDIT  # the Harness stubs it

    def manifest(self) -> dict:
        return json.loads((self.worktree / MANIFEST_PATH).read_text())

    def write_manifest(self, **changes) -> None:
        (self.worktree / MANIFEST_PATH).write_text(json.dumps({**self.manifest(), **changes}))

    def evaluate(self, root: Path, sid: str, model: str, sandbox=None, first_seed=1) -> dict:
        self.flags.append(json.loads((root / MANIFEST_PATH).read_text()).get("runtime_reads_input", "missing"))
        failing = self.runs.pop(0)
        cases = [json.loads(line) for name in ("dev", "validation")
                 for line in (root / SKILL / "evals" / f"{name}.jsonl").read_text().splitlines()]
        trials = [{"case_id": c["id"], "seed": 1, "grade_passed": c["id"] not in failing, "final_output": "{}",
                   "grade_log": "FIX: name must be str."} for c in cases]
        return {"summary": {"failures": len(failing)}, "trials": trials}

    def run_dev(self, runs: list[set[str]], replies: list[tuple[str, str]] = (), **kw) -> None:
        self.runs, self.router.replies = list(runs), list(replies)
        kw.setdefault("evaluate", self.evaluate)
        kw.setdefault("sandbox", test_sandbox)
        Author(router=self.router, model="student-1", state=self.state, **kw)(context(self.worktree, "dev_eval"))

    def stamp(self) -> None:
        Author(router=self.router, model="student-1", state=self.state).stamp_manifest(
            context(self.worktree, "spec"), self.fam, HAIKU)

    def test_case_1_stamp_turns_a_false_flag_on(self) -> None:
        self.write_manifest(runtime_reads_input=False)
        self.stamp()
        self.assertIs(self.manifest()["runtime_reads_input"], True)

    def test_case_2_stamp_sets_a_missing_flag(self) -> None:
        self.assertNotIn("runtime_reads_input", self.manifest())
        self.stamp()
        self.assertIs(self.manifest()["runtime_reads_input"], True)

    def test_case_3_stamp_replaces_a_non_boolean(self) -> None:
        self.write_manifest(runtime_reads_input="yes")
        self.stamp()
        self.assertIs(self.manifest()["runtime_reads_input"], True)

    def test_case_4_a_spec_without_the_flag_has_it_before_the_first_dev_evaluation(self) -> None:
        spec = json.loads(self.git("show", f"HEAD:{MANIFEST_PATH}"))
        self.assertNotIn("runtime_reads_input", spec)
        self.run_dev([set(), set()])
        self.assertEqual(self.flags, [True, True])
        self.assertEqual(self.manifest(), {**spec, "runtime_reads_input": True})  # no other key moved

    def fix_round_writes(self, change: dict | None) -> None:
        """Case 5: rebuild_fix_manifest keeps the grading keys from before the fix, so this passes on the existing
        code once the first stamp is in place."""
        written = {**self.manifest(), **(change or {})}
        if change is None:
            written.pop("runtime_reads_input", None)
        fixed = reply({MANIFEST_PATH: json.dumps(written, indent=2)}), HAIKU
        self.run_dev([{"d-10-0"}, set(), set()], [fixed])
        self.assertEqual(self.flags, [True, True, True])
        self.assertIs(self.manifest()["runtime_reads_input"], True)

    def test_case_5_a_fix_round_that_sets_the_flag_false(self) -> None:
        self.fix_round_writes({"runtime_reads_input": False})

    def test_case_5_a_fix_round_that_removes_the_flag(self) -> None:
        self.fix_round_writes(None)

    def test_case_6_an_input_grounded_checker_passes_a_right_answer(self) -> None:
        (self.worktree / SKILL / "scripts" / "check.py").write_text(GROUNDED_CHECK)
        with mock.patch.dict(os.environ, FAKE), mock.patch("p90.runner.LocalBackend", StudentAnswersRight):
            before = evaluate_dev(self.worktree, FAMILY_ID, "student-1", sandbox=test_sandbox)
            self.assertTrue(before["trials"])  # without the flag the runtime sees "" and rejects the right answer
            self.assertFalse(any(t["runtime_passed"] or t["grade_passed"] for t in before["trials"]))
            self.run_dev([], evaluate=evaluate_dev, sandbox=test_sandbox)  # no fix reply: a failure would raise
        self.assertIs(self.manifest()["runtime_reads_input"], True)
        after = json.loads((self.worktree / "runs" / FAMILY_ID / "dev_distilled.json").read_text())["trials"]
        self.assertTrue(after)
        self.assertTrue(all(t["runtime_passed"] and t["grade_passed"] for t in after))

    def test_case_7_an_input_grounded_checker_that_names_the_answer_is_still_a_leak(self) -> None:
        (self.worktree / SKILL / "scripts" / "check.py").write_text(LEAKY_CHECK)
        write_jsonl(self.worktree / SKILL / "evals" / "heldout.jsonl", rows(self.SAMPLES))  # fixture rows only
        self.stamp()
        report = audit_skill_honesty(FAMILY_ID, self.worktree, seed=1)
        self.assertTrue(report.runtime_reads_input)
        self.assertIn("HONESTY_RUNTIME_LEAKS_EXPECTED", {f.code for f in report.findings})

    def test_case_8_a_family_specced_before_the_change_keeps_its_protocol(self) -> None:
        registered = json.loads(self.git("show", f"HEAD:{SKILL}/protocol.json"))
        self.run_dev([set(), set()])
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"factory({FAMILY_ID}): dev_eval\n\nP90-Stage: dev_eval")
        try:
            found = check_protocol(self.worktree, FAMILY_ID, "student-1")
        except OlderSpec as error:  # an OlderSpec is a QueueError too: name it apart
            self.fail(f"OlderSpec: {error}")
        self.assertEqual(found, registered)

    def checker(self, source: str) -> list[dict]:
        """Write check.py; the dev and validation rows it is probed on."""
        (self.worktree / SKILL / "scripts" / "check.py").write_text(source)
        return [json.loads(line) for name in ("dev", "validation")
                for line in (self.worktree / SKILL / "evals" / f"{name}.jsonl").read_text().splitlines()]

    def test_case_9_a_runtime_that_echoes_the_input_name_fails_dev_eval_before_held_out(self) -> None:
        self.checker(ECHO_CHECK)
        # a DeterministicGate: the same check.py fails the same way on every try, so the queue spends no second one
        with self.assertRaisesRegex(DeterministicGate, "^dev eval gate failed: checker audit: .*HONESTY_RUNTIME_LEAKS_EXPECTED"):
            self.run_dev([set(), set()])
        self.assertEqual(self.flags, [])  # it failed before any evaluation
        self.assertNotIn("dev_eval", QUEUE_STAGES)  # failed at a stage before held-out: `p90 factory retry` takes it

    def test_case_10_the_honest_grounded_checker_passes_the_audit_and_dev_eval(self) -> None:
        self.checker(GROUNDED_CHECK)
        self.run_dev([set(), set()])
        self.assertEqual(self.flags, [True, True])

    def test_case_11_the_reason_names_codes_and_files_only(self) -> None:
        cases = self.checker(ECHO_CHECK)
        with self.assertRaises(QueueError) as caught:
            self.run_dev([set(), set()])
        reason = str(caught.exception)
        self.assertEqual(reason, "dev eval gate failed: checker audit: HONESTY_RUNTIME_LEAKS_EXPECTED (scripts/check.py)")
        for case in cases:
            for text in (case["input"], case["expected"]["name"], json.dumps(case["expected"])):
                self.assertNotIn(text, reason)

    def test_case_12_the_audit_runs_with_no_held_out_file_and_is_never_handed_one(self) -> None:
        self.checker(GROUNDED_CHECK)
        handed: list[str] = []
        ran: list[list[str]] = []

        def recording(argv, files, timeout, **kw):
            ran.append(list(argv))
            handed.append(json.dumps([list(argv), {k: str(v) for k, v in files.items()}]))
            handed.extend(str(path) for source in files.values() if Path(source).is_dir()
                          for path in Path(source).rglob("*"))
            handed.append(kw.get("stdin", b"").decode("utf-8", "replace"))
            return test_sandbox(argv, files, timeout, **kw)

        def refuse(*_a, **_kw):
            raise AssertionError("the checker audit went through the held-out case loader")

        self.assertFalse(any("heldout" in p.name for p in (self.worktree / SKILL).rglob("*")))
        with mock.patch("p90.honesty._load_eval_cases", refuse):
            self.run_dev([set(), set()], sandbox=recording)
        self.assertIn(["python3", "-I", "-c", CHECK_DRIVER], ran)  # the probes ran, in the sandbox
        self.assertEqual([item for item in handed if "heldout" in item], [])

    def test_an_info_finding_does_not_fail_dev_eval(self) -> None:
        info = HonestyFinding("HONESTY_RENDERER_PROBE_SKIPPED", "info", "grandfathered", "scripts/check.py")
        with mock.patch("p90.factory.author.checker_findings", return_value=[info]):
            self.run_dev([set(), set()])
        self.assertEqual(self.flags, [True, True])
