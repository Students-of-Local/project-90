---
name: n90-general-ops-02
description: Route HR ops, homelab/IoT security, agriculture, and EPA water-compliance memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 General Ops 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Employee Volunteer-Time-Off (VTO) hours + dollar-for-doer claims to cap | `hr-biz-corp-volunteer-pto-match` | `vto_hrs, max_hrs` |
| Holiday swag/gift-basket shipment CSV to IRC §274(j) $25/$75 safety cap | `hr-biz-employee-gift-75-tax-cap` | `gift_cents` |
| Plant/clinic employee locker & keycard inventory CSV to term cleanup | `hr-biz-workplace-lockers-audit` | `term_ids, assigned_ids` |
| Global compensation band table USD/EUR/GBP/CAD/INR to quarterly FX lock | `hr-biz-salary-band-currency-fx` | `currency, amount_units` |
| Projected plant 2nd/3rd/weekend shift headcounts to annual diff budget | `hr-biz-shift-differential-budget` | `headcount, diff_cents_hr` |
| Stale uncashed payroll checks (>90d) + state dormancy table to escheat | `hr-biz-unclaimed-paycheck-escheat` | `age_days, dormancy_days` |
| Pre-upload HRIS bulk-load CSV (EIB/import) to ref-ID & date lint QA | `hr-biz-workday-hris-import-lint` | `ref_ids` |
| Active 1099/vendor consultants CSV to signed PIIA/IP & W-9 pre-pay QA | `hr-biz-contractor-ndas-ip-gate` | `has_piia, has_w9` |
| Employee direct-deposit routing+account hashes CSV to duplicate-bank | `hr-biz-shared-bank-acct-payroll` | `acct_hashes` |
| Local bookmark archiver JSON + status codes to cleanup plan | `sec-karakeep-hoarder-export` | `status_codes` |
| Homelab bare-metal recovery manifest to acyclic restore DAG | `sec-homelab-runbook-recovery` | `edges` |
| IoT device MAC/IP/port matrix to minimal LAN-only firewall | `sec-home-iot-subnet-firewall` | `mac_addr, port` |
| Post-outage homelab host watt/boot table to staggered WoL plan | `sec-homelab-power-seq-boot` | `watts_list, max_watts` |
| Dairy mixer-wagon TMR ingredient weights & lab DM% to NDF, CP & NE_L ration | `mfg-dairy-tmr-ration-dm-nel-bal` | `as_fed_kg, dm_pct` |
| Bulk-tank milk pickups + lab fat/protein/SCC CSV to FMMO milk-check tie-out | `mfg-dairy-milk-check-component` | `lbs, scc_k` |
| Swine barn inventory weights + feed specs to SID-lysine ratio & min CFM/head | `mfg-swine-phase-lysine-vent-cfm` | `head_count, cfm_each` |
| Forestry BAF prism / fixed-plot DBH & merchantable logs CSV to Scribner BF/ac | `mfg-timber-cruise-prism-bf-calc` | `dbh_in, logs` |
| WWTP influent vs effluent BOD5 & TSS paired CSV to >=85% secondary removal QA | `mfg-wwtp-bod-tss-85pct-removal` | `inf_mg, eff_mg` |
| EPA MSGP quarterly stormwater outfall analytical CSV to 4-qtr benchmark avg | `mfg-msgp-stormwater-benchmark-qa` | `qtr_vals, limit_val` |
| Cooling-water intake pump GPM & traveling-screen open area to <=0.5 fps QA | `mfg-cwa-316b-intake-screen-fps` | `gpm, open_sqft` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
