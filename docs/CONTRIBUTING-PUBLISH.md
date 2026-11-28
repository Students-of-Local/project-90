# Publishing and Merge Gate Policy

This document describes how pull requests into `Students-of-Local/project-90` are classified, gated, merged, and published to GitHub Pages (`dbaney.com/p90` and `site/status.json`).

**Enforcement status:** None of the branch protection, ruleset, or auto-merge behavior described below is enforced until Donovan (`baney75`) enables `Allow auto-merge` and applies the `main` branch ruleset and Actions settings in GitHub repository settings. Today `main` has no branch protection or ruleset and `allow_auto_merge` is `false`.

---

## Trust Split: Trusted vs. Gated PRs

Every PR is classified by `src/p90/publish_gate.py` (invoked from `.github/workflows/publish-gate.yml` on the trusted base branch `main`). There is no commit-signing requirement and no signing-key allowlist file.

### When a PR is TRUSTED

A PR is classified as `trusted` only if **all three** conditions hold:

1. **Author login:** `pull_request.user.login` equals `baney75` (exact case-insensitive match). This intentionally includes Donovan's coding agents acting through the `baney75` GitHub account (via t3code / `gh`).
2. **Same-repo branch (not a fork):** `pull_request.head.repo.full_name` equals `Students-of-Local/project-90` (case-insensitive exact match) **and** `pull_request.head.repo.fork` is strictly `false`.
3. **Code-pushing sender:** For events that push or publish code (`opened`, `reopened`, `synchronize`, `ready_for_review`), `event.sender.login` equals `baney75` (exact case-insensitive match). If a collaborator (for example, `gildrb`) pushes a commit onto a branch opened by `baney75`, the PR immediately loses trust and auto-merge is disabled.

Why commit author/committer names, emails, and GPG signatures are not used:
- Git commit author and committer names/emails are unverified free text that any contributor can set to anything, including `baney75`.
- Signed commits are fine if contributors use them, but they are irrelevant to the trust rule. Trust comes strictly from GitHub-authenticated PR author, repository identity, and event sender.

### When a PR is GATED

Everything else fails closed to `gated`, including:
- PRs authored by other collaborators (`gildrb`), external contributors, or bots (such as `dependabot[bot]`).
- Any fork PR, even if its commits claim `baney75` as author/committer or its author login looks similar (`baney75x`, `Baney-75`).
- Any previously trusted `baney75` PR onto which a non-`baney75` sender pushes a new commit.
- Any event with missing, unknown, or malformed fields (fail safe: defaults to `gated`).

---

## What Happens on Trusted PRs

1. `.github/workflows/ci.yml` runs on `pull_request`:
   - **Stage 1:** `Stage 1: Deep Security & Virus Scan (Zero Execution)` (`p90 scan --strict` + ClamAV).
   - **Stage 2:** `Stage 2: Unit Tests, P90 Certification & Catalog Integrity` (unit tests, `p90 verify`, `p90 certify`, scoreboard diff check, `p90 build-site`, Playwright browser test).
2. `.github/workflows/publish-gate.yml` runs on `pull_request_target` using only the base branch (`main`):
   - `needs-donovan-approval` passes automatically.
   - `enable-auto-merge` enables squash auto-merge (`gh pr merge --auto --squash`) once the PR is open and not a draft.
3. GitHub holds the merge until **all three** required checks are green:
   - `Stage 1: Deep Security & Virus Scan (Zero Execution)`
   - `Stage 2: Unit Tests, P90 Certification & Catalog Integrity`
   - `needs-donovan-approval`
   If Stage 1 or Stage 2 fails, the PR does **not** merge even though it is trusted.
4. Once all required checks are green, GitHub completes the squash merge to `main`, and `.github/workflows/pages.yml` rebuilds and deploys the site and `site/status.json`.

---

## What Happens on Gated PRs

1. `.github/workflows/ci.yml` runs on `pull_request` (for fork PRs from outside collaborators, GitHub requires maintainer approval to run workflows once configured, and fork PRs receive a read-only token and no secrets).
2. `.github/workflows/publish-gate.yml` classifies the PR as `gated`:
   - Auto-merge is **never** enabled on a gated PR.
   - If auto-merge was previously enabled (for example, when a collaborator pushes to a `baney75` PR), `disable-auto-merge` turns it off.
   - `needs-donovan-approval` fails (red) until Donovan (`baney75`) approves the PR's **current** head commit.
3. **How approval works:**
   - Only reviews from exact login `baney75` count. Approvals from anyone else (including other admins or collaborators) do not satisfy `needs-donovan-approval`.
   - `baney75`'s **latest decisive review** (`APPROVED`, `CHANGES_REQUESTED`, or `DISMISSED`; plain comments are ignored) must be `APPROVED`, **and** its `commit_id` must match the PR's current `head.sha`.
   - **Stale approvals do not count:** pushing any new commit changes `head.sha` and turns `needs-donovan-approval` back to failing until `baney75` approves the new head commit.
   - **Revocation:** a later `CHANGES_REQUESTED` or `DISMISSED` review from `baney75` immediately turns `needs-donovan-approval` back to failing.
4. Once Stage 1, Stage 2, and `needs-donovan-approval` are all green, a maintainer merges the PR **manually**. Gated PRs never auto-merge.

---

## Fork PR Isolation and Workflow Security

- `ci.yml` triggers on `pull_request` with explicit `permissions: contents: read`. Fork PRs never receive repository secrets and never get a write token.
- `publish-gate.yml` triggers on `pull_request_target` and `pull_request_review` so it can read reviews and manage auto-merge for same-repo PRs, while maintaining strict isolation:
  - It checks out only the default base branch (`main`) and never checks out, builds, or executes PR branch or fork code.
  - It never interpolates `${{ github.event.* }}` text fields into shell commands; the decision CLI reads `$GITHUB_EVENT_PATH` directly.
  - If the `classify` job fails or errors, `needs-donovan-approval` runs under `if: always()` and exits non-zero (fails closed) so GitHub never treats a skipped required check as passing.

---

## The `GITHUB_TOKEN` Auto-Merge and Pages Caveat

GitHub Actions intentionally prevents actions performed with the default `GITHUB_TOKEN` from triggering new workflow runs (to prevent recursive workflow loops). When auto-merge is enabled using `GITHUB_TOKEN`, the subsequent deferred merge commit to `main` does **not** trigger `.github/workflows/pages.yml`'s `on: push` event.

We handle this in two layers without weakening fork isolation:

1. **Primary (immediate, zero-lag) path:** Configure an optional repository secret `P90_AUTOMERGE_TOKEN` (a fine-grained PAT or GitHub App installation token scoped strictly to `Students-of-Local/project-90` with `Contents: Read and write` and `Pull requests: Read and write`). `enable-auto-merge` prefers `secrets.P90_AUTOMERGE_TOKEN` and falls back to `github.token` if unset. When `P90_AUTOMERGE_TOKEN` is set, the auto-merge triggers `pages.yml`'s `on: push` immediately.
2. **Fallback path when `P90_AUTOMERGE_TOKEN` is not set:** `.github/workflows/pages.yml` also listens to `workflow_run` (`completed`) for `CI` and `Publish Gate`. On a `workflow_run` trigger, it checks whether `main`'s current `HEAD` commit already has a queued, in-progress, or successful `Deploy P90 Site` run (avoiding duplicate deploys when `P90_AUTOMERGE_TOKEN` is set and skipping unmerged gated PRs). If `main`'s `HEAD` has not yet been deployed, it checks out `ref: main` (never PR head code) and deploys GitHub Pages.

---

## Honest Residual Risks

1. **Compromised `baney75` credentials or buggy `baney75` agents:** Because the trust rule trusts any same-repo PR opened and pushed as `baney75` (including agents using that account), anyone who obtains a token for `baney75` can auto-merge code once CI passes. Keep hardware/strong 2FA enabled on `baney75`, scope tokens tightly, and rotate them regularly.
2. **Direct pushes and admin bypass on `main`:** Collaborators with write or admin access (today `gildrb` has `admin` access) can push directly to `main` or bypass branch protections unless the `main` ruleset blocks direct pushes, blocks force pushes/deletions, and does not grant broad admin bypass. The ruleset must be applied by Donovan before any gate is enforced.
3. **Review events after a collaborator push onto a `baney75` branch:** If a collaborator pushes to a `baney75` PR, the `synchronize` event revokes trust and disables auto-merge. A later `pull_request_review` event does not include who pushed `head.sha`, so `publish-gate.yml` restricts `enable-auto-merge` strictly to `pull_request_target` (a review event can never re-enable auto-merge), and Donovan should still inspect the commit history before approving or merging any branch another collaborator pushed to.
4. **No enforcement until settings are applied:** Merging this policy and workflow into `main` does not enforce anything by itself until Donovan turns on `Allow auto-merge`, configures the `main` ruleset with the three required checks, and verifies Actions fork-PR settings.
