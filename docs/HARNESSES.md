# Harnesses that load the portable P90 skill

The repository's [`skill/`](../skill/SKILL.md) directory is the portable P90 meta-skill. Each
harness reads skills from its own directory, so the same directory is linked in six places under
the same name, `P90`. One command checks all six; one command installs the missing ones.

```sh
git clone https://github.com/Students-of-Local/project-90
cd project-90

# Report only. Changes nothing. Exit 1 if any link is missing or wrong.
PYTHONPATH=src python3 scripts/install_p90_skill.py --check

# Create the six links and any missing parent directories. Never deletes anything.
PYTHONPATH=src python3 scripts/install_p90_skill.py --apply
```

`--check` is the default, so `python3 scripts/install_p90_skill.py` behaves the same as
`--check`. `--home DIR` points the checker at another home directory; the tests use it.

The installer prints one line per harness (`OK`, `MISSING`, `LINKED`, or `REFUSE`) and exits `1`
if anything is missing or refused. A path that is a real directory, a real file, or a symlink to
somewhere else is refused and left untouched. The installer never runs `rm`, never replaces a
path, and treats a link that already points at this checkout's `skill/` as `OK`, so `--apply` is
safe to repeat.

## Exact install commands for all six harnesses

Run these from the project-90 checkout, so `$PWD/skill` is the source. The installer above is the
supported path; these are the equivalent manual commands.

```sh
# Claude Code
mkdir -p ~/.claude/skills
ln -s "$PWD/skill" ~/.claude/skills/P90

# Codex
mkdir -p ~/.codex/skills
ln -s "$PWD/skill" ~/.codex/skills/P90

# Shared agents directory
mkdir -p ~/.agents/skills
ln -s "$PWD/skill" ~/.agents/skills/P90

# Pi (agent skill directory)
mkdir -p ~/.pi/agent/skills
ln -s "$PWD/skill" ~/.pi/agent/skills/P90

# OMP (agent skill directory)
mkdir -p ~/.omp/agent/skills
ln -s "$PWD/skill" ~/.omp/agent/skills/P90

# OpenCode
mkdir -p ~/.config/opencode/skills
ln -s "$PWD/skill" ~/.config/opencode/skills/P90
```

`ln -s` fails when the destination already exists. That is deliberate here: use the installer,
which reports the conflict instead of overwriting it.

## Where each harness looks

| Harness | Skills directory | Link | Load behavior |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/skills` | `~/.claude/skills/P90` | Reads its own personal skills directory. |
| Codex | `~/.codex/skills` | `~/.codex/skills/P90` | Reads its own skills directory. |
| Shared agents | `~/.agents/skills` | `~/.agents/skills/P90` | Common directory used by agents that support it. |
| Pi | `~/.pi/agent/skills` | `~/.pi/agent/skills/P90` | Uses its agent skill directory, not `~/.pi/skills`. |
| OMP | `~/.omp/agent/skills` | `~/.omp/agent/skills/P90` | Uses its agent skill directory, not `~/.omp/skills`. |
| OpenCode | `~/.config/opencode/skills` | `~/.config/opencode/skills/P90` | Reads its own skills directory and, in this setup, also `~/.agents/skills` from `skills.paths` in `~/.config/opencode/opencode.json`. |

Pi and OMP use their agent skill directories (`~/.pi/agent/skills` and `~/.omp/agent/skills`).
Claude Code and Codex use their own directories (`~/.claude/skills` and `~/.codex/skills`).
OpenCode's config adds `~/.agents/skills`, so the shared link also reaches OpenCode; the explicit
OpenCode link keeps it working when that config entry is absent.

## T3 Code

T3 Code has no separate skill directory. It starts Claude Code, Codex, or OpenCode as the agent
harness, and that harness loads skills from its own directory above. Linking the three harnesses
covers every T3 Code session:

```sh
ln -s "$PWD/skill" ~/.claude/skills/P90
ln -s "$PWD/skill" ~/.codex/skills/P90
ln -s "$PWD/skill" ~/.config/opencode/skills/P90
```

The P90 reminder also lives in the workspace [`AGENTS.md`](../AGENTS.md), which the harnesses read
when they enter the checkout: search P90 before distilling a new skill. T3 Code's
`showSkillsInSlashMenu` setting in `the host client-settings.json file` controls whether the
loaded skills appear in its slash menu; the skill still loads when that setting is off.

## Running P90 from OMP, OpenCode, and Pi

Once the portable `P90` skill is linked into `~/.omp/agent/skills/P90`, `~/.config/opencode/skills/P90`,
and `~/.pi/agent/skills/P90`, agents in **OMP**, **OpenCode**, and **Pi** can execute any certified
skill either through the CLI or over the zero-dependency stdio MCP server (`p90 mcp`):

```sh
# CLI invocation (works identically from OMP, OpenCode, Pi, or any terminal)
PYTHONPATH=src python3 -m p90 run presentation-deck-studio \
  "Create a 3-slide update for Riverbend Solar Q4 output: 41.2 MWh, 99.6% uptime, $18,400 saved." \
  --grill --json --backend openai --base-url http://127.0.0.1:8090 \
  --model LFM3-1.7B-Q4_K_M --out ./out-deck

# Stdio MCP server (exposes p90_search, p90_run, p90_desk_list/claim/lease/release)
PYTHONPATH=src python3 -m p90 mcp
```

### Structured failure respondability contract

Both `p90 run --json` and `p90_run` (MCP) return the same JSON envelope (`ok`, `status`, `exit_code`,
`user_message`, `written_files`, `questions`, `refusal_reason`, `fix_reasons`, `next_steps`) and
never write broken `.pptx`/`.xlsx`/`.docx`/`.svg`/`.html` files on failure:

| Exit | `status` | What OMP / OpenCode / Pi must tell the user |
| --- | --- | --- |
| `0` | `ok` | Share the verified file paths in `written_files`. |
| `1` | `verification_failed`, `skill_not_found`, `invalid_input` | Report `fix_reasons` and `user_message` honestly; fix invalid paths/arguments, ask for missing inputs, or handle directly in the host harness. |
| `2` | `security_blocked` | Refuse execution and report Stage 1 `security_findings`. |
| `3` | `needs_clarification` | Ask the user the exact `questions` from `brief-clarifier-griller` so zero filler is invented. |
| `4` | `refused` | Report `refusal_reason` and what cleaner source input is required. |
| `5` | `backend_unavailable` | Report that the local `<= 3B` server is down and show `next_steps` to start it or fall back. |

## Verification

Run the checker after install. Every harness must print `OK`; the command exits `0` only when all
six links point at this checkout's `skill/`.

```sh
PYTHONPATH=src python3 scripts/install_p90_skill.py --check
```

| Harness | Target checked | Passing line |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/P90` | `OK      claude-code  .../skills/P90 -> .../project-90/skill` |
| Codex | `~/.codex/skills/P90` | `OK      codex        .../skills/P90 -> .../project-90/skill` |
| Shared agents | `~/.agents/skills/P90` | `OK      shared-agents .../skills/P90 -> .../project-90/skill` |
| Pi | `~/.pi/agent/skills/P90` | `OK      pi           .../skills/P90 -> .../project-90/skill` |
| OMP | `~/.omp/agent/skills/P90` | `OK      omp          .../skills/P90 -> .../project-90/skill` |
| OpenCode | `~/.config/opencode/skills/P90` | `OK      opencode     .../skills/P90 -> .../project-90/skill` |

The installer's own tests use a temporary home, never the real one:

```sh
PYTHONPATH=src python3 -m unittest tests.test_install_p90_skill -v
```

| Check | Expected |
| --- | --- |
| Fresh temporary home, `--check` | exit `1`, six `MISSING` lines, no files or directories created |
| `--apply` on a fresh temporary home | exit `0`, six `LINKED` lines, all six paths are symlinks to `<repo>/skill` |
| Second `--apply` | exit `0`, six `OK` lines, link inode and mtime unchanged |
| `--check` after `--apply` | exit `0`, six `OK` lines |
| Real directory at `~/.claude/skills/P90` | exit `1`, `REFUSE` for Claude Code, directory and marker file untouched |
| Symlink to another directory at `~/.codex/skills/P90` | exit `1`, `REFUSE` for Codex, link and its target untouched |
