#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-docs-sop-version-history-qa": ('versions', 'signed'),
    "podcast-shownotes-gen": ('guest', 'links'),
    "press-kit-fact-sheet": ('org', 'founded'),
    "readme-badge-audit": ('badges', 'broken'),
    "release-post": ('title', 'cap'),
    "seo-frontmatter-gen": ('headline', 'max_len'),
    "slide-deck-outline-json": ('slides', 'max_b'),
    "style-guide-term-lint": ('terms', 'banned'),
    "transcript-chapters": ('marks',),
    "boardgame-playlog-stats": ('wins', 'plays'),
    "ops-hobby-bird-life-list-diff": ('life', 'trip'),
    "ops-hobby-boardgame-swiss-tourney": ('opps',),
    "ops-hobby-dice-bag-club-ladder": ('rating', 'delta'),
    "ops-hobby-miniature-paint-match": ('rgb_a', 'rgb_b'),
    "ops-hobby-rubiks-wca-avg-ao5": ('times_ms',),
    "csat-verbatim-tagger": ('tags', 'allowed'),
    "support-backlog-age-buckets": ('ages_hr',),
    "repo-citation-cff": ('title', 'ver', 'authors'),
    "semver-bump-calc": ('ver', 'commits'),
    "semver-changelog-links": ('prev_tag', 'cur_tag'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_sop(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs, sg = _pints(f["versions"]), f["signed"]
    if not vs or type(sg) is not bool: return _inv(wf)
    mono = all(vs[i] < vs[i + 1] for i in range(len(vs) - 1))
    return {"task_id": wf, "status": "valid", "monotonic": mono, "sop_ok": mono and sg}

def _r_sn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, ls = f["guest"], _plist(f["links"])
    if not _ok_text(g) or not ls: return _inv(wf)
    return {"task_id": wf, "status": "valid", "guest": g.strip(), "link_count": len(ls)}

def _r_pk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    o, yr = f["org"], f["founded"]
    if not _ok_text(o) or type(yr) is not int or yr < 1800 or yr > 2100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "org": o.strip(), "founded": yr}

def _r_bdg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bs, br = f["badges"], f["broken"]
    if type(bs) is not int or type(br) is not int or bs < 0 or br < 0 or br > bs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ok_badges": bs - br, "readme_ok": br == 0}

def _r_rp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    t, cap = f["title"], f["cap"]
    if not _ok_text(t) or type(cap) is not int or cap <= 0: return _inv(wf)
    s = t.strip()
    return {"task_id": wf, "status": "valid", "post": s[:cap], "truncated": len(s) > cap}

def _r_seo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, ml = f["headline"], f["max_len"]
    if not _ok_text(h) or type(ml) is not int or ml <= 0: return _inv(wf)
    s = h.strip()
    return {"task_id": wf, "status": "valid", "og_title": s[:ml], "fits": len(s) <= ml}

def _r_sl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sl, mb = _pints(f["slides"]), f["max_b"]
    if not sl or type(mb) is not int or mb <= 0: return _inv(wf)
    over = sum(1 for x in sl if x > mb)
    return {"task_id": wf, "status": "valid", "over_slides": over, "deck_ok": over == 0}

def _r_sg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, bn = _plist(f["terms"]), _plist(f["banned"])
    if not ts or bn is None: return _inv(wf)
    hits = sorted(set(ts) & set(bn))
    return {"task_id": wf, "status": "valid", "banned_hits": len(hits), "style_ok": not hits}

def _r_ch(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms = _plist(f["marks"])
    if not ms: return _inv(wf)
    return {"task_id": wf, "status": "valid", "chapter_n": len(ms), "first_mark": ms[0]}

def _r_bg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, p = f["wins"], f["plays"]
    if type(w) is not int or type(p) is not int or p <= 0 or w < 0 or w > p: return _inv(wf)
    return {"task_id": wf, "status": "valid", "win_pct": (w * 100) // p}

def _r_brd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lf, tr = _plist(f["life"]), _plist(f["trip"])
    if not lf or not tr: return _inv(wf)
    lifers = sorted(set(tr) - set(lf))
    return {"task_id": wf, "status": "valid", "lifer_n": len(lifers), "total_life": len(set(lf) | set(tr))}

def _r_sw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op = _pints(f["opps"])
    if not op: return _inv(wf)
    return {"task_id": wf, "status": "valid", "buchholz": sum(op), "rounds": len(op)}

def _r_elo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, dl = f["rating"], f["delta"]
    if type(rt) is not int or type(dl) is not int or rt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "new_rating": rt + dl}

def _r_pt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = _pints(f["rgb_a"]), _pints(f["rgb_b"])
    if not a or not b or len(a) != 3 or len(b) != 3: return _inv(wf)
    dist = abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
    return {"task_id": wf, "status": "valid", "rgb_l1": dist, "close_match": dist <= 30}

def _r_wca(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _pints(f["times_ms"])
    if not ts or len(ts) < 5: return _inv(wf)
    mid = sorted(ts)[1:-1]
    return {"task_id": wf, "status": "valid", "trimmed_avg_ms": sum(mid) // len(mid)}

def _r_cs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, al = _plist(f["tags"]), _plist(f["allowed"])
    if not tg or al is None: return _inv(wf)
    bad = sorted(set(tg) - set(al))
    return {"task_id": wf, "status": "valid", "invalid_tags": len(bad), "taxonomy_ok": not bad}

def _r_bk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag = _pints(f["ages_hr"])
    if not ag: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lt24": sum(1 for x in ag if x < 24), "gt7d": sum(1 for x in ag if x >= 168)}

def _r_cff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    t, v, au = f["title"], f["ver"], _plist(f["authors"])
    if not (_ok_text(t) and _ok_text(v) and au): return _inv(wf)
    return {"task_id": wf, "status": "valid", "cff_ok": True, "author_n": len(au), "version": v.strip()}

def _r_sv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, cs = f["ver"], _plist(f["commits"])
    if not _ok_text(v) or not cs: return _inv(wf)
    ps = v.strip().split(".")
    if len(ps) != 3 or not all(_is_digits(p) for p in ps): return _inv(wf)
    maj, mn, pt = int(ps[0]), int(ps[1]), int(ps[2])
    low = [c.lower() for c in cs]
    if any(c.startswith("break") for c in low): maj, mn, pt, bmp = maj + 1, 0, 0, "major"
    elif any(c.startswith("feat") for c in low): mn, pt, bmp = mn + 1, 0, "minor"
    else: pt, bmp = pt + 1, "patch"
    return {"task_id": wf, "status": "valid", "bump": bmp, "next_ver": f"{maj}.{mn}.{pt}"}

def _r_cl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, c = f["prev_tag"], f["cur_tag"]
    if not (_ok_text(p) and _ok_text(c)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "compare_ref": f"{p.strip()}...{c.strip()}"}

HANDLERS = {
    "ops-docs-sop-version-history-qa": _r_sop,
    "podcast-shownotes-gen": _r_sn,
    "press-kit-fact-sheet": _r_pk,
    "readme-badge-audit": _r_bdg,
    "release-post": _r_rp,
    "seo-frontmatter-gen": _r_seo,
    "slide-deck-outline-json": _r_sl,
    "style-guide-term-lint": _r_sg,
    "transcript-chapters": _r_ch,
    "boardgame-playlog-stats": _r_bg,
    "ops-hobby-bird-life-list-diff": _r_brd,
    "ops-hobby-boardgame-swiss-tourney": _r_sw,
    "ops-hobby-dice-bag-club-ladder": _r_elo,
    "ops-hobby-miniature-paint-match": _r_pt,
    "ops-hobby-rubiks-wca-avg-ao5": _r_wca,
    "csat-verbatim-tagger": _r_cs,
    "support-backlog-age-buckets": _r_bk,
    "repo-citation-cff": _r_cff,
    "semver-bump-calc": _r_sv,
    "semver-changelog-links": _r_cl,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
