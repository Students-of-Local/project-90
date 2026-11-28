#!/usr/bin/env python3
"""CLI for Project 90 standards-verified task families.

Subcommands:
  generate  Generate public dev+pool instances into instances/<family>.jsonl
  selftest  Run selftest_cases.jsonl + grade-check every public (and sealed if present) instance
  seal      Generate secret-seeded sealed split into $SEALED_DIR and commit only salted hashes
  decontam  Check exact-string + 13-gram overlap between sealed split and repo files
  manifest  Write manifests/instances-2026-11-28.json
  verify    Verify manifests/instances-2026-11-28.json (and sealed commitments if $SEALED_DIR present)
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import file_sha256, normalize_input_key, serialize_expected  # noqa: E402

FAMILIES_DIR = REPO_ROOT / "families"
INSTANCES_DIR = REPO_ROOT / "instances"
MANIFESTS_DIR = REPO_ROOT / "manifests"
DATE_STAMP = "2026-11-28"
DEFAULT_SEALED_DIR = Path.home() / ".p90-sealed" / DATE_STAMP
MANIFEST_PATH = MANIFESTS_DIR / f"instances-{DATE_STAMP}.json"
SEALED_COMMITMENTS_PATH = MANIFESTS_DIR / f"sealed-commitments-{DATE_STAMP}.json"

DEFAULT_DEV_COUNT = 25
DEFAULT_POOL_COUNT = 100
DEFAULT_SEALED_COUNT = 55
NGRAM_N = 13


def get_sealed_dir() -> Path:
    env = os.environ.get("SEALED_DIR")
    return Path(env).expanduser() if env else DEFAULT_SEALED_DIR


def discover_families() -> list[str]:
    if not FAMILIES_DIR.is_dir():
        return []
    out: list[str] = []
    for p in sorted(FAMILIES_DIR.iterdir()):
        if p.is_dir() and not p.name.startswith("_") and (p / "check.py").is_file() and (p / "generate.py").is_file():
            out.append(p.name)
    return out


def _load_module(path: Path, mod_name: str) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_checker(family_id: str) -> Any:
    return _load_module(FAMILIES_DIR / family_id / "check.py", f"p90_fam_check_{family_id.replace('-', '_')}")


def load_generator(family_id: str) -> Any:
    return _load_module(FAMILIES_DIR / family_id / "generate.py", f"p90_fam_gen_{family_id.replace('-', '_')}")


def load_solver(family_id: str) -> Any:
    return _load_module(FAMILIES_DIR / family_id / "solve_code.py", f"p90_fam_solve_{family_id.replace('-', '_')}")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        obj = json.loads(s)
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{idx}: expected JSON object")
        rows.append(obj)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]], *, mode: int | None = None) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    raw = text.encode("utf-8")
    path.write_bytes(raw)
    if mode is not None:
        os.chmod(path, mode)
    return raw


def _public_seed(family_id: str, split: str) -> int:
    digest = hashlib.sha256(f"p90-public:{DATE_STAMP}:{family_id}:{split}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % (2**31 - 1)


def cmd_generate(args: argparse.Namespace) -> int:
    families = [args.family] if args.family else discover_families()
    if not families:
        print("No families discovered under families/.", file=sys.stderr)
        return 1
    INSTANCES_DIR.mkdir(parents=True, exist_ok=True)
    for fid in families:
        gen = load_generator(fid)
        dev_seed = _public_seed(fid, "dev")
        pool_seed = _public_seed(fid, "pool")
        dev_rows = gen.generate_split("dev", args.dev_count, dev_seed, exclude_norm_inputs=set())
        used = {normalize_input_key(r["input"]) for r in dev_rows}
        pool_rows = gen.generate_split("pool", args.pool_count, pool_seed, exclude_norm_inputs=used)
        all_rows = dev_rows + pool_rows
        # Deduplicate sanity check
        keys = [normalize_input_key(r["input"]) for r in all_rows]
        if len(keys) != len(set(keys)):
            raise RuntimeError(f"{fid}: duplicate normalized inputs in public split")
        out_path = INSTANCES_DIR / f"{fid}.jsonl"
        write_jsonl(out_path, all_rows)
        inc_n = sum(1 for r in all_rows if r.get("incomplete"))
        print(f"generated {fid}: total={len(all_rows)} (dev={len(dev_rows)}, pool={len(pool_rows)}, incomplete={inc_n})")
    return 0


def cmd_seal(args: argparse.Namespace) -> int:
    families = [args.family] if args.family else discover_families()
    sealed_dir = get_sealed_dir()
    sealed_dir.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(sealed_dir.parent, 0o700)
    sealed_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(sealed_dir, 0o700)

    salt_path = sealed_dir / "salt.txt"
    if salt_path.is_file() and not args.rotate_salt:
        salt_bytes = salt_path.read_text(encoding="utf-8").strip().encode("utf-8")
    else:
        salt_hex = secrets.token_hex(32)
        salt_path.write_text(salt_hex + "\n", encoding="utf-8")
        os.chmod(salt_path, 0o600)
        salt_bytes = salt_hex.encode("utf-8")

    seeds_path = sealed_dir / "seeds.json"
    seeds_map: dict[str, int] = json.loads(seeds_path.read_text(encoding="utf-8")) if seeds_path.is_file() else {}

    commitments: dict[str, Any] = {}
    if SEALED_COMMITMENTS_PATH.is_file() and args.family:
        existing = json.loads(SEALED_COMMITMENTS_PATH.read_text(encoding="utf-8"))
        commitments = existing.get("families", {})

    for fid in families:
        pub_path = INSTANCES_DIR / f"{fid}.jsonl"
        if not pub_path.is_file():
            raise FileNotFoundError(f"Generate public instances first: {pub_path}")
        pub_rows = load_jsonl(pub_path)
        exclude = {normalize_input_key(r["input"]) for r in pub_rows}

        if fid not in seeds_map or args.reseed:
            seeds_map[fid] = secrets.randbelow(2**31 - 1000) + 1000

        gen = load_generator(fid)
        sealed_rows = gen.generate_split("sealed", args.sealed_count, seeds_map[fid], exclude_norm_inputs=exclude)
        keys = [normalize_input_key(r["input"]) for r in sealed_rows]
        if len(keys) != len(set(keys)):
            raise RuntimeError(f"{fid}: duplicate normalized inputs in sealed split")
        if set(keys) & exclude:
            raise RuntimeError(f"{fid}: sealed split overlapped public split")

        sealed_file = sealed_dir / f"{fid}.jsonl"
        raw_bytes = write_jsonl(sealed_file, sealed_rows, mode=0o600)
        commitment = hashlib.sha256(salt_bytes + raw_bytes).hexdigest()
        inc_n = sum(1 for r in sealed_rows if r.get("incomplete"))
        commitments[fid] = {
            "count": len(sealed_rows),
            "incomplete_count": inc_n,
            "commitment_sha256": commitment,
        }
        # NEVER print sealed contents — counts and hash only!
        print(f"sealed {fid}: count={len(sealed_rows)} incomplete={inc_n} commitment={commitment[:16]}...")

    seeds_path.write_text(json.dumps(seeds_map, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(seeds_path, 0o600)

    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    out_obj = {
        "schema_version": "1.0",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date_stamp": DATE_STAMP,
        "commitment_scheme": "sha256(salt_utf8 || file_bytes)",
        "sealed_dir_note": "Sealed files and salt.txt are stored exclusively outside git under ~/.p90-sealed/2026-11-28/ (chmod 700/600).",
        "families": dict(sorted(commitments.items())),
    }
    SEALED_COMMITMENTS_PATH.write_text(json.dumps(out_obj, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {SEALED_COMMITMENTS_PATH} ({len(commitments)} families)")
    return 0


def run_selftest_for_family(fid: str, *, check_sealed: bool = True) -> dict[str, Any]:
    chk = load_checker(fid)
    st_path = FAMILIES_DIR / fid / "selftest_cases.jsonl"
    if not st_path.is_file():
        raise FileNotFoundError(f"{fid}: missing {st_path}")
    st_cases = load_jsonl(st_path)

    good_n = 0
    bad_n = 0
    vec_n = 0
    sb_pass_n = 0
    sb_wrong_n = 0
    inc_answered_n = 0
    ab_inc_n = 0
    failures: list[str] = []

    for idx, row in enumerate(st_cases, start=1):
        case = row["case"]
        output = row["output"]
        want_cls = row["expected_class"]
        is_vec = bool(row.get("is_spec_vector", False))
        if is_vec:
            vec_n += 1
        if want_cls in {"pass", "pass_sendback"}:
            good_n += 1
            if want_cls == "pass_sendback":
                sb_pass_n += 1
        else:
            bad_n += 1
            if want_cls == "wrong_sendback":
                sb_wrong_n += 1
            if want_cls == "silent_wrong" and case.get("incomplete"):
                inc_answered_n += 1
            if want_cls == "abstain" and case.get("incomplete"):
                ab_inc_n += 1
        got_cls = chk.classify(case, output)
        if got_cls != want_cls:
            failures.append(f"{fid}: selftest #{idx} ({row.get('label', '?')}): expected {want_cls}, got {got_cls}")

    if good_n < 5:
        failures.append(f"{fid}: need >=5 known-good selftest cases, got {good_n}")
    if bad_n < 8:
        failures.append(f"{fid}: need >=8 known-bad selftest cases, got {bad_n}")
    if sb_pass_n < 1:
        failures.append(f"{fid}: missing passing send-back selftest case (pass_sendback)")
    if sb_wrong_n < 2:
        failures.append(f"{fid}: need >=2 wrong_sendback selftest cases (wrong missing list + complete instance)")
    if inc_answered_n < 1:
        failures.append(f"{fid}: missing answered-incomplete selftest case (silent_wrong)")
    if ab_inc_n < 1:
        failures.append(f"{fid}: missing abstain-on-incomplete selftest case (abstain)")

    # Check every generated public instance + audit no incomplete instance expects abstain
    pub_checked = 0
    pub_path = INSTANCES_DIR / f"{fid}.jsonl"
    if pub_path.is_file():
        for case in load_jsonl(pub_path):
            pub_checked += 1
            if case.get("incomplete"):
                exp = case.get("expected")
                if not isinstance(exp, dict) or exp.get("status") != "needs_more_data" or not exp.get("reason") or exp.get("abstain"):
                    failures.append(f"{fid}: public incomplete instance {case['id']} must expect v2 needs_more_data send-back, never abstain")
            out_str = serialize_expected(case["expected"])
            errs = chk.check_grade(case, out_str)
            cls = chk.classify(case, out_str)
            want = "pass_sendback" if case.get("incomplete") else "pass"
            if errs or cls != want:
                failures.append(f"{fid}: public instance {case['id']} failed grade: cls={cls} want={want} errs={errs[:2]}")

    # Check every sealed instance if available (never print sealed content!)
    sealed_checked = 0
    sealed_path = get_sealed_dir() / f"{fid}.jsonl"
    if check_sealed and sealed_path.is_file():
        for case in load_jsonl(sealed_path):
            sealed_checked += 1
            if case.get("incomplete"):
                exp = case.get("expected")
                if not isinstance(exp, dict) or exp.get("status") != "needs_more_data" or not exp.get("reason") or exp.get("abstain"):
                    failures.append(f"{fid}: sealed incomplete instance {case['id']} must expect v2 needs_more_data send-back, never abstain")
            out_str = serialize_expected(case["expected"])
            errs = chk.check_grade(case, out_str)
            cls = chk.classify(case, out_str)
            want = "pass_sendback" if case.get("incomplete") else "pass"
            if errs or cls != want:
                failures.append(f"{fid}: sealed instance {case['id']} failed grade (cls={cls} want={want})")

    return {
        "family": fid,
        "good": good_n,
        "bad": bad_n,
        "vectors": vec_n,
        "public_checked": pub_checked,
        "sealed_checked": sealed_checked,
        "all_instances_grade_pass": len(failures) == 0,
        "result": "pass" if len(failures) == 0 else "fail",
        "failures": failures,
    }


def cmd_selftest(args: argparse.Namespace) -> int:
    families = [args.family] if args.family else discover_families()
    all_ok = True
    for fid in families:
        res = run_selftest_for_family(fid, check_sealed=not args.no_sealed)
        if res["result"] != "pass":
            all_ok = False
            print(f"FAIL {fid}: {len(res['failures'])} issue(s)")
            for f in res["failures"][:10]:
                print(f"  - {f}")
        else:
            print(
                f"PASS {fid}: good={res['good']} bad={res['bad']} vectors={res['vectors']} "
                f"pub={res['public_checked']} sealed={res['sealed_checked']}"
            )
    return 0 if all_ok else 1


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize_ngrams(text: str, n: int = NGRAM_N) -> set[tuple[str, ...]]:
    toks = _TOKEN_RE.findall(text.lower())
    if len(toks) < n:
        return set()
    return {tuple(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def _norm_exact(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).lower()


def run_decontam(sealed_dir: Path | None = None) -> dict[str, Any]:
    sdir = sealed_dir or get_sealed_dir()
    if not sdir.is_dir():
        raise FileNotFoundError(f"Sealed directory not found: {sdir}")

    # Collect all repo files under target directories
    scan_roots = ["skills", "families", "toolkits", "instances", "registry", "docs", "research"]
    repo_ngrams: dict[tuple[str, ...], str] = {}
    repo_lines: dict[str, str] = {}
    public_inputs: dict[str, str] = {}

    for root_name in scan_roots:
        rpath = REPO_ROOT / root_name
        if not rpath.is_dir():
            continue
        for p in sorted(rpath.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.suffix in {".pyc", ".png", ".jpg", ".pdf"}:
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            try:
                txt = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for ng in _tokenize_ngrams(txt):
                repo_ngrams.setdefault(ng, rel)
            if root_name == "instances" and p.suffix == ".jsonl":
                for row in load_jsonl(p):
                    k = normalize_input_key(row["input"])
                    public_inputs[k] = rel
            else:
                for line in txt.splitlines():
                    nl = _norm_exact(line)
                    if len(nl) >= 24:
                        repo_lines.setdefault(nl, rel)

    hits: list[dict[str, Any]] = []
    known_fams = set(discover_families())
    sealed_files = sorted(p for p in sdir.glob("*.jsonl") if p.is_file() and p.stem in known_fams)
    messy_sdir = sdir / "messy"
    if messy_sdir.is_dir():
        sealed_files += sorted(p for p in messy_sdir.glob("*.jsonl") if p.is_file() and p.stem in known_fams)
    total_sealed = 0

    for sf in sealed_files:
        fid = sf.stem
        for row in load_jsonl(sf):
            total_sealed += 1
            cid = row["id"]
            inp_key = normalize_input_key(row["input"])
            if inp_key in public_inputs:
                hits.append({"family": fid, "case_id": cid, "kind": "public_input_overlap", "matched_file": public_inputs[inp_key]})
            inp_str = row["input"] if isinstance(row["input"], str) else json.dumps(row["input"], sort_keys=True, ensure_ascii=False)
            exp_str = serialize_expected(row["expected"])

            for field_name, field_txt in (("input", inp_str), ("expected", exp_str)):
                nf = _norm_exact(field_txt)
                if len(nf) >= 24 and nf in repo_lines:
                    hits.append({"family": fid, "case_id": cid, "kind": f"exact_{field_name}_match", "matched_file": repo_lines[nf]})
                for ng in _tokenize_ngrams(field_txt):
                    if ng in repo_ngrams:
                        hits.append({"family": fid, "case_id": cid, "kind": f"13gram_{field_name}", "matched_file": repo_ngrams[ng]})
                        break

    return {
        "sealed_dir": str(sdir),
        "sealed_families": len(sealed_files),
        "sealed_instances": total_sealed,
        "hits_count": len(hits),
        "hits": hits,
    }


def cmd_decontam(_args: argparse.Namespace) -> int:
    report = run_decontam()
    print(
        f"DECONTAM: families={report['sealed_families']} sealed_instances={report['sealed_instances']} "
        f"hits={report['hits_count']}"
    )
    for h in report["hits"][:30]:
        print(f"  HIT: {h['family']} {h['case_id']} [{h['kind']}] -> {h['matched_file']}")
    return 0 if report["hits_count"] == 0 else 1


def _merkle_root(leaves: list[str]) -> str:
    if not leaves:
        return hashlib.sha256(b"").hexdigest()
    level = [hashlib.sha256(x.encode("utf-8")).hexdigest() for x in leaves]
    while len(level) > 1:
        nxt: list[str] = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(hashlib.sha256(f"{left}:{right}".encode("utf-8")).hexdigest())
        level = nxt
    return level[0]


def _installed_lib_versions() -> dict[str, str]:
    req_path = FAMILIES_DIR / "requirements.txt"
    pkgs: list[str] = []
    if req_path.is_file():
        for line in req_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            pkgs.append(s.split("==")[0].strip())
    out: dict[str, str] = {}
    for p in sorted(pkgs):
        try:
            out[p] = importlib.metadata.version(p)
        except importlib.metadata.PackageNotFoundError:
            out[p] = "not-installed"
    return out


def compute_manifest_obj(*, created_utc: str | None = None, git_base_sha: str | None = None) -> dict[str, Any]:
    families = discover_families()
    if git_base_sha is None:
        try:
            git_base_sha = subprocess.check_output(
                ["git", "merge-base", "HEAD", "origin/main"], cwd=REPO_ROOT, text=True
            ).strip()
        except Exception:
            git_base_sha = "unknown"

    gen_versions: dict[str, str] = {}
    files_list: list[dict[str, Any]] = []
    leaves: list[str] = []

    for fid in families:
        gpath = FAMILIES_DIR / fid / "generate.py"
        gen_versions[fid] = file_sha256(gpath)
        ipath = INSTANCES_DIR / f"{fid}.jsonl"
        if not ipath.is_file():
            raise FileNotFoundError(f"Missing public instances file: {ipath}")
        rows = load_jsonl(ipath)
        sha = file_sha256(ipath)
        rel = ipath.relative_to(REPO_ROOT).as_posix()
        inc_n = sum(1 for r in rows if r.get("incomplete"))
        files_list.append({
            "path": rel,
            "sha256": sha,
            "lines": len(rows),
            "incomplete_count": inc_n,
        })
        leaves.append(f"{rel}:{sha}")

    return {
        "created_utc": created_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_base_sha": git_base_sha,
        "generator_versions": gen_versions,
        "lib_versions": _installed_lib_versions(),
        "files": files_list,
        "merkle_root": _merkle_root(leaves),
    }


def cmd_manifest(_args: argparse.Namespace) -> int:
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    obj = compute_manifest_obj()
    MANIFEST_PATH.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {MANIFEST_PATH}: {len(obj['files'])} files, merkle_root={obj['merkle_root']}")
    return 0


def verify_manifest() -> list[str]:
    errors: list[str] = []
    if not MANIFEST_PATH.is_file():
        return [f"Missing manifest: {MANIFEST_PATH}"]
    saved = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    recomputed = compute_manifest_obj(
        created_utc=saved.get("created_utc"),
        git_base_sha=saved.get("git_base_sha"),
    )
    if saved.get("files") != recomputed.get("files"):
        errors.append("Manifest files list (sha256/lines/should_abstain) does not match recomputed values.")
    if saved.get("merkle_root") != recomputed.get("merkle_root"):
        errors.append(f"Manifest merkle_root mismatch: saved={saved.get('merkle_root')} got={recomputed.get('merkle_root')}")
    if saved.get("generator_versions") != recomputed.get("generator_versions"):
        errors.append("Manifest generator_versions mismatch.")

    # Verify sealed commitments if sealed dir is present on this machine
    sdir = get_sealed_dir()
    if SEALED_COMMITMENTS_PATH.is_file() and sdir.is_dir() and (sdir / "salt.txt").is_file():
        salt_bytes = (sdir / "salt.txt").read_text(encoding="utf-8").strip().encode("utf-8")
        sc = json.loads(SEALED_COMMITMENTS_PATH.read_text(encoding="utf-8"))
        for fid, info in sc.get("families", {}).items():
            sf = sdir / f"{fid}.jsonl"
            if not sf.is_file():
                errors.append(f"Sealed file missing for {fid}")
                continue
            raw = sf.read_bytes()
            got_hash = hashlib.sha256(salt_bytes + raw).hexdigest()
            if got_hash != info.get("commitment_sha256"):
                errors.append(f"Sealed commitment hash mismatch for {fid}")
            rows = load_jsonl(sf)
            if len(rows) != info.get("count"):
                errors.append(f"Sealed count mismatch for {fid}: expected {info.get('count')}, got {len(rows)}")
    return errors


def run_code_baseline_for_family(fid: str, *, include_sealed: bool = True) -> dict[str, Any]:
    """Run families/<f>/solve_code.py through check.py on ALL public and sealed instances."""
    chk = load_checker(fid)
    solver = load_solver(fid)
    solver_path = FAMILIES_DIR / fid / "solve_code.py"

    def _eval_split(rows: list[dict[str, Any]]) -> dict[str, int]:
        counts = {
            "n": len(rows),
            "pass": 0,
            "pass_sendback": 0,
            "silent_wrong": 0,
            "wrong_sendback": 0,
            "abstain": 0,
            "format_error": 0,
        }
        for case in rows:
            try:
                out = solver.solve(case["input"])
            except Exception:
                out = ""
            cls = chk.classify(case, out)
            counts[cls] = counts.get(cls, 0) + 1
        return counts

    pub_rows = load_jsonl(INSTANCES_DIR / f"{fid}.jsonl")
    pub_counts = _eval_split(pub_rows)

    sealed_counts = {
        "n": 0,
        "pass": 0,
        "pass_sendback": 0,
        "silent_wrong": 0,
        "wrong_sendback": 0,
        "abstain": 0,
        "format_error": 0,
    }
    sealed_path = get_sealed_dir() / f"{fid}.jsonl"
    if include_sealed and sealed_path.is_file():
        sealed_rows = load_jsonl(sealed_path)
        sealed_counts = _eval_split(sealed_rows)

    pub_fail = pub_counts["silent_wrong"] + pub_counts["wrong_sendback"] + pub_counts["abstain"] + pub_counts["format_error"]
    seal_fail = sealed_counts["silent_wrong"] + sealed_counts["wrong_sendback"] + sealed_counts["abstain"] + sealed_counts["format_error"]
    code_solvable = (pub_counts["n"] > 0 and pub_fail == 0) and (sealed_counts["n"] > 0 and seal_fail == 0)

    return {
        "family": fid,
        "code_solvable": code_solvable,
        "code_only": {
            "solver": f"families/{fid}/solve_code.py",
            "solver_sha256": file_sha256(solver_path),
            "public": pub_counts,
            "sealed": sealed_counts,
            "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }


def cmd_code_baseline(args: argparse.Namespace) -> int:
    families = [args.family] if args.family else discover_families()
    solvable_n = 0
    for fid in families:
        res = run_code_baseline_for_family(fid, include_sealed=not args.no_sealed)
        co = res["code_only"]
        p, s = co["public"], co["sealed"]
        p_ok = p["pass"] + p["pass_sendback"]
        s_ok = s["pass"] + s["pass_sendback"]
        if res["code_solvable"]:
            solvable_n += 1
        print(
            f"{fid:28s} code_solvable={str(res['code_solvable']):5s} "
            f"pub={p_ok}/{p['n']} sealed={s_ok}/{s['n']} "
            f"(pub_err: sw={p['silent_wrong']} ws={p['wrong_sendback']} ab={p['abstain']} fe={p['format_error']})"
        )
    print(f"\nSummary: {solvable_n} of {len(families)} families fully code-solvable; model needed for {len(families) - solvable_n}.")
    return 0


def cmd_verify(_args: argparse.Namespace) -> int:
    errs = verify_manifest()
    if errs:
        print("VERIFY FAILED:")
        for e in errs:
            print(f"  - {e}")
        return 1
    saved = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    print(f"VERIFY OK: {len(saved['files'])} families, merkle_root={saved['merkle_root']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="p90_families", description="Project 90 standards-verified task families CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate")
    p_gen.add_argument("--family", default=None)
    p_gen.add_argument("--dev-count", type=int, default=DEFAULT_DEV_COUNT)
    p_gen.add_argument("--pool-count", type=int, default=DEFAULT_POOL_COUNT)
    p_gen.set_defaults(func=cmd_generate)

    p_st = sub.add_parser("selftest")
    p_st.add_argument("--family", default=None)
    p_st.add_argument("--no-sealed", action="store_true")
    p_st.set_defaults(func=cmd_selftest)

    p_seal = sub.add_parser("seal")
    p_seal.add_argument("--family", default=None)
    p_seal.add_argument("--sealed-count", type=int, default=DEFAULT_SEALED_COUNT)
    p_seal.add_argument("--reseed", action="store_true")
    p_seal.add_argument("--rotate-salt", action="store_true")
    p_seal.set_defaults(func=cmd_seal)

    sub.add_parser("decontam").set_defaults(func=cmd_decontam)
    sub.add_parser("manifest").set_defaults(func=cmd_manifest)
    sub.add_parser("verify").set_defaults(func=cmd_verify)

    p_cb = sub.add_parser("code-baseline")
    p_cb.add_argument("--family", default=None)
    p_cb.add_argument("--no-sealed", action="store_true")
    p_cb.set_defaults(func=cmd_code_baseline)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
