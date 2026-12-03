"""Surface variety and small-model robustness rules in the author prompts, and why adding them holds no family back.

1. generator_a.md (dev rows) asks for surface variety: a name opening the input and mid-sentence, thousands commas
   and plain digits, abbreviations and plain words, everyday synonyms for a limit with values on both sides of the
   boundary and exactly at it, 3 layouts (register, prose, packet), and 2 names for each fact. Each named layout
   passes the row gates and a bare labeled form does not (test_factory_occupational_input.py).
2. spec.md and dev_fix.md carry the small-model robustness checklist for SKILL.md: original capitalization, every
   digit kept when commas go, each enum value defined by its exact rule.
3. Each prompt still renders through `fill()` with no `$` placeholder left over.
4. Prompt text is not a floor input. The older-spec refusal reads only the committed spec, so a spec written
   under older prompt text is not refused. The held-out floor is a pinned commit checked by ancestry; its tests
   are in test_factory_heldout_floor.py (b8).
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from string import Template
from unittest import mock

import p90.factory.author as author_module
from p90.factory.author import GATES, Author, fill
from p90.factory.family import load_family
from p90.factory.queue import OlderSpec
from tests.factory_family_fixtures import FAMILY_ID, FakeRouter, context, make_worktree, spec_commit, test_sandbox

PROMPTS = Path(author_module.__file__).resolve().parent / "prompts"
LEFTOVER = re.compile(r"\$(\{?[A-Za-z_])")

GENERATOR_A_RULES = (
    "as the first words of the input in some rows and mid-sentence in others",
    "always written exactly as the fact, same case",
    "with thousands commas (`233,000`) in some rows and as plain digits",
    "by its abbreviation (`YTD`, `PO`, `qty`) in some rows and only in plain words in others",
    "Lay the input out 3 ways across a task's rows",
    "a register or table with other rows and columns around the",
    "running prose, and a packet of several short documents",
    "Change the field order too",
    "name each\n    fact at least 2 ways across the rows",
    "a bare form of one labeled\n    figure per line is refused",
    "an enum value still uses one of its `x-cues` phrases, and a\n    string fact is still written exactly",
    "phrase the comparison with everyday synonyms (maximum, limit, ceiling, cap)",
    "values on both sides of the boundary and exactly at it",
)
ROBUSTNESS_RULES = (
    "Small-model robustness checklist for SKILL.md",
    "character for character with their original capitalization",
    "even when one starts the\n  input or a sentence",
    "at least one example uses a capitalized\n  multi-word name",
    "keep every digit: `233,000` becomes `233000`",
    "Count the digit\n  groups",
    "Define each enum value by its exact rule",
    "differs from the label's\n  everyday meaning",
)


def rendered(name: str) -> str:
    """The prompt through fill(), every placeholder given a plain value."""
    names = Template((PROMPTS / name).read_text(encoding="utf-8")).get_identifiers()
    return fill(name, **{key: f"<{key}>" for key in names})


def folded(text: str) -> str:
    """Whitespace folded, so a rule may wrap at any indent."""
    return " ".join(text.split())


class PromptRulesTest(unittest.TestCase):
    def test_every_prompt_fills_with_no_leftover_placeholder(self) -> None:
        for name in ("generator_a.md", "spec.md", "dev_fix.md"):
            with self.subTest(prompt=name):
                text = rendered(name)
                self.assertIsNone(LEFTOVER.search(text))

    def test_the_leftover_check_can_fail(self) -> None:
        self.assertIsNotNone(LEFTOVER.search("write skills/$family_id/SKILL.md"))
        with self.assertRaises(KeyError):
            fill("spec.md")  # a placeholder with no value is an error, never left in the text

    def test_generator_a_asks_for_surface_variety(self) -> None:
        text = folded(rendered("generator_a.md"))
        for rule in GENERATOR_A_RULES:
            with self.subTest(rule=rule):
                self.assertIn(folded(rule), text)

    def test_spec_and_dev_fix_carry_the_robustness_checklist(self) -> None:
        for name in ("spec.md", "dev_fix.md"):
            text = folded(rendered(name))
            for rule in ROBUSTNESS_RULES:
                with self.subTest(prompt=name, rule=rule):
                    self.assertIn(folded(rule), text)

    def test_the_rules_name_no_family(self) -> None:
        for name in ("generator_a.md", "spec.md", "dev_fix.md"):
            with self.subTest(prompt=name):
                self.assertIsNone(re.search(r"\bs\d{4}\b", (PROMPTS / name).read_text(encoding="utf-8")))

    def test_the_spec_prompt_stays_under_its_old_import_line(self) -> None:
        """The checklist sits inside rule 2, so rule 3's import list (read by test_factory_prompt_gates) is intact."""
        text = (PROMPTS / "spec.md").read_text(encoding="utf-8")
        self.assertLess(text.index("Small-model robustness"), text.index("Imports are limited to:"))


class OlderSpecReadsNoPrompt(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)
        spec_commit(self.worktree)
        self.author = Author(router=FakeRouter(self.root / "ledger", []), sandbox=test_sandbox, model="student-1",
                             state=self.root / "state")
        self.ctx = context(self.worktree, "generator", lambda found: len(found))
        self.manifest = json.loads((self.worktree / "skills" / FAMILY_ID / "manifest.json").read_text())
        self.family = load_family(self.worktree, FAMILY_ID)

    def refuse(self, prompts: Path) -> None:
        with mock.patch.object(author_module, "PROMPTS", prompts):
            self.author.refuse_an_older_spec(self.ctx, self.manifest, self.family)

    def test_a_spec_written_under_other_prompt_text_is_not_older(self) -> None:
        changed = self.root / "prompts"
        shutil.copytree(PROMPTS, changed)
        for path in changed.glob("*.md"):
            path.write_text("a different prompt\n", encoding="utf-8")
        self.refuse(changed)
        self.refuse(self.root / "no-prompts")

    def test_a_spec_pinned_with_other_gates_is_still_older(self) -> None:
        record = self.worktree / "skills" / FAMILY_ID / "protocol.json"
        pinned = json.loads(record.read_text())
        record.write_text(json.dumps({**pinned, "gates": [g for g in GATES if g != "variety"]}))
        with self.assertRaises(OlderSpec):
            self.refuse(PROMPTS)


if __name__ == "__main__":
    unittest.main()
