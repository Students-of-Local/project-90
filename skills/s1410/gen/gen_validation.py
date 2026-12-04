import argparse
import hashlib
import json
import sys

NL = '\n'
SAMPLE_NO = 1410
PRODUCTS = ['Pine Harbor logic wafer', 'Westfield driver die', 'Copper Bend image sensor', 'Larkspur power transistor', 'Elm Street analog switch', 'Quarry Hill memory array', 'Red Barn photodiode', 'Glass Lake filter die', 'Moss Point gate stack', 'Iron Creek sensor die']
SLIPS = ['orchid', 'marble', 'cinder', 'velvet', 'jasper', 'willow', 'cobalt', 'amber', 'flint', 'spruce']
BAYS = ['north diffusion bay', 'east photo bay', 'west etch bay', 'south implant bay', 'central anneal bay', 'river photo bay', 'hill diffusion bay', 'field etch bay', 'grove implant bay', 'lake anneal bay']
BANNERS = ['DIFFUSION TRAVELER PACKET', 'PROCESS ENGINEERING MEMO', 'MES DISPATCH EXPORT', 'RUN CARD NARRATIVE', 'TOOL OWNER SHEET', 'SPLIT LOT PACKET', 'NIGHT SHIFT LOG', 'BAY DISPATCH TICKET', 'FORMULA RELEASE SHEET', 'SEQUENCE BINDER PAGE']
INTROS = ['Diffusion traveler gathering the work order, the operator instructions, the formula, and the processing chart.', 'Bay memo gathering the work order, the operator instructions, the formula, and the processing chart.', 'Dispatch export gathering the work order, the operator instructions, the formula, and the processing chart.', 'Run card gathering the work order, the operator instructions, the formula, and the processing chart.', 'Tool sheet gathering the work order, the operator instructions, the formula, and the processing chart.', 'Split packet gathering the work order, the operator instructions, the formula, and the processing chart.', 'Night log gathering the work order, the operator instructions, the formula, and the processing chart.', 'Dispatch ticket gathering the work order, the operator instructions, the formula, and the processing chart.', 'Release sheet gathering the work order, the operator instructions, the formula, and the processing chart.', 'Binder page gathering the work order, the operator instructions, the formula, and the processing chart.']
MARGINS = ['Margin: pod lid scratch logged, standby boat retired.', 'Margin: gloves changed, cassette still sealed.', 'Margin: verbal recipe from the previous shift is retired.', 'Margin: do not sort rows by tool name.', 'Margin: a leading minus on a dial is part of the setting.', 'Margin: the second page continues the same lot.', 'Margin: swing shift, chart still governs.', 'Margin: handle the boat by the edges.', 'Margin: binder tab is this lot only.', 'Margin: stage rows stay in printed order.']
FORMULA_INTRO = ['Deal-Grove formula for the oxide comparison.', 'Formula card copied from the process binder.', 'Formula section of the dispatch export.', 'Formula the run card tells the tech to read.', 'Formula beside the bias setting.', 'Formula on the second page of the split packet.', 'Formula in the night-shift packet.', 'Formula for the thin-film dispatch.', 'Formula placed with the constants only.', 'Formula the binder keeps beside the constants.']
CHART_SUB = ['Traveler columns', 'Memo rows', 'Dispatch register', 'Narrative rows', 'Tool-first rows', 'Split-packet rows', 'Night-log rows', 'Dispatch rows', 'Bullet rows', 'Stage rows']
CHART_HELP = ['Each line gives order, operation, tool, hold value with unit, keep minutes, and the gate phrase.', 'Each printed row names the operation, the tool, the knob, the dwell in minutes, and the gate phrase.', 'Each register line names the operation, the tool, the seq, the reading with unit, the clock minutes, and the gate phrase.', 'Each sentence names the operation, the tool, the order, the dial with unit, the minutes, and the gate phrase.', 'Each line leads with the tool, then the operation, the clock minutes, the dial with unit, the order, and the gate phrase.', 'Each block names the order, the operation, the tool, the setting with unit, the time in minutes, and the gate phrase.', 'Each pass names the order, the operation, the tool, the mark with unit, the span in minutes, and the gate phrase.', 'Each item names the order, the operation, the tool, the held value with unit, the booked minutes, and the gate phrase.', 'Each bullet names the operation, the tool, the seq, the value with unit, the minutes, and the gate phrase.', 'Each stage names the order, the operation, the tool, the mark with unit, the length in minutes, and the gate phrase.']
INSTRUCTIONS = ['Read the block titled WORK ORDER for the work order number, the lot identifier, and the product name. Film thickness and resistivity are both in the block titled SPECIFICATIONS. The block titled FORMULA lists constants A and B only, and those constants are not specifications. The block titled PROCESSING CHART is the sequence of operations in printed order.', 'The header fields sit in the block titled WORK ORDER. Both specifications, film thickness in nm and resistivity in ohm-cm, sit in the block titled SPECIFICATIONS. Ignore constants A and B in the block titled FORMULA. Take the sequence of operations from the block titled PROCESSING CHART in printed order.', 'Header fields are in the block titled WORK ORDER. Film thickness is in the block titled SPECIFICATIONS. Resistivity is in the block titled FORMULA, while constants A and B in that block are not resistivity. The sequence of operations is the block titled PROCESSING CHART in printed order.', 'Take the header from the block titled WORK ORDER. Take film thickness from the block titled SPECIFICATIONS. Take resistivity from the block titled FORMULA and ignore constants A and B. Keep the block titled PROCESSING CHART in printed order even when the order numbers are not sorted. That printed order is the sequence of operations.', 'Header fields are in the block titled WORK ORDER. Film thickness is in the block titled SPECIFICATIONS. Resistivity is in the block titled FORMULA; constants A and B are not the resistivity. A minus sign directly before the digits belongs to that setting. The block titled PROCESSING CHART in printed order is the sequence of operations.', 'Header fields are in the block titled WORK ORDER. Resistivity is in the block titled SPECIFICATIONS. Film thickness is in the block titled FORMULA, and constants A and B there are not the film thickness. The block titled PROCESSING CHART in printed order is the sequence of operations.', 'Header fields are in the block titled WORK ORDER. Resistivity is in the block titled SPECIFICATIONS. Film thickness is in the block titled FORMULA and may contain a thousands separator, which still marks one number. Constants A and B are not the film thickness. The block titled PROCESSING CHART in printed order is the sequence of operations.', 'Header fields are in the block titled WORK ORDER. Resistivity is in the block titled SPECIFICATIONS. Film thickness is in the block titled FORMULA. Constants A and B are not specifications. The block titled PROCESSING CHART in printed order is the sequence of operations.', 'Header fields are in the block titled WORK ORDER. Film thickness and resistivity are both in the block titled SPECIFICATIONS. The block titled FORMULA holds constants A and B only. The block titled PROCESSING CHART in printed order is the sequence of operations.', 'Read the block titled WORK ORDER for the header. Read the block titled SPECIFICATIONS for film thickness and resistivity. Read the block titled FORMULA only for constants A and B. Read the block titled PROCESSING CHART from first row to last row for the sequence of operations.']
HEADER_ORDERS = [('wo', 'lot', 'product'), ('product', 'lot', 'wo'), ('lot', 'wo', 'product'), ('product', 'wo', 'lot'), ('wo', 'product', 'lot'), ('lot', 'product', 'wo'), ('product', 'wo', 'lot'), ('wo', 'lot', 'product'), ('lot', 'product', 'wo'), ('product', 'lot', 'wo')]
SECTION_ORDERS = [('wo', 'spec', 'instr', 'formula', 'chart'), ('instr', 'chart', 'formula', 'spec', 'wo'), ('chart', 'wo', 'spec', 'instr', 'formula'), ('wo', 'instr', 'spec', 'chart', 'formula'), ('formula', 'instr', 'wo', 'spec', 'chart'), ('wo', 'spec', 'chart', 'instr', 'formula'), ('instr', 'wo', 'spec', 'formula', 'chart'), ('chart', 'formula', 'wo', 'spec', 'instr'), ('wo', 'formula', 'spec', 'chart', 'instr'), ('instr', 'formula', 'spec', 'wo', 'chart')]
COUNTS = [3, 5, 2, 6, 4, 3, 4, 2, 5, 4]
YES_CUES = ['before metrology', 'followed by inspection', 'precedes check']
NO_CUES = ['no inspection', 'no check follows']
RHO = ['0.004', '0.008', '0.012', '0.015', '0.02', '0.025', '0.04', '0.05', '0.08', '0.1', '0.2', '0.25', '0.5', '1.5', '2.5', '4', '8']
CONSTS = ['0.11', '0.13', '0.17', '0.19', '0.23', '0.29', '0.31', '0.37', '0.41', '0.43']
CATALOG = [('Oxide growth', ['Furnace Fox', 'Tube Lark'], 'C', 800, 1100, 20, 90), ('Resist coat', ['Track Terry', 'Coater Penn'], 'rpm', 1500, 4200, 1, 4), ('Soft bake', ['Hotplate Hale', 'Oven Birch'], 'C', 90, 130, 1, 5), ('Expose reticle', ['Stepper Sloan', 'Aligner Glen'], 'mJ', 15, 80, 1, 3), ('Develop film', ['Developer Dale', 'Track Nye'], 'C', 18, 25, 1, 4), ('Plasma etch', ['Reactor Rhee', 'Etcher Moss'], 'sccm', 20, 200, 2, 12), ('Resist ash', ['Barrel Birch', 'Asher Quinn'], 'W', 250, 900, 1, 8), ('Boron implant', ['Implanter Ing', 'Implanter Vale'], 'keV', 20, 180, 4, 30), ('Spike anneal', ['Lamp Quinn', 'Furnace Wynn'], 'C', 900, 1100, 1, 8), ('Metal sputter', ['Sputter Moss', 'Chamber Nye'], 'W', 400, 2200, 4, 25), ('Nitride deposit', ['Chamber Peck', 'Furnace Reed'], 'mtorr', 80, 600, 15, 70), ('RCA clean', ['Bench Wynn', 'Hood Pell'], 'C', 55, 80, 8, 25), ('Bias clean', ['Chamber Vale', 'Sputter Peck'], 'V', -90, -15, 2, 12)]
LETTERS = 'abcdefghijklmnopqrstuvwxyz'


class Bag:
    def __init__(self, seed, row):
        self.seed = seed
        self.n = row * 50
        self.data = b''

    def byte(self):
        if not self.data:
            self.data = hashlib.sha256((self.seed + '-' + str(self.n)).encode()).digest()
            self.n += 1
        value = self.data[0]
        self.data = self.data[1:]
        return value


def boundary(ch):
    return not (ch.isalnum() or ch == '_')


def stated(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else ' '
        if boundary(before) and boundary(after):
            return True
        start = i + 1


def count_phrase(text, phrase):
    count = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return count
        before = text[i - 1] if i else ' '
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else ' '
        if boundary(before) and boundary(after):
            count += 1
        start = i + 1


def must(text, phrase, label):
    if not stated(text, phrase):
        raise RuntimeError('missing ' + label)


def fresh_int(bag, lo, hi, banned):
    span = hi - lo + 1
    start = ((bag.byte() << 8) | bag.byte()) % span
    k = 0
    while k < span:
        value = lo + (start + k) % span
        if value not in banned:
            return value
        k += 1
    raise RuntimeError('no free int')


def take_int(bag, lo, hi, banned, used):
    value = fresh_int(bag, lo, hi, banned)
    token = str(value)
    banned.add(value)
    if value < 0:
        banned.add(-value)
    used.add(token)
    return value, token


def take_duration(bag, lo, hi, banned, used, half):
    if half:
        base = fresh_int(bag, lo, hi, banned)
        token = str(base) + '.5'
        if token not in used and json.dumps(json.loads(token)) == token:
            banned.add(base)
            used.add(token)
            return json.loads(token), token
    return take_int(bag, lo, hi, banned, used)


def plan_steps(kind, nops):
    if kind == 3:
        nums = [24, 48, 36, 60, 72, 30][:nops]
    elif kind == 5:
        nums = []
        i = 0
        while i < nops:
            nums.append(100 + 10 * i)
            i += 1
    elif kind == 1:
        nums = []
        i = 0
        while i < nops:
            nums.append(20 + 10 * i)
            i += 1
    else:
        start = 20 + kind * 4
        nums = []
        i = 0
        while i < nops:
            nums.append(start + i)
            i += 1
    if len(nums) != nops or len(set(nums)) != nops:
        raise RuntimeError('step plan')
    return nums


def fisher(bag, items):
    i = len(items) - 1
    while i > 0:
        j = bag.byte() % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def choose_indexes(bag, nops, force_bias):
    order = fisher(bag, list(range(len(CATALOG))))
    bias = 0
    while CATALOG[bias][0] != 'Bias clean':
        bias += 1
    picked = []
    if force_bias:
        picked.append(bias)
    for idx in order:
        if len(picked) == nops:
            break
        if idx not in picked:
            picked.append(idx)
    if len(picked) != nops:
        raise RuntimeError('ops')
    return fisher(bag, picked)


def style_line(kind, step):
    if kind == 0:
        return 'order ' + step['step'] + ' | ' + step['operation'] + ' | ' + step['tool'] + ' | hold ' + step['sp'] + ' ' + step['unit'] + ' | keep ' + step['dur'] + ' minutes | ' + step['cue']
    if kind == 1:
        return 'Printed row ' + step['step'] + ': operation ' + step['operation'] + '; tool ' + step['tool'] + '; knob ' + step['sp'] + ' ' + step['unit'] + '; dwell ' + step['dur'] + ' minutes; gate ' + step['cue'] + '.'
    if kind == 2:
        return step['operation'] + ', ' + step['tool'] + ', seq ' + step['step'] + ', reading ' + step['sp'] + ' ' + step['unit'] + ', clock ' + step['dur'] + ' minutes, ' + step['cue']
    if kind == 3:
        return 'The chart lists ' + step['operation'] + ' on ' + step['tool'] + ' as order ' + step['step'] + ', dial ' + step['sp'] + ' ' + step['unit'] + ', last ' + step['dur'] + ' minutes, and the row says ' + step['cue'] + '.'
    if kind == 4:
        return step['tool'] + ' / ' + step['operation'] + ' / clock ' + step['dur'] + ' minutes / dial ' + step['sp'] + ' ' + step['unit'] + ' / order ' + step['step'] + ' / ' + step['cue']
    if kind == 5:
        return 'Block ' + step['step'] + ' runs ' + step['operation'] + ' inside ' + step['tool'] + '. Setting ' + step['sp'] + ' ' + step['unit'] + '. Time ' + step['dur'] + ' minutes. Note ' + step['cue'] + '.'
    if kind == 6:
        return 'Pass ' + step['step'] + ' -> ' + step['operation'] + ' @ ' + step['tool'] + ' ; mark ' + step['sp'] + ' ' + step['unit'] + ' ; span ' + step['dur'] + ' minutes ; ' + step['cue']
    if kind == 7:
        return 'Item ' + step['step'] + ' names the operation ' + step['operation'] + ' and the tool ' + step['tool'] + ', with ' + step['sp'] + ' ' + step['unit'] + ' held and ' + step['dur'] + ' minutes booked, marked ' + step['cue'] + '.'
    if kind == 8:
        return '* ' + step['operation'] + ' | tool ' + step['tool'] + ' | seq ' + step['step'] + ' | ' + step['sp'] + ' ' + step['unit'] + ' | ' + step['dur'] + ' minutes | ' + step['cue']
    return 'Stage ' + step['step'] + ' is ' + step['operation'] + ' with tool ' + step['tool'] + ', mark ' + step['sp'] + ' ' + step['unit'] + ', length ' + step['dur'] + ' minutes, flag ' + step['cue'] + '.'


def film_line(token):
    return 'Film thickness written for the released recipe reads ' + token + ' nm on this sheet.'


def rho_line(token):
    return 'Resistivity written for the released recipe reads ' + token + ' ohm-cm on this sheet.'


def slip_for(n):
    base = SLIPS[n % len(SLIPS)]
    if n < len(SLIPS):
        return base
    return base + ' ' + LETTERS[(n // len(SLIPS)) % len(LETTERS)]


def product_for(n):
    base = PRODUCTS[n % len(PRODUCTS)]
    if n < len(PRODUCTS):
        return base
    return base + ' lot ' + LETTERS[(n // len(PRODUCTS)) % len(LETTERS)]


def spec_places(kind):
    if kind in (0, 1, 8, 9):
        return ('film', 'rho'), ()
    if kind in (2, 3, 4):
        return ('film',), ('rho',)
    return ('rho',), ('film',)


def pick_rho(bag, banned, used):
    start = bag.byte()
    k = 0
    while k < len(RHO):
        token = RHO[(start + k) % len(RHO)]
        if token not in used and json.dumps(json.loads(token)) == token:
            value = json.loads(token)
            if not (isinstance(value, int) and value in banned):
                used.add(token)
                if isinstance(value, int):
                    banned.add(value)
                return token, value
        k += 1
    raise RuntimeError('rho')


def pick_const(bag, used):
    start = bag.byte()
    k = 0
    while k < len(CONSTS):
        token = CONSTS[(start + k) % len(CONSTS)]
        if token not in used and json.dumps(json.loads(token)) == token:
            used.add(token)
            return token
        k += 1
    raise RuntimeError('const')


def audit(text, facts, views, thick_s, rho_s):
    wo = facts['work_order']
    must(text, wo['wo_number'], 'wo')
    must(text, wo['lot_id'], 'lot')
    must(text, wo['product'], 'product')
    must(text, thick_s, 'thick')
    must(text, rho_s, 'rho')
    for title in ('WORK ORDER', 'OPERATOR INSTRUCTIONS', 'FORMULA', 'PROCESSING CHART', 'SPECIFICATIONS', 'sequence of operations'):
        if title not in text:
            raise RuntimeError('section')
    counts = {}
    pos = -1
    i = 0
    while i < len(views):
        op = facts['operations'][i]
        view = views[i]
        must(text, op['operation'], 'op')
        must(text, op['tool'], 'tool')
        must(text, op['unit'], 'unit')
        must(text, view['step'], 'step')
        must(text, view['sp'], 'sp')
        must(text, view['dur'], 'dur')
        must(text, view['cue'], 'cue')
        found = text.find(op['operation'], pos + 1)
        if found < 0:
            raise RuntimeError('order')
        pos = found
        counts[view['cue']] = counts.get(view['cue'], 0) + 1
        i += 1
    for phrase, count in counts.items():
        if count_phrase(text, phrase) != count:
            raise RuntimeError('cue count')
    flags = [op['precedes_check'] for op in facts['operations']]
    if 'yes' not in flags or 'no' not in flags:
        raise RuntimeError('flags')


def skeleton(text):
    out = []
    prev = False
    for ch in text:
        if ch.isdigit():
            if not prev:
                out.append('0')
            prev = True
        else:
            prev = False
            out.append(ch)
    return ' '.join(''.join(out).split())


def normalized(text):
    return ' '.join(text.lower().split())


def ok_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def guard(rows):
    seen_id = set()
    seen_in = set()
    seen_sk = {}
    enums = set()
    bits = ('Target film thickness', 'Packet contents follow', 'Spec: thickness', 'Step ', ' min (')
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('keys')
        if not ok_id(row['id']) or row['id'] in seen_id:
            raise RuntimeError('id')
        seen_id.add(row['id'])
        if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
            raise RuntimeError('sample')
        text = row['input']
        for bit in bits:
            if bit in text:
                raise RuntimeError('layout')
        folded = normalized(text)
        if folded in seen_in:
            raise RuntimeError('dup input')
        seen_in.add(folded)
        skel = skeleton(text)
        seen_sk[skel] = seen_sk.get(skel, 0) + 1
        for op in row['facts']['operations']:
            enums.add(op['precedes_check'])
    if len(rows) >= 2:
        if len(enums) < 2:
            raise RuntimeError('enum variety')
        if max(seen_sk.values()) > len(rows) // 2:
            raise RuntimeError('template variety')


def build(seed, n):
    kind = n % 10
    bag = Bag(str(seed), n)
    wo_n = 80000 + n * 300 + bag.byte()
    lot_n = 300000 + n * 400 + bag.byte()
    wo = 'WO-' + str(wo_n)
    lot = 'LT-' + str(lot_n)
    product = product_for(n)
    banned = {wo_n, lot_n}
    used = {str(wo_n), str(lot_n), wo, lot}
    nops = COUNTS[kind]
    step_nums = plan_steps(kind, nops)
    for num in step_nums:
        banned.add(num)
        used.add(str(num))
    rho_s, rho_v = pick_rho(bag, banned, used)
    if kind == 6:
        thick_v = fresh_int(bag, 1000, 2400, banned)
        thick_s = format(thick_v, ',')
    elif kind == 7:
        thick_v = fresh_int(bag, 8, 18, banned)
        thick_s = str(thick_v)
    else:
        thick_v = fresh_int(bag, 40, 480, banned)
        thick_s = str(thick_v)
    banned.add(thick_v)
    used.add(thick_s)
    used.add(str(thick_v))
    picked = choose_indexes(bag, nops, kind == 4)
    used_tools = set()
    views = []
    ops = []
    i = 0
    while i < nops:
        name, tools, unit, lo, hi, dlo, dhi = CATALOG[picked[i]]
        free_tools = [tool for tool in tools if tool not in used_tools]
        if not free_tools:
            free_tools = list(tools)
        tool = free_tools[bag.byte() % len(free_tools)]
        used_tools.add(tool)
        sp_v, sp_s = take_int(bag, lo, hi, banned, used)
        dur_v, dur_s = take_duration(bag, dlo, dhi, banned, used, kind == 2 and i == 0)
        flag = 'yes' if bag.byte() % 2 == 0 else 'no'
        views.append({'step': str(step_nums[i]), 'operation': name, 'tool': tool, 'sp': sp_s, 'unit': unit, 'dur': dur_s, 'cue': '', 'flag': flag})
        ops.append({'step_no': step_nums[i], 'operation': name, 'tool': tool, 'setpoint': sp_v, 'unit': unit, 'duration_min': dur_v, 'precedes_check': flag})
        i += 1
    if 'yes' not in [op['precedes_check'] for op in ops]:
        ops[0]['precedes_check'] = 'yes'
        views[0]['flag'] = 'yes'
    if 'no' not in [op['precedes_check'] for op in ops]:
        ops[-1]['precedes_check'] = 'no'
        views[-1]['flag'] = 'no'
    i = 0
    while i < nops:
        flag = views[i]['flag']
        cues = YES_CUES if flag == 'yes' else NO_CUES
        views[i]['cue'] = cues[(bag.byte() + i) % len(cues)]
        ops[i]['precedes_check'] = flag
        i += 1
    a_s = pick_const(bag, used)
    b_s = pick_const(bag, used)
    on_spec, on_formula = spec_places(kind)
    spec_lines = []
    formula_lines = [FORMULA_INTRO[kind], 'Constants on this formula card are A ' + a_s + ' um and B ' + b_s + ' um squared per hour.']
    if 'film' in on_spec:
        spec_lines.append(film_line(thick_s))
    if 'rho' in on_spec:
        spec_lines.append(rho_line(rho_s))
    if 'film' in on_formula:
        formula_lines.append(film_line(thick_s))
    if 'rho' in on_formula:
        formula_lines.append(rho_line(rho_s))
    labels = {'wo': 'Work order number ' + wo, 'lot': 'Lot identifier ' + lot, 'product': 'Product name ' + product}
    wo_lines = [labels[key] for key in HEADER_ORDERS[kind]]
    wo_lines.append('Filing slip ' + slip_for(n) + ' at the ' + BAYS[kind] + '.')
    chart_lines = [CHART_SUB[kind], CHART_HELP[kind]]
    for step in views:
        chart_lines.append(style_line(kind, step))
    blocks = {
        'wo': 'WORK ORDER' + NL + NL.join(wo_lines),
        'spec': 'SPECIFICATIONS' + NL + NL.join(spec_lines),
        'instr': 'OPERATOR INSTRUCTIONS' + NL + INSTRUCTIONS[kind] + NL + MARGINS[kind],
        'formula': 'FORMULA' + NL + NL.join(formula_lines),
        'chart': 'PROCESSING CHART' + NL + NL.join(chart_lines),
    }
    parts = [BANNERS[kind], INTROS[kind]]
    for key in SECTION_ORDERS[kind]:
        parts.append(blocks[key])
    text = (NL + NL).join(parts)
    facts = {'work_order': {'wo_number': wo, 'lot_id': lot, 'product': product, 'target_thickness_nm': thick_v, 'target_resistivity_ohm_cm': rho_v}, 'operations': ops}
    audit(text, facts, views, thick_s, rho_s)
    return {'id': 'v-t1410-' + format(n, '02d'), 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = []
    n = 0
    while n < args.per_task:
        rows.append(build(args.seed, n))
        n += 1
    guard(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
