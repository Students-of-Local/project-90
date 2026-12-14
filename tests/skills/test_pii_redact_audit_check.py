import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "pii-redact-audit" / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(f"pii_redact_audit_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
RENDER = _load("render")

VISA = "4242 4242 4242 4242"
MASTERCARD = "5555 5555 5555 4444"
AMEX = "3782 822463 10005"
DECOY = "1234 5678 9012 3456"
CC1 = "[PII_CC_1]"
CC2 = "[PII_CC_2]"


def render(lines, mode="redact", preserve=False):
    return RENDER.render(list(lines), mode, preserve)


def envelope(payload):
    return json.dumps(payload, ensure_ascii=False)


def card(**overrides):
    payload = {"source_lines": ["placeholder line"], "mode": "redact", "preserve_domains": False}
    payload.update(overrides)
    return payload


class LuhnTests(unittest.TestCase):
    def test_known_cards_pass(self):
        for value in (VISA, MASTERCARD, AMEX, "4000 0000 0000 0002", "6011 1111 1111 1117"):
            digits = "".join(ch for ch in value if ch.isdigit())
            self.assertTrue(RENDER.luhn_valid(digits), value)

    def test_order_ids_fail(self):
        for value in (DECOY, "9876-5432-1098-7654", "4000-0000-0000-0003", "2222 3333 4444 5555"):
            digits = "".join(ch for ch in value if ch.isdigit())
            self.assertFalse(RENDER.luhn_valid(digits), value)

    def test_rejects_degenerate_runs(self):
        self.assertFalse(RENDER.luhn_valid("0000000000000000"))
        self.assertFalse(RENDER.luhn_valid("0000"))
        self.assertFalse(RENDER.luhn_valid("42424242424242424"))


class RenderTests(unittest.TestCase):
    def test_card_is_tokenized(self):
        out = render([f"Card {VISA} charged"])
        self.assertEqual(out["redacted_text"], f"Card {CC1} charged")
        self.assertEqual(out["counts"]["cc"], 1)
        self.assertEqual(out["total_findings"], 1)
        self.assertEqual(
            out["findings"], [{"type": "cc", "token": CC1, "line": 1, "luhn_valid": True}]
        )

    def test_non_luhn_decoy_stays(self):
        out = render([f"Order {DECOY} shipped"])
        self.assertEqual(out["redacted_text"], f"Order {DECOY} shipped")
        self.assertEqual(out["total_findings"], 0)
        self.assertEqual(out["findings"], [])

    def test_repeated_value_keeps_one_token(self):
        out = render([f"Card {VISA} first", "Card 4242424242424242 second"])
        self.assertEqual(out["redacted_text"], f"Card {CC1} first\nCard {CC1} second")
        self.assertEqual(out["counts"]["cc"], 1)
        self.assertEqual(out["findings"][0]["line"], 1)

    def test_preserve_domains(self):
        out = render(["Mail ana@Example.ORG now"], preserve=True)
        self.assertEqual(out["redacted_text"], "Mail [PII_EMAIL_1]@Example.ORG now")
        out = render(["Mail ana@Example.ORG now"])
        self.assertEqual(out["redacted_text"], "Mail [PII_EMAIL_1] now")

    def test_email_dedupe_ignores_case(self):
        out = render(["ana@example.org", "ANA@Example.ORG"], preserve=True)
        self.assertEqual(out["counts"]["email"], 1)
        self.assertEqual(
            out["redacted_text"], "[PII_EMAIL_1]@example.org\n[PII_EMAIL_1]@example.org"
        )

    def test_audit_only_leaves_text(self):
        lines = [f"ssn 123-45-6789 card {VISA}"]
        out = render(lines, mode="audit_only")
        self.assertEqual(out["redacted_text"], lines[0])
        self.assertEqual(out["total_findings"], 2)
        self.assertEqual([f["type"] for f in out["findings"]], ["cc", "ssn"])

    def test_invalid_ssn_prefixes_stay(self):
        out = render(["000-12-3456 666-11-2222 912-33-4444 123-45-6789"])
        self.assertEqual(out["redacted_text"], "000-12-3456 666-11-2222 912-33-4444 [PII_SSN_1]")
        self.assertEqual(out["counts"]["ssn"], 1)

    def test_ipv4_only(self):
        out = render(["host 10.0.0.1 bad 999.1.2.3 version v1.2.3"])
        self.assertEqual(out["redacted_text"], "host [PII_IP_1] bad 999.1.2.3 version v1.2.3")

    def test_ein_needs_label(self):
        out = render(["EIN 12-3456789", "batch 98-7654321"])
        self.assertEqual(out["redacted_text"], "EIN [PII_EIN_1]\nbatch 98-7654321")
        self.assertEqual(out["counts"]["ein"], 1)

    def test_phone_formats(self):
        out = render(["(415) 555-0132", "415-555-0147", "415.555.0119", "+44 20 7946 0958"])
        self.assertEqual(out["counts"]["phone"], 4)
        self.assertNotIn("555", out["redacted_text"])

    def test_findings_sorted_by_type_then_number(self):
        out = render(["EIN 12-3456789", "ana@example.org", f"card {VISA}", "10.0.0.1"])
        self.assertEqual([f["type"] for f in out["findings"]], ["cc", "email", "ip", "ein"])
        self.assertEqual(out["counts"], {"cc": 1, "ssn": 0, "email": 1, "phone": 0, "ip": 1, "ein": 1})

    def test_token_numbers_are_per_type(self):
        out = render([f"{VISA} and {MASTERCARD}", "ana@example.org and bo@example.org"])
        self.assertEqual(
            [f["token"] for f in out["findings"]],
            [CC1, CC2, "[PII_EMAIL_1]", "[PII_EMAIL_2]"],
        )


class LoadCardTests(unittest.TestCase):
    def test_accepts_full_card(self):
        fresh = card(source_lines=["a"], mode="audit_only", preserve_domains=True)
        lines, mode, preserve = RENDER.load_card(envelope(fresh))
        self.assertEqual((lines, mode, preserve), (["a"], "audit_only", True))

    def test_mode_defaults_to_redact(self):
        _, mode, preserve = RENDER.load_card(json.dumps({"source_lines": ["a"]}))
        self.assertEqual((mode, preserve), ("redact", False))

    def test_rejections(self):
        for raw in (
            "",
            "   ",
            "```json\n{}\n```",
            "<<<P90_MALFORMED>>>",
            "{}",
            "[]",
            json.dumps({"source_lines": []}),
            json.dumps({"source_lines": "one line"}),
            json.dumps({"source_lines": [1]}),
            json.dumps({"source_lines": ["a"], "mode": "dry_run"}),
            json.dumps({"source_lines": ["a"], "preserve_domains": "yes"}),
            json.dumps({"source_lines": ["a"], "extra": True}),
        ):
            with self.assertRaises(ValueError, msg=raw):
                RENDER.load_card(raw)

    def test_fix_lines_are_rule_only(self):
        with self.assertRaises(ValueError) as raised:
            RENDER.load_card("{}")
        self.assertTrue(str(raised.exception).startswith("FIX:"))


class RuntimeTests(unittest.TestCase):
    def test_accepts_rendered_envelope(self):
        self.assertEqual(CHECK.check_runtime("", envelope(render([f"card {VISA}"]))), [])

    def test_accepts_clean_zero_envelope(self):
        self.assertEqual(CHECK.check_runtime("", envelope(render(["nothing private here"]))), [])

    def test_accepts_audit_envelope(self):
        payload = render(["mail ana@example.org"], mode="audit_only")
        self.assertEqual(CHECK.check_runtime("", envelope(payload)), [])

    def test_rejects_bad_envelopes(self):
        for raw in ("", "   ", "```json\n{}\n```", "not json", "[]", "{}"):
            self.assertTrue(CHECK.check_runtime("", raw), raw)

    def test_rejects_wrong_shapes(self):
        good = render([f"card {VISA}"])
        for mutate in (
            lambda p: p.pop("findings"),
            lambda p: p.__setitem__("extra", 1),
            lambda p: p.__setitem__("redacted_text", 5),
            lambda p: p.__setitem__("counts", []),
            lambda p: p["counts"].__setitem__("phone", "0"),
            lambda p: p["counts"].__setitem__("other", 0),
            lambda p: p["counts"].__setitem__("cc", 2),
            lambda p: p.__setitem__("total_findings", 2),
            lambda p: p["findings"][0].__setitem__("type", "ssn"),
            lambda p: p["findings"][0].__setitem__("luhn_valid", None),
            lambda p: p["findings"][0].__setitem__("line", 0),
            lambda p: p["findings"][0].__setitem__("token", CC2),
            lambda p: p["findings"][0].__setitem__("extra", 1),
            lambda p: p.__setitem__("redacted_text", f"card {CC1} and {VISA}"),
            lambda p: p.__setitem__("redacted_text", "card"),
        ):
            payload = json.loads(envelope(good))
            mutate(payload)
            self.assertTrue(CHECK.check_runtime("", envelope(payload)), payload)

    def test_rejects_misordered_findings(self):
        payload = json.loads(envelope(render(["ana@example.org", f"card {VISA}"])))
        payload["findings"].reverse()
        self.assertTrue(CHECK.check_runtime("", envelope(payload)))

    def test_rejects_duplicate_token_row(self):
        payload = json.loads(envelope(render([f"card {VISA}"])))
        payload["counts"]["cc"] = 2
        payload["total_findings"] = 2
        payload["findings"].append(dict(payload["findings"][0]))
        self.assertTrue(CHECK.check_runtime("", envelope(payload)))

    def test_luhn_valid_is_null_for_non_cards(self):
        payload = json.loads(envelope(render(["ana@example.org"])))
        payload["findings"][0]["luhn_valid"] = True
        self.assertTrue(CHECK.check_runtime("", envelope(payload)))


class GradeTests(unittest.TestCase):
    def case(self):
        payload = render([f"card {VISA} for ana@example.org", "host 10.0.0.1"])
        return {"input": "", "expected": payload}

    def test_exact_output_passes(self):
        case = self.case()
        self.assertEqual(CHECK.check_grade(case, envelope(case["expected"])), [])

    def test_expected_as_json_string_passes(self):
        case = self.case()
        case["expected"] = envelope(case["expected"])
        self.assertEqual(CHECK.check_grade(case, envelope(json.loads(case["expected"]))), [])

    def test_wrong_text_fails(self):
        case = self.case()
        payload = json.loads(envelope(case["expected"]))
        payload["redacted_text"] = payload["redacted_text"].replace(CC1, "[PII_CC_9]")
        self.assertTrue(CHECK.check_grade(case, envelope(payload)))

    def test_wrong_count_fails(self):
        case = self.case()
        payload = json.loads(envelope(case["expected"]))
        payload["counts"]["ip"] = 2
        self.assertTrue(CHECK.check_grade(case, envelope(payload)))

    def test_wrong_line_fails(self):
        case = self.case()
        payload = json.loads(envelope(case["expected"]))
        payload["findings"][-1]["line"] = 9
        self.assertTrue(CHECK.check_grade(case, envelope(payload)))


class DetectorParityTests(unittest.TestCase):
    def test_checker_and_renderer_agree_on_raw_pii(self):
        lines = [
            f"card {VISA} decoy {DECOY}",
            "ana@example.org 123-45-6789 10.0.0.1",
            "(415) 555-0132 +44 20 7946 0958",
            "EIN 12-3456789 v1.2.3 999.1.2.3",
        ]
        payload = render(lines, mode="audit_only")
        self.assertEqual(len(CHECK.raw_pii("\n".join(lines))), payload["total_findings"])

    def test_preserved_token_is_not_raw_pii(self):
        payload = render(["ana@example.org"], preserve=True)
        self.assertEqual(CHECK.raw_pii(payload["redacted_text"]), [])


if __name__ == "__main__":
    unittest.main()
