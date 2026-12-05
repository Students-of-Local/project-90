import argparse
import hashlib
import json

def digest(seed, idx, salt):
    return hashlib.sha256((seed + '-' + str(idx) + '-' + salt).encode()).hexdigest()

def pick(seed, idx, salt, seq):
    return seq[int(digest(seed, idx, salt), 16) % len(seq)]

def number(seed, idx, salt, lo, hi, step=1):
    span = (hi - lo) // step + 1
    return lo + (int(digest(seed, idx, salt), 16) % span) * step

def make_facts(seed, idx):
    methods = ['strapping', 'chaining', 'blocking', 'combined']
    method = methods[idx % len(methods)]
    vehicle_ids = ['TRK-204', 'TRL-118', 'VAN-77', 'CTR-9', 'TRK-512', 'TRL-63', 'VAN-41', 'CTR-22', 'TRK-309', 'TRL-85']
    cargo_names = ['Steel Coils', 'Palletized Cement', 'Machine Parts', 'Timber Bundles', 'Ceramic Tiles', 'Pipe Sections', 'Bagged Resin', 'Glass Panels', 'Copper Wire', 'Dry Goods']
    vehicle_id = pick(seed, idx, 'veh', vehicle_ids)
    cargo_name = pick(seed, idx, 'cargo', cargo_names)
    cargo_weight = number(seed, idx, 'cw', 1200, 24000, 10)
    max_capacity = number(seed, idx, 'cap', 2000, 30000, 10)
    securing_points = number(seed, idx, 'sp', 2, 12)
    required_securing_points = number(seed, idx, 'rp', 2, 12)
    stability_factor = number(seed, idx, 'st', 80, 160) / 100.0
    min_stability_factor = number(seed, idx, 'ms', 90, 140) / 100.0
    return {
        'vehicle_id': vehicle_id,
        'cargo_name': cargo_name,
        'cargo_weight_kg': cargo_weight,
        'max_capacity_kg': max_capacity,
        'securing_points': securing_points,
        'required_securing_points': required_securing_points,
        'stability_factor': stability_factor,
        'min_stability_factor': min_stability_factor,
        'securing_method': method
    }

def t0(f):
    return 'LOADING PLAN MEMO\nTo: Dispatch Supervisor\nFrom: Load Control\nSubject: Load plan for vehicle ' + f['vehicle_id'] + '\n\nThe vehicle ' + f['vehicle_id'] + ' is assigned to move ' + f['cargo_name'] + '. The cargo line shows a total cargo weight of ' + str(f['cargo_weight_kg']) + ' kg. The vehicle data plate lists a maximum load capacity of ' + str(f['max_capacity_kg']) + ' kg.\n\nSecuring specification: the plan provides ' + str(f['securing_points']) + ' securing points; the specification requires ' + str(f['required_securing_points']) + ' securing points. The primary securing method is ' + f['securing_method'] + '. Stability worksheet records a stability factor of ' + format(f['stability_factor'], '.2f') + ' for this configuration; the minimum acceptable stability factor is ' + format(f['min_stability_factor'], '.2f') + '.\n\nPlease verify loading and securing before release.'

def t1(f):
    return 'VEHICLE INSPECTION AND LOAD SHEET\nUnit: ' + f['vehicle_id'] + '\nCargo description: ' + f['cargo_name'] + '\nScale ticket weight: ' + str(f['cargo_weight_kg']) + ' kg\nCapacity plate: ' + str(f['max_capacity_kg']) + ' kg maximum load\n\nSecuring check\nPoints fitted: ' + str(f['securing_points']) + '\nPoints required by securing specification: ' + str(f['required_securing_points']) + '\nMethod observed: ' + f['securing_method'] + '\nStability factor measured: ' + format(f['stability_factor'], '.2f') + '\nMinimum stability factor allowed: ' + format(f['min_stability_factor'], '.2f') + '\n\nInspector note: confirm that the load can be carried and secured as described.'

def t2(f):
    return 'TRANSPORT ORDER PACKET\nOrder line 1: vehicle ' + f['vehicle_id'] + ', cargo ' + f['cargo_name'] + '\nLine 2: cargo weight ' + str(f['cargo_weight_kg']) + ' kg; vehicle maximum capacity ' + str(f['max_capacity_kg']) + ' kg\nLine 3: securing points available ' + str(f['securing_points']) + '; required ' + str(f['required_securing_points']) + '\nLine 4: securing method ' + f['securing_method'] + '\nLine 5: stability factor ' + format(f['stability_factor'], '.2f') + '; minimum ' + format(f['min_stability_factor'], '.2f') + '\n\nDispatch instruction: determine whether this vehicle can transport the cargo under the stated loading and securing conditions.'

def t3(f):
    return 'CONTAINER LOADING CHECKLIST\nContainer/vehicle identifier: ' + f['vehicle_id'] + '\nItem loaded: ' + f['cargo_name'] + '\nDeclared item weight: ' + str(f['cargo_weight_kg']) + ' kg\nRated maximum capacity: ' + str(f['max_capacity_kg']) + ' kg\n\nSecuring arrangement\nNumber of securing points in the loading plan: ' + str(f['securing_points']) + '\nNumber required by the securing specification: ' + str(f['required_securing_points']) + '\nPrimary method: ' + f['securing_method'] + '\n\nStability review\nCalculated stability factor: ' + format(f['stability_factor'], '.2f') + '\nMinimum acceptable stability factor: ' + format(f['min_stability_factor'], '.2f') + '\n\nCheck all entries before sealing.'

def t4(f):
    return 'DISPATCH BINDER - PAGE 7\nVehicle assignment: ' + f['vehicle_id'] + '\nCargo: ' + f['cargo_name'] + '\nWeight on manifest: ' + str(f['cargo_weight_kg']) + ' kg\nMaximum permissible load: ' + str(f['max_capacity_kg']) + ' kg\n\nSecuring schedule\nProvided points: ' + str(f['securing_points']) + '\nRequired points: ' + str(f['required_securing_points']) + '\nSecuring method: ' + f['securing_method'] + '\n\nStability annex\nStated factor: ' + format(f['stability_factor'], '.2f') + '\nMinimum factor: ' + format(f['min_stability_factor'], '.2f') + '\n\nPlanner must decide if the assignment is within capability.'

def t5(f):
    return 'LOAD SECUREMENT PROCEDURE RECORD\nVehicle: ' + f['vehicle_id'] + '\nCargo item: ' + f['cargo_name'] + '\nCargo mass: ' + str(f['cargo_weight_kg']) + ' kg\nVehicle capacity: ' + str(f['max_capacity_kg']) + ' kg\n\nThe procedure calls for ' + str(f['required_securing_points']) + ' securing points; the loading plan lists ' + str(f['securing_points']) + ' points. The selected method is ' + f['securing_method'] + '. The stability factor for the load is ' + format(f['stability_factor'], '.2f') + ', and the specification minimum is ' + format(f['min_stability_factor'], '.2f') + '.\n\nRecord the capability determination.'

def t6(f):
    return 'WORK ORDER AND TARE SHEET\nWork order vehicle: ' + f['vehicle_id'] + '\nMaterial: ' + f['cargo_name'] + '\nGross cargo weight: ' + str(f['cargo_weight_kg']) + ' kg\nLegal/vehicle maximum: ' + str(f['max_capacity_kg']) + ' kg\n\nSecuring data\nActual points: ' + str(f['securing_points']) + '\nSpecification points: ' + str(f['required_securing_points']) + '\nMethod: ' + f['securing_method'] + '\n\nStability data\nActual factor: ' + format(f['stability_factor'], '.2f') + '\nRequired minimum: ' + format(f['min_stability_factor'], '.2f') + '\n\nSupervisor: assess transport capability from these entries.'

def t7(f):
    return 'PRE-TRIP LOAD AUDIT\nAudit reference vehicle ' + f['vehicle_id'] + '\nCargo under review: ' + f['cargo_name'] + '\nWeight recorded at scale: ' + str(f['cargo_weight_kg']) + ' kg\nCapacity marked on vehicle: ' + str(f['max_capacity_kg']) + ' kg\n\nSecuring audit\nPoints installed: ' + str(f['securing_points']) + '\nPoints mandated: ' + str(f['required_securing_points']) + '\nSecuring type: ' + f['securing_method'] + '\n\nStability audit\nFactor computed: ' + format(f['stability_factor'], '.2f') + '\nFactor floor: ' + format(f['min_stability_factor'], '.2f') + '\n\nOutcome field: determine whether the cargo may be transported.'

def t8(f):
    return 'CARGO MOVEMENT FILE\nFile vehicle: ' + f['vehicle_id'] + '\nFile cargo: ' + f['cargo_name'] + '\nFile weight: ' + str(f['cargo_weight_kg']) + ' kg\nFile capacity: ' + str(f['max_capacity_kg']) + ' kg\n\nSecuring file\nFile points provided: ' + str(f['securing_points']) + '\nFile points required: ' + str(f['required_securing_points']) + '\nFile method: ' + f['securing_method'] + '\n\nStability file\nFile stability factor: ' + format(f['stability_factor'], '.2f') + '\nFile minimum stability factor: ' + format(f['min_stability_factor'], '.2f') + '\n\nClerk note: read the file and determine transportation capability.'

def t9(f):
    return 'YARD RELEASE SHEET\nRelease for ' + f['vehicle_id'] + '\nLoad description: ' + f['cargo_name'] + '\nScale weight: ' + str(f['cargo_weight_kg']) + ' kg\nMaximum load rating: ' + str(f['max_capacity_kg']) + ' kg\n\nSecuring release data\nFitted securing points: ' + str(f['securing_points']) + '\nRequired securing points: ' + str(f['required_securing_points']) + '\nRelease securing method: ' + f['securing_method'] + '\n\nStability release data\nRelease stability factor: ' + format(f['stability_factor'], '.2f') + '\nMinimum release stability factor: ' + format(f['min_stability_factor'], '.2f') + '\n\nRelease decision must state whether the vehicle can carry and secure this cargo.'

templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for idx in range(args.per_task):
        facts = make_facts(args.seed, idx)
        text = templates[idx % len(templates)](facts)
        row = {
            'id': 'v-s1498-' + format(idx, '02d') + '-' + digest(args.seed, idx, 'id')[:6],
            'sample_no': 1498,
            'input': text,
            'facts': facts
        }
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
