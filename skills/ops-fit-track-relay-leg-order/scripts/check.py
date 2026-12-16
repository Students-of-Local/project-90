#!/usr/bin/env python3
"""Independent clean-room verifier for ops-fit-track-relay-leg-order (3 sports/league JSON+CSV standards)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "relay": "ops-fit-track-relay-leg-order",
    "bowl": "ops-fit-bowling-handicap-series",
    "roster": "team-roster-eligibility",
}


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(tok)


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_const, parse_int=_parse_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _name_ok(v: Any) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= 64) or v != v.strip():
        return None
    return v


def _int_exact(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _parse_strict_csv(text: str, expected_header: list[str], allow_empty: bool) -> list[dict[str, str]] | None:
    """Strict RFC 4180 CSV parser preserving quoted LF/CRLF, rejecting stray quotes & unquoted bare CR."""
    if type(text) is not str or not text or len(text) > 100000:
        return None
    rows: list[list[str]] = []
    cur: list[str] = []
    i = 0
    n = len(text)
    ncols = len(expected_header)
    while i < n:
        if text[i] == '"':
            i += 1
            buf: list[str] = []
            closed = False
            while i < n:
                ch = text[i]
                if ch == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        buf.append('"')
                        i += 2
                    else:
                        i += 1
                        closed = True
                        break
                else:
                    buf.append(ch)
                    i += 1
            if not closed:
                return None
            cur.append("".join(buf))
            if i == n:
                rows.append(cur)
                cur = []
                break
            if text[i] == ",":
                i += 1
                if i == n:
                    cur.append("")
                    rows.append(cur)
                    cur = []
            elif text[i] == "\n":
                rows.append(cur)
                cur = []
                i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(cur)
                    cur = []
                    i += 2
                else:
                    return None
            else:
                return None
        else:
            start = i
            while i < n and text[i] not in (",", "\n", "\r", '"'):
                i += 1
            if i < n and text[i] == '"':
                return None
            cur.append(text[start:i])
            if i == n:
                rows.append(cur)
                cur = []
                break
            if text[i] == ",":
                i += 1
                if i == n:
                    cur.append("")
                    rows.append(cur)
                    cur = []
            elif text[i] == "\n":
                rows.append(cur)
                cur = []
                i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(cur)
                    cur = []
                    i += 2
                else:
                    return None
            else:
                return None
    if not rows or rows[0] != expected_header:
        return None
    data = rows[1:]
    if not allow_empty and len(data) == 0:
        return None
    if len(data) > 200:
        return None
    out: list[dict[str, str]] = []
    for r in data:
        if len(r) != ncols:
            return None
        out.append(dict(zip(expected_header, r)))
    return out


def _csv_signed_int(s: str, lo: int, hi: int) -> int | None:
    if not s or not s.isascii() or len(s) > 12:
        return None
    if s[0] == "-":
        digits = s[1:]
        if not digits or not digits.isdigit() or digits == "0" or (len(digits) > 1 and digits[0] == "0"):
            return None
    else:
        if not s.isdigit() or (len(s) > 1 and s[0] == "0"):
            return None
    v = int(s)
    return v if lo <= v <= hi else None


def _csv_bool(s: str) -> bool | None:
    if s == "true":
        return True
    if s == "false":
        return False
    return None


def _csv_quote(s: str) -> str:
    if any(c in s for c in (",", '"', "\n", "\r")):
        return '"' + s.replace('"', '""') + '"'
    return s


def _iso_date_tuple(v: Any) -> tuple[int, int, int] | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    ys, ms, ds = v[:4], v[5:7], v[8:10]
    if not (ys.isascii() and ys.isdigit() and ms.isascii() and ms.isdigit() and ds.isascii() and ds.isdigit()):
        return None
    y, m, d = int(ys), int(ms), int(ds)
    if not (1900 <= y <= 2100) or not (1 <= m <= 12):
        return None
    leap = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
    mdays = (0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m]
    if not (1 <= d <= mdays):
        return None
    return (y, m, d)


def _v_relay(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["distance_m", "exchanges", "runners"]}
    if type(payload) is not dict:
        return _bad(tid, "bad_shape")
    ks = set(payload.keys())
    allowed = {"distance_m", "runners", "runners_csv", "exchanges", "exchanges_csv"}
    if not ks.issubset(allowed) or ("runners" in ks and "runners_csv" in ks) or ("exchanges" in ks and "exchanges_csv" in ks):
        return _bad(tid, "bad_shape")
    missing = []
    if "distance_m" not in ks or payload["distance_m"] is None:
        missing.append("distance_m")
    if "runners" not in ks and "runners_csv" not in ks:
        missing.append("runners")
    elif "runners" in ks and payload["runners"] is None:
        missing.append("runners")
    elif "runners_csv" in ks and payload["runners_csv"] is None:
        missing.append("runners_csv")
    if "exchanges" not in ks and "exchanges_csv" not in ks:
        missing.append("exchanges")
    elif "exchanges" in ks and payload["exchanges"] is None:
        missing.append("exchanges")
    elif "exchanges_csv" in ks and payload["exchanges_csv"] is None:
        missing.append("exchanges_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    # Shape-first prepass in deterministic order: runners then exchanges
    if "runners" in payload:
        rr = payload["runners"]
        if type(rr) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "block_ms", "flying_ms"} for r in rr):
            return _bad(tid, "bad_shape")
    if "exchanges" in payload:
        ex = payload["exchanges"]
        if type(ex) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"out_id", "in_id", "delta_ms"} for r in ex):
            return _bad(tid, "bad_shape")

    dist = payload["distance_m"]
    if type(dist) is not int or dist not in (100, 400):
        return _bad(tid, "bad_value")

    runners: list[tuple[str, int, int]] = []
    if "runners" in payload:
        rr = payload["runners"]
        if len(rr) != 4:
            return _bad(tid, "bad_value")
        for r in rr:
            rid = _name_ok(r["id"])
            blk = _int_exact(r["block_ms"], 1, 1000000)
            fly = _int_exact(r["flying_ms"], 1, 1000000)
            if rid is None or blk is None or fly is None:
                return _bad(tid, "bad_value")
            runners.append((rid, blk, fly))
    else:
        parsed = _parse_strict_csv(payload["runners_csv"], ["id", "block_ms", "flying_ms"], allow_empty=False)
        if parsed is None or len(parsed) != 4:
            return _bad(tid, "bad_value")
        for r in parsed:
            rid = _name_ok(r["id"])
            blk = _csv_signed_int(r["block_ms"], 1, 1000000)
            fly = _csv_signed_int(r["flying_ms"], 1, 1000000)
            if rid is None or blk is None or fly is None:
                return _bad(tid, "bad_value")
            runners.append((rid, blk, fly))

    rmap: dict[str, tuple[int, int]] = {}
    for rid, blk, fly in runners:
        if rid in rmap:
            return _bad(tid, "bad_value")
        rmap[rid] = (blk, fly)

    ex_raw: list[tuple[str, str, int]] = []
    if "exchanges" in payload:
        ex = payload["exchanges"]
        if len(ex) > 200:
            return _bad(tid, "bad_value")
        for r in ex:
            oid = _name_ok(r["out_id"])
            iid = _name_ok(r["in_id"])
            dl = _int_exact(r["delta_ms"], -100, 1000)
            if oid is None or iid is None or dl is None:
                return _bad(tid, "bad_value")
            ex_raw.append((oid, iid, dl))
    else:
        parsed = _parse_strict_csv(payload["exchanges_csv"], ["out_id", "in_id", "delta_ms"], allow_empty=True)
        if parsed is None:
            return _bad(tid, "bad_value")
        for r in parsed:
            oid = _name_ok(r["out_id"])
            iid = _name_ok(r["in_id"])
            dl = _csv_signed_int(r["delta_ms"], -100, 1000)
            if oid is None or iid is None or dl is None:
                return _bad(tid, "bad_value")
            ex_raw.append((oid, iid, dl))

    ex_map: dict[tuple[str, str], int] = {}
    for oid, iid, dl in ex_raw:
        if oid not in rmap or iid not in rmap or oid == iid or (oid, iid) in ex_map:
            return _bad(tid, "bad_value")
        # Reject if ANY provided exchange makes recipient leg non-positive
        if rmap[iid][1] + dl <= 0:
            return _bad(tid, "bad_value")
        ex_map[(oid, iid)] = dl

    ids = list(rmap.keys())
    best_total: int | None = None
    best_order: tuple[str, ...] | None = None
    best_legs: list[int] | None = None
    tied = 0
    for i0 in range(4):
        for i1 in range(4):
            if i1 == i0:
                continue
            for i2 in range(4):
                if i2 in (i0, i1):
                    continue
                i3 = 6 - i0 - i1 - i2
                a, b, c, d_ = ids[i0], ids[i1], ids[i2], ids[i3]
                l0 = rmap[a][0]
                l1 = rmap[b][1] + ex_map.get((a, b), 0)
                l2 = rmap[c][1] + ex_map.get((b, c), 0)
                l3 = rmap[d_][1] + ex_map.get((c, d_), 0)
                tot = l0 + l1 + l2 + l3
                cand = (a, b, c, d_)
                if best_total is None or tot < best_total:
                    best_total = tot
                    best_order = cand
                    best_legs = [l0, l1, l2, l3]
                    tied = 1
                elif tot == best_total:
                    tied += 1
                    if best_order is None or cand < best_order:
                        best_order = cand
                        best_legs = [l0, l1, l2, l3]
    assert best_total is not None and best_order is not None and best_legs is not None
    csv_lines = ["leg,runner_id,leg_ms"]
    for idx in range(4):
        csv_lines.append(f"{idx + 1},{_csv_quote(best_order[idx])},{best_legs[idx]}")
    return {
        "task_id": tid, "status": "valid",
        "order": list(best_order),
        "legs_ms": best_legs,
        "total_ms": best_total,
        "tied_orders": tied,
        "legs_csv": "\n".join(csv_lines),
    }


def _v_bowl(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["basis", "pct_bp", "players"]}
    if type(payload) is not dict:
        return _bad(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"basis", "pct_bp", "players", "players_csv"}) or ("players" in ks and "players_csv" in ks):
        return _bad(tid, "bad_shape")
    missing = []
    if "basis" not in ks or payload["basis"] is None:
        missing.append("basis")
    if "pct_bp" not in ks or payload["pct_bp"] is None:
        missing.append("pct_bp")
    if "players" not in ks and "players_csv" not in ks:
        missing.append("players")
    elif "players" in ks and payload["players"] is None:
        missing.append("players")
    elif "players_csv" in ks and payload["players_csv"] is None:
        missing.append("players_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    if "players" in payload:
        rp = payload["players"]
        if type(rp) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "team", "average", "games"} for r in rp):
            return _bad(tid, "bad_shape")

    basis = _int_exact(payload["basis"], 0, 300)
    pct = _int_exact(payload["pct_bp"], 0, 10000)
    if basis is None or pct is None:
        return _bad(tid, "bad_value")

    players: list[tuple[str, str, int, list[int]]] = []
    if "players" in payload:
        rp = payload["players"]
        if not (1 <= len(rp) <= 200):
            return _bad(tid, "bad_value")
        for r in rp:
            pid, tm = _name_ok(r["id"]), _name_ok(r["team"])
            avg = _int_exact(r["average"], 0, 300)
            gs = r["games"]
            if pid is None or tm is None or avg is None or type(gs) is not list or len(gs) != 3:
                return _bad(tid, "bad_value")
            gvals = [_int_exact(g, 0, 300) for g in gs]
            if any(x is None for x in gvals):
                return _bad(tid, "bad_value")
            players.append((pid, tm, avg, [int(x) for x in gvals]))  # type: ignore[arg-type]
    else:
        parsed = _parse_strict_csv(payload["players_csv"], ["id", "team", "average", "game1", "game2", "game3"], allow_empty=False)
        if parsed is None:
            return _bad(tid, "bad_value")
        for r in parsed:
            pid, tm = _name_ok(r["id"]), _name_ok(r["team"])
            avg = _csv_signed_int(r["average"], 0, 300)
            g1 = _csv_signed_int(r["game1"], 0, 300)
            g2 = _csv_signed_int(r["game2"], 0, 300)
            g3 = _csv_signed_int(r["game3"], 0, 300)
            if pid is None or tm is None or None in (avg, g1, g2, g3):
                return _bad(tid, "bad_value")
            assert avg is not None and g1 is not None and g2 is not None and g3 is not None
            players.append((pid, tm, avg, [g1, g2, g3]))

    seen: set[str] = set()
    by_team: dict[str, list[list[int]]] = {}
    p_rows = []
    for pid, tm, avg, gs in players:
        if pid in seen:
            return _bad(tid, "bad_value")
        seen.add(pid)
        hcap = ((basis - avg) * pct) // 10000  # Python floor division handles negative signed floor exactly!
        scratch = gs[0] + gs[1] + gs[2]
        adj_g = [gs[0] + hcap, gs[1] + hcap, gs[2] + hcap]
        adj_s = adj_g[0] + adj_g[1] + adj_g[2]
        by_team.setdefault(tm, []).append(adj_g)
        p_rows.append({"id": pid, "handicap": hcap, "scratch_series": scratch, "adjusted_series": adj_s})

    if len(by_team) != 2:
        return _bad(tid, "bad_value")
    t_names = sorted(by_team.keys())
    if len(by_team[t_names[0]]) != len(by_team[t_names[1]]):
        return _bad(tid, "bad_value")

    t_games = {
        tm: [sum(g[k] for g in by_team[tm]) for k in range(3)]
        for tm in t_names
    }
    t_ser = {tm: sum(t_games[tm]) for tm in t_names}
    hp = {t_names[0]: 0, t_names[1]: 0}
    a, b = t_names[0], t_names[1]
    for k in range(3):
        if t_games[a][k] > t_games[b][k]:
            hp[a] += 2
        elif t_games[b][k] > t_games[a][k]:
            hp[b] += 2
        else:
            hp[a] += 1
            hp[b] += 1
    if t_ser[a] > t_ser[b]:
        hp[a] += 2
    elif t_ser[b] > t_ser[a]:
        hp[b] += 2
    else:
        hp[a] += 1
        hp[b] += 1

    p_rows.sort(key=lambda x: x["id"])
    t_rows = [{"team": tm, "games": t_games[tm], "series": t_ser[tm], "half_points": hp[tm]} for tm in t_names]
    return {"task_id": tid, "status": "valid", "players": p_rows, "teams": t_rows}


def _v_roster(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["divisions", "players"]}
    if type(payload) is not dict:
        return _bad(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"divisions", "divisions_csv", "players", "players_csv"}) or ("divisions" in ks and "divisions_csv" in ks) or ("players" in ks and "players_csv" in ks):
        return _bad(tid, "bad_shape")
    missing = []
    if "divisions" not in ks and "divisions_csv" not in ks:
        missing.append("divisions")
    elif "divisions" in ks and payload["divisions"] is None:
        missing.append("divisions")
    elif "divisions_csv" in ks and payload["divisions_csv"] is None:
        missing.append("divisions_csv")
    if "players" not in ks and "players_csv" not in ks:
        missing.append("players")
    elif "players" in ks and payload["players"] is None:
        missing.append("players")
    elif "players_csv" in ks and payload["players_csv"] is None:
        missing.append("players_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    # Shape-first prepass in deterministic table order: divisions then players
    if "divisions" in payload:
        rd = payload["divisions"]
        if type(rd) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "born_from", "born_through"} for r in rd):
            return _bad(tid, "bad_shape")
    if "players" in payload:
        rp = payload["players"]
        if type(rp) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "team", "division", "birth", "waiver", "jersey"} for r in rp):
            return _bad(tid, "bad_shape")

    divs: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {}
    if "divisions" in payload:
        rd = payload["divisions"]
        if not (1 <= len(rd) <= 200):
            return _bad(tid, "bad_value")
        for r in rd:
            did = _name_ok(r["id"])
            bf, bt = _iso_date_tuple(r["born_from"]), _iso_date_tuple(r["born_through"])
            if did is None or did in divs or bf is None or bt is None or bf > bt:
                return _bad(tid, "bad_value")
            divs[did] = (bf, bt)
    else:
        parsed = _parse_strict_csv(payload["divisions_csv"], ["id", "born_from", "born_through"], allow_empty=False)
        if parsed is None:
            return _bad(tid, "bad_value")
        for r in parsed:
            did = _name_ok(r["id"])
            bf, bt = _iso_date_tuple(r["born_from"]), _iso_date_tuple(r["born_through"])
            if did is None or did in divs or bf is None or bt is None or bf > bt:
                return _bad(tid, "bad_value")
            divs[did] = (bf, bt)

    players: list[tuple[str, str, str, tuple[int, int, int], bool, int]] = []
    if "players" in payload:
        rp = payload["players"]
        if not (1 <= len(rp) <= 200):
            return _bad(tid, "bad_value")
        for r in rp:
            pid, tm, dv = _name_ok(r["id"]), _name_ok(r["team"]), _name_ok(r["division"])
            bd = _iso_date_tuple(r["birth"])
            wv = r["waiver"]
            jr = _int_exact(r["jersey"], 0, 999)
            if pid is None or tm is None or dv is None or bd is None or type(wv) is not bool or jr is None:
                return _bad(tid, "bad_value")
            players.append((pid, tm, dv, bd, wv, jr))
    else:
        parsed = _parse_strict_csv(payload["players_csv"], ["id", "team", "division", "birth", "waiver", "jersey"], allow_empty=False)
        if parsed is None:
            return _bad(tid, "bad_value")
        for r in parsed:
            pid, tm, dv = _name_ok(r["id"]), _name_ok(r["team"]), _name_ok(r["division"])
            bd = _iso_date_tuple(r["birth"])
            wv = _csv_bool(r["waiver"])
            jr = _csv_signed_int(r["jersey"], 0, 999)
            if pid is None or tm is None or dv is None or bd is None or wv is None or jr is None:
                return _bad(tid, "bad_value")
            players.append((pid, tm, dv, bd, wv, jr))

    seen: set[str] = set()
    tj_map: dict[tuple[str, int], list[str]] = {}
    age_f: set[str] = set()
    wav_f: set[str] = set()
    for pid, tm, dv, bd, wv, jr in players:
        if pid in seen or dv not in divs:
            return _bad(tid, "bad_value")
        seen.add(pid)
        bf, bt = divs[dv]
        if not (bf <= bd <= bt):
            age_f.add(pid)
        if not wv:
            wav_f.add(pid)
        tj_map.setdefault((tm, jr), []).append(pid)

    jer_f: set[str] = set()
    for pids in tj_map.values():
        if len(pids) > 1:
            jer_f.update(pids)

    flagged = age_f | wav_f | jer_f
    elig = sorted(seen - flagged)
    return {
        "task_id": tid, "status": "valid",
        "age_flags": sorted(age_f),
        "waiver_flags": sorted(wav_f),
        "jersey_flags": sorted(jer_f),
        "eligible": elig,
        "pass_all": len(flagged) == 0,
    }


VERIFIERS = {
    "ops-fit-track-relay-leg-order": _v_relay,
    "ops-fit-bowling-handicap-series": _v_bowl,
    "team-roster-eligibility": _v_roster,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input)
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    return tid, VERIFIERS[tid](tid, doc[key])


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or not in the 3 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input route tag; check the routing table."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify ops-fit-track-relay-leg-order output")
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
