from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "std-cff-citation-file-validate"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("s39_render_test", SKILL / "scripts" / "render.py")
CHECK = _load("s39_check_test", SKILL / "scripts" / "check.py")


class TestCffCitationFile(unittest.TestCase):
    def _rt(self, tid: str, payload: dict) -> dict:
        req = json.dumps({"task_id": tid, "input": payload}, ensure_ascii=False)
        out = RENDER.render(req)
        parsed = json.loads(out)
        case = {"id": "unit", "input": json.dumps(payload, ensure_ascii=False), "expected": parsed}
        self.assertTrue(CHECK.check_output("runtime", case, out)[0])
        self.assertTrue(CHECK.check_output("grade", case, out)[0])
        return parsed

    def test_all_eval_rows_roundtrip(self) -> None:
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        tasks = set(manifest["fulfills"])
        self.assertEqual(len(tasks), 4)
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

    def test_orcid_checksum_and_bib_behaviors(self) -> None:
        self.assertTrue(RENDER._valid_orcid_digits("0000-0002-1825-0097"))
        self.assertTrue(RENDER._valid_orcid_digits("0000-0001-5109-3700"))
        self.assertFalse(RENDER._valid_orcid_digits("0000-0002-1825-0098"))

    def test_cff_repeated_keys_and_special_characters(self):
        text = "cff-version: 1.2.0\nmessage: Please cite\ntitle: 'A & B' # note\nauthors:\n  - family-names: Lin\n    given-names: Bea\n"
        def run(yaml):
            return self._rt(RENDER.KEY_TO_TASK["cff_lint"], {"cff_lint": {"yaml_text": yaml}})
        self.assertIn(r"A \& B", run(text)["bibtex"])
        self.assertEqual(run(text)["csl_json"]["title"], "A & B")
        for bad in ("    given-names: Bob", "version: *anchor", 'title: Other', 'version: "oops'):
            self.assertEqual(run(text + bad)["status"], "invalid")

    def test_endnote_text_order_and_escaping(self):
        body = '<record><ref-type name="Journal Article">17</ref-type><author>Fox, Ed</author><title>A <style>blue</style> &amp; red</title><year>2023</year><secondary-title>Journal</secondary-title><pages>1--2</pages></record>'
        def convert(xml):
            return self._rt(RENDER.KEY_TO_TASK["endnote_bib"], {"endnote_bib": {"xml_text": "<records>" + xml + "</records>"}})
        bib = convert(body * 2)["bibtex"]
        for part in ("fox2023_2,", r"title = {A blue \& red}", "pages = {1--2}"):
            self.assertIn(part, bib)
        for bad in (body.replace("Fox,", ","), body.replace("2023", "0000"), body.replace("</year>", "</year><year>2024</year>")):
            self.assertEqual(convert(bad)["status"], "invalid")

    def test_dc_namespaces_and_dates(self):
        doc = '<metadata xmlns:d="http://purl.org/dc/elements/1.1/" xml:lang="en"><d:title>T</d:title><d:date>2024-02-29</d:date><d:identifier>https://a.example/a%20b</d:identifier></metadata>'
        def lint(xml):
            return self._rt(RENDER.KEY_TO_TASK["dc_xml"], {"dc_xml": {"xml_text": xml}})
        self.assertTrue(lint(doc)["compliant"])
        self.assertEqual(lint(doc)["languages"], ["en"])
        for bad in (doc.replace("2024", "2025"), doc.replace("purl", "bad"), doc.replace("%20", "%GG"), doc.replace(">T<", ">&#xD800;<")):
            self.assertFalse(lint(bad).get("compliant", False))

    def test_datacite_creator_identifiers(self):
        doc = ('<resource xmlns="http://datacite.org/schema/kernel-4"><identifier identifierType="DOI">10.1234/a</identifier>'
               '<creators><creator><creatorName>Smith</creatorName><nameIdentifier nameIdentifierScheme="ROR">https://ror.org/02mhbdp94</nameIdentifier>'
               '</creator></creators><titles><title>Data</title></titles><publisher>Org</publisher><publicationYear>2025</publicationYear>'
               '<resourceType resourceTypeGeneral="Dataset">Data</resourceType></resource>')
        def lint(xml):
            return self._rt(RENDER.KEY_TO_TASK["datacite_xml"], {"datacite_xml": {"xml_text": xml}})
        self.assertTrue(lint(doc)["compliant"])
        for bad in (doc.replace("94", "95"), doc.replace("kernel-4", "bad"), doc.replace("</publisher>", "</publisher><publisher>Y</publisher>"), doc.replace("2025", "0000")):
            self.assertFalse(lint(bad).get("compliant", False))

    def test_runtime_checks_actual_fields(self):
        data = {"dc_xml": {"xml_text": "<metadata><dc:title>Title</dc:title></metadata>"}}
        obj = self._rt(RENDER.KEY_TO_TASK["dc_xml"], data)
        for bad in (dict(obj, compliant=1), dict(obj, element_counts={"dc:title": True}), dict(obj, languages=["es"])):
            for mode in ("runtime", "grade"):
                self.assertFalse(CHECK.check_output(mode, {"input": json.dumps(data), "expected": obj}, json.dumps(bad))[0])

    def test_mutations_and_malformed_rejected(self) -> None:
        rows = [
            json.loads(line)
            for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows:
            exp = row["expected"]
            mut = dict(exp)
            mut["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertFalse(CHECK.check_output("runtime", row, json.dumps(mut))[0])
            self.assertFalse(CHECK.check_output("grade", row, json.dumps(mut))[0])

        for bad in (
            "nope",
            json.dumps({"task_id": "bad", "input": {}}),
            '{"task_id":"std-cff-citation-file-validate","input":{"x":1e309}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad)


if __name__ == "__main__":
    unittest.main()
