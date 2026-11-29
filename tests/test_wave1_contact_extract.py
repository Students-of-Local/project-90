"""Tests for the contact-extract Wave 1 skill: renderer, two-layer checker, golden evals, and strict disjointness."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_DIR = ROOT / "skills" / "contact-extract"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"
EXPECTED_KEYS = {"name", "role", "company", "email", "phone", "url"}


def _word_4grams_alnum(text: str) -> set[tuple[str, ...]]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(tokens[i : i + 4]) for i in range(max(0, len(tokens) - 3))}


def _word_4grams_ws(text: str) -> set[tuple[str, ...]]:
    tokens = text.lower().split()
    return {tuple(tokens[i : i + 4]) for i in range(max(0, len(tokens) - 3))}


class TestContactExtractSkillContract(unittest.TestCase):
    def test_manifest_skill_md_and_security_scan(self) -> None:
        self.assertEqual(validate_skill("contact-extract", ROOT), [])
        sec = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(sec.passed, f"Security findings: {sec.findings}")

        spec = load_skill("contact-extract", ROOT)
        self.assertEqual(spec.manifest["id"], "contact-extract")
        self.assertEqual(spec.manifest["domain"], "data-extract")
        self.assertLessEqual(spec.manifest["max_params_b"], 3.0)
        self.assertEqual(spec.manifest["renderer"], "scripts/render.py")
        self.assertEqual(spec.manifest["checker"], "scripts/check.py")

        skill_text = spec.skill_md_path.read_text(encoding="utf-8")
        lines = skill_text.splitlines()
        self.assertLessEqual(len(lines), 115, f"SKILL.md has {len(lines)} lines (limit 115)")
        self.assertNotIn("```", skill_text, "SKILL.md must not contain triple backticks")
        self.assertTrue(skill_text.startswith("---\nname: contact-extract\n"))


class TestContactExtractRenderer(unittest.TestCase):
    def test_renders_flat_json_and_normalizes_all_fields(self) -> None:
        raw = json.dumps(
            {
                "name": "Dr. Samuel Okafor, MD, PhD",
                "role": "Chief Medical Officer",
                "company": "Veridian Diagnostics",
                "email": "mailto:S.Okafor@VeridianDX.com",
                "phone": "Office: (617) 555-0129 ext. 88",
                "url": "<www.VeridianDX.com/Labs>",
            }
        )
        res = run_renderer(RENDERER, raw)
        self.assertTrue(res.passed, res.output)
        out = json.loads(res.output)
        self.assertEqual(
            out["contact"],
            {
                "name": "Samuel Okafor",
                "role": "Chief Medical Officer",
                "company": "Veridian Diagnostics",
                "email": "s.okafor@veridiandx.com",
                "phone": "+16175550129;ext=88",
                "url": "https://www.veridiandx.com/Labs",
            },
        )
        expected_vcard = "\n".join(
            [
                "BEGIN:VCARD",
                "VERSION:3.0",
                "FN:Samuel Okafor",
                "N:Okafor;Samuel;;;",
                "ORG:Veridian Diagnostics",
                "TITLE:Chief Medical Officer",
                "TEL;TYPE=WORK,VOICE:+16175550129;ext=88",
                "EMAIL;TYPE=INTERNET:s.okafor@veridiandx.com",
                "URL:https://www.veridiandx.com/Labs",
                "END:VCARD",
            ]
        )
        self.assertEqual(out["vcard"], expected_vcard)

    def test_renders_nested_contact_and_handles_nulls_and_intl_phones(self) -> None:
        raw = json.dumps(
            {
                "contact": {
                    "name": "Prof. Alistair Finch",
                    "role": "",
                    "company": "N/A",
                    "email": "A.Finch@Thamesbridge.AC.UK",
                    "phone": "+44 (0) 121 496 0317",
                    "url": "null",
                }
            }
        )
        res = run_renderer(RENDERER, raw)
        self.assertTrue(res.passed, res.output)
        out = json.loads(res.output)
        self.assertEqual(
            out["contact"],
            {
                "name": "Alistair Finch",
                "role": None,
                "company": None,
                "email": "a.finch@thamesbridge.ac.uk",
                "phone": "+441214960317",
                "url": None,
            },
        )
        self.assertNotIn("ORG:", out["vcard"])
        self.assertNotIn("TITLE:", out["vcard"])
        self.assertNotIn("URL:", out["vcard"])

    def test_renderer_strips_credentials_and_rejects_bad_inputs(self) -> None:
        for raw_name, clean_name in [
            ("Ms. Camille Laurent, PMP", "Camille Laurent"),
            ("Mr. Arthur Pendelton, Esq.", "Arthur Pendelton"),
            ("Howard Klein, CPA", "Howard Klein"),
            ("Rajesh Kulkarni, PE", "Rajesh Kulkarni"),
            ("Dr. Samuel Okafor, Ph.D., M.D.", "Samuel Okafor"),
            ("Samuel Okafor, MD PhD", "Samuel Okafor"),
            ("Okafor, Samuel", "Samuel Okafor"),
        ]:
            payload = json.dumps(
                {
                    "name": raw_name,
                    "role": None,
                    "company": None,
                    "email": None,
                    "phone": None,
                    "url": None,
                }
            )
            res = run_renderer(RENDERER, payload)
            self.assertTrue(res.passed, res.output)
            self.assertEqual(json.loads(res.output)["contact"]["name"], clean_name)

        bad_inputs = [
            "",
            "```json\n{}\n```",
            "Here is the JSON: {}",
            "{not valid json}",
            json.dumps({"name": "Ada"}),
            json.dumps({"name": "Ada Lovelace", "role": None, "company": None, "email": "bad-email", "phone": None, "url": None}),
            json.dumps({"name": "Ada Lovelace", "role": None, "company": None, "email": None, "phone": "Fax: 415-555-0199", "url": None}),
            json.dumps({"name": "Ada Lovelace", "role": None, "company": None, "email": None, "phone": "555-0199", "url": None}),
            json.dumps({"name": "Ada Lovelace", "role": None, "company": None, "email": None, "phone": None, "url": "ada@example.com"}),
        ]
        for bad in bad_inputs:
            res = run_renderer(RENDERER, bad)
            self.assertFalse(res.passed, f"Expected renderer failure for {bad!r}")
            self.assertIn("FIX:", res.output)


class TestContactExtractChecker(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = {c["id"]: c for c in load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")}
        self.heldout = {c["id"]: c for c in load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")}

    def _render_expected(self, case: dict) -> str:
        res = run_renderer(RENDERER, json.dumps(case["expected"]), {"id": case["id"], "input": case["input"]})
        self.assertTrue(res.passed, f"{case['id']} render failed: {res.output}")
        return res.output

    def test_runtime_passes_valid_output(self) -> None:
        case = self.dev["dev-01"]
        rendered = self._render_expected(case)
        res = run_checker(CHECKER, "runtime", {"id": case["id"], "input": case["input"]}, rendered)
        self.assertTrue(res.passed, res.output)

    def test_runtime_rejects_failure_modes(self) -> None:
        case = self.dev["dev-01"]
        runtime_case = {"id": case["id"], "input": case["input"]}
        valid = json.loads(self._render_expected(case))

        # 1. Markdown code fences
        r_fence = run_checker(CHECKER, "runtime", runtime_case, "```json\n" + json.dumps(valid) + "\n```")
        self.assertFalse(r_fence.passed)
        self.assertIn("markdown code fences", r_fence.output)

        # 2. Missing / wrong keys
        r_keys = run_checker(CHECKER, "runtime", runtime_case, json.dumps({"contact": valid["contact"]}))
        self.assertFalse(r_keys.passed)
        self.assertIn("Missing required top-level", r_keys.output)

        # 3. Hallucinated email not in input
        bad_email = json.loads(json.dumps(valid))
        bad_email["contact"]["email"] = "fake@cedarlinemfg.com"
        bad_email["vcard"] = bad_email["vcard"].replace("rachel.alvarez@cedarlinemfg.com", "fake@cedarlinemfg.com")
        r_email = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_email))
        self.assertFalse(r_email.passed)
        self.assertIn("does not appear in the input text", r_email.output)

        # 4. Selecting Fax number instead of voice phone
        fax_pick = json.loads(json.dumps(valid))
        fax_pick["contact"]["phone"] = "+12065550177"
        fax_pick["vcard"] = fax_pick["vcard"].replace("+12065550114", "+12065550177")
        r_fax = run_checker(CHECKER, "runtime", runtime_case, json.dumps(fax_pick))
        self.assertFalse(r_fax.passed)
        self.assertIn("ONLY as Fax", r_fax.output)

        # 5. Fax-only input where model picks the Fax line
        fax_only_case = self.dev["dev-04"]
        fax_only_bad = json.loads(self._render_expected(fax_only_case))
        fax_only_bad["contact"]["phone"] = "+15125550131"
        fax_only_bad["vcard"] = fax_only_bad["vcard"].replace("END:VCARD", "TEL;TYPE=WORK,VOICE:+15125550131\nEND:VCARD")
        r_fax2 = run_checker(
            CHECKER,
            "runtime",
            {"id": fax_only_case["id"], "input": fax_only_case["input"]},
            json.dumps(fax_only_bad),
        )
        self.assertFalse(r_fax2.passed)
        self.assertIn("ONLY as Fax", r_fax2.output)

        # 6. Hallucinated URL inferred from email domain when no website exists in input
        no_url_case = self.dev["dev-06"]
        hallucinated_url = json.loads(self._render_expected(no_url_case))
        hallucinated_url["contact"]["url"] = "https://thamesbridge.ac.uk"
        hallucinated_url["vcard"] = hallucinated_url["vcard"].replace("END:VCARD", "URL:https://thamesbridge.ac.uk\nEND:VCARD")
        r_url = run_checker(
            CHECKER,
            "runtime",
            {"id": no_url_case["id"], "input": no_url_case["input"]},
            json.dumps(hallucinated_url),
        )
        self.assertFalse(r_url.passed)
        self.assertIn("Do not infer a URL from an email domain", r_url.output)

        # 7. Picking Zoom meeting link or unsubscribe link as contact URL
        zoom_case = self.dev["dev-11"]
        zoom_bad = json.loads(self._render_expected(zoom_case))
        zoom_bad["contact"]["url"] = "https://us06web.zoom.us/j/9412837461"
        zoom_bad["vcard"] = zoom_bad["vcard"].replace(
            "END:VCARD", "URL:https://us06web.zoom.us/j/9412837461\nEND:VCARD"
        )
        r_zoom = run_checker(
            CHECKER,
            "runtime",
            {"id": zoom_case["id"], "input": zoom_case["input"]},
            json.dumps(zoom_bad),
        )
        self.assertFalse(r_zoom.passed)
        self.assertIn("unsubscribe, privacy, or meeting-join link", r_zoom.output)

        # 8. Hallucinated name or vCard mismatch
        bad_vc = json.loads(json.dumps(valid))
        bad_vc["vcard"] = bad_vc["vcard"].replace("FN:Rachel Alvarez", "FN:Wrong Name")
        r_vc = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_vc))
        self.assertFalse(r_vc.passed)
        self.assertIn("FN:Rachel Alvarez", r_vc.output)

    def test_grade_catches_distractor_and_vcard_mismatch(self) -> None:
        # 1. Forwarded-message distractor is now caught immediately at Layer 1 runtime!
        case = self.dev["dev-02"]
        wrong_person = {
            "name": "Diane Cho",
            "role": "Warehouse Lead",
            "company": "PierNine Depot",
            "email": "dcho@piernine.com",
            "phone": "+15035550166",
            "url": None,
        }
        rendered_fwd = run_renderer(RENDERER, json.dumps(wrong_person), {"id": case["id"], "input": case["input"]})
        self.assertTrue(rendered_fwd.passed, rendered_fwd.output)
        rt_fwd = run_checker(CHECKER, "runtime", {"id": case["id"], "input": case["input"]}, rendered_fwd.output)
        self.assertFalse(rt_fwd.passed)
        self.assertIn("forwarded/quoted", rt_fwd.output)

        # 2. Grounded semantic mismatch (wrong role substring) passes runtime but fails grade
        wrong_role = {
            "name": "Owen Callahan",
            "role": "Dispatch",
            "company": "Harborlight Freight",
            "email": "owen@harborlightfreight.io",
            "phone": None,
            "url": "https://harborlightfreight.io",
        }
        rendered_role = run_renderer(RENDERER, json.dumps(wrong_role), {"id": case["id"], "input": case["input"]})
        self.assertTrue(rendered_role.passed, rendered_role.output)
        rt = run_checker(CHECKER, "runtime", {"id": case["id"], "input": case["input"]}, rendered_role.output)
        self.assertTrue(rt.passed, rt.output)
        gr = run_checker(CHECKER, "grade", case, rendered_role.output)
        self.assertFalse(gr.passed)
        self.assertIn("contact.role='Dispatch' expected 'Supply Chain Analyst'", gr.output)

    def test_all_dev_and_heldout_golden_cases_self_consistent(self) -> None:
        self.assertGreaterEqual(len(self.dev), 25)
        self.assertGreaterEqual(len(self.heldout), 20)

        for split_name, mapping in (("dev", self.dev), ("heldout", self.heldout)):
            for cid, case in mapping.items():
                exp = case["expected"]
                self.assertEqual(set(exp.keys()), EXPECTED_KEYS, f"{split_name}/{cid} unexpected keys")
                self.assertIsInstance(exp["name"], str)
                self.assertTrue(exp["name"].strip())
                rendered = self._render_expected(case)
                rt = run_checker(CHECKER, "runtime", {"id": cid, "input": case["input"]}, rendered)
                self.assertTrue(rt.passed, f"{split_name}/{cid} runtime failed: {rt.output}")
                gr = run_checker(CHECKER, "grade", case, rendered)
                self.assertTrue(gr.passed, f"{split_name}/{cid} grade failed: {gr.output}")

    def test_strict_disjointness_between_dev_heldout_and_skill_md(self) -> None:
        dev_list = list(self.dev.values())
        held_list = list(self.heldout.values())
        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")

        # IDs disjoint
        self.assertEqual(set(self.dev.keys()) & set(self.heldout.keys()), set())

        # Input hashes disjoint
        dev_hashes = {hashlib.sha256(c["input"].strip().encode("utf-8")).hexdigest() for c in dev_list}
        held_hashes = {hashlib.sha256(c["input"].strip().encode("utf-8")).hexdigest() for c in held_list}
        self.assertEqual(len(dev_hashes), len(dev_list))
        self.assertEqual(len(held_hashes), len(held_list))
        self.assertEqual(dev_hashes & held_hashes, set())

        # Names, companies, emails, phones, urls disjoint
        for field in ("name", "company", "email", "phone", "url"):
            d_vals = {c["expected"][field].lower() for c in dev_list if c["expected"][field] is not None}
            h_vals = {c["expected"][field].lower() for c in held_list if c["expected"][field] is not None}
            self.assertEqual(d_vals & h_vals, set(), f"Overlap in {field}: {d_vals & h_vals}")

        # 4-gram disjointness (alphanumeric + whitespace tokens) across dev, heldout, and SKILL.md
        for label, gram_fn in (("alnum", _word_4grams_alnum), ("ws", _word_4grams_ws)):
            dev_g = set().union(*(gram_fn(c["input"]) for c in dev_list))
            held_g = set().union(*(gram_fn(c["input"]) for c in held_list))
            skill_g = gram_fn(skill_text)
            self.assertEqual(dev_g & held_g, set(), f"{label} 4-gram overlap dev vs heldout: {dev_g & held_g}")
            self.assertEqual(skill_g & dev_g, set(), f"{label} 4-gram overlap SKILL.md vs dev: {skill_g & dev_g}")
            self.assertEqual(skill_g & held_g, set(), f"{label} 4-gram overlap SKILL.md vs heldout: {skill_g & held_g}")


if __name__ == "__main__":
    unittest.main()
