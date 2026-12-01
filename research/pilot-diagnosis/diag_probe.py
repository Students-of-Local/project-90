"""Step 2: replay generator B's code path for a family into a NON-BLIND probe file.

Usage: python3 diag_probe.py FAMILY REF MODEL [--per-task N]

Mirrors Author.generator (shared dict) + Author.other_family_script (prompt, route kind, avoid) +
Author.generator_b (sandboxed run, data_gate, overlap_gate) from src/p90/factory/author.py at 0b16745, with:
- family_id "diag-<FAMILY>" and stage "diagnosis_probe" on the router, so the router's per-stage reply cache
  can never return the family's real held-out generator reply, and spend is separable in the ledger;
- a fresh random seed (never heldout_seed(), which reads the held-out folder);
- every output under ~/.local/state/p90/factory/probe/<FAMILY>/, never the held-out folder;
- no record_outcome, so routing state for the real family is untouched.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import secrets
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from string import Template

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
if os.environ.get("P90_SITE_PACKAGES"):  # the factory venv's provider SDKs, when run with a bare python3
    sys.path.append(os.environ["P90_SITE_PACKAGES"])

from p90.factory.author import GEN_MAX_TOKENS, GEN_TIMEOUT, REPLY_FORMAT, fill, parse_reply  # noqa: E402
from p90.factory.family import load_family  # noqa: E402
from p90.factory.generate import GateFailed, data_gate, overlap_gate, parse_rows  # noqa: E402
from p90.factory.router import Router, model_family  # noqa: E402
from p90.factory.sandbox import sandbox_run  # noqa: E402

PROBE_ROOT = Path.home() / ".local/state/p90/factory/probe"


def export(family: str, ref: str, dest: Path) -> None:
    wt = REPO  # this clone; fetch origin/factory/family-<id> first
    data = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(wt), "archive", "--format=tar", ref,
                           f"skills/{family}", f"factory/families/{family}.json"],
                          capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        if any("heldout" in n for n in tar.getnames()):
            raise SystemExit("refusing: archive holds a held-out path")
        tar.extractall(dest, filter="data")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("family")
    ap.add_argument("ref")
    ap.add_argument("model")
    ap.add_argument("--per-task", type=int, default=5)
    ap.add_argument("--attempt", type=int, default=1)
    ap.add_argument("--prompt-ref", default="", help="commit whose manifest/checker/cases build the prompt and gates")
    ap.add_argument("--tag", default="")
    ap.add_argument("--avoid", default="anthropic,gpt-oss-120b", help="families, or model ids whose family to avoid")
    a = ap.parse_args()
    out_dir = PROBE_ROOT / a.family
    out_dir.mkdir(parents=True, exist_ok=True)
    assert "heldout" not in str(out_dir)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        export(a.family, a.prompt_ref or a.ref, root)
        skill = root / "skills" / a.family
        family = load_family(root, a.family)
        manifest = json.loads((skill / "manifest.json").read_text(encoding="utf-8"))
        check, schema = skill / "scripts" / "check.py", manifest.get("output_schema")
        shared = {
            "family_json": json.dumps(family, indent=2, ensure_ascii=False), "per_task": str(a.per_task),
            "check_py": check.read_text(encoding="utf-8").strip(),
        }
        script_name = "gen_heldout.py"
        prompt = fill("generator_b.md", output_schema=json.dumps(schema, indent=2, ensure_ascii=False),
                      reply_format=Template(REPLY_FORMAT).substitute(allowed=script_name), **shared)
        # Same avoid set generator_b builds: the spec author's family and the validation writer's family.
        avoid = frozenset(x if x in ("anthropic", "google", "openai", "meta", "zai") else model_family(x) for x in a.avoid.split(","))
        kind = "heldout_gen_not_anthropic"
        result = Router().route(kind, prompt, GEN_MAX_TOKENS, prefer=a.model,
                                family_id=f"diag-{a.family}", stage=f"diagnosis_probe-{a.tag}" if a.tag else ("diagnosis_probe" if a.attempt == 1 else f"diagnosis_probe-{a.attempt}"), avoid=avoid)
        print(f"routed {kind} -> lane {result.lane} model {result.model} cost ${result.cost_usd}", flush=True)
        if result.model != a.model:  # paid for, but not generator B's model: never used as evidence
            raise SystemExit(f"wanted {a.model}, got {result.model}; reply discarded")
        files = parse_reply(result.text)
        if set(files) != {script_name}:
            raise SystemExit(f"reply paths not allowed: {sorted(files)}")
        tag = f"-{a.tag}" if a.tag else ("" if a.attempt == 1 else f"-{a.attempt}")
        script = out_dir / f"gen_probe{tag}.py"
        script.write_text(files[script_name], encoding="utf-8")
        seed = secrets.token_hex(8)
        done = sandbox_run(["python3", "-I", "gen_heldout.py", "--seed", seed, "--per-task", str(a.per_task)],
                           {"gen_heldout.py": script}, GEN_TIMEOUT)
        if done.returncode != 0:
            print(f"generator exit {done.returncode}: {done.stderr.decode()[:500]}", flush=True)
            return 1
        rows = parse_rows(done.stdout)
        (out_dir / f"probe{tag}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                             encoding="utf-8")
        committed = [row for name in ("dev.jsonl", "validation.jsonl") if (skill / "evals" / name).is_file()
                     for row in parse_rows((skill / "evals" / name).read_bytes())]
        gate = "passed"
        try:
            data_gate(rows, family, a.per_task, check, schema, sandbox_run)
            overlap_gate(rows, committed)
        except GateFailed as error:
            gate = f"FAILED: {error}"
        meta = {"attempt": a.attempt, "family": a.family, "ref": a.ref, "prompt_ref": a.prompt_ref or a.ref, "model": result.model, "lane": result.lane, "seed": seed, "avoid": sorted(avoid),
                "per_task": a.per_task, "rows": len(rows), "gate": gate, "cost_usd": str(result.cost_usd)}
        (out_dir / f"probe{tag}_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(meta), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
