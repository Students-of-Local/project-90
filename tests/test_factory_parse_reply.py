"""The author reply parser finds the `files` map among prose that quotes JSON (parse_reply, cases 1 to 13)."""
from __future__ import annotations

import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from p90.factory.author import Author, diagnose_reply, files_response_schema, parse_reply
from p90.factory.ledger import Ledger
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError, StageContext
from p90.factory.router import Result

FILES = {"skills/fam/SKILL.md": "# Skill\n", "skills/fam/manifest.json": '{"id": "fam"}\n'}
ANSWER = json.dumps({"files": FILES})


class ParseReply(unittest.TestCase):
    def refused(self, text: str) -> None:
        with self.assertRaisesRegex(QueueError, "reply not parseable"):
            parse_reply(text)

    def test_case_1_a_bare_answer(self) -> None:
        self.assertEqual(parse_reply(ANSWER), FILES)

    def test_case_2_prose_that_quotes_an_empty_object_first(self) -> None:
        # The live failure: a fix reply that says the renderer must reject the empty and `{}` replies.
        self.assertEqual(parse_reply("The renderer now rejects the empty and `{}` replies.\n\n```json\n" + ANSWER + "\n```"), FILES)

    def test_case_3_prose_that_quotes_example_json_first(self) -> None:
        self.assertEqual(parse_reply('A probe input like {"name": "a", "count": "1"} renders.\n' + ANSWER), FILES)

    def test_case_4_prose_braces_that_are_not_json(self) -> None:
        self.assertEqual(parse_reply("Fill in {name} and {count}.\n" + ANSWER), FILES)

    def test_case_5_a_files_map_nested_in_a_skipped_object_is_not_the_answer(self) -> None:
        self.refused(json.dumps({"example": {"files": FILES}}))

    def test_case_6_the_last_object_with_a_files_key_decides(self) -> None:
        self.assertEqual(parse_reply(json.dumps({"files": "see below"}) + "\n" + ANSWER), FILES)
        other = {"skills/fam/SKILL.md": "# Other\n"}
        self.assertEqual(parse_reply(ANSWER + "\nWait, corrected:\n" + json.dumps({"files": other})), other)
        self.refused(ANSWER + "\n" + json.dumps({"files": "see above"}))

    def test_case_7_an_empty_files_map(self) -> None:
        self.refused(json.dumps({"files": {}}))

    def test_case_8_a_file_whose_content_is_not_text(self) -> None:
        self.refused(json.dumps({"files": {"skills/fam/manifest.json": {"id": "fam"}}}))

    def test_case_9_no_object_at_all(self) -> None:
        self.refused("I could not fix this.")

    def test_case_10_a_cut_off_answer(self) -> None:
        self.refused("Here it is: " + ANSWER[:-5])

    def test_case_11_only_objects_without_a_files_key(self) -> None:
        self.refused('Rejects {} and {"a": 1}.')

    def test_case_12_a_restated_reply_format_before_the_answer(self) -> None:
        template = 'I reply as {"files": {"<repo path>": "<the whole file content>"}}, so:\n'
        self.assertEqual(parse_reply(template + ANSWER), FILES)

    def test_case_13_nesting_too_deep_to_decode_is_refused_not_raised(self) -> None:
        self.refused('{"a":' + "[" * 200_000)
        self.assertEqual(parse_reply('{"a":' + "[" * 200_000 + "\n" + ANSWER), FILES)

    def test_truncated_spec_reply_surfaces_max_tokens_failure(self) -> None:
        # Reconstructed failing shape from live rate-metrics spec try 3 (23:18:07Z): Sonnet 5.5 spent 9875
        # adaptive thinking tokens + 8173 output tokens = 18048 (SPEC_MAX_TOKENS + 2048), cutting off mid-JSON.
        truncated_json = (
            '```json\n{"files": {\n'
            '  "skills/rate-metrics/manifest.json": "{\\"id\\": \\"rate-metrics\\"}",\n'
            '  "skills/rate-metrics/SKILL.md": "# Rate Metrics\\n",\n'
            '  "skills/rate-metrics/scripts/check.py": "def check_grade(case, out):\\n    return '
        )
        # parse_reply alone still refuses truncated JSON (case 10 contract unchanged).
        self.refused(truncated_json)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree, state = root / "wt", root / "state"
            worktree.mkdir()
            ledger = Ledger(state)
            author = Author(router=type("R", (), {"ledger": ledger})(), state=state)
            ctx = StageContext(family_id="rate-metrics", stage="spec", worktree=worktree, seeds=(0, 1, 2),
                               lane_last_used="claude-1")
            allowed = {
                "skills/rate-metrics/manifest.json",
                "skills/rate-metrics/SKILL.md",
                "skills/rate-metrics/scripts/check.py",
            }
            for text in (
                truncated_json,
                'I reply as {"files": {"<repo path>": "<the whole file content>"}}\n' + truncated_json,
            ):
                cut = Result(text, "claude-1", "claude-sonnet-5-5", Decimal("0.09"), 4542, 8173, 9875, "msg_cut",
                             truncated=True)
                with self.subTest(prefixed=text.startswith("I reply")), \
                        self.assertRaisesRegex(QueueError, "^reply truncated at max_tokens$"):
                    author.take(ctx, cut, allowed)
            self.assertEqual(list(worktree.iterdir()), [])
            self.assertEqual([(r["model"], r["passed"]) for r in outcomes(ledger)],
                             [("claude-sonnet-5-5", False), ("claude-sonnet-5-5", False)])

    def test_case_14_unescaped_skill_md_from_gemini_is_refused_and_json_mode_parses(self) -> None:
        # Real failure shapes from the 4 post-#170 live gemini-3.8-flash batches (FinishReason.STOP,
        # 2433 to 16052 chars): manifest.json and scripts/check.py were JSON-escaped, then SKILL.md
        # dropped out of JSON string escaping with raw newlines and unescaped double quotes.
        cases = (
            (
                "rate-metrics spec (batches/jfuxm9u1rme3cjtql06tamri0l34l6pxh5e2)",
                {
                    "skills/rate-metrics/manifest.json": '{\n  "id": "rate-metrics",\n  "version": "0.1.0"\n}\n',
                    "skills/rate-metrics/SKILL.md": (
                        "---\nname: rate-metrics\ndescription: Compute rate, percentage, and average metrics.\n---\n"
                        '1. `defect_rate`:\n   - Formula: `round((numerator / denominator) * 100, 2)`\n'
                        '   - Unit: `"percent"`\n'
                    ),
                },
                (
                    '```json\n{"files": {"skills/rate-metrics/manifest.json": "{\\n  \\"id\\": \\"rate-metrics\\",\\n'
                    '  \\"version\\": \\"0.1.0\\"\\n}\\n", "skills/rate-metrics/SKILL.md": "---\nname: rate-metrics\n'
                    'description: Compute rate, percentage, and average metrics.\n---\n'
                    '1. `defect_rate`:\n   - Formula: `round((numerator / denominator) * 100, 2)`\n'
                    '   - Unit: `"percent"`\n"}}\n```'
                ),
            ),
            (
                "s0151 spec (batches/8my02x9u944f0ei02kaac1cps78ni0z82uq0)",
                {
                    "skills/s0151/scripts/check.py": 'if __name__ == "__main__":\n    sys.exit(main())\n',
                    "skills/s0151/SKILL.md": (
                        "---\nname: s0151\ndescription: Calculate revenue, sales, expenses.\n---\n"
                        'Return JSON with no explanatory text:\n\n```json\n{\n  "merchant_name": "Store Name",\n'
                        '  "reporting_period": "January"\n}\n```\n'
                    ),
                },
                (
                    '```json\n{"files": {"skills/s0151/scripts/check.py": "if __name__ == \\"__main__\\":\\n'
                    '    sys.exit(main())\\n", "skills/s0151/SKILL.md": "---\nname: s0151\n'
                    'description: Calculate revenue, sales, expenses.\n---\n'
                    'Return JSON with no explanatory text:\n\n```json\n{\n  "merchant_name": "Store Name",\n'
                    '  "reporting_period": "January"\n}\n```\n"}}\n```'
                ),
            ),
            (
                "s0144 dev_eval (batches/61fzou9kdquo7awwbbzravt3q404c1e7p4c0)",
                {
                    "skills/s0144/SKILL.md": (
                        "---\nname: s0144\ndescription: Produce a JSON confirmation e-mail.\n---\n"
                        "Use only facts stated in the input.\n"
                    ),
                },
                (
                    '```json\n{"files": {"skills/s0144/SKILL.md": "---\nname: s0144\n'
                    'description: Produce a JSON confirmation e-mail.\n---\n'
                    'Use only facts stated in the input.\n"}}\n```'
                ),
            ),
            (
                "s0124 dev_eval (batches/ljaur7okbt7pt0qtk4l1axwai3asro3shggi)",
                {
                    "skills/s0124/scripts/check.py": 'if __name__ == "__main__":\n    main()\n',
                    "skills/s0124/SKILL.md": (
                        "---\nname: s0124\ndescription: Extract tax examination facts.\n---\n"
                        'Return ONE JSON object with exactly these 7 keys:\n```json\n{\n'
                        '  "taxpayer": "<taxpayer name>",\n  "method_books": "cash" | "accrual"\n}\n```\n'
                    ),
                },
                (
                    '```json\n{"files": {"skills/s0124/scripts/check.py": "if __name__ == \\"__main__\\":\\n'
                    '    main()\\n", "skills/s0124/SKILL.md": "---\nname: s0124\n'
                    'description: Extract tax examination facts.\n---\n'
                    'Return ONE JSON object with exactly these 7 keys:\n```json\n{\n'
                    '  "taxpayer": "<taxpayer name>",\n  "method_books": "cash" | "accrual"\n}\n```\n"}}\n```'
                ),
            ),
        )
        for label, expected, broken_raw in cases:
            with self.subTest(label):
                # Strict parse_reply must keep refusing unescaped newlines/quotes in raw Gemini output.
                self.refused(broken_raw)
                # Under Gemini response_mime_type="application/json", the exact same payload is valid JSON.
                escaped_json_mode = json.dumps({"files": expected})
                self.assertEqual(parse_reply(escaped_json_mode), expected)

    def test_case_15_post_171_json_mode_structural_failures_and_response_schema_contract(self) -> None:
        """Even with response_mime_type='application/json' (PR #171), unconstrained Gemini JSON replies can fail
        parse_reply (e.g. s0285, s0124, s0151, s0170, s0274, s0339): inline manifest dict, missing 'files' wrapper,
        empty files map, list-shaped files, or error JSON. parse_reply stays strict, diagnose_reply reports the exact
        shape without leaking content, and files_response_schema locks Gemini's decoder to {"files": {<path>: <str>}}."""
        secret_like = "CANARY_SECRET_BODY_DO_NOT_LOG"
        bad_json_mode_replies = (
            ("inline manifest object (s0285/s0151 shape)",
             json.dumps({"files": {"skills/s0285/manifest.json": {"id": "s0285", "note": secret_like},
                                   "skills/s0285/SKILL.md": secret_like}}),
             "non-string files values"),
            ("missing files wrapper (top-level paths)",
             json.dumps({"skills/s0285/manifest.json": secret_like, "skills/s0285/SKILL.md": secret_like}),
             "none with 'files' key"),
            ("empty files map (77-106 token s0170/s0274/s0339 shape)",
             json.dumps({"files": {}}),
             "files map is empty"),
            ("files as array of objects",
             json.dumps({"files": [{"path": "skills/s0124/SKILL.md", "content": secret_like}]}),
             "files is list, expected dict"),
            ("refusal/error json object without files",
             json.dumps({"error": secret_like}),
             "none with 'files' key"),
        )
        for label, raw, expected_diag in bad_json_mode_replies:
            with self.subTest(label):
                self.refused(raw)
                diag = diagnose_reply(raw)
                self.assertIn(expected_diag, diag)
                self.assertNotIn(secret_like, diag)

        spec_paths = {
            "skills/s0285/manifest.json", "skills/s0285/SKILL.md",
            "skills/s0285/scripts/check.py", "skills/s0285/scripts/answer.py",
            "tests/skills/test_s0285_check.py",
        }
        spec_schema = files_response_schema(spec_paths, require_all=True)
        self.assertEqual(spec_schema["required"], ["files"])
        self.assertEqual(set(spec_schema["properties"]["files"]["required"]), spec_paths)
        self.assertTrue(all(v == {"type": "STRING"} for v in spec_schema["properties"]["files"]["properties"].values()))

        dev_paths = {"skills/s0124/SKILL.md", "skills/s0124/scripts/render.py", "skills/s0124/manifest.json"}
        dev_schema = files_response_schema(dev_paths, require_all=False)
        self.assertNotIn("required", dev_schema["properties"]["files"], "dev_eval must not force render.py")
        self.assertEqual(set(dev_schema["properties"]["files"]["properties"]), dev_paths)


    def test_case_16_an_invalid_escape_from_a_regex_is_read_as_a_literal_backslash(self) -> None:
        r"""Live: OpenRouter files replies with Python regexes failed with 'Invalid \escape' and cost a try."""
        # The reply text exactly as the model sent it: `\d` and `\s` are invalid JSON escapes, `\\t` is a valid one.
        raw = r'{"files": {"skills/fam/gen.py": "import re\nNUM = re.compile(r\"\d+\s*\")\nPATH = \"C:\\tmp\"\n"}}'
        with self.assertRaises(json.JSONDecodeError):
            json.loads(raw)
        self.assertEqual(parse_reply("Here it is:\n```json\n" + raw + "\n```"),
                         {"skills/fam/gen.py": 'import re\nNUM = re.compile(r"\\d+\\s*")\nPATH = "C:\\tmp"\n'})
        # Valid escapes are untouched, so a reply that already parses reads exactly as before.
        self.assertEqual(parse_reply(json.dumps({"files": {"a.py": "r'\\d+'\n\t\\\\"}})), {"a.py": "r'\\d+'\n\t\\\\"})

    def test_case_17_the_escape_repair_does_not_rescue_broken_json(self) -> None:
        for broken in (
            '{"files": {"a.py": "x = 1" "b.py": "y"}}',      # missing comma
            '{"files": {"a.py": "re.compile(r\'\\d\')"',       # cut off, with an invalid escape
            '{"files": {"a.py": "line one\nline two \\d"}}',   # raw newline inside a string
            '{"files": {"a.py": "\\u12"}}',                   # bad \u escape is not repaired
            '{"files": {"a.py": 5, "b.py": "\\d"}}',          # repaired, still a non-string value
        ):
            with self.subTest(broken):
                self.refused(broken)
                self.assertTrue(diagnose_reply(broken))


if __name__ == "__main__":
    unittest.main()
