#!/usr/bin/env python3
"""Export a rendered spreadsheet-formula-build workbook to a real .xlsx file.

The rendered workbook JSON already carries every A1 reference, the canonical Excel formula,
and the evaluated cached value. This module writes those into a minimal but valid OpenXML
package (stdlib `zipfile` only):

  [Content_Types].xml
  _rels/.rels
  xl/workbook.xml
  xl/_rels/workbook.xml.rels
  xl/styles.xml
  xl/sharedStrings.xml
  xl/worksheets/sheet1.xml

Each computed cell becomes `<f>FORMULA</f><v>CACHED</v>`, so Excel recalculates the live
formula while any other reader (preview, pandas, Numbers) still sees the value.

Usage:
  python3 scripts/p90_export_xlsx.py workbook.json out.xlsx
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import zipfile
from pathlib import Path

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
</Types>"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

WORKBOOK_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
</Relationships>"""

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2">
<numFmt numFmtId="164" formatCode="#,##0.00"/>
<numFmt numFmtId="165" formatCode="0.00%"/>
</numFmts>
<fonts count="2">
<font><sz val="11"/><name val="Calibri"/></font>
<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
</fonts>
<fills count="3">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF1F3864"/><bgColor indexed="64"/></patternFill></fill>
</fills>
<borders count="2">
<border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right><top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom><diagonal/></border>
</borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="6">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="right"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""

INVALID_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")


def _escape(text: object) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _sheet_name(name: str) -> str:
    cleaned = INVALID_SHEET_CHARS.sub(" ", str(name or "Sheet1")).strip() or "Sheet1"
    return cleaned[:31]


def _number_text(value: object) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    text = format(float(value), ".10f").rstrip("0").rstrip(".")
    if text in ("", "-0"):
        return "0"
    return text


class _Strings:
    def __init__(self) -> None:
        self.items: list[str] = []
        self.index: dict[str, int] = {}

    def add(self, text: str) -> int:
        if text not in self.index:
            self.index[text] = len(self.items)
            self.items.append(text)
        return self.index[text]

    def xml(self) -> str:
        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            f'count="{len(self.items)}" uniqueCount="{len(self.items)}">',
        ]
        for item in self.items:
            parts.append(f'<si><t xml:space="preserve">{_escape(item)}</t></si>')
        parts.append("</sst>")
        return "".join(parts)


def build_xlsx(workbook: dict) -> bytes:
    """Return the bytes of a valid .xlsx package for one rendered workbook."""
    sheet_name = _sheet_name(workbook.get("sheet_name", "Sheet1"))
    columns = [str(column) for column in workbook.get("columns", [])]
    width = len(columns)
    formats = workbook.get("number_formats") or {}
    column_format: dict[int, str] = {}
    for index, column in enumerate(columns):
        if column in formats:
            column_format[index] = formats[column]

    shared = _Strings()
    rows_xml: list[str] = []

    def cell_xml(ref: str, cell: dict, col_index: int) -> str:
        style = 4
        if col_index in column_format:
            style = 3 if column_format[col_index] == "0.00%" else 2
        if "formula" in cell:
            formula = str(cell["formula"]).lstrip("=")
            value = cell.get("value", "")
            if isinstance(value, str):
                return (
                    f'<c r="{ref}" s="{style}" t="str"><f>{_escape(formula)}</f>'
                    f"<v>{_escape(value)}</v></c>"
                )
            return (
                f'<c r="{ref}" s="{style}"><f>{_escape(formula)}</f>'
                f"<v>{_number_text(value)}</v></c>"
            )
        value = cell.get("value", "")
        if isinstance(value, str):
            index = shared.add(value)
            return f'<c r="{ref}" s="{style}" t="s"><v>{index}</v></c>'
        if isinstance(value, bool):
            return f'<c r="{ref}" s="{style}" t="b"><v>{1 if value else 0}</v></c>'
        return f'<c r="{ref}" s="{style}"><v>{_number_text(value)}</v></c>'

    header_cells = []
    for index, column in enumerate(columns):
        ref = f"{_col_letter(index + 1)}1"
        shared_index = shared.add(column)
        header_cells.append(f'<c r="{ref}" s="1" t="s"><v>{shared_index}</v></c>')
    rows_xml.append(f'<row r="1" spans="1:{width}">{"".join(header_cells)}</row>')

    for row in workbook.get("rows", []) + workbook.get("summary_rows", []):
        row_number = int(row.get("row", 0))
        cells = []
        for cell in row.get("cells", []):
            ref = str(cell["ref"])
            match = re.fullmatch(r"([A-Z]{1,3})(\d+)", ref)
            if not match:
                continue
            col_index = _col_index(match.group(1)) - 1
            cells.append(cell_xml(ref, cell, col_index))
        rows_xml.append(
            f'<row r="{row_number}" spans="1:{width}">{"".join(cells)}</row>'
        )

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        f'<sheetFormatPr defaultRowHeight="15"/>'
        f'<cols><col min="1" max="{max(width, 1)}" width="18" customWidth="1"/></cols>'
        f"<sheetData>{''.join(rows_xml)}</sheetData>"
        "</worksheet>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{_escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", CONTENT_TYPES)
        package.writestr("_rels/.rels", ROOT_RELS)
        package.writestr("xl/workbook.xml", workbook_xml)
        package.writestr("xl/_rels/workbook.xml.rels", WORKBOOK_RELS)
        package.writestr("xl/styles.xml", STYLES)
        package.writestr("xl/sharedStrings.xml", shared.xml())
        package.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buffer.getvalue()


def _col_letter(index: int) -> str:
    letters = ""
    n = index
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _col_index(letters: str) -> int:
    number = 0
    for ch in letters:
        number = number * 26 + (ord(ch) - 64)
    return number


def write_xlsx(path: str | Path, workbook: dict) -> Path:
    target = Path(path)
    data = build_xlsx(workbook)
    with open(target, "wb") as handle:
        handle.write(data)
    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", help="rendered workbook JSON")
    parser.add_argument("output", help="destination .xlsx file")
    args = parser.parse_args()
    workbook = json.loads(Path(args.workbook).read_text(encoding="utf-8"))
    target = write_xlsx(args.output, workbook)
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
