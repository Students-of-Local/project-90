from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

TASKS = {
    "std-company-legal-suffix-strip": "company_name",
    "std-person-name-parse-split": "person_name",
    "std-obsidian-backlink-orphan-map": "md_graph",
    "std-terraform-state-orphan-audit": "tf_orphan",
    "std-lookup-fuzzy-canon-map": "fuzzy_canon",
}

_LEGAL_SUFFIX_MULTI: tuple[tuple[tuple[str, ...], str], ...] = (
    (("gmbh", "and", "co", "kg"), "GMBH CO KG"),
    (("gmbh", "co", "kg"), "GMBH CO KG"),
    (("pty", "ltd"), "PTY LTD"),
    (("pty", "limited"), "PTY LTD"),
    (("co", "ltd"), "CO LTD"),
    (("co", "limited"), "CO LTD"),
    (("s", "a", "s"), "SAS"),
    (("s", "r", "l"), "SRL"),
    (("s", "a"), "SA"),
    (("b", "v"), "BV"),
    (("n", "v"), "NV"),
    (("k", "k"), "KK"),
    (("l", "l", "c"), "LLC"),
    (("l", "l", "p"), "LLP"),
    (("p", "l", "c"), "PLC"),
)

_LEGAL_SUFFIX_SINGLE: dict[str, str] = {
    "inc": "INC",
    "incorporated": "INC",
    "llc": "LLC",
    "llp": "LLP",
    "lp": "LP",
    "ltd": "LTD",
    "limited": "LTD",
    "corp": "CORP",
    "corporation": "CORP",
    "co": "CO",
    "company": "CO",
    "plc": "PLC",
    "gmbh": "GMBH",
    "ag": "AG",
    "kg": "KG",
    "sa": "SA",
    "sas": "SAS",
    "srl": "SRL",
    "bv": "BV",
    "nv": "NV",
    "kk": "KK",
    "ab": "AB",
    "as": "AS",
    "oy": "OY",
}

_NAME_PREFIXES: dict[str, str] = {
    "dr": "Dr", "mr": "Mr", "mrs": "Mrs", "ms": "Ms", "mx": "Mx",
    "prof": "Prof", "rev": "Rev", "hon": "Hon", "sir": "Sir",
    "capt": "Capt", "col": "Col", "gen": "Gen", "lt": "Lt", "sgt": "Sgt",
}

_NAME_SUFFIXES: dict[str, str] = {
    "jr": "Jr", "sr": "Sr", "ii": "II", "iii": "III", "iv": "IV", "v": "V",
    "phd": "PhD", "md": "MD", "jd": "JD", "esq": "Esq", "dds": "DDS",
    "dvm": "DVM", "mba": "MBA",
}

_SURNAME_PARTICLES_2 = frozenset({
    ("de", "la"), ("van", "der"), ("van", "den"), ("von", "der"),
    ("de", "los"), ("de", "las"), ("da", "silva"), ("van", "de"),
})

_SURNAME_PARTICLES_1 = frozenset({
    "da", "de", "del", "della", "di", "du", "la", "le", "st", "van", "von",
    "bin", "al", "san", "santa",
})


def _reject_constant(val: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {val}")


def _no_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"Duplicate JSON key: {k}")
        out[k] = v
    return out


def _ensure_finite(obj: Any) -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError("Non-finite float in JSON")
    elif isinstance(obj, dict):
        for v in obj.values():
            _ensure_finite(v)
    elif isinstance(obj, list):
        for v in obj:
            _ensure_finite(v)


def strict_json_loads(raw: str) -> Any:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Empty JSON input")
    obj = json.loads(
        raw,
        parse_constant=_reject_constant,
        object_pairs_hook=_no_dupes,
    )
    _ensure_finite(obj)
    return obj


def _deep_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_deep_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_deep_eq(x, y) for x, y in zip(a, b))
    return a == b


def _norm_posix(path: str) -> str:
    parts: list[str] = []
    for seg in path.split("/"):
        if not seg or seg == ".":
            continue
        if seg == "..":
            if parts and parts[-1] != "..":
                parts.pop()
            else:
                parts.append("..")
        else:
            parts.append(seg)
    return "/".join(parts)


def _safe_rel_path(path: str) -> str | None:
    if not isinstance(path, str):
        return None
    p = path.strip()
    if not p or p.startswith("/") or "\\" in p or "\x00" in p:
        return None
    if ":" in p.split("/", 1)[0]:
        return None
    norm = _norm_posix(p)
    if norm in ("", ".", "..") or norm.startswith("../") or norm.startswith("/"):
        return None
    return norm


def _resolve_rel_path(base_file: str, rel: str) -> str | None:
    if not isinstance(rel, str):
        return None
    r = rel.strip()
    if not r or r.startswith("/") or "\\" in r or "\x00" in r:
        return None
    if ":" in r.split("/", 1)[0]:
        return None
    base_dir = base_file.rsplit("/", 1)[0] if "/" in base_file else ""
    joined = f"{base_dir}/{r}" if base_dir else r
    norm = _norm_posix(joined)
    if norm in ("", ".", "..") or norm.startswith("../") or norm.startswith("/"):
        return None
    return norm


def _task_company_name(spec: Any) -> dict[str, Any]:
    tid = "std-company-legal-suffix-strip"
    base = {
        "task_id": tid,
        "status": "invalid",
        "original": None,
        "base_name": None,
        "normalized_key": None,
        "legal_suffixes": [],
        "errors": [],
    }
    if not isinstance(spec, dict) or set(spec.keys()) != {"name"} or not isinstance(spec["name"], str):
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    raw = spec["name"].strip()
    if not raw:
        base["status"] = "needs_more_data"
        base["errors"] = ["EMPTY_NAME"]
        return base
    base["original"] = raw

    if not raw.isascii():
        base["errors"] = ["NON_ASCII_NAME"]
        return base

    expanded = re.sub(r"\s*&\s*", " and ", raw)
    raw_tokens = [t for t in re.split(r"[\s,;/]+", expanded) if t]
    toks: list[tuple[str, str]] = []
    for rt in raw_tokens:
        cleaned = re.sub(r"[^A-Za-z0-9'-]", "", rt).strip("'-")
        if not cleaned:
            continue
        toks.append((cleaned, cleaned.lower().replace(".", "")))

    extracted_rev: list[str] = []
    while toks:
        matched = False
        for pat, canon in _LEGAL_SUFFIX_MULTI:
            k = len(pat)
            if len(toks) >= k and tuple(toks[i][1] for i in range(len(toks) - k, len(toks))) == pat:
                extracted_rev.append(canon)
                del toks[len(toks) - k :]
                matched = True
                break
        if matched:
            while toks and toks[-1][1] == "and":
                toks.pop()
            continue
        last_low = toks[-1][1]
        if last_low in _LEGAL_SUFFIX_SINGLE:
            extracted_rev.append(_LEGAL_SUFFIX_SINGLE[last_low])
            toks.pop()
            while toks and toks[-1][1] == "and":
                toks.pop()
            continue
        break

    if not toks:
        base["legal_suffixes"] = list(reversed(extracted_rev))
        base["errors"] = ["EMPTY_BASE_NAME"]
        return base

    base_name = " ".join(t[0] for t in toks)
    norm_key = " ".join(t[1] for t in toks)
    return {
        "task_id": tid,
        "status": "valid",
        "original": raw,
        "base_name": base_name,
        "normalized_key": norm_key,
        "legal_suffixes": list(reversed(extracted_rev)),
        "errors": [],
    }


def _clean_name_tok(tok: str) -> str:
    return tok.rstrip(".,").lower()


def _valid_name_token(tok: str) -> bool:
    return bool(re.search(r"[A-Za-z]", tok))


def _task_person_name(spec: Any) -> dict[str, Any]:
    tid = "std-person-name-parse-split"
    base = {
        "task_id": tid,
        "status": "invalid",
        "prefix": None,
        "given": None,
        "middle": None,
        "surname": None,
        "suffix": None,
        "errors": [],
    }
    if not isinstance(spec, dict) or set(spec.keys()) != {"name"} or not isinstance(spec["name"], str):
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    raw = spec["name"].strip()
    if not raw:
        base["status"] = "needs_more_data"
        base["errors"] = ["EMPTY_NAME"]
        return base

    if not re.fullmatch(r"[A-Za-z .,'-]+", raw) or not re.search(r"[A-Za-z]", raw):
        base["errors"] = ["INVALID_NAME_CHARS"]
        return base

    comma_parts = [p.strip() for p in raw.split(",")]
    prefix: str | None = None
    suffix: str | None = None

    if len(comma_parts) > 2:
        tail_toks = comma_parts[-1].split()
        if len(comma_parts) == 3 and len(tail_toks) == 1 and _clean_name_tok(tail_toks[0]) in _NAME_SUFFIXES:
            suffix = _NAME_SUFFIXES[_clean_name_tok(tail_toks[0])]
            comma_parts = comma_parts[:2]
        else:
            base["errors"] = ["MALFORMED_NAME"]
            return base

    if len(comma_parts) == 2:
        left_s, right_s = comma_parts[0], comma_parts[1]
        if not left_s or not right_s:
            base["errors"] = ["MALFORMED_NAME"]
            return base
        right_toks = right_s.split()
        if len(right_toks) == 1 and _clean_name_tok(right_toks[0]) in _NAME_SUFFIXES:
            if suffix is not None:
                base["errors"] = ["CONFLICTING_SUFFIX"]
                return base
            suffix = _NAME_SUFFIXES[_clean_name_tok(right_toks[0])]
            tokens = left_s.split()
            last_first_mode = False
        else:
            last_first_mode = True
            surname_tokens = left_s.split()
            rest_tokens = right_toks
    else:
        last_first_mode = False
        tokens = raw.split()

    if last_first_mode:
        if rest_tokens and _clean_name_tok(rest_tokens[0]) in _NAME_PREFIXES:
            prefix = _NAME_PREFIXES[_clean_name_tok(rest_tokens.pop(0))]
        if rest_tokens and _clean_name_tok(rest_tokens[-1]) in _NAME_SUFFIXES:
            if suffix is not None:
                base["errors"] = ["CONFLICTING_SUFFIX"]
                return base
            suffix = _NAME_SUFFIXES[_clean_name_tok(rest_tokens.pop())]
        if rest_tokens and _clean_name_tok(rest_tokens[-1]) in _NAME_SUFFIXES:
            base["errors"] = ["CONFLICTING_SUFFIX"]
            return base
        if not rest_tokens or not surname_tokens:
            base["errors"] = ["INCOMPLETE_NAME"]
            return base
        if not all(_valid_name_token(t) for t in rest_tokens + surname_tokens):
            base["errors"] = ["INVALID_NAME_CHARS"]
            return base
        given = rest_tokens[0]
        middle = " ".join(rest_tokens[1:]) if len(rest_tokens) > 1 else None
        surname = " ".join(surname_tokens)
    else:
        if tokens and _clean_name_tok(tokens[0]) in _NAME_PREFIXES:
            prefix = _NAME_PREFIXES[_clean_name_tok(tokens.pop(0))]
        if tokens and _clean_name_tok(tokens[-1]) in _NAME_SUFFIXES:
            if suffix is not None:
                base["errors"] = ["CONFLICTING_SUFFIX"]
                return base
            suffix = _NAME_SUFFIXES[_clean_name_tok(tokens.pop())]
        if tokens and _clean_name_tok(tokens[-1]) in _NAME_SUFFIXES:
            base["errors"] = ["CONFLICTING_SUFFIX"]
            return base
        if len(tokens) < 2:
            base["errors"] = ["INCOMPLETE_NAME"]
            return base
        if not all(_valid_name_token(t) for t in tokens):
            base["errors"] = ["INVALID_NAME_CHARS"]
            return base
        given = tokens[0]
        rem = tokens[1:]
        s_start = len(rem) - 1
        while s_start >= 1:
            if s_start >= 2:
                pair = (_clean_name_tok(rem[s_start - 2]), _clean_name_tok(rem[s_start - 1]))
                if pair in _SURNAME_PARTICLES_2:
                    s_start -= 2
                    continue
            prev_low = _clean_name_tok(rem[s_start - 1])
            if prev_low in _SURNAME_PARTICLES_1:
                s_start -= 1
                continue
            break
        middle = " ".join(rem[:s_start]) if s_start > 0 else None
        surname = " ".join(rem[s_start:])

    return {
        "task_id": tid,
        "status": "valid",
        "prefix": prefix,
        "given": given,
        "middle": middle,
        "surname": surname,
        "suffix": suffix,
        "errors": [],
    }


def _strip_inline_code_spans(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "\\":
            if i + 1 < n:
                out.append(text[i : i + 2])
                i += 2
            else:
                out.append("\\")
                i += 1
            continue
        if text[i] == "`":
            j = i
            while j < n and text[j] == "`":
                j += 1
            tick_len = j - i
            # Search for exact closing run of tick_len backticks
            k = j
            closed_at = -1
            while k < n:
                if text[k] == "`":
                    m = k
                    while m < n and text[m] == "`":
                        m += 1
                    if m - k == tick_len:
                        closed_at = m
                        break
                    k = m
                else:
                    k += 1
            if closed_at != -1:
                out.append(" ")
                i = closed_at
            else:
                out.append(text[i:j])
                i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _strip_md_code(md: str) -> str:
    lines = md.splitlines()
    kept: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for ln in lines:
        if fence_char is None:
            # Indented code block (4 spaces or tab)
            if ln.startswith("    ") or ln.startswith("\t"):
                continue
            fm = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", ln)
            if fm:
                marker, info = fm.group(1), fm.group(2)
                if marker[0] == "~" or "`" not in info:
                    fence_char = marker[0]
                    fence_len = len(marker)
                    continue
            kept.append(ln)
        else:
            cm = re.match(r"^ {0,3}(`{3,}|~{3,})[ \t]*$", ln)
            if cm and cm.group(1)[0] == fence_char and len(cm.group(1)) >= fence_len:
                fence_char = None
                fence_len = 0
    return _strip_inline_code_spans("\n".join(kept))


def _is_escaped(text: str, pos: int) -> bool:
    bs = 0
    j = pos - 1
    while j >= 0 and text[j] == "\\":
        bs += 1
        j -= 1
    return (bs % 2) == 1


def _task_md_graph(spec: Any) -> dict[str, Any]:
    tid = "std-obsidian-backlink-orphan-map"
    base = {
        "task_id": tid,
        "status": "invalid",
        "note_count": 0,
        "edges": [],
        "broken_links": [],
        "self_loops": [],
        "orphan_notes": [],
        "errors": [],
    }
    if not isinstance(spec, dict) or set(spec.keys()) != {"notes"}:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    raw_notes = spec["notes"]
    if not isinstance(raw_notes, dict) or not raw_notes:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base

    notes: dict[str, str] = {}
    for k, v in raw_notes.items():
        if not isinstance(k, str) or not isinstance(v, str):
            base["status"] = "needs_more_data"
            base["errors"] = ["BAD_SPEC"]
            return base
        sk = _safe_rel_path(k)
        if sk is None or not sk.endswith(".md") or sk in notes:
            base["errors"] = ["INVALID_NOTE_PATH"]
            return base
        notes[sk] = v

    by_stem: dict[str, list[str]] = {}
    for p in sorted(notes):
        stem = p.rsplit("/", 1)[-1][:-3]
        by_stem.setdefault(stem, []).append(p)

    errors: set[str] = set()
    edges: set[tuple[str, str]] = set()
    broken: set[tuple[str, str]] = set()
    self_loops: set[str] = set()
    in_from_other: dict[str, set[str]] = {p: set() for p in notes}

    wiki_re = re.compile(r"!?\[\[([^\[\]\n]+)\]\]")
    md_re = re.compile(r"!?\[[^\]\n]*\]\(([^()\s\n]+)\)")

    for src, content in sorted(notes.items()):
        cleaned = _strip_md_code(content)
        wiki_spans: list[tuple[int, int]] = []
        for m in wiki_re.finditer(cleaned):
            if _is_escaped(cleaned, m.start()):
                continue
            wiki_spans.append((m.start(), m.end()))
            raw_inner = m.group(1).strip()
            target_part = raw_inner.split("|", 1)[0].strip()
            path_part = target_part.split("#", 1)[0].strip()
            if not path_part:
                continue
            cand = path_part if path_part.endswith(".md") else f"{path_part}.md"
            resolved: str | None = None
            if "/" in path_part:
                norm_c = _safe_rel_path(cand)
                if norm_c is not None and norm_c in notes:
                    resolved = norm_c
            else:
                rel_c = _resolve_rel_path(src, cand)
                if rel_c is not None and rel_c in notes:
                    resolved = rel_c
                elif cand in notes:
                    resolved = cand
                else:
                    stem_key = path_part[:-3] if path_part.endswith(".md") else path_part
                    matches = by_stem.get(stem_key, [])
                    if len(matches) == 1:
                        resolved = matches[0]
                    elif len(matches) > 1:
                        errors.add("AMBIGUOUS_WIKILINK")
                        broken.add((src, path_part))
                        continue
            if resolved is None:
                errors.add("BROKEN_LINK")
                broken.add((src, path_part))
            elif resolved == src:
                errors.add("SELF_LOOP")
                self_loops.add(src)
                edges.add((src, resolved))
            else:
                edges.add((src, resolved))
                in_from_other[resolved].add(src)

        for m in md_re.finditer(cleaned):
            if _is_escaped(cleaned, m.start()):
                continue
            if any(a <= m.start() < b for a, b in wiki_spans):
                continue
            raw_href = m.group(1).strip()
            low = raw_href.lower()
            if low.startswith(("http://", "https://", "mailto:")) or raw_href.startswith("#"):
                continue
            path_part = raw_href.split("#", 1)[0].strip()
            if not path_part:
                continue
            resolved = _resolve_rel_path(src, path_part)
            if resolved is None or resolved not in notes:
                errors.add("BROKEN_LINK")
                broken.add((src, path_part))
            elif resolved == src:
                errors.add("SELF_LOOP")
                self_loops.add(src)
                edges.add((src, resolved))
            else:
                edges.add((src, resolved))
                in_from_other[resolved].add(src)

    orphans = sorted(p for p, srcs in in_from_other.items() if not srcs)
    if orphans:
        errors.add("ORPHAN_NOTE")

    err_list = sorted(errors)
    return {
        "task_id": tid,
        "status": "valid" if not err_list else "invalid",
        "note_count": len(notes),
        "edges": [[a, b] for a, b in sorted(edges)],
        "broken_links": [{"source": s, "raw_target": t} for s, t in sorted(broken)],
        "self_loops": sorted(self_loops),
        "orphan_notes": orphans,
        "errors": err_list,
    }


def _task_tf_orphan(spec: Any) -> dict[str, Any]:
    tid = "std-terraform-state-orphan-audit"
    base = {
        "task_id": tid,
        "status": "invalid",
        "serial": None,
        "managed_in_sync": [],
        "drifted": [],
        "tainted": [],
        "missing_in_cloud": [],
        "orphans": [],
        "errors": [],
    }
    if not isinstance(spec, dict) or set(spec.keys()) != {"tfstate", "cloud_inventory"}:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    tfstate = spec["tfstate"]
    cloud_inv = spec["cloud_inventory"]
    if not isinstance(tfstate, dict) or not isinstance(cloud_inv, list) or not tfstate:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base

    errors: set[str] = set()
    ver = tfstate.get("version")
    if type(ver) is not int or ver != 4:
        errors.add("UNSUPPORTED_STATE_VERSION")
    serial = tfstate.get("serial")
    if type(serial) is not int or serial < 0:
        errors.add("INVALID_SERIAL")
        serial_out = None
    else:
        serial_out = serial

    resources = tfstate.get("resources")
    if not isinstance(resources, list):
        base["serial"] = serial_out
        base["errors"] = sorted(errors | {"INVALID_RESOURCES"})
        return base

    state_map: dict[str, dict[str, Any]] = {}
    tainted_ids: set[str] = set()
    for res in resources:
        if not isinstance(res, dict):
            errors.add("INVALID_RESOURCES")
            continue
        mode = res.get("mode", "managed")
        if mode == "data":
            continue
        if mode != "managed":
            errors.add("INVALID_RESOURCE_MODE")
            continue
        rtype = res.get("type")
        insts = res.get("instances")
        if not isinstance(rtype, str) or not rtype.strip() or not isinstance(insts, list):
            errors.add("INVALID_RESOURCES")
            continue
        for inst in insts:
            if not isinstance(inst, dict):
                errors.add("INVALID_RESOURCES")
                continue
            attrs = inst.get("attributes")
            if not isinstance(attrs, dict):
                errors.add("INVALID_RESOURCES")
                continue
            rid = attrs.get("id")
            if not isinstance(rid, str) or not rid.strip():
                errors.add("MISSING_RESOURCE_ID")
                continue
            rid_s = rid.strip()
            if rid_s in state_map:
                errors.add("DUPLICATE_STATE_ID")
                continue
            raw_status = inst.get("status")
            if raw_status is not None and raw_status != "tainted":
                errors.add("INVALID_INSTANCE_STATUS")
            is_tainted = raw_status == "tainted"
            if is_tainted:
                tainted_ids.add(rid_s)
            clean_attrs = {k: v for k, v in attrs.items() if k != "id"}
            state_map[rid_s] = {"type": rtype.strip(), "attrs": clean_attrs, "tainted": is_tainted}

    cloud_map: dict[str, dict[str, Any]] = {}
    for item in cloud_inv:
        if not isinstance(item, dict):
            errors.add("INVALID_CLOUD_ITEM")
            continue
        cid = item.get("id")
        ctype = item.get("type")
        cattrs = item.get("attrs", {})
        if (
            not isinstance(cid, str)
            or not cid.strip()
            or not isinstance(ctype, str)
            or not ctype.strip()
            or not isinstance(cattrs, dict)
        ):
            errors.add("INVALID_CLOUD_ITEM")
            continue
        cid_s = cid.strip()
        if "id" in cattrs:
            aid = cattrs["id"]
            if not isinstance(aid, str) or aid.strip() != cid_s:
                errors.add("CONFLICTING_CLOUD_ID")
                continue
        if cid_s in cloud_map:
            errors.add("DUPLICATE_CLOUD_ID")
            continue
        cloud_map[cid_s] = {"type": ctype.strip(), "attrs": {k: v for k, v in cattrs.items() if k != "id"}}

    in_sync: list[str] = []
    drifted: list[dict[str, Any]] = []
    missing_in_cloud: list[str] = []
    orphans = sorted(set(cloud_map) - set(state_map))

    for rid in sorted(state_map):
        st = state_map[rid]
        if rid not in cloud_map:
            missing_in_cloud.append(rid)
            continue
        cl = cloud_map[rid]
        changed_keys: list[str] = []
        if st["type"] != cl["type"]:
            changed_keys.append("type")
        all_keys = sorted(set(st["attrs"]) | set(cl["attrs"]))
        for k in all_keys:
            if k not in st["attrs"] or k not in cl["attrs"] or not _deep_eq(st["attrs"][k], cl["attrs"][k]):
                changed_keys.append(k)
        if changed_keys:
            drifted.append({"id": rid, "changed_keys": sorted(changed_keys)})
        elif not st["tainted"]:
            in_sync.append(rid)

    if drifted:
        errors.add("DRIFT_DETECTED")
    if tainted_ids:
        errors.add("TAINTED_RESOURCE")
    if missing_in_cloud:
        errors.add("MISSING_IN_CLOUD")
    if orphans:
        errors.add("ORPHAN_RESOURCE")

    err_list = sorted(errors)
    return {
        "task_id": tid,
        "status": "valid" if not err_list else "invalid",
        "serial": serial_out,
        "managed_in_sync": in_sync,
        "drifted": drifted,
        "tainted": sorted(tainted_ids),
        "missing_in_cloud": missing_in_cloud,
        "orphans": orphans,
        "errors": err_list,
    }


def _norm_label(s: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[-1]


def _task_fuzzy_canon(spec: Any) -> dict[str, Any]:
    tid = "std-lookup-fuzzy-canon-map"
    base = {
        "task_id": tid,
        "status": "invalid",
        "mappings": [],
        "matched_count": 0,
        "unresolved_count": 0,
        "errors": [],
    }
    if not isinstance(spec, dict) or not spec:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    if not set(spec.keys()).issubset({"vocab", "synonyms", "inputs", "max_distance"}):
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    if "vocab" not in spec or "inputs" not in spec:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base
    vocab_raw = spec["vocab"]
    inputs_raw = spec["inputs"]
    if not isinstance(vocab_raw, list) or not isinstance(inputs_raw, list) or not vocab_raw or not inputs_raw:
        base["status"] = "needs_more_data"
        base["errors"] = ["BAD_SPEC"]
        return base

    max_dist = spec.get("max_distance", 2)
    if type(max_dist) is not int or max_dist < 0 or max_dist > 2:
        base["errors"] = ["INVALID_MAX_DISTANCE"]
        return base

    errors: set[str] = set()
    vocab_norm: dict[str, str] = {}
    vocab_set: set[str] = set()
    for v in vocab_raw:
        if not isinstance(v, str) or not v.isascii() or not _norm_label(v):
            errors.add("INVALID_VOCAB")
            continue
        nv = _norm_label(v)
        if nv in vocab_norm:
            errors.add("DUPLICATE_VOCAB")
        else:
            vocab_norm[nv] = v.strip()
            vocab_set.add(v.strip())

    syn_raw = spec.get("synonyms", {})
    syn_norm: dict[str, str] = {}
    if not isinstance(syn_raw, dict):
        errors.add("INVALID_SYNONYMS")
    else:
        for sk, sv in syn_raw.items():
            if not isinstance(sk, str) or not isinstance(sv, str) or not sk.isascii() or not sv.isascii() or not _norm_label(sk):
                errors.add("INVALID_SYNONYMS")
                continue
            sv_s = sv.strip()
            if sv_s not in vocab_set:
                errors.add("INVALID_SYNONYM_TARGET")
                continue
            nk = _norm_label(sk)
            if nk in vocab_norm and vocab_norm[nk] != sv_s:
                errors.add("CONFLICTING_SYNONYM")
                continue
            if nk in syn_norm and syn_norm[nk] != sv_s:
                errors.add("DUPLICATE_SYNONYM")
                continue
            syn_norm[nk] = sv_s

    if errors:
        base["errors"] = sorted(errors)
        return base

    mappings: list[dict[str, Any]] = []
    matched = 0
    unresolved = 0

    for item in inputs_raw:
        if not isinstance(item, str) or not item.isascii():
            errors.add("NON_ASCII_INPUT")
            unresolved += 1
            mappings.append({"raw": item if isinstance(item, str) else "", "canonical": None, "method": "unmatched", "distance": None})
            continue
        if not _norm_label(item):
            errors.add("EMPTY_INPUT_LABEL")
            unresolved += 1
            mappings.append({"raw": item, "canonical": None, "method": "unmatched", "distance": None})
            continue
        ni = _norm_label(item)
        if ni in vocab_norm:
            matched += 1
            mappings.append({"raw": item, "canonical": vocab_norm[ni], "method": "exact", "distance": 0})
            continue
        if ni in syn_norm:
            matched += 1
            mappings.append({"raw": item, "canonical": syn_norm[ni], "method": "synonym", "distance": 0})
            continue
        best_d: int | None = None
        best_cands: list[str] = []
        for nv, canon in sorted(vocab_norm.items()):
            d = _levenshtein(ni, nv)
            if d <= max_dist:
                if best_d is None or d < best_d:
                    best_d = d
                    best_cands = [canon]
                elif d == best_d:
                    best_cands.append(canon)
        if best_d is not None and len(best_cands) == 1:
            matched += 1
            mappings.append({"raw": item, "canonical": best_cands[0], "method": "fuzzy", "distance": best_d})
        elif best_d is not None and len(best_cands) > 1:
            errors.add("AMBIGUOUS_MATCH")
            unresolved += 1
            mappings.append({"raw": item, "canonical": None, "method": "ambiguous", "distance": best_d})
        else:
            errors.add("UNMATCHED_INPUT")
            unresolved += 1
            mappings.append({"raw": item, "canonical": None, "method": "unmatched", "distance": None})

    err_list = sorted(errors)
    return {
        "task_id": tid,
        "status": "valid" if not err_list else "invalid",
        "mappings": mappings,
        "matched_count": matched,
        "unresolved_count": unresolved,
        "errors": err_list,
    }


HANDLERS = {
    "std-company-legal-suffix-strip": _task_company_name,
    "std-person-name-parse-split": _task_person_name,
    "std-obsidian-backlink-orphan-map": _task_md_graph,
    "std-terraform-state-orphan-audit": _task_tf_orphan,
    "std-lookup-fuzzy-canon-map": _task_fuzzy_canon,
}


def compute(task_id: str, native_input: dict[str, Any]) -> dict[str, Any]:
    if task_id not in TASKS:
        raise ValueError(f"Unknown task_id: {task_id}")
    if not isinstance(native_input, dict):
        raise ValueError("input must be a JSON object")
    expected_key = TASKS[task_id]
    if len(native_input) > 1 and expected_key in native_input:
        raise ValueError(
            f"Remove every sibling of {expected_key!r} inside input. "
            "Copy only the single original key and its entire value, even if empty. "
            "The other routing table entries must be absent."
        )
    if set(native_input.keys()) != {expected_key}:
        raise ValueError(f"Expected single top-level key {expected_key!r} for {task_id}")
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
