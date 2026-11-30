"""Unit tests for the shipping-tracking-extract Project 90 skill."""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "shipping-tracking-extract"
SKILL_DIR = ROOT / "skills" / SKILL_ID
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"
GENERATOR = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"

REVERSED_BANNED_WORDS = (
    "navonod",
    "yenab",
    "yenabd",
    "57yenab",
    "1hsirap",
    "1yrotcer",
    "1lepahc",
    "sungam",
    "pracylop",
    "sevileh",
)

SKILL_EXAMPLE_MARKERS = (
    "Solstice Cycle Works",
    "Bramble & Pine Paper",
    "Redwood Audio Lab",
    "solsticecycles.example",
    "bramblepine.example",
    "redwoodaudio.example",
    "Nadia Volkov",
    "Owen Takahashi",
    "Carmen Delgado",
    "SC-5019",
    "BP-8834",
    "BP-8830",
    "RA-22910",
    "1Z408BW20391827741",
    "648291037745",
    "9400111899220001122334",
    "9400111899227310448219",
    "2026-08-19",
    "2026-10-15",
)


def _load_generator() -> Any:
    spec = importlib.util.spec_from_file_location("shipping_tracking_gen", GENERATOR)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["shipping_tracking_gen"] = mod
    spec.loader.exec_module(mod)
    return mod


def _run_renderer_no_case_cli(raw_output: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory(prefix="p90-pure-render-") as tmp:
        in_file = Path(tmp) / "input.json"
        in_file.write_text(raw_output, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(RENDERER), "--input", str(in_file)],
            capture_output=True,
            text=True,
            timeout=15,
        )


class TestShippingTrackingExtract(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        self.dev_by_id = {c["id"]: c for c in self.dev}

    def test_security_scan_and_schema_validation(self) -> None:
        report = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(report.passed, f"Security findings: {report.findings}")
        self.assertEqual(report.findings, [])

        errors = validate_skill(SKILL_ID, ROOT)
        self.assertEqual(errors, [], f"Skill validation failed: {errors}")

    def test_renderer_purity_and_no_case_leakage(self) -> None:
        src = RENDERER.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(RENDERER))

        # args.case may only be checked/ignored; never opened or read
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                self.assertNotIn(node.id, {"case", "case_input", "input_text", "expected"})
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
                self.assertNotIn(node.slice.value, ("input", "expected"), "render.py must not index case['input'] or expected")
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotIn(node.value, {"input", "expected"})
            if isinstance(node, ast.Call):
                for arg in node.args:
                    if isinstance(arg, ast.Attribute):
                        self.assertNotEqual(arg.attr, "case", "render.py must never pass args.case to any call")
                for kw in node.keywords:
                    if isinstance(kw.value, ast.Attribute):
                        self.assertNotEqual(kw.value.attr, "case", "render.py must never pass args.case to any call")

        self.assertNotRegex(src, re.compile(r"FIX:\s*set\b|apply override", re.I))

        checker_src = CHECKER.read_text(encoding="utf-8")
        runtime_section = checker_src.split("def check_grade", 1)[0]
        runtime_tree = ast.parse(runtime_section, filename=str(CHECKER))
        for node in ast.walk(runtime_tree):
            if isinstance(node, ast.Name):
                self.assertNotEqual(node.id, "expected")
            if isinstance(node, ast.Constant) and node.value == "expected":
                self.fail("check_runtime must never reference 'expected'")
        self.assertNotRegex(runtime_section, re.compile(r"FIX:\s*set\b|apply override", re.I))

    def test_manifest_and_skill_md_constraints(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], SKILL_ID)
        self.assertEqual(manifest["domain"], "data-extract")
        self.assertLessEqual(manifest["max_params_b"], 3.0)
        self.assertIs(manifest["think"], False)
        self.assertGreater(len(manifest["bare_prompt"]), 40)
        self.assertIn("output_schema", manifest)
        self.assertIn("bare_output_schema", manifest)
        for key in ("output_schema", "bare_output_schema"):
            sch = manifest[key]
            self.assertEqual(sch["type"], "object")
            self.assertFalse(sch["additionalProperties"])
            self.assertIn("required", sch)
            self.assertIn("properties", sch)

        out_props = manifest["output_schema"]["properties"]
        self.assertEqual(
            set(out_props.keys()),
            {"merchant", "order_id", "carrier", "tracking_number", "eta_text", "date_order"},
        )
        self.assertEqual(out_props["date_order"]["enum"], ["MDY", "DMY"])
        self.assertEqual(
            set(manifest["output_schema"]["required"]),
            {"merchant", "order_id", "carrier", "tracking_number", "eta_text", "date_order"},
        )

        bare_props = manifest["bare_output_schema"]["properties"]
        self.assertEqual(
            set(bare_props.keys()),
            {"merchant", "order_id", "carrier", "tracking_number", "eta_date"},
        )
        self.assertEqual(
            set(manifest["bare_output_schema"]["required"]),
            {"merchant", "order_id", "carrier", "tracking_number", "eta_date"},
        )
        eta_schema = bare_props["eta_date"]
        for item in eta_schema.get("anyOf", []):
            self.assertNotIn("minLength", item)

        skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = skill_md.splitlines()
        self.assertLessEqual(len(lines), 95, f"SKILL.md too long: {len(lines)} lines")
        self.assertNotIn("```", skill_md)
        self.assertNotRegex(skill_md, re.compile(r"\b(?:never|don't|do not)\b", re.I))

    def test_no_forbidden_identifiers_anywhere(self) -> None:
        banned = [w[::-1] for w in REVERSED_BANNED_WORDS]
        files_to_check = [
            *sorted(p for p in SKILL_DIR.rglob("*") if p.is_file() and "__pycache__" not in p.parts),
            GENERATOR,
            Path(__file__),
        ]
        for path in files_to_check:
            text_low = path.read_text(encoding="utf-8").lower()
            for token in banned:
                self.assertNotIn(token, text_low, f"Forbidden identifier found in {path.name}")

        gen = _load_generator()
        for split in ("dev", "heldout"):
            for case in gen.generate_cases(split):
                blob = json.dumps(case, ensure_ascii=False).lower()
                for token in banned:
                    self.assertNotIn(token, blob, f"Forbidden identifier found in generated {case['id']}")

    def test_generator_determinism_and_strict_disjointness(self) -> None:
        gen = _load_generator()
        dev1 = gen.generate_cases("dev")
        dev2 = gen.generate_cases("dev")
        held1 = gen.generate_cases("heldout")
        held2 = gen.generate_cases("heldout")
        self.assertEqual(dev1, dev2)
        self.assertEqual(held1, held2)
        self.assertEqual(len(dev1), 12)
        self.assertEqual(len(held1), 12)
        self.assertEqual(dev1, self.dev)
        self.assertEqual(held1, self.heldout)

        # Tier coverage: 4 messy, 4 adversarial, 4 stress in each split
        for split, rows in (("dev", self.dev), ("heldout", self.heldout)):
            ids = [r["id"] for r in rows]
            self.assertEqual(sum(1 for cid in ids if cid.startswith(f"{split}-messy-")), 4)
            self.assertEqual(sum(1 for cid in ids if cid.startswith(f"{split}-adv-")), 4)
            self.assertEqual(sum(1 for cid in ids if cid.startswith(f"{split}-stress-")), 4)

        # Entity & input disjointness between dev, heldout, and SKILL.md examples
        dev_merchants = {c["expected"]["merchant"] for c in self.dev}
        held_merchants = {c["expected"]["merchant"] for c in self.heldout}
        self.assertEqual(dev_merchants & held_merchants, set())

        dev_orders = {c["expected"]["order_id"] for c in self.dev}
        held_orders = {c["expected"]["order_id"] for c in self.heldout}
        self.assertEqual(dev_orders & held_orders, set())

        dev_tracks = {c["expected"]["tracking_number"] for c in self.dev}
        held_tracks = {c["expected"]["tracking_number"] for c in self.heldout}
        self.assertEqual(dev_tracks & held_tracks, set())

        dev_dates = {c["expected"]["eta_date"] for c in self.dev if c["expected"]["eta_date"] is not None}
        held_dates = {c["expected"]["eta_date"] for c in self.heldout if c["expected"]["eta_date"] is not None}
        self.assertEqual(dev_dates & held_dates, set())

        dev_domains = {e.domain for e in gen.DEV_POOL}
        held_domains = {e.domain for e in gen.HELDOUT_POOL}
        self.assertEqual(dev_domains & held_domains, set())

        dev_customers = {e.customer for e in gen.DEV_POOL}
        held_customers = {e.customer for e in gen.HELDOUT_POOL}
        self.assertEqual(dev_customers & held_customers, set())

        for case in [*self.dev, *self.heldout]:
            blob = json.dumps(case, ensure_ascii=False)
            for marker in SKILL_EXAMPLE_MARKERS:
                self.assertNotIn(marker, blob, f"SKILL.md marker collided with {case['id']}")

    def test_all_golden_dev_and_heldout_cases_render_and_grade_without_case(self) -> None:
        for case in [*self.dev, *self.heldout]:
            exp = case["expected"]
            runtime_case = {"id": case["id"], "input": case["input"]}

            # 1. Semantic 6-key output_schema payload renders purely WITHOUT --case
            sem_payload = json.dumps(
                {
                    "merchant": exp["merchant"],
                    "order_id": exp["order_id"],
                    "carrier": exp["carrier"],
                    "tracking_number": exp["tracking_number"],
                    "eta_text": exp["eta_date"] or "",
                    "date_order": "MDY",
                },
                ensure_ascii=False,
            )
            ren = run_renderer(RENDERER, sem_payload)
            self.assertTrue(ren.passed, f"{case['id']} renderer failed: {ren.output}")
            self.assertEqual(json.loads(ren.output), exp, case["id"])

            # Direct CLI call with --input only (no --case) matches identically
            cli_proc = _run_renderer_no_case_cli(sem_payload)
            self.assertEqual(cli_proc.returncode, 0, f"{case['id']} CLI failed: {cli_proc.stdout} {cli_proc.stderr}")
            self.assertEqual(json.loads(cli_proc.stdout), exp, case["id"])

            # Passing an unrelated/poisoned --case does not alter output
            poisoned_case = {"id": "poison", "input": "Merchant: WRONG STORE | EUR London 01/02/1999"}
            ren_poison = run_renderer(RENDERER, sem_payload, poisoned_case)
            self.assertTrue(ren_poison.passed)
            self.assertEqual(ren_poison.output, ren.output)

            # 2. Rendered output passes runtime + grade
            rt = run_checker(CHECKER, "runtime", runtime_case, ren.output, include_input=True)
            self.assertTrue(rt.passed, f"{case['id']} runtime check failed: {rt.output}")

            gr = run_checker(CHECKER, "grade", case, ren.output)
            self.assertTrue(gr.passed, f"{case['id']} grade check failed: {gr.output}")

            # 3. 5-key payload (omitting date_order) also renders cleanly without --case
            sem5 = json.dumps(
                {
                    "merchant": exp["merchant"],
                    "order_id": exp["order_id"],
                    "carrier": exp["carrier"],
                    "tracking_number": exp["tracking_number"],
                    "eta_text": exp["eta_date"] or "",
                },
                ensure_ascii=False,
            )
            ren5 = run_renderer(RENDERER, sem5)
            self.assertTrue(ren5.passed, f"{case['id']} 5-key renderer failed: {ren5.output}")
            self.assertEqual(json.loads(ren5.output), exp, case["id"])

            # 4. Final expected JSON directly passes runtime + grade
            direct = json.dumps(exp, ensure_ascii=False)
            self.assertTrue(run_checker(CHECKER, "grade", case, direct).passed, case["id"])

    def test_renderer_uniform_normalization(self) -> None:
        case_m1 = self.dev_by_id["dev-messy-01"]
        messy_raw = json.dumps(
            {
                "merchant": 'From: "**NORTHBAY   HARDWARE**" <shipping@northbayhardware.example>',
                "order_id": "Order #nb-4018",
                "carrier": "United Parcel Service",
                "tracking_number": "1z 8w3 c5r at psc3 1ycz",
                "eta_text": "03/14/2026",
                "date_order": "MDY",
            }
        )
        ren = run_renderer(RENDERER, messy_raw)
        self.assertTrue(ren.passed, ren.output)
        self.assertEqual(json.loads(ren.output), case_m1["expected"])

        case_m2 = self.dev_by_id["dev-messy-02"]
        raw_m2 = json.dumps(
            {
                "merchant": "**copperline coffee roasters**",
                "order_id": "#CL-7723",
                "carrier": "Federal Express Home Delivery",
                "tracking_number": "7209\u20131621-4691",
                "eta_text": "Friday, Apr 17, 2026",
                "date_order": "MDY",
            }
        )
        ren_m2 = run_renderer(RENDERER, raw_m2)
        self.assertTrue(ren_m2.passed, ren_m2.output)
        self.assertEqual(json.loads(ren_m2.output), case_m2["expected"])

        case_adv2 = self.dev_by_id["dev-adv-02"]
        raw_adv2 = json.dumps(
            {
                "merchant": '"Zu\u0308rich Precision Goods"',
                "order_id": "zp-9184",
                "carrier": "DHL eCommerce",
                "tracking_number": "JJD 0464 8853 1428 2134 84",
                "eta_text": "29/02/2024",
                "date_order": "DMY",
            },
            ensure_ascii=False,
        )
        ren_adv2 = run_renderer(RENDERER, raw_adv2)
        self.assertTrue(ren_adv2.passed, ren_adv2.output)
        self.assertEqual(json.loads(ren_adv2.output), case_adv2["expected"])

        case_adv3 = self.dev_by_id["dev-adv-03"]
        raw_adv3 = json.dumps(
            {
                "merchant": "Kōhī Tea & Matcha",
                "order_id": "#KT-5517",
                "carrier": "United States Postal Service",
                "tracking_number": "ea111131387us",
                "eta_text": "Pending carrier scan (TBD)",
                "date_order": "MDY",
            },
            ensure_ascii=False,
        )
        ren_adv3 = run_renderer(RENDERER, raw_adv3)
        self.assertTrue(ren_adv3.passed, ren_adv3.output)
        self.assertEqual(json.loads(ren_adv3.output), case_adv3["expected"])

        case_adv4 = self.dev_by_id["dev-adv-04"]
        raw_adv4 = json.dumps(
            {
                "merchant": "'Sunburst Lighting Co.'",
                "order_id": "#0004819",
                "carrier": "UPS",
                "tracking_number": "1Z 4P4 MHK V4 X7GJ TW1A",
                "eta_text": "24 Oct 2026",
                "date_order": "MDY",
            }
        )
        ren_adv4 = run_renderer(RENDERER, raw_adv4)
        self.assertTrue(ren_adv4.passed, ren_adv4.output)
        self.assertEqual(json.loads(ren_adv4.output), case_adv4["expected"])

        case_s3 = self.dev_by_id["dev-stress-03"]
        raw_s3 = json.dumps(
            {
                "merchant": "Store -> **Quarry Stone & Tile**",
                "order_id": "Order ID -> qs-6051",
                "carrier": "Shipped via -> DHL eCommerce",
                "tracking_number": "Waybill #: 675 254 9178",
                "eta_text": "ETA -> 14.11.2026",
                "date_order": "DMY",
            }
        )
        ren_s3 = run_renderer(RENDERER, raw_s3)
        self.assertTrue(ren_s3.passed, ren_s3.output)
        self.assertEqual(json.loads(ren_s3.output), case_s3["expected"])

        case_s4 = self.dev_by_id["dev-stress-04"]
        raw_s4 = json.dumps(
            {
                "merchant": "SignalBox Electronics",
                "order_id": "SB-7392",
                "carrier": "FedEx",
                "tracking_number": "5318 1513 9799 990",
                "eta_text": "23.11.2026",
                "date_order": "MDY",
            }
        )
        ren_s4 = run_renderer(RENDERER, raw_s4)
        self.assertTrue(ren_s4.passed, ren_s4.output)
        self.assertEqual(json.loads(ren_s4.output), case_s4["expected"])

        case_m3 = self.dev_by_id["dev-messy-03"]
        raw_m3 = json.dumps(
            {
                "merchant": "GRANITE PEAK OUTFITTERS",
                "order_id": "#GP-3190",
                "carrier": "US Postal Service - Priority Mail",
                "tracking_number": "9400 6145 2602 1930 6953 28",
                "eta_text": "2026-05-22",
                "date_order": "MDY",
            }
        )
        ren_m3 = run_renderer(RENDERER, raw_m3)
        self.assertTrue(ren_m3.passed, ren_m3.output)
        self.assertEqual(json.loads(ren_m3.output), case_m3["expected"])

        case_s2 = self.dev_by_id["dev-stress-02"]
        raw_s2 = json.dumps(
            {
                "merchant": "FERNWOOD HOME & BATH",
                "order_id": "#FH-4729",
                "carrier": "U.S.P.S.",
                "tracking_number": "9405 6357 1936 8971 0717 19",
                "eta_text": "N/A - awaiting pickup",
                "date_order": "MDY",
            }
        )
        ren_s2 = run_renderer(RENDERER, raw_s2)
        self.assertTrue(ren_s2.passed, ren_s2.output)
        self.assertEqual(json.loads(ren_s2.output), case_s2["expected"])

        # Ambiguous slash date resolved purely via date_order in --input
        base_ambig = {
            "merchant": "Northbay Hardware",
            "order_id": "NB-4018",
            "carrier": "UPS",
            "tracking_number": "1Z8W3C5RATPSC31YCZ",
            "eta_text": "04/07/2026",
        }
        res_mdy = run_renderer(RENDERER, json.dumps({**base_ambig, "date_order": "MDY"}))
        res_dmy = run_renderer(RENDERER, json.dumps({**base_ambig, "date_order": "DMY"}))
        self.assertTrue(res_mdy.passed, res_mdy.output)
        self.assertTrue(res_dmy.passed, res_dmy.output)
        self.assertEqual(json.loads(res_mdy.output)["eta_date"], "2026-04-07")
        self.assertEqual(json.loads(res_dmy.output)["eta_date"], "2026-07-04")

    def test_renderer_rejects_bad_inputs(self) -> None:
        self.assertFalse(run_renderer(RENDERER, "not json").passed)
        self.assertFalse(run_renderer(RENDERER, "```json\n{}\n```").passed)

        bad_date = json.dumps(
            {
                "merchant": "Northbay Hardware",
                "order_id": "NB-4018",
                "carrier": "UPS",
                "tracking_number": "1Z8W3C5RATPSC31YCZ",
                "eta_text": "2025-02-29",
                "date_order": "MDY",
            }
        )
        res_date = run_renderer(RENDERER, bad_date)
        self.assertFalse(res_date.passed)
        self.assertIn("FIX:", res_date.output)

        mismatch_carrier = json.dumps(
            {
                "merchant": "Northbay Hardware",
                "order_id": "NB-4018",
                "carrier": "FedEx",
                "tracking_number": "1Z8W3C5RATPSC31YCZ",
                "eta_text": "03/14/2026",
                "date_order": "MDY",
            }
        )
        res_car = run_renderer(RENDERER, mismatch_carrier)
        self.assertFalse(res_car.passed)
        self.assertIn("UPS", res_car.output)
        self.assertNotIn("Set ", res_car.output)

        bad_date_order = json.dumps(
            {
                "merchant": "Northbay Hardware",
                "order_id": "NB-4018",
                "carrier": "UPS",
                "tracking_number": "1Z8W3C5RATPSC31YCZ",
                "eta_text": "03/14/2026",
                "date_order": "YMD",
            }
        )
        self.assertFalse(run_renderer(RENDERER, bad_date_order).passed)

        date_as_order = json.dumps(
            {
                "merchant": "Northbay Hardware",
                "order_id": "2026-03-14",
                "carrier": "UPS",
                "tracking_number": "1Z8W3C5RATPSC31YCZ",
                "eta_text": "03/14/2026",
                "date_order": "MDY",
            }
        )
        self.assertFalse(run_renderer(RENDERER, date_as_order).passed)

    def test_checker_day_first_cues_are_generic_not_city_names(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("shipping_check_locale", CHECKER)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        dates = mod._extract_candidate_dates

        # A bare city name is not a locale cue: ambiguous slash dates read month first.
        self.assertEqual(dates("Ships from Lyon. ETA: 03/04/2026"), {"2026-03-04"})
        # Generic cues flip ambiguous slash dates to day first.
        for cue in ("Total: EUR 40.00", "Total: £12.00", "incl. VAT", "Lyon, France", "Leeds, UK"):
            self.assertEqual(dates(f"{cue}\nETA: 03/04/2026"), {"2026-04-03"}, cue)
        # A DD.MM.YYYY dot date elsewhere in the message is a cue, as SKILL.md says.
        self.assertIn("2026-04-03", dates("Dispatched: 01.04.2026\nETA: 03/04/2026"))
        # A US state code that matches a country code is not a cue.
        self.assertEqual(dates("Dover, DE\nETA: 03/04/2026"), {"2026-03-04"})

    def test_checker_runtime_and_grade_negative_modes(self) -> None:
        case = self.dev_by_id["dev-messy-01"]
        rt_case = {"id": case["id"], "input": case["input"]}
        good = dict(case["expected"])

        # Markdown fences and extra keys rejected
        res_fence = run_checker(CHECKER, "runtime", rt_case, "```json\n" + json.dumps(good) + "\n```", include_input=True)
        self.assertFalse(res_fence.passed)
        self.assertIn("FIX:", res_fence.output)

        extra_key = {**good, "extra": 1}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(extra_key), include_input=True).passed)

        # Ungrounded merchant & carrier placeholder rejected
        bad_merch = {**good, "merchant": "Hallucinated Store"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_merch), include_input=True).passed)

        bad_placeholder = {**good, "merchant": "UPS"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_placeholder), include_input=True).passed)

        # Order ID with leading # or ungrounded rejected
        bad_oid_hash = {**good, "order_id": "#NB-4018"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_oid_hash), include_input=True).passed)

        bad_oid_ungrounded = {**good, "order_id": "NB-9999"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_oid_ungrounded), include_input=True).passed)

        # Tracking pattern mismatch and ungrounded tracking rejected
        bad_carrier_mismatch = {**good, "carrier": "FedEx"}
        res_cm = run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_carrier_mismatch), include_input=True)
        self.assertFalse(res_cm.passed)
        self.assertIn("UPS", res_cm.output)

        bad_trk_ungrounded = {**good, "tracking_number": "1Z999AA10123456784"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_trk_ungrounded), include_input=True).passed)

        # Ungrounded or non-ISO ETA rejected
        bad_eta_ungrounded = {**good, "eta_date": "2026-03-19"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_eta_ungrounded), include_input=True).passed)

        bad_eta_fmt = {**good, "eta_date": "03/14/2026"}
        self.assertFalse(run_checker(CHECKER, "runtime", rt_case, json.dumps(bad_eta_fmt), include_input=True).passed)

        # Grade catches semantic override / order-date mistakes even when runtime passes
        case_adv1 = self.dev_by_id["dev-adv-01"]
        picked_voided = {
            "merchant": "Ironwood Toolworks",
            "order_id": "IW-2805",
            "carrier": "USPS",
            "tracking_number": "9205583091389570702217",
            "eta_date": "2026-07-14",
        }
        self.assertTrue(
            run_checker(CHECKER, "runtime", {"id": case_adv1["id"], "input": case_adv1["input"]}, json.dumps(picked_voided), include_input=True).passed
        )
        res_grade_adv1 = run_checker(CHECKER, "grade", case_adv1, json.dumps(picked_voided))
        self.assertFalse(res_grade_adv1.passed)
        self.assertIn("FAIL:", res_grade_adv1.output)

        case_adv3 = self.dev_by_id["dev-adv-03"]
        picked_order_date = {**case_adv3["expected"], "eta_date": "2026-09-10"}
        self.assertTrue(
            run_checker(CHECKER, "runtime", {"id": case_adv3["id"], "input": case_adv3["input"]}, json.dumps(picked_order_date), include_input=True).passed
        )
        res_grade_adv3 = run_checker(CHECKER, "grade", case_adv3, json.dumps(picked_order_date))
        self.assertFalse(res_grade_adv3.passed)
        self.assertIn("FAIL: eta_date", res_grade_adv3.output)


if __name__ == "__main__":
    unittest.main()
