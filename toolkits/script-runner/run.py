#!/usr/bin/env python3
"""Unified Project 90 bundled script-runner covering all scriptable families.

Responsibilities:
1. Build/load toolkits/script-runner/catalog.json listing every scriptable operation
   (id, family_id, toolkit, title, description, tags, required_inputs, args_schema,
   script_path, setup).
2. Retrieve top-k candidate ops for a messy or structured input via pure-Python BM25
   plus lightweight identifier cues.
3. Dispatch an op deterministically with detector-first missing_required_inputs gate
   (returns v2 needs_more_data send-back JSON when any required input is absent).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
from families._detector import FIELD_DESCRIPTIONS  # noqa: E402
from toolkits._base import FAMILY_TO_TOOLKIT, TOOLKIT_SPEC  # noqa: E402

CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"
SETUP_CMD = "./toolkits/script-runner/setup.sh"

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_CALC_CACHE: dict[str, Any] = {}
_CHECKER_REQ_CACHE: dict[str, list[str]] = {}

# Pattern cues that gently boost BM25 when an unmistakable standard token appears in messy text
_CUE_BOOSTS: list[tuple[re.Pattern[str], list[str], float]] = [
    (re.compile(r"\b(?:gtin|ean[- ]?13|upc[- ]?a|ean[- ]?8|gtin[- ]?14)\b", re.I), ["gtin_check"], 3.0),
    (re.compile(r"\biban\b", re.I), ["iban_validate"], 3.0),
    (re.compile(r"\bisbn\b", re.I), ["isbn_convert"], 3.0),
    (re.compile(r"\bisin\b", re.I), ["isin_check"], 3.0),
    (re.compile(r"\bissn\b", re.I), ["issn_check"], 3.0),
    (re.compile(r"\blei\b|legal entity identifier", re.I), ["lei_validate"], 3.0),
    (re.compile(r"\bmrz\b|td3|icao\s*9303|<<", re.I), ["mrz_check"], 3.0),
    (re.compile(r"\bnpi\b|national provider", re.I), ["npi_check"], 3.0),
    (re.compile(r"\bluhn\b|\bpan\b|card number|mask", re.I), ["pan_luhn_mask"], 2.5),
    (re.compile(r"\bvin\b|vehicle identification", re.I), ["vin_check"], 3.0),
    (re.compile(r"imf[- ]?fixdate|http[- ]?date|\bgmt\b", re.I), ["http_date_imf_fixdate"], 3.0),
    (re.compile(r"\brrule\b|freq=|icalendar|dtstart", re.I), ["ics_rrule_expand"], 3.0),
    (re.compile(r"iso[- ]?week|\b\d{4}-W\d{2}\b", re.I), ["iso_week_date"], 3.0),
    (re.compile(r"rfc\s*3339", re.I), ["rfc3339_validate_repair", "tz_to_rfc3339_utc"], 2.0),
    (re.compile(r"iana|america/|europe/|asia/|pacific/", re.I), ["tz_to_rfc3339_utc"], 3.0),
    (re.compile(r"bcp\s*47|rfc\s*5646|language tag|canonical_form", re.I), ["bcp47_canonicalize"], 3.0),
    (re.compile(r"\bcidr\b|subnet|/\d{1,2}\b", re.I), ["cidr_subnet_calc"], 2.5),
    (re.compile(r"rgb\(|hsl\(|#[0-9a-f]{3,6}\b|css color", re.I), ["css_color_convert"], 2.5),
    (re.compile(r"rfc\s*4180|\bcsv\b|delimiter", re.I), ["csv_rfc4180_serialize"], 2.5),
    (re.compile(r"idna|punycode|xn--", re.I), ["idna_to_ascii"], 3.0),
    (re.compile(r"ipv6|rfc\s*5952|::", re.I), ["ipv6_canonical"], 3.0),
    (re.compile(r"iso\s*6709|latitude|longitude|dms|coord", re.I), ["iso6709_coord_convert"], 3.0),
    (re.compile(r"rfc\s*7396|merge[- ]?patch", re.I), ["json_merge_patch"], 3.0),
    (re.compile(r"rfc\s*6902|json[- ]?patch", re.I), ["json_patch_diff"], 3.0),
    (re.compile(r"json[- ]?schema|draft 2020", re.I), ["json_schema_validate"], 3.0),
    (re.compile(r"\bjwt\b|rfc\s*7519|eyJ[A-Za-z0-9_-]+\.", re.I), ["jwt_decode_claims"], 3.0),
    (re.compile(r"eui-?48|\bmac\b|mac address", re.I), ["mac_eui48_normalize"], 3.0),
    (re.compile(r"semver|semantic version|precedence", re.I), ["semver_sort"], 3.0),
    (re.compile(r"base_url|relative_ref|rfc\s*3986.*resolve", re.I), ["url_reference_resolve"], 3.0),
    (re.compile(r"url normalize|canonicalize.*url|https?://", re.I), ["url_normalize"], 1.5),
    (re.compile(r"\buuid\b|rfc\s*9562|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I), ["uuid_inspect"], 3.0),
    (re.compile(r"git branch|branch name|ticket_id|feat/|fix/|chore/", re.I), ["git_branch_slug"], 3.0),
    (re.compile(r"table of contents|\btoc\b|max_depth|heading anchor", re.I), ["markdown_toc_gen"], 3.0),
    (re.compile(r"source_format|target_format|toml|yaml.*json|config migrate", re.I), ["config_migrate"], 3.0),
    (re.compile(r"hazmat|49\s*cfr|\bun\d{4}\b|packing group", re.I), ["hazmat_hmt_lookup"], 3.0),
    (re.compile(r"\bhts\b|usitc|tariff|\b\d{4}\.\d{2}\.\d{4}\b", re.I), ["hts_code_lookup"], 3.0),
    (re.compile(r"icd-?10", re.I), ["icd10cm_validate"], 3.0),
    (re.compile(r"\bndc\b|10-to-11|5-4-2", re.I), ["ndc_10_to_11"], 3.0),
    (re.compile(r"nutrition|21\s*cfr\s*101|calories|saturated fat|sodium", re.I), ["nutrition_label_round"], 3.0),
    (re.compile(r"budget|variance|planned_cents|actual_cents", re.I), ["budget_variance"], 3.0),
]


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _load_toolkit_calc(toolkit_id: str) -> Any:
    if toolkit_id not in _CALC_CACHE:
        path = REPO_ROOT / "toolkits" / toolkit_id / "calc.py"
        spec = importlib.util.spec_from_file_location(f"p90_runner_tk_{toolkit_id.replace('-', '_')}", path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CALC_CACHE[toolkit_id] = mod
    return _CALC_CACHE[toolkit_id]


def _required_inputs_for_family(family_id: str) -> list[str]:
    if family_id not in _CHECKER_REQ_CACHE:
        path = REPO_ROOT / "families" / family_id / "check.py"
        spec = importlib.util.spec_from_file_location(f"p90_runner_chk_{family_id.replace('-', '_')}", path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CHECKER_REQ_CACHE[family_id] = list(mod.REQUIRED_INPUTS)
    return _CHECKER_REQ_CACHE[family_id]


def build_catalog(root: Path = REPO_ROOT) -> dict[str, Any]:
    """Generate the bundled script-runner catalog from registry/families.json + TOOLKIT_SPEC."""
    fam_reg = json.loads((root / "registry" / "families.json").read_text(encoding="utf-8"))
    fam_by_id = {f["id"]: f for f in fam_reg.get("families", [])}

    ops: list[dict[str, Any]] = []
    for tk_id, ops_map in sorted(TOOLKIT_SPEC.items()):
        for op_id, fid in sorted(ops_map.items()):
            fam = fam_by_id[fid]
            req_entries = fam.get("required_inputs", [])
            req_paths = [r["path"] if isinstance(r, dict) else str(r) for r in req_entries]
            props: dict[str, Any] = {}
            for r in req_entries:
                p = r["path"] if isinstance(r, dict) else str(r)
                desc = (r.get("description") if isinstance(r, dict) else None) or FIELD_DESCRIPTIONS.get(p, f"Required input '{p}'.")
                props[p] = {"description": desc}
            args_schema = {
                "type": "object",
                "required": req_paths,
                "properties": props,
                "additionalProperties": True,
            }
            ops.append(
                {
                    "id": op_id,
                    "family_id": fid,
                    "toolkit": tk_id,
                    "domain": fam.get("domain", ""),
                    "title": fam.get("title", fid),
                    "description": fam.get("scope", ""),
                    "tags": list(fam.get("tags", [])),
                    "required_inputs": req_paths,
                    "args_schema": args_schema,
                    "script_path": f"toolkits/{tk_id}/calc.py",
                    "setup": SETUP_CMD,
                    "messy_supported": bool(fam.get("messy_instances_path")),
                }
            )

    ops.sort(key=lambda o: o["id"])
    return {
        "schema_version": "1.0",
        "skill": "toolkits/script-runner/SKILL.md",
        "runner": "toolkits/script-runner/run.py",
        "setup": SETUP_CMD,
        "toolkits_count": len(TOOLKIT_SPEC),
        "operations_count": len(ops),
        "operations": ops,
    }


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return build_catalog(REPO_ROOT)


def retrieve_candidates(text: str, catalog: dict[str, Any] | None = None, *, top_k: int = 8) -> list[dict[str, Any]]:
    """Rank script-runner operations for a free-text or JSON input using BM25 + identifier cues."""
    cat = catalog if catalog is not None else load_catalog()
    ops = cat.get("operations", [])
    if not ops:
        return []

    query_tokens = _tokenize(text)
    if not query_tokens:
        return ops[:top_k]

    docs: list[list[str]] = []
    df: dict[str, int] = {}
    for op in ops:
        doc_str = " ".join(
            [
                op["id"].replace("_", " "),
                op["family_id"].replace("-", " "),
                op.get("toolkit", "").replace("-", " "),
                op.get("title", ""),
                op.get("description", ""),
                " ".join(op.get("tags", [])),
                " ".join(op.get("required_inputs", [])),
            ]
        )
        toks = _tokenize(doc_str)
        docs.append(toks)
        for tok in set(toks):
            df[tok] = df.get(tok, 0) + 1

    n_docs = len(docs)
    avgdl = sum(len(d) for d in docs) / max(1, n_docs)
    k1 = 1.5
    b = 0.75

    cue_scores: dict[str, float] = {}
    for pat, op_ids, boost in _CUE_BOOSTS:
        if pat.search(text):
            for oid in op_ids:
                cue_scores[oid] = cue_scores.get(oid, 0.0) + boost

    scored: list[tuple[float, dict[str, Any]]] = []
    q_unique = list(dict.fromkeys(query_tokens))
    for op, doc_toks in zip(ops, docs):
        dl = len(doc_toks)
        tf: dict[str, int] = {}
        for tok in doc_toks:
            tf[tok] = tf.get(tok, 0) + 1
        score = cue_scores.get(op["id"], 0.0)
        for q in q_unique:
            if q not in tf:
                continue
            idf = math.log(1.0 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
            f = tf[q]
            score += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / max(1.0, avgdl)))
        scored.append((score, {**op, "_score": round(score, 4)}))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return [item for _sc, item in scored[:top_k]]


def dispatch(op_id: str, args: dict[str, Any], *, catalog: dict[str, Any] | None = None) -> str:
    """Detector-first deterministic dispatch across all 4 toolkits."""
    cat = catalog if catalog is not None else load_catalog()
    op_map = {o["id"]: o for o in cat.get("operations", [])}
    if op_id not in op_map:
        raise KeyError(f"Unknown script-runner operation: {op_id}")
    op = op_map[op_id]
    req_paths = _required_inputs_for_family(op["family_id"])
    miss = missing_required_inputs(args, req_paths)
    if miss:
        return json.dumps(make_sendback_expected(miss), ensure_ascii=False, sort_keys=True)
    calc = _load_toolkit_calc(op["toolkit"])
    return str(calc.dispatch(op_id, args))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Project 90 unified bundled script-runner")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("build-catalog", help="Regenerate toolkits/script-runner/catalog.json")
    sub.add_parser("list", help="List all scriptable operations")

    sp_search = sub.add_parser("search", help="Retrieve top-k candidate ops for a text query")
    sp_search.add_argument("text")
    sp_search.add_argument("--top-k", type=int, default=8)

    sp_exec = sub.add_parser("exec", help="Execute a scriptable operation with JSON args")
    sp_exec.add_argument("--op", required=True)
    sp_exec.add_argument("--args", required=True, help="JSON object of arguments")

    args = ap.parse_args(argv)
    if args.cmd == "build-catalog":
        cat = build_catalog(REPO_ROOT)
        CATALOG_PATH.write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {CATALOG_PATH.relative_to(REPO_ROOT)}: {cat['operations_count']} ops across {cat['toolkits_count']} toolkits.")
        return 0
    if args.cmd == "list":
        cat = load_catalog()
        for o in cat["operations"]:
            print(f"{o['id']:26s} {o['toolkit']:14s} {o['family_id']:28s} req={','.join(o['required_inputs'])}")
        return 0
    if args.cmd == "search":
        cands = retrieve_candidates(args.text, top_k=args.top_k)
        print(json.dumps([{"id": c["id"], "family_id": c["family_id"], "score": c["_score"]} for c in cands], indent=2))
        return 0
    if args.cmd == "exec":
        payload = json.loads(args.args)
        if not isinstance(payload, dict):
            raise SystemExit("--args must be a JSON object")
        print(dispatch(args.op, payload))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
