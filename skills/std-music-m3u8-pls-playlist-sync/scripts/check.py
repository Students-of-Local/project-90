#!/usr/bin/env python3
"""Local media and metadata checks for four tasks."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
from typing import Any

KEY_MAP = {
    "playlist_sync": "std-music-m3u8-pls-playlist-sync",
    "cbz_lint": "std-comic-cbz-cbr-archive-lint",
    "skos_lint": "std-controlled-vocab-skos-lint",
    "retention_eval": "std-archival-retention-schedule",
}

I_EXT = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ISO_P = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _deny_c(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _jload(s: str) -> Any:
    def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("dup")
            d[k] = v
        return d

    return json.loads(s, parse_constant=_deny_c, object_pairs_hook=_nd)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _inum(v: Any) -> int | None:
    return v if (isinstance(v, int) and not isinstance(v, bool)) else None


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _rel(p: Any) -> str | None:
    if not isinstance(p, str) or not p or "\x00" in p or "\\" in p or p.startswith("/"):
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", p) or p.endswith("/") or any(ord(ch) < 32 for ch in p):
        return None
    out: list[str] = []
    for sg in p.split("/"):
        if sg in ("", "."):
            continue
        if sg == "..":
            return None
        out.append(sg)
    return "/".join(out) if out else None


def _isod(s: Any) -> date | None:
    if not isinstance(s, str):
        return None
    m = ISO_P.match(s.strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _eval(tid: str, raw: str) -> dict[str, Any]:
    obj = _jload(raw)
    if tid == "std-music-m3u8-pls-playlist-sync":
        sp = obj.get("playlist_sync")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        pt, lb = sp.get("playlist_text"), sp.get("library_paths")
        if pt is None or lb is None or (isinstance(pt, str) and not pt.strip()):
            return _fail(tid, "needs_more_data", "MISSING_PLAYLIST")
        if not isinstance(pt, str) or not isinstance(lb, list):
            return _fail(tid, "invalid", "BAD_PLAYLIST_SPEC")
        lset = set()
        for x in lb:
            np = _rel(x)
            if np is None:
                return _fail(tid, "invalid", "BAD_PATH")
            lset.add(np)
        lns = [x.strip() for x in pt.removeprefix("\ufeff").splitlines() if x.strip()]
        if not lns:
            return _fail(tid, "needs_more_data", "MISSING_PLAYLIST")
        trs: list[tuple[str, int]] = []
        if lns[0].upper() == "#EXTM3U":
            fmt, cd = "m3u8", None
            for ln in lns[1:]:
                if ln.upper().startswith("#EXTINF:") and (cd is not None or not re.fullmatch("[0-9]{1,12}",ln[8:].split(",",1)[0]) or "," not in ln):
                    return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                if ln.upper().startswith("#EXTINF:"):
                    try:
                        sc = int(ln[8:].split(",", 1)[0].strip())
                    except ValueError:
                        return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                    if sc < 0:
                        return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                    cd = sc
                elif not ln.startswith("#"):
                    np = _rel(ln.replace("\\", "/"))
                    if np is None:
                        return _fail(tid, "invalid", "BAD_PATH")
                    if cd is None:
                        return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                    trs.append((np, cd))
                    cd = None
            if cd is not None:
                return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
        elif lns[0].lower() == "[playlist]":
            fmt, fm, lm = "pls", {}, {}
            fields: set[str] = set()
            declared = None
            for ln in lns[1:]:
                if "=" not in ln:
                    return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                k, v = [z.strip() for z in ln.split("=", 1)]
                mf, ml = re.match(r"^file([0-9]+)$", k.lower()), re.match(r"^length([0-9]+)$", k.lower())
                field = k.strip().lower()
                if field in fields or not re.fullmatch(r"(?:file|length|title)[1-9][0-9]{0,5}|numberofentries|version", field):
                    return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                fields.add(field)
                if field == "numberofentries":
                    if not re.fullmatch("[0-9]{1,6}", v):
                        return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                    declared = int(v)
                if field.startswith("length") and not re.fullmatch("[0-9]{1,12}", v):
                    return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                if mf:
                    np = _rel(v.replace("\\", "/"))
                    if np is None:
                        return _fail(tid, "invalid", "BAD_PATH")
                    fm[int(mf.group(1))] = np
                elif ml:
                    try:
                        sc = int(v)
                    except ValueError:
                        return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                    if sc < 0:
                        return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
                    lm[int(ml.group(1))] = sc
            if (set(fm) != set(lm) or set(fm) != set(range(1, len(fm)+1))
                    or (declared is not None and declared != len(fm))
                    or any(int(key[5:]) not in fm for key in fields if key.startswith("title"))):
                return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
            trs = [(fm[i], lm.get(i, 0)) for i in sorted(fm)]
        else:
            return _fail(tid, "invalid", "BAD_PLAYLIST_SYNTAX")
        if not trs:
            return _fail(tid, "needs_more_data", "MISSING_PLAYLIST")
        fnd = [p for p, _ in trs if p in lset]
        msn = [p for p, _ in trs if p not in lset]
        return {"all_present": not msn, "format": fmt, "found_tracks": fnd, "missing_tracks": msn, "status": "valid", "task_id": tid, "total_seconds": sum(d for _, d in trs), "track_count": len(trs)}

    if tid == "std-comic-cbz-cbr-archive-lint":
        sp = obj.get("cbz_lint")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        en, dc = sp.get("entries"), sp.get("declared_page_count")
        if en is None or en == []:
            return _fail(tid, "needs_more_data", "EMPTY_ARCHIVE")
        if not isinstance(en, list) or (dc is not None and (_inum(dc) is None or _inum(dc) < 0)):  # type: ignore[operator]
            return _fail(tid, "invalid", "BAD_CBZ_SPEC")
        jk, im, ot, hci = [], [], [], False
        members: set[str] = set()
        for e in en:
            np = _rel(e)
            if np is None:
                return _fail(tid, "invalid", "BAD_PATH")
            if np in members or len(np) > 4096:
                return _fail(tid, "invalid", "BAD_CBZ_SPEC")
            members.add(np)
            bs = Path(np).name
            if "__MACOSX" in np.split("/") or bs.startswith("._") or bs.lower() in (".ds_store", "thumbs.db", "desktop.ini"):
                jk.append(np)
            elif bs.lower() == "comicinfo.xml":
                if hci:
                    return _fail(tid, "invalid", "BAD_CBZ_SPEC")
                hci = True
            elif Path(np).suffix.lower() in I_EXT:
                im.append(np)
            else:
                ot.append(np)
        if not im:
            return _fail(tid, "invalid", "BAD_CBZ_SPEC")
        nk = lambda p: tuple((0, int(t)) if t.isascii() and t.isdigit() else (1, t.lower()) for t in re.findall(r"[0-9]+|[^0-9]+", p))
        ns = sorted(im, key=nk)
        ok_o = sorted(im) == ns
        ok_c = dc is None or len(im) == dc
        iss = sorted(
            (["JUNK_FILES_PRESENT"] if jk else [])
            + (["NON_IMAGE_ENTRIES"] if ot else [])
            + (["UNPADDED_NUMERIC_ORDER"] if not ok_o else [])
            + (["PAGE_COUNT_MISMATCH"] if not ok_c else [])
        )
        return {"compliant": not iss, "has_comicinfo": hci, "issues": iss, "junk_files": sorted(jk), "lex_matches_natural": ok_o, "natural_page_order": ns, "non_image_files": sorted(ot), "page_count": len(im), "status": "valid", "task_id": tid}

    if tid == "std-controlled-vocab-skos-lint":
        sp = obj.get("skos_lint")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        cs, tp = sp.get("concepts"), sp.get("top_concepts", [])
        if cs is None or cs == []:
            return _fail(tid, "needs_more_data", "EMPTY_SCHEME")
        if not isinstance(cs, list) or not isinstance(tp, list) or not all(isinstance(x, str) for x in tp):
            return _fail(tid, "invalid", "BAD_SKOS_SPEC")
        cm: dict[str, dict[str, Any]] = {}
        for c in cs:
            if not isinstance(c, dict):
                return _fail(tid, "invalid", "BAD_SKOS_SPEC")
            ci, pl, br, nr = c.get("id"), c.get("pref_labels"), c.get("broader", []), c.get("narrower", [])
            if not isinstance(ci, str) or not ci.strip() or ci in cm or not isinstance(pl, dict) or not pl or not all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip() for k, v in pl.items()) or not isinstance(br, list) or not all(isinstance(x, str) for x in br) or not isinstance(nr, list) or not all(isinstance(x, str) for x in nr):
                return _fail(tid, "invalid", "BAD_SKOS_SPEC")
            if (len(pl) != len({k.lower() for k in pl}) or
                    any(not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", k) for k in pl)):
                return _fail(tid, "invalid", "BAD_SKOS_SPEC")
            cm[ci] = {"pl": pl, "br": set(br), "nr": set(nr)}
        ts = set(tp)
        if any(x not in cm for x in ts) or any(x not in cm for inf in cm.values() for x in (inf["br"] | inf["nr"])):
            return _fail(tid, "invalid", "UNKNOWN_CONCEPT_REF")
        lo: dict[tuple[str, str], list[str]] = {}
        for ci in sorted(cm):
            for lg, lb in cm[ci]["pl"].items():
                lo.setdefault((lg.lower(), lb.strip().lower()), []).append(ci)
        dl = [{"concepts": ow, "label": lb, "lang": lg} for (lg, lb), ow in sorted(lo.items()) if len(ow) > 1]
        ap = set()
        for ci, inf in cm.items():
            for b in inf["br"]:
                if ci not in cm[b]["nr"]:
                    ap.add((ci, b))
            for n in inf["nr"]:
                if ci not in cm[n]["br"]:
                    ap.add((n, ci))
        asym = sorted(list(p) for p in ap)
        ind = {k: len(v["br"]) for k, v in cm.items()}
        ch: dict[str, list[str]] = {k: [] for k in cm}
        for k, v in cm.items():
            for b in v["br"]:
                ch[b].append(k)
        q = sorted(k for k, v in ind.items() if v == 0)
        vis = 0
        while q:
            u = q.pop(0)
            vis += 1
            for w in ch[u]:
                ind[w] -= 1
                if ind[w] == 0:
                    q.append(w)
        cyc = vis != len(cm)
        orp = sorted(k for k, v in cm.items() if k not in ts and not v["br"])
        iss = sorted((["DUPLICATE_PREFLABEL"] if dl else []) + (["ASYMMETRIC_BROADER_NARROWER"] if asym else []) + (["BROADER_CYCLE"] if cyc else []) + (["ORPHAN_CONCEPTS"] if orp else []))
        return {"asymmetric_pairs": asym, "compliant": not iss, "concept_count": len(cm), "duplicate_pref_labels": dl, "has_cycle": cyc, "issues": iss, "orphan_concepts": orp, "status": "valid", "task_id": tid}

    if tid == "std-archival-retention-schedule":
        sp = obj.get("retention_eval")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        rc, rl, ev = sp.get("records"), sp.get("rules"), sp.get("eval_date")
        if rc is None or rl is None or ev is None or rc == [] or rl == []:
            return _fail(tid, "needs_more_data", "MISSING_FIELDS")
        ed = _isod(ev)
        if not isinstance(rc, list) or not isinstance(rl, list) or ed is None:
            return _fail(tid, "invalid", "BAD_RETENTION_SPEC")
        rm = {}
        for r in rl:
            if not isinstance(r, dict):
                return _fail(tid, "invalid", "BAD_RETENTION_SPEC")
            rt, yr, dp = r.get("record_type"), _inum(r.get("retain_years")), r.get("disposition")
            if not isinstance(rt, str) or not rt.strip() or rt in rm or yr is None or not (0 <= yr <= 200) or dp not in ("destroy", "transfer_archive"):
                return _fail(tid, "invalid", "BAD_RETENTION_SPEC")
            rm[rt] = (yr, dp)
        dec, cnt, sn = [], {"destroy": 0, "hold": 0, "retain": 0, "transfer_archive": 0}, set()
        for r in rc:
            if not isinstance(r, dict):
                return _fail(tid, "invalid", "BAD_RETENTION_SPEC")
            ri, rt, td, hl = r.get("id"), r.get("record_type"), _isod(r.get("trigger_date")), r.get("legal_hold", False)
            if not isinstance(ri, str) or not ri.strip() or ri in sn or not isinstance(rt, str) or td is None or not isinstance(hl, bool):
                return _fail(tid, "invalid", "BAD_RETENTION_SPEC")
            if rt not in rm:
                return _fail(tid, "invalid", "UNKNOWN_RECORD_TYPE")
            sn.add(ri)
            if td.year + rm[rt][0] > 9999:
                return _fail(tid, "invalid", "BAD_RETENTION_SPEC")
            yr, dp = rm[rt]
            try:
                ex = td.replace(year=td.year + yr)
            except ValueError:
                ex = date(td.year + yr, 2, 28)
            ac = "hold" if hl else (dp if ed >= ex else "retain")
            cnt[ac] += 1
            dec.append({"action": ac, "expiration_date": ex.isoformat(), "id": ri, "legal_hold": hl, "record_type": rt})
        dec.sort(key=lambda x: x["id"])
        return {"action_counts": cnt, "decisions": dec, "eval_date": ed.isoformat(), "record_count": len(dec), "status": "valid", "task_id": tid}

    raise ValueError("unknown task")


def _infer(raw: str) -> str | None:
    try:
        d = _jload(raw)
    except Exception:
        return None
    return KEY_MAP.get(next(iter(d))) if isinstance(d, dict) and len(d) == 1 else None


def check_output(mode: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        got = _jload(output_text)
    except Exception:
        return False, "FIX: output must be valid JSON without duplicate keys."
    if not isinstance(got, dict):
        return False, "FIX: output must be a JSON object."
    raw = case.get("input", "")
    tid = _infer(raw)
    if tid is None:
        return False, "FIX: input payload does not match any supported Suite 32 task key."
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
