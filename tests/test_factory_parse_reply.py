"""The author reply parser finds the `files` map after prose that quotes JSON (parse_reply, cases 1 to 11)."""
from __future__ import annotations

import json
import unittest

from p90.factory.author import parse_reply
from p90.factory.queue import QueueError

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

    def test_case_6_the_first_object_with_a_files_key_decides(self) -> None:
        self.refused(json.dumps({"files": "see below"}) + "\n" + ANSWER)
        other = {"skills/fam/SKILL.md": "# Other\n"}
        self.assertEqual(parse_reply(ANSWER + "\n" + json.dumps({"files": other})), FILES)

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


if __name__ == "__main__":
    unittest.main()
