import argparse
import hashlib
import json

def hnum(h, start, length):
    return int(h[start:start + length], 16)

def make_ingredients(h):
    names = ['Sodium Carbonate', 'Glycerin Base', 'Citric Acid', 'Potassium Sorbate', 'Magnesium Oxide', 'Calcium Carbonate', 'Sodium Benzoate', 'Xanthan Gum', 'Lactic Acid', 'Sodium Chloride']
    quantities = [0.4, 1.25, 0.15, 2.5, 0.75, 1.1, 0.05, 3.2, 0.6, 1.8]
    count = 2 + (hnum(h, 9, 2) % 2)
    start = hnum(h, 11, 3) % len(names)
    out = []
    for j in range(count):
        name = names[(start + j) % len(names)]
        q = quantities[(hnum(h, 14 + j * 2, 2) + j) % len(quantities)]
        out.append({'name': name, 'quantity_per_unit': q})
    return out

def render(kind, idx, facts, h):
    batch_id = facts['batch_id']
    target = facts['target_units']
    measured = facts['measured_output']
    ings = facts['ingredients']
    lines = []
    for ing in ings:
        lines.append(ing['name'] + ' | ' + str(ing['quantity_per_unit']) + ' kg')
    ing_text = chr(10).join(lines)
    plants = ['Northline Works', 'Cedar Hollow Plant', 'Riverton Unit 4', 'Maple Ridge Works', 'Harbor Point Plant']
    products = ['Industrial Blend', 'Process Base', 'Compound A', 'Blend 7', 'Neutral Formulation']
    line_names = ['Line 2', 'Line 5', 'Line 1', 'Line 8', 'Line 3']
    plant = plants[hnum(h, 30, 2) % len(plants)]
    product = products[hnum(h, 32, 2) % len(products)]
    line_name = line_names[hnum(h, 34, 2) % len(line_names)]
    if kind == 'material':
        if idx == 0:
            return f'''Batch Manufacturing Record
Plant: {plant}
Batch ID: {batch_id}
Product: {product}
Target batch size: {target} units
Formula table (quantity per one unit of product):
Ingredient | Quantity per unit
{ing_text}
Actual finished output: {measured} units
Instruction: Calculate the material requirements for this batch.'''
        if idx == 1:
            return f'''Production Order {batch_id}
Work center: {line_name}
Order quantity: {target} units
Formula sheet attached:
{ing_text}
Finished output recorded: {measured} units
Please calculate the material requirements for this order.'''
        if idx == 2:
            return f'''Shop Traveler
Batch {batch_id}
Run size: {target} units
Ingredients and per-unit usage:
{ing_text}
Actual output at close: {measured} units
Action: calculate material requirements from the formula.'''
        if idx == 3:
            return f'''Manufacturing Log Entry
Batch reference: {batch_id}
Planned units: {target}
Formula (per unit):
{ing_text}
Measured finished quantity: {measured}
Note: determine the material requirements for the planned batch.'''
        if idx == 4:
            return f'''Batch Ticket {batch_id}
Line: {line_name}
Target: {target} units
Formula table:
{ing_text}
Output: {measured} units
Task: Calculate material requirements.'''
        return f'''Production Register
Batch: {batch_id}
Target units: {target}
Formula:
{ing_text}
Actual measured output: {measured} units
Request: calculate the material requirements for this batch.'''
    if idx == 0:
        return f'''Batch Yield Report
Batch ID: {batch_id}
Target batch size: {target} units
Formula used:
{ing_text}
Measured finished product: {measured} units
Instruction: Calculate the yield for this batch.'''
    if idx == 1:
        return f'''Production Reconciliation
Batch {batch_id}
Planned output: {target} units
Formula table:
{ing_text}
Actual finished output: {measured} units
Action: calculate the yield.'''
    if idx == 2:
        return f'''Batch Closeout Sheet
Batch reference: {batch_id}
Target: {target} units
Ingredients per unit:
{ing_text}
Recorded finished quantity: {measured} units
Task: Calculate yield for this batch.'''
    if idx == 3:
        return f'''Quality Yield Worksheet
Batch {batch_id}
Run size: {target} units
Formula:
{ing_text}
Measured output: {measured} units
Please calculate the yield.'''
    if idx == 4:
        return f'''Manufacturing Summary
Batch: {batch_id}
Target units: {target}
Formula table (per unit):
{ing_text}
Actual output: {measured} units
Request: calculate yield.'''
    return f'''Output Log
Batch {batch_id}
Target batch: {target} units
Formula:
{ing_text}
Finished output logged: {measured} units
Note: calculate the yield for this batch.'''

def make_row(seed, i):
    h = hashlib.sha256((seed + '-' + str(i)).encode()).hexdigest()
    kind = 'material' if i % 2 == 0 else 'yield'
    batch_id = 'B-' + h[:5].upper() + '-' + ('%02d' % (i + 1))
    targets = [120, 180, 240, 300, 360, 480, 600, 720, 840, 900]
    target = targets[hnum(h, 5, 4) % len(targets)]
    ingredients = make_ingredients(h)
    if kind == 'material':
        if (i // 2) % 3 == 0:
            measured = 0
        else:
            delta = (hnum(h, 20, 3) % 41) - 20
            measured = max(0, target + delta)
    else:
        delta = (hnum(h, 20, 3) % 61) - 20
        measured = max(1, target + delta)
    facts = {'batch_id': batch_id, 'target_units': target, 'ingredients': ingredients, 'measured_output': measured}
    idx = (i // 2) % 6
    text = render(kind, idx, facts, h)
    row = {'id': 'v-' + h[:8] + '-' + str(i + 1), 'sample_no': 1378, 'input': text, 'facts': facts}
    return row

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    for i in range(args.per_task):
        row = make_row(args.seed, i)
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()