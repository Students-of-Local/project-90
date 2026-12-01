# Live Site Updates (`dbaney.com/p90`)

Project 90 publishes a static site to GitHub Pages, proxied at [`https://dbaney.com/p90/`](https://dbaney.com/p90/) by the `dbaney.com` Cloudflare Worker. The same Worker serves the live hub at `/p90/api/*` (`/live`, `/ws`, `/desk`); that code lives in the `dbaney.com` repository, not here.

## The page

`site/index.html` is the whole page: markup, styles and script in one file. It shows the live sample dial, agents, credits, the desk and the lease prompt from the hub feed.

- On `dbaney.com` (and `localhost`) it reads `GET /p90/api/live`, listens on the `/p90/api/ws` WebSocket and reads `/p90/api/desk`. Lease prompts always point at `https://dbaney.com/p90/api`.
- On any other host, such as the `students-of-local.github.io` mirror, it makes no hub calls and links to the live page instead.
- `site/next/index.html` is a redirect stub for old preview links. It is `noindex` and points back to `/p90/`.

## What `p90 build-site` writes

`PYTHONPATH=src python3 -m p90 build-site` is the only writer of generated site content:

- `site/catalog.json` and the compact `site/status.json` (`build_id`, `git_sha`, `generated_utc`, `stats`, and up to 10 `latest_results` from `results/<skill>/*.json`; the hub reads `status.json`).
- Into `site/index.html`, in place: certified skills (`#b-skills`), blind trials (`#b-trials`), blind failures (`#b-failures`), the build ID (`#b-build`), data-as-of (`#b-asof`, the newest logged result time) and the `#p90-build` JSON block. The numbers read with JavaScript off and to crawlers. The page script falls back to `#p90-build` when the hub feed carries no repo stats. Favicon URLs get `?v=<build_id>`.
- `site/sitemap.xml`, which lists only `https://dbaney.com/p90/`.

`build_id` is a 12-character hash of the catalog data, the latest logged results and the favicon assets. `generated_utc` keeps its earlier value when `build_id` is unchanged, so running `build-site` twice with nothing new writes identical files.

## Expected latency

1. Every push to `main` triggers [`.github/workflows/pages.yml`](../.github/workflows/pages.yml), which runs `p90 verify` and `p90 build-site` and deploys `site/`.
2. The hub refreshes its repo stats from `status.json` on its GitHub webhook, and open pages get the new feed over the WebSocket.

## Cloudflare Worker caching

The `dbaney.com` Worker caches HTML at the edge for 600 seconds and sets browser `Cache-Control: max-age=14400` (4 hours). A returning visitor may see the previous `index.html` until that expires; the live numbers on it still come from the hub feed.
