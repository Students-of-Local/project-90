#!/usr/bin/env python3
"""Independent checker for Suite 39 (CITATION.cff, Dublin Core, DataCite and EndNote)."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

KEY_MAP = {
    "cff_lint": "std-cff-citation-file-validate",
    "dc_xml": "std-dublin-core-oai-dc-lint",
    "datacite_xml": "std-datacite-schema45-xml-lint",
    "endnote_bib": "std-endnote-xml-to-bibtex",
}

XNP = re.compile(r"^[A-Za-z_][A-Za-z0-9._-]*(?::[A-Za-z_][A-Za-z0-9._-]*)?$")
DOIP = re.compile(r"^10\.[0-9]{4,9}/[^\s<>\x22{}\\]+$")
OURL = re.compile(r"^https://orcid\.org/([0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X])$")
ORAW = re.compile(r"^([0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X])$")
RORP = re.compile(r"^https://ror\.org/0[a-hjkmnp-tv-z0-9]{6}[0-9]{2}$")
BCP = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z]{4})?(?:-(?:[a-zA-Z]{2}|[0-9]{3}))?$")
R3339 = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?([Zz]|([+-])([0-9]{2}):([0-9]{2}))$")
SPDX = frozenset({"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "GPL-2.0-only", "GPL-3.0-only", "LGPL-3.0-only", "MPL-2.0", "ISC", "Unlicense", "CC-BY-4.0", "CC0-1.0"})
DC15 = frozenset({"title", "creator", "subject", "description", "publisher", "contributor", "date", "type", "format", "identifier", "source", "language", "relation", "coverage", "rights"})
DCT = DC15 | frozenset({"abstract", "accessRights", "alternative", "available", "bibliographicCitation", "conformsTo", "created", "dateAccepted", "dateCopyrighted", "dateSubmitted", "extent", "hasFormat", "hasPart", "hasVersion", "isFormatOf", "isPartOf", "isReferencedBy", "isReplacedBy", "isRequiredBy", "issued", "isVersionOf", "license", "medium", "modified", "provenance", "references", "replaces", "requires", "rightsHolder", "spatial", "tableOfContents", "temporal", "valid"})
RTG = frozenset({"Audiovisual", "Book", "BookChapter", "Collection", "ComputationalNotebook", "ConferencePaper", "ConferenceProceeding", "DataPaper", "Dataset", "Dissertation", "Event", "Image", "Instrument", "InteractiveResource", "Journal", "JournalArticle", "Model", "OutputManagementPlan", "PeerReview", "PhysicalObject", "Preprint", "Report", "Service", "Software", "Sound", "Standard", "StudyRegistration", "Text", "Workflow", "Other"})
ENMAP = {"Journal Article": "article", "Book": "book", "Conference Proceedings": "inproceedings", "Conference Paper": "inproceedings"}


def _dc(t: str) -> Any:
    raise ValueError(f"bad {t!r}")


def _fin(o: Any) -> None:
    if isinstance(o, float) and not math.isfinite(o):
        raise ValueError("inf")
    if isinstance(o, dict):
        for v in o.values():
            _fin(v)
    elif isinstance(o, list):
        for e in o:
            _fin(e)


def _jl(s: str) -> Any:
    def nd(ps: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in ps:
            if k in d:
                raise ValueError("dup")
            d[k] = v
        return d

    v = json.loads(s, parse_constant=_dc, object_pairs_hook=nd)
    _fin(v)
    return v


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and set(a) == set(b) and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _fl(tid: str, st: str, cd: str) -> dict[str, Any]:
    return {"error": cd, "status": st, "task_id": tid}


def _orc_ok(d: str) -> bool:
    s = d.replace("-", "")
    if len(s) != 16 or not s[:15].isdigit():
        return False
    t = 0
    for ch in s[:15]:
        t = (t + int(ch)) * 2
    r = (12 - (t % 11)) % 11
    return s[15] == ("X" if r == 10 else str(r))


def _iso_d(s: str) -> bool:
    t = s.strip()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", t):
        return False
    try:
        date(int(t[:4]), int(t[5:7]), int(t[8:10]))
        return True
    except ValueError:
        return False


def _w3c(s: str) -> bool:
    t = s.strip()
    if t.startswith("0000"):
        return False
    if re.fullmatch(r"[0-9]{4}", t):
        return True
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}", t):
        return 1 <= int(t[5:7]) <= 12
    if _iso_d(t):
        return True
    m = R3339.match(t)
    if not m:
        return False
    if m.group(7) in "Zz":
        tz = timezone.utc
    else:
        oh, om = int(m.group(9)), int(m.group(10))
        if oh > 23 or om > 59:
            return False
        tz = timezone(timedelta(minutes=(1 if m.group(8) == "+" else -1) * (oh * 60 + om)))
    try:
        datetime(*(int(m.group(k)) for k in range(1, 7)), tzinfo=tz)
        return True
    except ValueError:
        return False


def _xml_char(cp: int) -> bool:
    return (cp in (9, 10, 13) or 32 <= cp <= 0xD7FF or
            0xE000 <= cp <= 0xFFFD or 0x10000 <= cp <= 0x10FFFF)


def _unx(s: str) -> str | None:
    out, i, n = [], 0, len(s)
    mp = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
    while i < n:
        if s[i] == "&":
            j = s.find(";", i + 1)
            if j == -1:
                return None
            e = s[i + 1 : j]
            if e.startswith("#") and not re.fullmatch(r"#(?:x[0-9a-fA-F]+|[0-9]+)", e):
                return None
            if e in mp:
                out.append(mp[e])
            elif e.startswith(("#x", "#X")):
                try:
                    c = int(e[2:], 16)
                    if not _xml_char(c):
                        return None
                    out.append(chr(c))
                except (ValueError, OverflowError):
                    return None
            elif e.startswith("#"):
                try:
                    c = int(e[1:], 10)
                    if not _xml_char(c):
                        return None
                    out.append(chr(c))
                except (ValueError, OverflowError):
                    return None
            else:
                return None
            i = j + 1
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _xp(src: str) -> dict[str, Any] | None:
    s = src.removeprefix("\ufeff")
    if any(not _xml_char(ord(ch)) for ch in s):
        return None
    if s.startswith("<?xml"):
        decl = re.match(r"""<\?xml[ \t\r\n]+version\s*=\s*(['"])1\.0\1(?:\s+encoding\s*=\s*(['"])[Uu][Tt][Ff]-8\2)?(?:\s+standalone\s*=\s*(['"])(?:yes|no)\3)?\s*\?>""", s)
        if not decl:
            return None
        s = s[decl.end():]
    i, n = 0, len(s)

    def skip_m() -> bool:
        nonlocal i
        while i < n:
            while i < n and s[i] in " \t\r\n":
                i += 1
            if s.startswith("<!--", i):
                e = s.find("-->", i + 4)
                if e == -1 or "--" in s[i+4:e] or s[e-1] == "-":
                    return False
                i = e + 3
            else:
                break
        return True

    if not skip_m() or i >= n or s[i] != "<" or s.startswith("</", i):
        return None
    st: list[dict[str, Any]] = []
    rt: dict[str, Any] | None = None
    while i < n:
        if not st:
            if not skip_m():
                return None
            if i >= n:
                break
            if rt is not None:
                return None
        if s.startswith("<!--", i):
            e = s.find("-->", i + 4)
            if e == -1 or "--" in s[i+4:e] or s[e-1] == "-":
                return None
            i = e + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not st:
                return None
            e = s.find("]]>", i + 9)
            if e == -1:
                return None
            st[-1]["parts"].append(s[i+9:e])
            st[-1]["text"] += s[i+9:e]
            i = e + 3
            continue
        if s.startswith("</", i):
            if not st:
                return None
            i += 2
            a = i
            while i < n and s[i] not in " \t\r\n>":
                i += 1
            cn = s[a:i]
            while i < n and s[i] in " \t\r\n":
                i += 1
            if i >= n or s[i] != ">":
                return None
            i += 1
            if st.pop()["tag"] != cn:
                return None
            continue
        if s[i] == "<":
            i += 1
            a = i
            while i < n and s[i] not in " \t\r\n/>":
                i += 1
            tg = s[a:i]
            if not tg or not XNP.match(tg):
                return None
            at: dict[str, str] = {}
            sc = False
            while i < n:
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n:
                    return None
                if s.startswith("/>", i):
                    sc = True
                    i += 2
                    break
                if s[i] == ">":
                    i += 1
                    break
                if s[i-1] not in " \t\r\n":
                    return None
                aa = i
                while i < n and s[i] not in " \t\r\n=/>":
                    i += 1
                an = s[aa:i]
                if not an or not XNP.match(an) or an in at:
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
                va = i
                while i < n and s[i] != q:
                    if s[i] == "<":
                        return None
                    i += 1
                if i >= n:
                    return None
                uv = _unx(s[va:i])
                if uv is None:
                    return None
                at[an] = uv
                i += 1
            nd: dict[str, Any] = {"tag": tg, "attrs": at, "children": [], "text": "", "parts": []}
            if st:
                st[-1]["parts"].append(nd)
                st[-1]["children"].append(nd)
            else:
                rt = nd
            if not sc:
                if len(st) >= 128:
                    return None
                st.append(nd)
            continue
        if not st:
            return None
        nx = s.find("<", i)
        text = s[i:] if nx == -1 else s[i:nx]
        if "]]>" in text or _unx(text) is None:
            return None
        st[-1]["parts"].append(_unx(text))
        st[-1]["text"] += _unx(text)
        i = n if nx == -1 else nx
    return rt if not st and rt is not None else None


def _bib(s):
    # Only plain text is accepted, never source TeX.
    escapes = {"\\": r"\textbackslash{}", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}"}
    return "".join(escapes.get(c, "\\" + c if c in "&%$#_{}" else c) for c in s)


def _ror(value):
    if not RORP.fullmatch(value):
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
        return bool(DOIP.fullmatch(value[4:]))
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


def _atxt(nd):
    return _plain(nd).strip()


def _eval(tid: str, raw: str) -> dict[str, Any]:
    obj = _jl(raw)

    if tid == "std-cff-citation-file-validate":
        sp = obj.get("cff_lint")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        yt = sp.get("yaml_text")
        if yt is None or (isinstance(yt, str) and not yt.strip()):
            return _fl(tid, "needs_more_data", "EMPTY_CFF")
        if not isinstance(yt, str):
            return _fl(tid, "invalid", "BAD_CFF")
        doc = _cff(yt)
        if doc is None:
            return _fl(tid, "invalid", "BAD_CFF_YAML")
        iss = []
        if doc.get("cff-version") != "1.2.0":
            iss.append("BAD_CFF_VERSION")
        if not doc.get("message"):
            iss.append("MISSING_MESSAGE")
        ti = doc.get("title", "")
        if not ti:
            iss.append("MISSING_TITLE")
        au = doc.get("authors") if isinstance(doc.get("authors"), list) and doc.get("authors") else []
        if not au:
            iss.append("MISSING_AUTHORS")
        ca, ba = [], []
        for idx, a in enumerate(au):
            fm, gv = a.get("family-names", ""), a.get("given-names", "")
            if not fm or not gv:
                iss.append(f"BAD_AUTHOR:{idx}")
            else:
                ca.append({"family": fm, "given": gv})
                ba.append(f"{fm}, {gv}")
            oc = a.get("orcid")
            if oc is not None:
                om = OURL.match(oc)
                if not om or not _orc_ok(om.group(1)):
                    iss.append(f"BAD_ORCID:{idx}")
        dr, yr = doc.get("date-released"), None
        if dr is not None:
            if not _iso_d(dr):
                iss.append("BAD_DATE_RELEASED")
            else:
                yr = int(dr[:4])
        if doc.get("license") is not None and doc["license"] not in SPDX:
            iss.append("UNSUPPORTED_SPDX_LICENSE")
        doi = doc.get("doi")
        if doi is not None and not DOIP.match(doi):
            iss.append("BAD_DOI")
        iss.sort()
        bib = csl = None
        if not iss:
            kb = (re.sub(r"[^a-z0-9]", "", ca[0]["family"].lower()) or "software") + (str(yr) if yr else "")
            fs = [f"  author = {{{' and '.join(_bib(x) for x in ba)}}}", f"  title = {{{_bib(ti)}}}"]
            if yr is not None:
                fs.append(f"  year = {{{yr}}}")
            if doc.get("version"):
                fs.append(f"  version = {{{_bib(doc['version'])}}}")
            if doi:
                fs.append(f"  doi = {{{_bib(doi)}}}")
            bib = f"@software{{{kb},\n" + ",\n".join(fs) + "\n}"
            csl = {"author": ca, "id": kb, "title": ti, "type": "software"}
            if yr is not None:
                csl["issued"] = {"date-parts": [[yr, int(dr[5:7]), int(dr[8:10])]]}
            if doi:
                csl["DOI"] = doi
        return {"bibtex": bib, "compliant": not iss, "csl_json": csl, "issues": iss, "status": "valid", "task_id": tid}

    if tid == "std-dublin-core-oai-dc-lint":
        sp = obj.get("dc_xml")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        xt = sp.get("xml_text")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fl(tid, "needs_more_data", "EMPTY_DC_XML")
        if not isinstance(xt, str):
            return _fl(tid, "invalid", "BAD_DC_XML")
        rt = _xp(xt)
        if rt is None or not _metadata(rt, "dc"):
            return _fl(tid, "invalid", "BAD_DC_XML")
        if rt["tag"].split(":")[-1] not in ("dc", "qualifieddc", "metadata"):
            return _fl(tid, "invalid", "BAD_DC_ROOT")
        if not rt["children"]:
            return _fl(tid, "needs_more_data", "EMPTY_DC_XML")
        iss, ec, lg, ids = [], {}, set(), []
        for c in rt["children"]:
            tg = c["tag"]
            pf, lc = tg.split(":", 1) if ":" in tg else ("", tg)
            if pf == "dc":
                if lc not in DC15:
                    iss.append(f"UNKNOWN_DC_ELEMENT:{lc}")
            elif pf == "dcterms":
                if lc not in DCT:
                    iss.append(f"UNKNOWN_DCTERMS_ELEMENT:{lc}")
            else:
                iss.append(f"UNPREFIXED_OR_BAD_NS:{tg}")
            ec[tg] = ec.get(tg, 0) + 1
            xl = c["attrs"].get("xml:lang")
            if xl is not None:
                if not BCP.match(xl):
                    iss.append(f"BAD_XML_LANG:{xl}")
                else:
                    lg.add(xl)
            vl = c["text"].strip()
            if not vl:
                iss.append(f"EMPTY_ELEMENT:{tg}")
                continue
            if lc in ("date", "created", "issued", "modified", "available", "valid") and not _w3c(vl):
                iss.append(f"BAD_W3CDTF:{vl}")
            if lc == "identifier":
                ids.append(vl)
                if not _uri(vl):
                    iss.append(f"NON_URI_IDENTIFIER:{vl}")
        if not any(k.endswith(":title") for k in ec):
            iss.append("MISSING_TITLE")
        iss.sort()
        return {"compliant": not iss, "element_counts": dict(sorted(ec.items())), "identifiers": sorted(ids), "issues": iss, "languages": sorted(lg), "status": "valid", "task_id": tid}

    if tid == "std-datacite-schema45-xml-lint":
        sp = obj.get("datacite_xml")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        xt = sp.get("xml_text")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fl(tid, "needs_more_data", "EMPTY_DATACITE")
        if not isinstance(xt, str):
            return _fl(tid, "invalid", "BAD_DATACITE")
        rt = _xp(xt)
        if rt is None or not _metadata(rt, "datacite"):
            return _fl(tid, "invalid", "BAD_XML")
        if rt["tag"].split(":")[-1] != "resource":
            return _fl(tid, "invalid", "BAD_DATACITE_ROOT")
        def fn(nd, nm):
            return [c for c in nd["children"] if c["tag"].split(":")[-1] == nm]
        iss, doi = [], None
        ids = fn(rt, "identifier")
        if len(ids) != 1 or ids[0]["attrs"].get("identifierType") != "DOI":
            iss.append("MISSING_OR_BAD_DOI_IDENTIFIER")
        else:
            dv = ids[0]["text"].strip()
            if not DOIP.match(dv):
                iss.append("INVALID_DOI_SYNTAX")
            else:
                doi = dv
        tw = fn(rt, "titles")
        if len(tw) > 1:
            return _fl(tid, "invalid", "DUPLICATE_ELEMENT")
        if not (tw and [c["text"].strip() for c in fn(tw[0], "title") if c["text"].strip()]):
            iss.append("MISSING_TITLE")
        pb = fn(rt, "publisher")
        if len(pb) > 1:
            return _fl(tid, "invalid", "DUPLICATE_ELEMENT")
        if not pb or not pb[0]["text"].strip():
            iss.append("MISSING_PUBLISHER")
        py, pyr = fn(rt, "publicationYear"), None
        if len(py) != 1 or py[0]["text"].strip() == "0000" or not re.fullmatch(r"[0-9]{4}", py[0]["text"].strip()):
            iss.append("BAD_PUBLICATION_YEAR")
        else:
            pyr = int(py[0]["text"].strip())
        rte, rtg = fn(rt, "resourceType"), None
        if len(rte) != 1:
            iss.append("MISSING_RESOURCE_TYPE")
        else:
            rtg = rte[0]["attrs"].get("resourceTypeGeneral")
            if rtg not in RTG:
                iss.append("BAD_RESOURCE_TYPE_GENERAL")
        cw = fn(rt, "creators")
        if len(cw) > 1:
            return _fl(tid, "invalid", "DUPLICATE_ELEMENT")
        crs = fn(cw[0], "creator") if cw else []
        if not crs:
            iss.append("MISSING_CREATORS")
        ocs, rrs = [], []
        for idx, cr in enumerate(crs):
            cn = fn(cr, "creatorName")
            if len(cn) != 1 or not cn[0]["text"].strip():
                iss.append(f"MISSING_CREATOR_NAME:{idx}")
            for ni in fn(cr, "nameIdentifier"):
                sc, vl = ni["attrs"].get("nameIdentifierScheme", "").upper(), ni["text"].strip()
                if sc == "ORCID":
                    m = OURL.match(vl) or ORAW.match(vl)
                    if not m or not _orc_ok(m.group(1)):
                        iss.append(f"BAD_ORCID:{idx}")
                    else:
                        ocs.append(m.group(1))
                elif sc == "ROR":
                    if not _ror(vl):
                        iss.append(f"BAD_ROR:{idx}")
                    else:
                        rrs.append(vl)
            for af in fn(cr, "affiliation"):
                if af["attrs"].get("affiliationIdentifierScheme", "").upper() == "ROR":
                    aid = af["attrs"].get("affiliationIdentifier", "").strip()
                    if not _ror(aid):
                        iss.append(f"BAD_AFFILIATION_ROR:{idx}")
                    else:
                        rrs.append(aid)
        iss.sort()
        return {"compliant": not iss, "creator_count": len(crs), "doi": doi, "issues": iss, "orcids": sorted(set(ocs)), "publication_year": pyr, "resource_type_general": rtg, "rors": sorted(set(rrs)), "status": "valid", "task_id": tid}

    if tid == "std-endnote-xml-to-bibtex":
        sp = obj.get("endnote_bib")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        xt = sp.get("xml_text")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fl(tid, "needs_more_data", "EMPTY_ENDNOTE")
        if not isinstance(xt, str):
            return _fl(tid, "invalid", "BAD_ENDNOTE")
        rt = _xp(xt)
        if rt is None or not _metadata(rt, "endnote"):
            return _fl(tid, "invalid", "BAD_XML")
        if rt["tag"] not in ("xml", "records"):
            return _fl(tid, "invalid", "BAD_ENDNOTE_ROOT")
        rcs = []
        def frec(nd):
            if nd["tag"] == "record":
                rcs.append(nd)
                return
            for c in nd["children"]:
                frec(c)
        frec(rt)
        if not rcs:
            return _fl(tid, "needs_more_data", "EMPTY_ENDNOTE")
        def fst(nd, nm):
            for c in nd["children"]:
                if c["tag"] == nm:
                    return c
                s = fst(c, nm)
                if s is not None:
                    return s
            return None
        def fal(nd, nm):
            o = []
            for c in nd["children"]:
                o.append(c) if c["tag"] == nm else o.extend(fal(c, nm))
            return o
        es, uk = [], set()
        for idx, rc in enumerate(rcs):
            for field in ("ref-type","title","year","secondary-title","volume","number","pages","publisher","electronic-resource-num","url","abstract"):
                if len(fal(rc, field)) > 1:
                    return _fl(tid, "invalid", "DUPLICATE_FIELD")
            if any(not _atxt(a).partition(",")[0].strip() for a in fal(rc, "author")):
                return _fl(tid, "invalid", "MISSING_AUTHOR")
            re_ = fst(rc, "ref-type")
            bt = ENMAP.get(re_["attrs"].get("name", "") if re_ else "")
            if bt is None:
                return _fl(tid, "invalid", "UNSUPPORTED_REF_TYPE")
            te = fst(rc, "title")
            ti = _atxt(te) if te else ""
            if not ti:
                return _fl(tid, "invalid", "MISSING_TITLE")
            aus = [_atxt(a) for a in fal(rc, "author") if _atxt(a)]
            if not aus:
                return _fl(tid, "invalid", "MISSING_AUTHOR")
            ye = fst(rc, "year")
            yr = _atxt(ye) if ye else ""
            if yr == "0000" or not re.fullmatch(r"[0-9]{4}", yr):
                return _fl(tid, "invalid", "BAD_YEAR")
            sn = re.sub(r"[^a-z0-9]", "", aus[0].split(",")[0].split()[-1].lower()) or f"ref{idx}"
            bk, k, sfx = f"{sn}{yr}", f"{sn}{yr}", 2
            while k in uk:
                k = f"{bk}_{sfx}"
                sfx += 1
            uk.add(k)
            fs = [f"  author = {{{' and '.join(_bib(a) for a in aus)}}}", f"  title = {{{_bib(ti)}}}", f"  year = {{{yr}}}"]
            se = fst(rc, "secondary-title")
            if se and _atxt(se):
                fs.append(f"  {'journal' if bt == 'article' else 'booktitle'} = {{{_bib(_atxt(se))}}}")
            for tg, bf in (("volume", "volume"), ("number", "number"), ("pages", "pages"), ("publisher", "publisher"), ("electronic-resource-num", "doi"), ("url", "url"), ("abstract", "abstract")):
                el = fst(rc, tg)
                if el and _atxt(el):
                    vl = re.sub(r"\s*(?:-+|\u2013)\s*", "--", _atxt(el)) if bf == "pages" else _atxt(el)
                    if bf == "doi" and not DOIP.fullmatch(vl):
                        return _fl(tid, "invalid", "BAD_DOI")
                    vl = _bib(vl)
                    fs.append(f"  {bf} = {{{vl}}}")
            es.append(f"@{bt}{{{k},\n" + ",\n".join(fs) + "\n}")
        return {"bibtex": "\n\n".join(es), "entry_count": len(es), "status": "valid", "task_id": tid}

    raise ValueError("unknown task")


def _infer(raw: str) -> str | None:
    try:
        d = _jl(raw)
    except Exception:
        return None
    return KEY_MAP.get(next(iter(d))) if isinstance(d, dict) and len(d) == 1 else None


def check_output(mode: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        got = _jl(output_text)
    except Exception:
        return False, "FIX: output must be valid JSON without duplicate keys."
    if not isinstance(got, dict):
        return False, "FIX: output must be a JSON object."
    raw = case.get("input", "")
    tid = _infer(raw)
    if tid is None:
        return False, "FIX: input payload does not match any supported Suite 39 task key."
    if mode == "runtime":
        want = _eval(tid, raw)
        if not _eq(got, want):
            return False, "FIX: rendered result does not match the input payload; verify task_id and copy the input JSON verbatim."
        return True, "PASS"
    if mode == "grade":
        want = _eval(tid, raw)
        exp = case.get("expected")
        if not _eq(got, want) or (exp is not None and not _eq(got, exp)):
            return False, "FIX: graded output does not match expected result."
        return True, "PASS"
    return False, "FIX: unknown check mode."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
