#!/usr/bin/env python3
"""Deterministic held-out case generator for hr-resume-rubric-score.

Sixteen realistic screening packets (job posting, weighted rubric, resume, application) are
built from source records. `expected` is computed from those records with decimal.Decimal
arithmetic here, never by importing or running the skill: the renderer, the checker, and this
generator each derive the numbers on their own.

Usage:
    python3 scripts/eval_generators/hr-resume-rubric-score.py
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "hr-resume-rubric-score" / "evals" / "heldout.jsonl"
AUTHORIZED = "Authorized without sponsorship"
SPONSORED = "Requires sponsorship now or in the future"
CENT = Decimal("0.01")


def crit(cid: str, weight: int, mandatory: bool, kind: str, detail: str) -> dict:
    """kind: years | certs | auth | skill (detail names the skill)."""
    return {
        "id": cid,
        "weight": weight,
        "mandatory": mandatory,
        "kind": kind,
        "detail": detail,
    }


def skill_rule(name: str) -> str:
    return f"Demonstrates {name} experience"


def rule_text(item: dict) -> str:
    if item["kind"] == "years":
        return "Meets the minimum years of experience requirement"
    if item["kind"] == "certs":
        return "Holds a listed preferred certification"
    if item["kind"] == "auth":
        return "Is authorized to work in the United States without sponsorship"
    return skill_rule(item["detail"])


CASES: list[dict] = [
    {
        "id": "heldout-01",
        "req": {
            "requisition": "REQ-6118",
            "title": "Civil Engineer, Water Resources",
            "min_years": 6,
            "required_skills": ["AutoCAD Civil 3D", "HEC-RAS", "Stormwater modeling"],
            "preferred_certs": ["PE license", "CFM"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "AutoCAD Civil 3D"),
            crit("C3", 20, False, "skill", "HEC-RAS"),
            crit("C4", 15, False, "certs", ""),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["AutoCAD Civil 3D", "HEC-RAS", "Stormwater modeling"],
        "have_certs": ["PE license", "CFM"],
        "resume": """Ingrid Halvorsen
Denver, CO | ingrid.halvorsen@example.com | (303) 555-0124

PROFILE
Water resources engineer on municipal drainage and floodplain projects.

CORE SKILLS
AutoCAD Civil 3D, HEC-RAS, Stormwater modeling, SWMM, construction documents

EXPERIENCE
Project Engineer, Front Range Water Group (2018 - present)
- Led stormwater modeling for 14 municipal detention projects in HEC-RAS and SWMM.
- Produce grading and drainage plans in AutoCAD Civil 3D for permit submittals.
- Manage the floodplain permit package and respond to city review comments.

Design Engineer, Basin Consulting (2016 - 2018)
- Culvert sizing, hydrology, and construction observation.

LICENSES AND CERTIFICATIONS
PE license, Colorado (2021)
CFM (2022)""",
        "app": {"years": 8, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-02",
        "req": {
            "requisition": "REQ-4720",
            "title": "Dental Hygienist",
            "min_years": 2,
            "required_skills": ["Dentrix", "Local anesthesia", "Digital x-rays"],
            "preferred_certs": [
                "Local Anesthesia Certificate",
                "CPR for Healthcare Providers",
            ],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "Dentrix"),
            crit("C3", 25, False, "skill", "Local anesthesia"),
            crit("C4", 10, False, "certs", ""),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["Dentrix", "Local anesthesia", "Digital x-rays"],
        "have_certs": ["Local Anesthesia Certificate"],
        "resume": """Mateo Salazar
Albuquerque, NM | mateo.salazar@example.com | (505) 555-0192

SUMMARY
Dental hygienist in a two-chair general practice, Spanish and English.

SKILLS
Dentrix, Local anesthesia, Digital x-rays, Sealants, Perio charting

EXPERIENCE
Dental Hygienist, Sandia Family Dental (2024 - present)
- See 9 to 11 patients a day, prophy and perio maintenance, Dentrix charting.
- Administer local anesthesia under the supervising dentist's order.
- Take and mount digital x-rays for every new patient.

Dental Assistant, Sandia Family Dental (2023 - 2024)
- Chairside assist and sterilization.

CERTIFICATIONS
Local Anesthesia Certificate (2024)
CPR for Healthcare Providers (2023)""",
        "app": {"years": 1, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-03",
        "req": {
            "requisition": "REQ-7233",
            "title": "Medical Billing Specialist",
            "min_years": 3,
            "required_skills": ["Excel", "Epic", "Claims clearinghouse"],
            "preferred_certs": ["CPC", "CPB"],
        },
        "rubric": [
            crit("C1", 40, True, "years", ""),
            crit("C2", 30, True, "skill", "Epic"),
            crit("C3", 20, False, "skill", "Claims clearinghouse"),
            crit("C4", 10, False, "certs", ""),
        ],
        "have_skills": ["Excel", "Epic", "Claims clearinghouse"],
        "have_certs": [],
        "resume": """Chidi Nwoba
Houston, TX | chidi.nwoba@example.com | (713) 555-0155

SUMMARY
Billing specialist for a 22-provider orthopedic group, denials and appeals owner.

SKILLS
Excel, Epic (Resolute PB), Claims clearinghouse, CPT and ICD-10 coding, denial appeals

EXPERIENCE
Billing Specialist, Gulf Coast Orthopedics (2019 - present)
- Work 60 to 90 denied claims a week through the claims clearinghouse.
- Post payments and adjustments in Epic Resolute Professional Billing.
- Reconcile the monthly payer remittance report in Excel.

Patient Account Representative, Gulf Coast Orthopedics (2018 - 2019)
- Insurance verification and prior authorizations.

EDUCATION
A.A.S. Health Information Management, Houston Community College""",
        "app": {"years": 6, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-04",
        "req": {
            "requisition": "REQ-8141",
            "title": "Network Engineer, Data Center",
            "min_years": 4,
            "required_skills": ["BGP", "Cisco IOS", "Wireshark"],
            "preferred_certs": ["CCNP", "JNCIS"],
        },
        "rubric": [
            crit("C1", 25, True, "years", ""),
            crit("C2", 25, True, "skill", "BGP"),
            crit("C3", 20, False, "skill", "Wireshark"),
            crit("C4", 20, False, "skill", "Cisco IOS"),
            crit("C5", 10, False, "certs", ""),
        ],
        "have_skills": ["BGP", "Cisco IOS", "Wireshark"],
        "have_certs": ["CCNP"],
        "resume": """Hannah Zeller
Raleigh, NC | hannah.zeller@example.com | (919) 555-0163

SUMMARY
Network engineer for a 40-rack data center and 60 branch sites.

SKILLS
BGP, Cisco IOS, Wireshark, OSPF, MPLS, Ansible

EXPERIENCE
Network Engineer, Piedmont Data Systems (2021 - present)
- Own BGP peering and route policy for two transit providers and 40 branch sites.
- Standardize Cisco IOS configurations through Ansible playbooks.
- Debug latency and packet loss incidents in Wireshark captures.

NOC Technician, Piedmont Data Systems (2020 - 2021)
- Tier 1 escalation, circuit turn-up, change tickets.

CERTIFICATIONS
CCNP Enterprise (2023)""",
        "app": {"years": 4, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-05",
        "req": {
            "requisition": "REQ-3388",
            "title": "Sous Chef, Hotel Kitchen",
            "min_years": 5,
            "required_skills": ["Menu costing", "HACCP", "Inventory"],
            "preferred_certs": ["ServSafe Manager", "Culinary degree"],
        },
        "rubric": [
            crit("C1", 25, True, "years", ""),
            crit("C2", 25, True, "skill", "Menu costing"),
            crit("C3", 20, False, "skill", "HACCP"),
            crit("C4", 20, False, "skill", "Inventory"),
            crit("C5", 10, False, "certs", ""),
        ],
        "have_skills": ["Menu costing", "HACCP", "Inventory"],
        "have_certs": ["ServSafe Manager"],
        "resume": """Omar Haddad
New Orleans, LA | omar.haddad@example.com | (504) 555-0181

SUMMARY
Sous chef for a 180-seat hotel restaurant and 1,200-guest banquet program.

SKILLS
Menu costing, HACCP, Inventory, Banquet production, Saute, Butchery

EXPERIENCE
Sous Chef, Maison Lafitte Hotel (2019 - present)
- Run the line for dinner service and cost every seasonal menu change.
- Keep the HACCP logs, cooling records, and weekly sanitation walkthroughs.
- Count and order inventory twice a week in the chef's purchasing sheet.

Line Cook, Maison Lafitte Hotel (2017 - 2019)
- Garde manger and saute during banquet events up to 600 covers.

CERTIFICATIONS
ServSafe Manager (2020)""",
        "app": {"years": 9, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-06",
        "req": {
            "requisition": "REQ-5562",
            "title": "Quality Inspector, Machining",
            "min_years": 2,
            "required_skills": ["Calipers", "GD&T", "CMM"],
            "preferred_certs": ["ASQ CQI", "NIMS Inspection"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "CMM"),
            crit("C3", 20, False, "skill", "GD&T"),
            crit("C4", 15, False, "skill", "Calipers"),
            crit("C5", 10, False, "certs", ""),
        ],
        "have_skills": ["Calipers", "GD&T", "CMM"],
        "have_certs": ["ASQ CQI"],
        "resume": """Grace Lindgren
Rockford, IL | grace.lindgren@example.com | (815) 555-0147

SUMMARY
Incoming and in-process inspector on aerospace machined parts.

SKILLS
Calipers, GD&T, CMM (Zeiss CALYPSO), micrometers, first article inspection

EXPERIENCE
Quality Inspector, Prairie Aero Machining (2022 - present)
- Inspect first articles and production runs against GD&T callouts on the drawing.
- Program and run the CMM for true position and profile checks.
- Log nonconformances and hold material in quarantine.

Machine Operator, Prairie Aero Machining (2021 - 2022)
- Ran two CNC mills and checked parts with calipers and micrometers.

CERTIFICATIONS
ASQ CQI (2024)""",
        "app": {"years": 3, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-07",
        "req": {
            "requisition": "REQ-9014",
            "title": "HR Generalist",
            "min_years": 3,
            "required_skills": ["Workday", "FMLA", "Onboarding"],
            "preferred_certs": ["SHRM-CP", "PHR"],
        },
        "rubric": [
            crit("C1", 20, True, "years", ""),
            crit("C2", 25, True, "skill", "Workday"),
            crit("C3", 20, False, "skill", "FMLA"),
            crit("C4", 20, False, "certs", ""),
            crit("C5", 15, False, "skill", "Onboarding"),
        ],
        "have_skills": ["Workday", "FMLA", "Onboarding"],
        "have_certs": ["SHRM-CP"],
        "resume": """Victor Okonkwo
Atlanta, GA | victor.okonkwo@example.com | (404) 555-0139

SUMMARY
HR generalist supporting 340 employees across three sites.

SKILLS
Workday, FMLA, Onboarding, Employee relations, Leave administration, Reporting

EXPERIENCE
HR Generalist, Peachtree Logistics (2020 - present)
- Administer FMLA and short-term disability leaves for 340 employees.
- Run new hire onboarding in Workday: requisition to first paycheck.
- Handle employee relations cases with the site directors and counsel.

HR Coordinator, Peachtree Logistics (2019 - 2020)
- I-9 re-verification, job postings, interview scheduling.

LICENSES
SHRM-CP (2021)""",
        "app": {"years": 7, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-08",
        "req": {
            "requisition": "REQ-2299",
            "title": "PLC Technician, Packaging",
            "min_years": 4,
            "required_skills": ["Allen-Bradley", "Ladder logic", "VFD"],
            "preferred_certs": ["Rockwell Certification", "NEC knowledge"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "Allen-Bradley"),
            crit("C3", 20, False, "skill", "Ladder logic"),
            crit("C4", 15, False, "skill", "VFD"),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["Allen-Bradley", "Ladder logic", "VFD"],
        "have_certs": [],
        "resume": """Sofia Marchetti
Allentown, PA | sofia.marchetti@example.com | (610) 555-0170

SUMMARY
Maintenance technician on four packaging lines, electrical and controls focus.

SKILLS
Allen-Bradley, Ladder logic, VFD, PanelView, Multimeter, Lockout tagout

EXPERIENCE
Maintenance Technician, Keystone Packaging (2023 - present)
- Troubleshoot Allen-Bradley SLC and CompactLogix faults on four lines.
- Read and edit ladder logic to add photo-eye and jam-clear logic.
- Replace and parameterize VFDs on conveyors.

Electrical Apprentice, Keystone Packaging (2022 - 2023)
- Conduit, motor starters, panel wiring.

EDUCATION
Certificate, Industrial Electricity, Lehigh Career Institute""",
        "app": {"years": 2, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-09",
        "req": {
            "requisition": "REQ-6647",
            "title": "Pharmacy Technician, Retail",
            "min_years": 1,
            "required_skills": ["QS1", "Prior authorization", "Inventory"],
            "preferred_certs": ["PTCB", "Immunization Certificate"],
        },
        "rubric": [
            crit("C1", 35, True, "years", ""),
            crit("C2", 25, True, "skill", "QS1"),
            crit("C3", 20, False, "skill", "Prior authorization"),
            crit("C4", 20, False, "certs", ""),
        ],
        "have_skills": ["QS1", "Inventory"],
        "have_certs": [],
        "resume": """Jamal Whitfield
Detroit, MI | jamal.whitfield@example.com | (313) 555-0128

SUMMARY
Retail pharmacy technician handling 400 prescriptions a day.

SKILLS
QS1, Inventory, Insurance adjudication, Compounding basics, Will-call

EXPERIENCE
Pharmacy Technician, Woodward Pharmacy (2021 - present)
- Fill and adjudicate 400 prescriptions a day in QS1.
- Answer plan rejects at the register and hand off complex cases to the pharmacist.
- Order and reconcile inventory weekly, including controlled substance counts.

Clerk, Woodward Pharmacy (2020 - 2021)
- Front register and will-call pickup.

EDUCATION
Some college, Wayne County Community College""",
        "app": {"years": 4, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-10",
        "req": {
            "requisition": "REQ-5501",
            "title": "SOC Analyst, Tier 2",
            "min_years": 2,
            "required_skills": ["Splunk", "SIEM tuning", "Incident response"],
            "preferred_certs": ["Security+", "GCIH"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "Splunk"),
            crit("C3", 20, False, "skill", "Incident response"),
            crit("C4", 15, False, "skill", "SIEM tuning"),
            crit("C5", 10, False, "certs", ""),
        ],
        "have_skills": ["SIEM tuning", "Incident response"],
        "have_certs": ["Security+"],
        "resume": """Naomi Oyelaran
Arlington, VA | naomi.oyelaran@example.com | (703) 555-0119

SUMMARY
Tier 2 analyst on a 24/7 security operations floor.

SKILLS
Elastic Security, SIEM tuning, Incident response, EDR triage, Phishing analysis, MITRE ATT&CK

EXPERIENCE
SOC Analyst, Meridian Defense Services (2022 - present)
- Lead incident response for phishing, credential stuffing, and lateral movement cases.
- Tune Elastic Security detection rules to cut false positives by 38 percent.
- Write the shift handoff and post-incident timeline for every P1.

SOC Analyst Tier 1, Meridian Defense Services (2021 - 2022)
- Alert triage, ticket hygiene, escalation.

CERTIFICATIONS
Security+ (2022)""",
        "app": {"years": 5, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-11",
        "req": {
            "requisition": "REQ-3306",
            "title": "Litigation Paralegal",
            "min_years": 4,
            "required_skills": ["E-discovery", "Cite checking", "Relativity"],
            "preferred_certs": ["CP", "Relativity Certified User"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "E-discovery"),
            crit("C3", 20, False, "skill", "Relativity"),
            crit("C4", 15, False, "skill", "Cite checking"),
            crit("C5", 10, False, "certs", ""),
        ],
        "have_skills": ["E-discovery"],
        "have_certs": [],
        "resume": """Piotr Kowalczyk
Chicago, IL | piotr.kowalczyk@example.com | (312) 555-0158

SUMMARY
Paralegal on commercial litigation matters with 6 to 12 month discovery timelines.

SKILLS
E-discovery, Everlaw, deposition prep, exhibit binders, witness coordination

EXPERIENCE
Senior Paralegal, Halloran and Vance LLP (2019 - present)
- Manage E-discovery collections and review workflows in Everlaw.
- Assemble exhibit binders and coordinate document production deadlines.
- Prep witnesses and binders for 40 plus depositions.

Paralegal, Cook County Public Defender (2017 - 2019)
- Case file management and trial binders.

EDUCATION
B.A. Political Science, Loyola University Chicago""",
        "app": {"years": 6, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-12",
        "req": {
            "requisition": "REQ-7788",
            "title": "Land Surveyor",
            "min_years": 5,
            "required_skills": ["Trimble", "Boundary surveys", "Topographic mapping"],
            "preferred_certs": ["LSIT", "PLS"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "Trimble"),
            crit("C3", 20, False, "skill", "Boundary surveys"),
            crit("C4", 15, False, "certs", ""),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["Trimble", "Boundary surveys", "Topographic mapping"],
        "have_certs": ["LSIT"],
        "resume": """Lena Bergstrom
Madison, WI | lena.bergstrom@example.com | (608) 555-0134

SUMMARY
Field and office surveyor for residential plat and municipal work.

SKILLS
Trimble, Boundary surveys, Topographic mapping, GNSS, AutoCAD, deed research

EXPERIENCE
Surveyor, Lakeshore Surveying (2019 - present)
- Run Trimble GNSS and total station crews for boundary surveys and plats.
- Prepare topographic mapping and tree location plans for site engineers.
- Research deeds and plats at the county register of deeds.

Instrument Operator, Lakeshore Surveying (2017 - 2019)
- Rod, instrument, and field notes.

LICENSES
LSIT, Wisconsin (2021)""",
        "app": {"years": 5, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-13",
        "req": {
            "requisition": "REQ-8842",
            "title": "CNC Machinist, Second Shift",
            "min_years": 3,
            "required_skills": ["CNC lathe", "Mastercam", "Blueprint reading"],
            "preferred_certs": ["NIMS Machining", "Lean Six Sigma Green Belt"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "CNC lathe"),
            crit("C3", 20, False, "skill", "Mastercam"),
            crit("C4", 20, False, "skill", "Blueprint reading"),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["CNC lathe", "Mastercam", "Blueprint reading"],
        "have_certs": [],
        "resume": """Desmond Achebe
Cleveland, OH | desmond.achebe@example.com | (216) 555-0166

SUMMARY
Machinist running turning centers for hydraulic valve bodies.

SKILLS
CNC lathe, Mastercam, Blueprint reading, G-code, micrometers, thread gauges

EXPERIENCE
CNC Machinist, Erie Hydraulics (2020 - present)
- Set up and run Okuma lathes to plus or minus 0.0005 inch.
- Program new parts in Mastercam and prove out the first article.
- Read hydraulic valve body prints, including GD&T callouts.

Machine Operator, Erie Hydraulics (2018 - 2020)
- Manual lathe and mill, deburr, inspection.

EDUCATION
Certificate, Precision Machining, Cuyahoga Community College""",
        "app": {"years": 6, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-14",
        "req": {
            "requisition": "REQ-1177",
            "title": "Front Desk Manager, Boutique Hotel",
            "min_years": 2,
            "required_skills": ["Opera PMS", "Night audit", "Upselling"],
            "preferred_certs": ["Hospitality Management Certificate", "CPR"],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "Opera PMS"),
            crit("C3", 20, False, "skill", "Upselling"),
            crit("C4", 15, False, "skill", "Night audit"),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["Opera PMS", "Night audit", "Upselling"],
        "have_certs": [],
        "resume": """Rosa Delgado
Miami, FL | rosa.delgado@example.com | (305) 555-0129

SUMMARY
Front office lead at a 96-room boutique property on the beach.

SKILLS
Opera PMS, Night audit, Upselling, Group blocks, Guest recovery, Scheduling

EXPERIENCE
Front Desk Manager, Casa Marina Boutique Hotel (2022 - present)
- Supervise 11 agents across three shifts and own the daily Opera PMS close.
- Run the night audit rotation and reconcile the city ledger.
- Train the team on upselling suites and late checkout packages.

Front Desk Agent, Casa Marina Boutique Hotel (2021 - 2022)
- Check-in, reservations, guest requests.

EDUCATION
A.S. Hospitality Management, Miami Dade College""",
        "app": {"years": 4, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-15",
        "req": {
            "requisition": "REQ-4470",
            "title": "Research Associate, Cell Biology",
            "min_years": 3,
            "required_skills": ["Cell culture", "Western blot", "ELN"],
            "preferred_certs": ["BSL-2 training", "IACUC training"],
        },
        "rubric": [
            crit("C1", 25, True, "years", ""),
            crit("C2", 25, True, "skill", "Cell culture"),
            crit("C3", 20, False, "skill", "Western blot"),
            crit("C4", 15, False, "certs", ""),
            crit("C5", 15, False, "auth", ""),
        ],
        "have_skills": ["Cell culture", "Western blot", "ELN"],
        "have_certs": ["BSL-2 training"],
        "resume": """Camille Rousseau
Boston, MA | camille.rousseau@example.com | (617) 555-0186

SUMMARY
Research associate in an academic cancer biology lab.

SKILLS
Cell culture, Western blot, ELN, qPCR, flow cytometry, mouse colony records

EXPERIENCE
Research Associate, Brigham Research Institute (2022 - present)
- Maintain six mammalian cell lines and run weekly passage records.
- Run Western blots and qPCR for the CRISPR validation project.
- Keep every experiment in the lab ELN with linked protocols.

Research Technician, Brigham Research Institute (2021 - 2022)
- Media prep, inventory, autoclave.

EDUCATION
B.S. Biology, Boston University""",
        "app": {"years": 3, "auth": AUTHORIZED},
    },
    {
        "id": "heldout-16",
        "req": {
            "requisition": "REQ-9923",
            "title": "Logistics Dispatcher",
            "min_years": 2,
            "required_skills": ["TMS", "Route optimization", "DOT hours"],
            "preferred_certs": [
                "Certified Transportation Professional",
                "Hazmat training",
            ],
        },
        "rubric": [
            crit("C1", 30, True, "years", ""),
            crit("C2", 25, True, "skill", "TMS"),
            crit("C3", 20, False, "skill", "Route optimization"),
            crit("C4", 15, False, "skill", "DOT hours"),
            crit("C5", 10, False, "auth", ""),
        ],
        "have_skills": ["TMS", "DOT hours"],
        "have_certs": [],
        "resume": """Yusuf Karim
Columbus, IN | yusuf.karim@example.com | (812) 555-0193

SUMMARY
Night dispatcher for 38 drivers on regional dry van lanes.

SKILLS
TMS, DOT hours, driver scheduling, customer portals, load boards

EXPERIENCE
Dispatcher, Hoosier Line Freight (2021 - present)
- Assign 38 drivers nightly in the TMS and cover gaps with load boards.
- Track DOT hours and flag drivers before they run out of clock.
- Update customers in three shipper portals and resolve detention disputes.

Yard Coordinator, Hoosier Line Freight (2020 - 2021)
- Trailer moves, seal checks, paperwork.

EDUCATION
Some college, Ivy Tech Community College""",
        "app": {"years": 5, "auth": SPONSORED},
    },
]


def render_input(case: dict) -> str:
    req = case["req"]
    lines = [
        "JOB POSTING",
        f"Requisition: {req['requisition']}",
        f"Title: {req['title']}",
        f"Minimum years of experience: {req['min_years']}",
        f"Required skills: {'; '.join(req['required_skills'])}",
        f"Preferred certifications: {'; '.join(req['preferred_certs'])}",
        "Work authorization: must be authorized to work in the United States without sponsorship",
        "",
        "SCORING RUBRIC",
    ]
    for item in case["rubric"]:
        flag = "yes" if item["mandatory"] else "no"
        lines.append(
            f"{item['id']} | weight={item['weight']} | mandatory={flag} | {rule_text(item)}"
        )
    lines.extend(
        [
            "",
            "RESUME",
            case["resume"],
            "",
            "APPLICATION",
            f"Total years of experience: {case['app']['years']}",
            f"Work authorization: {case['app']['auth']}",
        ]
    )
    return "\n".join(lines)


def evidence_for(item: dict, case: dict, cert_hit: str | None) -> tuple[bool, str]:
    app = case["app"]
    if item["kind"] == "years":
        met = app["years"] >= case["req"]["min_years"]
        return met, f"Total years of experience: {app['years']}"
    if item["kind"] == "certs":
        return cert_hit is not None, cert_hit or ""
    if item["kind"] == "auth":
        met = app["auth"] == AUTHORIZED
        return met, f"Work authorization: {app['auth']}" if met else ""
    skill = item["detail"]
    met = skill in case["have_skills"]
    return met, skill if met else ""


def build_expected(case: dict) -> dict:
    req, app, resume = case["req"], case["app"], case["resume"]
    cert_hit = next(
        (c for c in req["preferred_certs"] if c in case["have_certs"] and c in resume),
        None,
    )
    scores: dict[str, dict] = {}
    for item in case["rubric"]:
        met, evidence = evidence_for(item, case, cert_hit)
        scores[item["id"]] = {
            "weight": item["weight"],
            "mandatory": item["mandatory"],
            "met": bool(met),
            "evidence": evidence,
        }
    score = sum(entry["weight"] for entry in scores.values() if entry["met"])
    max_score = sum(entry["weight"] for entry in scores.values())
    percentage = (Decimal(score) * 100 / Decimal(max_score)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    gate = all(entry["met"] for entry in scores.values() if entry["mandatory"])
    if not gate or percentage < Decimal("50"):
        recommendation = "reject"
    elif percentage < Decimal("70"):
        recommendation = "hold"
    else:
        recommendation = "advance"
    return {
        "candidate_name": resume.splitlines()[0].split(",")[0].strip(),
        "years_experience": app["years"],
        "required_skills_found": [s for s in req["required_skills"] if s in resume],
        "certifications_found": [c for c in req["preferred_certs"] if c in resume],
        "work_auth": app["auth"] == AUTHORIZED,
        "rubric_scores": scores,
        "score": score,
        "max_score": max_score,
        "percentage": float(percentage),
        "mandatory_gate_passed": gate,
        "recommendation": recommendation,
    }


def validate(case: dict, text: str, expected: dict) -> None:
    """Self-checks that every answer is grounded in this case's own text."""
    flat = " ".join(text.split())
    assert expected["candidate_name"] in flat, (case["id"], "name not in text")
    assert f"Total years of experience: {expected['years_experience']}" in flat, (
        case["id"],
        "years not in text",
    )
    for skill in expected["required_skills_found"]:
        assert skill in text, (case["id"], skill)
    for cert in expected["certifications_found"]:
        assert cert in text, (case["id"], cert)
    for cid, entry in expected["rubric_scores"].items():
        if entry["met"]:
            assert entry["evidence"] and " ".join(entry["evidence"].split()) in flat, (
                case["id"],
                cid,
            )
        if entry["mandatory"]:
            assert any(line.startswith(cid + " |") for line in text.splitlines()), (
                case["id"],
                cid,
            )
    assert expected["max_score"] == sum(item["weight"] for item in case["rubric"]), (
        case["id"]
    )
    mandatory_ids = {item["id"] for item in case["rubric"] if item["mandatory"]}
    assert mandatory_ids, case["id"]
    assert len({item["id"] for item in case["rubric"]}) == len(case["rubric"]), case[
        "id"
    ]


def main() -> int:
    rows = []
    for case in CASES:
        text = render_input(case)
        expected = build_expected(case)
        validate(case, text, expected)
        rows.append({"id": case["id"], "input": text, "expected": expected})
        print(
            f"{case['id']}  {expected['score']:>3}/{expected['max_score']:<3} "
            f"pct={expected['percentage']:<6} gate={str(expected['mandatory_gate_passed']):<5} -> {expected['recommendation']}"
        )
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    assert len(rows) >= 15, "held-out split needs at least 15 cases"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} held-out cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
