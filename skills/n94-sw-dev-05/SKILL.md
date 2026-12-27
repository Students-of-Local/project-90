---
name: n94-sw-dev-05
description: Route loot tables, mod manifests, PBR textures, save migrations, sprite UVs, funnels, animators, BCn/ASTC, behavior trees, colorblind palettes, TRC, VRAM, splitscreen, credits, debris, dialogue, DLC hashes, ECS chunks, elemental tables, and factions memos to 1 of 20 deterministic workflows.
---

# N94 SW Dev 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Game drop/loot-table JSON to exact weight normalization & EV math | `loot-table-prob-audit` |
| Game mod manifest (Thunderstore/Curse/Modrinth/Steam) to dep & SemVer audit | `mod-manifest-dep-lint` |
| 3D asset folder listing to PBR map completeness & power-of-2 check | `pbr-texture-set-audit` |
| v1 vs v2 game save JSON to lossless migration spec & fixture check | `save-schema-migration-test` |
| Sprite-sheet atlas JSON + sheet WxH to bounds & zero-overlap check | `sprite-atlas-uv-verify` |
| Game telemetry event catalog JSON to FTUE funnel order & PII-free QA | `sw-game-analytics-funnel-schema` |
| Animator controller states & transitions JSON to AnyState loop & trap QA | `sw-game-anim-state-machine-audit` |
| Raw asset textures (albedo/normal/UI/HDR) + target GPU to BCn/ASTC map | `sw-game-bcn-texture-compress-plan` |
| AI behavior-tree JSON/XML + blackboard keys to unreachable branch QA | `sw-game-behavior-tree-dead-branch` |
| Team/rarity/HUD hex palette to deuteranopia & protanopia delta-E QA | `sw-game-colorblind-palette-qa` |
| Game build features & platform flags to Steam/Switch/PS5/Xbox TRC gate | `sw-game-console-trc-checklist` |
| Scene resident textures, meshes, audio & heap stats to RAM/VRAM gate | `sw-game-console-vram-pool-budget` |
| 1..4 player viewport split specs + UI HUD rects to overlap & aspect QA | `sw-game-coop-splitscreen-camera` |
| Game credits CSV (role/name/org) to deduped order & scroll-time JSON | `sw-game-credits-csv-scroll-qa` |
| Destructible prop shard specs + level prop counts to physics body cap | `sw-game-destructible-debris-cap` |
| Branching dialogue Yarn/Ink/JSON graph to dead-node & flag-typo audit | `sw-game-dialogue-ink-yarn-lint` |
| DLC/patch asset pak manifests to chunk SHA-256 & base-version check | `sw-game-dlc-bundle-sha256-check` |
| ECS component sizes + 16KB archetype chunk cap to entities/chunk math | `sw-game-ecs-archetype-chunk-math` |
| Elemental damage type multiplier matrix JSON to immunity soft-lock QA | `sw-game-elemental-table-qa` |
| Faction reputation tiers (Hated..Exalted) JSON to contiguous range QA | `sw-game-factions-rep-tier-bounds` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
