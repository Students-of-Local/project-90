---
name: n90-sw-dev-02
description: Route git release, config & repo-audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Sw Dev 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Latest git tag vs package manifests to release-version mismatch audit | `sw-git-tag-version-parity` |
| Release range git shortlog + prior tag authors to new-contributor list | `sw-git-shortlog-thanks-gen` |
| git status --porcelain=v2 output to typed workspace state summary | `sw-git-status-porcelain-summary` |
| git log --follow --name-status output to file rename history graph | `sw-git-rename-lineage-map` |
| Feature branch commit messages + PR number to clean squash commit msg | `sw-git-squash-message-synth` |
| .git/config + .gitmodules remote URLs to SSH/HTTPS & host policy audit | `sw-git-remote-url-policy-audit` |
| .githooks/ file modes & headers to executable-bit & POSIX shebang check | `sw-git-hook-perm-shebang-audit` |
| Mainline patch hunks vs release-branch file context to cherry-pick risk | `sw-git-hotfix-conflict-preflight` |
| git bundle list-heads + base repo refs to offline bundle import audit | `sw-git-bundle-prereq-verify` |
| .editorconfig + .gitattributes to conflicting EOL/charset rule report | `sw-git-crlf-editorconfig-sync` |
| git log author & committer timestamps to clock-skew & ordering report | `sw-git-commit-clock-anomaly` |
| Workspace package manifests to cross-package dependency cycle report | `sw-git-monorepo-cycle-check` |
| .gitmodules vs .git/config submodule blocks to URL & branch drift JSON | `sw-git-submodule-url-sync` |
| Android/AOSP repo default.xml + ls-remote SHAs to pinned manifest XML | `sw-git-repo-manifest-xml-lock` |
| .gitlab-ci.yml rules:changes globs vs repo paths to dead-trigger audit | `sw-git-gitlab-rules-changes-audit` |
| Target GitHub labels YAML vs live repo labels JSON to sync diff plan | `sw-git-github-label-sync-plan` |
| git for-each-ref refs/tags dump to lightweight vs signed annotated audit | `sw-git-annotated-tag-audit` |
| SECURITY.md + active release branches to supported-version matrix lint | `sw-git-security-md-audit` |
| CITATION.cff + package manifest to synchronized codemeta.json | `sw-git-codemeta-cff-sync` |
| CI checkout fetch-depth + git describe/blame needs to depth fix JSON | `sw-git-shallow-graft-check` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit `- key: value` bullet lines (key before `:`, value strictly after `: `).
3. Include a key ONLY if its `- key:` bullet actually appears in the input. OMIT every absent key completely (never emit `""`, `null`, or `0`). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers; `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated values like `"a|b|c"`) -> copy characters strictly INSIDE the quotes as one JSON string verbatim (preserve every `|` verbatim, zero `[` or `]`, no nested quotes).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
