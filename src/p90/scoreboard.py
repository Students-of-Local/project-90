"""Generate docs/SCOREBOARD.md strictly from verified JSON files under results/."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from p90.catalog import build_catalog, format_headline, load_all_registry_tasks, sync_readme_counts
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
        return "—"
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

    verified_count = 0
    certified_trials = 0
    below_bar: list[str] = []
    rows: list[str] = []

    for skill_id, modes in sorted(grouped.items()):
        bare = modes.get("bare")
        dist = modes.get("distilled")
        ref = dist or bare
        if not ref:
            continue
        model_info = ref.get("model") or {}
        model_name = model_info.get("model", "unknown")
        short_model = model_name.split("/")[-1]
        disk_gb = model_info.get("disk_size_gb")
        footprint = f"{disk_gb:.2f} GB" if isinstance(disk_gb, (int, float)) else "—"
        domain = ref.get("domain", "—")

        delta_str = "—"
        if bare and dist:
            delta = dist["summary"]["pass_rate"] - bare["summary"]["pass_rate"]
            delta_str = f"{delta:+.1f} pp"

        if dist:
            ds = dist["summary"]
            gate = "P90 CERTIFIED (0 failures)" if ds["zero_failures"] else f"FAIL ({ds['failures']} fail)"
            if ds["zero_failures"]:
                verified_count += 1
                certified_trials += ds["total"]
            else:
                below_bar.append(f"`{skill_id}` ({ds['failures']} of {ds['total']})")
            attempts_str = f"{ds['avg_attempts']:.2f}"
            tps_str = f"{ds['median_tok_per_sec']:.1f} tok/s" if ds["median_tok_per_sec"] else "—"
            fail_str = str(ds["failures"])
        else:
            gate = "BASELINE ONLY"
            attempts_str = "—"
            tps_str = "—"
            fail_str = "—"

        rows.append(
            f"| `{skill_id}` | `{domain}` | `{short_model}` | {footprint} | "
            f"{_fmt_score(bare)} | {_fmt_score(dist)} | {delta_str} | {fail_str} | "
            f"{attempts_str} | {tps_str} | **{gate}** |"
        )

    if (base / "skills").is_dir():
        stats = build_catalog(base)["stats"]
    else:
        total_tasks = len(tasks)
        tested = verified_count
        stats = {
            "total_tasks": total_tasks,
            "tasks_tested": tested,
            "tasks_fulfilled": verified_count,
            "tasks_planned": max(0, total_tasks - tested),
            "certified_skills": verified_count,
            "domains_count": domains_count,
        }

    lines = [
        "# Project 90 Scoreboard",
        "",
        "> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.",
        "",
        "## Progress Toward the 90%",
        "",
        f"- **Status:** {format_headline(stats)}",
        f"- **Cataloged repetitive tasks:** {len(tasks):,} across {domains_count} {domain_word} ({registry_ref})",
        f"- **Verified 0-failure skills (held-out):** {verified_count}",
        f"- **Total blind distilled trials run (certified skills):** {certified_trials} (0 failures)",
        *([f"- **Committed evidence below the bar:** {', '.join(below_bar)}"] if below_bar else []),
        "- **Promotion bar:** `<= 3B` parameters, blind `heldout.jsonl`, **0 failures** across all seeds.",
        "",
        "## Held-Out A/B Results (Bare vs. Distilled)",
        "",
    ]

    if rows:
        lines.extend(
            [
                "| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Speed | Gate |",
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
                *rows,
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
            else "—"
        )
        skill_gain = (
            f"{dist['summary']['pass_rate'] - bs['summary']['pass_rate']:+.1f} pp"
            if dist
            else "—"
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
