#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-legal-comp-04 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")


def _inv(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"missing": sorted(keys), "status": "needs_more_data", "task_id": wf}


def _ok_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _rows(val: Any, width: int) -> list[list[str]] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts:
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != width or not _ID_PAT.fullmatch(cols[0]):
            return None
        out.append(cols)
    return out


def _ids(val: Any) -> list[str] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts or any(not _ID_PAT.fullmatch(p) for p in parts):
        return None
    return parts


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _r_ord(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, off = _rows(f["readings"], 3), f["eff_offset_days"]
    if rs is None or not _nn(off) or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    last_day = max(int(r[2]) for r in rs)
    return {"effective_day": last_day + off, "reading_count": len(rs), "status": "valid", "task_id": wf}


def _r_interp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["hearings"], 3)
    if rs is None or any(r[2].lower() not in ("ok", "conflict") for r in rs):
        return _inv(wf)
    cf = sorted(r[0] for r in rs if r[2].lower() == "conflict")
    return {"conflict_ids": cf, "hearing_count": len(rs), "status": "valid", "task_id": wf}


def _r_ante(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    inc, nd = f["incident_day"], f["notice_days"]
    if not _nn(inc) or not _pos(nd):
        return _inv(wf)
    return {"deadline_day": inc + nd, "status": "valid", "task_id": wf}


def _r_rbc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tac, acl = f["total_adjusted_cap"], f["acl_rbc"]
    if not _nn(tac) or not _pos(acl):
        return _inv(wf)
    pct = (tac * 100) // acl
    lvl = "none" if pct >= 200 else ("company" if pct >= 150 else ("regulatory" if pct >= 100 else "mandatory"))
    return {"action_level": lvl, "ratio_pct": pct, "status": "valid", "task_id": wf}


def _r_nepa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pub, cls = f["pub_day"], f["close_day"]
    if not _nn(pub) or not _nn(cls) or cls < pub:
        return _inv(wf)
    days = cls - pub
    return {"compliant": days >= 45, "days_open": days, "status": "valid", "task_id": wf}


def _r_nrc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["badges"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    ex = sorted(r[0] for r in rs if int(r[1]) > 5000)
    return {"badge_count": len(rs), "exceed_ids": ex, "status": "valid", "task_id": wf}


def _r_trust(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["deposits"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    sw = sorted(r[0] for r in rs if int(r[1]) >= 5)
    return {"deposit_count": len(rs), "status": "valid", "sweep_ids": sw, "task_id": wf}


def _r_finra(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ro, cp = _ids(f["roster"]), _ids(f["captured"])
    if ro is None or cp is None:
        return _inv(wf)
    ms = sorted(set(ro) - set(cp))
    return {"compliant": not ms, "missing": ms, "status": "valid", "task_id": wf}


def _r_subpoena(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["cols"], 2)
    if rs is None:
        return _inv(wf)
    rd = sorted(r[0] for r in rs if r[1].lower() in ("ssn", "dob", "mrn", "phone"))
    return {"col_count": len(rs), "redact_ids": rd, "status": "valid", "task_id": wf}


def _r_multidep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["claims"], 2)
    if rs is None:
        return _inv(wf)
    deps: dict[str, str] = {r[0]: r[1] for r in rs}
    cyc = False
    for node in deps:
        seen: set[str] = set()
        cur = node
        while cur in deps and deps[cur].lower() != "none":
            if cur in seen:
                cyc = True
                break
            seen.add(cur)
            cur = deps[cur]
        if cyc:
            break
    return {"claim_count": len(rs), "has_cycle": cyc, "status": "valid", "task_id": wf}


def _r_numeral(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, ln = _ids(f["spec_nums"]), _ids(f["legend_nums"])
    if sn is None or ln is None:
        return _inv(wf)
    ss, ls = set(sn), set(ln)
    return {"extra_in_legend": sorted(ls - ss), "missing_in_legend": sorted(ss - ls), "parity": ss == ls, "status": "valid", "task_id": wf}


def _r_royalty(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["sales"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    ry = sum((int(r[1]) * int(r[2])) // 10000 for r in rs)
    return {"product_count": len(rs), "royalty_cents": ry, "status": "valid", "task_id": wf}


def _r_purchase(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ea, us = _ids(f["exhibit_a"]), _ids(f["uspto"])
    if ea is None or us is None:
        return _inv(wf)
    es, u_s = set(ea), set(us)
    return {"extra_uspto": sorted(u_s - es), "matched": es == u_s, "missing_uspto": sorted(es - u_s), "status": "valid", "task_id": wf}


def _r_marking(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, ac = _ids(f["page"]), _ids(f["active"])
    if pg is None or ac is None:
        return _inv(wf)
    ps, a_s = set(pg), set(ac)
    return {"compliant": ps == a_s, "expired_on_page": sorted(ps - a_s), "status": "valid", "task_id": wf, "unmarked_active": sorted(a_s - ps)}


def _r_brand(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["assets"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "missing_sym", "bad_color") for r in rs):
        return _inv(wf)
    fl = sorted(r[0] for r in rs if r[1].lower() != "ok")
    return {"asset_count": len(rs), "flagged_ids": fl, "status": "valid", "task_id": wf}


def _r_bbwa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, np_ = f["old_price_cents"], f["new_price_cents"]
    if not _pos(op) or not _pos(np_):
        return _inv(wf)
    return {"is_down_round": np_ < op, "status": "valid", "task_id": wf}


def _r_vesting(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tot, mos = f["total_shares"], f["months_elapsed"]
    if not _pos(tot) or not _nn(mos):
        return _inv(wf)
    vested = 0 if mos < 12 else min(tot, (tot * mos) // 48)
    return {"status": "valid", "task_id": wf, "vested_shares": vested}


def _r_board(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nd, pr, td = f["notice_days"], f["present"], f["total_directors"]
    if not _nn(nd) or not _nn(pr) or not _pos(td) or pr > td:
        return _inv(wf)
    qm = (pr * 2) >= td
    return {"quorum_met": qm, "status": "valid", "task_id": wf, "valid_meeting": qm and nd >= 2}


def _r_agm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["ballots"], 3)
    if rs is None or any(r[1].lower() not in ("for", "against") or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    fs = sum(int(r[2]) for r in rs if r[1].lower() == "for")
    ag = sum(int(r[2]) for r in rs if r[1].lower() == "against")
    return {"against_shares": ag, "for_shares": fs, "passed": fs > ag, "status": "valid", "task_id": wf}


def _r_ic(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["subs"], 2)
    if rs is None or any(r[1].lower() not in ("signed", "missing") for r in rs):
        return _inv(wf)
    ms = sorted(r[0] for r in rs if r[1].lower() == "missing")
    return {"missing_ids": ms, "status": "valid", "sub_count": len(rs), "task_id": wf}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "leg-ordinance-reading-effective": (("eff_offset_days", "readings"), _r_ord),
    "leg-court-interpreter-roster": (("hearings",), _r_interp),
    "leg-ante-litem-tort-notice-ics": (("incident_day", "notice_days"), _r_ante),
    "leg-naic-stat-rbc-ratio-calc": (("acl_rbc", "total_adjusted_cap"), _r_rbc),
    "leg-nepa-eis-comment-window": (("close_day", "pub_day"), _r_nepa),
    "leg-nrc-dose-limit-10cfr20": (("badges",), _r_nrc),
    "leg-court-trust-unclaimed-fund": (("deposits",), _r_trust),
    "leg-finra-comms-archive-gap": (("captured", "roster"), _r_finra),
    "leg-cyber-subpoena-pii-min": (("cols",), _r_subpoena),
    "leg-patent-multidep-tree-audit": (("claims",), _r_multidep),
    "leg-patent-spec-numeral-parity": (("legend_nums", "spec_nums"), _r_numeral),
    "leg-patent-royalty-tier-tieout": (("sales",), _r_royalty),
    "leg-patent-purchase-schedule": (("exhibit_a", "uspto"), _r_purchase),
    "leg-patent-marking-35usc287": (("active", "page"), _r_marking),
    "leg-brand-usage-trademark-qa": (("assets",), _r_brand),
    "leg-antidilution-bbwa-calc": (("new_price_cents", "old_price_cents"), _r_bbwa),
    "leg-equity-4yr-vesting-sched": (("months_elapsed", "total_shares"), _r_vesting),
    "leg-board-notice-quorum-audit": (("notice_days", "present", "total_directors"), _r_board),
    "leg-agm-proxy-inspector-tally": (("ballots",), _r_agm),
    "leg-intercompany-agreements": (("subs",), _r_ic),
}


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _inv("unknown", "bad_shape")
    wf, f = payload.get("workflow"), payload.get("fields")
    if type(wf) is not str or wf not in SPECS or type(f) is not dict:
        return _inv("unknown", "bad_shape")
    req, fn = SPECS[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = [k for k in req if k not in f or f[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(wf, f)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    raw = raw.strip()
    if not raw:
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
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
