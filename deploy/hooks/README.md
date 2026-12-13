# P90 resume hooks (drafts)

These files are drafts for a human to review and merge. This repo does not install them.
Nothing here was written to `~/.claude`, `~/.config`, or any harness directory.

Read `docs/POST-COMPACTION.md` for the reasoning and the reliability of each mechanism.

| File | Harness | What it does |
| --- | --- | --- |
| `claude-code/settings.json` | Claude Code | `SessionStart` (startup/resume/clear/compact) and `PreCompact` run the resume card; `SessionStart` stdout is added to context |
| `opencode-p90/index.ts` | OpenCode 2.x | Appends the one-line P90 rule to every model request via `ctx.session.hook("context")` |
| `AGENTS-p90-section.md` | Codex, Pi, OMP, T3 Code, Claude Code fallback | Copy-paste rule block for an `AGENTS.md` / `CLAUDE.md` |

## Install rules

- **Merge, do not replace.** Back up the target file first, then add the `hooks` entries
  next to existing ones. A settings file that drops the user's other hooks is a bug.
- **Link the skill at the path the hook names.** The Claude Code draft expects
  `~/.claude/skills/P90/scripts/resume.py`. Run
  `PYTHONPATH=src python3 scripts/install_p90_skill.py --apply` (see `docs/HARNESSES.md`)
  before enabling the hook.
- **Keep the `|| true`.** The card exits 0 by design; the guard only protects a session if
  Python itself is missing or the skill was not copied.
- **Absolute paths for OpenCode plugins.** Relative plugin paths resolve from the config
  file, not the repo, so use `/Users/baney/Projects/project-90/deploy/hooks/opencode-p90`
  unless the config lives in the checkout.
- **Reverse it by removing the entry.** No state is written by the card, so there is
  nothing else to clean up.

## Verify by hand

```sh
python3 skill/scripts/resume.py "invoice text to JSON"
python3 skill/scripts/resume.py --text "invoice text to JSON"
```

Both must exit 0. The first must be valid JSON with `repo_root`, `registry_tasks`,
`certified_skills`, `hits`, `rule`, and `next_command`.
