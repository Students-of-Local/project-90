import argparse
import hashlib
import json
import sys

SAMPLE_NO = 180
NL = chr(10)


def digest_for(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Draw:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def word(self):
        digest = digest_for(self.seed, self.n)
        self.n += 1
        return int.from_bytes(digest[:8], 'big')

    def randint(self, lo, hi):
        span = hi - lo + 1
        return lo + (self.word() % span)

    def choice(self, options):
        return options[self.word() % len(options)]


def fmt_int(value, grouped):
    if grouped and abs(value) >= 1000:
        return f'{value:,}'
    return str(value)


def fmt_rate(value):
    return f'{float(value):.1f}'


def fmt_percent(value, as_word):
    number = float(value)
    if abs(number - round(number)) < 1e-9:
        body = str(int(round(number)))
    else:
        body = f'{number:.1f}'
    if as_word:
        return body + ' percent'
    return body + '%'


def make_facts(seed, index):
    draw = Draw(seed, 100000 + index * 100)
    kind = index % 10
    if kind == 0:
        units = draw.randint(5, 40) * 1000
        complaints = 0
        inspections_total = draw.randint(10, 40)
        inspections_on_time = inspections_total - draw.randint(1, 5)
        deviation_target = draw.randint(1, 5)
        deviations = deviation_target + draw.randint(1, 6)
        complaint_target = draw.choice((1.0, 1.5, 2.0, 2.5, 3.0))
        on_time_target = draw.choice((90.0, 95.0, 98.0))
    elif kind == 1:
        units = draw.randint(1500, 20000)
        complaints = draw.randint(1, 25)
        inspections_total = draw.randint(5, 30)
        inspections_on_time = inspections_total
        deviations = 0
        deviation_target = draw.randint(1, 6)
        complaint_target = draw.choice((0.5, 1.5, 2.5))
        on_time_target = draw.choice((95.0, 99.0))
    elif kind == 2:
        units = draw.randint(3000, 60000)
        complaints = draw.randint(1, 40)
        inspections_total = draw.randint(4, 25)
        inspections_on_time = 0
        deviations = draw.randint(1, 8)
        deviation_target = deviations + draw.randint(1, 5)
        complaint_target = draw.choice((2.0, 3.5, 5.0))
        on_time_target = draw.choice((85.0, 90.0, 95.0))
    elif kind == 3:
        units = draw.randint(4000, 25000)
        complaints = draw.randint(2, 30)
        inspections_total = draw.randint(8, 36)
        inspections_on_time = draw.randint(1, inspections_total - 1)
        deviation_target = draw.randint(1, 9)
        deviations = deviation_target
        complaint_target = draw.choice((1.0, 2.0, 4.0))
        on_time_target = draw.choice((92.5, 97.5))
    elif kind == 4:
        units = draw.randint(10, 80) * 500
        complaints = draw.randint(1, 15)
        inspections_total = draw.randint(6, 40)
        inspections_on_time = inspections_total - 1
        deviations = draw.randint(0, 3)
        deviation_target = deviations + draw.randint(1, 4)
        complaint_target = draw.choice((1.5, 2.0, 3.0))
        on_time_target = 100.0
    elif kind == 5:
        units = draw.randint(180, 950)
        complaints = draw.randint(1, 7)
        inspections_total = draw.randint(3, 12)
        inspections_on_time = draw.randint(0, inspections_total)
        deviations = draw.randint(0, 3)
        deviation_target = draw.randint(0, 4)
        complaint_target = draw.choice((0.5, 1.5, 2.5))
        on_time_target = draw.choice((90.0, 95.0, 99.0))
    elif kind == 6:
        units = draw.randint(120, 480) * 1000
        complaints = draw.randint(50, 400)
        inspections_total = draw.randint(20, 80)
        inspections_on_time = draw.randint(0, inspections_total - 1)
        deviations = draw.randint(5, 20)
        deviation_target = draw.randint(1, 4)
        complaint_target = draw.choice((0.5, 1.0, 1.5))
        on_time_target = draw.choice((98.0, 99.0, 99.5))
    elif kind == 7:
        units = draw.randint(2000, 15000)
        complaints = draw.randint(1, 12)
        inspections_total = draw.randint(5, 20)
        inspections_on_time = inspections_total
        deviations = 0
        deviation_target = 0
        complaint_target = draw.choice((1.0, 2.0, 3.5))
        on_time_target = draw.choice((95.0, 97.5))
    elif kind == 8:
        units = draw.randint(6000, 30000)
        complaints = draw.randint(0, 20)
        inspections_total = draw.randint(7, 28)
        inspections_on_time = draw.randint(0, inspections_total - 1)
        deviations = draw.randint(1, 9)
        deviation_target = 0
        complaint_target = draw.choice((2.0, 2.5, 4.5))
        on_time_target = draw.choice((88.0, 92.5, 96.0))
    else:
        units = draw.randint(1100, 9900)
        complaints = draw.randint(3, 18)
        inspections_total = draw.randint(9, 33)
        inspections_on_time = draw.randint(1, inspections_total)
        deviations = draw.randint(2, 7)
        deviation_target = draw.randint(2, 10)
        complaint_target = draw.choice((0.5, 1.5, 3.5, 6.0))
        on_time_target = draw.choice((92.5, 97.5, 99.5))
    if units == 1000:
        units = 1001
    return {
        'units_shipped': int(units),
        'complaints': int(complaints),
        'inspections_total': int(inspections_total),
        'inspections_on_time': int(inspections_on_time),
        'deviations': int(deviations),
        'complaint_target_per_1000': float(complaint_target),
        'on_time_target_percent': float(on_time_target),
        'deviation_target': int(deviation_target),
    }


def pack(lines):
    return NL.join(lines)


def render(index, facts):
    grouped = (index % 10) in (0, 2, 4, 6, 8)
    units = fmt_int(facts['units_shipped'], grouped)
    complaints = fmt_int(facts['complaints'], False)
    scheduled = fmt_int(facts['inspections_total'], False)
    on_time = fmt_int(facts['inspections_on_time'], False)
    deviations = fmt_int(facts['deviations'], False)
    cap = fmt_int(facts['deviation_target'], False)
    rate = fmt_rate(facts['complaint_target_per_1000'])
    as_word = (index % 10) in (1, 2, 5, 8, 9)
    percent = fmt_percent(facts['on_time_target_percent'], as_word)
    builders = (
        letter_track,
        worksheet_develop,
        register_track,
        email_develop,
        handover_track,
        codebook_develop,
        delivery_track,
        procedure_develop,
        workbook_track,
        minutes_develop,
    )
    return builders[index % 10](
        units,
        complaints,
        scheduled,
        on_time,
        deviations,
        cap,
        rate,
        percent,
    )


def letter_track(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Marrow Creek Filling Plant',
        'Office of Regulatory Affairs',
        'Period packet for the spring cycle',
        '',
        'Use this packet to track quality metrics for Marrow Creek.',
        'The desks sent source books rather than a calculated score.',
        '',
        f'The deviation cabinet still holds {deviations} open quality deviations after the cycle review.',
        f'The maximum acceptable open deviations for this metric is {cap} on the plant manual card.',
        '',
        f'The inspection board shows {scheduled} inspections scheduled for the cycle.',
        f'The closeout log shows {on_time} inspections completed on or before the due date.',
        f'The target on-time inspection percent for tracking is {percent} on the manual card.',
        '',
        f'The distribution book records {units} units shipped for the cycle.',
        f'Customer service logged {complaints} customer complaints against that book.',
        f'The target complaints per 1,000 units shipped is {rate} on the manual card.',
        '',
        'Track the quality metrics from the cabinet, the inspection board, and the distribution book.',
        'Prepared by Q Pell',
    ])


def worksheet_develop(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Sable Point Devices',
        'Metric development worksheet',
        'Campaign Oak',
        '',
        'Regulatory affairs will develop quality metrics for Sable Point.',
        'Part A writes the definitions.',
        'Part B is the baseline period those metrics must be able to read.',
        'Part B is a source book, not a finished score.',
        '',
        'Part A. Definitions under development',
        f'Complaint ceiling at {rate} target complaints per 1,000 units shipped',
        f'On-time inspection floor at {percent} target on-time inspection percent',
        f'Deviation ceiling at {cap} maximum acceptable open deviations',
        '',
        'Part B. Baseline books',
        f'Shipping ledger entry for units shipped {units}',
        f'Complaint file room entry for customer complaints {complaints}',
        f'Visit planner entry for inspections scheduled {scheduled}',
        f'Visit planner entry for inspections completed on or before the due date {on_time}',
        f'Deviation log entry for open quality deviations {deviations}',
        '',
        'Develop the quality metrics from Part A and Part B before the manual is issued.',
        'Drafter M Cho',
    ])


def register_track(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Kite Harbor Assembly',
        'Quality register folio lettered C',
        '',
        'This register is how the site will track quality metrics for the filing period.',
        'Each line is taken from a source book.',
        'The register does not store a reduced rate.',
        '',
        f'Line A customer complaints {complaints}',
        f'Line B units shipped {units}',
        f'Line C inspections completed on or before the due date {on_time}',
        f'Line D inspections scheduled {scheduled}',
        f'Line E maximum acceptable open deviations {cap}',
        f'Line F open quality deviations {deviations}',
        f'Line G target on-time inspection percent {percent}',
        f'Line H target complaints per 1,000 units shipped {rate}',
        '',
        'Track the quality metrics from lines A through H.',
        'Clerk R Adel',
    ])


def email_develop(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'From L Okonkwo, Regulatory Affairs',
        'To the quality desk at Red Lantern Contract Packer',
        'Subject Develop quality metrics for Red Lantern',
        '',
        'We need to develop quality metrics from the attachment covers.',
        'Do not send a sheet that already has rates filled in.',
        'I need the source covers as they were printed.',
        '',
        f'The shipping cover shows {units} units shipped for the filing window.',
        f'The complaint inbox cover shows {complaints} customer complaints.',
        f'The deviation log cover shows {deviations} open quality deviations.',
        f'The policy card we will encode allows {cap} maximum acceptable open deviations.',
        f'The inspection closeout cover shows {on_time} inspections completed on or before the due date.',
        f'The same closeout cover shows {scheduled} inspections scheduled.',
        f'The policy card sets {rate} as the target complaints per 1,000 units shipped.',
        f'The policy card also sets {percent} as the target on-time inspection percent.',
        '',
        'Develop the quality metrics once those covers are the only inputs.',
        'L Okonkwo',
    ])


def handover_track(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Northglass Vials',
        'Night-shift handover for the regulatory affairs board',
        'Window named week lettered G',
        '',
        'Please track quality metrics after this shift.',
        'The notes are raw counts.',
        'I did not work out the rates.',
        '',
        f'The inspection slate carried {scheduled} inspections scheduled.',
        f'The slate closed with {on_time} inspections completed on or before the due date.',
        f'The standing target on-time inspection percent is {percent} for this board.',
        f'Open quality deviations at handover were {deviations} on the sticky log.',
        f'The maximum acceptable open deviations on the sticky log is {cap} for the board.',
        f'The spindle holds {complaints} customer complaints for the window.',
        f'The target complaints per 1,000 units shipped stays {rate} for the board.',
        f'Distribution closed the window at {units} units shipped.',
        '',
        'Track the quality metrics in the morning review from these notes.',
        'Handover by S Voss',
    ])


def codebook_develop(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Bramble Lot Warehouse',
        'Raw file qraw-bramble with codebook qb-lettered',
        '',
        'Use this raw file and codebook to develop quality metrics.',
        'The record holds source fields only.',
        'It does not hold a computed complaint rate or a computed on-time result.',
        '',
        'Codebook',
        'evt_open means open quality deviations in the period.',
        'ship_qty means units shipped in the period.',
        'cmp_files means customer complaints in the period.',
        'evt_cap means the maximum acceptable open deviations.',
        'time_floor means the target on-time inspection percent.',
        'cmp_cap means the target complaints per 1,000 units shipped.',
        'late_ok means inspections completed on or before the due date.',
        'visit_n means inspections scheduled.',
        '',
        'Record',
        f'evt_open {deviations}',
        f'ship_qty {units}',
        f'cmp_files {complaints}',
        f'evt_cap {cap}',
        f'time_floor {percent}',
        f'cmp_cap {rate}',
        f'late_ok {on_time}',
        f'visit_n {scheduled}',
        '',
        'Develop the quality metrics by applying the codebook to the record.',
        'Filed by H Brant',
    ])


def delivery_track(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Copperline Coatings',
        'Outbound delivery log',
        'Campaign lettered N',
        '',
        'Regulatory affairs keeps this log, with the clipped slates, to track quality metrics.',
        'The figures are desk counts.',
        'No one has reduced them to a rate.',
        '',
        'Delivery log',
        f'Units shipped {units}',
        '',
        'Complaint slate clipped to the log',
        f'Customer complaints {complaints}',
        '',
        'Inspection slate',
        f'Inspections scheduled {scheduled}',
        f'Inspections completed on or before the due date {on_time}',
        '',
        'Deviation slate',
        f'Open quality deviations {deviations}',
        f'Maximum acceptable open deviations {cap}',
        '',
        'Target card on the log board',
        f'Target complaints per 1,000 units shipped {rate}',
        f'Target on-time inspection percent {percent}',
        '',
        'Track the quality metrics for Copperline from the log and the slates.',
        'Log kept by T Iqbal',
    ])


def procedure_develop(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Yellowdock Labs',
        'Draft procedure for the quality metric section',
        'Status under development and not issued',
        '',
        'This draft says how Yellowdock will develop quality metrics.',
        'Clause one holds the definitions being written.',
        'Clause two holds the trial period source figures those definitions must read.',
        'Clause two is not an example result.',
        '',
        'Clause one. Ceilings inside the metric',
        f'The target on-time inspection percent is {percent} in clause one.',
        f'The target complaints per 1,000 units shipped is {rate} in clause one.',
        f'The maximum acceptable open deviations is {cap} in clause one.',
        '',
        'Clause two. Trial period books',
        f'The deviation book shows {deviations} open quality deviations for the trial.',
        f'The inspection book shows {on_time} inspections completed on or before the due date.',
        f'The inspection book also shows {scheduled} inspections scheduled for the trial.',
        f'The complaint book shows {complaints} customer complaints for the trial.',
        f'The shipping book shows {units} units shipped for the trial.',
        '',
        'Develop the quality metrics so a later period can be read the same way.',
        'Drafter N Ferris',
    ])


def workbook_track(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Plover Bay Sterile',
        'Audit workbook page',
        'Window named rotation North',
        '',
        'Track quality metrics while the audit is open.',
        'Copy nothing from a summary dashboard.',
        'The cells below are the workbook entries from the source logs.',
        '',
        'Cell block',
        f'customer complaints {complaints}',
        f'maximum acceptable open deviations {cap}',
        f'units shipped {units}',
        f'inspections completed on or before the due date {on_time}',
        f'inspections scheduled {scheduled}',
        f'target complaints per 1,000 units shipped {rate}',
        f'target on-time inspection percent {percent}',
        f'open quality deviations {deviations}',
        '',
        'Track the quality metrics at Plover Bay from this workbook page.',
        'Reviewer A Duarte',
    ])


def minutes_develop(units, complaints, scheduled, on_time, deviations, cap, rate, percent):
    return pack([
        'Ashwind Components',
        'Quality council minutes',
        'Session named the council period',
        '',
        'The council met to develop quality metrics for the Ashwind manual.',
        'Each speaker read a source book.',
        'No combined score was presented.',
        '',
        f'C Holm from distribution reported {units} units shipped in the period.',
        f'S Voss from inspection planning reported {scheduled} inspections scheduled.',
        f'H Brant from the deviation board reported {deviations} open quality deviations.',
        f'T Iqbal from the complaint desk reported {complaints} customer complaints.',
        f'S Voss from the closeout log then reported {on_time} inspections completed on or before the due date.',
        '',
        'The council set the ceilings the metrics will use once developed.',
        f'The maximum acceptable open deviations agreed in the room is {cap} for the manual.',
        f'The target on-time inspection percent agreed in the room is {percent} for the manual.',
        f'The target complaints per 1,000 units shipped agreed in the room is {rate} for the manual.',
        '',
        'Action for regulatory affairs: develop the quality metrics from the books read into these minutes.',
        'Minutes kept by C Holm',
    ])


def build_row(seed, index):
    facts = make_facts(seed, index)
    tag = digest_for(seed, index).hex()[:8]
    return {
        'id': f'v-t180-{tag}-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': render(index, facts),
        'facts': facts,
    }


def main(argv):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    for index in range(args.per_task):
        row = build_row(args.seed, index)
        sys.stdout.write(json.dumps(row, ensure_ascii=True, separators=(',', ':')) + NL)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
