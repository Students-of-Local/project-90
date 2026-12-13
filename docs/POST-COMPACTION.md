# P90 after context compaction

Compaction deletes the middle of a conversation. An agent that was using P90 can wake up
with the task, no memory of the search it already did, and a habit of writing the answer
by hand.

P90 gives every harness two things to fix that:

1. **A resume card** at `skill/scripts/resume.py` (stdlib only, read-only). It prints the
   repo root, registry task count, certified skill count, the top 5 registry hits for a
   query, the rule, and the exact next command. It finds the checkout from its own path,
   so it works from any working directory.
2. **A one-line rule** in `AGENTS.md` (or the harness hook) that tells the agent to run the
   card before writing a repetitive answer.

The rule is deliberately short. The card carries the details, so the instruction can
survive compaction and small context budgets.

```sh
python3 skill/scripts/resume.py "conventional commit message from a git diff"
```

```json
{"tool":"p90-resume","rule":"Run `p90 search` before writing a repetitive answer; never re-derive a certified skill from memory.","repo_root":"/Users/baney/Projects/project-90","repo_found":true,"query":"conventional commit message from a git diff","registry_tasks":10988,"certified_skills":18,"hits":[{"id":"conventional-commit","title":"Conventional Commit message from git diff","domain":"dev-git","score":192.0,"certified":true,"skill":"skills/conventional-commit/SKILL.md"}],"next_command":"cd \"/Users/baney/Projects/project-90\" && cat skills/conventional-commit/SKILL.md","search_command":"PYTHONPATH=src python3 -m p90 search \"conventional commit message from a git diff\""}
```

`--json` is the default machine card; `--text` prints a short human card; `--pretty` indents
the JSON; `--root` points at a checkout that is not on the usual paths. Exit code is 0 even
when no checkout is found, so a hook can never fail a session over it. In that case
`repo_found` is `false` and `next_command` is `p90 search --remote "<query>"`.

The card finds the checkout by resolving its own path first. Installed as a symlink
(`~/.claude/skills/P90 -> <checkout>/skill`), Python resolves the link to the real checkout,
so the card still reports the right repo root. Skill installation for all six harness
directories is covered by [`HARNESSES.md`](HARNESSES.md) and
`PYTHONPATH=src python3 scripts/install_p90_skill.py --apply`.

## What is reliable where

Hooks differ by harness. Only Claude Code currently injects hook output into the model
context; everywhere else the durable mechanism is an instruction file that the harness
reads on every session, plus skill auto-discovery.

| Harness | Most reliable mechanism | Second line of defense |
| --- | --- | --- |
| Claude Code | `SessionStart` hook prints the card, and its stdout is added to context | `AGENTS.md` / `CLAUDE.md` rule; `PreCompact` reminder |
| OpenCode | `session.hook("context")` in a plugin appends the rule to every model call | `AGENTS.md` rule (always available, no plugin) |
| Codex | `AGENTS.md` hierarchy, including `~/.codex/AGENTS.md` | Skill discovered from `~/.codex/skills/P90/` |
| Pi | `AGENTS.md` rule | Skill auto-discovery from `~/.pi/agent/skills/P90` |
| OMP | `AGENTS.md` rule | Skill auto-discovery from `~/.omp/agent/skills/P90` |
| T3 Code | Workspace `AGENTS.md` rule in the repo T3 opens | The skill must be installed in the harness T3 launches |

## Claude Code

Claude Code reads `AGENTS.md` and `CLAUDE.md`, and supports command hooks in
`~/.claude/settings.json`. `SessionStart` output is added to the session context, which is
exactly what a post-compaction agent needs. `SessionStart` fires on `startup`, `resume`,
`clear`, and `compact`, so the compacted session gets the card again.

Draft settings: `deploy/hooks/claude-code/settings.json`.

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume|clear|compact",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.claude/skills/P90/scripts/resume.py\" --text 2>/dev/null || true"
          }
        ]
      }
    ],
    "PreCompact": [
      {
        "matcher": "manual|auto",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.claude/skills/P90/scripts/resume.py\" --text 2>/dev/null || true"
          }
        ]
      }
    ]
  }
}
```

Install by merging, never replacing: back up `~/.claude/settings.json`, add the hook arrays
under the existing `hooks` key, keep every other setting. Then make sure the linked skill
exists at the path in the command:

```sh
PYTHONPATH=src python3 scripts/install_p90_skill.py --apply   # creates ~/.claude/skills/P90
```

Limits, stated plainly: `PreCompact` runs before the summary is written, and its stdout is
not reliably injected into the post-compaction context. Treat it as a last-mile reminder.
The `SessionStart` hook with the `compact` matcher is the guarantee. If hooks are disabled
or settings cannot be merged, the `CLAUDE.md` rule below is the fallback.

## OpenCode

OpenCode reads `AGENTS.md` (global `~/.config/opencode/AGENTS.md` and project) and loads
local plugins from a directory listed in `opencode.json(c)`. A plugin can register a
session hook that appends text to the system prompt of every model call, including the
first call after compaction. Skills themselves live at `~/.config/opencode/skills/P90`
(created by `scripts/install_p90_skill.py --apply`).

Draft plugin: `deploy/hooks/opencode-p90/index.ts`.

```ts
import { Plugin } from "@opencode/plugin"

const RULE =
  'P90: before writing a repetitive answer, run `python3 skill/scripts/resume.py "<task>"` ' +
  "and follow the matched certified skill. Never re-derive a certified skill from memory."

export default Plugin.define({
  id: "p90.resume",
  async setup(ctx) {
    await ctx.session.hook("context", (event) => {
      event.system.push({ type: "text", text: RULE })
    })
  },
})
```

Config entry (relative paths resolve from the config file, so use an absolute path for a
checkout outside the config directory):

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": ["/Users/baney/Projects/project-90/deploy/hooks/opencode-p90"]
}
```

Do not install it as part of this change. If plugins are unavailable or the checkout path
differs per machine, use the `AGENTS.md` rule instead. The hook name and shape are
experimental in OpenCode 2.x, so the rule is the durable part. A `compaction` hook exists
(`ctx.session.hook("compaction", ...)`) but it edits the transcript being summarized; the
`context` hook is the one that runs on the request after compaction.

## Codex

Codex reads the `AGENTS.md` hierarchy: the repo root, subdirectories, and the global
`~/.codex/AGENTS.md`. It also discovers skills from `~/.codex/skills/<id>/SKILL.md`.
`scripts/install_p90_skill.py --apply` links `skill/` at `~/.codex/skills/P90`, so
`SKILL.md` and `scripts/resume.py` stay together (no copy, one checkout to update).

Add the rule block from `deploy/hooks/AGENTS-p90-section.md` to the repo `AGENTS.md` (or
the global one for every repo). The rule names the card's path, so it still works if skill
auto-discovery is off in that Codex version. No hook is needed.

## Pi and OMP

Both harnesses auto-discover skills from a skills directory and read `AGENTS.md`.
Pi uses `~/.pi/agent/skills/` and OMP uses `~/.omp/agent/skills/`; both are covered by
`scripts/install_p90_skill.py --apply`, which links `skill/` at `.../skills/P90`.

Then add the rule block to `~/.omp/agent/AGENTS.md` and to the Pi profile `AGENTS.md`, or
to the project `AGENTS.md` when the work is scoped to project-90. Skill discovery is the
convenience; the `AGENTS.md` rule is what survives a compaction that drops the skill
listing.

## T3 Code

T3 Code is a workspace runner: it opens a directory and launches one of the harnesses
above (Claude Code, Codex, OpenCode, Pi, OMP). It has no separate memory of P90, so the
rule must live where T3's harness looks first.

- Put the rule block in the repo's `AGENTS.md` at the workspace root T3 opens. Every
  harness T3 launches reads that file.
- Install the `p90` skill into that harness's skills directory as shown above. T3 does not
  copy skills; the harness resolves them.
- If the workspace is not the project-90 checkout, the rule falls back to
  `p90 search --remote "<task>"`, which works without a local checkout.

## One rule block for every harness

`deploy/hooks/AGENTS-p90-section.md` holds the copy-paste block. It is intentionally four
lines: locate, run the card, follow the certified skill, never re-derive from memory.

## Check it after installing

```sh
cd /Users/baney/Projects/project-90
python3 skill/scripts/resume.py "invoice text to JSON"   # valid JSON, exit 0
python3 skill/scripts/resume.py --text "invoice text to JSON"
python3 -m unittest tests.test_resume_card
PYTHONPATH=src python3 -m p90 scan --strict skill/
```

Nothing in this document was installed into `~/.claude`, `~/.config`, or any harness
directory. Every hook is a draft under `deploy/hooks/` for a human to review and merge.
