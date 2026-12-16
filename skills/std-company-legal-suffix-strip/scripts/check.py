from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "company_name": "std-company-legal-suffix-strip",
    "person_name": "std-person-name-parse-split",
    "md_graph": "std-obsidian-backlink-orphan-map",
    "tf_orphan": "std-terraform-state-orphan-audit",
    "fuzzy_canon": "std-lookup-fuzzy-canon-map",
}

MULTI_FORMS = (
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
SINGLE_FORMS = {
    "inc": "INC", "incorporated": "INC", "llc": "LLC", "llp": "LLP", "lp": "LP",
    "ltd": "LTD", "limited": "LTD", "corp": "CORP", "corporation": "CORP",
    "co": "CO", "company": "CO", "plc": "PLC", "gmbh": "GMBH", "ag": "AG",
    "kg": "KG", "sa": "SA", "sas": "SAS", "srl": "SRL", "bv": "BV", "nv": "NV",
    "kk": "KK", "ab": "AB", "as": "AS", "oy": "OY",
}
PREFIX_MAP = {
    "dr": "Dr", "mr": "Mr", "mrs": "Mrs", "ms": "Ms", "mx": "Mx", "prof": "Prof",
    "rev": "Rev", "hon": "Hon", "sir": "Sir", "capt": "Capt", "col": "Col",
    "gen": "Gen", "lt": "Lt", "sgt": "Sgt",
}
SUFFIX_MAP = {
    "jr": "Jr", "sr": "Sr", "ii": "II", "iii": "III", "iv": "IV", "v": "V",
    "phd": "PhD", "md": "MD", "jd": "JD", "esq": "Esq", "dds": "DDS",
    "dvm": "DVM", "mba": "MBA",
}
PARTICLES2 = frozenset({
    ("de", "la"), ("van", "der"), ("van", "den"), ("von", "der"),
    ("de", "los"), ("de", "las"), ("da", "silva"), ("van", "de"),
})
PARTICLES1 = frozenset({
    "da", "de", "del", "della", "di", "du", "la", "le", "st", "van", "von",
    "bin", "al", "san", "santa",
})


def _strict_loads(text: str) -> Any:
    def _bad(tok: str) -> Any:
        raise ValueError(f"bad constant {tok!r}")

    def _uniq(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"duplicate key {k!r}")
            d[k] = v
        return d

    def _finite(x: Any) -> None:
        if isinstance(x, float) and not math.isfinite(x):
            raise ValueError("non-finite float")
        if isinstance(x, dict):
            for v in x.values():
                _finite(v)
        elif isinstance(x, list):
            for v in x:
                _finite(v)

    obj = json.loads(text, parse_constant=_bad, object_pairs_hook=_uniq)
    _finite(obj)
    return obj


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _norm_path(p: str) -> str | None:
    if not isinstance(p, str):
        return None
    s = p.strip()
    if not s or s.startswith("/") or "\\" in s or "\x00" in s or ":" in s.split("/", 1)[0]:
        return None
    st: list[str] = []
    for seg in s.split("/"):
        if not seg or seg == ".":
            continue
        if seg == "..":
            if not st:
                return None
            st.pop()
        else:
            st.append(seg)
    return "/".join(st) if st else None


def _verify_company(payload: Any) -> dict[str, Any]:
    tid = "std-company-legal-suffix-strip"
    out: dict[str, Any] = {
        "task_id": tid, "status": "invalid", "original": None,
        "base_name": None, "normalized_key": None, "legal_suffixes": [], "errors": [],
    }
    if not isinstance(payload, dict) or set(payload) != {"name"} or not isinstance(payload["name"], str):
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    raw = payload["name"].strip()
    if not raw:
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_NAME"]
        return out
    out["original"] = raw
    if not raw.isascii():
        out["errors"] = ["NON_ASCII_NAME"]
        return out
    words = [re.sub(r"[^A-Za-z0-9'-]", "", w).strip("'-") for w in re.split(r"[\s,;/]+", re.sub(r"\s*&\s*", " and ", raw)) if w]
    words = [w for w in words if w]
    lows = [w.lower().replace(".", "") for w in words]
    found: list[str] = []
    while words:
        hit = False
        for seq, label in MULTI_FORMS:
            m = len(seq)
            if len(lows) >= m and tuple(lows[-m:]) == seq:
                found.append(label)
                words, lows = words[:-m], lows[:-m]
                while words and lows[-1] == "and":
                    words.pop()
                    lows.pop()
                hit = True
                break
        if hit:
            continue
        if lows[-1] in SINGLE_FORMS:
            found.append(SINGLE_FORMS[lows[-1]])
            words.pop()
            lows.pop()
            while words and lows[-1] == "and":
                words.pop()
                lows.pop()
            continue
        break
    found.reverse()
    out["legal_suffixes"] = found
    if not words:
        out["errors"] = ["EMPTY_BASE_NAME"]
        return out
    out["status"] = "valid"
    out["base_name"] = " ".join(words)
    out["normalized_key"] = " ".join(lows)
    return out


def _verify_person(payload: Any) -> dict[str, Any]:
    tid = "std-person-name-parse-split"
    out: dict[str, Any] = {
        "task_id": tid, "status": "invalid", "prefix": None,
        "given": None, "middle": None, "surname": None, "suffix": None, "errors": [],
    }
    if not isinstance(payload, dict) or set(payload) != {"name"} or not isinstance(payload["name"], str):
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    raw = payload["name"].strip()
    if not raw:
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_NAME"]
        return out
    if not re.fullmatch(r"[A-Za-z .,'-]+", raw) or not re.search(r"[A-Za-z]", raw):
        out["errors"] = ["INVALID_NAME_CHARS"]
        return out
    segs = [p.strip() for p in raw.split(",")]
    prefix = suffix = None
    if len(segs) > 2:
        t3 = segs[-1].split()
        if len(segs) == 3 and len(t3) == 1 and t3[0].rstrip(".,").lower() in SUFFIX_MAP:
            suffix = SUFFIX_MAP[t3[0].rstrip(".,").lower()]
            segs = segs[:2]
        else:
            out["errors"] = ["MALFORMED_NAME"]
            return out
    if len(segs) == 2:
        if not segs[0] or not segs[1]:
            out["errors"] = ["MALFORMED_NAME"]
            return out
        rt = segs[1].split()
        if len(rt) == 1 and rt[0].rstrip(".,").lower() in SUFFIX_MAP:
            if suffix is not None:
                out["errors"] = ["CONFLICTING_SUFFIX"]
                return out
            suffix = SUFFIX_MAP[rt[0].rstrip(".,").lower()]
            mode_lf, toks, sur = False, segs[0].split(), []
        else:
            mode_lf, toks, sur = True, rt, segs[0].split()
    else:
        mode_lf, toks, sur = False, raw.split(), []
    if mode_lf:
        if toks and toks[0].rstrip(".,").lower() in PREFIX_MAP:
            prefix = PREFIX_MAP[toks.pop(0).rstrip(".,").lower()]
        if toks and toks[-1].rstrip(".,").lower() in SUFFIX_MAP:
            if suffix is not None:
                out["errors"] = ["CONFLICTING_SUFFIX"]
                return out
            suffix = SUFFIX_MAP[toks.pop().rstrip(".,").lower()]
        if toks and toks[-1].rstrip(".,").lower() in SUFFIX_MAP:
            out["errors"] = ["CONFLICTING_SUFFIX"]
            return out
        if not toks or not sur:
            out["errors"] = ["INCOMPLETE_NAME"]
            return out
        if not all(re.search(r"[A-Za-z]", t) for t in toks + sur):
            out["errors"] = ["INVALID_NAME_CHARS"]
            return out
        given, middle, surname = toks[0], (" ".join(toks[1:]) if len(toks) > 1 else None), " ".join(sur)
    else:
        if toks and toks[0].rstrip(".,").lower() in PREFIX_MAP:
            prefix = PREFIX_MAP[toks.pop(0).rstrip(".,").lower()]
        if toks and toks[-1].rstrip(".,").lower() in SUFFIX_MAP:
            if suffix is not None:
                out["errors"] = ["CONFLICTING_SUFFIX"]
                return out
            suffix = SUFFIX_MAP[toks.pop().rstrip(".,").lower()]
        if toks and toks[-1].rstrip(".,").lower() in SUFFIX_MAP:
            out["errors"] = ["CONFLICTING_SUFFIX"]
            return out
        if len(toks) < 2:
            out["errors"] = ["INCOMPLETE_NAME"]
            return out
        if not all(re.search(r"[A-Za-z]", t) for t in toks):
            out["errors"] = ["INVALID_NAME_CHARS"]
            return out
        given, rem = toks[0], toks[1:]
        idx = len(rem) - 1
        while idx >= 1:
            if idx >= 2 and (rem[idx - 2].rstrip(".,").lower(), rem[idx - 1].rstrip(".,").lower()) in PARTICLES2:
                idx -= 2
                continue
            if rem[idx - 1].rstrip(".,").lower() in PARTICLES1:
                idx -= 1
                continue
            break
        middle = " ".join(rem[:idx]) if idx > 0 else None
        surname = " ".join(rem[idx:])
    out.update({"status": "valid", "prefix": prefix, "given": given, "middle": middle, "surname": surname, "suffix": suffix})
    return out


def _mask_md(body: str) -> str:
    kept: list[str] = []
    fch, flen = None, 0
    for ln in body.splitlines():
        if fch is None:
            if ln.startswith("    ") or ln.startswith("\t"):
                continue
            m = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", ln)
            if m and (m.group(1)[0] == "~" or "`" not in m.group(2)):
                fch, flen = m.group(1)[0], len(m.group(1))
                continue
            kept.append(ln)
        else:
            cm = re.match(r"^ {0,3}(`{3,}|~{3,})[ \t]*$", ln)
            if cm and cm.group(1)[0] == fch and len(cm.group(1)) >= flen:
                fch, flen = None, 0
    s = "\n".join(kept)
    buf: list[str] = []
    i, n = 0, len(s)
    while i < n:
        if s[i] == "\\":
            buf.append(s[i : i + 2])
            i += 2
        elif s[i] == "`":
            j = i
            while j < n and s[j] == "`":
                j += 1
            tlen = j - i
            k, end = j, -1
            while k < n:
                if s[k] == "`":
                    e = k
                    while e < n and s[e] == "`":
                        e += 1
                    if e - k == tlen:
                        end = e
                        break
                    k = e
                else:
                    k += 1
            if end != -1:
                buf.append(" ")
                i = end
            else:
                buf.append(s[i:j])
                i = j
        else:
            buf.append(s[i])
            i += 1
    return "".join(buf)


def _escaped(s: str, pos: int) -> bool:
    c, j = 0, pos - 1
    while j >= 0 and s[j] == "\\":
        c += 1
        j -= 1
    return c % 2 == 1


def _verify_md_graph(payload: Any) -> dict[str, Any]:
    tid = "std-obsidian-backlink-orphan-map"
    out: dict[str, Any] = {
        "task_id": tid, "status": "invalid", "note_count": 0,
        "edges": [], "broken_links": [], "self_loops": [], "orphan_notes": [], "errors": [],
    }
    if not isinstance(payload, dict) or set(payload) != {"notes"} or not isinstance(payload["notes"], dict) or not payload["notes"]:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    notes: dict[str, str] = {}
    for k, v in payload["notes"].items():
        if not isinstance(k, str) or not isinstance(v, str):
            out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
            return out
        nk = _norm_path(k)
        if nk is None or not nk.endswith(".md") or nk in notes:
            out["errors"] = ["INVALID_NOTE_PATH"]
            return out
        notes[nk] = v
    stems: dict[str, list[str]] = {}
    for p in sorted(notes):
        stems.setdefault(p.rsplit("/", 1)[-1][:-3], []).append(p)
    errs: set[str] = set()
    edges: set[tuple[str, str]] = set()
    broken: set[tuple[str, str]] = set()
    loops: set[str] = set()
    inbound = {p: 0 for p in notes}
    for src, body in sorted(notes.items()):
        clean = _mask_md(body)
        wspans: list[tuple[int, int]] = []
        for m in re.finditer(r"!?\[\[([^\[\]\n]+)\]\]", clean):
            if _escaped(clean, m.start()):
                continue
            wspans.append((m.start(), m.end()))
            tgt = m.group(1).strip().split("|", 1)[0].strip().split("#", 1)[0].strip()
            if not tgt:
                continue
            cand = tgt if tgt.endswith(".md") else f"{tgt}.md"
            dst: str | None = None
            if "/" in tgt:
                nc = _norm_path(cand)
                if nc in notes:
                    dst = nc
            else:
                bdir = src.rsplit("/", 1)[0] if "/" in src else ""
                rc = _norm_path(f"{bdir}/{cand}" if bdir else cand)
                if rc in notes:
                    dst = rc
                elif cand in notes:
                    dst = cand
                else:
                    ms = stems.get(tgt[:-3] if tgt.endswith(".md") else tgt, [])
                    if len(ms) == 1:
                        dst = ms[0]
                    elif len(ms) > 1:
                        errs.add("AMBIGUOUS_WIKILINK")
                        broken.add((src, tgt))
                        continue
            if dst is None:
                errs.add("BROKEN_LINK")
                broken.add((src, tgt))
            elif dst == src:
                errs.add("SELF_LOOP")
                loops.add(src)
                edges.add((src, dst))
            else:
                edges.add((src, dst))
                inbound[dst] += 1
        for m in re.finditer(r"!?\[[^\]\n]*\]\(([^()\s\n]+)\)", clean):
            if _escaped(clean, m.start()) or any(a <= m.start() < b for a, b in wspans):
                continue
            href = m.group(1).strip()
            if href.lower().startswith(("http://", "https://", "mailto:")) or href.startswith("#"):
                continue
            path_part = href.split("#", 1)[0].strip()
            if not path_part:
                continue
            bdir = src.rsplit("/", 1)[0] if "/" in src else ""
            dst = _norm_path(f"{bdir}/{path_part}" if bdir else path_part)
            if dst is None or dst not in notes:
                errs.add("BROKEN_LINK")
                broken.add((src, path_part))
            elif dst == src:
                errs.add("SELF_LOOP")
                loops.add(src)
                edges.add((src, dst))
            else:
                edges.add((src, dst))
                inbound[dst] += 1
    orphans = sorted(p for p, c in inbound.items() if c == 0)
    if orphans:
        errs.add("ORPHAN_NOTE")
    el = sorted(errs)
    out.update({
        "status": "valid" if not el else "invalid",
        "note_count": len(notes),
        "edges": [[a, b] for a, b in sorted(edges)],
        "broken_links": [{"source": s, "raw_target": t} for s, t in sorted(broken)],
        "self_loops": sorted(loops),
        "orphan_notes": orphans,
        "errors": el,
    })
    return out


def _verify_tf_orphan(payload: Any) -> dict[str, Any]:
    tid = "std-terraform-state-orphan-audit"
    out: dict[str, Any] = {
        "task_id": tid, "status": "invalid", "serial": None,
        "managed_in_sync": [], "drifted": [], "tainted": [],
        "missing_in_cloud": [], "orphans": [], "errors": [],
    }
    if not isinstance(payload, dict) or set(payload) != {"tfstate", "cloud_inventory"}:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    tfs, inv = payload["tfstate"], payload["cloud_inventory"]
    if not isinstance(tfs, dict) or not isinstance(inv, list) or not tfs:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    errs: set[str] = set()
    if type(tfs.get("version")) is not int or tfs.get("version") != 4:
        errs.add("UNSUPPORTED_STATE_VERSION")
    ser = tfs.get("serial")
    if type(ser) is not int or ser < 0:
        errs.add("INVALID_SERIAL")
        ser = None
    out["serial"] = ser
    res_list = tfs.get("resources")
    if not isinstance(res_list, list):
        out["errors"] = sorted(errs | {"INVALID_RESOURCES"})
        return out
    managed: dict[str, tuple[str, dict[str, Any], bool]] = {}
    tainted: set[str] = set()
    for r in res_list:
        if not isinstance(r, dict):
            errs.add("INVALID_RESOURCES")
            continue
        mode = r.get("mode", "managed")
        if mode == "data":
            continue
        if mode != "managed":
            errs.add("INVALID_RESOURCE_MODE")
            continue
        rt, insts = r.get("type"), r.get("instances")
        if not isinstance(rt, str) or not rt.strip() or not isinstance(insts, list):
            errs.add("INVALID_RESOURCES")
            continue
        for ins in insts:
            if not isinstance(ins, dict) or not isinstance(ins.get("attributes"), dict):
                errs.add("INVALID_RESOURCES")
                continue
            rid = ins["attributes"].get("id")
            if not isinstance(rid, str) or not rid.strip():
                errs.add("MISSING_RESOURCE_ID")
                continue
            rkey = rid.strip()
            if rkey in managed:
                errs.add("DUPLICATE_STATE_ID")
                continue
            st_val = ins.get("status")
            if st_val is not None and st_val != "tainted":
                errs.add("INVALID_INSTANCE_STATUS")
            t = st_val == "tainted"
            if t:
                tainted.add(rkey)
            managed[rkey] = (rt.strip(), {k: v for k, v in ins["attributes"].items() if k != "id"}, t)
    cloud: dict[str, tuple[str, dict[str, Any]]] = {}
    for item in inv:
        if not isinstance(item, dict):
            errs.add("INVALID_CLOUD_ITEM")
            continue
        cid, ct, ca = item.get("id"), item.get("type"), item.get("attrs", {})
        if not isinstance(cid, str) or not cid.strip() or not isinstance(ct, str) or not ct.strip() or not isinstance(ca, dict):
            errs.add("INVALID_CLOUD_ITEM")
            continue
        ck = cid.strip()
        if "id" in ca and (not isinstance(ca["id"], str) or ca["id"].strip() != ck):
            errs.add("CONFLICTING_CLOUD_ID")
            continue
        if ck in cloud:
            errs.add("DUPLICATE_CLOUD_ID")
            continue
        cloud[ck] = (ct.strip(), {k: v for k, v in ca.items() if k != "id"})
    sync, drift, missing = [], [], []
    orphans = sorted(set(cloud) - set(managed))
    for rid in sorted(managed):
        mt, ma, is_t = managed[rid]
        if rid not in cloud:
            missing.append(rid)
            continue
        ct, ca = cloud[rid]
        ch = (["type"] if mt != ct else []) + [
            k for k in sorted(set(ma) | set(ca))
            if k not in ma or k not in ca or not _eq(ma[k], ca[k])
        ]
        if ch:
            drift.append({"id": rid, "changed_keys": sorted(ch)})
        elif not is_t:
            sync.append(rid)
    if drift:
        errs.add("DRIFT_DETECTED")
    if tainted:
        errs.add("TAINTED_RESOURCE")
    if missing:
        errs.add("MISSING_IN_CLOUD")
    if orphans:
        errs.add("ORPHAN_RESOURCE")
    el = sorted(errs)
    out.update({
        "status": "valid" if not el else "invalid",
        "managed_in_sync": sync, "drifted": drift, "tainted": sorted(tainted),
        "missing_in_cloud": missing, "orphans": orphans, "errors": el,
    })
    return out


def _verify_fuzzy(payload: Any) -> dict[str, Any]:
    tid = "std-lookup-fuzzy-canon-map"
    out: dict[str, Any] = {
        "task_id": tid, "status": "invalid", "mappings": [],
        "matched_count": 0, "unresolved_count": 0, "errors": [],
    }
    if not isinstance(payload, dict) or not payload or not set(payload).issubset({"vocab", "synonyms", "inputs", "max_distance"}):
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    if "vocab" not in payload or "inputs" not in payload or not isinstance(payload["vocab"], list) or not isinstance(payload["inputs"], list) or not payload["vocab"] or not payload["inputs"]:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    md = payload.get("max_distance", 2)
    if type(md) is not int or not (0 <= md <= 2):
        out["errors"] = ["INVALID_MAX_DISTANCE"]
        return out

    def _nl(s: str) -> str:
        return " ".join(re.findall(r"[a-z0-9]+", s.lower()))

    def _dist(a: str, b: str) -> int:
        dp = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            nxt = [i] + [0] * len(b)
            for j, cb in enumerate(b, 1):
                nxt[j] = min(dp[j] + 1, nxt[j - 1] + 1, dp[j - 1] + (0 if ca == cb else 1))
            dp = nxt
        return dp[-1]

    errs: set[str] = set()
    vmap: dict[str, str] = {}
    vset: set[str] = set()
    for v in payload["vocab"]:
        if not isinstance(v, str) or not v.isascii() or not _nl(v):
            errs.add("INVALID_VOCAB")
            continue
        nv = _nl(v)
        if nv in vmap:
            errs.add("DUPLICATE_VOCAB")
        else:
            vmap[nv] = v.strip()
            vset.add(v.strip())
    smap: dict[str, str] = {}
    syns = payload.get("synonyms", {})
    if not isinstance(syns, dict):
        errs.add("INVALID_SYNONYMS")
    else:
        for k, v in syns.items():
            if not isinstance(k, str) or not isinstance(v, str) or not k.isascii() or not v.isascii() or not _nl(k):
                errs.add("INVALID_SYNONYMS")
            elif v.strip() not in vset:
                errs.add("INVALID_SYNONYM_TARGET")
            else:
                nk = _nl(k)
                if nk in vmap and vmap[nk] != v.strip():
                    errs.add("CONFLICTING_SYNONYM")
                elif nk in smap and smap[nk] != v.strip():
                    errs.add("DUPLICATE_SYNONYM")
                else:
                    smap[nk] = v.strip()
    if errs:
        out["errors"] = sorted(errs)
        return out
    maps, mc, uc = [], 0, 0
    for raw in payload["inputs"]:
        if not isinstance(raw, str) or not raw.isascii():
            errs.add("NON_ASCII_INPUT")
            uc += 1
            maps.append({"raw": raw if isinstance(raw, str) else "", "canonical": None, "method": "unmatched", "distance": None})
            continue
        if not _nl(raw):
            errs.add("EMPTY_INPUT_LABEL")
            uc += 1
            maps.append({"raw": raw, "canonical": None, "method": "unmatched", "distance": None})
            continue
        ni = _nl(raw)
        if ni in vmap:
            mc += 1
            maps.append({"raw": raw, "canonical": vmap[ni], "method": "exact", "distance": 0})
        elif ni in smap:
            mc += 1
            maps.append({"raw": raw, "canonical": smap[ni], "method": "synonym", "distance": 0})
        else:
            scored = sorted((_dist(ni, nv), canon) for nv, canon in vmap.items())
            best_d = scored[0][0]
            if best_d > md:
                errs.add("UNMATCHED_INPUT")
                uc += 1
                maps.append({"raw": raw, "canonical": None, "method": "unmatched", "distance": None})
            else:
                ties = [c for d, c in scored if d == best_d]
                if len(ties) == 1:
                    mc += 1
                    maps.append({"raw": raw, "canonical": ties[0], "method": "fuzzy", "distance": best_d})
                else:
                    errs.add("AMBIGUOUS_MATCH")
                    uc += 1
                    maps.append({"raw": raw, "canonical": None, "method": "ambiguous", "distance": best_d})
    el = sorted(errs)
    out.update({"status": "valid" if not el else "invalid", "mappings": maps, "matched_count": mc, "unresolved_count": uc, "errors": el})
    return out


def check_output(mode: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        actual = _strict_loads(output_text)
    except Exception as exc:
        return False, f"FIX: Output must be strict JSON ({exc})."
    if not isinstance(actual, dict):
        return False, "FIX: Output must be a JSON object."

    raw_in = case.get("input")
    if not isinstance(raw_in, str):
        return False, "FIX: Missing case input."
    try:
        parsed_in = _strict_loads(raw_in)
    except Exception:
        return False, "FIX: Invalid case input JSON."
    if not isinstance(parsed_in, dict) or len(parsed_in) != 1:
        return False, "FIX: Case input must have one top-level task key."
    top_key = next(iter(parsed_in))
    tid = KEY_TO_TASK.get(top_key)
    if tid is None:
        return False, "FIX: Unknown task key in input."
    payload = parsed_in[top_key]

    verifiers = {
        "std-company-legal-suffix-strip": _verify_company,
        "std-person-name-parse-split": _verify_person,
        "std-obsidian-backlink-orphan-map": _verify_md_graph,
        "std-terraform-state-orphan-audit": _verify_tf_orphan,
        "std-lookup-fuzzy-canon-map": _verify_fuzzy,
    }
    want = verifiers[tid](payload)
    ok_rt = _eq(actual, want)

    if ok_rt:
        msg_rt = "PASS"
    else:
        msg_rt = (
            "FIX: Output does not match the input payload. Return one JSON object with exact keys "
            "task_id and input matching the table, copying the complete original JSON object into input verbatim."
        )

    if mode == "grade":
        expected = case.get("expected")
        if not ok_rt or (expected is not None and not _eq(actual, expected)):
            return False, "FIX: Graded output does not match expected result."
        return True, "PASS"
    if mode == "runtime":
        return ok_rt, msg_rt
    return False, "FIX: Unknown check mode."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out_text)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
