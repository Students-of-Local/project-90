"""Unit tests for the contact-address-vcard Project 90 skill."""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "contact-address-vcard"
SKILL_DIR = ROOT / "skills" / SKILL_ID
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"
GENERATOR = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"
CARD_KEYS = (
    "full_name",
    "role",
    "company",
    "email",
    "phone_raw",
    "street",
    "unit",
    "city",
    "state_region",
    "postal_code",
    "country_code",
    "website",
)


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestContactAddressVcard(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.check = _load("contact_address_check", CHECKER)
        cls.render = _load("contact_address_render", RENDERER)
        cls.gen = _load("contact_address_gen", GENERATOR)

    def setUp(self) -> None:
        self.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        self.dev_by_id = {c["id"]: c for c in self.dev}
        self.held_by_id = {c["id"]: c for c in self.heldout}

    # ------------------------------------------------------------------ static

    def test_security_scan_and_schema_validation(self) -> None:
        report = scan_path(SKILL_DIR, strict=True)
        self.assertEqual(report.findings, [])
        self.assertTrue(report.passed)
        self.assertEqual(validate_skill(SKILL_ID, ROOT), [])

    def test_manifest_and_skill_md_constraints(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], SKILL_ID)
        self.assertEqual(manifest["domain"], "data-extract")
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertLessEqual(manifest["max_params_b"], 3.0)
        self.assertEqual(manifest["max_attempts"], 3)
        self.assertEqual(manifest["temperature"], 0.1)
        self.assertEqual(manifest["max_tokens"], 1024)
        self.assertIs(manifest["think"], False)
        self.assertIs(manifest["runtime_reads_input"], True)
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertNotIn("fulfills", manifest)
        self.assertGreater(len(manifest["bare_prompt"]), 40)

        schema = manifest["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), set(CARD_KEYS))
        self.assertEqual(set(schema["required"]), set(CARD_KEYS))
        for key in CARD_KEYS:
            self.assertEqual(schema["properties"][key]["type"], "string")

        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        for probe in probes:
            self.assertEqual(set(probe), set(CARD_KEYS))
            self.assertTrue(self.render.compute(probe))

        skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(skill_md.splitlines()), 120)
        self.assertNotIn("```", skill_md)
        self.assertIn("## Resume", skill_md)
        self.assertIn("full_name", skill_md)

    def test_renderer_is_pure_and_never_reads_a_case(self) -> None:
        src = RENDERER.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(RENDERER))
        banned_imports = {
            "os",
            "subprocess",
            "urllib",
            "http",
            "socket",
            "shutil",
            "zipfile",
            "importlib",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(
                        alias.name.split(".")[0],
                        {b.split(".")[0] for b in banned_imports},
                    )
            if isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(
                    node.module.split(".")[0], {b.split(".")[0] for b in banned_imports}
                )
            if isinstance(node, ast.Name):
                self.assertNotIn(node.id, {"expected", "case_input", "ground_truth"})
            if isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, {"write_text", "write_bytes"})
        self.assertNotIn("--case", src)
        self.assertNotIn("eval(", src)
        self.assertNotIn("exec(", src)

    # --------------------------------------------------------------- generator

    def test_generator_is_deterministic_and_blind_splits_are_disjoint(self) -> None:
        dev1, dev2 = self.gen.generate_cases("dev"), self.gen.generate_cases("dev")
        held1, held2 = (
            self.gen.generate_cases("heldout"),
            self.gen.generate_cases("heldout"),
        )
        self.assertEqual(dev1, dev2)
        self.assertEqual(held1, held2)
        self.assertEqual(dev1, self.dev)
        self.assertEqual(held1, self.heldout)
        self.assertGreaterEqual(len(dev1), 8)
        self.assertGreaterEqual(len(held1), 15)

        dev_ids = {c["id"] for c in self.dev}
        held_ids = {c["id"] for c in self.heldout}
        self.assertEqual(dev_ids & held_ids, set())
        self.assertEqual(len(dev_ids), len(self.dev))
        self.assertEqual(len(held_ids), len(self.heldout))

        def values(case: dict[str, Any]) -> set[str]:
            exp = case["expected"]
            keys = {
                "full_name",
                "email",
                "company",
                "street",
                "postal_code",
                "phone_e164",
            }
            return {
                value
                for part in ("contact", "address")
                for key, value in exp[part].items()
                if isinstance(value, str) and key in keys
            }

        dev_entities = set().union(*(values(c) for c in self.dev))
        held_entities = set().union(*(values(c) for c in self.heldout))
        self.assertEqual(dev_entities & held_entities, set())

        dev_companies = {c["expected"]["contact"]["company"] for c in self.dev}
        held_companies = {c["expected"]["contact"]["company"] for c in self.heldout}
        self.assertEqual(dev_companies & held_companies, set())
        dev_emails = {c["expected"]["contact"]["email"] for c in self.dev}
        held_emails = {c["expected"]["contact"]["email"] for c in self.heldout}
        self.assertEqual(dev_emails & held_emails, set())

        for case in self.dev + self.heldout:
            self.assertEqual(set(case["card"]), set(CARD_KEYS))
            self.assertIn("BEGIN:VCARD", case["expected"]["vcard"])
            self.assertEqual(case["expected"]["vcard"][-1], "END:VCARD")

    def test_cases_cover_us_and_international_address_blocks(self) -> None:
        countries = {
            c["expected"]["address"]["country_code"] for c in self.dev + self.heldout
        }
        for code in (
            "US",
            "CA",
            "GB",
            "DE",
            "FR",
            "AU",
            "NL",
            "IE",
            "ES",
            "IT",
            "CH",
            "JP",
            "SG",
        ):
            self.assertIn(code, countries)
        kinds = set()
        for case in self.dev + self.heldout:
            text = case["input"].lower()
            if "target:" in text:
                kinds.add("target")
            if "crm lead" in text:
                kinds.add("crm")
            if "[at]" in text:
                kinds.add("obfuscated")
            if "ste " in text or "bldg " in text or "floor " in text:
                kinds.add("unit-abbrev")
        self.assertEqual(kinds, {"target", "crm", "obfuscated", "unit-abbrev"})

    # ---------------------------------------------------------------- renderer

    def test_reference_cards_render_and_grade_on_both_splits(self) -> None:
        for case in self.dev + self.heldout:
            raw = json.dumps(case["card"], ensure_ascii=False)
            rendered = run_renderer(RENDERER, raw)
            self.assertTrue(rendered.passed, f"{case['id']}: {rendered.output}")
            self.assertEqual(json.loads(rendered.output), case["expected"], case["id"])

            runtime_case = {"id": case["id"], "input": case["input"]}
            rt = run_checker(
                CHECKER, "runtime", runtime_case, rendered.output, include_input=True
            )
            self.assertTrue(rt.passed, f"{case['id']} runtime: {rt.output}")
            gr = run_checker(CHECKER, "grade", case, rendered.output)
            self.assertTrue(gr.passed, f"{case['id']} grade: {gr.output}")

    def test_renderer_normalizes_printed_spellings(self) -> None:
        case = self.dev_by_id["dev-us-vendor-card-denver"]
        card = dict(case["card"])
        card["email"] = "DWHITFIELD@GRANITEPEAK.EXAMPLE"
        card["unit"] = "Ste 210"
        card["country_code"] = "USA"
        out = self.render.compute(card)
        self.assertEqual(out["contact"]["email"], "dwhitfield@granitepeak.example")
        self.assertEqual(out["address"]["unit"], "Suite 210")
        self.assertEqual(out["address"]["country_code"], "US")
        self.assertEqual(out, case["expected"])

        gb = dict(self.dev_by_id["dev-gb-signature-edinburgh"]["card"])
        gb["email"] = "r.macleod [at] caledonia-paper.example"
        gb["postal_code"] = "eh2 2er"
        gb["phone_raw"] = "0131 555 0182"
        out_gb = self.render.compute(gb)
        self.assertEqual(
            out_gb["contact"]["email"], "r.macleod@caledonia-paper.example"
        )
        self.assertEqual(out_gb["address"]["postal_code"], "EH2 2ER")
        self.assertEqual(out_gb["contact"]["phone_e164"], "+441315550182")

        ca = dict(self.dev_by_id["dev-ca-contact-toronto"]["card"])
        ca["state_region"] = "Ontario"
        ca["postal_code"] = "m5j2y5"
        ca["website"] = "https://www.mapleridge.example/contact"
        out_ca = self.render.compute(ca)
        self.assertEqual(out_ca["address"]["state_region"], "ON")
        self.assertEqual(out_ca["address"]["postal_code"], "M5J 2Y5")
        self.assertEqual(out_ca["contact"]["website"], "https://mapleridge.example")

        us = dict(self.dev_by_id["dev-us-signature-portland"]["card"])
        us["phone_raw"] = "1 (503) 555-0142 ext 217"
        us["unit"] = ""
        us["street"] = "1200 NW Marshall St, Suite 400"
        out_us = self.render.compute(us)
        self.assertEqual(out_us["contact"]["phone_e164"], "+15035550142")
        self.assertEqual(out_us["address"]["unit"], "Suite 400")
        self.assertEqual(out_us["address"]["street"], "1200 NW Marshall St")

        au = dict(self.dev_by_id["dev-au-shipping-sydney"]["card"])
        au["unit"] = ""
        au["street"] = "Suite 502, 45 Pyrmont Bridge Rd"
        au["state_region"] = "NSW"
        out_au = self.render.compute(au)
        self.assertEqual(out_au["address"]["unit"], "Suite 502")
        self.assertEqual(out_au["address"]["street"], "45 Pyrmont Bridge Rd")

        crm = dict(self.dev_by_id["dev-us-crm-lead-chicago"]["card"])
        crm["street"] = "815 W Fulton Market, Chicago, Illinois 60607"
        out_crm = self.render.compute(crm)
        self.assertEqual(out_crm["address"]["street"], "815 W Fulton Market")
        self.assertEqual(out_crm["address"]["city"], "Chicago")
        self.assertEqual(out_crm["address"]["state_region"], "IL")
        self.assertEqual(out_crm["address"]["postal_code"], "60607")

    def test_vcard_lines_escape_reserved_characters(self) -> None:
        case = self.dev_by_id["dev-us-signature-portland"]
        lines = case["expected"]["vcard"]
        self.assertIn("TITLE:Senior Buyer\\, Procurement", lines)
        self.assertIn("FN:Maya Chen", lines)
        self.assertIn("TEL;TYPE=WORK,VOICE:+15035550142", lines)
        self.assertIn("EMAIL;TYPE=WORK:maya.chen@northgate.example", lines)
        self.assertIn(
            "ADR;TYPE=WORK:;Suite 400;1200 NW Marshall St;Portland;OR;97209;US", lines
        )
        self.assertIn("URL:https://northgatesupply.example", lines)
        self.assertEqual(lines[0], "BEGIN:VCARD")
        self.assertEqual(lines[1], "VERSION:3.0")
        self.assertEqual(lines[-1], "END:VCARD")

    def test_renderer_rejects_broken_cards(self) -> None:
        good = dict(self.dev_by_id["dev-gb-signature-edinburgh"]["card"])
        for label, raw in (
            ("empty", ""),
            ("not json", "Ste 5, Bristol"),
            ("fenced", "```json\n" + json.dumps(good) + "\n```"),
            (
                "missing key",
                json.dumps({k: v for k, v in good.items() if k != "country_code"}),
            ),
            ("extra key", json.dumps({**good, "notes": "call first"})),
            ("bad country", json.dumps({**good, "country_code": "Atlantis"})),
            ("bad postal", json.dumps({**good, "postal_code": "ZZ"})),
            ("bad email", json.dumps({**good, "email": "rory at caledonia"})),
            ("bad phone", json.dumps({**good, "phone_raw": "call the office"})),
        ):
            with self.subTest(case=label):
                result = run_renderer(RENDERER, raw)
                self.assertFalse(result.passed, label)
                self.assertIn("FIX:", result.output)

    # ----------------------------------------------------------------- checker

    def test_runtime_rejects_broken_rendered_output(self) -> None:
        case = self.dev_by_id["dev-us-signature-portland"]
        good = case["expected"]
        runtime_case = {"id": case["id"], "input": case["input"]}

        def fail(payload: Any) -> None:
            result = run_checker(
                CHECKER,
                "runtime",
                runtime_case,
                json.dumps(payload),
                include_input=True,
            )
            self.assertFalse(result.passed)
            self.assertIn("FIX:", result.output)

        self.assertTrue(
            run_checker(
                CHECKER, "runtime", runtime_case, json.dumps(good), include_input=True
            ).passed
        )
        broken = json.loads(json.dumps(good))
        broken["contact"]["email"] = "Not A Mail"
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["contact"]["phone_e164"] = "(503) 555-0142"
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["address"]["postal_code"] = "9720"
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["contact"]["full_name"] = "Jordan Vale"
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["address"]["city"] = "Salem"
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["vcard"] = [
            line for line in broken["vcard"] if not line.startswith("FN:")
        ]
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["vcard"] = [
            line for line in broken["vcard"] if not line.startswith("ADR")
        ]
        fail(broken)

        broken = json.loads(json.dumps(good))
        broken["contact"]["website"] = "http://Northgate.example/"
        fail(broken)

        extra = json.loads(json.dumps(good))
        extra["notes"] = "call first"
        fail(extra)

    def test_grade_rejects_wrong_missing_extra_malformed_and_cross_case(self) -> None:
        case = self.dev_by_id["dev-us-signature-portland"]
        good = case["expected"]

        wrong_value = json.loads(json.dumps(good))
        wrong_value["contact"]["role"] = "Junior Buyer"

        missing_field = json.loads(json.dumps(good))
        del missing_field["contact"]["role"]

        extra_field = json.loads(json.dumps(good))
        extra_field["address"]["country"] = "United States"

        wrong_vcard = json.loads(json.dumps(good))
        wrong_vcard["vcard"] = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            "FN:Maya Chen",
            "END:VCARD",
        ]

        peer = self.dev_by_id["dev-sg-vendor-singapore"]["expected"]

        for label, payload in (
            ("wrong value", wrong_value),
            ("missing field", missing_field),
            ("extra field", extra_field),
            ("malformed artifact", "not json at all"),
            ("broken vcard", wrong_vcard),
            ("cross case", peer),
        ):
            with self.subTest(case=label):
                text = payload if isinstance(payload, str) else json.dumps(payload)
                result = run_checker(CHECKER, "grade", case, text)
                self.assertFalse(result.passed, label)
                self.assertTrue(
                    "FAIL:" in result.output or "FIX:" in result.output, result.output
                )

    def test_grade_requires_exact_vcard_lines(self) -> None:
        case = self.dev_by_id["dev-de-vendor-berlin"]
        good = case["expected"]
        for index, line in enumerate(good["vcard"]):
            broken = json.loads(json.dumps(good))
            if line == "END:VCARD":
                broken["vcard"] = broken["vcard"][:-1] + ["END:VCARD "]
            else:
                broken["vcard"][index] = line + " "
            result = run_checker(CHECKER, "grade", case, json.dumps(broken))
            self.assertFalse(
                result.passed, f"vcard line {index} accepted with a trailing space"
            )


if __name__ == "__main__":
    unittest.main()
