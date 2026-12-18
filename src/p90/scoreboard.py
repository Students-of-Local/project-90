"""Generate docs/SCOREBOARD.md strictly from verified JSON files under results/."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from p90.catalog import (
    TIER_ROUTED,
    TIER_UNSTRUCTURED,
    build_catalog,
    format_headline,
    load_all_registry_tasks,
    sync_readme_counts,
)
from p90.schema import repo_root


def _load_results(root: Path) -> dict[str, dict[str, dict[str, Any]]]:
    results_dir = root / "results"
    grouped: dict[str, dict[str, dict[str, Any]]] = {}
    if not results_dir.is_dir():
        return grouped
    for skill_dir in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        for jf in sorted(skill_dir.glob("heldout_*.json")):
            data = json.loads(jf.read_text(encoding="utf-8"))
            grouped.setdefault(skill_dir.name, {})[data["mode"]] = data
    return grouped


def _fmt_score(run: dict[str, Any] | None) -> str:
    if not run:
        return "-"
    s = run["summary"]
    return f"{s['passed']}/{s['total']} ({s['pass_rate']:.1f}%)"


def render_scoreboard(root: Path | None = None) -> str:
    base = root or repo_root()
    _registry, tasks = load_all_registry_tasks(base)
    domains_count = len({t["domain"] for t in tasks if t.get("domain")})
    domain_word = "domain" if domains_count == 1 else "domains"
    domains_dir = base / "registry" / "domains"
    has_shards = domains_dir.is_dir() and any(domains_dir.glob("*.json"))
    registry_ref = (
        "[`registry/tasks.json`](../registry/tasks.json) + [`registry/domains/`](../registry/domains)"
        if has_shards
        else "[`registry/tasks.json`](../registry/tasks.json)"
    )
    grouped = _load_results(base)

    catalog = build_catalog(base) if (base / "skills").is_dir() else None
    skill_meta: dict[str, dict[str, Any]] = {}
    if catalog is not None:
        for srec in catalog.get("monorepo_skills", []):
            skill_meta[srec["id"]] = srec

    verified_count = 0
    certified_trials = 0
    certified_unique_cases = 0
    below_bar: list[str] = []
    unstructured_rows: list[str] = []
    routed_rows: list[str] = []

    for skill_id, modes in sorted(grouped.items()):
        bare = modes.get("bare")
        bare_schema = modes.get("bare_schema")
        dist = modes.get("distilled")
        ref = dist or bare
        if not ref:
            continue
        meta = skill_meta.get(skill_id, {})
        tier = meta.get("tier", TIER_UNSTRUCTURED)
        bare_parity = bool(meta.get("bare_has_schema_parity", bare_schema is not None or tier == TIER_UNSTRUCTURED))
        unique_cases = meta.get("heldout_cases")
        if unique_cases is None:
            unique_cases = len({t.get("case_id") for t in ref.get("trials", [])}) or None
        seeds_n = ref.get("seeds")
        if not seeds_n and unique_cases and ref.get("summary", {}).get("total"):
            tot = int(ref["summary"]["total"])
            if tot % unique_cases == 0:
                seeds_n = tot // unique_cases
        cases_str = f"{unique_cases}" if unique_cases is not None else "-"
        seeds_str = f"{seeds_n}" if seeds_n else "-"

        model_info = ref.get("model") or {}
        model_name = model_info.get("model", "unknown")
        short_model = model_name.split("/")[-1]
        disk_gb = model_info.get("disk_size_gb")
        footprint = f"{disk_gb:.2f} GB" if isinstance(disk_gb, (int, float)) else "-"
        domain = ref.get("domain", "-")

        if dist:
            ds = dist["summary"]
            gate = "P90 CERTIFIED (0 failures)" if ds["zero_failures"] else f"FAIL ({ds['failures']} fail)"
            if ds["zero_failures"]:
                verified_count += 1
                certified_trials += ds["total"]
                if unique_cases is not None:
                    certified_unique_cases += int(unique_cases)
            else:
                below_bar.append(f"`{skill_id}` ({ds['failures']} of {ds['total']})")
            attempts_str = f"{ds['avg_attempts']:.2f}"
            tps_str = f"{ds['median_tok_per_sec']:.1f} tok/s" if ds["median_tok_per_sec"] else "-"
            fail_str = str(ds["failures"])
        else:
            gate = "BASELINE ONLY"
            attempts_str = "-"
            tps_str = "-"
            fail_str = "-"

        if tier == TIER_ROUTED:
            if bare_schema and dist:
                delta = dist["summary"]["pass_rate"] - bare_schema["summary"]["pass_rate"]
                delta_str = f"{delta:+.1f} pp (vs bare+schema)"
            else:
                delta_str = "n/a (bare lacked tool/schema)"
            routed_rows.append(
                f"| `{skill_id}` | `{domain}` | `{short_model}` | {footprint} | "
                f"{cases_str} | {seeds_str} | {_fmt_score(bare)} | {_fmt_score(dist)} | "
                f"{delta_str} | {fail_str} | {attempts_str} | {tps_str} | **{gate}** |"
            )
        else:
            delta_str = "-"
            if bare and dist and bare_parity:
                delta = dist["summary"]["pass_rate"] - bare["summary"]["pass_rate"]
                delta_str = f"{delta:+.1f} pp"
            unstructured_rows.append(
                f"| `{skill_id}` | `{domain}` | `{short_model}` | {footprint} | "
                f"{cases_str} | {seeds_str} | {_fmt_score(bare)} | {_fmt_score(dist)} | "
                f"{delta_str} | {fail_str} | {attempts_str} | {tps_str} | **{gate}** |"
            )

    if catalog is not None:
        stats = catalog["stats"]
    else:
        total_tasks = len(tasks)
        tested = verified_count
        stats = {
            "total_tasks": total_tasks,
            "tasks_tested": tested,
            "tasks_fulfilled": verified_count,
            "tasks_planned": max(0, total_tasks - tested),
            "certified_skills": verified_count,
            "total_unique_heldout_cases": certified_unique_cases,
            "total_blind_trials": certified_trials,
            "total_blind_failures": 0,
            "domains_count": domains_count,
        }

    tiers = stats.get("tiers") if isinstance(stats.get("tiers"), dict) else None
    unique_total = int(stats.get("total_unique_heldout_cases", certified_unique_cases))

    lines = [
        "# Project 90 Scoreboard",
        "",
        "> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.",
        "",
        "> **Architecture:** 90% of repetitive work belongs on a 1.1 GB local stack: <=3B model for routing & extraction, audited deterministic code for exact execution, zero-failure CI gates before merge.",
        "",
        "## Progress Toward the 90%",
        "",
        f"- **Status:** {format_headline(stats)}",
        f"- **Cataloged repetitive tasks:** {len(tasks):,} across {domains_count} {domain_word} ({registry_ref})",
        f"- **Verified skills (Zero-Failure Release Bar):** {verified_count}",
        f"- **Unique blind held-out cases (certified skills):** {unique_total:,}",
        f"- **Multi-seed gate runs (3 seeds per skill at temp=0):** {certified_trials:,} (0 failures on held-out gates)",
        *([f"- **Committed evidence below the bar:** {', '.join(below_bar)}"] if below_bar else []),
        "- **Release bar:** `<= 3B` local model + audited deterministic scripts, blind `heldout.jsonl`, **0 failures on held-out gates** across all seeds (1 failure blocks merge).",
        "",
    ]

    if tiers:
        u = tiers.get(TIER_UNSTRUCTURED) or {}
        r = tiers.get(TIER_ROUTED) or {}
        lines.extend(
            [
                "## Benchmark Tier Split",
                "",
                "| Tier | Certified Skills | Canonical Workflows Packaged & Verified | Unique Held-Out Cases | Multi-Seed Gate Runs (3 seeds @ temp=0) | Held-Out Gate Failures |",
                "| --- | ---: | ---: | ---: | ---: | ---: |",
                f"| **Tier 1: Unstructured / Messy-Input Extraction Skills** | {int(u.get('skills', 0)):,} | {int(u.get('workflows', 0)):,} | {int(u.get('unique_heldout_cases', 0)):,} | {int(u.get('gate_runs', 0)):,} | {int(u.get('failures', 0)):,} |",
                f"| **Tier 2: Deterministic Routed Tool Suites** | {int(r.get('skills', 0)):,} | {int(r.get('workflows', 0)):,} | {int(r.get('unique_heldout_cases', 0)):,} | {int(r.get('gate_runs', 0)):,} | {int(r.get('failures', 0)):,} |",
                f"| **Total Monorepo Certified** | **{verified_count:,}** | **{int(stats.get('tasks_fulfilled', 0)):,}** | **{unique_total:,}** | **{certified_trials:,}** | **{int(stats.get('total_blind_failures', 0)):,}** |",
                "",
            ]
        )

    header = [
        "| Skill | Domain | Student Model | Size | Unique Cases | Seeds | Bare (Held-out) | Distilled (Held-out) | Delta | Gate Failures | Avg Attempts | Speed | Release Gate |",
        "| --- | --- | --- | --- | ---: | ---: | --- | --- | --- | ---: | ---: | --- | --- |",
    ]

    if unstructured_rows or routed_rows:
        lines.extend(["## Held-Out A/B Results (Bare vs. Distilled)", ""])
        if unstructured_rows:
            lines.extend(
                [
                    "### Tier 1: Unstructured / Messy-Input Extraction Skills",
                    "",
                    "Inputs are messy/unstructured text (diffs, invoices, logs, notes, policies) without a top-level route giveaway. The `<= 3B` model extracts structured fields before audited deterministic scripts (`render.py`/`check.py`) format and verify the result.",
                    "",
                    *header,
                    *unstructured_rows,
                    "",
                ]
            )
        if routed_rows:
            lines.extend(
                [
                    "### Tier 2: Deterministic Routed Tool Suites",
                    "",
                    "> **Fair-baseline disclosure:** In these multi-task routed suites, `LFM3-1.7B` dispatches structured JSON/CSV payloads to audited deterministic scripts (`render.py`/`check.py`). Because bare runs had no access to the routing schema or renderer, raw `Bare -> Distilled` percentage-point deltas are omitted (`n/a (bare lacked tool/schema)`) rather than advertised as `+100 pp`.",
                    "",
                    *header,
                    *routed_rows,
                    "",
                ]
            )
    else:
        lines.append("_No held-out benchmark results recorded yet. Run `p90 eval <skill> --mode both --split heldout --seeds 3 --save`._")

    ablation_rows: list[str] = []
    for skill_id, modes in sorted(grouped.items()):
        bs = modes.get("bare_schema")
        if not bs:
            continue
        bare = modes.get("bare")
        dist = modes.get("distilled")
        schema_gain = (
            f"{bs['summary']['pass_rate'] - bare['summary']['pass_rate']:+.1f} pp"
            if bare
            else "-"
        )
        skill_gain = (
            f"{dist['summary']['pass_rate'] - bs['summary']['pass_rate']:+.1f} pp"
            if dist
            else "-"
        )
        ablation_rows.append(
            f"| `{skill_id}` | {_fmt_score(bare)} | {_fmt_score(bs)} | {_fmt_score(dist)} | "
            f"{schema_gain} | {skill_gain} |"
        )

    if ablation_rows:
        lines.extend(
            [
                "",
                "## Constrained-Decoding Ablation (Bare vs. Bare+Schema vs. Distilled)",
                "",
                "| Skill | Bare (Held-out) | Bare+Schema (Held-out) | Distilled (Held-out) | Schema Gain | Skill+Checker Gain |",
                "| --- | --- | --- | --- | --- | --- |",
                *ablation_rows,
            ]
        )

    lines.extend(
        [
            "",
            "## Reproduce Any Row",
            "",
            "```sh",
            "PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save",
            "PYTHONPATH=src python3 -m p90 scoreboard --write",
            "```",
            "",
        ]
    )
    return "\n".join(lines)
