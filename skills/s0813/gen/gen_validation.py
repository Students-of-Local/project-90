import argparse
import hashlib
import json

SAMPLE_NO = 813

ONSET = {
    'long_standing': ['long-standing', 'present since childhood'],
    'recent': ['recent onset', 'noticed within the last weeks']
}
DIST = {
    'eso': ['eso at distance', 'convergent at 6 m'],
    'exo': ['exo at distance', 'divergent at 6 m'],
    'none': ['no deviation at distance', 'straight at 6 m']
}
NEAR = {
    'eso': ['eso at near', 'convergent at 33 cm'],
    'exo': ['exo at near', 'divergent at 33 cm'],
    'none': ['no deviation at near', 'straight at 33 cm']
}
CONTROL = {
    'manifest': ['manifest deviation', 'tropia on cover test'],
    'latent': ['latent deviation', 'phoria on cover test']
}

def get_digest(seed, i):
    return hashlib.sha256(f'{seed}-{SAMPLE_NO}-{i}'.encode()).digest()

def make_case(seed, i):
    d = get_digest(seed, i)
    onset_val = 'long_standing' if i % 2 == 0 else 'recent'
    onset_cue = ONSET[onset_val][d[0] % len(ONSET[onset_val])]
    dist_val = ('eso', 'exo', 'none')[i % 3]
    dist_cue = DIST[dist_val][d[1] % len(DIST[dist_val])]
    near_val = ('exo', 'none', 'eso')[i % 3]
    near_cue = NEAR[near_val][d[2] % len(NEAR[near_val])]
    control_val = 'manifest' if i % 2 == 0 else 'latent'
    control_cue = CONTROL[control_val][d[3] % len(CONTROL[control_val])]
    age = 4 + int.from_bytes(d[4:6], 'big') % 67
    va_r = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0)[d[6] % 10]
    va_l = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0)[d[7] % 10]
    dist_pd = 0 if dist_val == 'none' else 2 + d[8] % 28
    near_pd = 0 if near_val == 'none' else 2 + d[9] % 38
    npc = 3 + d[10] % 18
    stereo = (20, 30, 40, 50, 60, 80, 100, 120, 160, 200, 250, 300, 400)[d[11] % 13]
    prefix = ('OR', 'OP', 'OC', 'OV', 'OT')[d[12] % 5]
    patient_ref = f'Chart {prefix}-{20000 + i * 97 + d[13] % 90}'
    facts = {
        'patient_ref': patient_ref,
        'age_years': age,
        'onset': onset_val,
        'va_right_logmar': va_r,
        'va_left_logmar': va_l,
        'distance_pd': dist_pd,
        'distance_direction': dist_val,
        'near_pd': near_pd,
        'near_direction': near_val,
        'control': control_val,
        'npc_cm': npc,
        'stereo_arcsec': stereo
    }
    template = i % 5
    if template == 0:
        text = f'''Orthoptic Clinic Letter
Re: {patient_ref}. Age {age} years. The history is {onset_cue}. 
Best corrected visual acuity is {va_r:.2f} logMAR in the right eye and {va_l:.2f} logMAR in the left eye. 
On cover testing at 6 m there is {dist_pd} prism dioptres, {dist_cue}. 
At 33 cm there is {near_pd} prism dioptres, {near_cue}. 
The cover test shows {control_cue}. 
Near point of convergence break is {npc} cm. Best stereoacuity is {stereo} seconds of arc.'''
    elif template == 1:
        text = f'''ORTHOPTIC WORKSHEET
Patient {patient_ref}; age {age}. Onset: {onset_cue}.
Acuity (logMAR) R {va_r:.2f} L {va_l:.2f}.
6 m cover test: {dist_pd} pd {dist_cue}; 33 cm cover test: {near_pd} pd {near_cue}.
Control: {control_cue}. NPC break {npc} cm. Stereo {stereo} arcsec.'''
    elif template == 2:
        text = f'''Referral for orthoptic interpretation
Chart reference: {patient_ref}
Age: {age}
Symptom history: {onset_cue}
Right acuity: {va_r:.2f} logMAR; left acuity: {va_l:.2f} logMAR
Distance cover test: {dist_pd} prism dioptres, {dist_cue}
Near cover test: {near_pd} prism dioptres, {near_cue}
Cover test control: {control_cue}
Convergence break: {npc} cm
Stereoacuity: {stereo} seconds of arc'''
    elif template == 3:
        text = f'''Discharge summary for {patient_ref}, age {age}. History: {onset_cue}. 
Visual acuities were {va_r:.2f} logMAR right and {va_l:.2f} logMAR left. 
The 6 m cover test measured {dist_pd} prism dioptres with {dist_cue}; 
the 33 cm cover test measured {near_pd} prism dioptres with {near_cue}. 
This was a {control_cue}. 
Near point of convergence break was {npc} cm and best stereoacuity was {stereo} seconds of arc.'''
    else:
        text = f'''Exam flow sheet
Stereoacuity {stereo} arcsec; NPC break {npc} cm; control {control_cue}; 
near {near_pd} pd {near_cue}; distance {dist_pd} pd {dist_cue}; 
age {age}; patient {patient_ref}; onset {onset_cue}; 
acuity left {va_l:.2f} logMAR, right {va_r:.2f} logMAR.'''
    return facts, text

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    for i in range(args.per_task):
        facts, text = make_case(args.seed, i)
        row = {
            'id': f'v-s0813-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts
        }
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
