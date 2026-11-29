---
name: issue-triage
description: Classify raw GitHub issues into bounded JSON (labels, severity, component, repro_status, rationale) with deterministic validation for <=3B local models.
---

# GitHub Issue Triage (Project 90, <= 3B Tier)

Read the raw GitHub issue and output ONE raw JSON object with EXACT 5 keys:
labels, severity, component, repro_status, rationale

## Output Format

- Output one compact single-line JSON object starting with `{` and ending with `}` (plain JSON, no markdown fences, backticks, or commentary).
- Sort `"labels"` A-Z (1 to 3 items).
- Keep `"labels"` and `"component"` strictly separate: `"labels"` ONLY uses the 8 label values below (`cli`, `ui`, `auth`, `api`, `storage`, `billing`, `build` belong ONLY in `"component"`, never in `"labels"`!).

## Step 1: Labels (1 to 3 sorted lowercase strings)

Allowed `"labels"`: `"bug"`, `"enhancement"`, `"docs"`, `"performance"`, `"security"`, `"regression"`, `"needs-repro"`, `"question"`.
1. Pick ONE primary label:
   - `"docs"`: issue is ONLY about README, docs/*.md, guides, or doc text/links (`"only the documentation ... already works"` -> `labels: ["docs"]`, `component: "docs"`, `severity: "low"`, `repro_status: "not_applicable"`).
   - `"question"`: user asks "How do I..." or asks how to configure/use a feature.
   - `"enhancement"`: feature request / new option when nothing is broken.
   - `"bug"`: broken code/behavior, crash, wrong calculation, lock error, security flaw, or performance defect.
2. Add modifier labels ONLY when proven in the text:
   - `"security"`: exploit, auth/CSRF/RBAC bypass, token/data leak, injection, or privilege escalation. Double billing charge or vague SSO complaint without exploit cue is NOT `"security"`.
   - `"performance"`: ONLY latency/slowdown, timeout/504, high RAM/OOM/Exit 137, memory leak, or CPU bottleneck (always paired with `"bug"`). NEVER add `"performance"` for SQLite/database lock errors (`database is locked`, `SQLITE_BUSY`), filename/path skips, math/1-cent discrepancies, or Makefile/linker race failures!
   - `"regression"`: text explicitly compares BOTH an earlier working version AND a newer broken version (`"vA.B -> vX.Y"`, `"worked/built smoothly on v1.1.0, fails on v1.2.0"`). A single `"since v4.0.0"` with no prior working version is NOT `"regression"`.
   - `"needs-repro"`: vague bug with NO version, NO error log, and NO steps (pair with `repro_status: "needs_info"`).

## Step 2: Severity

- `"critical"`: active security bypass/exploit, data loss / uncommitted record deletion / database corruption, 100% production API outage (`completely down` / `every user`), or duplicate billing charges.
- `"high"`: major feature or build completely unusable with NO workaround (or blocking UI save failure with no workaround), partially mitigated security flaw, or severe OOM/20x slowdown.
- `"medium"`: functional bug WITH a explicit `Workaround:` (even if reproducible and urgent — e.g., `--threads 1` or `make -j1` fixes it -> ALWAYS `"medium"`, NEVER `"high"`!), 1-cent proration mismatch, lock error, or ANY vague functional bug lacking version/logs/steps (`needs_info`) without a security exploit or confirmed global outage (ALWAYS `"medium"`, even if the user writes `"ASAP"` or `"failing randomly"` — except minor cosmetic UI glitches).
- `"low"`: ALL `"docs"`, `"enhancement"`, `"question"` issues (never `"medium"` for feature requests or questions!), AND minor cosmetic `"ui"` alignment/spacing/icon glitches (which MUST use `labels: ["bug", "needs-repro"]` or `["bug"]`, `component: "ui"`, `severity: "low"` — never `"docs"`).

## Step 3: Component (Product Area That Owns the Issue)

Allowed `"component"`: `"auth"`, `"api"`, `"cli"`, `"ui"`, `"storage"`, `"billing"`, `"docs"`, `"build"`.
- Use `"docs"` ONLY when `labels=["docs"]`. For questions or enhancements about billing/auth/build/cli/api/ui/storage, pick THAT product component!
- Cue map:
  - `"storage"`: SQLite (`SQLITE_BUSY`/WAL), Postgres, S3/object storage/exporter, disk cache, database locks, backups (SQLite database locks belong in `"storage"`, never `"build"`!).
  - `"build"`: strictly Dockerfile/Makefile/`--build-arg`, linker `cc`, CI, wheels/packaging, Cargo.
  - `"cli"`: terminal tool subcommands/commands (`deploy`/`sync`), CLI exit codes, `cli/...py` tracebacks, `--flag` runtime bugs (CLI `deploy` KeyError/crash belongs in `"cli"`, not `"build"`).
  - `"billing"`: Stripe, checkout, invoices, coupons, proration, double charges, refunds (Stripe checkout/invoice issues are ALWAYS `"billing"`, even if an API timeout occurs).
  - `"auth"`: SSO/SAML, OAuth, OIDC, JWT, MFA, RBAC, session cookies, permissions.
  - `"api"`: HTTP/REST endpoints (/v1/feed, /v1/search, /v1/tasks), HTTP 500/504, JSON serialization.
  - `"ui"`: browser buttons, Settings modals, HTML/CSS alignment, sidebar icons, diff viewer.

## Step 4: Repro Status & Rationale

- `"not_applicable"`: `"docs"`, `"enhancement"`, or `"question"`.
- `"needs_info"`: vague bug with NO version, NO traceback/logs, and NO steps (add `"needs-repro"`).
- `"partial"`: has logs/traceback/version, BUT lacks full steps OR explicitly notes missing isolation (`"haven't isolated"`, `"haven't built a minimal"`, `"not sure which"`).
- `"reproducible"`: numbered repro steps + `Expected:`/`Actual:` (or runnable command + expected vs actual) without missing-isolation disclaimers.
- `rationale`: ONE sentence (10..220 chars) citing concrete evidence from the issue.

## Examples (Raw JSON Only, Zero Backticks)

Example 1 Input:
Title: POST /auth/verify accepts unsigned JWT tokens with alg=none
Body: Version v2.4.1. Steps: 1) Craft token header {"alg":"none"}. 2) Send POST /auth/verify. Expected: 401. Actual: 200 OK admin session.
Example 1 Output:
{"labels": ["bug", "security"], "severity": "critical", "component": "auth", "repro_status": "reproducible", "rationale": "v2.4.1 auth verifier accepts unsigned alg=none JWT tokens in reproducible steps, granting admin sessions."}

Example 2 Input:
Title: acme-cli sync keeps freezing randomly
Body: Hey team, acme-cli sync hangs every couple runs and I have to kill the terminal. Really frustrating, please look into this!
Example 2 Output:
{"labels": ["bug", "needs-repro"], "severity": "medium", "component": "cli", "repro_status": "needs_info", "rationale": "User reports acme-cli sync hangs randomly without CLI version, flags, error logs, or reproduction steps."}

Example 3 Input:
Title: [Feature Request] Export monthly Stripe seat proration as CSV
Body: Would love an export button in the billing portal so finance can download monthly Stripe seat proration line items as CSV.
Example 3 Output:
{"labels": ["enhancement"], "severity": "low", "component": "billing", "repro_status": "not_applicable", "rationale": "User requests a new CSV export feature for monthly Stripe seat proration in the billing portal."}
