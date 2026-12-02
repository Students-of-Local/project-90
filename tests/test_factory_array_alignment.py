"""Spec-time refusal for unstable array-indexed x-from-fact alignment (s0678 index collision)."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import PROMPTS, Author
from p90.factory.generate import answer_key_problem, closed_value
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    FAMILY_ID, MANIFEST, FakeRouter, context, make_worktree, reply, skill_files, test_sandbox,
)

SKILL = f"skills/{FAMILY_ID}"

LEVEL_ENUM = {
    "type": "string",
    "enum": ["introductory", "intermediate", "advanced"],
    "x-cues": {
        "introductory": ["intro", "introductory"],
        "intermediate": ["intermediate"],
        "advanced": ["advanced", "graduate"],
    },
}

S0678_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["entries"],
    "properties": {
        "entries": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["author", "year", "title", "level"],
                "properties": {
                    "author": {"type": "string", "x-from-fact": "sources[].author"},
                    "year": {"type": "integer"},
                    "title": {"type": "string", "x-from-fact": "sources[].title"},
                    "level": {"type": "string", "enum": ["introductory", "intermediate", "advanced"]},
                },
            },
        },
    },
}

S0678_FACTS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["topic", "level", "count", "sources"],
    "properties": {
        "topic": {"type": "string"},
        "level": LEVEL_ENUM,
        "count": {"type": "integer"},
        "sources": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["author", "year", "title", "level"],
                "properties": {
                    "author": {"type": "string"},
                    "year": {"type": "integer"},
                    "title": {"type": "string"},
                    "level": LEVEL_ENUM,
                },
            },
        },
    },
}

MATCHING_ONLY_EXAMPLE = {
    "topic": "Nutrition and Family Health",
    "level": "introductory",
    "count": 2,
    "sources": [
        {"author": "Smith, J.", "year": 2019, "title": "Family Meals", "level": "introductory"},
        {"author": "Lee, K.", "year": 2021, "title": "Child Nutrition Basics", "level": "introductory"},
    ],
}

MIXED_CATALOG_EXAMPLE = {
    "topic": "Nutrition and Family Health",
    "level": "introductory",
    "count": 2,
    "sources": [
        {"author": "Smith, J.", "year": 2019, "title": "Family Meals", "level": "introductory"},
        {"author": "Doe, A.", "year": 2015, "title": "Advanced Diets", "level": "advanced"},
        {"author": "Lee, K.", "year": 2021, "title": "Child Nutrition Basics", "level": "introductory"},
    ],
}

S0678_ANSWER_PY = '''def answer(facts: dict) -> dict:
    level = facts["level"]
    count = facts["count"]
    matched = [s for s in facts["sources"] if s["level"] == level]
    chosen = matched[:count]
    return {"entries": [
        {"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]}
        for s in chosen
    ]}
'''


def s0678_manifest(examples: list[dict] | None = None, **overrides) -> dict:
    base = copy.deepcopy(MANIFEST)
    base["output_schema"] = copy.deepcopy(S0678_OUTPUT_SCHEMA)
    base["facts_schema"] = copy.deepcopy(S0678_FACTS_SCHEMA)
    base["facts_examples"] = copy.deepcopy(examples if examples is not None else [MATCHING_ONLY_EXAMPLE])
    base.update(overrides)
    return base


def check_answer(manifest: dict, answer_code: str) -> str | None:
    with tempfile.TemporaryDirectory() as tmp:
        answer_path = Path(tmp) / "answer.py"
        answer_path.write_text(answer_code, encoding="utf-8")
        return answer_key_problem(manifest, answer_path, test_sandbox)


class S0678ArrayAlignmentGuard(unittest.TestCase):
    def run_spec(self, manifest: dict, answer_code: str) -> list[bool]:
        files = skill_files(**{
            f"{SKILL}/manifest.json": json.dumps(manifest),
            f"{SKILL}/scripts/answer.py": answer_code,
        })
        with tempfile.TemporaryDirectory() as tmp:
            router = FakeRouter(Path(tmp) / "state", [(reply(files), "claude-haiku-5-5")])
            try:
                Author(router=router, sandbox=test_sandbox, model="student-1")(context(make_worktree(Path(tmp)), "spec"))
            finally:
                self.passed = [r["passed"] for r in outcomes(router.ledger)]
        return self.passed

    def test_s0678_mixed_catalog_and_matching_only_examples_refused_at_spec(self) -> None:
        # On the mixed (intro, advanced, intro) catalog, the filtered answer fails strict positional closed_value.
        filtered = {
            "entries": [
                {"author": "Smith, J.", "year": 2019, "title": "Family Meals", "level": "introductory"},
                {"author": "Lee, K.", "year": 2021, "title": "Child Nutrition Basics", "level": "introductory"},
            ]
        }
        self.assertFalse(closed_value(filtered, S0678_OUTPUT_SCHEMA, MIXED_CATALOG_EXAMPLE))
        self.assertTrue(closed_value(filtered, S0678_OUTPUT_SCHEMA, MATCHING_ONLY_EXAMPLE))

        # Even when facts_examples only shows matching rows (as in live s0678), spec refuses unstable index alignment.
        with self.assertRaisesRegex(
            QueueError, r"^spec gate failed: answer key \(x-from-fact index alignment on entries\[\]\.author\)$"
        ):
            self.run_spec(s0678_manifest([MATCHING_ONLY_EXAMPLE]), S0678_ANSWER_PY)
        self.assertEqual(self.passed, [False])

        # When facts_examples itself carries the mixed (intro, advanced, intro) catalog, spec also refuses it.
        with self.assertRaisesRegex(
            QueueError, r"^spec gate failed: answer key \(answer\.py on facts_examples\[0\] leaves output_schema\)$"
        ):
            self.run_spec(s0678_manifest([MIXED_CATALOG_EXAMPLE]), S0678_ANSWER_PY)
        self.assertEqual(self.passed, [False])

    def test_catalog_order_with_decision_and_rank_passes_spec(self) -> None:
        # Keeping every source in catalog order with decision + position (the s0656 pattern) stays stably aligned.
        item = S0678_OUTPUT_SCHEMA["properties"]["entries"]["items"]
        schema = copy.deepcopy(S0678_OUTPUT_SCHEMA)
        schema["properties"]["entries"]["items"] = {
            **item,
            "required": ["author", "year", "title", "level", "decision", "position"],
            "properties": {
                **item["properties"],
                "decision": {"type": "string", "enum": ["include", "exclude"]},
                "position": {"type": "integer"},
            },
        }
        answer_code = '''def answer(facts: dict) -> dict:
    level, count = facts["level"], facts["count"]
    picked = [i for i, s in enumerate(facts["sources"]) if s["level"] == level][:count]
    rank = {i: n + 1 for n, i in enumerate(sorted(picked, key=lambda i: facts["sources"][i]["year"]))}
    return {"entries": [
        {
            "author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"],
            "decision": "include" if i in rank else "exclude", "position": rank.get(i, 0),
        }
        for i, s in enumerate(facts["sources"])
    ]}
'''
        manifest = s0678_manifest([MATCHING_ONLY_EXAMPLE, MIXED_CATALOG_EXAMPLE], output_schema=schema)
        self.assertEqual(self.run_spec(manifest, answer_code), [True])

    def test_sorting_reordering_filters_dedup_and_tail_slice_refused(self) -> None:
        cases = {
            "sorted_by_year": '''def answer(facts):
    ordered = sorted(facts["sources"], key=lambda s: (s["year"], s["author"]))
    return {"entries": [{"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]} for s in ordered]}
''',
            "numeric_threshold_filter": '''def answer(facts):
    kept = [s for s in facts["sources"] if s["year"] >= 2018]
    return {"entries": [{"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]} for s in kept]}
''',
            "string_substring_filter": '''def answer(facts):
    kept = [s for s in facts["sources"] if " " in s["title"]]
    return {"entries": [{"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]} for s in kept]}
''',
            "or_filter_across_fields": '''def answer(facts):
    kept = [s for s in facts["sources"] if s["level"] == facts["level"] or s["year"] >= 2018]
    return {"entries": [{"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]} for s in kept]}
''',
            "dedup_drops_duplicate": '''def answer(facts):
    seen, out = set(), []
    for s in facts["sources"]:
        if s["author"] in seen:
            continue
        seen.add(s["author"])
        out.append({"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]})
    return {"entries": out}
''',
            "tail_slice": '''def answer(facts):
    chosen = facts["sources"][-facts["count"]:]
    return {"entries": [{"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]} for s in chosen]}
''',
        }
        manifest = s0678_manifest([MATCHING_ONLY_EXAMPLE])
        for name, code in cases.items():
            with self.subTest(name):
                self.assertEqual(check_answer(manifest, code), "x-from-fact index alignment on entries[].author")

    def test_top_level_mode_gated_sorting_refused(self) -> None:
        manifest = s0678_manifest([MATCHING_ONLY_EXAMPLE])
        manifest["facts_schema"]["properties"]["order"] = {
            "type": "string",
            "enum": ["input", "by_year"],
            "x-cues": {"input": ["catalog order"], "by_year": ["chronological"]},
        }
        manifest["facts_schema"]["required"].append("order")
        manifest["facts_examples"][0]["order"] = "input"
        code = '''def answer(facts):
    items = sorted(facts["sources"], key=lambda s: s["year"]) if facts["order"] == "by_year" else facts["sources"]
    return {"entries": [{"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]} for s in items]}
'''
        self.assertEqual(check_answer(manifest, code), "x-from-fact index alignment on entries[].author")

    def test_domain_guards_and_zipped_arrays_behave_accurately(self) -> None:
        # 1-to-1 map that raises on synthetic zero divisor still passes (exceptions on synthetic probes do not false-refuse).
        raising_1to1 = '''def answer(facts):
    entries = []
    for s in facts["sources"]:
        _ = 100 / s["year"]
        entries.append({"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]})
    return {"entries": entries}
'''
        self.assertIsNone(check_answer(s0678_manifest([MATCHING_ONLY_EXAMPLE]), raising_1to1))

        # Zipped parallel arrays with length assertion: 1-to-1 passes; filtering inside zip is caught via same-length probe.
        zip_manifest = copy.deepcopy(MANIFEST)
        zip_manifest["output_schema"] = {
            "type": "object", "additionalProperties": False, "required": ["pairs"],
            "properties": {"pairs": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["worker", "machine"],
                "properties": {
                    "worker": {"type": "string", "x-from-fact": "workers[].name"},
                    "machine": {"type": "string", "x-from-fact": "machines[].name"},
                },
            }}},
        }
        zip_manifest["facts_schema"] = {
            "type": "object", "additionalProperties": False, "required": ["workers", "machines"],
            "properties": {
                "workers": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["name", "active"],
                    "properties": {
                        "name": {"type": "string"},
                        "active": {"type": "string", "enum": ["yes", "no"], "x-cues": {"yes": ["active"], "no": ["off"]}},
                    },
                }},
                "machines": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["name"],
                    "properties": {"name": {"type": "string"}},
                }},
            },
        }
        zip_manifest["facts_examples"] = [{
            "workers": [{"name": "Ada", "active": "yes"}, {"name": "Ben", "active": "yes"}],
            "machines": [{"name": "M1"}, {"name": "M2"}],
        }]
        ok_zip = '''def answer(facts):
    assert len(facts["workers"]) == len(facts["machines"])
    return {"pairs": [{"worker": w["name"], "machine": m["name"]} for w, m in zip(facts["workers"], facts["machines"])]}
'''
        filtered_zip = '''def answer(facts):
    assert len(facts["workers"]) == len(facts["machines"])
    return {"pairs": [{"worker": w["name"], "machine": m["name"]}
                      for w, m in zip(facts["workers"], facts["machines"]) if w["active"] == "yes"]}
'''
        self.assertIsNone(check_answer(zip_manifest, ok_zip))
        self.assertEqual(check_answer(zip_manifest, filtered_zip), "x-from-fact index alignment on pairs[].worker")

    def test_spec_prompt_states_positional_alignment_rule(self) -> None:
        text = " ".join((PROMPTS / "spec.md").read_text(encoding="utf-8").split())
        self.assertIn("Do not filter, drop, or reorder a fact array whose strings are copied with `[]` in `x-from-fact`", text)


if __name__ == "__main__":
    unittest.main()
