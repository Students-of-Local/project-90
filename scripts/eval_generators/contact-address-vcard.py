#!/usr/bin/env python3
"""Deterministic eval generator for contact-address-vcard.

Each record holds the canonical contact facts a careful human reads off one real-world
block (signature, vendor card, CRM lead, shipping address). `raw` holds the spellings
the block actually prints when they differ from the canonical form (country names,
lowercase postals, all-caps email, "Ste" for "Suite"). The generator builds the messy
input text, the reference card, and the expected card (contact, address, vCard lines)
from the record alone; it never imports or runs the skill.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "contact-address-vcard" / "evals"

CALLING_CODES = {
    "US": "1",
    "CA": "1",
    "GB": "44",
    "DE": "49",
    "FR": "33",
    "AU": "61",
    "NL": "31",
    "IE": "353",
    "ES": "34",
    "IT": "39",
    "CH": "41",
    "JP": "81",
    "SG": "65",
    "SE": "46",
}


@dataclass(frozen=True)
class Record:
    key: str
    text: str
    name: str
    role: str
    company: str
    email: str
    phone_printed: str
    e164: str
    street: str
    unit: str
    city: str
    region: str
    postal: str
    country_code: str
    website: str = ""
    url: str = ""
    raw: dict[str, str] = field(default_factory=dict)


DEV: tuple[Record, ...] = (
    Record(
        key="dev-us-signature-portland",
        text=(
            "From: Maya Chen <maya.chen@northgate.example>\n"
            "Senior Buyer, Procurement\n"
            "Northgate Supply Co.\n"
            "1200 NW Marshall St, Suite 400\n"
            "Portland, OR 97209\n"
            "United States\n"
            "Direct: (503) 555-0142 x217\n"
            "Support: support@northgatesupply.example\n"
            "Web: www.northgatesupply.example"
        ),
        name="Maya Chen",
        role="Senior Buyer, Procurement",
        company="Northgate Supply Co.",
        email="maya.chen@northgate.example",
        phone_printed="(503) 555-0142 x217",
        e164="+15035550142",
        street="1200 NW Marshall St",
        unit="Suite 400",
        city="Portland",
        region="OR",
        postal="97209",
        country_code="US",
        website="www.northgatesupply.example",
        url="https://northgatesupply.example",
        raw={"country_code": "United States"},
    ),
    Record(
        key="dev-us-vendor-card-denver",
        text=(
            "VENDOR CONTACT CARD\n"
            "Company: Granite Peak Outfitters\n"
            "Contact: Dana Whitfield\n"
            "Title: Accounts Payable Manager\n"
            "E-mail: DWHITFIELD@GRANITEPEAK.EXAMPLE\n"
            "Direct: 303.555.0177\n"
            "Main office: 303.555.0100\n"
            "Address: 1580 Blake St\n"
            "Ste 210\n"
            "Denver, CO 80202-2411\n"
            "USA\n"
            "Web: granitepeak.example"
        ),
        name="Dana Whitfield",
        role="Accounts Payable Manager",
        company="Granite Peak Outfitters",
        email="dwhitfield@granitepeak.example",
        phone_printed="303.555.0177",
        e164="+13035550177",
        street="1580 Blake St",
        unit="Suite 210",
        city="Denver",
        region="CO",
        postal="80202-2411",
        country_code="US",
        website="granitepeak.example",
        url="https://granitepeak.example",
        raw={
            "email": "DWHITFIELD@GRANITEPEAK.EXAMPLE",
            "unit": "Ste 210",
            "country_code": "USA",
        },
    ),
    Record(
        key="dev-ca-contact-toronto",
        text=(
            "MAPLE RIDGE FREIGHT\n"
            "Priya Nandakumar | Logistics Coordinator\n"
            "88 Queens Quay W, Unit 1200\n"
            "Toronto, Ontario m5j 2y5\n"
            "Canada\n"
            "Tel: (416) 555-0199\n"
            "priya.nandakumar@mapleridge.example\n"
            "https://www.mapleridge.example/contact"
        ),
        name="Priya Nandakumar",
        role="Logistics Coordinator",
        company="Maple Ridge Freight",
        email="priya.nandakumar@mapleridge.example",
        phone_printed="(416) 555-0199",
        e164="+14165550199",
        street="88 Queens Quay W",
        unit="Unit 1200",
        city="Toronto",
        region="ON",
        postal="M5J 2Y5",
        country_code="CA",
        website="https://www.mapleridge.example/contact",
        url="https://mapleridge.example",
        raw={
            "state_region": "Ontario",
            "postal_code": "m5j 2y5",
            "country_code": "Canada",
        },
    ),
    Record(
        key="dev-gb-signature-edinburgh",
        text=(
            "Rory MacLeod\n"
            "Procurement Manager, Caledonia Paper Ltd\n"
            "12 Rose Street Lane, Flat 4\n"
            "Edinburgh, Scotland eh2 2er\n"
            "United Kingdom\n"
            "Tel: 0131 555 0182\n"
            "Email: r.macleod [at] caledonia-paper.example"
        ),
        name="Rory MacLeod",
        role="Procurement Manager",
        company="Caledonia Paper Ltd",
        email="r.macleod@caledonia-paper.example",
        phone_printed="0131 555 0182",
        e164="+441315550182",
        street="12 Rose Street Lane",
        unit="Flat 4",
        city="Edinburgh",
        region="Scotland",
        postal="EH2 2ER",
        country_code="GB",
        raw={
            "email": "r.macleod [at] caledonia-paper.example",
            "postal_code": "eh2 2er",
            "country_code": "United Kingdom",
        },
    ),
    Record(
        key="dev-de-vendor-berlin",
        text=(
            "Kranich Werkstoffe GmbH\n"
            "Ansprechpartner: Sabine Hofmann\n"
            "Funktion: Einkauf\n"
            "Torstraße 14\n"
            "10119 Berlin\n"
            "Deutschland\n"
            "Tel. +49 30 5550 1274\n"
            "E-Mail: einkauf@kranich-werkstoffe.example\n"
            "Web: kranich-werkstoffe.example"
        ),
        name="Sabine Hofmann",
        role="Einkauf",
        company="Kranich Werkstoffe GmbH",
        email="einkauf@kranich-werkstoffe.example",
        phone_printed="+49 30 5550 1274",
        e164="+493055501274",
        street="Torstraße 14",
        unit="",
        city="Berlin",
        region="Berlin",
        postal="10119",
        country_code="DE",
        website="kranich-werkstoffe.example",
        url="https://kranich-werkstoffe.example",
        raw={"country_code": "Deutschland"},
    ),
    Record(
        key="dev-fr-supplier-paris",
        text=(
            "PAPETERIE LUMIÈRE SA\n"
            "Lucie Bernard - Responsable Achats\n"
            "18 Rue de Rivoli\n"
            "75004 Paris, Île-de-France\n"
            "France\n"
            "Tél. +33 1 42 68 53 00\n"
            "l.bernard@papeterie-lumiere.example"
        ),
        name="Lucie Bernard",
        role="Responsable Achats",
        company="Papeterie Lumière SA",
        email="l.bernard@papeterie-lumiere.example",
        phone_printed="+33 1 42 68 53 00",
        e164="+33142685300",
        street="18 Rue de Rivoli",
        unit="",
        city="Paris",
        region="Île-de-France",
        postal="75004",
        country_code="FR",
        raw={"country_code": "France"},
    ),
    Record(
        key="dev-au-shipping-sydney",
        text=(
            "TARGET: DELIVER TO\n"
            "SHIP FROM: Ironbark Wholesale, 9 Port Rd, Port Adelaide SA 5015\n"
            "DELIVER TO:\n"
            "Tessa Gallagher\n"
            "Receiving Supervisor, Coral Bay Chandlery\n"
            "Suite 502, 45 Pyrmont Bridge Rd\n"
            "Sydney NSW 2009\n"
            "Australia\n"
            "Ph +61 2 5550 1333\n"
            "tessa@coralbaychandlery.example\n"
            "coralbaychandlery.example"
        ),
        name="Tessa Gallagher",
        role="Receiving Supervisor",
        company="Coral Bay Chandlery",
        email="tessa@coralbaychandlery.example",
        phone_printed="+61 2 5550 1333",
        e164="+61255501333",
        street="45 Pyrmont Bridge Rd",
        unit="Suite 502",
        city="Sydney",
        region="NSW",
        postal="2009",
        country_code="AU",
        website="coralbaychandlery.example",
        url="https://coralbaychandlery.example",
        raw={"country_code": "Australia"},
    ),
    Record(
        key="dev-us-crm-lead-chicago",
        text=(
            "CRM LEAD (web form)\n"
            "Company: Ironwood Toolworks\n"
            "Contact: Marcus Holloway\n"
            "Role: Owner\n"
            "Address: 815 W Fulton Market, Chicago, Illinois 60607\n"
            "Country: United States\n"
            "Direct: (312) 555-0164\n"
            "Email: marcus@ironwoodtools.example\n"
            "Notes: asked about net 30 terms\n"
            "Owner phone (cell): 773-555-0110"
        ),
        name="Marcus Holloway",
        role="Owner",
        company="Ironwood Toolworks",
        email="marcus@ironwoodtools.example",
        phone_printed="(312) 555-0164",
        e164="+13125550164",
        street="815 W Fulton Market",
        unit="",
        city="Chicago",
        region="IL",
        postal="60607",
        country_code="US",
        raw={"state_region": "Illinois", "country_code": "United States"},
    ),
    Record(
        key="dev-nl-email-amsterdam",
        text=(
            "De Vries Logistiek BV\n"
            "Joost de Vries\n"
            "Operations Manager\n"
            "Keizersgracht 241, Unit 3\n"
            "1012 ab Amsterdam\n"
            "Noord-Holland\n"
            "Netherlands\n"
            "T: 020 555 0142\n"
            "E: joost.devries@devrieslogistiek.example\n"
            "W: www.devrieslogistiek.example/"
        ),
        name="Joost de Vries",
        role="Operations Manager",
        company="De Vries Logistiek BV",
        email="joost.devries@devrieslogistiek.example",
        phone_printed="020 555 0142",
        e164="+31205550142",
        street="Keizersgracht 241",
        unit="Unit 3",
        city="Amsterdam",
        region="Noord-Holland",
        postal="1012 AB",
        country_code="NL",
        website="www.devrieslogistiek.example/",
        url="https://devrieslogistiek.example",
        raw={"postal_code": "1012 ab", "country_code": "Netherlands"},
    ),
    Record(
        key="dev-sg-vendor-singapore",
        text=(
            "STRAITS COMPONENTS PTE LTD\n"
            "Contact : Wei Ling Tan\n"
            "Title : Regional Sourcing Lead\n"
            "8 Marina View\n"
            "#12-04\n"
            "Singapore 018956\n"
            "Central Region\n"
            "Singapore\n"
            "DID: +65 6555 0134\n"
            "Email: weiling.tan@straitscomponents.example\n"
            "Website: straitscomponents.example"
        ),
        name="Wei Ling Tan",
        role="Regional Sourcing Lead",
        company="Straits Components Pte Ltd",
        email="weiling.tan@straitscomponents.example",
        phone_printed="+65 6555 0134",
        e164="+6565550134",
        street="8 Marina View",
        unit="#12-04",
        city="Singapore",
        region="Central Region",
        postal="018956",
        country_code="SG",
        website="straitscomponents.example",
        url="https://straitscomponents.example",
        raw={"country_code": "Singapore"},
    ),
)

HELDOUT: tuple[Record, ...] = (
    Record(
        key="hold-us-boston",
        text=(
            "Nadia Volkov\n"
            "Purchasing Agent\n"
            "Beacon Ridge Optics\n"
            "210 South St, Suite 900\n"
            "Boston, Massachusetts 02111\n"
            "United States\n"
            "Tel: (617) 555-0128\n"
            "nadia.volkov@beaconridge.example\n"
            "www.beaconridge.example"
        ),
        name="Nadia Volkov",
        role="Purchasing Agent",
        company="Beacon Ridge Optics",
        email="nadia.volkov@beaconridge.example",
        phone_printed="(617) 555-0128",
        e164="+16175550128",
        street="210 South St",
        unit="Suite 900",
        city="Boston",
        region="MA",
        postal="02111",
        country_code="US",
        website="www.beaconridge.example",
        url="https://beaconridge.example",
        raw={"state_region": "Massachusetts", "country_code": "United States"},
    ),
    Record(
        key="hold-us-austin",
        text=(
            "SUNBURST LIGHTING CO.\n"
            "Owen Takahashi - Facilities Lead\n"
            "901 E 6th St\n"
            "Austin, TX 78702-3310\n"
            "USA\n"
            "Office: 512.555.0186\n"
            "owen.takahashi@sunburstlighting.example"
        ),
        name="Owen Takahashi",
        role="Facilities Lead",
        company="Sunburst Lighting Co.",
        email="owen.takahashi@sunburstlighting.example",
        phone_printed="512.555.0186",
        e164="+15125550186",
        street="901 E 6th St",
        unit="",
        city="Austin",
        region="TX",
        postal="78702-3310",
        country_code="US",
        raw={"country_code": "USA"},
    ),
    Record(
        key="hold-us-seattle",
        text=(
            "Tidewater Cold Storage\n"
            "1500 Western Ave, Ste 300\n"
            "Seattle WA 98101\n"
            "Carmen Delgado, VP, Operations\n"
            "carmen.delgado@tidewatercold.example\n"
            "+1 206 555 0143\n"
            "tidewatercold.example"
        ),
        name="Carmen Delgado",
        role="VP, Operations",
        company="Tidewater Cold Storage",
        email="carmen.delgado@tidewatercold.example",
        phone_printed="+1 206 555 0143",
        e164="+12065550143",
        street="1500 Western Ave",
        unit="Suite 300",
        city="Seattle",
        region="WA",
        postal="98101",
        country_code="US",
        website="tidewatercold.example",
        url="https://tidewatercold.example",
        raw={"unit": "Ste 300", "country_code": "United States"},
    ),
    Record(
        key="hold-us-boise",
        text=(
            "Contact card\n"
            "Name: Elias Brandt\n"
            "Role: Warehouse Manager\n"
            "Company: Riverbend Tackle & Bait\n"
            "Address: 4410 W State St, Bldg C\n"
            "City/State/ZIP: Boise, Idaho 83703\n"
            "Country: United States\n"
            "Phone: (208) 555-0159\n"
            "Email: elias.brandt@riverbendtackle.example"
        ),
        name="Elias Brandt",
        role="Warehouse Manager",
        company="Riverbend Tackle & Bait",
        email="elias.brandt@riverbendtackle.example",
        phone_printed="(208) 555-0159",
        e164="+12085550159",
        street="4410 W State St",
        unit="Building C",
        city="Boise",
        region="ID",
        postal="83703",
        country_code="US",
        raw={
            "unit": "Bldg C",
            "state_region": "Idaho",
            "country_code": "United States",
        },
    ),
    Record(
        key="hold-us-atlanta",
        text=(
            "Fernwood Home & Bath\n"
            "Monique Favre, Owner\n"
            "1180 Peachtree St NE, Unit 5\n"
            "Atlanta, Georgia 30309\n"
            "United States\n"
            "Mobile: (404) 555-0117\n"
            "monique@fernwoodhome.example\n"
            "fernwoodhome.example"
        ),
        name="Monique Favre",
        role="Owner",
        company="Fernwood Home & Bath",
        email="monique@fernwoodhome.example",
        phone_printed="(404) 555-0117",
        e164="+14045550117",
        street="1180 Peachtree St NE",
        unit="Unit 5",
        city="Atlanta",
        region="GA",
        postal="30309",
        country_code="US",
        website="fernwoodhome.example",
        url="https://fernwoodhome.example",
        raw={"state_region": "Georgia", "country_code": "United States"},
    ),
    Record(
        key="hold-us-phoenix",
        text=(
            "COPPERLINE FREIGHT - dispatch desk\n"
            "Diego Ramirez | Dispatch Supervisor\n"
            "3030 N Central Ave Suite 1400\n"
            "Phoenix, AZ 85012\n"
            "United States\n"
            "Dispatch line: 602-555-0168\n"
            "diego.ramirez@copperlinefreight.example"
        ),
        name="Diego Ramirez",
        role="Dispatch Supervisor",
        company="Copperline Freight",
        email="diego.ramirez@copperlinefreight.example",
        phone_printed="602-555-0168",
        e164="+16025550168",
        street="3030 N Central Ave",
        unit="Suite 1400",
        city="Phoenix",
        region="AZ",
        postal="85012",
        country_code="US",
        raw={"country_code": "United States"},
    ),
    Record(
        key="hold-ca-vancouver",
        text=(
            "PACIFIC RIM CUSTOMS BROKERS\n"
            "Amelia Foster\n"
            "Import Coordinator\n"
            "1055 W Hastings St, Suite 700\n"
            "Vancouver, British Columbia v6e 2e9\n"
            "Canada\n"
            "Phone: (604) 555-0172\n"
            "amelia.foster@pacificrimcb.example\n"
            "pacificrimcb.example"
        ),
        name="Amelia Foster",
        role="Import Coordinator",
        company="Pacific Rim Customs Brokers",
        email="amelia.foster@pacificrimcb.example",
        phone_printed="(604) 555-0172",
        e164="+16045550172",
        street="1055 W Hastings St",
        unit="Suite 700",
        city="Vancouver",
        region="BC",
        postal="V6E 2E9",
        country_code="CA",
        website="pacificrimcb.example",
        url="https://pacificrimcb.example",
        raw={
            "state_region": "British Columbia",
            "postal_code": "v6e 2e9",
            "country_code": "Canada",
        },
    ),
    Record(
        key="hold-gb-london",
        text=(
            "Harriet Ellis\n"
            "Office Manager | Thames Ledger Services\n"
            "30 St Mary Axe, Floor 12\n"
            "London, England EC3A 8BF\n"
            "United Kingdom\n"
            "Switchboard: 020 7946 0100\n"
            "Direct: 020 7946 0958\n"
            "h.ellis@thamesledger.example"
        ),
        name="Harriet Ellis",
        role="Office Manager",
        company="Thames Ledger Services",
        email="h.ellis@thamesledger.example",
        phone_printed="020 7946 0958",
        e164="+442079460958",
        street="30 St Mary Axe",
        unit="Floor 12",
        city="London",
        region="England",
        postal="EC3A 8BF",
        country_code="GB",
        raw={"country_code": "United Kingdom"},
    ),
    Record(
        key="hold-de-munich",
        text=(
            "Alpenlicht Optik GmbH\n"
            "Vertriebsleiter: Jonas Lindqvist\n"
            "Maximilianstraße 22\n"
            "80539 Munich\n"
            "Bavaria, Germany\n"
            "Tel. +49 89 5550 1420\n"
            "E-Mail: j.lindqvist@alpenlicht-optik.example\n"
            "Web: alpenlicht-optik.example"
        ),
        name="Jonas Lindqvist",
        role="Vertriebsleiter",
        company="Alpenlicht Optik GmbH",
        email="j.lindqvist@alpenlicht-optik.example",
        phone_printed="+49 89 5550 1420",
        e164="+498955501420",
        street="Maximilianstraße 22",
        unit="",
        city="Munich",
        region="Bavaria",
        postal="80539",
        country_code="DE",
        website="alpenlicht-optik.example",
        url="https://alpenlicht-optik.example",
        raw={"country_code": "Germany"},
    ),
    Record(
        key="hold-fr-lyon",
        text=(
            "Rhône Emballages SARL\n"
            "Camille Roux, Responsable Logistique\n"
            "14 Rue de la République\n"
            "69002 Lyon, Auvergne-Rhône-Alpes\n"
            "France\n"
            "Tél: +33 4 72 40 12 34\n"
            "camille.roux@rhone-emballages.example"
        ),
        name="Camille Roux",
        role="Responsable Logistique",
        company="Rhône Emballages SARL",
        email="camille.roux@rhone-emballages.example",
        phone_printed="+33 4 72 40 12 34",
        e164="+33472401234",
        street="14 Rue de la République",
        unit="",
        city="Lyon",
        region="Auvergne-Rhône-Alpes",
        postal="69002",
        country_code="FR",
        raw={"country_code": "France"},
    ),
    Record(
        key="hold-au-melbourne",
        text=(
            "TARGET: MAILING ADDRESS\n"
            "RETURN ADDRESS: 12 Hull Rd, Geelong VIC 3220\n"
            "Liam O'Connor\n"
            "Stores Officer, Yarra Valley Supplies\n"
            "Level 3, 250 Flinders St\n"
            "Melbourne, Victoria 3000\n"
            "Australia\n"
            "Mob +61 3 5550 1288\n"
            "liam.oconnor@yarravalley.example\n"
            "yarravalley.example"
        ),
        name="Liam O'Connor",
        role="Stores Officer",
        company="Yarra Valley Supplies",
        email="liam.oconnor@yarravalley.example",
        phone_printed="+61 3 5550 1288",
        e164="+61355501288",
        street="250 Flinders St",
        unit="Floor 3",
        city="Melbourne",
        region="VIC",
        postal="3000",
        country_code="AU",
        website="yarravalley.example",
        url="https://yarravalley.example",
        raw={
            "unit": "Level 3",
            "state_region": "Victoria",
            "country_code": "Australia",
        },
    ),
    Record(
        key="hold-nl-rotterdam",
        text=(
            "MAASHAVEN TRADING BV\n"
            "Sanne Bakker\n"
            "Buyer\n"
            "Wilhelminakade 173, Unit 8\n"
            "3072 ap Rotterdam\n"
            "South Holland\n"
            "Netherlands\n"
            "Tel: +31 10 555 0198\n"
            "s.bakker@maashaven.example"
        ),
        name="Sanne Bakker",
        role="Buyer",
        company="Maashaven Trading BV",
        email="s.bakker@maashaven.example",
        phone_printed="+31 10 555 0198",
        e164="+31105550198",
        street="Wilhelminakade 173",
        unit="Unit 8",
        city="Rotterdam",
        region="South Holland",
        postal="3072 AP",
        country_code="NL",
        raw={"postal_code": "3072 ap", "country_code": "Netherlands"},
    ),
    Record(
        key="hold-ie-dublin",
        text=(
            "Liffey Office Supply\n"
            "Aoife Byrne, Accounts Administrator\n"
            "12 Grand Canal Quay\n"
            "Dublin, Leinster D02 X285\n"
            "Ireland\n"
            "Tel: 01 555 0164\n"
            "aoife.byrne [at] liffeyoffice.example\n"
            "www.liffeyoffice.example"
        ),
        name="Aoife Byrne",
        role="Accounts Administrator",
        company="Liffey Office Supply",
        email="aoife.byrne@liffeyoffice.example",
        phone_printed="01 555 0164",
        e164="+35315550164",
        street="12 Grand Canal Quay",
        unit="",
        city="Dublin",
        region="Leinster",
        postal="D02 X285",
        country_code="IE",
        website="www.liffeyoffice.example",
        url="https://liffeyoffice.example",
        raw={
            "email": "aoife.byrne [at] liffeyoffice.example",
            "country_code": "Ireland",
        },
    ),
    Record(
        key="hold-es-barcelona",
        text=(
            "Catalana Paper SL\n"
            "Jefe de Compras: Marc Puig\n"
            "Carrer de Mallorca 401\n"
            "08013 Barcelona\n"
            "Catalonia, Spain\n"
            "Tel. +34 93 555 0121\n"
            "E: m.puig@catalanapaper.example"
        ),
        name="Marc Puig",
        role="Jefe de Compras",
        company="Catalana Paper SL",
        email="m.puig@catalanapaper.example",
        phone_printed="+34 93 555 0121",
        e164="+34935550121",
        street="Carrer de Mallorca 401",
        unit="",
        city="Barcelona",
        region="Catalonia",
        postal="08013",
        country_code="ES",
        raw={"country_code": "Spain"},
    ),
    Record(
        key="hold-it-milan",
        text=(
            "Lombardia Imballaggi SpA\n"
            "Giulia Ferrari - Responsabile Acquisti\n"
            "Via Torino 61\n"
            "20123 Milano\n"
            "Lombardy, Italy\n"
            "Telefono: +39 02 5550 1234\n"
            "giulia.ferrari@lombardiaimballaggi.example\n"
            "lombardiaimballaggi.example"
        ),
        name="Giulia Ferrari",
        role="Responsabile Acquisti",
        company="Lombardia Imballaggi SpA",
        email="giulia.ferrari@lombardiaimballaggi.example",
        phone_printed="+39 02 5550 1234",
        e164="+390255501234",
        street="Via Torino 61",
        unit="",
        city="Milano",
        region="Lombardy",
        postal="20123",
        country_code="IT",
        website="lombardiaimballaggi.example",
        url="https://lombardiaimballaggi.example",
        raw={"country_code": "Italy"},
    ),
    Record(
        key="hold-ch-zurich",
        text=(
            "Zürich Precision Goods\n"
            "Einkaufsleiter: Lukas Weber\n"
            "Bahnhofstrasse 45\n"
            "8001 Zürich\n"
            "Zurich, Switzerland\n"
            "Tel. 044 555 01 22\n"
            "lukas.weber@zurichprecision.example"
        ),
        name="Lukas Weber",
        role="Einkaufsleiter",
        company="Zürich Precision Goods",
        email="lukas.weber@zurichprecision.example",
        phone_printed="044 555 01 22",
        e164="+41445550122",
        street="Bahnhofstrasse 45",
        unit="",
        city="Zürich",
        region="Zurich",
        postal="8001",
        country_code="CH",
        raw={"country_code": "Switzerland"},
    ),
    Record(
        key="hold-jp-tokyo",
        text=(
            "Kōhī Tea & Matcha\n"
            "Kenji Sato | Purchasing Section Chief\n"
            "2-4-1 Marunouchi, Floor 8\n"
            "Tokyo 100-0005\n"
            "Tokyo, Japan\n"
            "Tel: +81 3 5550 1234\n"
            "kenji.sato@kohitea.example\n"
            "kohitea.example"
        ),
        name="Kenji Sato",
        role="Purchasing Section Chief",
        company="Kōhī Tea & Matcha",
        email="kenji.sato@kohitea.example",
        phone_printed="+81 3 5550 1234",
        e164="+81355501234",
        street="2-4-1 Marunouchi",
        unit="Floor 8",
        city="Tokyo",
        region="Tokyo",
        postal="100-0005",
        country_code="JP",
        website="kohitea.example",
        url="https://kohitea.example",
        raw={"country_code": "Japan"},
    ),
    Record(
        key="hold-sg-singapore",
        text=(
            "MERLION CIRCUIT PTE LTD\n"
            "Name : Rachel Lim\n"
            "Designation : Procurement Executive\n"
            "1 Raffles Place\n"
            "#28-02\n"
            "Singapore 048616\n"
            "Central Region\n"
            "Singapore\n"
            "DID: +65 6555 0177\n"
            "E: rachel.lim@merlioncircuit.example\n"
            "W: merlioncircuit.example"
        ),
        name="Rachel Lim",
        role="Procurement Executive",
        company="Merlion Circuit Pte Ltd",
        email="rachel.lim@merlioncircuit.example",
        phone_printed="+65 6555 0177",
        e164="+6565550177",
        street="1 Raffles Place",
        unit="#28-02",
        city="Singapore",
        region="Central Region",
        postal="048616",
        country_code="SG",
        website="merlioncircuit.example",
        url="https://merlioncircuit.example",
        raw={"country_code": "Singapore"},
    ),
)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")


def _vcard_lines(rec: Record) -> list[str]:
    words = rec.name.split()
    given = " ".join(words[:-1]) if len(words) > 1 else ""
    family = words[-1]
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        "N:%s;%s;;;" % (_escape(family), _escape(given)),
        "FN:%s" % _escape(rec.name),
        "ORG:%s" % _escape(rec.company),
    ]
    if rec.role:
        lines.append("TITLE:%s" % _escape(rec.role))
    if rec.email:
        lines.append("EMAIL;TYPE=WORK:%s" % rec.email)
    if rec.e164:
        lines.append("TEL;TYPE=WORK,VOICE:%s" % rec.e164)
    lines.append(
        "ADR;TYPE=WORK:;%s;%s;%s;%s;%s;%s"
        % (
            _escape(rec.unit),
            _escape(rec.street),
            _escape(rec.city),
            _escape(rec.region),
            rec.postal,
            rec.country_code,
        )
    )
    if rec.url:
        lines.append("URL:%s" % rec.url)
    lines.append("END:VCARD")
    return lines


def _expected(rec: Record) -> dict[str, Any]:
    return {
        "contact": {
            "full_name": rec.name,
            "role": rec.role or None,
            "company": rec.company,
            "email": rec.email or None,
            "phone_e164": rec.e164 or None,
            "website": rec.url or None,
        },
        "address": {
            "street": rec.street,
            "unit": rec.unit or None,
            "city": rec.city,
            "state_region": rec.region,
            "postal_code": rec.postal,
            "country_code": rec.country_code,
        },
        "vcard": _vcard_lines(rec),
    }


def _card(rec: Record) -> dict[str, str]:
    card = {
        "full_name": rec.name,
        "role": rec.role,
        "company": rec.company,
        "email": rec.email,
        "phone_raw": rec.phone_printed,
        "street": rec.street,
        "unit": rec.unit,
        "city": rec.city,
        "state_region": rec.region,
        "postal_code": rec.postal,
        "country_code": rec.country_code,
        "website": rec.website,
    }
    card.update(rec.raw)
    return card


def _case(rec: Record) -> dict[str, Any]:
    return {
        "id": rec.key,
        "input": rec.text,
        "expected": _expected(rec),
        "card": _card(rec),
    }


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _check_record(rec: Record) -> None:
    """Self-audit: every copied canonical value must be visible in the input text."""
    fold = _fold(rec.text)
    if _fold(rec.name) not in fold:
        raise AssertionError("%s: name is not printed" % rec.key)
    if _fold(rec.street) not in fold:
        raise AssertionError("%s: street is not printed" % rec.key)
    if _fold(rec.city) not in fold:
        raise AssertionError("%s: city is not printed" % rec.key)
    if _fold(rec.postal) not in fold:
        raise AssertionError("%s: postal is not printed" % rec.key)
    for token in rec.company.split():
        if len(_fold(token)) >= 4 and _fold(token) not in fold:
            raise AssertionError(
                "%s: company token %r is not printed" % (rec.key, token)
            )
    national = rec.e164.lstrip("+")
    prefix = "+" + CALLING_CODES[rec.country_code]
    if rec.e164.startswith(prefix):
        national = rec.e164[len(prefix) :]
    if national not in re.sub(r"\D", "", rec.text):
        raise AssertionError("%s: phone digits are not printed" % rec.key)


def generate_cases(split: str) -> list[dict[str, Any]]:
    records = DEV if split == "dev" else HELDOUT
    cases = []
    for rec in records:
        _check_record(rec)
        cases.append(_case(rec))
    return cases


def write_splits(split: str = "both") -> None:
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    splits = ("dev", "heldout") if split == "both" else (split,)
    for name in splits:
        rows = generate_cases(name)
        payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
        out = EVALS_DIR / (name + ".jsonl")
        out.write_text(payload, encoding="utf-8")
        print("Wrote %d %s cases -> %s" % (len(rows), name, out))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--write", action="store_true", help="Write the eval JSONL files"
    )
    parser.add_argument("--split", default="both", choices=["both", "dev", "heldout"])
    args = parser.parse_args()
    if args.write:
        write_splits(args.split)
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
