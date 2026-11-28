# Live Site Updates (`dbaney.com/p90`)

Project 90 publishes a static site to GitHub Pages, proxied at [`https://dbaney.com/p90/`](https://dbaney.com/p90/) by the `dbaney.com` Cloudflare Worker.

## What updates live

`PYTHONPATH=src python3 -m p90 build-site` is the single producer of both `site/catalog.json` and the compact `site/status.json`.

`site/status.json` includes:
- `build_id` — deterministic 12-char content hash of catalog data, latest logged results, `site/app.js`, and stamped brand mark assets
- `git_sha` — full 40-character `HEAD` commit SHA at build time (`null` if built outside a git checkout)
- `generated_utc` — UTC ISO-8601 build timestamp
- `stats` — computed headline and KPI counts (`total_tasks`, `tasks_tested`, `tasks_planned`, `tasks_fulfilled`, `certified_skills`, `coverage_pct`, `total_blind_trials`, `total_blind_failures`, `domains_count`)
- `latest_results` (capped at `latest_results_limit: 10`) — the newest eval and certify logs found under `results/<skill>/*.json`, carrying real logged `task`, `skill`, `model`, `passed`, `failed`, `total`, `seed`/`seeds`, `sha`, and `timestamp_utc` (missing fields stay `null`, never fabricated)

In the browser (`site/app.js`):
- Polls `./status.json?t=<minute-bucket>` every **60 seconds** with `cache: "no-store"`, **only while `document.visibilityState !== "hidden"`** (and immediately on `visibilitychange` when returning to the tab).
- Updates the primary certified count (`#st-primary`), secondary skills/student/failure line (`#st-secondary`), blind-trial summary (`#st-trials`), quiet candidate registry line (`#st-registry`), meter bar (`#st-bar`), footer timestamp (`#generated-at`), guarded KPI cells (`#kpi-fulfilled`, `#kpi-skills`, `#kpi-trials`, `#kpi-failures` when present), and the `Updated <relative time> · <short SHA>` commit link (`#live-updated`) in place without layout shift.
- Refetches `./catalog.json?v=<new-build-id>` (with `cache: "no-store"`) **only when `build_id` changes**, avoiding repeated downloads of the full catalog on idle polls.

## Expected latency

Expect **~1–2 minutes** after the GitHub Pages deploy completes:
1. Every push to `main` triggers [`.github/workflows/pages.yml`](../.github/workflows/pages.yml) (no path filters — updates to `results/`, `registry/`, `skills/`, or `site/` all trigger a rebuild and deploy).
2. `pages.yml` runs `p90 verify` and `p90 build-site`, stamping `index.html` asset URLs (`app.js`, `logo.svg`, `favicon.svg`, `favicon-32.png`, `apple-touch-icon.png`) with `?v=<build_id>` and generating fresh `catalog.json` + `status.json`.
3. Open tabs pick up the new `status.json` on their next 60-second minute-bucket poll (`?t=<minute-bucket>`), which misses the Cloudflare Worker cache because query strings are part of the Worker's cache key.

## Cloudflare Worker caching caveat

The `dbaney.com` Cloudflare Worker overrides origin headers for static pages (edge cache `600s`, browser `Cache-Control: max-age=14400`, i.e., 4 hours for HTML). We intentionally do **not** modify the Worker:
- **First rollout:** When this live-status poller first ships, returning visitors whose browser cached the older HTML/JS may need a **hard refresh** (or to wait up to 4 hours) to receive the updated `index.html` and `app.js`.
- **Every deploy after that:** Once the poller is running in `app.js`, subsequent deploys are picked up automatically within ~1–2 minutes via `./status.json?t=<minute-bucket>` (`cache: "no-store"`) and `./catalog.json?v=<new-build-id>`.
