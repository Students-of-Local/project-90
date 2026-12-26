#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-05 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "submodule-pin-audit": ('pinned_sha', 'head_sha'),
    "sw-git-bitbucket-pipeline-lint": ('has_image', 'has_cache', 'branch'),
    "sw-git-mirror-sync-check": ('prim_cnt', 'mir_cnt', 'diverged', 'remote'),
    "sw-git-word-diff-prose-audit": ('added_w', 'removed_w', 'doc_path'),
    "alert-fatigue-noise-audit": ('total_alerts', 'auto_res', 'service'),
    "db-backup-rpo-rto-audit": ('max_gap_min', 'rpo_min', 'db_name'),
    "nginx-redirect-rules": ('src_path', 'dst_path', 'code'),
    "sec-ci-minutes-pareto": ('top_min', 'total_min'),
    "sec-pagerduty-oncall-gap": ('covered_hr', 'gap_hr'),
    "sec-release-checksum-verify": ('files_cnt', 'sums_cnt'),
    "sec-renovate-json-validate": ('automerge', 'has_cron'),
    "sec-rsyslog-syslogng-lint": ('tls_on', 'disk_q'),
    "sec-sar-vmstat-bottleneck": ('cpu_busy', 'io_wait'),
    "sec-skopeo-mirror-manifest": ('img', 'tag'),
    "sec-sqlite-wal-checkpoint": ('wal_mb', 'thresh_mb'),
    "sec-supervisord-conf-lint": ('autorestart', 'max_mb'),
    "sec-systemd-mount-unit": ('fs_type', 'where_path'),
    "sec-thanos-ruler-retention": ('raw_d', 'h1_d'),
    "sec-vector-toml-pipeline": ('has_cycle', 'dangling'),
    "sec-zfs-pool-vdev-plan": ('disks', 'width'),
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



def _r_sub(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, hs = f["pinned_sha"], f["head_sha"]
    if not _ok_text(ps) or not _ok_text(hs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "drifted": ps.strip().lower() != hs.strip().lower()}

def _r_bb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hi, hc, br = f["has_image"], f["has_cache"], f["branch"]
    if type(hi) is not bool or type(hc) is not bool or not _ok_text(br): return _inv(wf)
    return {"task_id": wf, "status": "valid", "branch": br.strip(), "lint_ok": hi and hc, "missing_cache": not hc}

def _r_mir(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, mc, dv, rm = f["prim_cnt"], f["mir_cnt"], f["diverged"], f["remote"]
    if type(pc) is not int or type(mc) is not int or type(dv) is not int or pc < 0 or mc < 0 or dv < 0 or not _ok_text(rm): return _inv(wf)
    return {"task_id": wf, "status": "valid", "remote": rm.strip().lower(), "missing_refs": max(0, pc - mc), "in_sync": pc == mc and dv == 0}

def _r_wdiff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    aw, rw, dp = f["added_w"], f["removed_w"], f["doc_path"]
    if type(aw) is not int or type(rw) is not int or aw < 0 or rw < 0 or not _ok_text(dp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "doc_path": dp.strip(), "net_words": aw - rw, "churn": aw + rw}

def _r_alert(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ta, ar, sv = f["total_alerts"], f["auto_res"], f["service"]
    if type(ta) is not int or type(ar) is not int or ta <= 0 or ar < 0 or ar > ta or not _ok_text(sv): return _inv(wf)
    pct = (ar * 100) // ta
    return {"task_id": wf, "status": "valid", "service": sv.strip().lower(), "noise_pct": pct, "noisy": pct >= 40}

def _r_bkp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mg, rp, db = f["max_gap_min"], f["rpo_min"], f["db_name"]
    if type(mg) is not int or type(rp) is not int or mg < 0 or rp <= 0 or not _ok_text(db): return _inv(wf)
    return {"task_id": wf, "status": "valid", "db_name": db.strip().lower(), "rpo_ok": mg <= rp, "overage_min": max(0, mg - rp)}

def _r_redir(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, dp, cd = f["src_path"], f["dst_path"], f["code"]
    if not _ok_text(sp) or not _ok_text(dp) or cd not in (301, 302, 307, 308): return _inv(wf)
    return {"task_id": wf, "status": "valid", "permanent": cd in (301, 308), "code": cd}

def _r_ci(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tm, tot = f["top_min"], f["total_min"]
    if type(tm) is not int or type(tot) is not int or tm < 0 or tot <= 0 or tm > tot: return _inv(wf)
    return {"task_id": wf, "status": "valid", "top_share_pct": (tm * 100) // tot, "dominated": tm * 2 >= tot}

def _r_pd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cv, gp = f["covered_hr"], f["gap_hr"]
    if type(cv) is not int or type(gp) is not int or cv < 0 or gp < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "full_cov": gp == 0 and cv >= 168, "gap_hr": gp}

def _r_sha(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fc, sc = f["files_cnt"], f["sums_cnt"]
    if type(fc) is not int or type(sc) is not int or fc < 0 or sc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "complete": fc == sc and fc > 0, "missing_sums": max(0, fc - sc)}

def _r_ren(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, hc = f["automerge"], f["has_cron"]
    if type(am) is not bool or type(hc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_automerge": (not am) or hc}

def _r_rsys(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, dq = f["tls_on"], f["disk_q"]
    if type(tl) is not bool or type(dq) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "hardened": tl and dq}

def _r_sar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cb, iw = f["cpu_busy"], f["io_wait"]
    if type(cb) is not int or type(iw) is not int or not (0 <= cb <= 100) or not (0 <= iw <= 100): return _inv(wf)
    bn = "io" if iw >= 25 else ("cpu" if cb >= 85 else "balanced")
    return {"task_id": wf, "status": "valid", "bottleneck": bn}

def _r_skp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im, tg = f["img"], f["tag"]
    if not _ok_text(im) or not _ok_text(tg): return _inv(wf)
    return {"task_id": wf, "status": "valid", "ref": f"{im.strip().lower()}:{tg.strip()}", "pinned": tg.strip().lower() != "latest"}

def _r_wal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wm, th = f["wal_mb"], f["thresh_mb"]
    if type(wm) is not int or type(th) is not int or wm < 0 or th <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_checkpoint": wm >= th, "wal_mb": wm}

def _r_sup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ar, mm = f["autorestart"], f["max_mb"]
    if type(ar) is not bool or type(mm) is not int or mm < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ops_ok": ar and mm > 0}

def _r_sysd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ft, wp = f["fs_type"], f["where_path"]
    if ft not in ("nfs", "cifs", "ext4") or not _ok_text(wp) or not wp.startswith("/"): return _inv(wf)
    unit = wp.strip("/").replace("/", "-") + ".mount"
    return {"task_id": wf, "status": "valid", "unit": unit, "fs_type": ft}

def _r_thn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rd, h1 = f["raw_d"], f["h1_d"]
    if type(rd) is not int or type(h1) is not int or rd <= 0 or h1 <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tier_ok": h1 >= rd, "raw_d": rd}

def _r_vec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, dn = f["has_cycle"], f["dangling"]
    if type(hc) is not bool or type(dn) is not int or dn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dag_ok": (not hc) and dn == 0}

def _r_zfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dk, wd = f["disks"], f["width"]
    if type(dk) is not int or type(wd) is not int or dk <= 0 or wd <= 0 or dk < wd: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vdev_cnt": dk // wd, "spare_cnt": dk % wd}

HANDLERS = {
    "submodule-pin-audit": _r_sub, "sw-git-bitbucket-pipeline-lint": _r_bb, "sw-git-mirror-sync-check": _r_mir,
    "sw-git-word-diff-prose-audit": _r_wdiff, "alert-fatigue-noise-audit": _r_alert, "db-backup-rpo-rto-audit": _r_bkp,
    "nginx-redirect-rules": _r_redir, "sec-ci-minutes-pareto": _r_ci, "sec-pagerduty-oncall-gap": _r_pd,
    "sec-release-checksum-verify": _r_sha, "sec-renovate-json-validate": _r_ren, "sec-rsyslog-syslogng-lint": _r_rsys,
    "sec-sar-vmstat-bottleneck": _r_sar, "sec-skopeo-mirror-manifest": _r_skp, "sec-sqlite-wal-checkpoint": _r_wal,
    "sec-supervisord-conf-lint": _r_sup, "sec-systemd-mount-unit": _r_sysd, "sec-thanos-ruler-retention": _r_thn,
    "sec-vector-toml-pipeline": _r_vec, "sec-zfs-pool-vdev-plan": _r_zfs,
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
