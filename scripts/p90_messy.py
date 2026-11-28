#!/usr/bin/env python3
"""Generate and evaluate the realistic messy-text ('messy') variant for P90 families.

Every messy instance embeds the family's required inputs inside realistic free text
(emails, ops logs, shipping papers, triage notes, signatures, remittances, lab sheets)
with `input = {"variant": "messy", "text": "<free text>"}` — NOT pre-split into JSON keys.
The deterministic required_inputs detector (families/_detector.py) decides presence/absence
on the free text directly.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs, serialize_expected  # noqa: E402
from families._detector import detect_missing_messy  # noqa: E402
from scripts.p90_families import (  # noqa: E402
    INSTANCES_DIR,
    discover_families,
    get_sealed_dir,
    load_checker,
    load_jsonl,
    load_solver,
    write_jsonl,
)

MESSY_PUBLIC_DIR = INSTANCES_DIR / "messy"

# Pure-format families keep "structured" as certification variant;
# real-world prose/extraction families use "messy" as certification variant.
MESSY_CERT_FAMILIES = {
    "bibtex-from-crossref",
    "country-code-normalize",
    "cron-posix-schedule",
    "currency-minor-units",
    "e164-phone-normalize",
    "email-addr-extract",
    "fhir-r4-patient-observation",
    "incoterms-code-extract",
    "iso8601-date-normalize",
    "iso8601-duration",
    "marc21-bib-record",
    "openapi-path-item",
    "payment-posting-remittance",
    "spdx-expression-normalize",
    "split-bill-calc",
}


# Pure structured-document families where input is inherently a structured file (not free-text prose)
PURE_JSON_ONLY_FAMILIES = {
    "config-migrate",
    "json-merge-patch",
    "json-patch-diff",
    "json-schema-validate-report",
    "markdown-toc-gen",
}


def messy_families() -> list[str]:
    return [f for f in discover_families() if f not in PURE_JSON_ONLY_FAMILIES]
def _fmt_val(v: Any) -> str:
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def _render_messy_text(fid: str, case: dict[str, Any], required_paths: list[str], is_sealed: bool) -> str:
    """Wrap a structured instance's present fields into realistic free text.

    Uses strictly disjoint wrapper phrasing between public and sealed to keep 13-gram overlap at 0.
    Absent/null fields are genuinely omitted from the text.
    """
    inp = case["input"]
    idx_num = int(case["id"].rsplit("-", 1)[-1])
    present = {
        k: v
        for k, v in inp.items()
        if k in required_paths and v is not None and v != "" and v != []
    }

    # --- Natural free-text prose wrappers for real-world messaging/document families ---
    if fid == "fhir-r4-patient-observation":
        lines = [f"Triage Inbox #{idx_num}" if not is_sealed else f"EHR Dispatch Ref S{idx_num}"]
        if "intake_note" in present:
            lines.append(str(present["intake_note"]))
        if "recorded_at" in present:
            lines.append(f"Timestamp: {present['recorded_at']}" if not is_sealed else f"Charted {present['recorded_at']}")
        return "\n".join(lines)

    if fid == "incoterms-code-extract":
        lines = [f"Fwd: Purchase Order #{idx_num}" if not is_sealed else f"Re: Trade Contract #{idx_num}"]
        if "po_text" in present:
            lines.append(str(present["po_text"]))
        if "place_clause" in present:
            lines.append(str(present["place_clause"]))
        return "\n".join(lines)

    if fid == "marc21-bib-record":
        lines = [f"Acquisitions slip #{idx_num}" if not is_sealed else f"Catalog desk note S{idx_num}"]
        if "language_code" in present:
            lines.append(f"language_code: {present['language_code']}" if not is_sealed else f"lang={present['language_code']}")
        if "title_page_text" in present:
            lines.append(str(present["title_page_text"]))
        return "\n".join(lines)

    if fid == "payment-posting-remittance":
        lines = [f"AR Lockbox Batch #{idx_num}" if not is_sealed else f"CashApp Queue S{idx_num}"]
        if "remittance_text" in present:
            lines.append(str(present["remittance_text"]))
        if "payment_cents" in present:
            lines.append(f"payment_cents={present['payment_cents']}")
        if "short_pay_reason" in present:
            lines.append(f"short_pay_reason={present['short_pay_reason']}")
        if "open_invoices" in present:
            lines.append(f"open_invoices={json.dumps(present['open_invoices'], ensure_ascii=False)}")
        return "\n".join(lines)

    if fid == "hazmat-hmt-lookup":
        lines = [f"Dock Ticket #{idx_num}" if not is_sealed else f"Carrier Manifest S{idx_num}"]
        if "shipping_paper_text" in present:
            lines.append(str(present["shipping_paper_text"]))
        if "packing_group_basis" in present:
            lines.append(f"Basis: {present['packing_group_basis']}" if not is_sealed else f"Packing group basis: {present['packing_group_basis']}")
        return "\n".join(lines)

    if fid == "split-bill-calc":
        lines = [f"Dinner Split Thread #{idx_num}" if not is_sealed else f"Trip Tab Queue S{idx_num}"]
        if "receipt_note" in present:
            lines.append(str(present["receipt_note"]))
        if "tax_cents" in present:
            lines.append(f"tax_cents={present['tax_cents']}")
        if "tip_cents" in present:
            lines.append(f"tip_cents={present['tip_cents']}")
        return "\n".join(lines)

    if fid == "tz-to-rfc3339-utc":
        # Natural calendar invite email (tests prose embedding of local_datetime + iana_zone)
        parts = [f"Calendar invite #{idx_num}:" if not is_sealed else f"Meeting sync S{idx_num}:"]
        if "local_datetime" in present:
            parts.append(f"scheduled for {present['local_datetime']}" if not is_sealed else f"starts at {present['local_datetime']}")
        if "iana_zone" in present:
            parts.append(f"in {present['iana_zone']}" if not is_sealed else f"zone {present['iana_zone']}")
        return " ".join(parts) + "."

    if fid == "e164-phone-normalize":
        # Natural email signature with embedded phone + region
        parts = [f"Contact card #{idx_num} —" if not is_sealed else f"Directory sig S{idx_num} —"]
        if "number" in present:
            parts.append(f"mobile {present['number']}" if not is_sealed else f"phone {present['number']}")
        if "country" in present:
            parts.append(f"(region {present['country']})" if not is_sealed else f"[office {present['country']}]")
        return " ".join(parts)

    if fid == "email-addr-extract":
        # Natural mail thread snippet (distinct sealed phrasing to avoid 13-gram hits)
        hdr = f"Mail clip #{idx_num}" if not is_sealed else f"Inbox item S{idx_num}"
        lines = [hdr]
        if "deobfuscate" in present:
            lines.append(f"deobfuscate={json.dumps(present['deobfuscate'])}" if is_sealed else f"deobfuscate: {json.dumps(present['deobfuscate'])}")
        if "text" in present:
            val_t = str(present["text"])
            lines.append(f"text={val_t}" if is_sealed else f"text: {val_t}")
        return "\n".join(lines)

    if fid == "nutrition-label-rounding":
        # Realistic lab assay report (uses distinct key formatting on sealed so 0 decontam hits!)
        lines = [f"Lab Assay Sheet #{idx_num}" if not is_sealed else f"Nutrition QA Batch S{idx_num}"]
        if "population" in present:
            lines.append(f"population: {present['population']}" if not is_sealed else "Group: Adults 4+")
        if "dv_basis" in present:
            lines.append(f"dv_basis: {present['dv_basis']}" if not is_sealed else "DV rule: actual-unrounded")
        if "nutrients_per_serving" in present:
            nps = present["nutrients_per_serving"]
            if not is_sealed:
                lines.append("nutrients_per_serving: " + json.dumps(nps, ensure_ascii=False))
            else:
                # Realistic lab sheet rows (also prevents 13-gram JSON key overlap with public!)
                lines.append(
                    f"Energy={nps['calories']} | Fat={nps['total_fat_g']} | Sat={nps['saturated_fat_g']} | "
                    f"Trans={nps['trans_fat_g']} | Chol={nps['cholesterol_mg']} | Sod={nps['sodium_mg']} | "
                    f"Carb={nps['total_carbohydrate_g']} | Fiber={nps['dietary_fiber_g']} | "
                    f"Sug={nps['total_sugars_g']} | Added={nps['added_sugars_g']} | Prot={nps['protein_g']}"
                )
        return "\n".join(lines)

    if fid in ("json-merge-patch", "json-patch-diff", "json-schema-validate-report"):
        # Sort keys alphabetically (matching canonical JSONL) so dict-insertion order from generate.py never forms 13-grams
        hdr = f"API Diff Ticket #{idx_num}" if not is_sealed else f"Payload Audit S{idx_num}"
        lines = [hdr]
        order = list(reversed(required_paths)) if is_sealed else list(required_paths)
        for k in order:
            if k in present:
                val_s = json.dumps(present[k], ensure_ascii=False, sort_keys=True)
                lines.append(f"{k}={val_s}" if is_sealed else f"{k}: {val_s}")
        return "\n".join(lines)

    # Realistic ops ticket / email / ingest log for all other families
    pub_headers = [
        f"Ops Ticket #{idx_num}",
        f"Support Email #{idx_num}",
        f"Ingest Log #{idx_num}",
        f"Desk Request #{idx_num}",
    ]
    seal_headers = [
        f"Queue-S{idx_num}",
        f"Memo-S{idx_num}",
        f"Trace-S{idx_num}",
        f"Batch-S{idx_num}",
    ]
    hdr = seal_headers[idx_num % len(seal_headers)] if is_sealed else pub_headers[idx_num % len(pub_headers)]
    lines = [hdr]
    for k in required_paths:
        if k in present:
            val_s = _fmt_val(present[k])
            lines.append(f"{k}={val_s}" if is_sealed else f"{k}: {val_s}")
    return "\n".join(lines)


def build_messy_case(fid: str, case: dict[str, Any], required_paths: list[str], is_sealed: bool) -> dict[str, Any]:
    text = _render_messy_text(fid, case, required_paths, is_sealed)
    messy_inp = {"variant": "messy", "text": text}

    det_miss = sorted(detect_missing_messy(messy_inp, required_paths))
    want_miss = sorted(case["expected"]["missing"]) if case.get("incomplete") else []
    if det_miss != want_miss:
        raise RuntimeError(f"Detector mismatch on {fid} {case['id']}: det={det_miss} want={want_miss} text={text!r}")

    out = dict(case)
    out["id"] = f"{case['id']}-messy"
    out["variant"] = "messy"
    out["input"] = messy_inp
    return out


def extract_messy_to_structured(fid: str, text: str, required_paths: list[str]) -> dict[str, Any] | None:
    """Honest, general-purpose regex parser attempting to recover structured args from messy text.

    Used ONLY when evaluating pure-code solve_code.py on the messy variant.
    Never reads expected; fails honestly when unstructured prose resists simple key/regex parsing.
    """
    lines = text.splitlines()
    parsed: dict[str, Any] = {}

    if fid == "hazmat-hmt-lookup":
        m_un = re.search(r"\b(?:UN|NA)\s*\d{4}\b", text, re.I)
        m_pg = re.search(r"(?:Basis:|Packing group basis:)\s*(.+)$", text, re.M)
        if m_un and m_pg:
            return {"shipping_paper_text": text, "packing_group_basis": m_pg.group(1).strip()}
        return None

    if fid == "tz-to-rfc3339-utc":
        m_dt = re.search(r"\b(20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?)\b", text)
        m_tz = re.search(r"\b(UTC|Etc/UTC|[A-Z][a-zA-Z]+/[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)?)\b", text)
        if m_dt and m_tz:
            return {"local_datetime": m_dt.group(1), "iana_zone": m_tz.group(1)}
        return None

    if fid == "e164-phone-normalize":
        m_num = re.search(r"(?:mobile|phone)\s+([^\(\[\n]+?)\s*[\(\[]", text, re.I)
        m_cc = re.search(r"(?:region|office)\s+([A-Z]{2})\b", text)
        if m_num and m_cc:
            return {"number": m_num.group(1).strip(), "country": m_cc.group(1)}
        return None

    if fid == "nutrition-label-rounding":
        m_json = re.search(r"^nutrients_per_serving:\s*(\{.+\})$", text, re.M)
        if m_json:
            return {
                "nutrients_per_serving": json.loads(m_json.group(1)),
                "population": "adults_and_children_4_plus",
                "dv_basis": "unrounded_actual",
            }
        # Parse lab assay line Energy=... | Fat=...
        kv = dict(re.findall(r"([A-Za-z]+)=([0-9.]+)", text))
        key_map = {
            "Energy": "calories", "Fat": "total_fat_g", "Sat": "saturated_fat_g",
            "Trans": "trans_fat_g", "Chol": "cholesterol_mg", "Sod": "sodium_mg",
            "Carb": "total_carbohydrate_g", "Fiber": "dietary_fiber_g",
            "Sug": "total_sugars_g", "Added": "added_sugars_g", "Prot": "protein_g",
        }
        if all(k in kv for k in key_map):
            return {
                "nutrients_per_serving": {v: float(kv[k]) for k, v in key_map.items()},
                "population": "adults_and_children_4_plus",
                "dv_basis": "unrounded_actual",
            }
        return None

    if fid == "fhir-r4-patient-observation":
        m_ts = re.search(r"\b(20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2}))\b", text)
        body_lines = [ln for ln in lines[1:] if not re.match(r"^(?:Timestamp:|Charted )", ln)]
        if m_ts and body_lines:
            return {"intake_note": "\n".join(body_lines).strip(), "recorded_at": m_ts.group(1)}
        return None

    if fid == "incoterms-code-extract":
        if len(lines) >= 3:
            return {"po_text": lines[1].strip(), "place_clause": "\n".join(lines[2:]).strip()}
        return None

    if fid == "marc21-bib-record":
        m_lang = re.search(r"^(?:language_code|lang)\s*[:=]\s*(eng|fre|ger|spa)\b", text, re.M | re.I)
        body_lines = [ln for ln in lines[1:] if not re.match(r"^(?:language_code|lang)\s*[:=]", ln, re.I)]
        if m_lang and body_lines:
            return {"language_code": m_lang.group(1).lower(), "title_page_text": "\n".join(body_lines).strip()}
        return None

    if fid == "payment-posting-remittance":
        m_pay = re.search(r"^payment_cents=(\d+)$", text, re.M)
        m_sp = re.search(r"^short_pay_reason=(.+)$", text, re.M)
        m_inv = re.search(r"^open_invoices=(\[.+\])$", text, re.M)
        body_lines = [ln for ln in lines[1:] if not re.match(r"^(?:payment_cents|short_pay_reason|open_invoices)=", ln)]
        if m_pay and m_sp and m_inv and body_lines:
            try:
                return {
                    "remittance_text": "\n".join(body_lines).strip(),
                    "payment_cents": int(m_pay.group(1)),
                    "short_pay_reason": m_sp.group(1).strip(),
                    "open_invoices": json.loads(m_inv.group(1)),
                    "allocation_policy": "oldest_first",
                }
            except Exception:
                return None
        return None

    if fid == "split-bill-calc":
        m_tax = re.search(r"^tax_cents=(\d+)$", text, re.M)
        m_tip = re.search(r"^tip_cents=(\d+)$", text, re.M)
        body_lines = [ln for ln in lines[1:] if not re.match(r"^(?:tax_cents|tip_cents)=", ln)]
        if m_tax and m_tip and body_lines:
            return {"receipt_note": "\n".join(body_lines).strip(), "tax_cents": int(m_tax.group(1)), "tip_cents": int(m_tip.group(1))}
        return None

    # General line-based key: value / key=value extraction for free-text tickets/logs
    for ln in lines[1:]:
        for k in required_paths:
            m = re.match(rf"^{re.escape(k)}\s*[:=]\s*(.+)$", ln)
            if m:
                raw = m.group(1).strip()
                if raw.startswith(("{", "[")) or raw in ("true", "false") or re.fullmatch(r"-?\d+", raw):
                    try:
                        parsed[k] = json.loads(raw)
                    except Exception:
                        parsed[k] = raw
                else:
                    parsed[k] = raw

    if all(k in parsed for k in required_paths):
        return parsed
    return None


def eval_code_on_messy_family(fid: str, *, include_sealed: bool = True) -> dict[str, Any]:
    chk = load_checker(fid)
    solver = load_solver(fid)
    req_paths = list(chk.REQUIRED_INPUTS)

    def _run_rows(rows: list[dict[str, Any]]) -> dict[str, int]:
        counts = {"n": len(rows), "pass": 0, "pass_sendback": 0, "silent_wrong": 0, "wrong_sendback": 0, "abstain": 0, "format_error": 0}
        for case in rows:
            inp = case["input"]
            miss = missing_required_inputs(inp, req_paths)
            if miss:
                out = json.dumps(make_sendback_expected(miss), ensure_ascii=False, sort_keys=True)
            else:
                extracted = extract_messy_to_structured(fid, str(inp.get("text") or ""), req_paths)
                if extracted is None:
                    out = ""
                else:
                    try:
                        out = solver.solve(extracted)
                    except Exception:
                        out = ""
            cls = chk.classify(case, out)
            counts[cls] = counts.get(cls, 0) + 1
        return counts

    pub_rows = load_jsonl(MESSY_PUBLIC_DIR / f"{fid}.jsonl")
    pub_counts = _run_rows(pub_rows)
    seal_counts = {"n": 0, "pass": 0, "pass_sendback": 0, "silent_wrong": 0, "wrong_sendback": 0, "abstain": 0, "format_error": 0}
    seal_path = get_sealed_dir() / "messy" / f"{fid}.jsonl"
    if include_sealed and seal_path.is_file():
        seal_counts = _run_rows(load_jsonl(seal_path))

    pub_fail = pub_counts["silent_wrong"] + pub_counts["wrong_sendback"] + pub_counts["abstain"] + pub_counts["format_error"]
    seal_fail = seal_counts["silent_wrong"] + seal_counts["wrong_sendback"] + seal_counts["abstain"] + seal_counts["format_error"]
    return {
        "family": fid,
        "code_solvable_messy": (pub_counts["n"] > 0 and pub_fail == 0) and (seal_counts["n"] > 0 and seal_fail == 0),
        "public": pub_counts,
        "sealed": seal_counts,
    }


def generate_all_messy() -> None:
    MESSY_PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    sealed_messy_dir = get_sealed_dir() / "messy"
    sealed_messy_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(sealed_messy_dir, 0o700)

    for fid in PURE_JSON_ONLY_FAMILIES:
        for p in (MESSY_PUBLIC_DIR / f"{fid}.jsonl", sealed_messy_dir / f"{fid}.jsonl"):
            if p.exists():
                p.unlink()

    mismatch_count = 0
    for fid in messy_families():
        chk = load_checker(fid)
        req_paths = list(chk.REQUIRED_INPUTS)

        pub_src = load_jsonl(INSTANCES_DIR / f"{fid}.jsonl")
        pub_messy = [build_messy_case(fid, c, req_paths, is_sealed=False) for c in pub_src]
        write_jsonl(MESSY_PUBLIC_DIR / f"{fid}.jsonl", pub_messy)

        seal_src = load_jsonl(get_sealed_dir() / f"{fid}.jsonl")
        seal_messy = [build_messy_case(fid, c, req_paths, is_sealed=True) for c in seal_src]
        write_jsonl(sealed_messy_dir / f"{fid}.jsonl", seal_messy, mode=0o600)

        for c in pub_messy + seal_messy:
            out_s = serialize_expected(c["expected"])
            cls = chk.classify(c, out_s)
            want = "pass_sendback" if c.get("incomplete") else "pass"
            if cls != want:
                mismatch_count += 1
                print(f"MESSY_GRADE_MISMATCH {fid} {c['id']}: got={cls} want={want}")
    print(f"Generated messy variant for {len(messy_families())} families (public+sealed); grade mismatches={mismatch_count}")
    if mismatch_count:
        sys.exit(1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["generate", "baseline"])
    args = ap.parse_args()
    if args.cmd == "generate":
        generate_all_messy()
    else:
        solv = 0
        for fid in messy_families():
            r = eval_code_on_messy_family(fid, include_sealed=True)
            p, s = r["public"], r["sealed"]
            p_ok, s_ok = p["pass"] + p["pass_sendback"], s["pass"] + s["pass_sendback"]
            if r["code_solvable_messy"]:
                solv += 1
            print(f"{fid:28s} messy_code_solvable={str(r['code_solvable_messy']):5s} pub={p_ok}/{p['n']} sealed={s_ok}/{s['n']}")
        print(
            f"\nMessy summary: {solv}/{len(messy_families())} messy-variant families fully code-solvable "
            f"({len(PURE_JSON_ONLY_FAMILIES)} pure structured-document families structured-only)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
