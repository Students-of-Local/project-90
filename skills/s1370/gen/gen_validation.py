'''Blind validation cases for family s1370, sample 1370.

Run: python3 -I gen_validation.py --seed SEED --per-task 10
'''

import argparse
import hashlib
import json
import sys


SAMPLE_NO = 1370

METALS = ('mild_steel', 'stainless_steel', 'aluminum', 'copper')
METHODS = ('mig', 'tig', 'stick', 'brazing', 'soldering')
GASES = ('argon', 'argon_co2', 'none')

METAL_CUES = {
    'mild_steel': ('mild steel', 'carbon steel'),
    'stainless_steel': ('stainless', '304 stainless', '316 stainless'),
    'aluminum': ('aluminum', 'aluminium'),
    'copper': ('copper',),
}
METHOD_CUES = {
    'mig': ('MIG', 'GMAW'),
    'tig': ('TIG', 'GTAW'),
    'stick': ('stick', 'SMAW'),
    'brazing': ('brazing',),
    'soldering': ('soldering',),
}
GAS_CUES = {
    'argon': ('100% argon', 'pure argon'),
    'argon_co2': ('75/25',),
    'none': ('no gas', 'gasless'),
}
GAS_CUES_ALL = {
    'argon': ('100% argon', 'pure argon', 'argon'),
    'argon_co2': ('argon/CO2', '75/25', 'argon CO2 mix'),
    'none': ('no gas', 'gasless'),
}

PARTS = (
    'Harbor Lift Bracket',
    'Culvert End Plate',
    'Keel Shoe Bracket',
    'Hopper Side Plate',
    'Sluice Gate Flange',
    'Winch Drum Plate',
    'Davit Arm Bracket',
    'Chute Wear Plate',
    'Mast Step Bracket',
    'Bunker Lip Plate',
    'Trolley Horn Bracket',
    'Vent Stack Flange',
)
STAMPS = (
    'cedar', 'maple', 'birch', 'alder', 'spruce', 'poplar',
    'willow', 'hazel', 'rowan', 'larch', 'aspen', 'holly',
)
THICKNESS = (1, 0.8, 20, 3.2, 6, 10, 2, 4.5, 12, 1.6)
LOSSES = (0, -2, 4, 2.5, 5, 3, 8, 6, 12, 1)
AMPS = (18, 20, 22.5, 26, 28, 30, 32, 35, 15, 40)
VBASE = (14, 16.5, 18, 12, 15, 19, 17, 20, 10, 22)
VMM = (0.5, 0.25, 0.75, 1, 1.5, 2, 0, 1.25, 0.5, 0.25)
TRAVEL = (120, 180, 220, 250, 280, 300, 320, 360, 400, 1200)
FLOWS = (0.8, 1.2, 1.5, 2, 0.5, 2.5, 1.8, 0.9, 3, 1)
WIRES = (0.6, 0.8, 0.9, 1.2, 1.6, 2.4, 1, 0.8, 1.2, 2.4)

LEFT = ('red', 'blue', 'gold', 'gray', 'lime', 'navy', 'pink', 'plum', 'sand', 'teal')
RIGHT = ('oak', 'elm', 'fir', 'ash', 'yew', 'box', 'ivy', 'koa', 'fig', 'pine')

FIELDS = (
    'marker', 'stamp', 'wo', 'part', 'metal', 'thick', 'method', 'wire', 'gas',
    'amps', 'vbase', 'vmm', 'flow', 'travel', 'loss',
)
LOSS_STYLE = (
    'mark', 'word', 'mark', 'word', 'mark',
    'word', 'mark', 'word', 'mark', 'word',
)

TEMPLATES = (
'''NORTH BAY TRAVELER PACKET
Document token {marker}. Packet stamp {stamp}.
Booth rule: compute and record settings for the new work by applying metal properties, principles of welding, and shop mathematics. Leave the record lines blank until the arithmetic is finished. The joint is a fillet in the flat position. The lot is six pieces. Bead is continuous.

Job face
Order {wo}
Part {part}

Metal properties
The issued metal is {metal}
Plate thickness is {thick} mm

Process for the joint
Method {method}
Filler or electrode diameter {wire} mm
Shielding {gas}

Shop guide card, which is the shop mathematics for this packet
{amps} amperes per millimetre of thickness
{vbase} volts as the voltage at zero thickness
{vmm} volts of voltage increase per millimetre of thickness
{flow} litres per minute of shielding gas flow per millimetre
{travel} mm per minute of travel speed for the reference thickness of 1 mm
percent travel-speed loss per millimetre above 1 mm is {loss}

Record the computed settings
Amperage ______
Voltage ______
Gas flow ______
Travel speed ______
''',
'''PRODUCTION CONTROL MEMORANDUM
Document token {marker}. Memo code {stamp}.
To the machine tender: this memorandum releases new work. Compute the settings and record them at the foot. Apply metal properties, principles of welding, and shop mathematics. Do not carry dials over from the last job. The position is horizontal. The joint is a lap.

Process named by planning
Run {method} on this joint.
Diameter of the filler or electrode is {wire} mm.
The gas listed for the torch is {gas}.

Shop mathematics panel
amperes per millimetre of thickness {amps}
voltage at zero thickness {vbase}
voltage increase per millimetre of thickness {vmm}
shielding gas flow in litres per minute per millimetre {flow}
travel speed in mm per minute for the reference thickness of 1 mm {travel}
percent travel-speed loss per millimetre above 1 mm is {loss}

Metal properties block
Metal callout {metal}
Thickness {thick} mm

Job identity
Work order {wo}
Part {part}

Record here after you compute
current ______
voltage ______
gas flow ______
travel speed ______
''',
'''PAIRED DATAFILE AND CODEBOOK
Document token {marker}. File mark {stamp}.
The setter is given a raw data file and a codebook, not a finished setup. Compute settings for the new work and record them on the jacket. Metal properties are the metal and thickness fields. Principles of welding govern the process, diameter, and shielding fields. Shop mathematics is only the codebook table.

DATAFILE
order {wo}
part {part}
metal {metal}
thickness {thick} mm
process {method}
diameter {wire} mm
shielding {gas}

CODEBOOK
thickness is plate thickness in millimetres.
diameter is electrode or filler wire diameter in millimetres.
Apply the table below as shop mathematics.
amperes per millimetre of thickness = {amps}
voltage at zero thickness = {vbase}
voltage increase per millimetre of thickness = {vmm}
shielding gas flow in litres per minute per millimetre = {flow}
travel speed in mm per minute for the reference thickness of 1 mm = {travel}
percent travel-speed loss per millimetre above 1 mm is {loss}

Jacket lines for the computed record: amperage, voltage, gas flow, travel speed.
''',
'''PROCEDURE REQUEST FORM
Document token {marker}. Form mark {stamp}.
Open a procedure for new work. The setter must compute the settings and record them on the empty procedure lines. Use metal properties, principles of welding, and the shop mathematics printed on this form. The joint is a flange joint. The position is flat.

Component line
Part {part} under work order {wo}

Atmosphere and filler
Shielding is {gas}
Wire or rod diameter is {wire} mm
The method to set up is {method}

Schedule of shop mathematics
current coefficient, {amps} amperes per millimetre of thickness
voltage floor, {vbase} volts, the voltage at zero thickness
voltage rise, {vmm} volts, the voltage increase per millimetre of thickness
flow coefficient, {flow} litres per minute, the shielding gas flow per millimetre
travel coefficient, {travel} mm per minute, the travel speed for the reference thickness of 1 mm
travel loss, percent travel-speed loss per millimetre above 1 mm is {loss}

Metal properties
Callout {metal}
Stock {thick} mm

Procedure lines to record after the settings are computed
amperage:
voltage:
gas flow:
travel speed:
''',
'''QUALITY RELEASE PACKET
Document token {marker}. Release mark {stamp}.
Quality cleared this new work for setup. Compute the machine settings and record them on the release. The certificate holds the metal properties. The process lines are there so principles of welding can be applied. The strip is the shop mathematics. The joint is a fillet. The position is overhead.

Certificate rows
part {part}
work order {wo}
metal {metal}
thickness {thick} mm
method {method}
diameter {wire} mm
gas {gas}

Booth-book strip
{amps} amperes per millimetre of thickness
{vbase} voltage at zero thickness, in volts
{vmm} voltage increase per millimetre of thickness, in volts
{flow} shielding gas flow in litres per minute per millimetre
{travel} travel speed in mm per minute for the reference thickness of 1 mm
percent travel-speed loss per millimetre above 1 mm is {loss}

Release record, write the computed settings
amperage ______ voltage ______ gas flow ______ travel speed ______
''',
'''NIGHT BENCH NOTE
Document token {marker}. Note mark {stamp}.
Incoming tender, this new work is on the bench. Compute the settings before the shift starts and record them in the night book. Apply the metal properties, the principles of welding, and the shop mathematics on the penciled card. The joint is an edge joint. The position is horizontal.

Penciled card, read from the bottom of the card upward after you copy these lines
percent travel-speed loss per millimetre above 1 mm is {loss}
travel speed in mm per minute for the reference thickness of 1 mm is {travel}
shielding gas flow in litres per minute per millimetre is {flow}
voltage increase per millimetre of thickness is {vmm}
voltage at zero thickness is {vbase}
amperes per millimetre of thickness is {amps}

Plate on the bench
{thick} mm of {metal}

Tag tied to the plate
{part}
{wo}

Chalk mark for the process
{method} with diameter {wire} mm and shielding {gas}

Night book lines for the recorded settings
amperage ->
voltage ->
gas flow ->
travel speed ->
''',
'''PRODUCTION ROUTER SHEET
Document token {marker}. Router mark {stamp}.
Router for new work. The operation is to compute the settings and record them on the sign-off. The material line carries metal properties. The process line carries what principles of welding need. The factor panel is shop mathematics. The joint is a butt joint. The position is vertical.

Material line
{metal} plate, {thick} mm thick, part {part}, order {wo}

Process line
method {method}, filler diameter {wire} mm, gas {gas}

Factor panel
panel amperage {amps} amperes per millimetre of thickness
panel voltage floor {vbase} as voltage at zero thickness
panel voltage rise {vmm} as voltage increase per millimetre of thickness
panel flow {flow} as shielding gas flow in litres per minute per millimetre
panel travel {travel} as travel speed in mm per minute for the reference thickness of 1 mm
panel loss, percent travel-speed loss per millimetre above 1 mm is {loss}

Sign-off, record only the computed settings
amperage ______
voltage ______
gas flow ______
travel speed ______
''',
'''MACHINE SETUP TAG
Document token {marker}. Tag mark {stamp}.
Front of the tag names the new work: order {wo}, part {part}. Compute the settings before the machine is energized, and record them on the back. Metal properties, principles of welding, and shop mathematics are on the back. The joint is a plug joint. The position is flat.

Back of the tag
Issued metal {metal}
Issued thickness {thick} mm
Assigned method {method}
Assigned diameter {wire} mm
Assigned shielding {gas}

Binder clip of shop mathematics, in the order posted on the booth wall
First the travel speed in mm per minute for the reference thickness of 1 mm, which is {travel}
Second the percent travel-speed loss per millimetre above 1 mm, which is {loss}
Third the shielding gas flow in litres per minute per millimetre, which is {flow}
Fourth the voltage increase per millimetre of thickness, which is {vmm}
Fifth the voltage at zero thickness, which is {vbase}
Sixth the amperes per millimetre of thickness, which is {amps}

Back-side record of the computed settings
travel speed ______
gas flow ______
voltage ______
amperage ______
''',
'''WINDOW ISSUE TICKET
Document token {marker}. Ticket mark {stamp}.
The stores window issued metal for new work and clipped the booth chart to the ticket. Compute the settings from the ticket plus the chart, then record them on the stub. Ticket fields carry metal properties and the process. The chart is shop mathematics. Principles of welding apply to the method the ticket names. The joint is a seam. The position is horizontal.

Ticket fields
work order {wo}
part {part}
metal {metal}
thickness {thick} mm
method {method}
diameter {wire} mm
shielding {gas}

Clipped chart
Row A {amps} amperes per millimetre of thickness
Row B {vbase} voltage at zero thickness
Row C {vmm} voltage increase per millimetre of thickness
Row D {flow} shielding gas flow in litres per minute per millimetre
Row E {travel} travel speed in mm per minute for the reference thickness of 1 mm
Row F percent travel-speed loss per millimetre above 1 mm is {loss}

Stub for the computed settings: amperage, voltage, gas flow, and travel speed.
''',
'''CONTROLLED HANDBOOK EXCERPT
Document token {marker}. Excerpt mark {stamp}.
This excerpt is for new work. Compute current, voltage, gas flow, and travel speed, then record the four figures on the job jacket. The excerpt supplies shop mathematics. The jacket lists metal properties and the process, which principles of welding are applied to. The joint is a corner. The position is vertical.

Excerpt lines
line for amperes per millimetre of thickness {amps}
line for voltage at zero thickness {vbase}
line for voltage increase per millimetre of thickness {vmm}
line for shielding gas flow in litres per minute per millimetre {flow}
line for travel speed in mm per minute for the reference thickness of 1 mm {travel}
line for percent travel-speed loss per millimetre above 1 mm is {loss}

Job jacket
order {wo}
part {part}
metal property {metal}
thickness property {thick} mm
process property {method}
diameter property {wire} mm
gas property {gas}

Jacket lines waiting for the computed record
amperage
voltage
gas flow
travel speed
''',
)


def take(seed, counter):
    n = counter[0]
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    counter[0] = n + 1
    return digest


def clean_num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError('number')
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def fmt_num(value):
    text = json.dumps(value)
    if text.startswith('-') and (len(text) < 2 or not text[1].isdigit()):
        raise RuntimeError('sign')
    return text


def fmt_loss(value, style):
    base = fmt_num(value)
    if style == 'mark':
        return base + '%'
    if style == 'word':
        return base + ' percent'
    raise RuntimeError('style')


def choose(options, seed, counter):
    digest = take(seed, counter)
    return options[int.from_bytes(digest, 'big') % len(options)]


def deal(options, count, seed, counter):
    picked = []
    while len(picked) < count:
        deck = list(options)
        i = len(deck) - 1
        while i > 0:
            j = int.from_bytes(take(seed, counter), 'big') % (i + 1)
            deck[i], deck[j] = deck[j], deck[i]
            i -= 1
        picked.extend(deck)
    return picked[:count]


def marker_for(index):
    left = LEFT[index % 10]
    right = RIGHT[(index // 10) % 10]
    if index < 10:
        return left + ' ' + right
    extra = LEFT[(index // 10) % 10]
    return left + ' ' + right + ' ' + extra


def work_orders(count, seed, counter):
    orders = []
    used = set()
    for _index in range(count):
        base = int.from_bytes(take(seed, counter), 'big')
        shift = 0
        while True:
            number = 10000 + (base + shift) % 90000
            wo = 'WO-' + str(number)
            shift += 1
            if wo not in used:
                used.add(wo)
                orders.append(wo)
                break
            if shift > 20:
                raise RuntimeError('orders')
    return orders


def check_templates():
    if len(TEMPLATES) != 10 or len(LOSS_STYLE) != 10:
        raise RuntimeError('templates')
    for index, tpl in enumerate(TEMPLATES):
        if '%' in tpl:
            raise RuntimeError('percent mark')
        stripped = tpl.replace('1 mm', '')
        for ch in stripped:
            if ch.isdigit():
                raise RuntimeError('static digit')
        for field in FIELDS:
            token = '{' + field + '}'
            if tpl.count(token) != 1:
                raise RuntimeError('field ' + field)


def has_phrase(text, phrase):
    if phrase == '' or phrase.strip() == '':
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before = text[i - 1] if i else ''
        after = text[end] if end < len(text) else ''
        before_ok = before == '' or not before.isalnum()
        after_ok = after == '' or not after.isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def has_number_token(text, rendered):
    start = 0
    while True:
        i = text.find(rendered, start)
        if i < 0:
            return False
        end = i + len(rendered)
        before = text[i - 1] if i else ''
        after = text[end] if end < len(text) else ''
        if rendered.startswith('-'):
            before_bad = before.isdigit() or before == '.'
        else:
            before_bad = before.isdigit() or before in '.-'
        after_bad = after.isdigit() or after == '.'
        if not before_bad and not after_bad:
            return True
        start = i + 1


def matched_values(text, cue_map):
    found = []
    for value, cues in cue_map.items():
        for cue in cues:
            if has_phrase(text, cue):
                found.append(value)
                break
    return found


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append('0')
            in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                out.append(' ')
            in_space = True
        else:
            in_digits = False
            in_space = False
            out.append(ch)
    return ''.join(out).strip()


def has_glued_comma(text):
    i = 1
    while i < len(text) - 1:
        if text[i] == ',' and text[i - 1].isdigit() and text[i + 1].isdigit():
            return True
        i += 1
    return False


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def exact_keys(obj, keys):
    if set(obj.keys()) != set(keys):
        raise RuntimeError('keys')


def validate(rows, per_task):
    if len(rows) != per_task:
        raise RuntimeError('count')
    seen_ids = set()
    seen_inputs = set()
    seen_wording = {}
    metals = []
    methods = []
    gases = []
    for row in rows:
        exact_keys(row, ('id', 'sample_no', 'input', 'facts'))
        if row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        if not valid_id(row['id']) or row['id'] in seen_ids:
            raise RuntimeError('id')
        seen_ids.add(row['id'])
        text = row['input']
        if not isinstance(text, str):
            raise RuntimeError('input')
        text.encode('ascii')
        if '{' in text or '}' in text or has_glued_comma(text):
            raise RuntimeError('input shape')
        folded = ' '.join(text.lower().split())
        if folded in seen_inputs:
            raise RuntimeError('duplicate input')
        seen_inputs.add(folded)
        key = wording_key(text)
        seen_wording[key] = seen_wording.get(key, 0) + 1
        facts = row['facts']
        exact_keys(facts, ('job', 'material', 'process', 'settings_basis'))
        job = facts['job']
        material = facts['material']
        process = facts['process']
        basis = facts['settings_basis']
        exact_keys(job, ('work_order', 'part_name'))
        exact_keys(material, ('base_metal', 'thickness_mm'))
        exact_keys(process, ('method', 'wire_diameter_mm', 'gas_mix'))
        exact_keys(basis, (
            'amps_per_mm', 'volts_base', 'volts_per_mm', 'gas_flow_lpm_per_mm',
            'travel_mm_per_min_base', 'travel_loss_per_mm_pct',
        ))
        wo = job['work_order']
        part = job['part_name']
        if not isinstance(wo, str) or not isinstance(part, str):
            raise RuntimeError('job strings')
        if wo.strip() == '' or part.strip() == '' or wo != wo.strip() or part != part.strip():
            raise RuntimeError('empty string')
        if not has_phrase(text, wo) or not has_phrase(text, part):
            raise RuntimeError('job phrase')
        metal = material['base_metal']
        method = process['method']
        gas = process['gas_mix']
        if metal not in METAL_CUES or method not in METHOD_CUES or gas not in GAS_CUES:
            raise RuntimeError('enum')
        if matched_values(text, METAL_CUES) != [metal]:
            raise RuntimeError('metal cue')
        if matched_values(text, METHOD_CUES) != [method]:
            raise RuntimeError('method cue')
        if matched_values(text, GAS_CUES_ALL) != [gas]:
            raise RuntimeError('gas cue')
        numbers = (
            material['thickness_mm'],
            process['wire_diameter_mm'],
            basis['amps_per_mm'],
            basis['volts_base'],
            basis['volts_per_mm'],
            basis['gas_flow_lpm_per_mm'],
            basis['travel_mm_per_min_base'],
            basis['travel_loss_per_mm_pct'],
        )
        for value in numbers:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise RuntimeError('type')
            if not has_number_token(text, fmt_num(value)):
                raise RuntimeError('missing number')
        loss = basis['travel_loss_per_mm_pct']
        base = fmt_num(loss)
        if not (has_phrase(text, base + '%') or has_phrase(text, base + ' percent')):
            raise RuntimeError('percent fact')
        metals.append(metal)
        methods.append(method)
        gases.append(gas)
    if per_task >= 2:
        if len(set(metals)) < 2 or len(set(methods)) < 2 or len(set(gases)) < 2:
            raise RuntimeError('variety')
        for count in seen_wording.values():
            if count * 2 > per_task:
                raise RuntimeError('wording')


def build(seed, per_task):
    check_templates()
    counter = [0]
    orders = work_orders(per_task, seed, counter)
    template_ids = deal(list(range(len(TEMPLATES))), per_task, seed, counter)
    metals = deal(METALS, per_task, seed, counter)
    methods = deal(METHODS, per_task, seed, counter)
    gases = deal(GASES, per_task, seed, counter)
    parts = deal(PARTS, per_task, seed, counter)
    stamps = deal(STAMPS, per_task, seed, counter)
    thickness = deal(THICKNESS, per_task, seed, counter)
    losses = deal(LOSSES, per_task, seed, counter)
    amps = deal(AMPS, per_task, seed, counter)
    vbase = deal(VBASE, per_task, seed, counter)
    vmm = deal(VMM, per_task, seed, counter)
    travel = deal(TRAVEL, per_task, seed, counter)
    flows = deal(FLOWS, per_task, seed, counter)
    wires = deal(WIRES, per_task, seed, counter)
    rows = []
    for index in range(per_task):
        digest = take(seed, counter)
        body = digest[:4].hex() + '-' + format(index, '02d')
        ident = 'v-' + body
        metal = metals[index]
        method = methods[index]
        gas = gases[index]
        metal_cue = choose(METAL_CUES[metal], seed, counter)
        method_cue = choose(METHOD_CUES[method], seed, counter)
        gas_cue = choose(GAS_CUES[gas], seed, counter)
        wire_draw = int.from_bytes(take(seed, counter), 'big')
        if method == 'stick':
            wire = 0
        elif method in ('brazing', 'soldering') and wire_draw % 2 == 0:
            wire = 0
        else:
            wire = clean_num(wires[index])
        if gas == 'none':
            flow = 0
        else:
            flow = clean_num(flows[index])
        thick = clean_num(thickness[index])
        loss = clean_num(losses[index])
        amp = clean_num(amps[index])
        volts = clean_num(vbase[index])
        slope = clean_num(vmm[index])
        pace = clean_num(travel[index])
        template_id = template_ids[index]
        text = TEMPLATES[template_id].format(
            marker=marker_for(index),
            stamp=stamps[index],
            wo=orders[index],
            part=parts[index],
            metal=metal_cue,
            thick=fmt_num(thick),
            method=method_cue,
            wire=fmt_num(wire),
            gas=gas_cue,
            amps=fmt_num(amp),
            vbase=fmt_num(volts),
            vmm=fmt_num(slope),
            flow=fmt_num(flow),
            travel=fmt_num(pace),
            loss=fmt_loss(loss, LOSS_STYLE[template_id]),
        )
        facts = {
            'job': {
                'work_order': orders[index],
                'part_name': parts[index],
            },
            'material': {
                'base_metal': metal,
                'thickness_mm': thick,
            },
            'process': {
                'method': method,
                'wire_diameter_mm': wire,
                'gas_mix': gas,
            },
            'settings_basis': {
                'amps_per_mm': amp,
                'volts_base': volts,
                'volts_per_mm': slope,
                'gas_flow_lpm_per_mm': flow,
                'travel_mm_per_min_base': pace,
                'travel_loss_per_mm_pct': loss,
            },
        }
        rows.append({
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    validate(rows, per_task)
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args(argv)
    if args.per_task < 1:
        raise SystemExit(2)
    rows = build(args.seed, args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main(sys.argv[1:])
