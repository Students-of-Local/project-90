import argparse
import hashlib
import json

NAMES = [
    "Marla Quenby", "Devon Ashgrove", "Iris Calloway", "Bram Teller",
    "Nadia Voss", "Owen Prynne", "Selma Drayton", "Kai Mercer",
    "Tessa Brindle", "Hugo Fenn", "Lena Marsh", "Ravi Calder",
    "Mona Beckwith", "Eli Sandoval", "Greta Holloway", "Jonas Pike",
    "Amara Vane", "Cyrus Bell", "Wren Halloway", "Paxter Rill"
]
PLACES = [
    "Northvale", "Cedar Hollow", "Mount Alder", "Pine Crossing",
    "Lake Marrow", "Stonebridge", "Fairhaven", "Redbank",
    "Coldwater", "Greenfield"
]
PREFIXES = ["WL", "FW", "SG", "DP", "HR", "BK"]
AMOUNTS = [30.0, 5.0, 225.0, 12.5, 48.0, 7.0, 150.0, 20.0, 60.0, 3.5]

LICENSE_KINDS = ["fishing", "small_game", "deer_permit"]
KIND_CUES = {
    "fishing": ["fishing license", "angling license", "freshwater fishing"],
    "small_game": ["small game license", "small-game hunting license", "small game hunting"],
    "deer_permit": ["deer permit", "deer hunting permit", "antlered deer permit"]
}
TERMS = ["annual", "three_day"]
TERM_CUES = {
    "annual": ["annual", "full year", "calendar year"],
    "three_day": ["3-day", "three-day", "short-term 3 day"]
}
HUNTER = ["yes", "no"]
HUNTER_CUES = {
    "yes": ["hunter education card shown", "hunter ed card presented", "hunter ed: yes"],
    "no": ["no hunter education card", "hunter ed card not shown", "hunter ed: none"]
}
REV = ["clear", "revoked"]
REV_CUES = {
    "clear": ["no revocation on file", "privileges clear", "no active revocation"],
    "revoked": ["revocation active", "privileges revoked", "active revocation on file"]
}

def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()

def build(seed, n):
    d = digest(seed, n)
    name = NAMES[d[0] % len(NAMES)]
    place = PLACES[d[1] % len(PLACES)]
    prefix = PREFIXES[d[2] % len(PREFIXES)]
    serial = 100000 + (int.from_bytes(d[3:6], "big") % 900000)
    form_serial = f"{prefix}-{serial:06d}"
    year = 2025 + (d[6] % 2)
    month = 1 + (d[7] % 12)
    day = 1 + (d[8] % 28)
    application_date = f"{year:04d}-{month:02d}-{day:02d}"
    age = 16 + (d[9] % 60)
    residence = (d[10] % 24) * 12 + (d[11] % 12)
    kind = LICENSE_KINDS[(d[12] + n) % len(LICENSE_KINDS)]
    term = TERMS[(d[13] + n) % len(TERMS)]
    hunter = HUNTER[(d[14] + n) % len(HUNTER)]
    rev = REV[(d[15] + n) % len(REV)]
    amount = AMOUNTS[d[16] % len(AMOUNTS)]
    facts = {
        "applicant_name": name,
        "form_serial": form_serial,
        "application_date": application_date,
        "age_years": age,
        "residence_months": residence,
        "license_kind": kind,
        "term": term,
        "hunter_ed_card": hunter,
        "revocation_status": rev,
        "amount_tendered": amount
    }
    v = {
        "name": name,
        "place": place,
        "form_serial": form_serial,
        "date": application_date,
        "age": age,
        "res": residence,
        "kind_cue": KIND_CUES[kind][0],
        "term_cue": TERM_CUES[term][0],
        "hunter_cue": HUNTER_CUES[hunter][0],
        "rev_cue": REV_CUES[rev][0],
        "amount_str": f"{amount:.2f}"
    }
    return facts, v

TEMPLATES = [
    lambda v: f"STATE OF {v['place'].upper()} DEPARTMENT OF FISH AND GAME\nDAILY ISSUANCE LOG, {v['date']}\nCounter 2. Applicant {v['name']}, age {v['age']}, residing in state {v['res']} months. Blank form {v['form_serial']} pulled. Request logged as {v['kind_cue']}, {v['term_cue']}. {v['hunter_cue']}. Database check: {v['rev_cue']}. Cash drawer: ${v['amount_str']} tendered; license issued.",
    lambda v: f"APPLICATION PACKET — {v['date']}\nName on application: {v['name']}. Age given as {v['age']}. Length of residence: {v['res']} months. The applicant asks for a {v['kind_cue']} for the {v['term_cue']} period. At the counter, {v['hunter_cue']}. The licensing database returns: {v['rev_cue']}. The next blank form in the book is {v['form_serial']}. Payment received: ${v['amount_str']}.",
    lambda v: f"PERMIT REGISTER, page 14\nRow 7: {v['name']} | form {v['form_serial']} | taken {v['date']} | age {v['age']} | resident {v['res']} mo | request: {v['kind_cue']} ({v['term_cue']}) | {v['hunter_cue']} | {v['rev_cue']} | tendered ${v['amount_str']}; permit issued.",
    lambda v: f"Counter note, {v['date']}. {v['name']} (age {v['age']}; {v['res']} months in state) completed the form. Serial {v['form_serial']}. Wanted a {v['kind_cue']}; term marked {v['term_cue']}. {v['hunter_cue']}. Revocation screen: {v['rev_cue']}. Handed over ${v['amount_str']}.",
    lambda v: f"FIELD OFFICE COPY\nDate taken: {v['date']}\nApplicant: {v['name']}\nAge: {v['age']}\nResidence: {v['res']} months\nForm serial: {v['form_serial']}\nDocument requested: {v['kind_cue']}\nTerm: {v['term_cue']}\n{v['hunter_cue']}\n{v['rev_cue']}\nAmount tendered: ${v['amount_str']}",
    lambda v: f"Receipt book stub no. {v['form_serial']}. On {v['date']}, {v['name']}, aged {v['age']} and resident {v['res']} months, applied for a {v['kind_cue']} on the {v['term_cue']} schedule. {v['hunter_cue']}. {v['rev_cue']}. The applicant paid ${v['amount_str']}; documentation issued.",
    lambda v: f"Warden's blotter, {v['date']}: {v['name']} presented at the window. Age {v['age']}; {v['res']} months' residence. Form {v['form_serial']} issued for a {v['kind_cue']}, {v['term_cue']}. {v['hunter_cue']}. {v['rev_cue']}. Tender: ${v['amount_str']}.",
    lambda v: f"STATE LICENSING SYSTEM — COUNTER ENTRY\nApplicant name: {v['name']}\nApplication date: {v['date']}\nAge in years: {v['age']}\nMonths in state: {v['res']}\nForm serial: {v['form_serial']}\nLicense kind requested: {v['kind_cue']}\nTerm requested: {v['term_cue']}\nHunter education: {v['hunter_cue']}\nRevocation status: {v['rev_cue']}\nAmount tendered: ${v['amount_str']}",
    lambda v: f"Daily summary for {v['date']}. One applicant, {v['name']}, age {v['age']}, residence {v['res']} months. The book's next form is {v['form_serial']}. The request is a {v['kind_cue']} for {v['term_cue']}. {v['hunter_cue']}. {v['rev_cue']}. Counter cash: ${v['amount_str']}.",
    lambda v: f"APPLICATION FORM (front)\nTaken on {v['date']} by {v['name']}. Age {v['age']}. State resident for {v['res']} months. Requesting: {v['kind_cue']}. Duration: {v['term_cue']}. {v['hunter_cue']}. Database: {v['rev_cue']}. Blank form number {v['form_serial']}. Fee tendered: ${v['amount_str']}."
]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    base = hashlib.sha256(args.seed.encode()).hexdigest()[:10]
    for n in range(args.per_task):
        facts, v = build(args.seed, n)
        idx = (digest(args.seed, n)[0] + n) % len(TEMPLATES)
        text = TEMPLATES[idx](v)
        row = {
            "id": f"v-{base}-{n:02d}",
            "sample_no": 882,
            "input": text,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
