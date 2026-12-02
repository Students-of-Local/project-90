"""One answer key per family (PILOT-DIAGNOSIS "Factory change", rule 1): cases 1, 2, 3, 12, 28 and 33 to 37."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

import subprocess

from p90.factory.author import GATES, PROMPTS, Author
from p90.factory.generate import (
    GateFailed, answer_key_problem, answer_rows, data_gate, examples_fit, fact_leaves, facts_schema_problem, parse_rows,
)
from p90.factory.outcomes import outcomes
from p90.factory.queue import AnswerKeyFault, QueueError
from tests.factory_family_fixtures import (
    ANSWER_PY, FAMILY_ID, MANIFEST, FakeRouter, context, generator, make_worktree, reply, skill_files, test_sandbox,
)
from tests import test_factory_generators as generators

SKILL = generators.SKILL

# A rate-metrics answer key: the spec's one convention for each metric, whichever generator wrote the row.
RATE_ANSWER = '''METRICS = {"on_time": ("on-time delivery rate", "on_time / total * 100"),
           "fulfillment": ("order fulfillment rate", "fulfilled / attempted * 100")}


def answer(facts):
    metric, formula = METRICS[facts["kind"]]
    n, d = facts["numerator"], facts["denominator"]
    return {"metric": metric, "formula": formula, "numerator": float(n), "denominator": float(d),
            "result": round(n / d * 100, 2), "unit": "percent"}
'''
RATE_FACTS = {
    "type": "object", "additionalProperties": False, "required": ["kind", "numerator", "denominator"],
    "properties": {"kind": {"type": "string", "enum": ["on_time", "fulfillment"],
                            "x-cues": {"on_time": ["on or before", "on time"], "fulfillment": ["fulfilled", "fulfillment"]}},
                   "numerator": {"type": "integer"}, "denominator": {"type": "integer"}},
}
RATE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["metric", "formula", "numerator", "denominator", "result", "unit"],
    "properties": {
        "metric": {"type": "string", "enum": ["on-time delivery rate", "order fulfillment rate"]},
        "formula": {"type": "string", "enum": ["on_time / total * 100", "fulfilled / attempted * 100"]},
        "numerator": {"type": "number"}, "denominator": {"type": "number"}, "result": {"type": "number"},
        "unit": {"enum": ["percent", "turns", "value"]},
    },
}
EXACT_CHECK = '''import json


def check_grade(case, output):
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: answer with one JSON object"]
    return [] if data == case["expected"] else ["FAIL: output differs from expected"]
'''
# The spec's checker with its convention: a rate is a percent, so a fraction answer is refused.
PERCENT_CHECK = EXACT_CHECK + '''

_exact = check_grade


def check_grade(case, output):
    return _exact(case, output) or ([] if json.loads(output)["result"] > 1 else ["FIX: result is a percent, not a fraction"])
'''
DEV_ROW = {"id": "d-s0-t159-00", "sample_no": 159, "input": "1344 of 1962 units arrived on or before the promised date",
           "facts": {"kind": "on_time", "numerator": 1344, "denominator": 1962}}
PROBE_ROW = {"id": "h-g2-00", "sample_no": 160, "input": "Calculate the Order Fulfillment Rate: 440 of 579 orders.",
             "facts": {"kind": "fulfillment", "numerator": 440, "denominator": 579}}


def rate_rows(rows: list[dict], answer: str = RATE_ANSWER, check: str = EXACT_CHECK) -> list[dict]:
    """The rows answered by `answer` and passed through the data gates with `check`, an exact checker by default."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "answer.py").write_text(answer)
        (Path(tmp) / "check.py").write_text(check)
        filled = answer_rows(rows, Path(tmp) / "answer.py", RATE_FACTS, test_sandbox, RATE_SCHEMA)
        family = {"tasks": [{"sample_no": no} for no in sorted({row["sample_no"] for row in rows})]}
        data_gate(filled, family, 1, Path(tmp) / "check.py", RATE_SCHEMA, test_sandbox)
    return filled


def local_answer(facts: dict) -> dict:
    scope: dict = {}
    exec(RATE_ANSWER, scope)  # our own fixture, to compare with what the sandbox gave
    return scope["answer"](facts)


class RowsCarryFacts(unittest.TestCase):
    def test_case_1_a_row_with_its_own_expected_is_refused(self) -> None:
        row = {"id": "h-1", "sample_no": 159, "input": "...", "facts": {"kind": "on_time"}, "expected": {"result": 1}}
        with self.assertRaisesRegex(GateFailed, r"^gate row format failed: line 1$"):
            parse_rows((json.dumps(row) + "\n").encode(), "facts")
        without = {k: v for k, v in row.items() if k != "facts"}
        with self.assertRaisesRegex(GateFailed, r"^gate row format failed: line 1$"):
            parse_rows((json.dumps(without) + "\n").encode(), "facts")

    def test_case_2_a_dev_row_gets_the_answer_keys_expected(self) -> None:
        [row] = rate_rows([DEV_ROW])
        self.assertEqual(row, {**{k: DEV_ROW[k] for k in ("id", "sample_no", "input")}, "expected": local_answer(DEV_ROW["facts"])})
        self.assertEqual(row["expected"], {"metric": "on-time delivery rate", "formula": "on_time / total * 100",
                                           "numerator": 1344.0, "denominator": 1962.0, "result": 68.5, "unit": "percent"})

    def test_case_3_a_probe_row_gets_the_specs_formula_not_its_writers(self) -> None:
        dev, probe = rate_rows([DEV_ROW, PROBE_ROW])
        self.assertEqual(probe["expected"]["formula"], "fulfilled / attempted * 100")
        self.assertNotEqual(probe["expected"]["formula"], "(fulfilled / attempted) * 100")
        self.assertEqual((probe["expected"]["result"], probe["expected"]["unit"]), (75.99, dev["expected"]["unit"]))

    def test_facts_off_the_facts_schema_are_a_row_format_failure(self) -> None:
        for facts in ({"kind": "turnover", "numerator": 1, "denominator": 2}, {"kind": "on_time", "numerator": 1},
                      {"kind": "on_time", "numerator": "1", "denominator": 2}, ["on_time", 1, 2]):
            with self.subTest(facts), self.assertRaisesRegex(GateFailed, r"^gate row format failed: row 2$"):
                rate_rows([DEV_ROW, {**PROBE_ROW, "facts": facts}])

    def test_case_12_an_answer_key_that_raises_on_a_row(self) -> None:
        with self.assertRaisesRegex(GateFailed, r"^gate answer failed: row 2$"):
            rate_rows([DEV_ROW, {**PROBE_ROW, "input": "Order fulfillment: 440 of 0 orders.",
                                 "facts": {**PROBE_ROW["facts"], "denominator": 0}}])

    def test_r2_n1_an_answer_key_that_fails_every_row_is_the_specs_fault(self) -> None:
        for broken in ("import os\nos._exit(3)\n", "def answer(facts:\n", "answer = 1\n", "def answer(f):\n    return float('nan')\n",
                       "def answer(f):\n    raise ValueError\n"):
            with self.subTest(broken), self.assertRaisesRegex(
                    AnswerKeyFault, r"^gate answer key failed: answer.py failed every row of the reply$"):
                rate_rows([DEV_ROW, PROBE_ROW], broken)
        fraction = RATE_ANSWER.replace('"result": round(n / d * 100, 2)', '"result": round(n / d, 4)')
        rate_rows([DEV_ROW, PROBE_ROW], check=PERCENT_CHECK)  # the right key passes the spec's checker
        with self.assertRaisesRegex(
                AnswerKeyFault, r"^gate answer key failed: check_grade rejected answer.py's answer on every row of the reply$"):
            rate_rows([DEV_ROW, PROBE_ROW], fraction, check=PERCENT_CHECK)
        tiny = {**PROBE_ROW, "input": "Order fulfillment: 1 of 579 orders.",  # 0.17 percent
                "facts": {**PROBE_ROW["facts"], "numerator": 1, "denominator": 579}}
        with self.assertRaisesRegex(GateFailed, r"^gate answer failed: row 2$"):  # some rows: the generator's
            rate_rows([DEV_ROW, tiny], check=PERCENT_CHECK)

    def test_r2_n3_non_finite_numbers_are_a_row_format_failure(self) -> None:
        schema = {**RATE_FACTS, "properties": {**RATE_FACTS["properties"], "denominator": {"type": "number"}}}
        self.assertIsNotNone(fact_leaves({**DEV_ROW["facts"], "denominator": 1962.5}, schema))
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad):
                self.assertIsNone(fact_leaves({**DEV_ROW["facts"], "denominator": bad}, schema))
        self.assertIsNotNone(fact_leaves({**DEV_ROW["facts"], "denominator": 10 ** 400}, schema))  # an int is finite
        [row] = parse_rows(json.dumps(DEV_ROW).replace("1962", "NaN").encode(), "facts")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(GateFailed, r"^gate row format failed: row 1$"):
            (Path(tmp) / "answer.py").write_text(RATE_ANSWER)
            answer_rows([row], Path(tmp) / "answer.py", schema, test_sandbox, RATE_SCHEMA)


    def test_r1_s1_s2_facts_are_checked_at_every_depth_and_enums_exactly(self) -> None:
        line = {"type": "object", "additionalProperties": False, "required": ["n"], "properties": {"n": {"type": "string"}}}
        group = {"type": "object", "additionalProperties": False, "required": ["a"], "properties": {"a": {"type": "integer"}}}
        schema = {**RATE_FACTS, "required": [*RATE_FACTS["required"], "g", "lines"],
                  "properties": {**RATE_FACTS["properties"], "g": group, "lines": {"type": "array", "items": line}}}
        base = {**DEV_ROW["facts"], "g": {"a": 1}, "lines": [{"n": "zz"}]}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "answer.py").write_text("def answer(facts):\n    return 1\n")
            one = {"type": "integer"}
            stated = {**DEV_ROW, "input": DEV_ROW["input"] + "; group 1; line zz", "facts": base}  # rule 2
            self.assertEqual(len(answer_rows([stated], Path(tmp) / "answer.py", schema, test_sandbox, one)), 1)
            for facts in ({**base, "g": {"a": 1, "expected": {"rate": 99}}}, {**base, "g": {"a": "x"}}, {**base, "g": {}},
                          {**base, "lines": [{"n": "zz", "expected": 5}]}, {**base, "lines": [{}]}, {**base, "lines": {"n": "zz"}},
                          {**base, "kind": " on_time"}, {**base, "kind": "On_time"}, {**base, "numerator": True},
                          {**base, "numerator": 1.5}):
                with self.subTest(facts), self.assertRaisesRegex(GateFailed, r"^gate row format failed: row 1$"):
                    answer_rows([{**DEV_ROW, "facts": facts}], Path(tmp) / "answer.py", schema, test_sandbox, one)

    def test_r1_s4_a_checker_that_does_not_run_names_a_registered_gate(self) -> None:
        def silent(argv, files, timeout, **kw):
            return subprocess.CompletedProcess(argv, 1, b"", b"")
        self.assertNotIn("expected passes check", GATES)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "check.py").write_text(EXACT_CHECK)
            row = {"id": "d-1", "sample_no": 159, "input": DEV_ROW["input"], "expected": local_answer(DEV_ROW["facts"])}
            with self.assertRaisesRegex(GateFailed, r"^gate answer failed: the checker did not run$"):
                data_gate([row], {"tasks": [{"sample_no": 159}]}, 1, Path(tmp) / "check.py", RATE_SCHEMA, silent)


class AnswerKeyInTheGeneratorStage(unittest.TestCase):
    """The generator stage with the answer key: every split's expected comes from answer.py."""

    setUp, run_gen, failing = (generators.GeneratorStage.setUp, generators.GeneratorStage.run_gen,
                               generators.GeneratorStage.failing)

    def write_answer(self, source: str) -> None:
        (self.worktree / SKILL / "scripts" / "answer.py").write_text(source)

    def test_case_1_generator_a_writing_expected_is_refused(self) -> None:
        both = generator().replace('"facts": {"name": name, "count": k}}', '"facts": {"name": name, "count": k}, "expected": 1}')
        self.failing(r"^gate row format failed: line 1$", "generator", "claude-haiku-5-5", gen_a=both)

    def test_every_split_holds_answer_pys_expected_and_no_facts(self) -> None:
        self.write_answer(ANSWER_PY.replace('"count": facts["count"]}', '"count": facts["count"] * 2}'))
        self.run_gen()
        dev = [json.loads(line) for line in (self.worktree / SKILL / "evals" / "dev.jsonl").read_text().splitlines()]
        validation = [json.loads(line) for line in (self.worktree / SKILL / "evals" / "validation.jsonl").read_text().splitlines()]
        for row in [*dev, *validation, *self.stored]:
            self.assertEqual(set(row), {"id", "sample_no", "input", "expected"})
            self.assertEqual(row["expected"]["count"], int(row["input"].rsplit(" ", 1)[1]) * 2)

    def test_r1_a1_a_spec_from_an_older_factory_is_refused_before_any_model_call(self) -> None:
        def older_gates(skill: Path) -> None:
            record = json.loads((skill / "protocol.json").read_text())
            record["gates"] = [g.replace("answer failed", "expected passes check") for g in GATES if g != "answer key"]
            (skill / "protocol.json").write_text(json.dumps(record))

        def no_facts_schema(skill: Path) -> None:
            manifest = json.loads((skill / "manifest.json").read_text())
            (skill / "manifest.json").write_text(json.dumps({k: v for k, v in manifest.items() if k != "facts_schema"}))

        for name, change in (("no answer.py", lambda skill: (skill / "scripts" / "answer.py").unlink()),
                             ("older gates", older_gates), ("no protocol", lambda skill: (skill / "protocol.json").unlink()),
                             ("no facts_schema", no_facts_schema)):
            with self.subTest(name):
                self.setUp()
                change(self.worktree / SKILL)
                with self.assertRaisesRegex(QueueError, r"^generator refused: the spec is from an older factory"):
                    self.run_gen()
                self.assertEqual(self.router.calls, [])
                self.assertEqual([r["stage"] for r in outcomes(self.router.ledger)], ["spec"])  # only the fixture's

    def test_a_protocol_missing_preextracted_input_is_an_older_spec(self) -> None:
        """Live 2026-12-02 #186: adding `preextracted input` to GATES made pre-change protocols fail
        `gates != list(GATES)` at the generator. Refuse before any model is paid; the queue then rewinds
        without spending a try (see test_factory_rewind.OlderSpecRewinds)."""
        from p90.factory.author import GATES
        from p90.factory.queue import OlderSpec

        def drop_preextracted(skill: Path) -> None:
            record = json.loads((skill / "protocol.json").read_text())
            record["gates"] = [g for g in GATES if g != "preextracted input"]
            (skill / "protocol.json").write_text(json.dumps(record))

        drop_preextracted(self.worktree / SKILL)
        with self.assertRaises(OlderSpec) as caught:
            self.run_gen()
        self.assertEqual(str(caught.exception), "generator refused: the spec is from an older factory; rewind the family")
        self.assertEqual(self.router.calls, [])
        self.assertEqual([r["stage"] for r in outcomes(self.router.ledger)], ["spec"])

    def test_case_12_answer_py_raises_on_one_row(self) -> None:
        self.write_answer(ANSWER_PY.replace("    return", '    if facts["name"] == "item0x11x2":\n        raise ValueError\n    return'))
        self.failing(r"^gate answer failed: row 8$", "generator", "claude-haiku-5-5")

    def test_case_12_an_answer_the_checker_rejects(self) -> None:
        # Review r2 N1: every row's answer refused is the answer key's fault, so the spec's model is charged and the
        # generator's reply records no outcome; the queue sends the family back to spec (test_factory_rewind). Rule 3
        # refuses a string count before the checker sees it, so the fault is answer.py's own. Keep facts_examples
        # passing so refuse_an_older_spec accepts the spec and the generator-time AnswerKeyFault path runs.
        self.write_answer(ANSWER_PY.replace(
            '"count": facts["count"]}',
            '"count": str(facts["count"]) if facts["name"].startswith("item") else facts["count"]}',
        ))
        with self.assertRaisesRegex(AnswerKeyFault, r"^gate answer key failed: answer.py failed every row of the reply$"):
            self.run_gen(spec_model="claude-opus-5-5")
        self.assertEqual([(r["stage"], r["model"], r["passed"]) for r in outcomes(self.router.ledger)],
                         [("spec", "claude-opus-5-5", True), ("spec", "claude-opus-5-5", False)])
        self.assertEqual(len(self.router.calls), 1)  # generator A only: no further reply is bought

    def test_r2_n1_answer_py_raising_on_every_row_charges_the_spec(self) -> None:
        self.write_answer(ANSWER_PY.replace(
            "    return",
            '    if facts["name"].startswith("item"):\n        raise ValueError\n    return',
        ))
        with self.assertRaisesRegex(AnswerKeyFault, r"^gate answer key failed: answer.py failed every row of the reply$"):
            self.run_gen(spec_model="claude-opus-5-5")
        self.assertEqual([(r["stage"], r["passed"]) for r in outcomes(self.router.ledger)], [("spec", True), ("spec", False)])

    def test_answer_py_failing_facts_examples_is_refused_as_older_spec(self) -> None:
        from p90.factory.queue import OlderSpec

        self.write_answer(ANSWER_PY.replace("    return", "    raise ValueError\n    return"))
        with self.assertRaisesRegex(
            OlderSpec,
            r"^generator refused: the spec fails the current answer key gate \(answer\.py on facts_examples\[0\]\); rewind the family$",
        ):
            self.run_gen(spec_model="claude-opus-5-5")
        self.assertEqual(self.router.calls, [])
        self.assertEqual([(r["stage"], r["passed"]) for r in outcomes(self.router.ledger)], [("spec", True)])


class SpecAnswerKey(unittest.TestCase):
    def test_case_28_and_the_facts_schema_shapes(self) -> None:
        line = {"type": "object", "additionalProperties": False, "required": ["unit_price", "description"],
                "properties": {"unit_price": {"type": "number"}, "description": {"type": "string"}}}
        kind = {**RATE_FACTS["properties"]["kind"], "x-task-values": {"2503": ["on_time"], "2504": ["on_time", "fulfillment"]}}
        good = {**RATE_FACTS, "required": [*RATE_FACTS["required"], "discount_pct", "lines"],
                "properties": {**RATE_FACTS["properties"], "kind": kind,
                                             "discount_pct": {"type": "integer", "x-percent": True},
                                             "lines": {"type": "array", "items": line}}}
        tasks = ["2503", "2504"]
        self.assertIsNone(facts_schema_problem(good, tasks))
        cues = RATE_FACTS["properties"]["kind"]["x-cues"]
        for fact, where in (
            ({"enum": ["on_time", "fulfillment"]}, "kind"),
            ({"enum": ["on_time", "fulfillment"], "x-cues": {"on_time": ["on time"]}}, "kind"),  # case 28
            ({**RATE_FACTS["properties"]["kind"], "x-task-values": {"2503": ["late"]}}, "kind"),
            ({**RATE_FACTS["properties"]["kind"], "x-task-values": {"2503": []}}, "kind"),
            ({**RATE_FACTS["properties"]["kind"], "x-task-values": {"not-a-task": ["on_time"]}}, "kind"),  # r1 S5
            ({"type": "integer", "x-cues": {"1": ["one"]}}, "kind"),
            ({"type": "integer", "x-task-values": {"2503": [1]}}, "kind"),
            ({"enum": ["on_time", "fulfillment"], "x-cues": {**cues, "fulfillment": []}}, "kind"),
            ({"enum": ["on_time", "fulfillment"], "x-cues": {**cues, "fulfillment": [" "]}}, "kind"),
            ({"enum": [1, 2], "x-cues": {"1": ["one"], "2": ["two"]}}, "kind"),
            ({"type": "string", "x-percent": True}, "kind"),
            ({"type": "integer", "x-percent": "yes"}, "kind"),
            ({"type": "boolean"}, "kind"),
            ({"type": ["string", "null"]}, "kind"),
            ({"type": "array", "items": {"type": "object", "properties": {"a": {"type": "string"}}}}, "kind[]"),
            ({"type": "array", "items": line | {"required": ["qty"], "properties": {"qty": {}}}}, "kind[].qty"),
            ({"type": "array", "items": {k: v for k, v in line.items() if k != "required"}}, "kind[]"),  # r1 S3
            ({"type": "array", "items": line | {"required": ["unit_price"]}}, "kind[]"),  # r1 S3
            ({"type": "array", "items": line | {"required": "unit_price"}}, "kind[]"),  # r1 S3
        ):
            with self.subTest(fact):
                self.assertEqual(facts_schema_problem({**RATE_FACTS, "properties": {**RATE_FACTS["properties"], "kind": fact}},
                                                      tasks), where)
        no_required = {k: v for k, v in RATE_FACTS.items() if k != "required"}
        for root in ({"type": "string"}, {"type": "object", "properties": {"a": {"type": "string"}}}, {"type": "array"}, [],
                     no_required, {**RATE_FACTS, "required": ["kind"]}):  # r1 S3: every property is required
            with self.subTest(root):
                self.assertEqual(facts_schema_problem(root, tasks), "facts_schema")

    def test_r2_n2_enum_members_of_the_wrong_type_are_refused_not_raised(self) -> None:
        kind = RATE_FACTS["properties"]["kind"]
        for fact in ({**kind, "enum": [["on_time"], "fulfillment"]}, {**kind, "enum": [{"a": 1}, "fulfillment"]},
                     {**kind, "x-task-values": {"2503": [["on_time"]]}}, {**kind, "x-task-values": {"2503": [{"a": 1}]}},
                     {**kind, "x-task-values": {"2503": "on_time"}}, {**kind, "x-cues": {**kind["x-cues"], "on_time": [["on"]]}}):
            with self.subTest(fact):
                self.assertEqual(facts_schema_problem({**RATE_FACTS, "properties": {**RATE_FACTS["properties"], "kind": fact}},
                                                      ["2503"]), "kind")

    def spec_gate(self, manifest: dict, answer: str = ANSWER_PY) -> None:
        """Run the spec stage on the demo skill with `manifest` and `answer` as scripts/answer.py."""
        files = skill_files(**{f"{SKILL}/manifest.json": json.dumps(manifest), f"{SKILL}/scripts/answer.py": answer})
        with tempfile.TemporaryDirectory() as tmp:
            router = FakeRouter(Path(tmp) / "state", [(reply(files), "claude-haiku-5-5")])
            try:
                Author(router=router, sandbox=test_sandbox, model="student-1")(context(make_worktree(Path(tmp)), "spec"))
            finally:
                self.passed = [r["passed"] for r in outcomes(router.ledger)]

    def test_r2_n1_the_spec_gate_runs_the_answer_key_on_its_facts_examples(self) -> None:
        self.spec_gate(MANIFEST)
        self.assertEqual(self.passed, [True])
        examples = MANIFEST["facts_examples"]
        for change, answer, message in (
            ({"facts_examples": None}, ANSWER_PY, "facts_examples"),
            ({"facts_examples": []}, ANSWER_PY, "facts_examples"),
            ({"facts_examples": [{"name": "bolt"}]}, ANSWER_PY, "facts_examples"),
            ({"facts_examples": [*examples, {"name": "bolt", "count": "3"}]}, ANSWER_PY, "facts_examples"),
            ({}, "def answer_of(facts):\n    return 1\n", "answer.py on facts_examples[0]"),  # no `answer` function
            ({}, ANSWER_PY.replace("    return", "    raise KeyError\n    return"), "answer.py on facts_examples[0]"),
            ({}, "def answer(facts):\n    return {1, 2}\n", "answer.py on facts_examples[0]"),  # not a JSON value
            ({}, "def answer(facts):\n    return float('nan')\n", "answer.py on facts_examples[0]"),
            ({"facts_examples": [*examples, {"name": "nut", "count": 0}]},
             ANSWER_PY.replace("    return", '    assert facts["count"]\n    return'), "answer.py on facts_examples[1]"),
        ):
            manifest = {k: v for k, v in {**MANIFEST, **change}.items() if v is not None}
            with self.subTest(change=change, answer=answer[:30]), self.assertRaisesRegex(
                    QueueError, rf"^spec gate failed: answer key \({re.escape(message)}\)$"):
                self.spec_gate(manifest, answer)
            self.assertEqual(self.passed, [False])
        self.assertFalse(examples_fit({**MANIFEST, "facts_examples": [{"name": "bolt", "count": float("inf")}]}))
        # Rule 3, once closed text is in (review r2 N1): an example's answer that leaves output_schema is refused.
        for answer in (ANSWER_PY.replace('"name": facts["name"]', '"name": facts["name"].upper()'),
                       ANSWER_PY.replace('"count": facts["count"]}', '"count": facts["count"], "note": "free"}'),
                       ANSWER_PY.replace('"count": facts["count"]}', '"count": str(facts["count"])}')):
            with self.subTest(answer=answer[-60:]), self.assertRaisesRegex(
                    QueueError, r"^spec gate failed: answer key \(answer.py on facts_examples\[0\] leaves output_schema\)$"):
                self.spec_gate(MANIFEST, answer)
        with tempfile.TemporaryDirectory() as tmp:  # a key that kills the driver or hangs gives no result
            (Path(tmp) / "answer.py").write_text(ANSWER_PY)
            killed = lambda argv, files, timeout, **kw: subprocess.CompletedProcess(argv, -9, b"", b"")  # noqa: E731
            self.assertEqual(answer_key_problem(MANIFEST, Path(tmp) / "answer.py", killed), "answer.py gave no result")
            self.assertIsNone(answer_key_problem(MANIFEST, Path(tmp) / "answer.py", test_sandbox))

    def test_no_answer_py_or_no_facts_schema_is_refused(self) -> None:
        no_facts = {k: v for k, v in MANIFEST.items() if k != "facts_schema"}
        flat_facts = {**MANIFEST, "facts_schema": {**MANIFEST["facts_schema"], "required": ["name"],
                                                   "properties": {"name": {"type": "boolean"}}}}
        for files, message in (({k: v for k, v in skill_files().items() if not k.endswith("answer.py")}, "answer key"),
                               (skill_files(**{f"{SKILL}/manifest.json": json.dumps(no_facts)}), "answer key (facts_schema)"),
                               (skill_files(**{f"{SKILL}/manifest.json": json.dumps(flat_facts)}), "answer key (name)")):
            with self.subTest(message), tempfile.TemporaryDirectory() as tmp:
                router = FakeRouter(Path(tmp) / "state", [(reply(files), "claude-haiku-5-5")])
                with self.assertRaisesRegex(QueueError, rf"^spec gate failed: {re.escape(message)}$"):
                    Author(router=router, sandbox=test_sandbox, model="student-1")(context(make_worktree(Path(tmp)), "spec"))
                self.assertEqual([r["passed"] for r in outcomes(router.ledger)], [False])


class ValidationPrompt(unittest.TestCase):
    def test_r1_generator_c_says_its_cases_are_blind(self) -> None:
        # Rule 5 (the fixer sees counts, never rows): the prompt must not promise the author sees these cases.
        text = " ".join((PROMPTS / "generator_c.md").read_text(encoding="utf-8").split())
        self.assertNotIn("shown to the skill's author", text)
        self.assertIn("its author never sees them", text)
        self.assertIn("test the rule, not teach it", text)


if __name__ == "__main__":
    unittest.main()
