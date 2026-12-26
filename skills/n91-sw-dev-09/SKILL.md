---
name: n91-sw-dev-09
description: Route mobile Android/iOS, embedded firmware & game-engine QA memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Sw Dev 09

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Android AlarmManager / WorkManager calls vs Manifest to exact-alarm audit | `sw-mob-android-exact-alarm-audit` |
| Mobile audio playback state spec to AudioSession/AudioFocus test matrix | `sw-mob-audio-session-interruption` |
| Mobile screen UI hierarchy JSON to VoiceOver/TalkBack focus-order QA | `sw-mob-a11y-focus-order-audit` |
| Daily mobile crash telemetry CSV to crash-free session vs user % rollup | `sw-mob-crash-session-vs-user-tie` |
| Deferred deep-link install referrer payloads to sanitized routing JSON | `sw-mob-deferred-deeplink-utm-clean` |
| iOS App Attest / Android Play Integrity config to challenge & key QA | `sw-mob-app-attest-devicecheck-lint` |
| SKStoreReviewController / Play Review trigger spec to cooldown audit | `sw-mob-inapp-review-throttle-lint` |
| Jetpack Compose compiler metrics CSV to unstable-param recomposition audit | `sw-mob-android-compose-stability` |
| AndroidManifest intent-filters to explicit autoVerify & hijacking audit | `sw-mob-android-intent-filter-hijack` |
| TestFlight / Play Beta user feedback CSV to OS/device cluster & bug queue | `sw-mob-beta-feedback-device-triage` |
| Android WorkManager periodic/one-time specs to constraint & backoff QA | `sw-mob-android-workmanager-backoff` |
| ESP-IDF partitions.csv / MCUboot layout to erase-sector & A/B OTA QA | `sw-fw-ota-partition-table-qa` |
| Audio sample rate, bit depth, TDM channels & PLL MHz to BCLK/MCLK | `sw-fw-i2s-tdm-audio-clock-calc` |
| Raw BOM + CPL files to JLCPCB/PCBWay assembly CSV column & unit lint | `sw-fw-kicad-bom-cpl-jlc-format` |
| Heavy-duty SAE J1939 PGN/SPN CSV specs to bit-slot, scale & range QA | `sw-fw-j1939-pgn-spn-lint` |
| 3D mesh morph-target/blendshape metadata to vertex count & name audit | `sw-game-blendshape-vertex-parity` |
| Scene renderable instances JSON to GPU instancing & batch break audit | `sw-game-drawcall-batching-audit` |
| Engine physics layer names & pairs to symmetric collision bitmask table | `sw-game-collision-layer-matrix` |
| Procedural level graph + door socket tags to spawn-to-boss connectivity | `sw-game-dungeon-room-reachability` |
| FMOD/Wwise/Godot audio bus routing JSON to cycle, limiter & cap QA | `sw-game-audio-bus-dag-limiter` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
