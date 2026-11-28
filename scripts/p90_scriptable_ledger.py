#!/usr/bin/env python3
"""Generate registry/scriptable.json and docs/SCRIPTABLE.md from one source of truth.

Every built family in registry/families.json and every cataloged task in
registry/tasks.json + registry/domains/*.json appears exactly once (deduplicated
when a family links `registry_row`).

A row is marked `scriptable` ONLY when code has 0 failures on the same checker
over ALL public AND sealed instances of its certification variant. Scriptable
rows stay in the ledger and are EXCLUDED from the 90% model claim.

Usage:
  python3 scripts/p90_scriptable_ledger.py --write
  python3 scripts/p90_scriptable_ledger.py --check
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from p90.catalog import load_all_registry_tasks  # noqa: E402
from p90.schema import discover_skills, load_skill  # noqa: E402

LEDGER_JSON_PATH = REPO_ROOT / "registry" / "scriptable.json"
LEDGER_MD_PATH = REPO_ROOT / "docs" / "SCRIPTABLE.md"

EVIDENCE_COMMIT_TRANCHE_1_2 = "2916b13"
EVIDENCE_COMMIT_TRANCHE_3 = "e6232f7"


def _combine_split_stats(split_block: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(split_block, dict):
        return None
    pub = split_block.get("public")
    seal = split_block.get("sealed")
    if not isinstance(pub, dict) or not isinstance(seal, dict):
        return None
    pub_n = int(pub.get("n", 0))
    pub_ok = int(pub.get("pass", 0)) + int(pub.get("pass_sendback", 0))
    seal_n = int(seal.get("n", 0))
    seal_ok = int(seal.get("pass", 0)) + int(seal.get("pass_sendback", 0))
    tot_n = pub_n + seal_n
    tot_ok = pub_ok + seal_ok
    tot_fail = tot_n - tot_ok
    return {
        "n": tot_n,
        "pass": tot_ok,
        "failures": tot_fail,
        "pass_rate": round(100.0 * tot_ok / tot_n, 2) if tot_n else 0.0,
        "public_n": pub_n,
        "public_pass": pub_ok,
        "public_failures": pub_n - pub_ok,
        "sealed_n": seal_n,
        "sealed_pass": seal_ok,
        "sealed_failures": seal_n - seal_ok,
    }


def _certified_registry_skill_map(root: Path) -> dict[str, str]:
    """Return {registry_task_id: skill_id} for monorepo skills with verified 0-fail results."""
    mapping: dict[str, str] = {}
    if not (root / "skills").is_dir():
        return mapping
    for sid in discover_skills(root):
        res_path = root / "results" / sid / "heldout_distilled.json"
        if not res_path.is_file():
            continue
        res = json.loads(res_path.read_text(encoding="utf-8"))
        if not (res.get("summary") or {}).get("zero_failures"):
            continue
        spec = load_skill(sid, root)
        fulfills = spec.manifest.get("fulfills") or [sid]
        for tid in fulfills:
            mapping[str(tid)] = sid
    return mapping


def build_ledger(root: Path = REPO_ROOT) -> dict[str, Any]:
    fam_reg = json.loads((root / "registry" / "families.json").read_text(encoding="utf-8"))
    families = fam_reg.get("families", [])
    _tasks_meta, registry_tasks = load_all_registry_tasks(root)
    cert_skill_map = _certified_registry_skill_map(root)

    rows: list[dict[str, Any]] = []
    mapped_registry_ids: set[str] = set()
    family_ids: set[str] = set()

    for fam in sorted(families, key=lambda x: x["id"]):
        fid = str(fam["id"])
        family_ids.add(fid)
        reg_row = fam.get("registry_row")
        if reg_row:
            mapped_registry_ids.add(str(reg_row))

        variants = fam.get("variants_code_baseline") or {}
        struct_stats = _combine_split_stats(variants.get("before_structured"))
        messy_block = variants.get("after_messy")
        messy_stats = _combine_split_stats(messy_block)

        cert_variant = fam.get("certification_variant", "structured")
        cert_stats = messy_stats if (cert_variant == "messy" and messy_stats is not None) else struct_stats

        # Strict rule: scriptable ONLY when 0 failures on ALL public AND sealed of certification variant
        is_scriptable = bool(
            cert_stats is not None
            and cert_stats["n"] > 0
            and cert_stats["failures"] == 0
            and cert_stats["public_failures"] == 0
            and cert_stats["sealed_failures"] == 0
        )
        verdict = "scriptable" if is_scriptable else "needs_model"

        scriptable_on_messy: bool | None
        if messy_stats is None:
            scriptable_on_messy = None
        else:
            scriptable_on_messy = bool(
                messy_stats["n"] > 0
                and messy_stats["failures"] == 0
                and messy_stats["public_failures"] == 0
                and messy_stats["sealed_failures"] == 0
            )

        tk = fam.get("toolkit") or {}
        script_path = tk.get("path") if is_scriptable else (fam.get("baselines", {}).get("code_only") or {}).get("solution_path")
        evidence_commit = (
            EVIDENCE_COMMIT_TRANCHE_3
            if int(fam.get("tranche", 1)) >= 3
            else EVIDENCE_COMMIT_TRANCHE_1_2
        )

        rows.append(
            {
                "id": fid,
                "title": fam.get("title", fid),
                "domain": fam.get("domain", ""),
                "source": "family",
                "tranche": int(fam.get("tranche", 1)),
                "registry_row": reg_row,
                "certification_variant": cert_variant,
                "structured_code_only": struct_stats,
                "messy_code_only": messy_stats,
                "verdict": verdict,
                "scriptable_on_messy": scriptable_on_messy,
                "script_path": script_path if is_scriptable else None,
                "toolkit": tk.get("id") if is_scriptable else None,
                "operation": tk.get("operation") if is_scriptable else None,
                "bundled_runner": "toolkits/script-runner/run.py" if is_scriptable else None,
                "evidence_commit": evidence_commit,
            }
        )

    deduped_registry_rows = 0
    for task in sorted(registry_tasks, key=lambda x: x["id"]):
        tid = str(task["id"])
        if tid in family_ids or tid in mapped_registry_ids:
            deduped_registry_rows += 1
            continue
        cert_sid = cert_skill_map.get(tid)
        if cert_sid:
            verdict = "needs_model"
            ev_commit = "main"
            notes = f"P90 Certified monorepo model skill skills/{cert_sid} (no code-only baseline run)."
        else:
            verdict = "untested"
            ev_commit = None
            notes = None
        row: dict[str, Any] = {
            "id": tid,
            "title": task.get("title", tid),
            "domain": task.get("domain", ""),
            "source": "registry_row",
            "tranche": None,
            "registry_row": tid,
            "certification_variant": None,
            "structured_code_only": None,
            "messy_code_only": None,
            "verdict": verdict,
            "scriptable_on_messy": None,
            "script_path": None,
            "toolkit": None,
            "operation": None,
            "bundled_runner": None,
            "evidence_commit": ev_commit,
        }
        if notes:
            row["notes"] = notes
        rows.append(row)

    rows.sort(key=lambda r: (0 if r["source"] == "family" else 1, r["id"]))

    built_families = [r for r in rows if r["source"] == "family"]
    scriptable_rows = [r for r in rows if r["verdict"] == "scriptable"]
    needs_model_families = [r for r in built_families if r["verdict"] == "needs_model"]
    certified_model_registry_rows = [
        r for r in rows if r["source"] == "registry_row" and r["verdict"] == "needs_model"
    ]
    untested_rows = [r for r in rows if r["verdict"] == "untested"]
    not_checkable_rows = [r for r in rows if r["verdict"] == "not_checkable_or_physical"]
    messy_tested_families = [r for r in built_families if r["scriptable_on_messy"] is not None]
    messy_scriptable_families = [r for r in messy_tested_families if r["scriptable_on_messy"] is True]

    total_rows = len(rows)
    tested_families_n = len(built_families)
    tested_all_n = tested_families_n + len(certified_model_registry_rows)
    scriptable_n = len(scriptable_rows)

    totals = {
        "total_rows": total_rows,
        "registry_rows_total": len(registry_tasks),
        "registry_rows_deduplicated_into_families": deduped_registry_rows,
        "built_families_tested": tested_families_n,
        "certified_model_skill_rows": len(certified_model_registry_rows),
        "total_tested_rows": tested_all_n,
        "scriptable_count": scriptable_n,
        "scriptable_on_messy_count": len(messy_scriptable_families),
        "messy_variant_families_tested": len(messy_tested_families),
        "needs_model_families_count": len(needs_model_families),
        "needs_model_all_tested_count": len(needs_model_families) + len(certified_model_registry_rows),
        "not_checkable_or_physical_count": len(not_checkable_rows),
        "untested_count": len(untested_rows),
        "scriptable_pct_of_tested_families": round(100.0 * scriptable_n / tested_families_n, 2) if tested_families_n else 0.0,
        "scriptable_pct_of_all_tested": round(100.0 * scriptable_n / tested_all_n, 2) if tested_all_n else 0.0,
        "scriptable_pct_of_all_rows": round(100.0 * scriptable_n / total_rows, 2) if total_rows else 0.0,
        "model_only_denominator_families": tested_families_n - scriptable_n,
        "model_only_denominator_all_tested": tested_all_n - scriptable_n,
        "scriptable_excluded_from_90pct_model_claim": True,
    }

    return {
        "schema_version": "1.0",
        "generated_by": "scripts/p90_scriptable_ledger.py",
        "policy": (
            "A row is marked scriptable ONLY when deterministic code achieves 0 failures "
            "on the same checker across ALL public and sealed instances of its certification "
            "variant. Scriptable rows remain in this ledger and are EXCLUDED from the 90% "
            "model claim (model_only_denominator = tested - scriptable)."
        ),
        "evidence_commits": {
            "tranche_1_and_2_50_families": EVIDENCE_COMMIT_TRANCHE_1_2,
            "tranche_3_5_promoted_f2f04a7b_families": EVIDENCE_COMMIT_TRANCHE_3,
        },
        "totals": totals,
        "rows": rows,
    }


def _fmt_code_cell(stats: dict[str, Any] | None) -> str:
    if not stats:
        return "—"
    return f"{stats['pass']}/{stats['n']} (fail={stats['failures']}, {stats['pass_rate']:.1f}%)"


def render_markdown(ledger: dict[str, Any]) -> str:
    t = ledger["totals"]
    rows = ledger["rows"]
    families = [r for r in rows if r["source"] == "family"]
    cert_reg = [r for r in rows if r["source"] == "registry_row" and r["verdict"] != "untested"]
    untested = [r for r in rows if r["verdict"] == "untested"]

    # Domain rollup for untested planned rows
    untested_by_domain: dict[str, int] = {}
    for r in untested:
        untested_by_domain[r["domain"]] = untested_by_domain.get(r["domain"], 0) + 1

    lines = [
        "# Project 90 Scriptable Ledger",
        "",
        "> Auto-generated by [`scripts/p90_scriptable_ledger.py`](../scripts/p90_scriptable_ledger.py) alongside [`registry/scriptable.json`](../registry/scriptable.json). Never edit by hand.",
        "",
        "## Rule & Denominators",
        "",
        "- **Scriptable bar:** `verdict = \"scriptable\"` ONLY when deterministic code gets **0 failures** on the same checker over ALL public and sealed instances of the certification variant. Messy-text 0-failure counts are reported separately (`scriptable_on_messy`).",
        "- **90% model claim rule:** Scriptable tasks stay in this ledger and are **excluded** from the 90% model claim (`model_only_denominator = tested - scriptable`).",
        f"- **Evidence commits:** `{EVIDENCE_COMMIT_TRANCHE_1_2}` (original 50 Tranche 1–2 families) and `{EVIDENCE_COMMIT_TRANCHE_3}` (5 promoted `f2f04a7b` Tranche 3 families).",
        "",
        "## Totals",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Total deduplicated rows (families + registry) | **{t['total_rows']:,}** ({t['built_families_tested']} built families + {t['registry_rows_total'] - t['registry_rows_deduplicated_into_families']:,} non-overlapping registry rows; {t['registry_rows_deduplicated_into_families']} linked via `registry_row`) |",
        f"| Scriptable rows (0 failures, public + sealed) | **{t['scriptable_count']}** |",
        f"| Scriptable % of tested families (`{t['scriptable_count']}/{t['built_families_tested']}`) | **{t['scriptable_pct_of_tested_families']:.2f}%** |",
        f"| Scriptable % of all tested rows (`{t['scriptable_count']}/{t['total_tested_rows']}`) | **{t['scriptable_pct_of_all_tested']:.2f}%** |",
        f"| Scriptable % of all deduplicated rows (`{t['scriptable_count']}/{t['total_rows']:,}`) | **{t['scriptable_pct_of_all_rows']:.2f}%** |",
        f"| Scriptable on messy variant (reported separately) | **{t['scriptable_on_messy_count']}/{t['messy_variant_families_tested']}** messy-variant families |",
        f"| **Model-only denominator (tested families)** | **{t['model_only_denominator_families']}** (`{t['built_families_tested']} - {t['scriptable_count']}`) |",
        f"| **Model-only denominator (all tested rows incl. 3 certified skill rows)** | **{t['model_only_denominator_all_tested']}** (`{t['total_tested_rows']} - {t['scriptable_count']}`) |",
        f"| Untested planned registry rows | **{t['untested_count']:,}** |",
        f"| Not checkable or physical | **{t['not_checkable_or_physical_count']}** |",
        "",
        "## Built Families (55 Tested)",
        "",
        "| Family ID | Cert Variant | Verdict | Structured Code-Only (pub+sealed) | Messy Code-Only (pub+sealed) | Messy 0-Fail | Toolkit / Op | Evidence |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for r in families:
        tk_str = f"`{r['toolkit']}:{r['operation']}`" if r["toolkit"] else "—"
        messy_flag = "—" if r["scriptable_on_messy"] is None else ("yes" if r["scriptable_on_messy"] else "no")
        reg_note = f" (row `{r['registry_row']}`)" if r.get("registry_row") else ""
        lines.append(
            f"| `{r['id']}`{reg_note} | `{r['certification_variant']}` | **{r['verdict']}** | "
            f"{_fmt_code_cell(r['structured_code_only'])} | {_fmt_code_cell(r['messy_code_only'])} | "
            f"{messy_flag} | {tk_str} | `{r['evidence_commit']}` |"
        )

    if cert_reg:
        lines.extend(
            [
                "",
                "## Certified Monorepo Model Skill Registry Rows (Tested Outside Families)",
                "",
                "| Registry ID | Domain | Verdict | Notes |",
                "| --- | --- | --- | --- |",
            ]
        )
        for r in cert_reg:
            lines.append(f"| `{r['id']}` | `{r['domain']}` | **{r['verdict']}** | {r.get('notes', '')} |")

    lines.extend(
        [
            "",
            f"## Untested Planned Registry Rows ({t['untested_count']:,} rows across {len(untested_by_domain)} domains)",
            "",
            "All untested rows are present individually in [`registry/scriptable.json`](../registry/scriptable.json) with `verdict: \"untested\"`. Domain summary:",
            "",
            "| Domain | Untested Rows |",
            "| --- | --- |",
        ]
    )
    for dom, cnt in sorted(untested_by_domain.items()):
        lines.append(f"| `{dom}` | {cnt} |")

    lines.extend(
        [
            "",
            "## Regenerate & Verify Zero Drift",
            "",
            "```sh",
            "python3 scripts/p90_scriptable_ledger.py --write",
            "python3 scripts/p90_scriptable_ledger.py --check",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate or verify registry/scriptable.json and docs/SCRIPTABLE.md")
    ap.add_argument("--write", action="store_true", help="Write registry/scriptable.json and docs/SCRIPTABLE.md")
    ap.add_argument("--check", action="store_true", help="Fail if checked-in files drift from generator output")
    args = ap.parse_args(argv)

    ledger = build_ledger(REPO_ROOT)
    json_text = json.dumps(ledger, indent=2, ensure_ascii=False) + "\n"
    md_text = render_markdown(ledger)

    if args.write:
        LEDGER_JSON_PATH.write_text(json_text, encoding="utf-8")
        LEDGER_MD_PATH.write_text(md_text, encoding="utf-8")
        t = ledger["totals"]
        print(
            f"Wrote {LEDGER_JSON_PATH.relative_to(REPO_ROOT)} and {LEDGER_MD_PATH.relative_to(REPO_ROOT)}: "
            f"rows={t['total_rows']}, scriptable={t['scriptable_count']}/{t['built_families_tested']} "
            f"({t['scriptable_pct_of_tested_families']}% of tested families, {t['scriptable_pct_of_all_rows']}% of all), "
            f"model_only_denom={t['model_only_denominator_families']} families ({t['model_only_denominator_all_tested']} all tested)."
        )
        return 0

    if args.check:
        errors: list[str] = []
        if not LEDGER_JSON_PATH.is_file() or LEDGER_JSON_PATH.read_text(encoding="utf-8") != json_text:
            errors.append(f"{LEDGER_JSON_PATH.relative_to(REPO_ROOT)} is missing or out of date")
        if not LEDGER_MD_PATH.is_file() or LEDGER_MD_PATH.read_text(encoding="utf-8") != md_text:
            errors.append(f"{LEDGER_MD_PATH.relative_to(REPO_ROOT)} is missing or out of date")
        if errors:
            for e in errors:
                print(f"DRIFT: {e}", file=sys.stderr)
            return 1
        print(f"OK: registry/scriptable.json and docs/SCRIPTABLE.md match generator ({ledger['totals']['total_rows']} rows).")
        return 0

    print(json.dumps(ledger["totals"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
