#!/usr/bin/env python3
"""Deterministic renderer for Suite 39 (CITATION.cff, Dublin Core, DataCite and EndNote)."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

TASKS = (
    "std-cff-citation-file-validate",
    "std-dublin-core-oai-dc-lint",
    "std-datacite-schema45-xml-lint",
    "std-endnote-xml-to-bibtex",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "cff_lint": "std-cff-citation-file-validate",
    "dc_xml": "std-dublin-core-oai-dc-lint",
    "datacite_xml": "std-datacite-schema45-xml-lint",
    "endnote_bib": "std-endnote-xml-to-bibtex",
}

_XML_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9._-]*(?::[A-Za-z_][A-Za-z0-9._-]*)?$")
_DOI_RE = re.compile(r"^10\.[0-9]{4,9}/[^\s<>\x22{}\\]+$")
_ORCID_URL_RE = re.compile(r"^https://orcid\.org/([0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X])$")
_ORCID_RAW_RE = re.compile(r"^([0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X])$")
_ROR_RE = re.compile(r"^https://ror\.org/0[a-hjkmnp-tv-z0-9]{6}[0-9]{2}$")
_BCP47_RE = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z]{4})?(?:-(?:[a-zA-Z]{2}|[0-9]{3}))?$")
_RFC3339_RE = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?([Zz]|([+-])([0-9]{2}):([0-9]{2}))$"
)
_SPDX_OK = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "GPL-2.0-only", "GPL-3.0-only",
    "LGPL-3.0-only", "MPL-2.0", "ISC", "Unlicense", "CC-BY-4.0", "CC0-1.0",
})
_DC_CORE = frozenset({
    "title", "creator", "subject", "description", "publisher", "contributor",
    "date", "type", "format", "identifier", "source", "language", "relation",
    "coverage", "rights",
})
_DCTERMS_EXT = _DC_CORE | frozenset({
    "abstract", "accessRights", "alternative", "available", "bibliographicCitation",
    "conformsTo", "created", "dateAccepted", "dateCopyrighted", "dateSubmitted",
    "extent", "hasFormat", "hasPart", "hasVersion", "isFormatOf", "isPartOf",
    "isReferencedBy", "isReplacedBy", "isRequiredBy", "issued", "isVersionOf",
    "license", "medium", "modified", "provenance", "references", "replaces",
    "requires", "rightsHolder", "spatial", "tableOfContents", "temporal", "valid",
})
_DATACITE_RTG = frozenset({
    "Audiovisual", "Book", "BookChapter", "Collection", "ComputationalNotebook",
    "ConferencePaper", "ConferenceProceeding", "DataPaper", "Dataset", "Dissertation",
    "Event", "Image", "Instrument", "InteractiveResource", "Journal", "JournalArticle",
    "Model", "OutputManagementPlan", "PeerReview", "PhysicalObject", "Preprint",
    "Report", "Service", "Software", "Sound", "Standard", "StudyRegistration", "Text",
    "Workflow", "Other",
})


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _assert_finite(obj: Any) -> None:
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError("non-finite float")
    if isinstance(obj, dict):
        for v in obj.values():
            _assert_finite(v)
    elif isinstance(obj, list):
        for e in obj:
            _assert_finite(e)


def _sloads(text: str) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key {k!r}")
            out[k] = v
        return out

    val = json.loads(text, parse_constant=_deny, object_pairs_hook=_hook)
    _assert_finite(val)
    return val


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _valid_orcid_digits(dashed: str) -> bool:
    digits = dashed.replace("-", "")
    if len(digits) != 16:
        return False
    total = 0
    for ch in digits[:15]:
        if not ch.isdigit():
            return False
        total = (total + int(ch)) * 2
    rem = total % 11
    res = (12 - rem) % 11
    chk = "X" if res == 10 else str(res)
    return digits[15] == chk


def _valid_iso_date(s: str) -> bool:
    t = s.strip()
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", t):
        try:
            date(int(t[:4]), int(t[5:7]), int(t[8:10]))
            return True
        except ValueError:
            return False
    return False


def _valid_w3cdtf(s: str) -> bool:
    t = s.strip()
    if t.startswith("0000"):
        return False
    if re.fullmatch(r"[0-9]{4}", t):
        return True
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}", t):
        return 1 <= int(t[5:7]) <= 12
    if _valid_iso_date(t):
        return True
    m = _RFC3339_RE.match(t)
    if not m:
        return False
    y, mo, da, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
    if m.group(7) not in "Zz":
        oh, om = int(m.group(9)), int(m.group(10))
        if oh > 23 or om > 59:
            return False
        tz = timezone(timedelta(minutes=(1 if m.group(8) == "+" else -1) * (oh * 60 + om)))
    else:
        tz = timezone.utc
    try:
        datetime(y, mo, da, hh, mm, ss, tzinfo=tz)
        return True
    except ValueError:
        return False


def _xml_char(cp: int) -> bool:
    return (cp in (9, 10, 13) or 32 <= cp <= 0xD7FF or
            0xE000 <= cp <= 0xFFFD or 0x10000 <= cp <= 0x10FFFF)


def _unescape_xml(text: str) -> str | None:
    out: list[str] = []
    i, n = 0, len(text)
    named = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
    while i < n:
        ch = text[i]
        if ch == "&":
            semi = text.find(";", i + 1)
            if semi == -1:
                return None
            ent = text[i + 1 : semi]
            if ent.startswith("#") and not re.fullmatch(r"#(?:x[0-9a-fA-F]+|[0-9]+)", ent):
                return None
            if ent in named:
                out.append(named[ent])
            elif ent.startswith("#x") or ent.startswith("#X"):
                try:
                    cp = int(ent[2:], 16)
                    if not _xml_char(cp):
                        return None
                    out.append(chr(cp))
                except (ValueError, OverflowError):
                    return None
            elif ent.startswith("#"):
                try:
                    cp = int(ent[1:], 10)
                    if not _xml_char(cp):
                        return None
                    out.append(chr(cp))
                except (ValueError, OverflowError):
                    return None
            else:
                return None
            i = semi + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_xml(src: str) -> dict[str, Any] | None:
    s = src.removeprefix("\ufeff")
    if any(not _xml_char(ord(ch)) for ch in s):
        return None
    if s.startswith("<?xml"):
        decl = re.match(r"""<\?xml[ \t\r\n]+version\s*=\s*(['"])1\.0\1(?:\s+encoding\s*=\s*(['"])[Uu][Tt][Ff]-8\2)?(?:\s+standalone\s*=\s*(['"])(?:yes|no)\3)?\s*\?>""", s)
        if not decl:
            return None
        s = s[decl.end():]
    i, n = 0, len(s)

    def _skip_ws_misc() -> bool:
        nonlocal i
        while i < n:
            while i < n and s[i] in " \t\r\n":
                i += 1
            if s.startswith("<!--", i):
                end = s.find("-->", i + 4)
                if end == -1 or "--" in s[i+4:end] or s[end-1] == "-":
                    return False
                i = end + 3
            else:
                break
        return True

    if not _skip_ws_misc():
        return None
    if i >= n or s[i] != "<" or s.startswith("</", i):
        return None

    stack: list[dict[str, Any]] = []
    root: dict[str, Any] | None = None

    while i < n:
        if not stack:
            if not _skip_ws_misc():
                return None
            if i >= n:
                break
            if root is not None:
                return None  # trailing content after root
        if s.startswith("<!--", i):
            end = s.find("-->", i + 4)
            if end == -1 or "--" in s[i+4:end] or s[end-1] == "-":
                return None
            i = end + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not stack:
                return None
            end = s.find("]]>", i + 9)
            if end == -1:
                return None
            stack[-1]["parts"].append(s[i+9:end])
            stack[-1]["text"] += s[i+9:end]
            i = end + 3
            continue
        if s.startswith("</", i):
            if not stack:
                return None
            i += 2
            st = i
            while i < n and s[i] not in " \t\r\n>":
                i += 1
            cname = s[st:i]
            while i < n and s[i] in " \t\r\n":
                i += 1
            if i >= n or s[i] != ">":
                return None
            i += 1
            node = stack.pop()
            if node["tag"] != cname:
                return None
            continue
        if s[i] == "<":
            i += 1
            st = i
            while i < n and s[i] not in " \t\r\n/>":
                i += 1
            tag = s[st:i]
            if not tag or not _XML_NAME_RE.match(tag):
                return None
            attrs: dict[str, str] = {}
            self_close = False
            while i < n:
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n:
                    return None
                if s.startswith("/>", i):
                    self_close = True
                    i += 2
                    break
                if s[i] == ">":
                    i += 1
                    break
                if s[i-1] not in " \t\r\n":
                    return None
                ast = i
                while i < n and s[i] not in " \t\r\n=/>":
                    i += 1
                aname = s[ast:i]
                if not aname or not _XML_NAME_RE.match(aname) or aname in attrs:
                    return None
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n or s[i] != "=":
                    return None
                i += 1
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n or s[i] not in ('"', "'"):
                    return None
                q = s[i]
                i += 1
                vst = i
                while i < n and s[i] != q:
                    if s[i] == "<":
                        return None
                    i += 1
                if i >= n:
                    return None
                val = _unescape_xml(s[vst:i])
                if val is None:
                    return None
                attrs[aname] = val
                i += 1
            elem: dict[str, Any] = {"tag": tag, "attrs": attrs, "children": [], "text": "", "parts": []}
            if stack:
                stack[-1]["parts"].append(elem)
                stack[-1]["children"].append(elem)
            else:
                root = elem
            if not self_close:
                if len(stack) >= 128:
                    return None
                stack.append(elem)
            continue
        # Text content inside element
        if not stack:
            return None
        nxt = s.find("<", i)
        txt = s[i:] if nxt == -1 else s[i:nxt]
        if "]]>" in txt or _unescape_xml(txt) is None:
            return None
        stack[-1]["parts"].append(_unescape_xml(txt))
        stack[-1]["text"] += _unescape_xml(txt)
        i = n if nxt == -1 else nxt

    if stack or root is None:
        return None
    return root


def _bib(s):
    # Only plain text is accepted, never source TeX.
    escapes = {"\\": r"\textbackslash{}", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}"}
    return "".join(escapes.get(c, "\\" + c if c in "&%$#_{}" else c) for c in s)


def _ror(value):
    if not _ROR_RE.fullmatch(value):
        return False
    code = value[-9:]
    number = 0
    for c in code[:7]:
        number = 32 * number + "0123456789abcdefghjkmnpqrstvwxyz".index(c)
    return int(code[7:]) == 98 - (number * 100) % 97


def _uri(value):
    if re.search(r"%(?![a-fA-F0-9]{2})", value) or value.count("#") > 1:
        return False
    if not re.fullmatch(r"[A-Za-z0-9_.~:/?#@!$&'()*+,=%;-]+", value):
        return False
    if value.lower().startswith("doi:"):
        return bool(_DOI_RE.fullmatch(value[4:]))
    if value.lower().startswith("urn:"):
        return bool(re.fullmatch(r"urn:[a-z0-9][a-z0-9-]{0,30}[a-z0-9]:.+", value, re.I))
    match = re.fullmatch(r"https?://([^/?#:]+)(?::([0-9]{1,5}))?(?:[/?#].*)?", value, re.I)
    if not match or not 1 <= int(match[2] or "80") <= 65535:
        return False
    host = match[1].removesuffix(".")
    labels = host.split(".")
    if len(labels) == 4 and all(x.isdigit() for x in labels):
        return all(len(x) <= 3 and str(int(x)) == x and int(x) <= 255 for x in labels)
    return len(host) <= 253 and all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", x) for x in labels)


def _metadata(root, kind):
    """Resolve XML names. Allow conventional DC prefixes on standalone fragments."""
    core = "http://purl.org/dc/elements/1.1/"
    terms = "http://purl.org/dc/terms/"
    oai = "http://www.openarchives.org/OAI/2.0/oai_dc/"
    kernel = "http://datacite.org/schema/kernel-4"
    xml = "http://www.w3.org/XML/1998/namespace"
    bindings = {"xml": xml}
    if kind == "dc" and not any(k == "xmlns" or k.startswith("xmlns:") for k in root["attrs"]):
        bindings.update(dc=core, dcterms=terms, oai_dc=oai)
    namespaced = any(k == "xmlns" or k.startswith("xmlns:") for k in root["attrs"])
    pending = [(root, bindings)]
    while pending:
        node, inherited = pending.pop()
        ns = inherited.copy()
        attrs = node["attrs"]
        for key, value in attrs.items():
            if key == "xmlns" or key.startswith("xmlns:"):
                prefix = key.partition(":")[2]
                if prefix == "xmlns" or (prefix and not value) or (prefix == "xml") != (value == xml):
                    return False
                ns[prefix] = value
        seen = set()
        for key in attrs:
            if key == "xmlns" or key.startswith("xmlns:"):
                continue
            pref, _, local = key.rpartition(":")
            if pref and pref not in ns:
                return False
            full = (ns.get(pref) if pref else "", local)
            if full in seen:
                return False
            seen.add(full)
        prefix, _, name = node["tag"].rpartition(":")
        namespace = ns.get(prefix, "")
        if prefix and not namespace:
            return False
        if kind == "dc":
            if node is root:
                if namespace not in ("", oai, terms, core) or node["text"].strip():
                    return False
            else:
                if node["children"]:
                    return False
                if namespace in (core, terms):
                    node["tag"] = ("dc:" if namespace == core else "dcterms:") + name
                elif namespace or prefix:
                    return False
                if "xml:lang" not in attrs and "xml:lang" in root["attrs"]:
                    attrs["xml:lang"] = root["attrs"]["xml:lang"]
        elif kind == "datacite":
            if namespace != (kernel if namespaced and (":" in root["tag"] or "xmlns" in root["attrs"]) else ""):
                return False
            if name in {"creatorName", "publisher", "identifier", "nameIdentifier", "title", "publicationYear", "resourceType", "affiliation"} and node["children"]:
                return False
            if name == "nameIdentifier" and not attrs.get("nameIdentifierScheme", "").strip():
                return False
            if name in {"resource", "creators", "titles", "creator"} and node["text"].strip():
                return False
            if name in {"creators", "titles"}:
                expected = "creator" if name == "creators" else "title"
                if any(c["tag"].split(":")[-1] != expected for c in node["children"]):
                    return False
        elif namespace:
            return False
        pending.extend((c, ns) for c in node["children"])
    return True


def _plain(node):
    return "".join(_plain(x) if isinstance(x, dict) else x for x in node["parts"])


def _scalar(text):
    value = text.strip()
    if not value or value.startswith("#"):
        return ""
    if value.startswith('"'):
        v, end = json.JSONDecoder().raw_decode(value)
        if not re.fullmatch(r"(?: +#.*)?", value[end:]):
            raise ValueError
    elif value.startswith("'"):
        match = re.fullmatch(r"'((?:[^']|'')*)'(?: +#.*)?", value)
        if not match:
            raise ValueError
        v = match[1].replace("''", "'")
    else:
        v = value.split(" #", 1)[0].rstrip()
        if v[0] in "!&*%|>@`[{}]," or ": " in v or v.endswith(":") or v.lower() in {"~", "null", "true", "false"}:
            raise ValueError
    if any(not _xml_char(ord(ch)) or ord(ch) < 32 for ch in v):
        raise ValueError
    return v.strip()


def _cff(text):
    doc = {}
    active = False
    indent = None
    keys = {"cff-version", "message", "title", "version", "license", "doi", "date-released", "type", "abstract", "repository-code", "url", "authors"}
    try:
        for line in text.removeprefix("\ufeff").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if "\t" in line:
                return None
            level = len(line) - len(line.lstrip(" "))
            item = line.strip()
            if not level and not item.startswith("- "):
                active = False
                name, sep, value = item.partition(":")
                if not sep or (value and not value.startswith(" ")) or name not in keys or name in doc:
                    return None
                if name == "authors":
                    if _scalar(value):
                        return None
                    doc[name] = []
                    active = True
                else:
                    doc[name] = _scalar(value)
                continue
            if not active:
                return None
            if item.startswith("- "):
                if indent is None:
                    indent = level
                if level != indent:
                    return None
                doc["authors"].append({})
                item = item[2:]
            elif indent is None or level != indent + 2:
                return None
            author = doc["authors"][-1]
            name, sep, value = item.partition(":")
            if not sep or (value and not value.startswith(" ")) or name in author or name not in {"family-names", "given-names", "orcid", "affiliation", "email"}:
                return None
            author[name] = _scalar(value)
    except ValueError:
        return None
    if doc.get("type", "software") != "software":
        return None
    return doc


def _all_text(node):
    return _plain(node).strip()


def _t_cff_lint(raw: str) -> dict[str, Any]:
    tid = "std-cff-citation-file-validate"
    sp = _sloads(raw).get("cff_lint")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    yt = sp.get("yaml_text")
    if yt is None or (isinstance(yt, str) and not yt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_CFF")
    if not isinstance(yt, str):
        return _err(tid, "invalid", "BAD_CFF")

    doc = _cff(yt)
    if doc is None:
        return _err(tid, "invalid", "BAD_CFF_YAML")

    issues: list[str] = []
    if doc.get("cff-version") != "1.2.0":
        issues.append("BAD_CFF_VERSION")
    if not doc.get("message"):
        issues.append("MISSING_MESSAGE")
    title = doc.get("title", "")
    if not title:
        issues.append("MISSING_TITLE")
    auths = doc.get("authors")
    if not isinstance(auths, list) or not auths:
        issues.append("MISSING_AUTHORS")
        auths = []

    csl_authors: list[dict[str, str]] = []
    bib_authors: list[str] = []
    for idx, a in enumerate(auths):
        fam, giv = a.get("family-names", ""), a.get("given-names", "")
        if not fam or not giv:
            issues.append(f"BAD_AUTHOR:{idx}")
        else:
            csl_authors.append({"family": fam, "given": giv})
            bib_authors.append(f"{fam}, {giv}")
        orc = a.get("orcid")
        if orc is not None:
            om = _ORCID_URL_RE.match(orc)
            if not om or not _valid_orcid_digits(om.group(1)):
                issues.append(f"BAD_ORCID:{idx}")

    dr = doc.get("date-released")
    yr: int | None = None
    if dr is not None:
        if not _valid_iso_date(dr):
            issues.append("BAD_DATE_RELEASED")
        else:
            yr = int(dr[:4])

    lic = doc.get("license")
    if lic is not None and lic not in _SPDX_OK:
        issues.append("UNSUPPORTED_SPDX_LICENSE")

    doi = doc.get("doi")
    if doi is not None and not _DOI_RE.match(doi):
        issues.append("BAD_DOI")

    issues.sort()
    bibtex: str | None = None
    csl: dict[str, Any] | None = None
    if not issues:
        key_base = (re.sub(r"[^a-z0-9]", "", csl_authors[0]["family"].lower()) or "software") + (str(yr) if yr else "")
        fields = [
            f"  author = {{{' and '.join(_bib(x) for x in bib_authors)}}}",
            f"  title = {{{_bib(title)}}}",
        ]
        if yr is not None:
            fields.append(f"  year = {{{yr}}}")
        if doc.get("version"):
            fields.append(f"  version = {{{_bib(doc['version'])}}}")
        if doi:
            fields.append(f"  doi = {{{_bib(doi)}}}")
        bibtex = f"@software{{{key_base},\n" + ",\n".join(fields) + "\n}"
        csl = {
            "author": csl_authors,
            "id": key_base,
            "title": title,
            "type": "software",
        }
        if yr is not None:
            csl["issued"] = {"date-parts": [[yr, int(dr[5:7]), int(dr[8:10])]]}
        if doi:
            csl["DOI"] = doi

    return {
        "bibtex": bibtex,
        "compliant": len(issues) == 0,
        "csl_json": csl,
        "issues": issues,
        "status": "valid",
        "task_id": tid,
    }


# 3. std-dublin-core-oai-dc-lint
def _t_dc_xml(raw: str) -> dict[str, Any]:
    tid = "std-dublin-core-oai-dc-lint"
    sp = _sloads(raw).get("dc_xml")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xt = sp.get("xml_text")
    if xt is None or (isinstance(xt, str) and not xt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_DC_XML")
    if not isinstance(xt, str):
        return _err(tid, "invalid", "BAD_DC_XML")

    root = _parse_xml(xt)
    if root is None or not _metadata(root, "dc"):
        return _err(tid, "invalid", "BAD_DC_XML")
    r_loc = root["tag"].split(":")[-1]
    if r_loc not in ("dc", "qualifieddc", "metadata"):
        return _err(tid, "invalid", "BAD_DC_ROOT")
    if not root["children"]:
        return _err(tid, "needs_more_data", "EMPTY_DC_XML")

    issues: list[str] = []
    elem_counts: dict[str, int] = {}
    langs: set[str] = set()
    identifiers: list[str] = []

    for ch in root["children"]:
        tag = ch["tag"]
        if ":" in tag:
            pref, loc = tag.split(":", 1)
        else:
            pref, loc = "", tag
        if pref == "dc":
            if loc not in _DC_CORE:
                issues.append(f"UNKNOWN_DC_ELEMENT:{loc}")
        elif pref == "dcterms":
            if loc not in _DCTERMS_EXT:
                issues.append(f"UNKNOWN_DCTERMS_ELEMENT:{loc}")
        else:
            issues.append(f"UNPREFIXED_OR_BAD_NS:{tag}")
        elem_counts[tag] = elem_counts.get(tag, 0) + 1

        lang = ch["attrs"].get("xml:lang")
        if lang is not None:
            if not _BCP47_RE.match(lang):
                issues.append(f"BAD_XML_LANG:{lang}")
            else:
                langs.add(lang)

        val = ch["text"].strip()
        if not val:
            issues.append(f"EMPTY_ELEMENT:{tag}")
            continue
        if loc in ("date", "created", "issued", "modified", "available", "valid"):
            if not _valid_w3cdtf(val):
                issues.append(f"BAD_W3CDTF:{val}")
        if loc == "identifier":
            identifiers.append(val)
            if not _uri(val):
                issues.append(f"NON_URI_IDENTIFIER:{val}")

    if not any(k.endswith(":title") for k in elem_counts):
        issues.append("MISSING_TITLE")
    issues.sort()
    return {
        "compliant": len(issues) == 0,
        "element_counts": dict(sorted(elem_counts.items())),
        "identifiers": sorted(identifiers),
        "issues": issues,
        "languages": sorted(langs),
        "status": "valid",
        "task_id": tid,
    }


# 4. std-datacite-schema45-xml-lint
def _t_datacite_xml(raw: str) -> dict[str, Any]:
    tid = "std-datacite-schema45-xml-lint"
    sp = _sloads(raw).get("datacite_xml")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xt = sp.get("xml_text")
    if xt is None or (isinstance(xt, str) and not xt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_DATACITE")
    if not isinstance(xt, str):
        return _err(tid, "invalid", "BAD_DATACITE")

    root = _parse_xml(xt)
    if root is None or not _metadata(root, "datacite"):
        return _err(tid, "invalid", "BAD_XML")
    if root["tag"].split(":")[-1] != "resource":
        return _err(tid, "invalid", "BAD_DATACITE_ROOT")

    def _find(node: dict[str, Any], name: str) -> list[dict[str, Any]]:
        return [c for c in node["children"] if c["tag"].split(":")[-1] == name]

    issues: list[str] = []
    # Mandatory identifier (DOI)
    ids = _find(root, "identifier")
    doi: str | None = None
    if len(ids) != 1 or ids[0]["attrs"].get("identifierType") != "DOI":
        issues.append("MISSING_OR_BAD_DOI_IDENTIFIER")
    else:
        dv = ids[0]["text"].strip()
        if not _DOI_RE.match(dv):
            issues.append("INVALID_DOI_SYNTAX")
        else:
            doi = dv

    # Mandatory titles
    t_wrap = _find(root, "titles")
    if len(t_wrap) > 1:
        return _err(tid, "invalid", "DUPLICATE_ELEMENT")
    titles = [c["text"].strip() for c in _find(t_wrap[0], "title") if c["text"].strip()] if t_wrap else []
    if not titles:
        issues.append("MISSING_TITLE")

    # Mandatory publisher
    pubs = _find(root, "publisher")
    if len(pubs) > 1:
        return _err(tid, "invalid", "DUPLICATE_ELEMENT")
    if not pubs or not pubs[0]["text"].strip():
        issues.append("MISSING_PUBLISHER")

    # Mandatory publicationYear
    py_els = _find(root, "publicationYear")
    pub_year: int | None = None
    if len(py_els) != 1 or py_els[0]["text"].strip() == "0000" or not re.fullmatch(r"[0-9]{4}", py_els[0]["text"].strip()):
        issues.append("BAD_PUBLICATION_YEAR")
    else:
        pub_year = int(py_els[0]["text"].strip())

    # Mandatory resourceType with resourceTypeGeneral enum
    rt_els = _find(root, "resourceType")
    rtg: str | None = None
    if len(rt_els) != 1:
        issues.append("MISSING_RESOURCE_TYPE")
    else:
        rtg = rt_els[0]["attrs"].get("resourceTypeGeneral")
        if rtg not in _DATACITE_RTG:
            issues.append("BAD_RESOURCE_TYPE_GENERAL")

    # Mandatory creators + ORCID/ROR validation
    cr_wrap = _find(root, "creators")
    if len(cr_wrap) > 1:
        return _err(tid, "invalid", "DUPLICATE_ELEMENT")
    creators = _find(cr_wrap[0], "creator") if cr_wrap else []
    if not creators:
        issues.append("MISSING_CREATORS")
    orcids: list[str] = []
    rors: list[str] = []
    for idx, cr in enumerate(creators):
        cn = _find(cr, "creatorName")
        if len(cn) != 1 or not cn[0]["text"].strip():
            issues.append(f"MISSING_CREATOR_NAME:{idx}")
        for nid in _find(cr, "nameIdentifier"):
            sch = nid["attrs"].get("nameIdentifierScheme", "").upper()
            val = nid["text"].strip()
            if sch == "ORCID":
                m = _ORCID_URL_RE.match(val) or _ORCID_RAW_RE.match(val)
                if not m or not _valid_orcid_digits(m.group(1)):
                    issues.append(f"BAD_ORCID:{idx}")
                else:
                    orcids.append(m.group(1))
            elif sch == "ROR":
                if not _ror(val):
                    issues.append(f"BAD_ROR:{idx}")
                else:
                    rors.append(val)
        for aff in _find(cr, "affiliation"):
            if aff["attrs"].get("affiliationIdentifierScheme", "").upper() == "ROR":
                aid = aff["attrs"].get("affiliationIdentifier", "").strip()
                if not _ror(aid):
                    issues.append(f"BAD_AFFILIATION_ROR:{idx}")
                else:
                    rors.append(aid)

    issues.sort()
    return {
        "compliant": len(issues) == 0,
        "creator_count": len(creators),
        "doi": doi,
        "issues": issues,
        "orcids": sorted(set(orcids)),
        "publication_year": pub_year,
        "resource_type_general": rtg,
        "rors": sorted(set(rors)),
        "status": "valid",
        "task_id": tid,
    }


# 5. std-endnote-xml-to-bibtex
_EN_TYPE_MAP = {
    "Journal Article": "article",
    "Book": "book",
    "Conference Proceedings": "inproceedings",
    "Conference Paper": "inproceedings",
}


def _t_endnote_bib(raw: str) -> dict[str, Any]:
    tid = "std-endnote-xml-to-bibtex"
    sp = _sloads(raw).get("endnote_bib")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xt = sp.get("xml_text")
    if xt is None or (isinstance(xt, str) and not xt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_ENDNOTE")
    if not isinstance(xt, str):
        return _err(tid, "invalid", "BAD_ENDNOTE")

    root = _parse_xml(xt)
    if root is None or not _metadata(root, "endnote"):
        return _err(tid, "invalid", "BAD_XML")

    records: list[dict[str, Any]] = []

    def _find_recs(nd: dict[str, Any]) -> None:
        if nd["tag"] == "record":
            records.append(nd)
            return
        for c in nd["children"]:
            _find_recs(c)

    if root["tag"] not in ("xml", "records"):
        return _err(tid, "invalid", "BAD_ENDNOTE_ROOT")
    _find_recs(root)
    if not records:
        return _err(tid, "needs_more_data", "EMPTY_ENDNOTE")

    def _first(nd: dict[str, Any], name: str) -> dict[str, Any] | None:
        for c in nd["children"]:
            if c["tag"] == name:
                return c
            sub = _first(c, name)
            if sub is not None:
                return sub
        return None

    def _all(nd: dict[str, Any], name: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for c in nd["children"]:
            if c["tag"] == name:
                out.append(c)
            else:
                out.extend(_all(c, name))
        return out

    entries: list[str] = []
    used_keys: set[str] = set()
    for idx, rec in enumerate(records):
        for field in ("ref-type","title","year","secondary-title","volume","number","pages","publisher","electronic-resource-num","url","abstract"):
            if len(_all(rec, field)) > 1:
                return _err(tid, "invalid", "DUPLICATE_FIELD")
        if any(not _all_text(a).partition(",")[0].strip() for a in _all(rec, "author")):
            return _err(tid, "invalid", "MISSING_AUTHOR")
        rt_el = _first(rec, "ref-type")
        rname = rt_el["attrs"].get("name", "") if rt_el else ""
        btype = _EN_TYPE_MAP.get(rname)
        if btype is None:
            return _err(tid, "invalid", "UNSUPPORTED_REF_TYPE")
        t_el = _first(rec, "title")
        title = _all_text(t_el) if t_el else ""
        if not title:
            return _err(tid, "invalid", "MISSING_TITLE")
        auths = [_all_text(a) for a in _all(rec, "author") if _all_text(a)]
        if not auths:
            return _err(tid, "invalid", "MISSING_AUTHOR")
        yr_el = _first(rec, "year")
        yr = _all_text(yr_el) if yr_el else ""
        if yr == "0000" or not re.fullmatch(r"[0-9]{4}", yr):
            return _err(tid, "invalid", "BAD_YEAR")

        surname = re.sub(r"[^a-z0-9]", "", auths[0].split(",")[0].split()[-1].lower()) or f"ref{idx}"
        base_key = f"{surname}{yr}"
        key = base_key
        sfx = 2
        while key in used_keys:
            key = f"{base_key}_{sfx}"
            sfx += 1
        used_keys.add(key)

        fields = [
            f"  author = {{{' and '.join(_bib(a) for a in auths)}}}",
            f"  title = {{{_bib(title)}}}",
            f"  year = {{{yr}}}",
        ]
        st_el = _first(rec, "secondary-title")
        if st_el and _all_text(st_el):
            fld = "journal" if btype == "article" else "booktitle"
            fields.append(f"  {fld} = {{{_bib(_all_text(st_el))}}}")
        for tag, bfield in (("volume", "volume"), ("number", "number"), ("pages", "pages"), ("publisher", "publisher"), ("electronic-resource-num", "doi"), ("url", "url"), ("abstract", "abstract")):
            el = _first(rec, tag)
            if el and _all_text(el):
                val = _all_text(el)
                if bfield == "pages":
                    val = re.sub(r"\s*(?:-+|\u2013)\s*", "--", val)
                if bfield == "doi" and not _DOI_RE.fullmatch(val):
                    return _err(tid, "invalid", "BAD_DOI")
                val = _bib(val)
                fields.append(f"  {bfield} = {{{val}}}")
        entries.append(f"@{btype}{{{key},\n" + ",\n".join(fields) + "\n}")

    return {
        "bibtex": "\n\n".join(entries),
        "entry_count": len(entries),
        "status": "valid",
        "task_id": tid,
    }


HANDLERS = {
    "std-cff-citation-file-validate": _t_cff_lint,
    "std-dublin-core-oai-dc-lint": _t_dc_xml,
    "std-datacite-schema45-xml-lint": _t_datacite_xml,
    "std-endnote-xml-to-bibtex": _t_endnote_bib,
}


def compute_for_input(tid: str, raw: str) -> dict[str, Any]:
    if not isinstance(tid, str) or tid not in HANDLERS:
        raise ValueError("unknown task")
    return HANDLERS[tid](raw)


def render(model_output: str) -> str:
    try:
        req = _sloads(model_output)
    except Exception as exc:
        raise ValueError("invalid request JSON") from exc
    if not isinstance(req, dict) or set(req.keys()) != {"task_id", "input"}:
        raise ValueError("request must have exact keys task_id and input")
    tid = req["task_id"]
    payload = req["input"]
    if not isinstance(tid, str) or tid not in TASK_SET:
        raise ValueError("unknown task_id")
    if not isinstance(payload, dict) or len(payload) != 1:
        raise ValueError("input must be a single-key JSON object")
    only_key = next(iter(payload.keys()))
    if KEY_TO_TASK.get(only_key) != tid:
        raise ValueError("task_id does not match input top-level key")
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    out = compute_for_input(tid, raw)
    return json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    text = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(text))
    except ValueError as exc:
        print(f"FIX: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
