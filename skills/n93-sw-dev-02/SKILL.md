---
name: n93-sw-dev-02
description: Route Git issue keys, TODO/CLA/rerere/blame, git notes, merge drivers, aliases, fsck, rulesets, filter-repo, changelog, cherry-pick, submodules, diff-stat, freeze, and LFS memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 SW Dev 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Branch names + commit logs to Jira/Linear/GitHub issue traceability CSV | `sw-git-issue-key-linker` |
| Repo grep hits for TODO/FIXME/HACK to owner, ticket & blame-age CSV | `sw-git-todo-ticket-inventory` |
| PR commits + signed CLA roster CSV to unsigned-contributor block report | `sw-git-cla-dco-roster-check` |
| .git/rr-cache metadata + active branches to stale rerere prune list | `sw-git-rerere-cache-audit` |
| Per-file git blame author line counts to subsystem bus-factor JSON | `sw-git-blame-bus-factor` |
| CI deploy/benchmark metadata JSON + commit SHAs to git notes commands | `sw-git-commit-notes-sync` |
| Lockfile & generated file list to .gitattributes custom merge drivers | `sw-git-merge-driver-config` |
| Developer .gitconfig aliases to shadowed-builtin & force-push lint | `sw-git-config-alias-safety` |
| git fsck --unreachable output to dangling blob/commit/tree triage | `sw-git-fsck-dangling-triage` |
| GitHub repository ruleset JSON to bypass-actor & force-push risk card | `sw-git-ruleset-bypass-audit` |
| Purge target paths + repo object dump to git-filter-repo dry-run plan | `sw-git-filter-repo-dryrun` |
| git fast-import stream text to mark-order & byte-count syntax check | `sw-git-fast-import-lint` |
| Tag timestamps + commit counts to release cadence & lead-time CSV | `sw-git-release-cadence-stats` |
| Commit range messages & footers to Breaking Changes migration section | `sw-git-changelog-breaking-extract` |
| git cherry -v output + backport ticket list to missing-fix manifest | `sw-git-cherrypick-already-applied` |
| Nested .gitmodules tree across sub-repos to acyclic graph & URL audit | `sw-git-submodule-recurse-depth` |
| git diff --stat summary output to normalized per-file churn CSV | `sw-git-diff-stat-csv-export` |
| Commit logs with Co-authored-by trailers to pairing credit rollup JSON | `sw-git-commit-coauthor-stats` |
| Freeze-window commits + approved exception IDs to unauthorized-merge alert | `sw-git-release-freeze-audit` |
| History blob extensions + size stats to git lfs migrate dry-run table | `sw-git-lfs-migrate-preview` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
