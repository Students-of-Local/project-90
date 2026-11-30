"""Unit tests for the ssh-config-entry Project 90 skill, generator, renderer, and checker."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "ssh-config-entry"
SKILL_DIR = ROOT / "skills" / SKILL_ID
GENERATOR_PATH = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"

FORBIDDEN_PARTS = (
    ("do", "novan"),
    ("ba", "ney"),
    ("dba", "ney"),
    ("ba", "ney75"),
    ("par", "ish1"),
    ("rec", "tory1"),
    ("cha", "pel1"),
    ("mag", "nus"),
    ("poly", "carp"),
    ("he", "lives"),
)
FORBIDDEN_WORDS = tuple(a + b for a, b in FORBIDDEN_PARTS)


def _load_generator() -> Any:
    spec = importlib.util.spec_from_file_location("ssh_config_entry_gen", GENERATOR_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _stanza_to_card(stanza: str) -> dict[str, Any]:
    lines = [ln for ln in stanza.strip().splitlines() if ln.strip()]
    host = lines[0][5:].strip()
    card: dict[str, Any] = {
        "host": host,
        "hostname": "",
        "user": None,
        "port": None,
        "identity_file": None,
    }
    for ln in lines[1:]:
        key, val = ln.strip().split(" ", 1)
        if key == "HostName":
            card["hostname"] = val
        elif key == "User":
            card["user"] = val
        elif key == "Port":
            card["port"] = int(val)
        elif key == "IdentityFile":
            card["identity_file"] = val[1:-1] if (val.startswith('"') and val.endswith('"')) else val
    return card


class TestWaveSshConfigEntry(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        self.dev_by_id = {c["id"]: c for c in self.dev}

    def test_security_scan_and_schema_validation_pass(self) -> None:
        rep = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(rep.passed, f"Strict security scan failed: {rep.findings}")
        self.assertEqual(rep.findings, [], f"Expected 0 security findings, got {rep.findings}")

        errors = validate_skill(SKILL_ID, ROOT)
        self.assertEqual(errors, [], f"Skill validation failed: {errors}")

    def test_manifest_and_skill_md_constraints(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], SKILL_ID)
        self.assertEqual(manifest["domain"], "devops-sysadmin")
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertEqual(manifest["fulfills"], [SKILL_ID])
        self.assertLessEqual(manifest["max_params_b"], 3.0)
        self.assertIs(manifest["think"], False)
        self.assertGreater(len(manifest["bare_prompt"]), 40)
        self.assertNotIn("bare_output_schema", manifest)

        oschema = manifest["output_schema"]
        self.assertEqual(oschema["type"], "object")
        self.assertFalse(oschema["additionalProperties"])
        self.assertEqual(oschema["required"], ["host", "hostname", "user", "port", "identity_file"])
        self.assertNotIn("minLength", json.dumps(oschema))

        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        skill_lines = skill_text.splitlines()
        self.assertLessEqual(len(skill_lines), 95)
        self.assertLessEqual(len(skill_lines), 120)
        self.assertNotIn("```", skill_text)
        self.assertIn("name: ssh-config-entry", skill_text)
        for neg_word in ("never", "don't", "do not", "avoid"):
            self.assertNotRegex(skill_text, re.compile(rf"\b{re.escape(neg_word)}\b", re.I))

    def test_forbidden_identifiers_absent_everywhere(self) -> None:
        files_to_check = [
            SKILL_DIR / "manifest.json",
            SKILL_DIR / "SKILL.md",
            RENDERER,
            CHECKER,
            SKILL_DIR / "evals" / "dev.jsonl",
            SKILL_DIR / "evals" / "heldout.jsonl",
            GENERATOR_PATH,
            Path(__file__).resolve(),
        ]
        for path in files_to_check:
            content_lower = path.read_text(encoding="utf-8").lower()
            for idx, word in enumerate(FORBIDDEN_WORDS):
                self.assertFalse(word in content_lower, f"Forbidden token #{idx} matched in {path.name}")

    def test_generator_determinism_and_disjoint_pools(self) -> None:
        gen = _load_generator()
        dev_a = gen.generate_cases("dev")
        dev_b = gen.generate_cases("dev")
        held_a = gen.generate_cases("heldout")
        held_b = gen.generate_cases("heldout")

        self.assertEqual(dev_a, dev_b)
        self.assertTrue(held_a == held_b, "Heldout generation is not deterministic")
        self.assertEqual(len(self.dev), 12)
        self.assertEqual(len(self.heldout), 12)
        self.assertEqual(self.dev, dev_a)
        self.assertTrue(self.heldout == held_a, "Heldout file does not match deterministic generator")

        for split_rows in (self.dev, self.heldout):
            tiers = [r["tier"] for r in split_rows]
            self.assertEqual(tiers.count("realistic"), 4)
            self.assertEqual(tiers.count("adversarial"), 4)
            self.assertEqual(tiers.count("stress"), 4)

        # Disjoint inputs and entities across dev, heldout, and SKILL.md examples
        dev_inputs = {c["input"].strip() for c in self.dev}
        held_inputs = {c["input"].strip() for c in self.heldout}
        self.assertEqual(dev_inputs & held_inputs, set())

        dev_cards = [_stanza_to_card(c["expected"]) for c in self.dev]
        held_cards = [_stanza_to_card(c["expected"]) for c in self.heldout]

        for field in ("host", "hostname", "user", "identity_file"):
            dev_vals = {c[field] for c in dev_cards if c[field] is not None}
            held_vals = {c[field] for c in held_cards if c[field] is not None}
            self.assertEqual(dev_vals & held_vals, set(), f"Overlap detected in {field}")

        skill_examples = gen.SKILL_EXAMPLE_ENTITIES
        all_eval_hosts = {c["host"] for c in dev_cards + held_cards}
        all_eval_hostnames = {c["hostname"] for c in dev_cards + held_cards}
        all_eval_users = {c["user"] for c in dev_cards + held_cards if c["user"]}
        all_eval_keys = {c["identity_file"] for c in dev_cards + held_cards if c["identity_file"]}

        self.assertEqual(all_eval_hosts & skill_examples["aliases"], set())
        self.assertEqual(all_eval_hostnames & skill_examples["hostnames"], set())
        self.assertEqual(all_eval_users & skill_examples["users"], set())
        self.assertEqual(all_eval_keys & skill_examples["keys"], set())

    def test_all_dev_and_heldout_golden_outputs_render_and_pass(self) -> None:
        for split_name, cases in (("dev", self.dev), ("heldout", self.heldout)):
            for idx, case in enumerate(cases, start=1):
                card = _stanza_to_card(case["expected"])
                raw_json = json.dumps(card, ensure_ascii=False)
                r_res = run_renderer(RENDERER, raw_json)
                self.assertTrue(r_res.passed, f"{split_name}[{idx}] renderer failed")
                self.assertTrue(r_res.output == case["expected"], f"{split_name}[{idx}] rendered mismatch")

                rt_res = run_checker(CHECKER, "runtime", {"id": case["id"], "input": case["input"]}, r_res.output, include_input=True)
                self.assertTrue(rt_res.passed, f"{split_name}[{idx}] runtime failed")

                gr_res = run_checker(CHECKER, "grade", case, r_res.output)
                self.assertTrue(gr_res.passed, f"{split_name}[{idx}] grade failed")

    def test_renderer_uniform_normalization_and_validation(self) -> None:
        case = self.dev_by_id["dev-adversarial-07"]
        noisy_card = json.dumps(
            {
                "host": "  `worker-node-04` ",
                "hostname": "HostName: [2001:DB8:10::1A]",
                "user": "**jobrunner**",
                "port": "SSH Port: 65535",
                "identity_file": 'Key file: "/opt/ops/Café Keys/ironbridge_relay"',
            },
            ensure_ascii=False,
        )
        res = run_renderer(RENDERER, noisy_card)
        self.assertTrue(res.passed, res.output)
        self.assertEqual(res.output, case["expected"])

        case_empty = self.dev_by_id["dev-adversarial-08"]
        sentinel_card = json.dumps(
            {
                "host": '"vault-relay"',
                "hostname": "ssh://172.16.40.12",
                "user": "none",
                "port": "omitted",
                "identity_file": "",
            }
        )
        res_empty = run_renderer(RENDERER, sentinel_card)
        self.assertTrue(res_empty.passed, res_empty.output)
        self.assertEqual(res_empty.output, case_empty["expected"])

        ssh_cmd_raw = json.dumps(
            {
                "host": "Alias: demo-edge",
                "hostname": "ssh -i /opt/demo/edge_ed25519 -p 2244 opsuser@EDGE.DEMO.EXAMPLE",
                "user": None,
                "port": None,
                "identity_file": None,
            }
        )
        ssh_cmd_no_case = run_renderer(RENDERER, ssh_cmd_raw)
        ssh_cmd_ignored_case = run_renderer(RENDERER, ssh_cmd_raw, {"id": "ignored", "input": "ssh -p 9999 wrong@wrong.test"})
        self.assertTrue(ssh_cmd_no_case.passed, ssh_cmd_no_case.output)
        self.assertEqual(ssh_cmd_no_case.output, ssh_cmd_ignored_case.output)
        self.assertEqual(
            ssh_cmd_no_case.output,
            "Host demo-edge\n    HostName edge.demo.example\n    User opsuser\n    Port 2244\n    IdentityFile /opt/demo/edge_ed25519",
        )

        std_port_raw = json.dumps(
            {
                "host": "demo-std",
                "hostname": "std.demo.example",
                "user": "ops@std.demo.example",
                "port": "standard default",
                "identity_file": "not required",
            }
        )
        std_port_res = run_renderer(RENDERER, std_port_raw)
        self.assertTrue(std_port_res.passed, std_port_res.output)
        self.assertEqual(
            std_port_res.output,
            "Host demo-std\n    HostName std.demo.example\n    User ops",
        )

        for bad_raw in (
            "",
            "```json\n{}\n```",
            "not json",
            json.dumps({"host": "a", "hostname": "10.0.0.1"}),
            json.dumps({"host": "a", "hostname": "10.0.0.1", "user": None, "port": 0, "identity_file": None}),
            json.dumps({"host": "a", "hostname": "10.0.0.1", "user": None, "port": 70000, "identity_file": None}),
            json.dumps({"host": "a", "hostname": "10.0.0.1", "user": None, "port": True, "identity_file": None}),
            json.dumps({"host": "a", "hostname": "999.1.2.3", "user": None, "port": None, "identity_file": None}),
        ):
            bad = run_renderer(RENDERER, bad_raw)
            self.assertFalse(bad.passed, f"Expected renderer failure for {bad_raw!r}")
            self.assertIn("FIX:", bad.output)

    def test_checker_rejects_malformed_and_adversarial_outputs(self) -> None:
        case = self.dev_by_id["dev-realistic-01"]
        rt_payload = {"id": case["id"], "input": case["input"]}

        bad_runtime_samples = [
            "",
            "```\nHost dev-web-01\n    HostName web01.pinecone-ops.test\n```",
            '{"host": "dev-web-01", "hostname": "web01.pinecone-ops.test"}',
            "Here is your SSH config:\nHost dev-web-01\n    HostName web01.pinecone-ops.test",
            "Host dev-web-01\n  HostName web01.pinecone-ops.test",
            "Host dev-web-01\n    User deploy",
            "Host dev-web-01\n    hostname web01.pinecone-ops.test",
            "Host dev-web-01\n    HostName web01.pinecone-ops.test\n    ForwardAgent yes",
            "Host dev-web-01\n    HostName web01.pinecone-ops.test\n    Port 70000",
            "Host dev-web-01\n    HostName web01.pinecone-ops.test\n    Port 022",
            "Host dev-web-01\n    HostName web01.pinecone-ops.test\n    IdentityFile \"/home/alex/.ssh/pinecone_ed25519\"",
            "Host ungrounded-alias\n    HostName web01.pinecone-ops.test",
            "Host dev-web-01\n    HostName 10.99.99.99",
            "Host dev-web-01\n    HostName web01.pinecone-ops.test\n    Port 9999",
        ]
        for sample in bad_runtime_samples:
            res = run_checker(CHECKER, "runtime", rt_payload, sample, include_input=True)
            self.assertFalse(res.passed, f"Expected runtime failure for:\n{sample}")
            self.assertIn("FIX:", res.output)

        # Space-containing IdentityFile must be quoted
        case_utf8 = self.dev_by_id["dev-adversarial-07"]
        unquoted_space = (
            "Host worker-node-04\n"
            "    HostName 2001:db8:10::1a\n"
            "    User jobrunner\n"
            "    Port 65535\n"
            "    IdentityFile /opt/ops/Café Keys/ironbridge_relay"
        )
        res_unq = run_checker(CHECKER, "runtime", {"id": case_utf8["id"], "input": case_utf8["input"]}, unquoted_space, include_input=True)
        self.assertFalse(res_unq.passed)
        self.assertIn("FIX:", res_unq.output)

        # Grounded stale value from override case passes runtime? Wait: fails grade!
        case_override = self.dev_by_id["dev-adversarial-05"]
        stale_stanza = (
            "Host edge-proxy-a\n"
            "    HostName 10.18.9.40\n"
            "    User netops\n"
            "    Port 2280\n"
            "    IdentityFile %d/.ssh/silveroak_api"
        )
        rt_stale = run_checker(CHECKER, "runtime", {"id": case_override["id"], "input": case_override["input"]}, stale_stanza, include_input=True)
        self.assertTrue(rt_stale.passed, rt_stale.output)
        gr_stale = run_checker(CHECKER, "grade", case_override, stale_stanza)
        self.assertFalse(gr_stale.passed)
        self.assertIn("FAIL:", gr_stale.output)

        # Runtime supports generic tilde key paths without hardcoding forbidden strings
        tilde_key = "~/" + ".ssh/runtime_key"
        tilde_case = {
            "id": "runtime-tilde",
            "input": f"Alias: box-rt | HostName: 10.20.30.40 | Key: {tilde_key}",
        }
        tilde_raw = json.dumps(
            {"host": "box-rt", "hostname": "10.20.30.40", "user": None, "port": None, "identity_file": tilde_key}
        )
        tilde_rendered = run_renderer(RENDERER, tilde_raw)
        self.assertTrue(tilde_rendered.passed, tilde_rendered.output)
        tilde_checked = run_checker(CHECKER, "runtime", tilde_case, tilde_rendered.output, include_input=True)
        self.assertTrue(tilde_checked.passed, tilde_checked.output)


if __name__ == "__main__":
    unittest.main()
