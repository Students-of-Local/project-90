---
name: n93-sw-dev-01
description: Route git bisect, CODEOWNERS, stacked PR, subtree, LFS, hooks, sparse-checkout, changesets, patch, merge-queue, GPG, ruleset, SHA256, SPDX, stale-branch, changelog & diff memos to 1 of 20 deterministic workflows.
---

# N93 Sw Dev 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Git commit DAG + good/bad/skip refs to optimal bisect step commit | `sw-git-bisect-dag-midpoint` |
| CODEOWNERS rules + file inventory to shadowed & unowned-path audit | `sw-git-codeowners-shadow-audit` |
| Stacked PR branch graph + base refs to topological rebase sequence | `sw-git-stacked-pr-rebase-order` |
| Monorepo prefix paths + commit log to git subtree split manifest | `sw-git-subtree-split-plan` |
| .gitattributes LFS globs + git ls-files to un-LFS binary drift JSON | `sw-git-lfs-drift-audit` |
| Repo linters & staged file globs to valid lefthook.yml hook config | `sw-git-hooks-lefthook-gen` |
| Commit-message regex policy to passing & failing hook test fixtures | `sw-git-commit-msg-hook-test` |
| Target monorepo service + dep closure to sparse-checkout cone paths | `sw-git-sparse-checkout-cone` |
| Pending .changeset/*.md files + package graph to SemVer bump matrix | `sw-git-changesets-semver-rollup` |
| mbox / git format-patch series to header, diffstat & line-count audit | `sw-git-format-patch-verify` |
| Queued PR modified-file sets to parallel-safe batch partition plan | `sw-git-merge-queue-conflict-check` |
| git log --show-signature output to unsigned & untrusted commit report | `sw-git-gpg-sig-audit` |
| Workflow YAML job names vs branch-protection JSON to stale-check diff | `sw-git-github-ruleset-drift` |
| Release binary archive inventory + digests to signed SHA256SUMS pack | `sw-git-release-sha256-manifest` |
| Repo source file list + header snippets to missing SPDX-License report | `sw-git-spdx-header-audit` |
| git for-each-ref branch dump + merged PRs to safe branch-prune plan | `sw-git-stale-branch-cleanup` |
| CHANGELOG.md text to Keep-a-Changelog date, heading & SemVer lint | `sw-git-changelog-order-lint` |
| Recent commit log + allowed scopes list to non-conforming scope report | `sw-git-conv-scope-lint` |
| Fork vs upstream git rev-list ahead/behind log to safe sync runbook | `sw-git-fork-sync-plan` |
| Unified git diff text to trailing-whitespace & conflict-marker audit | `sw-git-diff-check-gate` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
