from __future__ import annotations

import argparse
import json
import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TASKS = {
    "std-elf-macho-symbol-table-extract": "bin_sym",
    "std-snmp-mib-oid-tree-extract": "snmp_mib",
    "std-netflow-ipfix-ie-map": "ipfix_ie",
    "std-iso286-shaft-hole-fits": "iso286",
    "std-iso3166-2-subdivision-lint": "iso3166_2",
}

_NM_DEF_GLOBAL = frozenset(list("TDBRACSWV"))
_NM_DEF_LOCAL = frozenset(list("tdbrs"))
_NM_UNDEF = frozenset(list("Uwv"))
_NM_WEAK = frozenset(list("WwVv"))
_NM_TYPES = _NM_DEF_GLOBAL | _NM_DEF_LOCAL | _NM_UNDEF
_HEX_RE = re.compile(r"^[0-9a-fA-F]{1,16}$")
_SYM_NAME_RE = re.compile(r"^[A-Za-z0-9_.$@:+-]{1,256}$")

_MIB_IDENT_RE = re.compile(r"^[a-z][A-Za-z0-9-]{0,63}$")
_MIB_MOD_RE = re.compile(r"^[A-Z][A-Za-z0-9-]{0,63}$")
_SUBID_RE = re.compile(r"^(?:0|[1-9][0-9]{0,9})$")
_MIB_ACCESS = frozenset({"not-accessible", "accessible-for-notify", "read-only", "read-write", "read-create"})
_MIB_STATUS = frozenset({"current", "deprecated", "obsolete"})
_MIB_SYNTAX = frozenset({
    "Integer32", "Unsigned32", "Counter32", "Counter64", "Gauge32",
    "TimeTicks", "IpAddress", "OCTET STRING", "OBJECT IDENTIFIER",
    "DisplayString", "TruthValue",
})
_MIB_ROOTS: dict[str, tuple[int, ...]] = {
    "itu-t": (0,),
    "iso": (1,),
    "org": (1, 3),
    "dod": (1, 3, 6),
    "internet": (1, 3, 6, 1),
    "directory": (1, 3, 6, 1, 1),
    "mgmt": (1, 3, 6, 1, 2),
    "mib-2": (1, 3, 6, 1, 2, 1),
    "experimental": (1, 3, 6, 1, 3),
    "private": (1, 3, 6, 1, 4),
    "enterprises": (1, 3, 6, 1, 4, 1),
    "snmpV2": (1, 3, 6, 1, 6),
    "snmpModules": (1, 3, 6, 1, 6, 3),
}

_IPFIX_MAX_RECORD_BYTES = 65515  # 65535 max IPFIX message - 16 header - 4 set header
_IPFIX_CATALOG: dict[int, tuple[str, str, int, bool]] = {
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

_ISO286_UPPER = (Decimal("6"), Decimal("10"), Decimal("18"), Decimal("30"), Decimal("50"), Decimal("80"), Decimal("120"))
_ISO286_IT = {
    6: (8, 9, 11, 13, 16, 19, 22),
    7: (12, 15, 18, 21, 25, 30, 35),
    8: (18, 22, 27, 33, 39, 46, 54),
}
_ISO286_SHAFT_ES = {
    "f": (-10, -13, -16, -20, -25, -30, -36),
    "g": (-4, -5, -6, -7, -9, -10, -12),
    "h": (0, 0, 0, 0, 0, 0, 0),
}
_ISO286_SHAFT_EI = {
    "k": (1, 1, 1, 2, 2, 2, 3),
    "m": (4, 6, 7, 8, 9, 11, 13),
    "n": (8, 10, 12, 15, 17, 20, 23),
    "p": (12, 15, 18, 22, 26, 32, 37),
}
_ISO286_FIT_RE = re.compile(r"^(H[78])/(f7|g6|h6|js6|k6|m6|n6|p6)$")

# Authoritative ISO 3166-2 reference table: code -> (ASCII name, category)
_ISO3166_2_META: dict[str, dict[str, tuple[str, str]]] = {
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
_SUBDIV_RE = re.compile(r"^([A-Z]{2})-([A-Z0-9]{1,3})$")


def _deny(tok: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {tok}")


def _nodup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"Duplicate JSON key: {k}")
        out[k] = v
    return out


def _fin(obj: Any) -> None:
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError("Non-finite float")
    if isinstance(obj, dict):
        for v in obj.values():
            _fin(v)
    elif isinstance(obj, list):
        for v in obj:
            _fin(v)


def strict_json_loads(raw: str) -> Any:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Empty JSON input")
    obj = json.loads(raw, parse_constant=_deny, object_pairs_hook=_nodup)
    _fin(obj)
    return obj


def _dec(x: Any) -> Decimal | None:
    if type(x) is int:
        return None if x.bit_length() > 350 else Decimal(x)
    if type(x) is float and math.isfinite(x):
        try:
            return Decimal(str(x))
        except InvalidOperation:
            return None
    return None


def _exact_num(d: Decimal) -> int | float:
    return int(d) if d == d.to_integral_value() else float(d)


def _is_clean_text(s: Any) -> bool:
    if not isinstance(s, str) or not s.isascii():
        return False
    return all(ch in "\n\r\t" or (32 <= ord(ch) <= 126) for ch in s)


def _norm_abs_posix(path: str) -> str:
    stack: list[str] = []
    for seg in path.split("/"):
        if not seg or seg == ".":
            continue
        if seg == "..":
            if stack:
                stack.pop()
        else:
            stack.append(seg)
    return "/" + "/".join(stack)


def _norm_token_rpath(rp: str, prefix: str) -> str:
    tail = rp[len(prefix):]
    if not tail:
        return prefix
    parts: list[str] = []
    for seg in tail.split("/"):
        if not seg or seg == ".":
            continue
        if seg == ".." and parts and parts[-1] != "..":
            parts.pop()
        else:
            parts.append(seg)
    return prefix + ("/" + "/".join(parts) if parts else "")


def _task_bin_sym(spec: Any) -> dict[str, Any]:
    tid = "std-elf-macho-symbol-table-extract"
    base = {
        "task_id": tid, "status": "invalid", "binary_format": None,
        "total_symbols": 0, "defined_global": 0, "defined_local": 0,
        "undefined": 0, "weak": 0, "rpaths": [], "errors": [],
    }
    if not isinstance(spec, dict) or set(spec) != {"binary_format", "nm_text", "rpaths"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    bfmt, nm_text, rpaths = spec["binary_format"], spec["nm_text"], spec["rpaths"]
    if not isinstance(nm_text, str) or not nm_text.strip():
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SYMBOLS"]
        return base

    errors: set[str] = set()
    if not isinstance(bfmt, str) or bfmt not in ("elf", "macho"):
        errors.add("INVALID_BINARY_FORMAT")
    if not _is_clean_text(nm_text):
        errors.add("INVALID_ENCODING")

    total = def_glob = def_loc = undef = weak = 0
    seen_strong_global: set[str] = set()
    if _is_clean_text(nm_text):
        for raw_ln in nm_text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            ln = raw_ln.strip()
            if not ln:
                continue
            parts = ln.split()
            if len(parts) < 2 or len(parts) > 4:
                errors.add("INVALID_NM_LINE")
                continue
            sname, stype = parts[0], parts[1]
            if not _SYM_NAME_RE.fullmatch(sname):
                errors.add("INVALID_NM_LINE")
                continue
            if len(stype) != 1 or stype not in _NM_TYPES:
                errors.add("INVALID_SYMBOL_TYPE")
                continue
            val_hex = parts[2] if len(parts) >= 3 else None
            sz_hex = parts[3] if len(parts) == 4 else None
            if val_hex is not None and not _HEX_RE.fullmatch(val_hex):
                errors.add("INVALID_NM_LINE")
                continue
            if sz_hex is not None and not _HEX_RE.fullmatch(sz_hex):
                errors.add("INVALID_NM_LINE")
                continue
            if stype in _NM_UNDEF:
                if (val_hex is not None and int(val_hex, 16) != 0) or (sz_hex is not None and int(sz_hex, 16) != 0):
                    errors.add("INVALID_UNDEFINED_ADDR")
                    continue
            else:
                if val_hex is None:
                    errors.add("MISSING_SYMBOL_ADDR")
                    continue
            total += 1
            if stype in _NM_WEAK:
                weak += 1
            if stype in _NM_UNDEF:
                undef += 1
            elif stype in _NM_DEF_GLOBAL:
                def_glob += 1
                if stype not in _NM_WEAK:
                    if sname in seen_strong_global:
                        errors.add("DUPLICATE_GLOBAL_SYMBOL")
                    seen_strong_global.add(sname)
            else:
                def_loc += 1

    clean_rpaths: list[str] = []
    seen_rp_norm: set[str] = set()
    if not isinstance(rpaths, list):
        errors.add("INVALID_RPATHS")
    else:
        for rp in rpaths:
            if not isinstance(rp, str) or not rp.isascii() or any(ord(c) < 32 or ord(c) > 126 for c in rp) or ":" in rp:
                errors.add("INVALID_RPATHS")
                continue
            if not rp.strip() or rp != rp.strip():
                errors.add("EMPTY_RPATH" if not rp.strip() else "INVALID_RPATHS")
                continue
            original = rp
            if rp == "${ORIGIN}" or rp.startswith("${ORIGIN}/"):
                rp = "$ORIGIN" + rp[len("${ORIGIN}"):]
            norm_key = rp
            if rp.startswith("$ORIGIN"):
                if bfmt == "macho":
                    errors.add("WRONG_FORMAT_RPATH_TOKEN")
                elif rp != "$ORIGIN" and not rp.startswith("$ORIGIN/"):
                    errors.add("RELATIVE_RPATH")
                else:
                    norm_key = _norm_token_rpath(rp, "$ORIGIN")
            elif rp.startswith(("@rpath", "@loader_path", "@executable_path")):
                matched_p = next((p for p in ("@rpath", "@loader_path", "@executable_path") if rp == p or rp.startswith(p + "/")), None)
                if bfmt == "elf":
                    errors.add("WRONG_FORMAT_RPATH_TOKEN")
                elif matched_p is None:
                    errors.add("RELATIVE_RPATH")
                else:
                    norm_key = _norm_token_rpath(rp, matched_p)
            elif rp.startswith("/"):
                norm_key = _norm_abs_posix(rp)
                if norm_key in ("/tmp", "/var/tmp", "/dev/shm") or norm_key.startswith(("/tmp/", "/var/tmp/", "/dev/shm/")):
                    errors.add("TMP_RPATH")
            else:
                errors.add("RELATIVE_RPATH")
            if norm_key in seen_rp_norm:
                errors.add("DUPLICATE_RPATH")
                continue
            seen_rp_norm.add(norm_key)
            clean_rpaths.append(original)

    if errors:
        base["binary_format"] = bfmt if isinstance(bfmt, str) and bfmt in ("elf", "macho") else None
        base["errors"] = sorted(errors)
        return base

    return {
        "task_id": tid,
        "status": "valid",
        "binary_format": bfmt,
        "total_symbols": total,
        "defined_global": def_glob,
        "defined_local": def_loc,
        "undefined": undef,
        "weak": weak,
        "rpaths": clean_rpaths,
        "errors": [],
    }


def _strip_mib_comments(text: str) -> str:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    in_str = False
    i = 0
    n = len(norm)
    while i < n:
        ch = norm[i]
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            i += 1
        elif not in_str and i + 1 < n and norm[i:i + 2] == "--":
            while i < n and norm[i] != "\n":
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _valid_mib_ident(s: str, *, upper: bool = False) -> bool:
    pat = _MIB_MOD_RE if upper else _MIB_IDENT_RE
    return pat.fullmatch(s) is not None and not s.endswith("-") and "--" not in s


def _task_snmp_mib(spec: Any) -> dict[str, Any]:
    tid = "std-snmp-mib-oid-tree-extract"
    base = {"task_id": tid, "status": "invalid", "module": None, "node_count": 0, "nodes": [], "errors": []}
    if not isinstance(spec, dict) or set(spec) != {"mib_text"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    raw = spec["mib_text"]
    if not isinstance(raw, str) or not raw.strip():
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_MIB"]
        return base
    if not _is_clean_text(raw):
        base["errors"] = ["INVALID_ENCODING"]
        return base

    cleaned = _strip_mib_comments(raw).strip()
    errors: set[str] = set()
    m_hdr = re.match(r"^([A-Za-z0-9-]+)\s+DEFINITIONS\s*::=\s*BEGIN\b(.*)$", cleaned, re.DOTALL)
    if not m_hdr:
        base["errors"] = ["INVALID_MIB_ENVELOPE"]
        return base
    mod_name = m_hdr.group(1)
    if not _valid_mib_ident(mod_name, upper=True):
        errors.add("INVALID_MODULE_NAME")
    rest = m_hdr.group(2).strip()
    if not re.search(r"(?:^|\s)END$", rest):
        base["module"] = mod_name if _valid_mib_ident(mod_name, upper=True) else None
        errors.add("INVALID_MIB_ENVELOPE")
        base["errors"] = sorted(errors)
        return base
    body = re.sub(r"(?:^|\s)END$", "", rest).strip()

    if re.match(r"^IMPORTS\b", body):
        m_imp = re.match(r"^IMPORTS\b([^;]*);", body, re.DOTALL)
        if not m_imp:
            errors.add("UNPARSEABLE_DECLARATION")
            body = ""
        else:
            body = body[m_imp.end():].strip()

    qstr = r'"[^"]*"'
    decl_oid_re = re.compile(
        r"([A-Za-z][A-Za-z0-9-]*)\s+OBJECT\s+IDENTIFIER\s*::=\s*\{([^{}]+)\}",
        re.DOTALL,
    )
    decl_obj_re = re.compile(
        r"([A-Za-z][A-Za-z0-9-]*)\s+OBJECT-TYPE\s+SYNTAX\s+([A-Za-z0-9]+(?:\s+[A-Za-z0-9]+)?)\s+"
        r"MAX-ACCESS\s+([a-z-]+)\s+STATUS\s+([a-z]+)"
        r"(?:\s+DESCRIPTION\s+" + qstr + r")?"
        r"\s*::=\s*\{([^{}]+)\}",
        re.DOTALL,
    )
    decl_mod_re = re.compile(
        r"([A-Za-z][A-Za-z0-9-]*)\s+MODULE-IDENTITY\s+"
        r"LAST-UPDATED\s+" + qstr + r"\s+"
        r"ORGANIZATION\s+" + qstr + r"\s+"
        r"CONTACT-INFO\s+" + qstr + r"\s+"
        r"DESCRIPTION\s+" + qstr + r"\s+"
        r"(?:REVISION\s+" + qstr + r"\s+DESCRIPTION\s+" + qstr + r"\s+)*"
        r"::=\s*\{([^{}]+)\}",
        re.DOTALL,
    )
    decl_notif_re = re.compile(
        r"([A-Za-z][A-Za-z0-9-]*)\s+NOTIFICATION-TYPE\s+"
        r"(?:OBJECTS\s*\{[^{}]+\}\s+)?"
        r"STATUS\s+([a-z]+)\s+"
        r"DESCRIPTION\s+" + qstr + r"\s*"
        r"::=\s*\{([^{}]+)\}",
        re.DOTALL,
    )

    decls: list[dict[str, Any]] = []
    pos = 0
    n = len(body)
    while pos < n:
        while pos < n and body[pos].isspace():
            pos += 1
        if pos >= n:
            break
        mo = decl_obj_re.match(body, pos)
        if mo:
            decls.append({
                "kind": "object_type",
                "name": mo.group(1),
                "syntax": " ".join(mo.group(2).split()),
                "max_access": mo.group(3),
                "status": mo.group(4),
                "arcs_raw": mo.group(5).strip().split(),
            })
            pos = mo.end()
            continue
        mm = decl_mod_re.match(body, pos)
        if mm:
            decls.append({
                "kind": "module_identity",
                "name": mm.group(1),
                "syntax": None,
                "max_access": None,
                "status": None,
                "arcs_raw": mm.group(2).strip().split(),
            })
            pos = mm.end()
            continue
        mn = decl_notif_re.match(body, pos)
        if mn:
            decls.append({
                "kind": "notification_type",
                "name": mn.group(1),
                "syntax": None,
                "max_access": None,
                "status": mn.group(2),
                "arcs_raw": mn.group(3).strip().split(),
            })
            pos = mn.end()
            continue
        mi = decl_oid_re.match(body, pos)
        if mi:
            decls.append({
                "kind": "identifier",
                "name": mi.group(1),
                "syntax": None,
                "max_access": None,
                "status": None,
                "arcs_raw": mi.group(2).strip().split(),
            })
            pos = mi.end()
            continue
        errors.add("UNPARSEABLE_DECLARATION")
        break

    if not decls and not errors:
        errors.add("NO_DECLARATIONS")

    seen_names: set[str] = set()
    parsed_decls: dict[str, dict[str, Any]] = {}
    for d in decls:
        nm = d["name"]
        if not _valid_mib_ident(nm, upper=False):
            errors.add("INVALID_SYMBOL_NAME")
            continue
        if nm in seen_names or nm in _MIB_ROOTS:
            errors.add("DUPLICATE_SYMBOL")
            continue
        seen_names.add(nm)
        if d["kind"] == "object_type":
            if d["syntax"] not in _MIB_SYNTAX:
                errors.add("UNSUPPORTED_SYNTAX")
            if d["max_access"] not in _MIB_ACCESS:
                errors.add("INVALID_MAX_ACCESS")
            if d["status"] not in _MIB_STATUS:
                errors.add("INVALID_STATUS")
        elif d["kind"] == "notification_type":
            if d["status"] not in _MIB_STATUS:
                errors.add("INVALID_STATUS")
        arcs = d["arcs_raw"]
        if len(arcs) < 2:
            errors.add("INVALID_OID_ASSIGNMENT")
            continue
        parent = arcs[0]
        subids: list[int] = []
        bad_sub = False
        for tok in arcs[1:]:
            if not _SUBID_RE.fullmatch(tok) or int(tok) > 0xFFFFFFFF:
                bad_sub = True
                break
            subids.append(int(tok))
        if bad_sub or not _valid_mib_ident(parent, upper=False):
            errors.add("INVALID_SUBID")
            continue
        d["parent"] = parent
        d["subids"] = tuple(subids)
        parsed_decls[nm] = d

    resolved: dict[str, tuple[int, ...]] = dict(_MIB_ROOTS)
    # Walk outward once from both known roots and missing parents.
    children: dict[str, list[str]] = {}
    for nm, decl in parsed_decls.items():
        children.setdefault(decl["parent"], []).append(nm)
    missing = children.keys() - parsed_decls.keys() - resolved.keys()
    if missing:
        errors.add("UNRESOLVED_PARENT")
    queue = list(resolved) + list(missing)
    visited_count = 0
    for parent in queue:
        for child in children.get(parent, ()):
            visited_count += 1
            if parent in resolved:
                # Arc 129 is sufficient to reject this branch and its descendants.
                suffix = parsed_decls[child]["subids"]
                resolved[child] = (resolved[parent] + suffix[:129])[:129]
            queue.append(child)
    if visited_count != len(parsed_decls):
        errors.add("OID_CYCLE")

    seen_oids: set[tuple[int, ...]] = set(_MIB_ROOTS.values())
    for nm in parsed_decls:
        if nm in resolved:
            oid_t = resolved[nm]
            if len(oid_t) >= 2 and oid_t[0] in (0, 1) and oid_t[1] > 39:
                errors.add("INVALID_SECOND_ARC")
            if len(oid_t) > 128:
                errors.add("OID_TOO_LONG")
                continue
            if oid_t in seen_oids:
                errors.add("DUPLICATE_OID")
            seen_oids.add(oid_t)

    if errors:
        base["module"] = mod_name if _valid_mib_ident(mod_name, upper=True) else None
        base["errors"] = sorted(errors)
        return base

    nodes = [
        {
            "name": nm,
            "oid": ".".join(str(x) for x in resolved[nm]),
            "kind": parsed_decls[nm]["kind"],
            "syntax": parsed_decls[nm]["syntax"],
            "max_access": parsed_decls[nm]["max_access"],
            "status": parsed_decls[nm]["status"],
        }
        for nm in sorted(parsed_decls, key=lambda k: resolved[k])
    ]
    return {"task_id": tid, "status": "valid", "module": mod_name, "node_count": len(nodes), "nodes": nodes, "errors": []}


def _task_ipfix_ie(spec: Any) -> dict[str, Any]:
    tid = "std-netflow-ipfix-ie-map"
    base = {
        "task_id": tid, "status": "invalid", "template_id": None,
        "fields": [], "fixed_bytes": 0, "has_variable_length": False, "errors": [],
    }
    if not isinstance(spec, dict) or set(spec) != {"template_id", "fields"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    tmpl_id, flds = spec["template_id"], spec["fields"]
    if not isinstance(flds, list) or not flds:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_FIELDS"]
        return base

    errors: set[str] = set()
    if type(tmpl_id) is not int or not (256 <= tmpl_id <= 65535):
        errors.add("INVALID_TEMPLATE_ID")

    out_fields: list[dict[str, Any]] = []
    fixed_bytes = 0
    var_count = 0
    tmpl_field_bytes = 0
    for f in flds:
        if not isinstance(f, dict) or not {"ie_id", "length"}.issubset(f) or not set(f).issubset({"ie_id", "length", "enterprise_id"}):
            errors.add("INVALID_FIELD_SPEC")
            continue
        ie_id, flen = f["ie_id"], f["length"]
        pen = f.get("enterprise_id")
        if pen is not None:
            if type(pen) is not int or not (1 <= pen <= 0xFFFFFFFF):
                errors.add("INVALID_ENTERPRISE_ID")
                continue
            if type(ie_id) is not int or not (1 <= ie_id <= 32767):
                errors.add("INVALID_IE_ID")
                continue
            if type(flen) is not int or not (1 <= flen <= 65535):
                errors.add("INVALID_FIELD_LENGTH")
                continue
            tmpl_field_bytes += 8
            var_len = flen == 65535
            if var_len:
                var_count += 1
            else:
                fixed_bytes += flen
            out_fields.append({
                "ie_id": ie_id,
                "enterprise_id": pen,
                "name": f"pen-{pen}/ie-{ie_id}",
                "data_type": "octetArray",
                "canonical_size": flen,
                "encoded_length": flen,
                "reduced_size": False,
                "variable_length": var_len,
            })
            continue

        if type(ie_id) is not int or ie_id < 1 or ie_id > 65535:
            errors.add("INVALID_IE_ID")
            continue
        if ie_id >= 32768:
            errors.add("UNSUPPORTED_ENTERPRISE_IE")
            continue
        if ie_id not in _IPFIX_CATALOG:
            errors.add("UNKNOWN_IE_ID")
            continue
        if type(flen) is not int or not (1 <= flen <= 65535):
            errors.add("INVALID_FIELD_LENGTH")
            continue
        tmpl_field_bytes += 4
        name, dtype, csize, reducible = _IPFIX_CATALOG[ie_id]
        if dtype == "string":
            var_len = flen == 65535
            red = False
            if var_len:
                var_count += 1
            else:
                fixed_bytes += flen
        else:
            var_len = False
            if flen == 65535:
                errors.add("INVALID_FIELD_LENGTH")
                continue
            if flen == csize:
                red = False
            elif reducible and 1 <= flen < csize:
                red = True
            else:
                errors.add("INVALID_FIELD_LENGTH")
                continue
            fixed_bytes += flen
        out_fields.append({
            "ie_id": ie_id,
            "name": name,
            "data_type": dtype,
            "canonical_size": csize,
            "encoded_length": flen,
            "reduced_size": red,
            "variable_length": var_len,
        })

    if fixed_bytes + var_count > _IPFIX_MAX_RECORD_BYTES:
        errors.add("RECORD_TOO_LARGE")
    if 24 + tmpl_field_bytes > 65535:
        errors.add("TEMPLATE_TOO_LARGE")

    if errors:
        base["template_id"] = tmpl_id if type(tmpl_id) is int and 256 <= tmpl_id <= 65535 else None
        base["errors"] = sorted(errors)
        return base

    return {
        "task_id": tid,
        "status": "valid",
        "template_id": tmpl_id,
        "fields": out_fields,
        "fixed_bytes": fixed_bytes,
        "has_variable_length": var_count > 0,
        "errors": [],
    }


def _task_iso286(spec: Any) -> dict[str, Any]:
    tid = "std-iso286-shaft-hole-fits"
    base = {
        "task_id": tid, "status": "invalid", "nominal_mm": None, "fit": None,
        "hole_upper_um": None, "hole_lower_um": None,
        "shaft_upper_um": None, "shaft_lower_um": None,
        "min_clearance_um": None, "max_clearance_um": None,
        "fit_type": None, "errors": [],
    }
    if not isinstance(spec, dict) or set(spec) != {"nominal_mm", "fit"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    nom_raw, fit_raw = spec["nominal_mm"], spec["fit"]
    if nom_raw is None or fit_raw is None or (isinstance(fit_raw, str) and not fit_raw.strip()):
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    nom_d = _dec(nom_raw)
    step_idx: int | None = None
    if nom_d is None or not (Decimal("3") < nom_d <= Decimal("120")):
        errors.add("DIAMETER_OUT_OF_RANGE")
    else:
        for idx, hi in enumerate(_ISO286_UPPER):
            if nom_d <= hi:
                step_idx = idx
                break

    hole_tok = shaft_tok = ""
    if not isinstance(fit_raw, str) or not _ISO286_FIT_RE.fullmatch(fit_raw):
        errors.add("UNSUPPORTED_FIT")
    else:
        hole_tok, shaft_tok = fit_raw.split("/")

    if errors or step_idx is None:
        base["errors"] = sorted(errors)
        return base

    h_grade = int(hole_tok[1:])
    h_it = Decimal(_ISO286_IT[h_grade][step_idx])
    h_lower = Decimal("0")
    h_upper = h_it

    s_grade = int(shaft_tok[-1])
    s_zone = shaft_tok[:-1]
    s_it = Decimal(_ISO286_IT[s_grade][step_idx])
    if s_zone in _ISO286_SHAFT_ES:
        s_upper = Decimal(_ISO286_SHAFT_ES[s_zone][step_idx])
        s_lower = s_upper - s_it
    elif s_zone in _ISO286_SHAFT_EI:
        s_lower = Decimal(_ISO286_SHAFT_EI[s_zone][step_idx])
        s_upper = s_lower + s_it
    else:
        half = s_it / Decimal("2")
        s_upper = half
        s_lower = -half

    min_clr = h_lower - s_upper
    max_clr = h_upper - s_lower
    if min_clr >= 0:
        ftype = "clearance"
    elif max_clr <= 0:
        ftype = "interference"
    else:
        ftype = "transition"

    return {
        "task_id": tid,
        "status": "valid",
        "nominal_mm": _exact_num(nom_d),
        "fit": fit_raw,
        "hole_upper_um": _exact_num(h_upper),
        "hole_lower_um": _exact_num(h_lower),
        "shaft_upper_um": _exact_num(s_upper),
        "shaft_lower_um": _exact_num(s_lower),
        "min_clearance_um": _exact_num(min_clr),
        "max_clearance_um": _exact_num(max_clr),
        "fit_type": ftype,
        "errors": [],
    }


def _task_iso3166_2(spec: Any) -> dict[str, Any]:
    tid = "std-iso3166-2-subdivision-lint"
    base = {
        "task_id": tid, "status": "invalid", "valid_codes": [],
        "by_country": {}, "total_count": 0, "errors": [],
    }
    if not isinstance(spec, dict) or not {"codes"}.issubset(spec) or not set(spec).issubset({"codes", "assertions"}):
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    codes = spec["codes"]
    if not isinstance(codes, list) or not codes:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_CODES"]
        return base

    errors: set[str] = set()
    seen: set[str] = set()
    by_cc: dict[str, list[str]] = {}
    for c in codes:
        if not isinstance(c, str) or not _SUBDIV_RE.fullmatch(c):
            errors.add("INVALID_CODE_FORMAT")
            continue
        cc, sub = c.split("-", 1)
        if cc not in _ISO3166_2_META:
            errors.add("UNSUPPORTED_COUNTRY")
            continue
        if sub not in _ISO3166_2_META[cc]:
            errors.add("UNKNOWN_SUBDIVISION")
            continue
        if c in seen:
            errors.add("DUPLICATE_CODE")
            continue
        seen.add(c)
        by_cc.setdefault(cc, []).append(c)

    if "assertions" in spec:
        ass = spec["assertions"]
        if not isinstance(ass, dict):
            errors.add("INVALID_ASSERTIONS")
        else:
            for code_k, meta in ass.items():
                if not isinstance(code_k, str) or code_k not in seen or not isinstance(meta, dict) or not meta or not set(meta).issubset({"name", "type"}):
                    errors.add("INVALID_ASSERTIONS")
                    continue
                cc, sub = code_k.split("-", 1)
                ref_name, ref_type = _ISO3166_2_META[cc][sub]
                if "name" in meta and meta["name"] != ref_name:
                    errors.add("NAME_MISMATCH")
                if "type" in meta and meta["type"] != ref_type:
                    errors.add("TYPE_MISMATCH")

    if errors:
        base["errors"] = sorted(errors)
        return base

    sorted_codes = sorted(seen)
    sorted_by_cc = {k: sorted(v) for k, v in sorted(by_cc.items())}
    return {
        "task_id": tid,
        "status": "valid",
        "valid_codes": sorted_codes,
        "by_country": sorted_by_cc,
        "total_count": len(sorted_codes),
        "errors": [],
    }


HANDLERS = {
    "std-elf-macho-symbol-table-extract": _task_bin_sym,
    "std-snmp-mib-oid-tree-extract": _task_snmp_mib,
    "std-netflow-ipfix-ie-map": _task_ipfix_ie,
    "std-iso286-shaft-hole-fits": _task_iso286,
    "std-iso3166-2-subdivision-lint": _task_iso3166_2,
}


def compute(task_id: str, native_input: dict[str, Any]) -> dict[str, Any]:
    if task_id not in TASKS:
        raise ValueError(f"Unknown task_id: {task_id}")
    if not isinstance(native_input, dict):
        raise ValueError("input must be a JSON object")
    expected_key = TASKS[task_id]
    if set(native_input.keys()) != {expected_key}:
        raise ValueError(
            f"Remove every sibling of {expected_key!r} inside input. "
            "Copy only the single original key and its entire original value verbatim."
        )
    return HANDLERS[task_id](native_input[expected_key])


def render(raw_output: str) -> str:
    obj = strict_json_loads(raw_output)
    if not isinstance(obj, dict) or set(obj.keys()) != {"task_id", "input"}:
        raise ValueError("Output must be a JSON object with exact keys task_id and input")
    task_id = obj["task_id"]
    native_input = obj["input"]
    if not isinstance(task_id, str) or task_id not in TASKS:
        raise ValueError(f"Unknown task_id: {task_id!r}")
    if not isinstance(native_input, dict):
        raise ValueError("input must be a JSON object")
    result = compute(task_id, native_input)
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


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
