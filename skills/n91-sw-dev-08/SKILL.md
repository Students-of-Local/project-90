---
name: n91-sw-dev-08
description: Route mobile, Flutter, React Native, store review, and security audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 SW Dev 08 (Mobile, Flutter/RN & App Store QA)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Flutter pubspec.yaml + pubspec.lock to Dart constraint & plugin audit | `sw-mob-flutter-pubspec-wasm-audit` | `plugins, locked` |
| Expo app.config JSON vs native Info.plist/AndroidManifest to drift diff | `sw-mob-rn-expo-manifest-sync` | `expo_ks, native_ks` |
| React Native Hermes bytecode bundle + composed sourcemap to trace verify | `sw-mob-rn-hermes-sourcemap-check` | `bundle_ver, map_ver` |
| R8 mapping.txt / ProGuard + obfuscated stack traces to symbolicated JSON | `sw-mob-crash-deobfuscate-verify` | `frames, mapped` |
| Mobile launch trace spans CSV to main-thread blocking & TTI budget QA | `sw-mob-cold-start-trace-budget` | `tti_ms, budget_ms` |
| iOS/Android deep-link route registry + URLs to match & fallback vectors | `sw-mob-deeplink-route-table-test` | `routes, test_route` |
| App Store Connect & Play Store metadata JSON to char-cap & policy lint | `sw-mob-store-metadata-aso-lint` | `title_len, subtitle_len` |
| App Review submission packet + gated features to readiness checklist | `sw-mob-app-review-notes-check` | `gated_feats, notes_seen` |
| Phased release day-by-day crash telemetry to halt/resume/accelerate JSON | `sw-mob-staged-rollout-halt-gate` | `crash_bps, max_bps` |
| Active app versions telemetry + min_supported_version to deprecation impact | `sw-mob-force-update-version-matrix` | `majors, min_major` |
| WKWebView/Android WebView config + @JavascriptInterface to XSS/origin audit | `sw-mob-webview-bridge-security` | `allow_file, origins` |
| Mobile SPKI SHA-256 pin list + TLS cert expiry CSV to lockout-risk audit | `sw-mob-cert-pinning-spki-audit` | `pin_days` |
| Mobile tracking calls + ATT/GDPR state map to pre-consent IDFA leak scan | `sw-mob-analytics-idfa-consent-gate` | `consented, idfa_sent` |
| Phone + watchOS/WearOS message payloads to WatchConnectivity schema diff | `sw-mob-wearable-datalayer-contract` | `phone_ks, watch_ks` |
| Android res/xml/shortcuts.xml + Manifest activities to intent audit | `sw-mob-android-shortcut-xml-audit` | `targets, activities` |
| iOS LAContext / Android BiometricPrompt config to key-invalidation audit | `sw-mob-biometric-invalid-on-enroll` | `invalidate, has_key` |
| Android Battery Historian / iOS MetricKit JSON to wake-lock offender table | `sw-mob-battery-wakelock-budget` | `hold_secs, cap_secs` |
| apksigner verify --verbose metadata to v2/v3/v4 scheme & cert-expiry QA | `sw-mob-android-apksigner-audit` | `schemes, days_left` |
| Mobile QR/NFC scanned URI payloads to scheme-allowlist & redirect guard | `sw-mob-qr-deeplink-sanitizer` | `uri_scheme` |
| Xcode .xcassets Contents.json tree to missing dark-mode & vector audit | `sw-mob-ios-asset-colorset-audit` | `light_ids, dark_ids` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
