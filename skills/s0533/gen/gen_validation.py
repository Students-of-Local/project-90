import argparse
import hashlib
import json
import sys

TYPES = ['microarray', 'genomic_sequence', 'proteomics']
CUES = {
    'microarray': ['microarray'],
    'genomic_sequence': ['genomic sequence', 'sequence', 'genomic'],
    'proteomics': ['proteomics', 'protein']
}
PATTERNS = [
    ['case', 'control'],
    ['case', 'control', 'other'],
    ['control', 'case'],
    ['other', 'case', 'control'],
    ['case', 'other'],
    ['control', 'other'],
    ['case', 'control'],
    ['other', 'control', 'case'],
    ['case', 'control', 'other'],
    ['control', 'case', 'other']
]
PURPOSES = [
    'clinical biomarker validation',
    'basic research on pathway activation',
    'clinical trial stratification',
    'basic research into gene regulation',
    'clinical diagnostics assay development',
    'basic research on protein interactions',
    'clinical response monitoring',
    'basic research on cellular stress'
]
STUDIES = [
    'BR-4821', 'CL-1937', 'BR-7350', 'CL-2864',
    'BR-1198', 'CL-6042', 'BR-9276', 'CL-3510',
    'BR-6643', 'CL-8085'
]

def digest(seed, n, suffix):
    return hashlib.sha256(f'{seed}-{n}-{suffix}'.encode()).digest()

def make_facts(seed, n):
    d = digest(seed, n, 'facts')
    dtype = TYPES[(d[0] + n) % len(TYPES)]
    pat = PATTERNS[(d[1] + n) % len(PATTERNS)]
    counts = []
    for j in range(len(pat)):
        b = digest(seed, n, f'g{j}')
        counts.append(4 + b[0] % 9)
    groups = [{'group': g, 'n': c} for g, c in zip(pat, counts)]
    sample_count = sum(counts)
    fb = digest(seed, n, 'feat')
    feature_count = 8000 + int.from_bytes(fb[:4], 'big') % 192000
    tb = digest(seed, n, 'thr')
    threshold = round(18.0 + (tb[0] % 180) / 10.0, 1)
    scores = []
    for i in range(sample_count):
        qb = digest(seed, n, f'q{i}')
        val = threshold - 4.0 + (qb[0] % 130) / 10.0
        scores.append(round(val, 1))
    return {
        'dataset_type': dtype,
        'sample_count': sample_count,
        'feature_count': feature_count,
        'groups': groups,
        'quality_scores': scores,
        'quality_threshold': threshold
    }

def render(idx, f, study, purpose, cue):
    sc = f['sample_count']
    fc = f['feature_count']
    groups = f['groups']
    scores = f['quality_scores']
    th = f['quality_threshold']
    gs = ', '.join('{0} {1}'.format(g['group'], g['n']) for g in groups)
    ss = ', '.join('{:.1f}'.format(x) for x in scores)
    fcs = '{:,}'.format(fc)
    ths = '{:.1f}'.format(th)
    if idx == 0:
        return f'LAB RUN MANIFEST\nStudy: {study}\nPurpose: {purpose}\nAssay: {cue}\nSamples: {sc}\nGroup allocation: {gs}\nFeatures measured: {fcs}\nPer-sample QC scores: {ss}\nMinimum mean QC: {ths}\n'
    if idx == 1:
        return f'Sequencing core intake sheet\nProject {study} ({purpose})\nLibrary type: {cue}\nTotal libraries: {sc}\nBatches: {gs}\nReads/features profiled: {fcs}\nQC score column: {ss}\nPass floor: {ths}\n'
    if idx == 2:
        return f'Proteomics QC packet\nRun {study}\nClinical question: {purpose}\nAssay panel: {cue}\nSpecimens: {sc}\nCohort split: {gs}\nPeptide/protein features: {fcs}\nQuality metrics: {ss}\nAcceptance threshold: {ths}\n'
    if idx == 3:
        return f'Microarray batch record\nBatch {study}\nResearch aim: {purpose}\nPlatform: {cue}\nHybridizations: {sc}\nDesign: {gs}\nProbe count: {fcs}\nQC values: {ss}\nCutoff: {ths}\n'
    if idx == 4:
        return f'Core facility work order\nOrder {study}\nObjective: {purpose}\nData class: {cue}\nSamples received: {sc}\nAssignment: {gs}\nMeasured features: {fcs}\nScore log: {ss}\nRequired minimum: {ths}\n'
    if idx == 5:
        return f'Instrument export header\n{study} / {purpose}\nRun mode: {cue}\nSample total: {sc}\nGroup counts -> {gs}\nFeature tally: {fcs}\nQuality array: {ss}\nThreshold: {ths}\n'
    if idx == 6:
        return f'Data management plan excerpt\nStudy code {study}\nAim: {purpose}\nDataset class: {cue}\nEnrolled samples: {sc}\nStrata: {gs}\nFeature dimension: {fcs}\nQC vector: {ss}\nMinimum acceptable: {ths}\n'
    if idx == 7:
        return f'Bioinformatics intake form\nTicket {study}\nGoal: {purpose}\nInput type: {cue}\nN samples: {sc}\nGroups: {gs}\nN features: {fcs}\nScores: {ss}\nFloor: {ths}\n'
    if idx == 8:
        return f'Lab notebook page\n{study}\n{purpose}\nMaterial: {cue}\nCount: {sc}\nBreakdown: {gs}\nDimensions: {fcs} features\nQC readings: {ss}\nLimit: {ths}\n'
    return f'Vendor service request\nRef {study}\nUse case: {purpose}\nService: {cue}\nUnits: {sc}\nAllocation: {gs}\nOutput features: {fcs}\nQuality readings: {ss}\nContract floor: {ths}\n'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        f = make_facts(args.seed, n)
        d = digest(args.seed, n, 'meta')
        study = STUDIES[d[2] % len(STUDIES)]
        purpose = PURPOSES[d[3] % len(PURPOSES)]
        cue = CUES[f['dataset_type']][d[4] % len(CUES[f['dataset_type']])]
        idx = n % 10
        inp = render(idx, f, study, purpose, cue)
        rid = 'v-533-{0:02d}-{1}'.format(n, d.hex()[:8])
        row = {'id': rid, 'sample_no': 533, 'input': inp, 'facts': f}
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')

if __name__ == '__main__':
    main()
