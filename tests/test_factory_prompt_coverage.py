"""The author prompts carry the coverage check's rules (RUBRIC.md item 9b), so the skill and its cases are built
to the same bar the checker grades. The four rules come verbatim from the pre-registered COVERAGE.md block."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "src" / "p90" / "factory" / "prompts"
COVERAGE = ROOT / "research" / "frame" / "COVERAGE.md"
GENERATORS = ("generator_a.md", "generator_b.md", "generator_c.md")


def flat(text: str) -> str:
    return " ".join(text.split())


def coverage_rules() -> list[str]:
    block = re.search(r"<!-- coverage:begin -->\n(.*?)<!-- coverage:end -->", COVERAGE.read_text(encoding="utf-8"), re.S)
    rules = re.findall(r"^\d\. (.*?)(?=^\d\. |^\s*$)", block.group(1), re.S | re.M)
    return [flat(rule) for rule in rules]


class CoverageRulesInPrompts(unittest.TestCase):
    def test_the_coverage_block_has_four_rules(self) -> None:
        self.assertEqual(len(coverage_rules()), 4)

    def test_the_spec_prompt_states_each_rule_verbatim(self) -> None:
        spec = flat((PROMPTS / "spec.md").read_text(encoding="utf-8"))
        for number, rule in enumerate(coverage_rules(), 1):
            with self.subTest(rule=number):
                self.assertIn(f"{number}. {rule}", spec)

    def test_each_generator_prompt_asks_for_every_named_action(self) -> None:
        for name in GENERATORS:
            with self.subTest(prompt=name):
                text = flat((PROMPTS / name).read_text(encoding="utf-8"))
                self.assertIn("every action the statement names", text)
                self.assertIn("not a narrower subtask", text)


if __name__ == "__main__":
    unittest.main()
