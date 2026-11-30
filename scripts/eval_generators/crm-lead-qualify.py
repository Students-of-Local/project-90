#!/usr/bin/env python3
"""Deterministic seeded eval case generator for crm-lead-qualify.

Generates 12 dev cases (seed 1001) and 12 strictly disjoint held-out cases (seed 9001)
spanning three difficulty tiers (4 realistic messy, 4 harsher-than-realistic adversarial,
4 randomized compositional stress).
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "crm-lead-qualify"

POOLS: dict[str, dict[str, Any]] = {
    "dev": {
        "seed": 1001,
        "people": [
            ("Marcus", "Vance", "Mr.", "MBA"),
            ("Hannah", "Lindqvist", "Ms.", ""),
            ("Devon", "Okafor", "", "CPA"),
            ("Mei-Ling", "Chen", "Dr.", "Ph.D."),
            ("Rafael", "Castillo", "", "Jr."),
            ("Claire", "Beaumont", "Mrs.", ""),
            ("Nadia", "Al-Mansoor", "Prof.", "MBA"),
            ("Owen", "McAllister", "", ""),
            ("Keiko", "Takahashi", "", "P.E."),
            ("Samuel", "Kessler", "Dr.", "MD"),
            ("Tessa", "Serrano", "Ms.", ""),
            ("Sofía", "Álvarez-Méndez", "Dr.", "Ph.D."),
        ],
        "decoy_people": [
            ("Brenda", "Hollis", "b.hollis@vendor-internal.example"),
            ("Trevor", "Pike", "tpike@legacy-crm.example"),
            ("Caleb", "Foster", "cfoster@audit-trail.example"),
            ("Nina", "Brooks", "nbrooks@outbound-ops.example"),
        ],
        "companies": [
            ("Verdant Freight LLC", "verdantfreight.com"),
            ("Harborline Robotics", "harborlinerobotics.io"),
            ("Crestview Packaging", "crestviewpack.com"),
            ("Ironclad Foundry", "ironcladfoundry.co"),
            ("Bluewater Marine Supply", "bluewatermarine.net"),
            ("Oakridge Cold Storage", "oakridgecold.com"),
            ("Summit Rail Systems", "summitrail.io"),
            ("Silverline Textiles", "silverlinetextiles.com"),
            ("Redwood Civic Labs", "redwoodcivic.org"),
            ("Lumenforge Optics", "lumenforge.io"),
            ("Granite Peak Builders", "granitepeakbuild.com"),
            ("Clearwater Diagnostics", "clearwaterdiag.com"),
        ],
        "decoy_companies": [
            ("Oldbridge Paper", "oldbridgepaper.com"),
            ("Apex Trial Co", "apextrial.org"),
            ("Metro Couriers", "metrocouriers.net"),
        ],
        "us_area_codes": ["206", "312", "303", "404", "512", "602", "713", "801"],
        "intl_phones": [
            ("+44 20 7946 0118", "+442079460118"),
            ("+49 30 9018 0135", "+493090180135"),
        ],
        "phone_suffixes": [f"01{i:02d}" for i in range(10, 48)],
        "utm_campaigns": ["q2_freight_launch", "logistics_webinar", "ops_benchmark_pdf", "partner_directory"],
        "boundary_counts": [
            (49, "49", "startup"),
            (0, "0 employees", "startup"),
            (250, "250", "mid_market"),
            (1250, "1.25k", "enterprise"),
        ],
    },
    "heldout": {
        "seed": 9001,
        "people": [
            ("Camille", "Laurent", "Ms.", ""),
            ("Tariq", "Haddad", "Mr.", "MBA"),
            ("Ingrid", "Solberg", "Dr.", "Ph.D."),
            ("Mateo", "Quintero", "", "Jr."),
            ("Zoe", "Mercer", "", ""),
            ("Darius", "Nowakowski", "", "CPA"),
            ("Amina", "Diallo", "Prof.", "MD"),
            ("Callum", "MacLeod", "", ""),
            ("Sora", "Watanabe", "Dr.", ""),
            ("Victor", "Petrov", "", "III"),
            ("Leila", "Zayed", "Ms.", "PMP"),
            ("Łukasz", "Zieliński", "Prof.", "Ph.D."),
        ],
        "decoy_people": [
            ("Patricia", "Glenn", "p.glenn@staff-routing.example"),
            ("Warren", "Holt", "wholt@archive-notes.example"),
            ("Miriam", "Cho", "mcho@support-queue.example"),
            ("Stuart", "Webb", "swebb@sales-ops.example"),
        ],
        "companies": [
            ("Cobalt Aero Group", "cobaltaero.com"),
            ("Timberline Energy", "timberlineenergy.io"),
            ("Sunbelt Agritech", "sunbeltagri.com"),
            ("Keystone Photonics", "keystonephotonics.co"),
            ("Cascade Lumberworks", "cascadelumber.net"),
            ("Atlas MedTech GmbH", "atlasmedtech.com"),
            ("Vanguard Telemetry", "vanguardtelemetry.io"),
            ("Beacon Pharma Solutions", "beaconpharma.org"),
            ("Palisade Cloud Ltd.", "palisadecloud.co.uk"),
            ("Saffron Spice Imports", "saffronimports.com"),
            ("Copperhead Mining", "copperheadmining.com"),
            ("Polaris Security Co.", "polarissecsys.io"),
        ],
        "decoy_companies": [
            ("Pinnacle Legacy", "pinnaclelegacy.org"),
            ("Horizon Demo Co", "horizondemo.net"),
            ("Delta Test Inc", "deltatest.co"),
        ],
        "us_area_codes": ["212", "305", "412", "503", "614", "704", "813", "919"],
        "intl_phones": [
            ("+33 1 4268 0162", "+33142680162"),
            ("+81 3 5550 0194", "+81355500194"),
        ],
        "phone_suffixes": [f"01{i:02d}" for i in range(50, 98)],
        "utm_campaigns": ["spring_field_summit", "agritech_whitepaper", "eu_security_brief", "channel_portal"],
        "boundary_counts": [
            (50, "50", "smb"),
            (0, "0", "startup"),
            (249, "249", "smb"),
            (1600, "1.6k", "enterprise"),
        ],
    },
}

INTENT_PHRASES: dict[str, list[str]] = {
    "demo_request": [
        "Could we schedule a 30-minute live product demo next week?",
        "Looking to book a walkthrough and sandbox trial for our operations team.",
        "We would like to evaluate your platform with a guided live tour.",
        "Please set up a technical demo for our engineering managers.",
    ],
    "pricing_quote": [
        "Please send volume pricing tiers and an annual quote for 80 seats.",
        "Can you provide a formal cost estimate and volume discount schedule?",
        "We are preparing an RFP and need licensing rates for annual billing.",
        "Requesting a written price proposal for a multi-year seat rollout.",
    ],
    "support_existing": [
        "We are an existing customer and our production webhook sync started failing with 502 errors.",
        "Existing account holder here: SSO login broke for our team after yesterday's rotation.",
        "Need technical support on our active subscription—our billing invoice PDF shows the wrong tax ID.",
        "Active customer experiencing API key expiration errors in our live workspace.",
    ],
    "partnership": [
        "We run a regional systems consultancy and want to become a certified reseller partner.",
        "Exploring a native technology integration and co-marketing partnership.",
        "Interested in your channel partner and agency referral program.",
        "Reaching out about an OEM integration alliance for our client base.",
    ],
    "general_inquiry": [
        "Researching industry vendors for next year's roadmap; can you share your security overview?",
        "Quick general question about where your compliance documentation is published.",
        "Analyst inquiry: looking for your latest public product release summary.",
        "General press question regarding your upcoming annual user conference dates.",
    ],
}


def _tier_from_count(count: int | None) -> str:
    if count is None:
        return "unknown"
    if count <= 49:
        return "startup"
    if count <= 249:
        return "smb"
    if count <= 999:
        return "mid_market"
    return "enterprise"


def _route_owner(intent: str, tier: str) -> str:
    if intent == "support_existing":
        return "support-team"
    if intent == "partnership":
        return "partner-team"
    if intent == "general_inquiry":
        return "inbound-sdr"
    if tier == "enterprise":
        return "enterprise-ae"
    if tier == "mid_market":
        return "mid-market-ae"
    if tier == "smb":
        return "smb-ae"
    return "inbound-sdr"


def _fmt_person_raw(first: str, last: str, prefix: str, suffix: str, style: int) -> tuple[str, str]:
    clean = f"{first} {last}"
    if style == 0:
        raw = f"{prefix} {clean}".strip() + (f", {suffix}" if suffix else "")
    elif style == 1:
        raw = f"{last}, {first}" + (f", {suffix}" if suffix else "")
    elif style == 2:
        raw = (f"{prefix} {clean}".strip() + (f" {suffix}" if suffix else "")).upper()
    else:
        raw = f'"{prefix} {clean}"'.strip() if prefix else f"**{clean}**"
        if suffix:
            raw = f"{prefix} {clean}, {suffix}".strip()
    return raw, clean


def _fmt_us_phone(area: str, suffix: str, style: int) -> tuple[str, str]:
    mid = "555"
    e164 = f"+1{area}{mid}{suffix}"
    if style == 0:
        raw = f"({area}) {mid}-{suffix}"
    elif style == 1:
        raw = f"{area}.{mid}.{suffix}"
    elif style == 2:
        raw = f"1-{area}-{mid}-{suffix}"
    elif style == 3:
        raw = f"+1 {area}-{mid}-{suffix} ext. 204"
    else:
        raw = f"{area}{mid}{suffix}"
    return raw, e164


def _make_email(first: str, last: str, domain: str, style: int) -> tuple[str, str]:
    f_ascii = (
        first.lower()
        .replace("í", "i")
        .replace("á", "a")
        .replace("é", "e")
        .replace("ł", "l")
        .replace("ń", "n")
        .replace("-", "")
    )
    l_ascii = (
        last.lower()
        .replace("á", "a")
        .replace("é", "e")
        .replace("í", "i")
        .replace("ł", "l")
        .replace("ń", "n")
        .replace("'", "")
        .replace("-", ".")
    )
    clean = f"{f_ascii[0]}.{l_ascii}@{domain}"
    if style == 0:
        return clean.upper(), clean
    if style == 1:
        return f"<{clean}>", clean
    if style == 2:
        return f"mailto:{clean}", clean
    return clean, clean


def _expected_record(
    contact_name: str,
    email: str,
    phone: str | None,
    company: str,
    tier: str,
    intent: str,
) -> dict[str, Any]:
    return {
        "contact_name": contact_name,
        "email": email,
        "phone": phone,
        "company": company,
        "company_size_tier": tier,
        "intent_category": intent,
        "routing_owner": _route_owner(intent, tier),
    }


def generate_cases(split: str, seed: int | None = None) -> list[dict[str, Any]]:
    if split not in POOLS:
        raise ValueError(f"Unknown split {split!r}; expected 'dev' or 'heldout'")
    pool = POOLS[split]
    rng = random.Random(pool["seed"] if seed is None else seed)

    people = list(pool["people"])
    companies = list(pool["companies"])
    areas = list(pool["us_area_codes"])
    suffixes = list(pool["phone_suffixes"])
    decoys = list(pool["decoy_people"])
    decoy_cos = list(pool["decoy_companies"])
    utms = list(pool["utm_campaigns"])

    cases: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Tier 1: 4 Realistic messy cases
    # ------------------------------------------------------------------
    # R1: Messy webform dump with honorific, formatted US phone, SMB demo
    p0 = people[0]
    c0 = companies[0]
    raw_name0, clean_name0 = _fmt_person_raw(p0[0], p0[1], p0[2] or "Mr.", p0[3], 0)
    raw_em0, clean_em0 = _make_email(p0[0], p0[1], c0[1], 0)
    raw_ph0, e164_0 = _fmt_us_phone(areas[0], suffixes[0], 0)
    inp_r1 = (
        f"=== INBOUND LEAD FORM #LF-4012 ===\n"
        f"Submitted At: 2026-10-14 09:22 UTC | Page: /request-demo\n"
        f"Full Name:   {raw_name0}  \n"
        f"Work Email:  {raw_em0}\n"
        f"Direct Phone: {raw_ph0}\n"
        f"Organization:  {c0[0]} \n"
        f"Company Size: 120 employees\n"
        f"Comments: Hi team! {INTENT_PHRASES['demo_request'][0]} Thanks!"
    )
    cases.append(
        {
            "id": f"{split}-realistic-01",
            "input": inp_r1,
            "expected": _expected_record(clean_name0, clean_em0, e164_0, c0[0], "smb", "demo_request"),
        }
    )

    # R2: Forwarded email digest with mailto, dot phone, mid_market pricing_quote
    p1 = people[1]
    c1 = companies[1]
    raw_name1, clean_name1 = _fmt_person_raw(p1[0], p1[1], p1[2], p1[3], 0)
    raw_em1, clean_em1 = _make_email(p1[0], p1[1], c1[1], 2)
    raw_ph1, e164_1 = _fmt_us_phone(areas[1], suffixes[1], 1)
    inp_r2 = (
        f"---------- Forwarded Lead Notice ----------\n"
        f"Subject: New Website Contact ({c1[0]})\n"
        f"Contact: {raw_name1}\n"
        f"Email: {raw_em1}\n"
        f"Tel: {raw_ph1}\n"
        f"Company: {c1[0]}\n"
        f"Team Headcount: approx. 450 staff\n"
        f"Message:\n"
        f"Hello, {INTENT_PHRASES['pricing_quote'][1]}\n"
        f"-- Automated Web Intake Router --"
    )
    cases.append(
        {
            "id": f"{split}-realistic-02",
            "input": inp_r2,
            "expected": _expected_record(clean_name1, clean_em1, e164_1, c1[0], "mid_market", "pricing_quote"),
        }
    )

    # R3: ALL-CAPS widget intake, omitted phone (null), enterprise general_inquiry
    p2 = people[2]
    c2 = companies[2]
    raw_name2, clean_name2 = _fmt_person_raw(p2[0], p2[1], p2[2] or "Dr.", p2[3] or "MBA", 2)
    raw_em2, clean_em2 = _make_email(p2[0], p2[1], c2[1], 1)
    inp_r3 = (
        f"WIDGET SUBMISSION | SOURCE: ORGANIC SEARCH\n"
        f"NAME: {raw_name2}\n"
        f"EMAIL: {raw_em2}\n"
        f"PHONE:   \n"
        f"COMPANY: {c2[0].upper()}\n"
        f"EMPLOYEES: ~1,500\n"
        f"NOTE: {INTENT_PHRASES['general_inquiry'][0]}"
    )
    cases.append(
        {
            "id": f"{split}-realistic-03",
            "input": inp_r3,
            "expected": _expected_record(clean_name2, clean_em2, None, c2[0], "enterprise", "general_inquiry"),
        }
    )

    # R4: Conversational email wrapper, partnership, startup
    p3 = people[3]
    c3 = companies[3]
    raw_name3, clean_name3 = _fmt_person_raw(p3[0], p3[1], p3[2], p3[3], 0)
    raw_em3, clean_em3 = _make_email(p3[0], p3[1], c3[1], 3)
    raw_ph3, e164_3 = _fmt_us_phone(areas[2], suffixes[2], 2)
    inp_r4 = (
        f"From: {raw_name3} <{clean_em3}>\n"
        f"Company: \"{c3[0]}\" (18 employees)\n"
        f"Phone: {raw_ph3}\n\n"
        f"Hey there! I'm reaching out from {c3[0]}. {INTENT_PHRASES['partnership'][0]}\n"
        f"Best,\n{p3[0]}"
    )
    cases.append(
        {
            "id": f"{split}-realistic-04",
            "input": inp_r4,
            "expected": _expected_record(clean_name3, clean_em3, e164_3, c3[0], "startup", "partnership"),
        }
    )

    # ------------------------------------------------------------------
    # Tier 2: 4 Harsher-than-realistic adversarial cases
    # ------------------------------------------------------------------
    # A1: Mid-message overrides/corrections crossing tier boundary + updating email & company
    p4 = people[4]
    c4_old = decoy_cos[0]
    c4_new = companies[4]
    raw_name4, clean_name4 = _fmt_person_raw(p4[0], p4[1], p4[2], p4[3], 0)
    _, old_em4 = _make_email(p4[0], p4[1], c4_old[1], 3)
    _, new_em4 = _make_email(p4[0], p4[1], c4_new[1], 3)
    raw_ph4, e164_4 = _fmt_us_phone(areas[3], suffixes[3], 0)
    ov_count_str = "1,100" if split == "dev" else "1,300"
    inp_a1 = (
        f"Lead Intake #8841\n"
        f"Name: {raw_name4}\n"
        f"Email: {old_em4}\n"
        f"Phone: {raw_ph4}\n"
        f"Company: {c4_old[0]}\n"
        f"Headcount: 35 employees\n"
        f"Inquiry: {INTENT_PHRASES['demo_request'][1]}\n"
        f"Update: actually change my email to {new_em4}, company to {c4_new[0]}, and team size to {ov_count_str} employees."
    )
    cases.append(
        {
            "id": f"{split}-adversarial-01",
            "input": inp_a1,
            "expected": _expected_record(clean_name4, new_em4, e164_4, c4_new[0], "enterprise", "demo_request"),
        }
    )

    # A2: Distractors, stale notes, CC'd rep, competitor size, requested seats != company headcount
    p5 = people[5]
    c5 = companies[5]
    dec_p = decoys[0]
    dec_c = decoy_cos[1]
    raw_name5, clean_name5 = _fmt_person_raw(p5[0], p5[1], p5[2], p5[3], 0)
    raw_em5, clean_em5 = _make_email(p5[0], p5[1], c5[1], 3)
    raw_ph5, e164_5 = _fmt_us_phone(areas[4], suffixes[4], 4)
    inp_a2 = (
        f"CRM Sync Notice | Routing Audit Trail\n"
        f"Prior 2023 Closed Note: {dec_p[0]} {dec_p[1]} ({dec_p[2]}) logged a call with {dec_c[0]} (4,000 employees).\n"
        f"---\n"
        f"Lead Contact: {raw_name5}\n"
        f"Lead Email: {raw_em5}\n"
        f"Lead Phone: {raw_ph5}\n"
        f"Lead Company: {c5[0]}\n"
        f"Company Headcount: 32 employees\n"
        f"Notes: Migrating off {dec_c[0]} and requesting a quote for 650 client portal seats."
    )
    cases.append(
        {
            "id": f"{split}-adversarial-02",
            "input": inp_a2,
            "expected": _expected_record(clean_name5, clean_em5, e164_5, c5[0], "startup", "pricing_quote"),
        }
    )

    # A3: Boundary values (Unicode name + prefix/suffix + exact tier threshold or 0 + empty optional phone)
    p_uni = people[11]  # Unicode accented/special person
    c6 = companies[6]
    b_count, b_text, b_tier = pool["boundary_counts"][0]  # 49 (dev) or 50 (heldout)
    raw_name6, clean_name6 = _fmt_person_raw(p_uni[0], p_uni[1], p_uni[2], p_uni[3], 0)
    raw_em6, clean_em6 = _make_email(p_uni[0], p_uni[1], c6[1], 0)
    inp_a3 = (
        f"Enterprise Portal Lead\n"
        f"Submitter: {raw_name6}\n"
        f"Email: {raw_em6}\n"
        f"Phone: N/A\n"
        f"Company: {c6[0]}\n"
        f"Employees: {b_text}\n"
        f"Request: {INTENT_PHRASES['pricing_quote'][2]}"
    )
    cases.append(
        {
            "id": f"{split}-adversarial-03",
            "input": inp_a3,
            "expected": _expected_record(clean_name6, clean_em6, None, c6[0], b_tier, "pricing_quote"),
        }
    )

    # A4: Multi-intent priority tie (support_existing wins over demo/pricing) + k suffix + int'l phone + ext
    p7 = people[7]
    c7 = companies[7]
    raw_name7, clean_name7 = _fmt_person_raw(p7[0], p7[1], "Mr.", "CPA", 1)  # Last, First, suffix -> Owen McAllister
    raw_em7, clean_em7 = _make_email(p7[0], p7[1], c7[1], 3)
    intl_raw, intl_e164 = pool["intl_phones"][0]
    _, k_text, k_tier = pool["boundary_counts"][3]  # 1.25k (dev) or 1.4k (heldout) -> enterprise
    inp_a4 = (
        f"Inbound Support & Sales Form\n"
        f"Contact Name: {raw_name7}\n"
        f"Email: {raw_em7}\n"
        f"Phone: {intl_raw} ext. 305\n"
        f"Organization: {c7[0]}\n"
        f"Staff Count: {k_text} employees\n"
        f"Message: Originally wanted pricing for another team, but right now we are an existing customer and our production webhook sync started failing with 502 errors."
    )
    cases.append(
        {
            "id": f"{split}-adversarial-04",
            "input": inp_a4,
            "expected": _expected_record(clean_name7, clean_em7, intl_e164, c7[0], k_tier, "support_existing"),
        }
    )

    # ------------------------------------------------------------------
    # Tier 3: 4 Seeded randomized compositional stress cases
    # ------------------------------------------------------------------
    stress_scenarios: list[tuple[int, int, str, Any]] = [
        # (person_idx, company_idx, intent, count_spec)
        (6, 8, "demo_request", ("unknown", "unknown", "unknown")),
        (8, 9, "partnership", (220, "50-220", "smb")),
        (9, 10, "general_inquiry", pool["boundary_counts"][1]),  # 0 boundary -> startup
        (10, 11, "pricing_quote", pool["boundary_counts"][2]),  # 250 or 249 boundary
    ]

    for idx, (p_idx, c_idx, intent, (_cnt_val, cnt_text, exp_tier)) in enumerate(stress_scenarios, start=1):
        pers = people[p_idx]
        comp = companies[c_idx]
        name_style = rng.choice([0, 1, 2, 3])
        raw_name, clean_name = _fmt_person_raw(pers[0], pers[1], pers[2], pers[3], name_style)
        em_style = rng.choice([0, 1, 2, 3])
        raw_em, clean_em = _make_email(pers[0], pers[1], comp[1], em_style)

        include_phone = idx in {1, 2, 4}
        if include_phone:
            if idx == 4:
                raw_ph, exp_ph = pool["intl_phones"][1]
            else:
                ph_style = rng.choice([0, 1, 2, 3, 4])
                raw_ph, exp_ph = _fmt_us_phone(areas[4 + idx], suffixes[8 + idx], ph_style)
        else:
            raw_ph = rng.choice(["[none provided]", "none", "—"])
            exp_ph = None

        comp_raw = f'"{comp[0]}"' if rng.random() < 0.5 else comp[0].lower()
        msg_phrase = rng.choice(INTENT_PHRASES[intent])
        utm = rng.choice(utms)
        form_id = f"LF-{rng.randint(5000, 9999)}"
        sep = rng.choice([": ", " = ", " -> "])

        field_lines = [
            f"Name{sep}{raw_name}",
            f"Email{sep}{raw_em}",
            f"Phone{sep}{raw_ph}",
            f"Company{sep}{comp_raw}",
            f"Headcount{sep}{cnt_text if cnt_text != 'unknown' else rng.choice(['unspecified', 'N/A', 'unknown'])}",
        ]
        rng.shuffle(field_lines)

        wrapper_kind = idx % 3
        if wrapper_kind == 1:
            # Slack webhook noise wrapper
            header = f"[SLACK #inbound-leads] form_id={form_id} utm_campaign={utm}"
            bullets = "\n".join(f"- **{ln.split(sep, 1)[0]}**: {ln.split(sep, 1)[1]}" for ln in field_lines)
            body = f"{header}\n{bullets}\n- **Message**: {msg_phrase}"
        elif wrapper_kind == 2:
            # Log/pipe noise wrapper
            noise_top = f"ts=2026-10-{10 + idx}T14:0{idx}:11Z | form={form_id} | utm={utm} | locale=en-US"
            body = f"{noise_top}\n" + "\n".join(field_lines) + f"\nInquiry{sep}{msg_phrase}"
        else:
            # Multi-line email digest wrapper with optional late override on phone/count
            body = (
                f"X-Intake-ID: {form_id}\n"
                f"Campaign: {utm}\n"
                + "\n".join(field_lines)
                + f"\nBody: {msg_phrase}"
            )

        # In stress-04, also inject an explicit Correction line updating email/company or headcount randomly!
        if idx == 4:
            alt_comp = decoy_cos[2]
            raw_old_comp = alt_comp[0]
            # Put stale company in main body, then override back to comp[0] so target matches comp[0]!
            body = body.replace(comp_raw, raw_old_comp, 1) if comp_raw in body else body
            body += f"\nCorrection: company is {comp[0]}."

        cases.append(
            {
                "id": f"{split}-stress-{idx:02d}",
                "input": body,
                "expected": _expected_record(clean_name, clean_em, exp_ph, comp[0], exp_tier, intent),
            }
        )

    return cases


def write_splits() -> tuple[Path, Path]:
    evals_dir = SKILL_DIR / "evals"
    evals_dir.mkdir(parents=True, exist_ok=True)
    dev_path = evals_dir / "dev.jsonl"
    heldout_path = evals_dir / "heldout.jsonl"

    dev_cases = generate_cases("dev")
    heldout_cases = generate_cases("heldout")

    dev_path.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in dev_cases) + "\n", encoding="utf-8")
    heldout_path.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in heldout_cases) + "\n", encoding="utf-8")
    return dev_path, heldout_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate dev and heldout JSONL splits for crm-lead-qualify.")
    ap.add_argument("--write", action="store_true", help="Write dev.jsonl and heldout.jsonl")
    args = ap.parse_args()
    if not args.write:
        ap.error("Pass --write to generate evals/dev.jsonl and evals/heldout.jsonl")
    dev_path, heldout_path = write_splits()
    print(f"Wrote {dev_path} (12 cases) and {heldout_path} (12 cases).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
