#!/usr/bin/env python3
"""Local media and metadata checks for four tasks."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
from typing import Any

TASKS = (
    "std-music-m3u8-pls-playlist-sync",
    "std-comic-cbz-cbr-archive-lint",
    "std-controlled-vocab-skos-lint",
    "std-archival-retention-schedule",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "playlist_sync": "std-music-m3u8-pls-playlist-sync",
    "cbz_lint": "std-comic-cbz-cbr-archive-lint",
    "skos_lint": "std-controlled-vocab-skos-lint",
    "retention_eval": "std-archival-retention-schedule",
}

_IMG_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
_ISO_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _sloads(text: str) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k] = v
        return out

    return json.loads(text, parse_constant=_deny, object_pairs_hook=_hook)


def _int(v: Any) -> int | None:
    return v if (isinstance(v, int) and not isinstance(v, bool)) else None


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _norm_rel(path: Any) -> str | None:
    if not isinstance(path, str) or not path or "\x00" in path or "\\" in path or path.startswith("/"):
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", path) or path.endswith("/") or any(ord(ch) < 32 for ch in path):
        return None
    segs: list[str] = []
    for seg in path.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            return None
        segs.append(seg)
    return "/".join(segs) if segs else None


def _parse_iso_date(s: Any) -> date | None:
    if not isinstance(s, str):
        return None
    m = _ISO_DATE_RE.match(s.strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


# std-music-m3u8-pls-playlist-sync
def _t_playlist_sync(raw: str) -> dict[str, Any]:
    tid = "std-music-m3u8-pls-playlist-sync"
    sp = _sloads(raw).get("playlist_sync")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    ptext = sp.get("playlist_text")
    lib = sp.get("library_paths")
    if ptext is None or lib is None or (isinstance(ptext, str) and not ptext.strip()):
        return _err(tid, "needs_more_data", "MISSING_PLAYLIST")
    if not isinstance(ptext, str) or not isinstance(lib, list):
        return _err(tid, "invalid", "BAD_PLAYLIST_SPEC")
    lib_set: set[str] = set()
    for lp in lib:
        np = _norm_rel(lp)
        if np is None:
            return _err(tid, "invalid", "BAD_PATH")
        lib_set.add(np)
    lines = [ln.strip() for ln in ptext.removeprefix("\ufeff").splitlines() if ln.strip()]
    if not lines:
        return _err(tid, "needs_more_data", "MISSING_PLAYLIST")
    tracks: list[tuple[str, int]] = []
    if lines[0].upper() == "#EXTM3U":
        fmt = "m3u8"
        cur_dur = None
        for ln in lines[1:]:
            if ln.upper().startswith("#EXTINF:"):
                if cur_dur is not None or not re.fullmatch(r"#EXTINF:[0-9]{1,12},.*", ln, re.IGNORECASE):
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                rest = ln[8:]
                sec_str = rest.split(",", 1)[0].strip()
                try:
                    sec = int(sec_str)
                except ValueError:
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                if sec < 0:
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                cur_dur = sec
            elif ln.startswith("#"):
                continue
            else:
                np = _norm_rel(ln.replace("\\", "/"))
                if np is None:
                    return _err(tid, "invalid", "BAD_PATH")
                if cur_dur is None:
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                tracks.append((np, cur_dur))
                cur_dur = None
        if cur_dur is not None:
            return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
    elif lines[0].lower() == "[playlist]":
        fmt = "pls"
        files_m: dict[int, str] = {}
        lens_m: dict[int, int] = {}
        fields: set[str] = set()
        declared = None
        for ln in lines[1:]:
            if "=" not in ln:
                return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
            k, v = ln.split("=", 1)
            kl = k.strip().lower()
            v = v.strip()
            mf = re.match(r"^file([0-9]+)$", kl)
            ml = re.match(r"^length([0-9]+)$", kl)
            field = k.strip().lower()
            if field in fields or not re.fullmatch(r"(?:file|length|title)[1-9][0-9]{0,5}|numberofentries|version", field):
                return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
            fields.add(field)
            if field == "numberofentries":
                if not re.fullmatch("[0-9]{1,6}", v):
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                declared = int(v)
            if field.startswith("length") and not re.fullmatch("[0-9]{1,12}", v):
                return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
            if mf:
                np = _norm_rel(v.replace("\\", "/"))
                if np is None:
                    return _err(tid, "invalid", "BAD_PATH")
                files_m[int(mf.group(1))] = np
            elif ml:
                try:
                    sec = int(v)
                except ValueError:
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                if sec < 0:
                    return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                lens_m[int(ml.group(1))] = sec
        if (set(files_m) != set(lens_m) or set(files_m) != set(range(1, len(files_m)+1))
                or (declared is not None and declared != len(files_m))
                or any(int(key[5:]) not in files_m for key in fields if key.startswith("title"))):
            return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
        for idx in sorted(files_m.keys()):
            tracks.append((files_m[idx], lens_m.get(idx, 0)))
    else:
        return _err(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
    if not tracks:
        return _err(tid, "needs_more_data", "MISSING_PLAYLIST")
    found = [p for p, _ in tracks if p in lib_set]
    missing = [p for p, _ in tracks if p not in lib_set]
    return {
        "all_present": len(missing) == 0,
        "format": fmt,
        "found_tracks": found,
        "missing_tracks": missing,
        "status": "valid",
        "task_id": tid,
        "total_seconds": sum(d for _, d in tracks),
        "track_count": len(tracks),
    }


# std-comic-cbz-cbr-archive-lint
def _nat_key(p: str) -> tuple[tuple[int, Any], ...]:
    return tuple((0, int(tok)) if tok.isascii() and tok.isdigit() else (1, tok.lower()) for tok in re.findall(r"[0-9]+|[^0-9]+", p))


def _t_cbz_lint(raw: str) -> dict[str, Any]:
    tid = "std-comic-cbz-cbr-archive-lint"
    sp = _sloads(raw).get("cbz_lint")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    entries = sp.get("entries")
    decl = sp.get("declared_page_count")
    if entries is None or entries == []:
        return _err(tid, "needs_more_data", "EMPTY_ARCHIVE")
    if not isinstance(entries, list) or (decl is not None and (_int(decl) is None or _int(decl) < 0)):  # type: ignore[operator]
        return _err(tid, "invalid", "BAD_CBZ_SPEC")
    junk: list[str] = []
    images: list[str] = []
    other: list[str] = []
    has_ci = False
    members: set[str] = set()
    for e in entries:
        np = _norm_rel(e)
        if np is None:
            return _err(tid, "invalid", "BAD_PATH")
        if np in members or len(np) > 4096:
            return _err(tid, "invalid", "BAD_CBZ_SPEC")
        members.add(np)
        base = Path(np).name
        if "__MACOSX" in np.split("/") or base.startswith("._") or base.lower() in (".ds_store", "thumbs.db", "desktop.ini"):
            junk.append(np)
        elif base.lower() == "comicinfo.xml":
            if has_ci:
                return _err(tid, "invalid", "BAD_CBZ_SPEC")
            has_ci = True
        elif Path(np).suffix.lower() in _IMG_EXTS:
            images.append(np)
        else:
            other.append(np)
    if not images:
        return _err(tid, "invalid", "BAD_CBZ_SPEC")
    lex_sorted = sorted(images)
    nat_sorted = sorted(images, key=_nat_key)
    order_ok = lex_sorted == nat_sorted
    count_ok = True if decl is None else (len(images) == decl)
    issues: list[str] = []
    if junk:
        issues.append("JUNK_FILES_PRESENT")
    if other:
        issues.append("NON_IMAGE_ENTRIES")
    if not order_ok:
        issues.append("UNPADDED_NUMERIC_ORDER")
    if not count_ok:
        issues.append("PAGE_COUNT_MISMATCH")
    return {
        "compliant": len(issues) == 0,
        "has_comicinfo": has_ci,
        "issues": sorted(issues),
        "junk_files": sorted(junk),
        "lex_matches_natural": order_ok,
        "natural_page_order": nat_sorted,
        "non_image_files": sorted(other),
        "page_count": len(images),
        "status": "valid",
        "task_id": tid,
    }


# std-controlled-vocab-skos-lint
def _t_skos_lint(raw: str) -> dict[str, Any]:
    tid = "std-controlled-vocab-skos-lint"
    sp = _sloads(raw).get("skos_lint")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    concepts = sp.get("concepts")
    tops = sp.get("top_concepts", [])
    if concepts is None or concepts == []:
        return _err(tid, "needs_more_data", "EMPTY_SCHEME")
    if not isinstance(concepts, list) or not isinstance(tops, list) or not all(isinstance(t, str) for t in tops):
        return _err(tid, "invalid", "BAD_SKOS_SPEC")
    cmap: dict[str, dict[str, Any]] = {}
    for c in concepts:
        if not isinstance(c, dict):
            return _err(tid, "invalid", "BAD_SKOS_SPEC")
        cid = c.get("id")
        pls = c.get("pref_labels")
        br = c.get("broader", [])
        nr = c.get("narrower", [])
        if (
            not isinstance(cid, str) or not cid.strip() or cid in cmap
            or not isinstance(pls, dict) or not pls
            or not all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip() for k, v in pls.items())
            or not isinstance(br, list) or not all(isinstance(x, str) for x in br)
            or not isinstance(nr, list) or not all(isinstance(x, str) for x in nr)
        ):
            return _err(tid, "invalid", "BAD_SKOS_SPEC")
        if (len(pls) != len({k.lower() for k in pls}) or
                any(not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", k) for k in pls)):
            return _err(tid, "invalid", "BAD_SKOS_SPEC")
        cmap[cid] = {"pref_labels": pls, "broader": set(br), "narrower": set(nr)}
    top_set = set(tops)
    if any(t not in cmap for t in top_set):
        return _err(tid, "invalid", "UNKNOWN_CONCEPT_REF")
    for cid, inf in cmap.items():
        if any(x not in cmap for x in inf["broader"]) or any(x not in cmap for x in inf["narrower"]):
            return _err(tid, "invalid", "UNKNOWN_CONCEPT_REF")
    # Check duplicate prefLabels per language
    lbl_owners: dict[tuple[str, str], list[str]] = {}
    for cid in sorted(cmap):
        for lang, lbl in cmap[cid]["pref_labels"].items():
            lbl_owners.setdefault((lang.lower(), lbl.strip().lower()), []).append(cid)
    dup_labels = [
        {"concepts": owners, "label": lbl, "lang": lang}
        for (lang, lbl), owners in sorted(lbl_owners.items()) if len(owners) > 1
    ]
    # Check broader/narrower symmetry
    asym: list[list[str]] = []
    for cid in sorted(cmap):
        for b in sorted(cmap[cid]["broader"]):
            if cid not in cmap[b]["narrower"]:
                asym.append([cid, b])
        for n in sorted(cmap[cid]["narrower"]):
            if cid not in cmap[n]["broader"]:
                asym.append([n, cid])
    asym = sorted(list(x) for x in {tuple(p) for p in asym})
    # Check broader cycles via Kahn
    indeg = {cid: len(cmap[cid]["broader"]) for cid in cmap}
    children: dict[str, list[str]] = {cid: [] for cid in cmap}
    for cid, inf in cmap.items():
        for b in inf["broader"]:
            children[b].append(cid)
    q = sorted(k for k, v in indeg.items() if v == 0)
    visited = 0
    while q:
        u = q.pop(0)
        visited += 1
        for v in children[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    has_cycle = visited != len(cmap)
    orphans = sorted(cid for cid, inf in cmap.items() if cid not in top_set and not inf["broader"])
    issues: list[str] = []
    if dup_labels:
        issues.append("DUPLICATE_PREFLABEL")
    if asym:
        issues.append("ASYMMETRIC_BROADER_NARROWER")
    if has_cycle:
        issues.append("BROADER_CYCLE")
    if orphans:
        issues.append("ORPHAN_CONCEPTS")
    return {
        "asymmetric_pairs": asym,
        "compliant": len(issues) == 0,
        "concept_count": len(cmap),
        "duplicate_pref_labels": dup_labels,
        "has_cycle": has_cycle,
        "issues": sorted(issues),
        "orphan_concepts": orphans,
        "status": "valid",
        "task_id": tid,
    }


# std-archival-retention-schedule
def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return date(d.year + years, 2, 28)


def _t_retention(raw: str) -> dict[str, Any]:
    tid = "std-archival-retention-schedule"
    sp = _sloads(raw).get("retention_eval")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    recs, rules, ev_raw = sp.get("records"), sp.get("rules"), sp.get("eval_date")
    if recs is None or rules is None or ev_raw is None or recs == [] or rules == []:
        return _err(tid, "needs_more_data", "MISSING_FIELDS")
    ev_d = _parse_iso_date(ev_raw)
    if not isinstance(recs, list) or not isinstance(rules, list) or ev_d is None:
        return _err(tid, "invalid", "BAD_RETENTION_SPEC")
    rmap: dict[str, tuple[int, str]] = {}
    for r in rules:
        if not isinstance(r, dict):
            return _err(tid, "invalid", "BAD_RETENTION_SPEC")
        rt = r.get("record_type")
        yrs = _int(r.get("retain_years"))
        disp = r.get("disposition")
        if (
            not isinstance(rt, str) or not rt.strip() or rt in rmap
            or yrs is None or yrs < 0 or yrs > 200
            or disp not in ("destroy", "transfer_archive")
        ):
            return _err(tid, "invalid", "BAD_RETENTION_SPEC")
        rmap[rt] = (yrs, disp)
    decisions: list[dict[str, Any]] = []
    counts = {"destroy": 0, "hold": 0, "retain": 0, "transfer_archive": 0}
    seen_ids: set[str] = set()
    for rec in recs:
        if not isinstance(rec, dict):
            return _err(tid, "invalid", "BAD_RETENTION_SPEC")
        rid = rec.get("id")
        rt = rec.get("record_type")
        td = _parse_iso_date(rec.get("trigger_date"))
        hold = rec.get("legal_hold", False)
        if not isinstance(rid, str) or not rid.strip() or rid in seen_ids or not isinstance(rt, str) or td is None or not isinstance(hold, bool):
            return _err(tid, "invalid", "BAD_RETENTION_SPEC")
        if rt not in rmap:
            return _err(tid, "invalid", "UNKNOWN_RECORD_TYPE")
        seen_ids.add(rid)
        yrs, disp = rmap[rt]
        if td.year + yrs > 9999:
            return _err(tid, "invalid", "BAD_RETENTION_SPEC")
        exp_d = _add_years(td, yrs)
        if hold:
            act = "hold"
        elif ev_d >= exp_d:
            act = disp
        else:
            act = "retain"
        counts[act] += 1
        decisions.append({
            "action": act,
            "expiration_date": exp_d.isoformat(),
            "id": rid,
            "legal_hold": hold,
            "record_type": rt,
        })
    decisions.sort(key=lambda x: x["id"])
    return {
        "action_counts": counts,
        "decisions": decisions,
        "eval_date": ev_d.isoformat(),
        "record_count": len(decisions),
        "status": "valid",
        "task_id": tid,
    }


HANDLERS = {
    "std-music-m3u8-pls-playlist-sync": _t_playlist_sync,
    "std-comic-cbz-cbr-archive-lint": _t_cbz_lint,
    "std-controlled-vocab-skos-lint": _t_skos_lint,
    "std-archival-retention-schedule": _t_retention,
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
    tid = req.get("task_id")
    inp = req.get("input")
    if not isinstance(tid, str) or tid not in TASK_SET:
        raise ValueError("unknown task_id")
    if not isinstance(inp, dict) or len(inp) != 1:
        raise ValueError("input must be a single-key JSON object")
    only_key = next(iter(inp.keys()))
    if KEY_TO_TASK.get(only_key) != tid:
        raise ValueError("input top-level key does not match task_id")
    raw = json.dumps(inp, separators=(",", ":"), ensure_ascii=False)
    return json.dumps(compute_for_input(tid, raw), sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(Path(args.input).read_text(encoding="utf-8")))
        return 0
    except ValueError as exc:
        print(f"FIX: {exc}")
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
