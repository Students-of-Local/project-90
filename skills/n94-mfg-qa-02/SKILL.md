---
name: n94-mfg-qa-02
description: Route laser cost, lathe RPM, light curtain, LOTO, motor unbalance, MRB SLA, MRO spares, MTR CEV, NDT, NFPA 110/652/70E, SCAR, SPC, gear geom, stamping tonnage, steam trap, thermography, torque audit, and tugger route memos to 1 of 20 deterministic workflows.
---

# N94 Mfg QA 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Nested DXF pierce counts, cut perimeter & thickness to laser gas/time cost | `mfg-laser-pierce-assistgas-cost` |
| CNC turning ops (dia min/max, SFM, DOC, IPR) to G50 RPM clamp & HP load JSON | `mfg-lathe-g96-css-rpm-clamp` |
| Press/robot brake stop-time ms & curtain resolution to OSHA/ISO 13855 distance | `mfg-light-curtain-safety-dist` |
| Machine Lockout/Tagout energy-source placards & annual audit log to OSHA QA | `mfg-loto-isolation-audit-log` |
| 3-phase motor nameplate + phase L1/L2/L3 amp/volt log to NEMA MG-1 derating | `mfg-motor-vfd-amp-unbalance-qa` |
| MRB nonconforming quarantine inventory CSV to aging SLA & scrap-value log | `mfg-mrb-quarantine-aging-sla` |
| Critical spare-part lead-time & failure rate CSV to Poisson min-stock level | `mfg-mro-critical-spare-poisson` |
| Steel Mill Test Report (EN 10204 3.1) chemistry & tensile to ASTM/CEV check | `mfg-mtr-en10204-31-heat-audit` |
| NDT ultrasonic/radiographic indication logs to ASME/AWS linear/rounded limits | `mfg-ndt-ut-rt-mt-acceptance` |
| Standby generator NFPA 110 monthly/load-bank CSV to 30%/50%/75% step pass QA | `mfg-nfpa110-gen-loadbank-audit` |
| Combustible dust Kst/Pmax + collector duct specs to NFPA 652 vent & FPM QA | `mfg-nfpa652-dust-vent-velocity` |
| Switchgear incident-energy (cal/cm2) study CSV to NFPA 70E PPE & boundary QA | `mfg-nfpa70e-arcflash-ppe-audit` |
| Closed CAPA/SCAR logs + subsequent lot defect CSV to recurrence-escape audit | `mfg-scar-escape-efficacy-audit` |
| Defect/unit inspection counts CSV to exact p, np, c & u attribute chart limits | `mfg-spc-p-np-u-c-attr-charts` |
| Gear teeth counts, module/DP & pressure angle to pitch, OD & center distance | `mfg-spur-helical-gear-geom` |
| Progressive-die blank perimeter, shear strength & strip width to press tons | `mfg-stamping-strip-tonnage-calc` |
| Plant steam-trap acoustic/IR survey CSV to blow-through lb/hr & fuel $ loss | `mfg-steam-trap-btu-loss-audit` |
| Infrared electrical panel inspection CSV (T_spot, T_ref, load %) to NETA tier | `mfg-thermography-neta-mts-qa` |
| Digital torque-wrench residual audit CSV to min/max window & Cpk compliance | `mfg-torque-audit-residual-stats` |
| Assembly cell part-consumption rates + tugger pitch to milk-run route plan | `mfg-tugger-waterspider-cadence` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
