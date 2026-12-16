from __future__ import annotations

import argparse
import json
import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "bin_sym": "std-elf-macho-symbol-table-extract",
    "snmp_mib": "std-snmp-mib-oid-tree-extract",
    "ipfix_ie": "std-netflow-ipfix-ie-map",
    "iso286": "std-iso286-shaft-hole-fits",
    "iso3166_2": "std-iso3166-2-subdivision-lint",
}

UNIFORM_RUNTIME_FIX = (
    "FIX: Return only task_id and input. Copy the original object exactly into input. "
    "An empty list is a value. Keep its field name, colon and [] inside the same braces. "
    "Never replace an object containing an empty list with {} or []."
)

_MAX_IPFIX_DATA_RECORD = 65515
_IANA_IE: dict[int, tuple[str, str, int, bool]] = {
    1: ("octetDeltaCount", "unsigned64", 8, True),
    2: ("packetDeltaCount", "unsigned64", 8, True),
    4: ("protocolIdentifier", "unsigned8", 1, False),
    5: ("ipClassOfService", "unsigned8", 1, False),
    6: ("tcpControlBits", "unsigned16", 2, True),
    7: ("sourceTransportPort", "unsigned16", 2, True),
    8: ("sourceIPv4Address", "ipv4Address", 4, False),
    9: ("sourceIPv4PrefixLength", "unsigned8", 1, False),
    10: ("ingressInterface", "unsigned32", 4, True),
    11: ("destinationTransportPort", "unsigned16", 2, True),
    12: ("destinationIPv4Address", "ipv4Address", 4, False),
    13: ("destinationIPv4PrefixLength", "unsigned8", 1, False),
    14: ("egressInterface", "unsigned32", 4, True),
    15: ("ipNextHopIPv4Address", "ipv4Address", 4, False),
    16: ("bgpSourceAsNumber", "unsigned32", 4, True),
    17: ("bgpDestinationAsNumber", "unsigned32", 4, True),
    21: ("flowEndSysUpTime", "unsigned32", 4, True),
    22: ("flowStartSysUpTime", "unsigned32", 4, True),
    27: ("sourceIPv6Address", "ipv6Address", 16, False),
    28: ("destinationIPv6Address", "ipv6Address", 16, False),
    29: ("sourceIPv6PrefixLength", "unsigned8", 1, False),
    30: ("destinationIPv6PrefixLength", "unsigned8", 1, False),
    32: ("icmpTypeCodeIPv4", "unsigned16", 2, True),
    56: ("sourceMacAddress", "macAddress", 6, False),
    57: ("postDestinationMacAddress", "macAddress", 6, False),
    58: ("vlanId", "unsigned16", 2, True),
    60: ("ipVersion", "unsigned8", 1, False),
    61: ("flowDirection", "unsigned8", 1, False),
    82: ("interfaceName", "string", 65535, False),
    136: ("flowEndReason", "unsigned8", 1, False),
    150: ("flowStartSeconds", "dateTimeSeconds", 4, False),
    151: ("flowEndSeconds", "dateTimeSeconds", 4, False),
    152: ("flowStartMilliseconds", "dateTimeMilliseconds", 8, False),
    153: ("flowEndMilliseconds", "dateTimeMilliseconds", 8, False),
    154: ("flowStartMicroseconds", "dateTimeMicroseconds", 8, False),
    155: ("flowEndMicroseconds", "dateTimeMicroseconds", 8, False),
}

_SMIV2_ROOTS: dict[str, tuple[int, ...]] = {
    "itu-t": (0,),
    "iso": (1,), "org": (1, 3), "dod": (1, 3, 6), "internet": (1, 3, 6, 1),
    "directory": (1, 3, 6, 1, 1), "mgmt": (1, 3, 6, 1, 2), "mib-2": (1, 3, 6, 1, 2, 1),
    "experimental": (1, 3, 6, 1, 3), "private": (1, 3, 6, 1, 4), "enterprises": (1, 3, 6, 1, 4, 1),
    "snmpV2": (1, 3, 6, 1, 6), "snmpModules": (1, 3, 6, 1, 6, 3),
}

_ISO_BANDS = (
    (Decimal("3"), Decimal("6"), 8, 12, 18, -10, -4, 1, 4, 8, 12),
    (Decimal("6"), Decimal("10"), 9, 15, 22, -13, -5, 1, 6, 10, 15),
    (Decimal("10"), Decimal("18"), 11, 18, 27, -16, -6, 1, 7, 12, 18),
    (Decimal("18"), Decimal("30"), 13, 21, 33, -20, -7, 2, 8, 15, 22),
    (Decimal("30"), Decimal("50"), 16, 25, 39, -25, -9, 2, 9, 17, 26),
    (Decimal("50"), Decimal("80"), 19, 30, 46, -30, -10, 2, 11, 20, 32),
    (Decimal("80"), Decimal("120"), 22, 35, 54, -36, -12, 3, 13, 23, 37),
)

_SUBDIV_REF: dict[str, dict[str, tuple[str, str]]] = {
    "US": {
        "AL": ("Alabama", "State"), "AK": ("Alaska", "State"), "AZ": ("Arizona", "State"),
        "AR": ("Arkansas", "State"), "CA": ("California", "State"), "CO": ("Colorado", "State"),
        "CT": ("Connecticut", "State"), "DE": ("Delaware", "State"), "FL": ("Florida", "State"),
        "GA": ("Georgia", "State"), "HI": ("Hawaii", "State"), "ID": ("Idaho", "State"),
        "IL": ("Illinois", "State"), "IN": ("Indiana", "State"), "IA": ("Iowa", "State"),
        "KS": ("Kansas", "State"), "KY": ("Kentucky", "State"), "LA": ("Louisiana", "State"),
        "ME": ("Maine", "State"), "MD": ("Maryland", "State"), "MA": ("Massachusetts", "State"),
        "MI": ("Michigan", "State"), "MN": ("Minnesota", "State"), "MS": ("Mississippi", "State"),
        "MO": ("Missouri", "State"), "MT": ("Montana", "State"), "NE": ("Nebraska", "State"),
        "NV": ("Nevada", "State"), "NH": ("New Hampshire", "State"), "NJ": ("New Jersey", "State"),
        "NM": ("New Mexico", "State"), "NY": ("New York", "State"), "NC": ("North Carolina", "State"),
        "ND": ("North Dakota", "State"), "OH": ("Ohio", "State"), "OK": ("Oklahoma", "State"),
        "OR": ("Oregon", "State"), "PA": ("Pennsylvania", "State"), "RI": ("Rhode Island", "State"),
        "SC": ("South Carolina", "State"), "SD": ("South Dakota", "State"), "TN": ("Tennessee", "State"),
        "TX": ("Texas", "State"), "UT": ("Utah", "State"), "VT": ("Vermont", "State"),
        "VA": ("Virginia", "State"), "WA": ("Washington", "State"), "WV": ("West Virginia", "State"),
        "WI": ("Wisconsin", "State"), "WY": ("Wyoming", "State"),
        "DC": ("District of Columbia", "District"),
        "AS": ("American Samoa", "Outlying area"), "GU": ("Guam", "Outlying area"),
        "MP": ("Northern Mariana Islands", "Outlying area"), "PR": ("Puerto Rico", "Outlying area"),
        "UM": ("United States Minor Outlying Islands", "Outlying area"), "VI": ("Virgin Islands, U.S.", "Outlying area"),
    },
    "CA": {
        "AB": ("Alberta", "Province"), "BC": ("British Columbia", "Province"), "MB": ("Manitoba", "Province"),
        "NB": ("New Brunswick", "Province"), "NL": ("Newfoundland and Labrador", "Province"), "NS": ("Nova Scotia", "Province"),
        "ON": ("Ontario", "Province"), "PE": ("Prince Edward Island", "Province"), "QC": ("Quebec", "Province"),
        "SK": ("Saskatchewan", "Province"),
        "NT": ("Northwest Territories", "Territory"), "NU": ("Nunavut", "Territory"), "YT": ("Yukon", "Territory"),
    },
    "AU": {
        "NSW": ("New South Wales", "State"), "QLD": ("Queensland", "State"), "SA": ("South Australia", "State"),
        "TAS": ("Tasmania", "State"), "VIC": ("Victoria", "State"), "WA": ("Western Australia", "State"),
        "ACT": ("Australian Capital Territory", "Territory"), "NT": ("Northern Territory", "Territory"),
    },
    "DE": {
        "BB": ("Brandenburg", "Land"), "BE": ("Berlin", "Land"), "BW": ("Baden-Wuerttemberg", "Land"),
        "BY": ("Bayern", "Land"), "HB": ("Bremen", "Land"), "HE": ("Hessen", "Land"),
        "HH": ("Hamburg", "Land"), "MV": ("Mecklenburg-Vorpommern", "Land"), "NI": ("Niedersachsen", "Land"),
        "NW": ("Nordrhein-Westfalen", "Land"), "RP": ("Rheinland-Pfalz", "Land"), "SH": ("Schleswig-Holstein", "Land"),
        "SL": ("Saarland", "Land"), "SN": ("Sachsen", "Land"), "ST": ("Sachsen-Anhalt", "Land"),
        "TH": ("Thueringen", "Land"),
    },
    "GB": {
        "ENG": ("England", "Country"), "NIR": ("Northern Ireland", "Province"),
        "SCT": ("Scotland", "Country"), "WLS": ("Wales", "Country"),
    },
    "JP": {
        "01": ("Hokkaido", "Prefecture"), "02": ("Aomori", "Prefecture"), "03": ("Iwate", "Prefecture"),
        "04": ("Miyagi", "Prefecture"), "05": ("Akita", "Prefecture"), "06": ("Yamagata", "Prefecture"),
        "07": ("Fukushima", "Prefecture"), "08": ("Ibaraki", "Prefecture"), "09": ("Tochigi", "Prefecture"),
        "10": ("Gunma", "Prefecture"), "11": ("Saitama", "Prefecture"), "12": ("Chiba", "Prefecture"),
        "13": ("Tokyo", "Prefecture"), "14": ("Kanagawa", "Prefecture"), "15": ("Niigata", "Prefecture"),
        "16": ("Toyama", "Prefecture"), "17": ("Ishikawa", "Prefecture"), "18": ("Fukui", "Prefecture"),
        "19": ("Yamanashi", "Prefecture"), "20": ("Nagano", "Prefecture"), "21": ("Gifu", "Prefecture"),
        "22": ("Shizuoka", "Prefecture"), "23": ("Aichi", "Prefecture"), "24": ("Mie", "Prefecture"),
        "25": ("Shiga", "Prefecture"), "26": ("Kyoto", "Prefecture"), "27": ("Osaka", "Prefecture"),
        "28": ("Hyogo", "Prefecture"), "29": ("Nara", "Prefecture"), "30": ("Wakayama", "Prefecture"),
        "31": ("Tottori", "Prefecture"), "32": ("Shimane", "Prefecture"), "33": ("Okayama", "Prefecture"),
        "34": ("Hiroshima", "Prefecture"), "35": ("Yamaguchi", "Prefecture"), "36": ("Tokushima", "Prefecture"),
        "37": ("Kagawa", "Prefecture"), "38": ("Ehime", "Prefecture"), "39": ("Kochi", "Prefecture"),
        "40": ("Fukuoka", "Prefecture"), "41": ("Saga", "Prefecture"), "42": ("Nagasaki", "Prefecture"),
        "43": ("Kumamoto", "Prefecture"), "44": ("Oita", "Prefecture"), "45": ("Miyazaki", "Prefecture"),
        "46": ("Kagoshima", "Prefecture"), "47": ("Okinawa", "Prefecture"),
    },
}


def _ban_const(tok: str) -> Any:
    raise ValueError(f"Non-finite constant: {tok}")


def _ban_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"Duplicate key: {k}")
        d[k] = v
    return d


def _ensure_finite(v: Any) -> None:
    if isinstance(v, float) and not math.isfinite(v):
        raise ValueError("Non-finite float")
    if isinstance(v, dict):
        for x in v.values():
            _ensure_finite(x)
    elif isinstance(v, list):
        for x in v:
            _ensure_finite(x)


def _loads_strict(raw: str) -> Any:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Empty JSON")
    obj = json.loads(raw, parse_constant=_ban_const, object_pairs_hook=_ban_dups)
    _ensure_finite(obj)
    return obj


def _eq_typed(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_typed(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_typed(x, y) for x, y in zip(a, b))
    return a == b


def _num_dec(v: Any) -> Decimal | None:
    if type(v) is int:
        return None if v.bit_length() > 350 else Decimal(v)
    if type(v) is float and math.isfinite(v):
        try:
            return Decimal(str(v))
        except InvalidOperation:
            return None
    return None


def _as_num(d: Decimal) -> int | float:
    return int(d) if d == d.to_integral_value() else float(d)


def _ascii_doc(s: Any) -> bool:
    return isinstance(s, str) and s.isascii() and all(c in "\n\r\t" or (32 <= ord(c) <= 126) for c in s)


def _collapse_abs(p: str) -> str:
    segs: list[str] = []
    for part in p.split("/"):
        if not part or part == ".":
            continue
        if part == "..":
            if segs:
                segs.pop()
        else:
            segs.append(part)
    return "/" + "/".join(segs)


def _collapse_tok(p: str, head: str) -> str:
    rest = p[len(head):]
    if not rest:
        return head
    segs: list[str] = []
    for part in rest.split("/"):
        if not part or part == ".":
            continue
        if part == ".." and segs and segs[-1] != "..":
            segs.pop()
        else:
            segs.append(part)
    return head + ("/" + "/".join(segs) if segs else "")


def _verify_bin_sym(spec: Any, out: dict[str, Any]) -> bool:
    keys = {"task_id", "status", "binary_format", "total_symbols", "defined_global", "defined_local", "undefined", "weak", "rpaths", "errors"}
    if set(out) != keys or out["task_id"] != "std-elf-macho-symbol-table-extract":
        return False
    if not isinstance(spec, dict) or set(spec) != {"binary_format", "nm_text", "rpaths"}:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "binary_format": None, "total_symbols": 0, "defined_global": 0, "defined_local": 0, "undefined": 0, "weak": 0, "rpaths": [], "errors": ["BAD_SPEC"]})
    bfmt, nm_text, rpaths = spec["binary_format"], spec["nm_text"], spec["rpaths"]
    if not isinstance(nm_text, str) or not nm_text.strip():
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "binary_format": None, "total_symbols": 0, "defined_global": 0, "defined_local": 0, "undefined": 0, "weak": 0, "rpaths": [], "errors": ["EMPTY_SYMBOLS"]})

    errs: set[str] = set()
    if not isinstance(bfmt, str) or bfmt not in ("elf", "macho"):
        errs.add("INVALID_BINARY_FORMAT")
    if not _ascii_doc(nm_text):
        errs.add("INVALID_ENCODING")

    glob_t, loc_t, und_t, wk_t = set("TDBRACSWV"), set("tdbrs"), set("Uwv"), set("WwVv")
    all_t = glob_t | loc_t | und_t
    hex_p = re.compile(r"^[0-9a-fA-F]{1,16}$")
    sym_p = re.compile(r"^[A-Za-z0-9_.$@:+-]{1,256}$")
    tot = dg = dl = un = wk = 0
    strong_g: set[str] = set()
    if _ascii_doc(nm_text):
        for ln in nm_text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            s = ln.strip()
            if not s:
                continue
            toks = s.split()
            if not (2 <= len(toks) <= 4) or not sym_p.fullmatch(toks[0]):
                errs.add("INVALID_NM_LINE")
                continue
            if len(toks[1]) != 1 or toks[1] not in all_t:
                errs.add("INVALID_SYMBOL_TYPE")
                continue
            if any(not hex_p.fullmatch(x) for x in toks[2:]):
                errs.add("INVALID_NM_LINE")
                continue
            if toks[1] in und_t:
                if any(int(x, 16) != 0 for x in toks[2:]):
                    errs.add("INVALID_UNDEFINED_ADDR")
                    continue
            else:
                if len(toks) < 3:
                    errs.add("MISSING_SYMBOL_ADDR")
                    continue
            tot += 1
            if toks[1] in wk_t:
                wk += 1
            if toks[1] in und_t:
                un += 1
            elif toks[1] in glob_t:
                dg += 1
                if toks[1] not in wk_t:
                    if toks[0] in strong_g:
                        errs.add("DUPLICATE_GLOBAL_SYMBOL")
                    strong_g.add(toks[0])
            else:
                dl += 1

    rps_out: list[str] = []
    seen_norm: set[str] = set()
    if not isinstance(rpaths, list):
        errs.add("INVALID_RPATHS")
    else:
        for rp in rpaths:
            if not isinstance(rp, str) or not rp.isascii() or any(ord(c) < 32 or ord(c) > 126 for c in rp) or ":" in rp:
                errs.add("INVALID_RPATHS")
                continue
            if not rp.strip():
                errs.add("EMPTY_RPATH")
                continue
            if rp != rp.strip():
                errs.add("INVALID_RPATHS")
                continue
            original = rp
            token, sep, suffix = rp.partition("/")
            if token == "${ORIGIN}":
                rp = "$ORIGIN" + sep + suffix
            nk = rp
            if rp.startswith("$ORIGIN"):
                if bfmt == "macho":
                    errs.add("WRONG_FORMAT_RPATH_TOKEN")
                elif rp != "$ORIGIN" and not rp.startswith("$ORIGIN/"):
                    errs.add("RELATIVE_RPATH")
                else:
                    nk = _collapse_tok(rp, "$ORIGIN")
            elif rp.startswith(("@rpath", "@loader_path", "@executable_path")):
                mp = next((p for p in ("@rpath", "@loader_path", "@executable_path") if rp == p or rp.startswith(p + "/")), None)
                if bfmt == "elf":
                    errs.add("WRONG_FORMAT_RPATH_TOKEN")
                elif mp is None:
                    errs.add("RELATIVE_RPATH")
                else:
                    nk = _collapse_tok(rp, mp)
            elif rp.startswith("/"):
                nk = _collapse_abs(rp)
                if nk in ("/tmp", "/var/tmp", "/dev/shm") or nk.startswith(("/tmp/", "/var/tmp/", "/dev/shm/")):
                    errs.add("TMP_RPATH")
            else:
                errs.add("RELATIVE_RPATH")
            if nk in seen_norm:
                errs.add("DUPLICATE_RPATH")
                continue
            seen_norm.add(nk)
            rps_out.append(original)

    if errs:
        return _eq_typed(out, {
            "task_id": out["task_id"], "status": "invalid",
            "binary_format": bfmt if isinstance(bfmt, str) and bfmt in ("elf", "macho") else None,
            "total_symbols": 0, "defined_global": 0, "defined_local": 0,
            "undefined": 0, "weak": 0, "rpaths": [], "errors": sorted(errs),
        })
    if dg + dl + un != tot:
        return False
    return _eq_typed(out, {
        "task_id": out["task_id"], "status": "valid", "binary_format": bfmt,
        "total_symbols": tot, "defined_global": dg, "defined_local": dl,
        "undefined": un, "weak": wk, "rpaths": rps_out, "errors": [],
    })


def _strip_comments_respecting_quotes(raw: str) -> str:
    txt = raw.replace("\r\n", "\n").replace("\r", "\n")
    buf: list[str] = []
    quoted = False
    idx = 0
    total = len(txt)
    while idx < total:
        c = txt[idx]
        if c == '"':
            quoted = not quoted
            buf.append(c)
            idx += 1
        elif not quoted and idx + 1 < total and txt[idx:idx + 2] == "--":
            nl = txt.find("\n", idx)
            if nl == -1:
                break
            idx = nl
        else:
            buf.append(c)
            idx += 1
    return "".join(buf)


def _verify_snmp_mib(spec: Any, out: dict[str, Any]) -> bool:
    keys = {"task_id", "status", "module", "node_count", "nodes", "errors"}
    if set(out) != keys or out["task_id"] != "std-snmp-mib-oid-tree-extract":
        return False
    if not isinstance(spec, dict) or set(spec) != {"mib_text"}:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "module": None, "node_count": 0, "nodes": [], "errors": ["BAD_SPEC"]})
    raw = spec["mib_text"]
    if not isinstance(raw, str) or not raw.strip():
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "module": None, "node_count": 0, "nodes": [], "errors": ["EMPTY_MIB"]})
    if not _ascii_doc(raw):
        return _eq_typed(out, {"task_id": out["task_id"], "status": "invalid", "module": None, "node_count": 0, "nodes": [], "errors": ["INVALID_ENCODING"]})

    stripped = _strip_comments_respecting_quotes(raw).strip()
    errs: set[str] = set()
    m = re.match(r"^([A-Za-z0-9-]+)\s+DEFINITIONS\s*::=\s*BEGIN\b(.*)$", stripped, re.DOTALL)
    if not m:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "invalid", "module": None, "node_count": 0, "nodes": [], "errors": ["INVALID_MIB_ENVELOPE"]})
    mod = m.group(1)
    mod_ok = bool(re.fullmatch(r"^[A-Z][A-Za-z0-9-]{0,63}$", mod)) and not mod.endswith("-") and "--" not in mod
    if not mod_ok:
        errs.add("INVALID_MODULE_NAME")
    rest = m.group(2).strip()
    if not re.search(r"(?:^|\s)END$", rest):
        errs.add("INVALID_MIB_ENVELOPE")
        return _eq_typed(out, {"task_id": out["task_id"], "status": "invalid", "module": mod if mod_ok else None, "node_count": 0, "nodes": [], "errors": sorted(errs)})
    body = re.sub(r"(?:^|\s)END$", "", rest).strip()

    if re.match(r"^IMPORTS\b", body):
        mi = re.match(r"^IMPORTS\b([^;]*);", body, re.DOTALL)
        if not mi:
            errs.add("UNPARSEABLE_DECLARATION")
            body = ""
        else:
            body = body[mi.end():].strip()

    syn_ok = {"Integer32", "Unsigned32", "Counter32", "Counter64", "Gauge32", "TimeTicks", "IpAddress", "OCTET STRING", "OBJECT IDENTIFIER", "DisplayString", "TruthValue"}
    acc_ok = {"not-accessible", "accessible-for-notify", "read-only", "read-write", "read-create"}
    st_ok = {"current", "deprecated", "obsolete"}
    ident_p = re.compile(r"^[a-z][A-Za-z0-9-]{0,63}$")
    sub_p = re.compile(r"^(?:0|[1-9][0-9]{0,9})$")
    qs = r'"[^"]*"'
    obj_p = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s+OBJECT-TYPE\s+SYNTAX\s+([A-Za-z0-9]+(?:\s+[A-Za-z0-9]+)?)\s+MAX-ACCESS\s+([a-z-]+)\s+STATUS\s+([a-z]+)(?:\s+DESCRIPTION\s+" + qs + r")?\s*::=\s*\{([^{}]+)\}", re.DOTALL)
    mod_p = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s+MODULE-IDENTITY\s+LAST-UPDATED\s+" + qs + r"\s+ORGANIZATION\s+" + qs + r"\s+CONTACT-INFO\s+" + qs + r"\s+DESCRIPTION\s+" + qs + r"\s+(?:REVISION\s+" + qs + r"\s+DESCRIPTION\s+" + qs + r"\s+)*::=\s*\{([^{}]+)\}", re.DOTALL)
    not_p = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s+NOTIFICATION-TYPE\s+(?:OBJECTS\s*\{[^{}]+\}\s+)?STATUS\s+([a-z]+)\s+DESCRIPTION\s+" + qs + r"\s*::=\s*\{([^{}]+)\}", re.DOTALL)
    oid_p = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s+OBJECT\s+IDENTIFIER\s*::=\s*\{([^{}]+)\}", re.DOTALL)

    decls: list[tuple[str, str, str | None, str | None, str | None, list[str]]] = []
    pos = 0
    while pos < len(body):
        while pos < len(body) and body[pos].isspace():
            pos += 1
        if pos >= len(body):
            break
        mo = obj_p.match(body, pos)
        if mo:
            decls.append(("object_type", mo.group(1), " ".join(mo.group(2).split()), mo.group(3), mo.group(4), mo.group(5).strip().split()))
            pos = mo.end()
            continue
        mm = mod_p.match(body, pos)
        if mm:
            decls.append(("module_identity", mm.group(1), None, None, None, mm.group(2).strip().split()))
            pos = mm.end()
            continue
        mn = not_p.match(body, pos)
        if mn:
            decls.append(("notification_type", mn.group(1), None, None, mn.group(2), mn.group(3).strip().split()))
            pos = mn.end()
            continue
        mi = oid_p.match(body, pos)
        if mi:
            decls.append(("identifier", mi.group(1), None, None, None, mi.group(2).strip().split()))
            pos = mi.end()
            continue
        errs.add("UNPARSEABLE_DECLARATION")
        break

    if not decls and not errs:
        errs.add("NO_DECLARATIONS")

    table: dict[str, tuple[str, str | None, str | None, str | None, str, tuple[int, ...]]] = {}
    seen_sym: set[str] = set()
    for kind, nm, syn, acc, st, arcs in decls:
        if not ident_p.fullmatch(nm) or nm.endswith("-") or "--" in nm:
            errs.add("INVALID_SYMBOL_NAME")
            continue
        if nm in seen_sym or nm in _SMIV2_ROOTS:
            errs.add("DUPLICATE_SYMBOL")
            continue
        seen_sym.add(nm)
        if kind == "object_type":
            if syn not in syn_ok:
                errs.add("UNSUPPORTED_SYNTAX")
            if acc not in acc_ok:
                errs.add("INVALID_MAX_ACCESS")
            if st not in st_ok:
                errs.add("INVALID_STATUS")
        elif kind == "notification_type":
            if st not in st_ok:
                errs.add("INVALID_STATUS")
        if len(arcs) < 2:
            errs.add("INVALID_OID_ASSIGNMENT")
            continue
        par = arcs[0]
        if not ident_p.fullmatch(par) or par.endswith("-") or "--" in par:
            errs.add("INVALID_SUBID")
            continue
        nums: list[int] = []
        ok_sub = True
        for a in arcs[1:]:
            if not sub_p.fullmatch(a) or int(a) > 0xFFFFFFFF:
                ok_sub = False
                break
            nums.append(int(a))
        if not ok_sub:
            errs.add("INVALID_SUBID")
            continue
        table[nm] = (kind, syn, acc, st, par, tuple(nums))

    memo: dict[str, tuple[int, ...]] = dict(_SMIV2_ROOTS)

    # Follow parents iteratively. Cache both successful paths and failures.
    failed: set[str] = set()
    for start in table:
        path: dict[str, None] = {}
        cur = start
        while cur not in memo and cur not in failed:
            if cur in path:
                errs.add("OID_CYCLE")
                break
            if cur not in table:
                errs.add("UNRESOLVED_PARENT")
                break
            path[cur] = None
            cur = table[cur][4]
        if cur not in memo:
            failed.update(path)
            continue
        prefix = memo[cur]
        for child in reversed(path):
            prefix += table[child][5][:129 - len(prefix)]
            memo[child] = prefix

    used_oids = set(_SMIV2_ROOTS.values())
    for nm in table:
        if nm in memo:
            oid_t = memo[nm]
            if len(oid_t) >= 2 and oid_t[0] in (0, 1) and oid_t[1] > 39:
                errs.add("INVALID_SECOND_ARC")
            if len(oid_t) > 128:
                errs.add("OID_TOO_LONG")
                continue
            if oid_t in used_oids:
                errs.add("DUPLICATE_OID")
            used_oids.add(oid_t)

    if errs:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "invalid", "module": mod if mod_ok else None, "node_count": 0, "nodes": [], "errors": sorted(errs)})

    nodes_exp = [
        {"name": nm, "oid": ".".join(str(x) for x in memo[nm]), "kind": table[nm][0], "syntax": table[nm][1], "max_access": table[nm][2], "status": table[nm][3]}
        for nm in sorted(table, key=lambda k: memo[k])
    ]
    return _eq_typed(out, {"task_id": out["task_id"], "status": "valid", "module": mod, "node_count": len(nodes_exp), "nodes": nodes_exp, "errors": []})


def _verify_ipfix(spec: Any, out: dict[str, Any]) -> bool:
    keys = {"task_id", "status", "template_id", "fields", "fixed_bytes", "has_variable_length", "errors"}
    if set(out) != keys or out["task_id"] != "std-netflow-ipfix-ie-map":
        return False
    if not isinstance(spec, dict) or set(spec) != {"template_id", "fields"}:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "template_id": None, "fields": [], "fixed_bytes": 0, "has_variable_length": False, "errors": ["BAD_SPEC"]})
    tid_n, flds = spec["template_id"], spec["fields"]
    if not isinstance(flds, list) or not flds:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "template_id": None, "fields": [], "fixed_bytes": 0, "has_variable_length": False, "errors": ["EMPTY_FIELDS"]})

    errs: set[str] = set()
    tid_ok = type(tid_n) is int and 256 <= tid_n <= 65535
    if not tid_ok:
        errs.add("INVALID_TEMPLATE_ID")

    res_f: list[dict[str, Any]] = []
    fbytes = 0
    var_n = 0
    tmpl_bytes = 0
    for f in flds:
        if not isinstance(f, dict) or not {"ie_id", "length"}.issubset(f) or not set(f).issubset({"ie_id", "length", "enterprise_id"}):
            errs.add("INVALID_FIELD_SPEC")
            continue
        ie, ln = f["ie_id"], f["length"]
        pen = f.get("enterprise_id")
        if pen is not None:
            if type(pen) is not int or not (1 <= pen <= 0xFFFFFFFF):
                errs.add("INVALID_ENTERPRISE_ID")
                continue
            if type(ie) is not int or not (1 <= ie <= 32767):
                errs.add("INVALID_IE_ID")
                continue
            if type(ln) is not int or not (1 <= ln <= 65535):
                errs.add("INVALID_FIELD_LENGTH")
                continue
            tmpl_bytes += 8
            vl = ln == 65535
            if vl:
                var_n += 1
            else:
                fbytes += ln
            res_f.append({"ie_id": ie, "enterprise_id": pen, "name": f"pen-{pen}/ie-{ie}", "data_type": "octetArray", "canonical_size": ln, "encoded_length": ln, "reduced_size": False, "variable_length": vl})
            continue
        if type(ie) is not int or not (1 <= ie <= 65535):
            errs.add("INVALID_IE_ID")
            continue
        if ie >= 32768:
            errs.add("UNSUPPORTED_ENTERPRISE_IE")
            continue
        if ie not in _IANA_IE:
            errs.add("UNKNOWN_IE_ID")
            continue
        if type(ln) is not int or not (1 <= ln <= 65535):
            errs.add("INVALID_FIELD_LENGTH")
            continue
        tmpl_bytes += 4
        nm, dt, cs, red_ok = _IANA_IE[ie]
        if dt == "string":
            vl = ln == 65535
            rd = False
            if vl:
                var_n += 1
            else:
                fbytes += ln
        else:
            vl = False
            if ln == 65535 or (ln != cs and not (red_ok and 1 <= ln < cs)):
                errs.add("INVALID_FIELD_LENGTH")
                continue
            rd = ln < cs
            fbytes += ln
        res_f.append({"ie_id": ie, "name": nm, "data_type": dt, "canonical_size": cs, "encoded_length": ln, "reduced_size": rd, "variable_length": vl})

    if fbytes + var_n > _MAX_IPFIX_DATA_RECORD:
        errs.add("RECORD_TOO_LARGE")
    if 24 + tmpl_bytes > 65535:
        errs.add("TEMPLATE_TOO_LARGE")

    if errs:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "invalid", "template_id": tid_n if tid_ok else None, "fields": [], "fixed_bytes": 0, "has_variable_length": False, "errors": sorted(errs)})
    return _eq_typed(out, {"task_id": out["task_id"], "status": "valid", "template_id": tid_n, "fields": res_f, "fixed_bytes": fbytes, "has_variable_length": var_n > 0, "errors": []})


def _verify_iso286(spec: Any, out: dict[str, Any]) -> bool:
    keys = {
        "task_id", "status", "nominal_mm", "fit",
        "hole_upper_um", "hole_lower_um", "shaft_upper_um", "shaft_lower_um",
        "min_clearance_um", "max_clearance_um", "fit_type", "errors",
    }
    if set(out) != keys or out["task_id"] != "std-iso286-shaft-hole-fits":
        return False
    empty_out = {
        "task_id": out["task_id"], "status": "needs_more_data", "nominal_mm": None, "fit": None,
        "hole_upper_um": None, "hole_lower_um": None, "shaft_upper_um": None, "shaft_lower_um": None,
        "min_clearance_um": None, "max_clearance_um": None, "fit_type": None, "errors": [],
    }
    if not isinstance(spec, dict) or set(spec) != {"nominal_mm", "fit"}:
        return _eq_typed(out, {**empty_out, "errors": ["BAD_SPEC"]})
    if spec["nominal_mm"] is None or spec["fit"] is None or (isinstance(spec["fit"], str) and not spec["fit"].strip()):
        return _eq_typed(out, {**empty_out, "errors": ["EMPTY_SPEC"]})

    errs: set[str] = set()
    nom = _num_dec(spec["nominal_mm"])
    band = None
    if nom is None or not (Decimal("3") < nom <= Decimal("120")):
        errs.add("DIAMETER_OUT_OF_RANGE")
    else:
        for row in _ISO_BANDS:
            if row[0] < nom <= row[1]:
                band = row
                break

    fit_s = spec["fit"]
    if not isinstance(fit_s, str) or not re.fullmatch(r"^(H[78])/(f7|g6|h6|js6|k6|m6|n6|p6)$", fit_s):
        errs.add("UNSUPPORTED_FIT")

    if errs or band is None:
        return _eq_typed(out, {**empty_out, "status": "invalid", "errors": sorted(errs)})

    _, _, it6, it7, it8, es_f, es_g, ei_k, ei_m, ei_n, ei_p = band
    h_tok, s_tok = fit_s.split("/")
    h_up = Decimal(it7 if h_tok == "H7" else it8)
    h_lo = Decimal("0")
    if s_tok == "f7":
        s_up, s_lo = Decimal(es_f), Decimal(es_f - it7)
    elif s_tok == "g6":
        s_up, s_lo = Decimal(es_g), Decimal(es_g - it6)
    elif s_tok == "h6":
        s_up, s_lo = Decimal("0"), Decimal(-it6)
    elif s_tok == "js6":
        s_up, s_lo = Decimal(it6) / Decimal("2"), -Decimal(it6) / Decimal("2")
    else:
        ei_val = {"k6": ei_k, "m6": ei_m, "n6": ei_n, "p6": ei_p}[s_tok]
        s_lo, s_up = Decimal(ei_val), Decimal(ei_val + it6)

    mn_c = h_lo - s_up
    mx_c = h_up - s_lo
    ft = "clearance" if mn_c >= 0 else ("interference" if mx_c <= 0 else "transition")
    return _eq_typed(out, {
        "task_id": out["task_id"], "status": "valid",
        "nominal_mm": _as_num(nom), "fit": fit_s,
        "hole_upper_um": _as_num(h_up), "hole_lower_um": _as_num(h_lo),
        "shaft_upper_um": _as_num(s_up), "shaft_lower_um": _as_num(s_lo),
        "min_clearance_um": _as_num(mn_c), "max_clearance_um": _as_num(mx_c),
        "fit_type": ft, "errors": [],
    })


def _verify_iso3166_2(spec: Any, out: dict[str, Any]) -> bool:
    keys = {"task_id", "status", "valid_codes", "by_country", "total_count", "errors"}
    if set(out) != keys or out["task_id"] != "std-iso3166-2-subdivision-lint":
        return False
    if not isinstance(spec, dict) or not {"codes"}.issubset(spec) or not set(spec).issubset({"codes", "assertions"}):
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "valid_codes": [], "by_country": {}, "total_count": 0, "errors": ["BAD_SPEC"]})
    codes = spec["codes"]
    if not isinstance(codes, list) or not codes:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "needs_more_data", "valid_codes": [], "by_country": {}, "total_count": 0, "errors": ["EMPTY_CODES"]})

    errs: set[str] = set()
    seen: set[str] = set()
    grouped: dict[str, list[str]] = {}
    pat = re.compile(r"^([A-Z]{2})-([A-Z0-9]{1,3})$")
    for item in codes:
        if not isinstance(item, str) or not pat.fullmatch(item):
            errs.add("INVALID_CODE_FORMAT")
            continue
        cc, sub = item.split("-", 1)
        if cc not in _SUBDIV_REF:
            errs.add("UNSUPPORTED_COUNTRY")
            continue
        if sub not in _SUBDIV_REF[cc]:
            errs.add("UNKNOWN_SUBDIVISION")
            continue
        if item in seen:
            errs.add("DUPLICATE_CODE")
            continue
        seen.add(item)
        grouped.setdefault(cc, []).append(item)

    if "assertions" in spec:
        ass = spec["assertions"]
        if not isinstance(ass, dict):
            errs.add("INVALID_ASSERTIONS")
        else:
            for ck, meta in ass.items():
                if not isinstance(ck, str) or ck not in seen or not isinstance(meta, dict) or not meta or not set(meta).issubset({"name", "type"}):
                    errs.add("INVALID_ASSERTIONS")
                    continue
                cc, sub = ck.split("-", 1)
                rn, rt = _SUBDIV_REF[cc][sub]
                if "name" in meta and meta["name"] != rn:
                    errs.add("NAME_MISMATCH")
                if "type" in meta and meta["type"] != rt:
                    errs.add("TYPE_MISMATCH")

    if errs:
        return _eq_typed(out, {"task_id": out["task_id"], "status": "invalid", "valid_codes": [], "by_country": {}, "total_count": 0, "errors": sorted(errs)})
    exp_codes = sorted(seen)
    exp_by = {k: sorted(v) for k, v in sorted(grouped.items())}
    return _eq_typed(out, {"task_id": out["task_id"], "status": "valid", "valid_codes": exp_codes, "by_country": exp_by, "total_count": len(exp_codes), "errors": []})


VERIFIERS = {
    "std-elf-macho-symbol-table-extract": _verify_bin_sym,
    "std-snmp-mib-oid-tree-extract": _verify_snmp_mib,
    "std-netflow-ipfix-ie-map": _verify_ipfix,
    "std-iso286-shaft-hole-fits": _verify_iso286,
    "std-iso3166-2-subdivision-lint": _verify_iso3166_2,
}


def check_runtime(case_input_text: str, output_text: str) -> tuple[bool, str]:
    try:
        native = _loads_strict(case_input_text)
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, UNIFORM_RUNTIME_FIX
    if not isinstance(native, dict) or len(native) != 1 or not isinstance(rendered, dict):
        return False, UNIFORM_RUNTIME_FIX
    k = next(iter(native))
    if k not in KEY_TO_TASK or rendered.get("task_id") != KEY_TO_TASK[k]:
        return False, UNIFORM_RUNTIME_FIX
    if VERIFIERS[KEY_TO_TASK[k]](native[k], rendered):
        return True, "PASS"
    return False, UNIFORM_RUNTIME_FIX


def check_grade(case_obj: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, "FIX: Graded output is not valid strict JSON."
    if _eq_typed(rendered, case_obj.get("expected")):
        return True, "PASS"
    return False, "FIX: Graded output does not match expected result."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    if args.phase == "runtime":
        ok, msg = check_runtime(case_obj["input"], out_text)
    else:
        ok, msg = check_grade(case_obj, out_text)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
