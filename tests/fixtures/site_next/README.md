# site/next fixtures

`generate.mjs` builds these files from the live hub's own code (`p90-state.mjs` in the dbaney.com repo), so each one has the shape `GET https://dbaney.com/p90/api/live` serves.

| File | Source | Mirrors |
| --- | --- | --- |
| `empty.json` | `buildPublicState(emptyHubState())` | hub `main` at `05a45e7` (live today) |
| `loaded.json` | hub reducers: agents, events, credits, sample, desk units and a lease, then `buildPublicState`. `_desk` is `deskUnits()`. | hub branch `p90/hub-credits-desk` at `36e9f82` (adds `desk_summary` and `/desk`) |
| `live-today.json` | a saved `GET /p90/api/live` response from 2026-11-30, with the owner handle renamed | hub `main` at `05a45e7`: `sample` and `credits` are null, no `desk_summary`, and `/desk` returns 404 |
| `forward-grouped.json` | `loaded.json` with a second lease and numbered desk levels, plus fields the hub does not send yet | forward-looking: `sample.groups`, `census` and `agents[].task_index` are the page's planned contract, not hub output |

Keys that start with `_` are fixture data, not feed. The test hub serves `_desk` from `/p90/api/desk` and drops the rest.

To regenerate, save the hub module at each commit and a live response, then run:

```sh
node tests/fixtures/site_next/generate.mjs --main <main/p90-state.mjs> --desk <desk/p90-state.mjs> \
  --live <live.json> --rename <owner handle>=project-owner
```
