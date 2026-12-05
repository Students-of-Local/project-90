import argparse
import hashlib
import json

NL = chr(10)
PAIRS = [
    ('prenatal', 'none'),
    ('postpartum', 'lactation'),
    ('well-woman', 'none'),
    ('urgent', 'obstetric'),
    ('prenatal', 'obstetric'),
    ('postpartum', 'behavioral health'),
    ('well-woman', 'behavioral health'),
    ('urgent', 'none'),
    ('prenatal', 'behavioral health'),
    ('postpartum', 'lactation'),
]
VCUES = {
    'prenatal': ['prenatal', 'antenatal'],
    'postpartum': ['postpartum', 'postnatal'],
    'well-woman': ['well-woman', 'annual'],
    'urgent': ['urgent', 'walk-in'],
}
RCUES = {
    'none': ['no referral', 'none'],
    'obstetric': ['obstetric', 'OB referral'],
    'lactation': ['lactation'],
    'behavioral health': ['behavioral health', 'counseling'],
}
FIRST = [
    'Helen', 'Ruth', 'Clara', 'Edith', 'June', 'Pearl', 'Doris', 'Alma', 'Vera', 'Iris',
    'Nora', 'Thea', 'Willa', 'Greta', 'Sylvia', 'Esther', 'Pauline', 'Ada', 'Leona', 'Mabel',
]
LAST = [
    'Crowe', 'Pellham', 'Hartwig', 'Solberg', 'Dunlevy', 'Yarrow', 'Kessler', 'Bromley',
    'Phelps', 'Langston', 'Bergstrom', 'Callahan', 'Petrov', 'Almeida', 'Schuyler',
    'Ibarra', 'Kowalski', 'Redmond', 'Hargreaves', 'Quint',
]
ROOMS = ['Cedar', 'Birch', 'Aspen', 'Maple', 'Willow', 'Rowan', 'Hazel', 'Pecan', 'Alder', 'Spruce']
DAYS = {
    'prenatal': [7, 14, 21, 28],
    'postpartum': [2, 7, 14, 42],
    'well-woman': [90, 180, 365],
    'urgent': [1, 2, 3, 7],
}
MEDS = [
    'Ferrous Sulfate 325 mg',
    'Folic Acid 800 mcg',
    'Calcium Carbonate 500 mg',
    'Docusate Sodium 250 mg',
    'Ondansetron 8 mg',
    'Labetalol 200 mg',
    'Cholecalciferol 2000 IU',
    'Levothyroxine 88 mcg',
    'Sertraline 75 mg',
    'Ibuprofen 600 mg',
    'Cephalexin 500 mg',
    'Nitrofurantoin 100 mg',
    'Acetaminophen 650 mg',
    'Famotidine 20 mg',
    'Hydralazine 25 mg',
    'Metformin 850 mg',
    'Azithromycin 250 mg',
    'Ranitidine 150 mg',
]
FINDINGS = {
    'prenatal': [
        'Fundal height matches the stated dates, with active fetal movement and no swelling of the ankles',
        'Urine dip negative, reflexes brisk, and the patient describes nighttime heartburn relieved by small meals',
        'Cervix long and closed on exam, and the patient denies bleeding, leakage, or a severe headache',
        'Mild round-ligament discomfort after walking, otherwise the exam is reassuring',
        'Presentation cephalic by Leopold maneuvers, and the patient is eating and sleeping adequately',
    ],
    'postpartum': [
        'Uterus is firm and midline, bleeding is light, and the patient is walking in the hall',
        'Feeding is comfortable, and the patient reports the baby is wetting diapers',
        'Mood is steady, a support person is home, and there is no calf pain',
        'Patient is eating, voiding without trouble, and sleeping in short stretches',
    ],
    'well-woman': [
        'Breast exam without masses, and the pelvic exam is non-tender',
        'Cycles are regular, and contraception options were reviewed with the patient',
        'Cervical sample collected without difficulty, and the patient feels well overall',
        'Thyroid is smooth, heart and lungs are clear, and sleep is adequate',
        'No abnormal discharge, and the patient reports good energy for daily work',
    ],
    'urgent-pregnant': [
        'Lower cramping began this morning, the abdomen is soft, and there is no active bleeding',
        'Patient reports a concern for leaking fluid that was not seen on the exam',
        'Headache is mild, vision is unchanged, and reflexes are not hyperactive',
        'Fetal movement felt today, and the uterus is soft between tightenings',
    ],
    'urgent-other': [
        'Mild burning with urination, no fever, and the flank is not tender',
        'Patient skipped breakfast and felt lightheaded, now comfortable after fluids and food',
        'Sore throat with mild redness, lungs clear, and she is drinking fluids',
        'Ankle swollen after a twist on the steps, able to bear weight, pulses present',
    ],
}


def noise(seed, n):
    material = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    block = material
    while len(material) < 96:
        block = hashlib.sha256(block).digest()
        material += block
    return material


def num_tokens(text):
    found = []
    i = 0
    length = len(text)
    while i < length:
        if text[i].isdigit():
            j = i + 1
            while j < length and text[j].isdigit():
                j += 1
            if j < length and text[j] == '.' and j + 1 < length and text[j + 1].isdigit():
                j += 2
                while j < length and text[j].isdigit():
                    j += 1
            found.append(text[i:j])
            i = j
        else:
            i += 1
    return found


def token_value(token):
    if '.' in token:
        return float(token)
    return int(token)


def collides(text, banned):
    for token in num_tokens(text):
        if token_value(token) in banned:
            return True
    return False


def pick_date(buf, banned):
    year = 2025 + (buf[13] % 2)
    month0 = buf[14] % 12
    day0 = buf[15] % 28
    for moff in range(12):
        month = 1 + ((month0 + moff) % 12)
        if month in banned:
            continue
        for doff in range(28):
            day = 1 + ((day0 + doff) % 28)
            if day in banned:
                continue
            return f'{year:04d}-{month:02d}-{day:02d}'
    return f'{year:04d}-12-16'


def findings_for(kind, buf):
    pool = FINDINGS[kind]
    ia = buf[10] % len(pool)
    ib = (ia + 1 + (buf[11] % (len(pool) - 1))) % len(pool)
    first = pool[ia]
    second = pool[ib]
    if buf[12] % 3 == 0:
        return first + '.'
    return first + '. ' + second + '.'


def referral_line(cue):
    return {
        'no referral': 'Plan note: no referral from this visit.',
        'none': 'Plan note: referral marked none.',
        'obstetric': 'Plan note: obstetric consult requested.',
        'OB referral': 'Plan note: OB referral placed with the collaborator.',
        'lactation': 'Plan note: lactation consult requested.',
        'behavioral health': 'Plan note: behavioral health consult requested.',
        'counseling': 'Plan note: counseling consult requested.',
    }[cue]


def measures(slot, ga, systolic, diastolic, wt, fhr):
    if slot == 0:
        return f'Week count sits at {ga} weeks. Cuff read {systolic} over {diastolic}. Scale showed {wt} kg. Monitor strip shows {fhr}.'
    if slot == 1:
        return f'Dating sits at {ga} weeks, the cuff read {systolic} over {diastolic}, a scale showed {wt} kg, and the monitor strip shows {fhr}.'
    if slot == 2:
        return f'week count sits at {ga} weeks; cuff read {systolic} over {diastolic}; scale showed {wt} kg; monitor strip shows {fhr}'
    if slot == 3:
        return f'count sits at {ga} weeks / cuff read {systolic} over {diastolic} / scale showed {wt} kg / monitor strip shows {fhr}'
    if slot == 4:
        return f'On the sofa the count sits at {ga} weeks. My cuff read {systolic} over {diastolic}. Her scale showed {wt} kg. The monitor strip shows {fhr}.'
    if slot == 5:
        return f'Form boxes say the count sits at {ga} weeks, the cuff read {systolic} over {diastolic}, the scale showed {wt} kg, and the monitor strip shows {fhr}.'
    if slot == 6:
        return f'Slip: count sits at {ga} weeks. Device: cuff read {systolic} over {diastolic}. Beam: scale showed {wt} kg. Tracing: monitor strip shows {fhr}.'
    if slot == 7:
        return f'She said the count sits at {ga} weeks. I heard the cuff read {systolic} over {diastolic}. The scale showed {wt} kg. The monitor strip shows {fhr}.'
    if slot == 8:
        return f'Measured today, the count sits at {ga} weeks. A cuff read {systolic} over {diastolic}. The scale showed {wt} kg. Our monitor strip shows {fhr}.'
    return f'Called out, the count sits at {ga} weeks, the cuff read {systolic} over {diastolic}, the scale showed {wt} kg, and the monitor strip shows {fhr}.'


def render(slot, c):
    room = c['room']
    name = c['name']
    age = c['age']
    date = c['date']
    vcue = c['vcue']
    meds = c['meds']
    findings = c['findings']
    days = c['days']
    ref = c['ref']
    vitals = c['vitals']
    who = f'{name}. She is {age} years old.'
    if slot == 0:
        return NL.join([
            f'{room} room packet, Elm Street Birth Suite.',
            'Write this information in the medical record for the clinicians who will see her next.',
            'Ink smudge on the margin; the figures below were rechecked against the wristband.',
            'Clinic habit: seat her, repeat the cuff, then file the card where the next clinician will look.',
            f'Wristband: {who}',
            f'Service day: {date}.',
            f'Scheduler circled {vcue}.',
            vitals,
            f'Bottles she brought: {meds}.',
            f'Exam card, copied as written: {findings}',
            f'Front desk: come back after {days} days. {ref}',
            'A duplicate label was discarded before filing.',
        ])
    if slot == 1:
        return NL.join([
            f'Maple Court Midwifery, {room} corridor copy.',
            'Provide a narrative summary to communicate this patient information to other health care providers.',
            'The fax machine jammed once and this is the readable copy.',
            f'The appointment was {vcue} care on {date}. {who} She was the only person in that slot. {vitals}',
            f'Medicines named from the bag: {meds}.',
            f'Quoted card: {findings}',
            f'She will return to the clinic after {days} days. {ref}',
            'Send the narrative to the receiving clinician today.',
        ])
    if slot == 2:
        return NL.join([
            'Secure chat saved for the chart, Riverside Clinic.',
            'Write the information in the medical record before the shift change, so the oncoming clinicians can read it.',
            f'morning triage: wristband {who} Service day {date}. Slot type {vcue}.',
            f'assistant: {vitals}',
            f'midwife: medicines confirmed {meds}.',
            f'midwife: exam card says {findings}',
            f'midwife: rebook her {days} days out. {ref}',
            f'clerk: {room} room is free for the charting.',
        ])
    if slot == 3:
        return NL.join([
            f'Larkspur Birth House board, transcribed from the {room} column.',
            'Write this information into her medical record from the board.',
            'The dry-erase was fading; this transcription was checked twice.',
            f'who: {who}',
            f'day stamp {date}',
            f'board tag {vcue}',
            vitals,
            f'brought: {meds}',
            f'board note: {findings}',
            f'have her back {days} days later',
            ref,
        ])
    if slot == 4:
        return NL.join([
            f'Station Road Midwives field notebook, {room} route.',
            'Provide a narrative summary communicating the patient information to the collaborating health care provider.',
            'A dog was barking on the recording; the words below are the clear ones.',
            f'I saw {name} at the kitchen table on {date}. She is {age} years old. The home visit was {vcue} care. {vitals}',
            f'On the counter: {meds}.',
            f'I copied the card: {findings}',
            f'We agreed she should be seen again {days} days from now. {ref}',
        ])
    if slot == 5:
        return NL.join([
            f'Orchard Hill Clinic clinical attachment, {room} bin.',
            'Write the information in the medical record; the attachment is the source the other clinicians will open.',
            'A staple tore the corner. Nothing in the lines below was cut off.',
            f'Full name as signed: {name}',
            f'She is {age} years old.',
            f'Appointment stamp {date}',
            f'Box checked {vcue}.',
            vitals,
            f'Home medicines across the line: {meds}.',
            f'Clinician card: {findings}',
            f'Put the following appointment {days} days forward. {ref}',
        ])
    if slot == 6:
        lines = NL.join(f'  {med}    taking' for med in c['med_list'])
        return NL.join([
            f'Pharmacy reconciliation stapled to the visit packet, North Bend Midwives, {room} clinic.',
            'Write this information in the medical record from the stapled packet.',
            f'Patient line {who}',
            f'Filled on {date}',
            f'Window marked {vcue}.',
            vitals,
            'Medicine column from the printout',
            lines,
            f'Card for the chart: {findings}',
            f'Schedule another look {days} days ahead. {ref}',
        ])
    if slot == 7:
        return NL.join([
            f'Voicemail transcription for the on-call handoff, {room} handset.',
            'Provide a narrative summary of the patient information for the other health care providers on call.',
            'Hold music cut the first second, not the words that follow.',
            f'This is about {who} Service day {date}. She was seen for {vcue} care. {vitals} Medicines she named: {meds}. I am quoting my card. {findings} The gap until she returns is {days} days. {ref}',
            'End of message.',
        ])
    if slot == 8:
        return NL.join([
            f'Addendum, Pecan Court Midwifery, {room} desk.',
            'Write the information in the medical record as an addendum for the clinicians who share this patient.',
            f'Story she told: {who} Presenting for {vcue} care. The stamp reads {date}. Medicines she listed: {meds}.',
            f'What I measured: {vitals}',
            f'Card text: {findings}',
            f'What we set: book the follow up {days} days from today. {ref}',
        ])
    return NL.join([
        'Transfer cover, Spruce Harbor Midwifery.',
        'Provide a narrative summary to communicate the patient information to the receiving health care providers.',
        f'{room} envelope. The receiving unit asked for the plan before the story.',
        ref,
        f'Calendar space before the next check is {days} days.',
        f'Quoted card next. {findings}',
        f'Bag contents next. {meds}.',
        f'Numbers called down the hall. {vitals}',
        f'Wristband last. {who} Wristband encounter {vcue}. Date stamp {date}.',
    ])


def build(seed, i):
    buf = noise(seed, i)
    slot = i % 10
    visit, ref = PAIRS[slot]
    vcue = VCUES[visit][buf[7] % len(VCUES[visit])]
    rcue = RCUES[ref][buf[8] % len(RCUES[ref])]
    pregnant = visit == 'prenatal' or slot == 3
    if slot == 2:
        age = 64
    elif slot == 6:
        age = 21
    elif slot in (0, 3):
        age = 18
    elif slot == 4:
        age = 43
    elif slot == 1:
        age = 19
    elif slot == 7:
        age = 44
    elif visit == 'well-woman':
        age = 21 + (buf[0] % 44)
    else:
        age = 18 + (buf[0] % 26)
    if not pregnant:
        ga = 0
        fhr = 0
    elif slot == 0:
        ga, fhr = 39, 160
    elif slot == 3:
        ga, fhr = 6, 110
    elif slot == 4:
        ga, fhr = 8, 110
    else:
        ga = 6 + (buf[5] % 34)
        fhr = 110 + (buf[6] % 51)
    if slot == 3:
        systolic, diastolic = 148, 96
    else:
        systolic = 102 + (buf[3] % 40)
        diastolic = 64 + (buf[4] % 22)
        if diastolic >= systolic:
            diastolic = systolic - 40
    if slot == 2:
        wt_text = '49.1'
    elif slot == 6:
        wt_text = '98.7'
    else:
        wt_text = f'{50 + (buf[1] % 46)}.{1 + (buf[2] % 9)}'
    weight = json.loads(wt_text)
    if slot == 2:
        days = 365
    elif slot == 3:
        days = 1
    elif slot == 6:
        days = 90
    elif slot == 1:
        days = 2
    else:
        opts = DAYS[visit]
        start = buf[16] % len(opts)
        rotated = opts[start:] + opts[:start]
        days = rotated[0]
        blocked = {age, ga, systolic, diastolic, fhr}
        for opt in rotated:
            if opt not in blocked:
                days = opt
                break
    banned = {age, ga, systolic, diastolic, fhr, days, 0}
    order = sorted(range(len(MEDS)), key=lambda j: (buf[40 + j], j))
    want = 1 + (buf[9] % 3)
    meds = []
    for j in order:
        if not collides(MEDS[j], banned):
            meds.append(MEDS[j])
        if len(meds) == want:
            break
    if not meds:
        meds = ['Cholecalciferol 50000 IU']
    for med in meds:
        for token in num_tokens(med):
            banned.add(token_value(token))
    if visit == 'urgent':
        kind = 'urgent-pregnant' if pregnant else 'urgent-other'
    else:
        kind = visit
    name = FIRST[i % len(FIRST)] + ' ' + LAST[(i * 3 + buf[17]) % len(LAST)]
    note = findings_for(kind, buf)
    when = pick_date(buf, banned)
    text = render(slot, {
        'room': ROOMS[slot],
        'name': name,
        'age': age,
        'date': when,
        'vcue': vcue,
        'meds': ', '.join(meds),
        'med_list': meds,
        'findings': note,
        'days': days,
        'ref': referral_line(rcue),
        'vitals': measures(slot, ga, systolic, diastolic, wt_text, fhr),
    })
    facts = {
        'patient': {'name': name, 'age_years': age},
        'encounter': {'date': when, 'visit_type': visit, 'gestational_weeks': ga},
        'vitals': {
            'blood_pressure_systolic': systolic,
            'blood_pressure_diastolic': diastolic,
            'weight_kg': weight,
            'fetal_heart_rate': fhr,
        },
        'medications': meds,
        'findings': note,
        'plan': {'next_visit_days': days, 'referral': ref},
    }
    return {'id': f'v-t816-{i:02d}', 'sample_no': 816, 'input': text, 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build(args.seed, i), ensure_ascii=False))


if __name__ == '__main__':
    main()
