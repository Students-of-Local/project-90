import argparse
import hashlib
import json

COHORTS = [
    'Northwater Adult Cohort',
    'Cedar Ridge Heart Study',
    'Kiln River Biobank',
    'Stoneferry Metabolic Panel',
    'Larkspur Bench Registry',
    'Coldmill Population Project',
    'Ivy Reach Community Cohort',
    'Gray Harbor Health Study',
]
PLACES = [
    'Northwater Annex',
    'Cedar Ridge Hall',
    'Port Sable Office',
    'Stoneferry Wing',
    'Larkspur Bench',
    'Coldmill Station',
    'Ivy Reach Lab',
    'Gray Harbor Suite',
]
ANALYSTS = [
    'Mara Quill',
    'Owen Brant',
    'Priya Sen',
    'Helen Voss',
    'Luis Amaro',
    'Samira Adey',
    'Noah Pell',
    'Ruth Keene',
]
DATES = [
    '4 March 2024',
    '19 June 2023',
    '7 January 2025',
    '22 November 2022',
    '11 August 2024',
    '28 February 2023',
    '15 October 2025',
    '3 May 2024',
]
PLATFORMS = [
    'targeted amplicon panel',
    'global screening array',
    'whole-genome callset',
    'exome spike-in panel',
    'low-pass imputation freeze',
]
PACKETS = [
    'amber',
    'birch',
    'cedar',
    'drift',
    'ember',
    'flint',
    'grove',
    'haven',
    'indigo',
    'juniper',
    'kelp',
    'linen',
    'maple',
    'north',
    'otter',
    'poplar',
    'quartz',
    'river',
    'spruce',
    'thistle',
    'umber',
    'violet',
    'willow',
    'yarrow',
]


def allocate(total, q_thou, j_byte, jitter=True):
    q_thou = int(q_thou)
    if q_thou < 1:
        q_thou = 1
    if q_thou > 450:
        q_thou = 450
    p_thou = 1000 - q_thou
    w_hr = p_thou * p_thou
    w_ht = 2 * p_thou * q_thou
    w_ha = q_thou * q_thou
    w_sum = w_hr + w_ht + w_ha
    raw = (w_hr * total, w_ht * total, w_ha * total)
    floors = [r // w_sum for r in raw]
    rem = total - sum(floors)
    fracs = [r % w_sum for r in raw]
    order = sorted(range(3), key=lambda i: (fracs[i], -i), reverse=True)
    for i in range(rem):
        floors[order[i]] += 1
    hr, ht, ha = floors
    if jitter:
        j = (int(j_byte) % 5) - 2
        if j > 0:
            move = min(j, ht)
            ht -= move
            ha += move
        elif j < 0:
            move = min(-j, ha)
            ha -= move
            ht += move
    return hr, ht, ha


def set_alt(hr, ht, ha, target):
    total = hr + ht + ha
    if target < 0:
        target = 0
    if target > total:
        target = total
    rest = total - target
    base = hr + ht
    if rest == 0 or base <= 0:
        return rest, 0, target
    hr2 = (rest * hr) // base
    ht2 = rest - hr2
    return hr2, ht2, target


def sizes_for(layout, d):
    if layout == 4:
        return 36 + (d[4] % 15), 33 + (d[5] % 17)
    if layout == 8:
        return 2100 + (d[4] % 20) * 40, 2400 + (d[5] % 20) * 40
    if layout == 2:
        return 480 + (d[4] % 20) * 15, 640 + (d[5] % 20) * 15
    return 125 + (d[4] % 40) * 9, 160 + (d[5] % 45) * 8


def counts_for(layout, d):
    case_n, ctrl_n = sizes_for(layout, d)
    if layout == 2:
        case = allocate(case_n, 12 + (d[6] % 10), d[7], jitter=False)
        ctrl = allocate(ctrl_n, 8 + (d[8] % 6), d[9], jitter=False)
        case = set_alt(*case, 1 + (d[18] % 4))
        ctrl = set_alt(*ctrl, 0)
    else:
        case = allocate(case_n, 50 + (d[6] % 36) * 10, d[7], jitter=True)
        ctrl = allocate(ctrl_n, 50 + (d[8] % 36) * 10, d[9], jitter=True)
        if layout == 6:
            case = set_alt(*case, 0)
    case_hr, case_ht, case_ha = case
    ctrl_hr, ctrl_ht, ctrl_ha = ctrl
    if (case_hr, case_ht, case_ha, ctrl_hr, ctrl_ht, ctrl_ha) == (120, 60, 20, 150, 40, 10):
        case_hr -= 1
        case_ht += 1
    if min(case_hr, case_ht, case_ha, ctrl_hr, ctrl_ht, ctrl_ha) < 0:
        raise SystemExit('negative count')
    return case_hr, case_ht, case_ha, ctrl_hr, ctrl_ht, ctrl_ha


TEMPLATES = []

TEMPLATES.append('''
Work order, Maple Station Sequencing Core
Packet {batch}
Requester {analyst}
Bench {place}
Logged {date}
Cohort {cohort}
Assay: {platform}

The joint-calling freeze for one follow-up marker is on the shelf, and the legacy score script does not match this sampling frame. Standing order: Create or use statistical models for the analysis of genetic data. Create statistical models for the analysis of genetic data. For this work order, build a case-control genotype model with disease status as the outcome and three genotype classes as the predictor. Marker under the order: {variant}.

Call-set table for {variant}. The first data row is controls and the second is cases. Cases are case subjects and controls are control subjects. Reading across, the genotype columns are heterozygous, then homozygous for the alternate allele, then homozygous for the reference allele.

Arm | Heterozygous | Homozygous for the alternate allele | Homozygous for the reference allele
--- | --- | --- | ---
Controls | {ctrl_ht} | {ctrl_ha} | {ctrl_hr}
Cases | {case_ht} | {case_ha} | {case_hr}

Participants are unrelated adults enrolled in {cohort}. Calls that failed the cohort missingness screen were dropped before the table was written. Alignments follow the cohort reference sequence. Create the genotype model from this table and do not pull another marker into the fit.
''')

TEMPLATES.append('''
Statistical analysis plan excerpt
Study {cohort}
Custodian {analyst}
Office {place}
Effective {date}
Freeze {batch}
Assay: {platform}

The appendix already holds an additive logistic regression of case status on genotype dosage. Plan statement: Create or use statistical models for the analysis of genetic data. Use statistical models for the analysis of genetic data. Run that locked model. Do not rewrite the linear predictor, the covariate set, or the penalty. This excerpt only releases the genotype margin for {variant}.

Class listing for {variant}. Cases are case subjects and controls are control subjects. Controls are listed before cases. Inside each arm the order is homozygous for the alternate allele, then heterozygous, then homozygous for the reference allele.

controls | homozygous for the alternate allele | {ctrl_ha}
controls | heterozygous | {ctrl_ht}
controls | homozygous for the reference allele | {ctrl_hr}
cases | homozygous for the alternate allele | {case_ha}
cases | heterozygous | {case_ht}
cases | homozygous for the reference allele | {case_hr}

Relatedness pruning and the sex-concordance screen are already reflected in the listing. Ancestry adjustment stays inside the locked model and is not re-estimated here. Use the model on {variant} alone and file the coefficient summary with packet {batch}.
''')

TEMPLATES.append('''
Data deposit memo
Shelf for {cohort}
Coordinating center {place}
Archivist {analyst}
Deposit {batch}
Received {date}
Platform: {platform}

No fitted association model is stored for the deposited marker. Deposit charge: Create or use statistical models for the analysis of genetic data. Create statistical models for the analysis of genetic data. Fit a new logistic model with a general genotype factor, comparing case subjects with control subjects, on the tally below. The marker filter on the deposit is {variant}.

Codebook. Column arm is cases or controls. Cases are case subjects and controls are control subjects. Column genotype names the class: homozygous for the reference allele, heterozygous, or homozygous for the alternate allele. Column participants is how many unrelated adults in that arm have that genotype. The file is tab-separated and lists every non-missing class at {variant}.

arm{tab}genotype{tab}participants
controls{tab}homozygous for the alternate allele{tab}{ctrl_ha}
cases{tab}homozygous for the alternate allele{tab}{case_ha}
controls{tab}heterozygous{tab}{ctrl_ht}
cases{tab}heterozygous{tab}{case_ht}
controls{tab}homozygous for the reference allele{tab}{ctrl_hr}
cases{tab}homozygous for the reference allele{tab}{case_hr}

Strand is the cohort forward strand on the cohort reference sequence. Kinship pruning was applied before export. Create the logistic model from the participants column. Other loci were not included in this deposit.
''')

TEMPLATES.append('''
Mail note from the phenotype desk
From {analyst}
Desk {place}
Sent {date}
Study {cohort}
Array: {platform}
Thread {batch}

The analysis library already contains the cohort logistic model with additive genotype dosage. Desk request: Create or use statistical models for the analysis of genetic data. Use statistical models for the analysis of genetic data. Please run that library model on {variant}. Do not refit the penalty or swap the covariate list. The phenotype desk pasted the csv register the script expects. In the status column, cases are case subjects and controls are control subjects.

status, genotype class, headcount
cases, homozygous for the alternate allele, {case_ha}
controls, homozygous for the alternate allele, {ctrl_ha}
cases, heterozygous, {case_ht}
controls, heterozygous, {ctrl_ht}
cases, homozygous for the reference allele, {case_hr}
controls, homozygous for the reference allele, {ctrl_hr}

Identity failures were removed before the paste. Adults only, from {cohort}. I need the library-model summary for {variant} before freeze {batch} closes, and I do not need a second marker.
''')

TEMPLATES.append('''
Bench notebook page
{cohort} genetics bench
Site {place}
Writer {analyst}
Entry {date}
Page {batch}
Chemistry: {platform}

The borrowed screening test assumes a sampling frame we did not use, so the page is a request to start over. Notebook charge: Create or use statistical models for the analysis of genetic data. Create statistical models for the analysis of genetic data. Build a trend model with ordered genotype scores for marker {variant}. The hand grid on this page is the only count source. The control arm was drawn from the same clinics as the case arm, and call review finished before this page was written.

How to read the grid. Row one is cases, and cases are case subjects. Row two is controls, and controls are control subjects. Column one is homozygous for the alternate allele. Column two is homozygous for the reference allele. Column three is heterozygous.

{case_ha} {case_hr} {case_ht}
{ctrl_ha} {ctrl_hr} {ctrl_ht}

The people in the grid are unrelated adults from {cohort}. Genotypes are unphased diploid calls on the cohort reference sequence. Create the trend model from the grid. Do not borrow coefficients from the screening script that this page replaces.
''')

TEMPLATES.append('''
Manuscript response packet
{cohort} submission
Assembler {analyst}
Office {place}
Compiled {date}
Bundle {batch}
Genotyping: {platform}

Reviewer two asked for the pre-specified test rather than a post-hoc allele tally. Response charge: Create or use statistical models for the analysis of genetic data. Use statistical models for the analysis of genetic data. The methods name a Cochran-Armitage trend test, and that is the model to run. The marker in the query is {variant}. The editor asked that no new covariate be added in revision.

Count block for {variant}. Cases are case subjects and controls are control subjects. Each arm is a line. After the arm name, the figures run homozygous for the alternate allele, then heterozygous, then homozygous for the reference allele.

Cases {case_ha} {case_ht} {case_hr}
Controls {ctrl_ha} {ctrl_ht} {ctrl_hr}

The lines count unrelated adults who passed the marker call filter in {cohort}. Strand follows the cohort reference sequence. Use the trend model on {variant} and keep every other assayed marker out of the response.
''')

TEMPLATES.append('''
Huddle minutes
{cohort}
Room {place}
Chair {analyst}
Held {date}
Docket {batch}
Data origin: {platform}

The room rejected an allele-count summary as the primary analysis. Huddle charge: Create or use statistical models for the analysis of genetic data. Create statistical models for the analysis of genetic data. The model to create is a logistic regression with a recessive code: homozygous for the alternate allele versus the other genotype classes, among case subjects and control subjects. Locus named in the docket: {variant}.

Case block for {variant}. Cases are case subjects. Inside the block the order is heterozygous, then homozygous for the reference allele, then homozygous for the alternate allele.
cases | heterozygous | {case_ht}
cases | homozygous for the reference allele | {case_hr}
cases | homozygous for the alternate allele | {case_ha}

Control block for {variant}. Controls are control subjects. Inside the block the order is homozygous for the alternate allele, then homozygous for the reference allele, then heterozygous.
controls | homozygous for the alternate allele | {ctrl_ha}
controls | homozygous for the reference allele | {ctrl_hr}
controls | heterozygous | {ctrl_ht}

Minutes close on that decision. Adults in {cohort} only, unrelated after the kinship screen. Create the recessive logistic model on these two blocks and on no other locus.
''')

TEMPLATES.append('''
Shipment log
Vendor delivery into {cohort}
Receiving lab {place}
Receiver {analyst}
Arrived {date}
Bill {batch}
Product: {platform}

The consortium library holds an additive genotype likelihood-ratio model, and the weights stay as shipped. Manifest charge: Create or use statistical models for the analysis of genetic data. Use statistical models for the analysis of genetic data. Apply that library model to the manifest marker {variant}. Do not re-estimate the weights on this delivery. On these lines, cases are case subjects and controls are control subjects.

Delivery lines for {variant}. Each case class is paired with the same control class. The class order is homozygous for the reference allele, then heterozygous, then homozygous for the alternate allele.

cases | homozygous for the reference allele | {case_hr}
controls | homozygous for the reference allele | {ctrl_hr}
cases | heterozygous | {case_ht}
controls | heterozygous | {ctrl_ht}
cases | homozygous for the alternate allele | {case_ha}
controls | homozygous for the alternate allele | {ctrl_ha}

Plate-level identity swaps were pulled before the manifest was sealed. Calls are unphased and sit on the cohort reference sequence. Use the consortium model on {variant}. The bill {batch} does not cover a second locus.
''')

TEMPLATES.append('''
Quarterly scientific report
{cohort}
Writing office {place}
Author {analyst}
Issued {date}
Report code {batch}
Laboratory platform: {platform}

Marker {variant} cleared design review this quarter, and no association model has been estimated for it yet. Report charge: Create or use statistical models for the analysis of genetic data. Create statistical models for the analysis of genetic data. The model for this report is a case-control logistic model with genotype class as a factor. The tally below is the full non-missing set of adult case subjects and control subjects.

Table for {variant}. Rows are genotype classes and columns are recruitment arms. Cases are case subjects and controls are control subjects. The class order down the page is homozygous for the alternate allele, then homozygous for the reference allele, then heterozygous.

Genotype class | Cases | Controls
--- | --- | ---
Homozygous for the alternate allele | {case_ha} | {ctrl_ha}
Homozygous for the reference allele | {case_hr} | {ctrl_hr}
Heterozygous | {case_ht} | {ctrl_ht}

Kinship pruning is already applied in {cohort}. Create the logistic model for {variant} from this table. Other markers assayed on the {platform} stay outside this quarter.
''')

TEMPLATES.append('''
Tracker ticket {batch}
Queue {cohort}
Assignee {analyst}
Site {place}
Opened {date}
Calls from the {platform}

The methods board already approved a Pearson genotype chi-square on the three-by-two table of genotype class by case status. Ticket charge: Create or use statistical models for the analysis of genetic data. Use statistical models for the analysis of genetic data. Run that approved model. The script reads the register in the order printed here, and the locus field is {variant}. Cases are case subjects and controls are control subjects.

Register for {variant}. The six lines are cases heterozygous, controls heterozygous, cases homozygous for the reference allele, controls homozygous for the alternate allele, cases homozygous for the alternate allele, and controls homozygous for the reference allele.

cases | heterozygous | {case_ht}
controls | heterozygous | {ctrl_ht}
cases | homozygous for the reference allele | {case_hr}
controls | homozygous for the alternate allele | {ctrl_ha}
cases | homozygous for the alternate allele | {case_ha}
controls | homozygous for the reference allele | {ctrl_hr}

Phenotypes were abstracted at {place}. Participants are unrelated adults in {cohort}. Use the approved chi-square model for {variant} and leave every other ticket in the queue untouched.
''')


def render(layout, ctx):
    return TEMPLATES[layout].format(**ctx).strip()


def make_row(seed, n):
    d = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    layout = n % 10
    rs_num = 10000 + (int.from_bytes(d[0:4], 'big') % 90000000)
    variant = 'rs' + str(rs_num)
    case_hr, case_ht, case_ha, ctrl_hr, ctrl_ht, ctrl_ha = counts_for(layout, d)
    ctx = {
        'variant': variant,
        'case_hr': str(case_hr),
        'case_ht': str(case_ht),
        'case_ha': str(case_ha),
        'ctrl_hr': str(ctrl_hr),
        'ctrl_ht': str(ctrl_ht),
        'ctrl_ha': str(ctrl_ha),
        'cohort': COHORTS[d[10] % len(COHORTS)],
        'place': PLACES[d[11] % len(PLACES)],
        'analyst': ANALYSTS[d[12] % len(ANALYSTS)],
        'date': DATES[d[13] % len(DATES)],
        'platform': PLATFORMS[d[14] % len(PLATFORMS)],
        'batch': PACKETS[d[15] % len(PACKETS)],
        'tab': chr(9),
    }
    text = render(layout, ctx)
    facts = {
        'variant_id': variant,
        'case_hom_ref': case_hr,
        'case_het': case_ht,
        'case_hom_alt': case_ha,
        'control_hom_ref': ctrl_hr,
        'control_het': ctrl_ht,
        'control_hom_alt': ctrl_ha,
    }
    return {
        'id': 'v-s537-{n:02d}'.format(n=n),
        'sample_no': 537,
        'input': text,
        'facts': facts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args(argv)
    rows = []
    seen = set()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        key = ' '.join(row['input'].lower().split())
        if key in seen:
            raise SystemExit('duplicate input')
        seen.add(key)
        rows.append(row)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
