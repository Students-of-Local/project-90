---
name: n92-sw-dev-06
description: Route DORA metrics, flaky tests, CI cost, Xcode drift, App Clip, StoreKit, APNs, Android SDK/R8/AAB/netsec/a11y, and Gradle memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Sw Dev 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Deploys CSV + incidents CSV to exact DORA 4-metric engineering scorecard | `sw-qa-dora-metrics-calc` |
| Quarantined test history CSV (N recent main runs) to unquarantine list | `sw-qa-flaky-auto-reenable-check` |
| Test suite inventory CSV (tier, count, total seconds) to pyramid audit | `sw-qa-test-pyramid-ratio-audit` |
| Postmortem action-item CSV + ticket states to overdue P0/P1 audit | `sw-qa-postmortem-action-tracker` |
| Org tenant/user roster CSV + ring % rules to staged rollout ring map | `sw-qa-staged-ring-rollout-plan` |
| GitHub Actions workflow billing minutes CSV to job cost & waste Pareto | `sw-qa-ci-runner-cost-pareto` |
| Xcode .pbxproj / project.yml Debug vs Release build settings to drift JSON | `sw-mob-xcode-build-settings-drift` |
| iOS App Clip Info.plist, entitlements & size report to Apple spec audit | `sw-mob-ios-appclip-spec-check` |
| Products.storekit JSON + backend IAP catalog CSV to SKU & tier parity | `sw-mob-ios-storekit-sku-parity` |
| APNs provider config + push payload JSON to topic, .p8 & silent-push lint | `sw-mob-apns-token-auth-lint` |
| AndroidManifest.xml foreground services to Android 14+ type & perm audit | `sw-mob-android-fg-service-audit` |
| Android build.gradle/libs.versions.toml to Play targetSdk deadline audit | `sw-mob-android-sdk-level-policy` |
| proguard-rules.pro + Kotlin/Java DTO classes to missing keep-rule audit | `sw-mob-android-proguard-r8-lint` |
| bundletool .aab size dump to ABI split, asset bloat & 150MB limit QA | `sw-mob-android-aab-abi-budget` |
| Android network_security_config.xml to cleartext & debug-CA leak audit | `sw-mob-android-netsec-xml-audit` |
| Android mipmap-anydpi-v26 adaptive-icon XML + PNG bounds to safe-zone QA | `sw-mob-android-adaptive-icon-qa` |
| AndroidManifest allowBackup + data_extraction_rules.xml to PII leak check | `sw-mob-android-backup-pii-audit` |
| Jetpack Compose / Android XML views to contentDescription & 48dp lint | `sw-mob-android-compose-a11y-lint` |
| Resolved Gradle artifact digests CSV to verification-metadata.xml | `sw-mob-gradle-dep-sha256-verify` |
| Play Data Safety CSV vs mobile SDK/permission scan to missing disclosure | `sw-mob-play-data-safety-reconcile` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
