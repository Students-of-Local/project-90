"""Unit tests for the companion .xlsx exporter (scripts/p90_export_xlsx.py).

The exported package is unzipped and its OpenXML parsed directly, so the test proves the
file really holds live `<f>` formula tags, cached `<v>` values, a styled header row, shared
strings, and the two number formats.
"""

import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
EXPORTER_PATH = ROOT / "scripts" / "p90_export_xlsx.py"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

WORKBOOK = {
    "sheet_name": "Q3 Sales vs Plan",
    "columns": ["Month", "Budget", "Actual", "Variance", "Variance %"],
    "rows": [
        {
            "row": 2,
            "cells": [
                {"ref": "A2", "value": "Jan"},
                {"ref": "B2", "value": 12000.0},
                {"ref": "C2", "value": 13500.0},
                {"ref": "D2", "formula": "=C2-B2", "value": 1500.0},
                {"ref": "E2", "formula": "=(C2-B2)/B2", "value": 0.125},
            ],
        },
        {
            "row": 3,
            "cells": [
                {"ref": "A3", "value": "Feb"},
                {"ref": "B3", "value": 15000.0},
                {"ref": "C3", "value": 14200.0},
                {"ref": "D3", "formula": "=C3-B3", "value": -800.0},
                {"ref": "E3", "formula": "=(C3-B3)/B3", "value": -0.0533333333},
            ],
        },
    ],
    "summary_rows": [
        {
            "row": 4,
            "label": "Total",
            "cells": [
                {"ref": "A4", "value": "Total"},
                {"ref": "B4", "formula": "=SUM(B2:B3)", "value": 27000.0},
                {"ref": "C4", "formula": "=SUM(C2:C3)", "value": 27700.0},
            ],
        }
    ],
    "number_formats": {
        "Budget": "#,##0.00",
        "Actual": "#,##0.00",
        "Variance": "#,##0.00",
        "Variance %": "0.00%",
    },
}

TEXT_WORKBOOK = {
    "sheet_name": "SLA Check",
    "columns": ["Ticket", "Minutes", "Status"],
    "rows": [
        {
            "row": 2,
            "cells": [
                {"ref": "A2", "value": "T-1"},
                {"ref": "B2", "value": 95.0},
                {
                    "ref": "C2",
                    "formula": '=IF(B2>=60,"Breach","Met")',
                    "value": "Breach",
                },
            ],
        }
    ],
    "summary_rows": [],
    "number_formats": {},
}


def load_exporter():
    spec = importlib.util.spec_from_file_location("p90_export_xlsx", EXPORTER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


EXPORTER = load_exporter()


class XlsxExporterTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def export(self, workbook):
        target = self.tmp / "book.xlsx"
        EXPORTER.write_xlsx(target, workbook)
        return target

    def test_package_parts_exist(self):
        target = self.export(WORKBOOK)
        self.assertTrue(zipfile.is_zipfile(target))
        with zipfile.ZipFile(target) as package:
            names = set(package.namelist())
        for part in (
            "[Content_Types].xml",
            "_rels/.rels",
            "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels",
            "xl/styles.xml",
            "xl/sharedStrings.xml",
            "xl/worksheets/sheet1.xml",
        ):
            self.assertIn(part, names)

    def test_formula_tags_and_cached_values(self):
        target = self.export(WORKBOOK)
        with zipfile.ZipFile(target) as package:
            sheet = ElementTree.fromstring(package.read("xl/worksheets/sheet1.xml"))
        cells = {
            cell.get("r"): cell
            for cell in sheet.findall(".//m:sheetData/m:row/m:c", NS)
        }
        variance = cells["D2"]
        self.assertEqual(variance.find("m:f", NS).text, "C2-B2")
        self.assertEqual(variance.find("m:v", NS).text, "1500")
        percent = cells["E2"]
        self.assertEqual(percent.find("m:f", NS).text, "(C2-B2)/B2")
        self.assertEqual(percent.find("m:v", NS).text, "0.125")
        total = cells["B4"]
        self.assertEqual(total.find("m:f", NS).text, "SUM(B2:B3)")
        self.assertEqual(total.find("m:v", NS).text, "27000")

    def test_header_row_is_styled_and_uses_shared_strings(self):
        target = self.export(WORKBOOK)
        with zipfile.ZipFile(target) as package:
            sheet = ElementTree.fromstring(package.read("xl/worksheets/sheet1.xml"))
            strings_root = ElementTree.fromstring(package.read("xl/sharedStrings.xml"))
        strings = [
            "".join(node.itertext()) for node in strings_root.findall("m:si", NS)
        ]
        header_row = sheet.find(".//m:sheetData/m:row[@r='1']", NS)
        cells = header_row.findall("m:c", NS)
        self.assertEqual(len(cells), len(WORKBOOK["columns"]))
        for cell in cells:
            self.assertEqual(cell.get("s"), "1")
            self.assertEqual(cell.get("t"), "s")
            index = int(cell.find("m:v", NS).text)
            self.assertIn(strings[index], WORKBOOK["columns"])

    def test_number_format_styles_are_applied(self):
        target = self.export(WORKBOOK)
        with zipfile.ZipFile(target) as package:
            sheet = ElementTree.fromstring(package.read("xl/worksheets/sheet1.xml"))
            styles = ElementTree.fromstring(package.read("xl/styles.xml"))
        formats = {
            node.get("numFmtId"): node.get("formatCode")
            for node in styles.findall(".//m:numFmts/m:numFmt", NS)
        }
        self.assertEqual(formats.get("164"), "#,##0.00")
        self.assertEqual(formats.get("165"), "0.00%")
        cell_xfs = styles.findall(".//m:cellXfs/m:xf", NS)
        cells = {
            cell.get("r"): cell
            for cell in sheet.findall(".//m:sheetData/m:row/m:c", NS)
        }
        money_style = int(cells["B2"].get("s"))
        percent_style = int(cells["E2"].get("s"))
        self.assertEqual(cell_xfs[money_style].get("numFmtId"), "164")
        self.assertEqual(cell_xfs[percent_style].get("numFmtId"), "165")

    def test_sheet_name_is_set(self):
        target = self.export(WORKBOOK)
        with zipfile.ZipFile(target) as package:
            workbook = ElementTree.fromstring(package.read("xl/workbook.xml"))
        sheet = workbook.find(".//m:sheets/m:sheet", NS)
        self.assertEqual(sheet.get("name"), "Q3 Sales vs Plan")

    def test_text_formula_result_uses_string_type(self):
        target = self.export(TEXT_WORKBOOK)
        with zipfile.ZipFile(target) as package:
            sheet = ElementTree.fromstring(package.read("xl/worksheets/sheet1.xml"))
        cell = sheet.find(".//m:c[@r='C2']", NS)
        self.assertEqual(cell.get("t"), "str")
        self.assertEqual(cell.find("m:f", NS).text, 'IF(B2>=60,"Breach","Met")')
        self.assertEqual(cell.find("m:v", NS).text, "Breach")

    def test_rows_are_ordered_and_numbered(self):
        target = self.export(WORKBOOK)
        with zipfile.ZipFile(target) as package:
            sheet = ElementTree.fromstring(package.read("xl/worksheets/sheet1.xml"))
        rows = sheet.findall(".//m:sheetData/m:row", NS)
        self.assertEqual([row.get("r") for row in rows], ["1", "2", "3", "4"])
        self.assertEqual(rows[3].find("m:c", NS).find("m:v", NS).text is not None, True)

    def test_export_from_rendered_dev_case(self):
        """End to end: render a dev card, export it, and read the formulas back."""
        render_spec = importlib.util.spec_from_file_location(
            "sfb_render_export",
            ROOT / "skills" / "spreadsheet-formula-build" / "scripts" / "render.py",
        )
        render = importlib.util.module_from_spec(render_spec)
        render_spec.loader.exec_module(render)
        case = json.loads(
            (ROOT / "skills" / "spreadsheet-formula-build" / "evals" / "dev.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()[0]
        )
        card = {
            "sheet_name": "Q3 Sales vs Plan",
            "columns": ["Month", "Budget", "Actual", "Units", "Variance", "Variance %"],
            "rows": [
                ["Jan", "USD 12,000.00", "13,500.00", "40", "", ""],
                ["Feb", "15,000.00", "$14,200.00", "44", "", ""],
                ["Mar", "$9,000.00", "USD 8,200.00", "26", "", ""],
                ["Apr", "USD 11,000.00", "11,900.00", "33", "", ""],
                ["May", "13,000.00", "$12,400.00", "37", "", ""],
            ],
            "formula_columns": [
                {
                    "header": "Variance",
                    "formula": "Variance",
                    "columns": ["Budget", "Actual"],
                },
                {
                    "header": "Variance %",
                    "formula": "Variance %",
                    "columns": ["Budget", "Actual"],
                },
            ],
            "summary_rows": [
                {
                    "label": "Total",
                    "formula": "Sum",
                    "columns": ["Budget", "Actual", "Units"],
                },
            ],
            "number_formats": {},
        }
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        workbook = json.loads(rendered)
        target = self.export(workbook)
        with zipfile.ZipFile(target) as package:
            sheet = ElementTree.fromstring(package.read("xl/worksheets/sheet1.xml"))
        cells = {
            cell.get("r"): cell
            for cell in sheet.findall(".//m:sheetData/m:row/m:c", NS)
        }
        self.assertEqual(cells["F2"].find("m:f", NS).text, "(C2-B2)/B2")
        self.assertEqual(cells["B7"].find("m:f", NS).text, "SUM(B2:B6)")
        self.assertEqual(cells["B7"].find("m:v", NS).text, "60000")
        self.assertEqual(
            len(cells),
            len(case["expected"]["cells"]) + len(case["expected"]["columns"]),
        )


if __name__ == "__main__":
    unittest.main()
