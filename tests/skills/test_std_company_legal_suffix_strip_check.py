from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "std-company-legal-suffix-strip"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s43_render_test", SKILL / "scripts" / "render.py")
CHECK = _load("s43_check_test", SKILL / "scripts" / "check.py")


class TestStdCompanyLegalSuffixStrip(unittest.TestCase):
    def test_all_eval_rows_roundtrip(self) -> None:
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        tasks = set(manifest["fulfills"])
        self.assertEqual(len(tasks), 5)
        for split in ("dev.jsonl", "heldout.jsonl"):
            rows = [
                json.loads(line)
                for line in (SKILL / "evals" / split).read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertGreater(len(rows), 0)
            for row in rows:
                exp = row["expected"]
                tid = exp["task_id"]
                self.assertIn(tid, tasks)
                req = json.dumps({"task_id": tid, "input": json.loads(row["input"])}, ensure_ascii=False)
                out = RENDER.render(req)
                self.assertEqual(json.loads(out), exp, f"{split} {row['id']}")
                self.assertTrue(CHECK.check_output("runtime", row, out)[0], f"{split} {row['id']}")
                self.assertTrue(CHECK.check_output("grade", row, out)[0], f"{split} {row['id']}")

    def test_mutations_and_malformed_rejected(self) -> None:
        rows = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows[:12]:
            exp = row["expected"]
            mut = dict(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
            self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])

        for bad in (
            "nope",
            json.dumps({"task_id": "bad", "input": {}}),
            '{"task_id":"std-company-legal-suffix-strip","input":{"company_name":{"x":1e309}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad)

    def test_company_compound_suffixes(self) -> None:
        for raw, want_base in (
            ("Harbor GmbH & Co. KG", "Harbor"),
            ("Acme, L.L.C.", "Acme"),
            ("Benson & Co.", "Benson"),
            ("Harbor Pty Ltd", "Harbor"),
        ):
            res = RENDER.compute("std-company-legal-suffix-strip", {"company_name": {"name": raw}})
            self.assertEqual(res["status"], "valid", raw)
            self.assertEqual(res["base_name"], want_base, raw)
            self.assertTrue(CHECK.check_output("runtime", {"input": json.dumps({"company_name": {"name": raw}})}, json.dumps(res))[0])

    def test_person_name_punctuation_and_clashing_suffixes(self) -> None:
        for bad in ("Joe - Brown", "Amy ... Jones", "Mia Smith, Jr., III", "Sanchez, Jane ."):
            res = RENDER.compute("std-person-name-parse-split", {"person_name": {"name": bad}})
            self.assertEqual(res["status"], "invalid", bad)
        for good in ("Doe, Jane, Jr.", "Lee, Dr. Amy L."):
            res = RENDER.compute("std-person-name-parse-split", {"person_name": {"name": good}})
            self.assertEqual(res["status"], "valid", good)

    def test_markdown_code_and_escapes(self) -> None:
        for txt in (
            "    [[gone]]",
            "~~~text\n[[gone]]\n~~~",
            "`` some ` [[gone]] ``",
            "~~~~\n~~~\n[[gone]]\n~~~~",
            "\\[[gone]]",
        ):
            res = RENDER.compute(
                "std-obsidian-backlink-orphan-map",
                {"md_graph": {"notes": {"a.md": txt + "\n[[b]]", "b.md": "[[a]]"}}},
            )
            self.assertEqual(res["status"], "valid", repr(txt))
            self.assertEqual(res["broken_links"], [], repr(txt))

    def test_terraform_version_status_and_cloud_id(self) -> None:
        def _mk(ver, inst, cloud):
            return {
                "tf_orphan": {
                    "tfstate": {
                        "version": ver,
                        "serial": 1,
                        "resources": [{"mode": "managed", "type": "example", "instances": [{"attributes": {"id": "a"}, **inst}]}],
                    },
                    "cloud_inventory": [{"id": "a", "type": "example", "attrs": cloud}],
                }
            }

        self.assertEqual(RENDER.compute("std-terraform-state-orphan-audit", _mk(4, {}, {}))["status"], "valid")
        self.assertEqual(RENDER.compute("std-terraform-state-orphan-audit", _mk(4.0, {}, {}))["status"], "invalid")
        self.assertEqual(RENDER.compute("std-terraform-state-orphan-audit", _mk(4, {"status": "unknown"}, {}))["status"], "invalid")
        self.assertEqual(RENDER.compute("std-terraform-state-orphan-audit", _mk(4, {}, {"id": "b"}))["status"], "invalid")

    def test_fuzzy_synonym_conflict_and_non_ascii(self) -> None:
        c1 = RENDER.compute(
            "std-lookup-fuzzy-canon-map",
            {"fuzzy_canon": {"vocab": ["foo", "bar"], "synonyms": {"Foo": "bar"}, "inputs": ["foo"]}},
        )
        self.assertEqual(c1["status"], "invalid")
        self.assertIn("CONFLICTING_SYNONYM", c1["errors"])

        c2 = RENDER.compute(
            "std-lookup-fuzzy-canon-map",
            {"fuzzy_canon": {"vocab": ["foo", "bar"], "inputs": ["b\u00e4r"]}},
        )
        self.assertEqual(c2["status"], "invalid")
        self.assertIn("NON_ASCII_INPUT", c2["errors"])


    def test_extra_routes_are_rejected_with_actionable_feedback(self):
        for tid, key in RENDER.TASKS.items():
            for value in ({}, None, {"sample": [1, 2]}):
                request = {"task_id": tid, "input": {key: value, "other": "not echoed"}}
                with self.assertRaisesRegex(ValueError, "Remove every sibling") as exc:
                    RENDER.render(json.dumps(request))
                self.assertIn(repr(key), str(exc.exception))
                self.assertNotIn("not echoed", str(exc.exception))


if __name__ == "__main__":
    unittest.main()
