---
name: n93-legal-comp-04
description: Route MDM, secrets rotation, badge reconcile, BIA, DMARC/BIMI, SSO, SAM, ITAD, firewall expiry, SOC2, BIPA, legal hold, OSHA, VPAT, and Rule 206(4)-5 memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Legal Comp 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Jamf/Intune device inventory CSV to encryption, EDR & OS-patch compliance | `leg-mdm-endpoint-posture-audit` |
| Vault/AWS Secrets Manager metadata CSV to >90d rotation & static-key audit | `leg-secrets-rotation-cadence` |
| Datacenter badge-swipe CSV vs approved visitor tickets to unescorted audit | `leg-dc-visitor-badge-reconcile` |
| Business Impact Analysis CSV + dependency graph to Tier-0 RTO consistency | `leg-bia-critical-tier-audit` |
| Incident escalation & regulator contact CSV to 90-day verification audit | `leg-crisis-contact-roster-fresh` |
| Weighted domain maturity scores CSV to CMMI/NIST composite score JSON | `leg-cyber-maturity-rollup` |
| Domain DNS TXT/MX dump to SPF, DKIM, DMARC p=reject & BIMI compliance JSON | `leg-email-dmarc-bimi-audit` |
| SaaS app auth config CSV + Okta app roster to local-password bypass audit | `leg-saas-sso-local-bypass` |
| Installed endpoint software CSV vs license entitlements to compliance diff | `leg-sam-license-trueup-audit` |
| Decommissioned laptop asset CSV vs ITAD wipe/shred certs to serial gap | `leg-itad-serial-custody-audit` |
| Temporary firewall exception CSV to expired rule & missing-ticket audit | `leg-firewall-rule-expiry-audit` |
| P1/P2 security incident tickets CSV to 5-day postmortem & action SLA | `leg-soc2-incident-postmortem` |
| IdP/VPN auth logs + MDM device posture CSV to unmanaged-device login | `leg-zero-trust-device-posture` |
| Clean-room SQL query template set to min-aggregation-threshold lint | `leg-data-clean-room-reid-audit` |
| Biometric privacy notice & release text to Illinois BIPA 5-element audit | `leg-bipa-biometric-policy-lint` |
| Active litigation-hold custodian CSV vs scheduled retention purge queue | `leg-legal-hold-purge-conflict` |
| Federal agency IT system metadata to OMB M-03-22 PIA & SORN checklist | `leg-omb-m0322-sorn-pia-audit` |
| OSHA Form 300 injury log CSV + hours worked to 300A & TRIR/DART math | `leg-osha-300a-trir-dart-calc` |
| VPAT 2.5 ACR Markdown/DOCX table to WCAG 2.1 AA / Section 508 audit | `leg-ada-508-vpat-conformance` |
| Covered-associate political donations CSV vs public-fund mandate dates | `leg-pay-to-play-20645-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
