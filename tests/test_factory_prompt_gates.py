"""The author prompts must name only what the factory's own gates accept.

1. Every script the skill commits is scanned strictly: gen_dev.py (generator A), gen_validation.py (C), and
   check.py and render.py (spec and dev fix). So every import a prompt allows is on the scanner's allowlist,
   and no prompt suggests `random`.
2. The spec prompt names every wrong answer the mutation gate makes, and how a checker catches the type and
   last-digit changes, so a checker written to it can pass.
"""
import re
import unittest
from pathlib import Path

from p90.factory.generate import mutations
from p90.security import ALLOWED_PYTHON_IMPORTS

PROMPTS = Path(__file__).resolve().parents[1] / "src" / "p90" / "factory" / "prompts"
SCANNED_SCRIPT_PROMPTS = ("generator_a.md", "generator_c.md", "spec.md", "dev_fix.md")
# How the spec prompt names each mutation kind; a new kind with no phrase here fails the test.
MUTATION_PHRASES = {
    "drop field": "required field dropped",
    "string to x": 'first text field set\n   to `"x"`',
    "change type": "changed to another type",
    "one char changed": "one character changed",
    "appended junk": "junk appended",
    "empty output": "empty output",
}


def allowed_imports(text: str) -> list[str]:
    found = re.search(r"Imports are limited to:(.*?)\.", text, re.S)
    if not found:
        raise AssertionError("no 'Imports are limited to:' line")
    return [name.strip() for name in found.group(1).replace("\n", " ").split(",") if name.strip()]


class CommittedScriptPromptsTest(unittest.TestCase):
    def test_every_allowed_import_passes_the_scanner(self):
        for name in SCANNED_SCRIPT_PROMPTS:
            with self.subTest(prompt=name):
                imports = allowed_imports((PROMPTS / name).read_text(encoding="utf-8"))
                self.assertTrue(imports)
                self.assertEqual([i for i in imports if i not in ALLOWED_PYTHON_IMPORTS], [])

    def test_no_random_suggested(self):
        for name in SCANNED_SCRIPT_PROMPTS:
            with self.subTest(prompt=name):
                self.assertNotIn("random.Random", (PROMPTS / name).read_text(encoding="utf-8"))

    def test_the_parser_fails_on_a_prompt_without_an_import_line(self):
        with self.assertRaises(AssertionError):
            allowed_imports("derive every choice from random.Random(seed)")


class SpecPromptMutationTest(unittest.TestCase):
    def test_spec_prompt_names_every_mutation_kind(self):
        schema = {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}, "n": {"type": "number"}}}
        kinds = [kind for kind, _ in mutations({"a": "text", "n": 2}, schema)]
        text = (PROMPTS / "spec.md").read_text(encoding="utf-8")
        self.assertEqual(sorted(kinds), sorted(MUTATION_PHRASES))
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertIn(MUTATION_PHRASES[kind], text)

    def test_spec_prompt_shows_the_type_change_and_the_last_digit_change(self):
        text = " ".join((PROMPTS / "spec.md").read_text(encoding="utf-8").split())
        schema = {"type": "object", "properties": {"result": {"type": "number"}, "flag": {"type": "boolean"}}}
        found = dict(mutations({"result": 12.345}, schema))
        self.assertEqual(found["one char changed"], '{"result": 12.341}')
        self.assertIn("can turn 12.345 into 12.341", text)
        self.assertIn("smaller than one unit of the answer's last written digit", text)
        self.assertEqual(dict(mutations({"flag": True}, schema))["change type"], {"flag": "true"})
        self.assertIn("check each field's JSON type before its value", text)


if __name__ == "__main__":
    unittest.main()
