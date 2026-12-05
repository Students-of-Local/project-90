import argparse, hashlib, json

CLINICS = ['Harbour Eye Unit', 'Millbrook Vision Centre', 'Tern Valley Eye Clinic', 'Northgate Paediatric Eye Service', 'Cedar Park Ophthalmology', 'Lakeside Orthoptic Department']
REFERRERS = ['Dr Alder', 'Dr Okafor', 'the school nurse', 'an optometrist', 'Dr Venn', 'the family GP']
REASONS = ['headaches on reading', 'parent noticed eye drifting', 'diplopia at near', 'school screening failure', 'tired eyes after screen work', 'intermittent double vision']
PFX = ['OR', 'NH', 'EC', 'VS', 'PD', 'KT']
MONTHS = ['January', 'March', 'May', 'June', 'September', 'November']
CUES = {
    'onset': {'long_standing': ['long-standing', 'present since childhood'], 'recent': ['recent onset', 'noticed within the last weeks']},
    'dist': {'eso': ['eso at distance', 'convergent at 6 m'], 'exo': ['exo at distance', 'divergent at 6 m'], 'none': ['no deviation at distance', 'straight at 6 m']},
    'near': {'eso': ['eso at near', 'convergent at 33 cm'], 'exo': ['exo at near', 'divergent at 33 cm'], 'none': ['no deviation at near', 'straight at 33 cm']},
    'ctl': {'manifest': ['manifest deviation', 'tropia on cover test'], 'latent': ['latent deviation', 'phoria on cover test']},
}


def make(seed, n):
    def g(k, m):
        return int(hashlib.sha256(f'{seed}-{n}-{k}'.encode()).hexdigest(), 16) % m

    def sh(lst, k):
        return [lst[i] for i in sorted(range(len(lst)), key=lambda i: g(k + i, 100000))]

    arch = (n + seed * 4) % 8
    dd = nd = 'none'
    dp = np_ = 0
    sgn = ['eso', 'exo'][g(1, 2)]
    ctl = ['latent', 'manifest'][g(2, 2)]
    if arch == 0:
        ctl = ['latent', 'manifest'][g(2, 2)]
    elif arch == 1:
        sgn = 'exo'; dp = 2 + g(3, 7); np_ = dp + 10 + g(4, 11); dd = nd = 'exo'; ctl = ['latent', 'latent', 'manifest'][g(2, 3)]
    elif arch == 2:
        sgn = 'exo'; dp = 15 + g(3, 16); np_ = max(1, dp - 10 - g(4, 8)); dd = nd = 'exo'; ctl = ['latent', 'manifest'][g(2, 2)]
    elif arch == 3:
        sgn = 'eso'; dp = g(3, 7); np_ = dp + 10 + g(4, 12); nd = 'eso'; dd = 'eso' if dp else 'none'; ctl = ['latent', 'manifest'][g(2, 2)]
    elif arch == 4:
        sgn = 'eso'; dp = 12 + g(3, 14); np_ = max(0, dp - 8 - g(4, 8)); dd = 'eso'; nd = 'eso' if np_ else 'none'; ctl = 'manifest'
    elif arch == 5:
        sgn = 'exo'; dp = 8 + g(3, 14); np_ = max(1, dp + g(4, 5) - 2); dd = nd = 'exo'; ctl = 'manifest'
    elif arch == 6:
        sgn = 'eso'; dp = 8 + g(3, 14); np_ = max(1, dp + g(4, 5) - 2); dd = nd = 'eso'; ctl = 'manifest'
    else:
        dp = 1 + g(3, 4); np_ = 1 + g(4, 4); dd = nd = sgn; ctl = 'latent'
    if arch == 0:
        dp = np_ = 0
    onset = ['long_standing', 'recent'][g(5, 2)]
    mode = g(6, 4)
    base = g(7, 7) * 0.02
    if mode == 0 or mode == 3:
        vr = base; vl = base + [0, 0.02, 0.1][g(8, 3)]
    elif mode == 1:
        d = [0.1, 0.2, 0.2, 0.3][g(8, 4)]
        vr = base; vl = base + d
    else:
        vr = 0.3 + g(8, 4) * 0.1; vl = vr + [0, 0.1, 0.2][g(9, 3)]
    if g(10, 2):
        vr, vl = vl, vr
    vr = round(vr, 2); vl = round(vl, 2)
    npcs = [4, 5, 6, 7, 8, 10, 12, 15, 20, 25]
    npc = npcs[g(11, 10)] if arch != 1 else npcs[5 + g(11, 5)]
    sts = [20, 30, 40, 50, 60, 70, 100, 140, 200, 400, 800, 3000]
    st = sts[g(12, 9)] if arch in (0, 1, 2, 7) and g(13, 2) else sts[g(12, 12)]
    age = 4 + g(14, 70)
    ref = f'Chart {PFX[g(15, 6)]}-{10000 + g(16, 89999)}'
    f = {'patient_ref': ref, 'age_years': age, 'onset': onset, 'va_right_logmar': vr, 'va_left_logmar': vl,
         'distance_pd': dp, 'distance_direction': dd, 'near_pd': np_, 'near_direction': nd, 'control': ctl,
         'npc_cm': npc, 'stereo_arcsec': st}

    def num(v, k):
        return f'{v:,}' if v >= 1000 and g(k, 2) else str(v)

    oc = CUES['onset'][onset][g(20, 2)]
    dc = CUES['dist'][dd][g(21, 2)]
    nc = CUES['near'][nd][g(22, 2)]
    cc = CUES['ctl'][ctl][g(23, 2)]
    unit = ['PD', 'prism dioptres'][g(24, 2)]
    od, os_ = [('OD', 'OS'), ('right eye', 'left eye')][g(25, 2)]
    vaL = ['VA', 'Visual acuity'][g(26, 2)]
    npcL = ['NPC', 'Near point of convergence'][g(27, 2)]
    stL = ['Stereoacuity', 'Stereo (Titmus)'][g(28, 2)]
    sunit = ['arcsec', 'seconds of arc'][g(29, 2)]
    clinic = CLINICS[g(30, 6)]
    refr = REFERRERS[g(31, 6)]
    reason = REASONS[g(32, 6)]
    day = f'{1 + g(33, 28)} {MONTHS[g(34, 6)]}'
    ref_first = g(35, 2) == 0
    stv = num(st, 36)
    layout = (n + seed) % 3
    if layout == 0:
        rows = [
            ('History', f'eye turn {oc}; referred by {refr} for {reason}'),
            (vaL, f'{od} {vr:.2f} logMAR; {os_} {vl:.2f} logMAR; best corrected'),
            ('Cover test 6 m', f'{dp} {unit}; {dc}'),
            ('Cover test 33 cm', f'{np_} {unit}; {nc}'),
            ('Cover test type', f'{cc}; alternate cover used'),
            (npcL, f'break at {npc} cm, recovery slightly later'),
            (stL, f'{stv} {sunit}; fly and circles'),
        ]
        rows = sh(rows, 40)
        head = f'{ref} | age {f["age_years"]} | {clinic}' if ref_first else f'{clinic} orthoptic exam, seen {day}\nPatient | {ref} | age {age}'
        text = head + '\nTest | Finding\n' + '\n'.join(f'{a} | {b}' for a, b in rows)
    elif layout == 1:
        s = [
            f'Per the history the eye turn is {oc}.',
            f'Best corrected acuity was {vr:.2f} logMAR in the {od if od != "OD" else "right eye"} and {vl:.2f} logMAR in the {os_ if os_ != "OS" else "left eye"}.',
            f'On cover testing at 6 m the deviation measured {dp} {unit} ({dc}).',
            f'At 33 cm it measured {np_} {unit} ({nc}).',
            f'Overall this was a {cc}.',
            f'{npcL} broke at {npc} cm.',
            f'{stL} was {stv} {sunit}.',
        ]
        s = sh(s, 50)
        if ref_first:
            first = f'{ref} is a {age}-year-old seen at {clinic} on {day} after referral by {refr} for {reason}.'
        else:
            first = f'Seen at {clinic} on {day}: the patient, {ref}, aged {age}, was sent by {refr} for {reason}.'
        text = first + ' ' + ' '.join(s)
    else:
        if ref_first:
            d1 = f'=== Referral note ===\n{ref}, age {age}. Sent by {refr} for {reason}. Turn is {oc}.'
        else:
            d1 = f'=== Referral note ===\nReferral from {refr} to {clinic} for {reason}; patient {ref}, age {age}. Turn is {oc}.'
        docs = [
            f'=== Acuity sheet ===\n{vaL} best corrected, logMAR: {od} {vr:.2f}, {os_} {vl:.2f}. Seen {day}.',
            f'=== Cover test worksheet ===\nAt 6 m: {dp} {unit}, {dc}. At 33 cm: {np_} {unit}, {nc}. Finding: {cc}.',
            f'=== Binocular function ===\n{npcL}: {npc} cm break. {stL}: {stv} {sunit}.',
        ]
        text = d1 + '\n' + '\n'.join(sh(docs, 60))
    return f, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        f, t = make(a.seed, n)
        print(json.dumps({'id': f'd-s{a.seed}-t813-{n:02d}', 'sample_no': 813, 'input': t, 'facts': f}))


main()
