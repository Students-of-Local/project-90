import argparse
import hashlib
import json

PROJECTS = ['Harbor View Annex','Quillon Depot Garage','Northline Pump Station','Cedar Flats Transit Hub','Morrow Creek Bridge Yard','Pinegate Utility Vault','Larkspur Civic Center','Stonebridge Logistics Pad','Alder Point Marina Office','Kestrel Ridge Substation','Blue Heron Water Plant','Copperfield Fire Station','Maple Yard Warehouse','Sable Creek Culvert','Orchard Lane Depot','Granite Bay Pump House','Willow Bend School Annex','Redstone Transit Shelter','Clearwater Meter Vault','Juniper Flats Garage']

KINDS = ['footing','slab','pier']
CUES = {'footing':['spread footing','strip footing','continuous footing'],'slab':['slab on grade','floor slab','concrete slab'],'pier':['pier pad','column pad','pedestal pad']}
PREFIX = {'footing':'F','slab':'S','pier':'P'}
MIX_CUES = {'3000':['3000 psi','3,000 psi'],'4000':['4000 psi','4,000 psi'],'5000':['5000 psi','5,000 psi']}

def h(seed,n,tag):
    return int(hashlib.sha256((seed+'-'+str(n)+'-'+tag).encode()).hexdigest(),16)

def pick(seed,n,tag,seq):
    return seq[h(seed,n,tag)%len(seq)]

def fmt(x):
    if isinstance(x,float) and x.is_integer():
        return str(int(x))
    return str(x)

def make_elements(seed,n):
    count=2+h(seed,n,'count')%3
    elems=[]
    used=set()
    for i in range(count):
        kind=KINDS[(n+i+h(seed,n,'kind'+str(i)))%3]
        if kind=='footing':
            L=pick(seed,n,'L'+str(i),[2,2.5,3,4,5,6])
            W=pick(seed,n,'W'+str(i),[2,2.5,3,4,5,6])
            T=pick(seed,n,'T'+str(i),[10,12,14,16,18])
        elif kind=='slab':
            L=pick(seed,n,'L'+str(i),[10,12,15,20,24,30])
            W=pick(seed,n,'W'+str(i),[10,12,15,20,24,30])
            T=pick(seed,n,'T'+str(i),[4,5,6,8])
        else:
            L=pick(seed,n,'L'+str(i),[2,2.5,3,4])
            W=pick(seed,n,'W'+str(i),[2,2.5,3,4])
            T=pick(seed,n,'T'+str(i),[8,10,12,14,16])
        q=pick(seed,n,'Q'+str(i),[1,2,3,4,6,8,10,12])
        pre=PREFIX[kind]
        mark=pre+str(i+1)
        if h(seed,n,'mark'+str(i))%2==0:
            mark=pre+'-'+str(i+1)
        while mark in used:
            mark=mark+'x'
        used.add(mark)
        elems.append({'mark':mark,'kind':kind,'length_ft':L,'width_ft':W,'thickness_in':T,'quantity':q})
    if len(set(e['kind'] for e in elems))<2:
        elems[-1]['kind']=KINDS[(KINDS.index(elems[-1]['kind'])+1)%3]
    return elems

def make_facts(seed,n):
    p=pick(seed,n,'project',PROJECTS)
    s='S-'+str(100+n)
    mix=['3000','4000','5000'][n%3]
    waste=pick(seed,n,'waste',[3,4,5,6,7,8,10])
    base=pick(seed,n,'base',[2,4,6,8])
    truck=pick(seed,n,'truck',[8,9,10,11,12])
    elems=make_elements(seed,n)
    return {'project_name':p,'sheet_no':s,'mix_psi':mix,'waste_percent':waste,'base_in':base,'truck_capacity_cy':truck,'elements':elems}

def make_rows(seed,n,facts,style):
    rows=[]
    for e in facts['elements']:
        cue=CUES[e['kind']][h(seed,n,'cue'+e['mark'])%len(CUES[e['kind']])]
        M=e['mark']; L=fmt(e['length_ft']); W=fmt(e['width_ft']); T=fmt(e['thickness_in']); Q=str(e['quantity'])
        if style==0:
            rows.append(M+' | '+cue+' | '+L+' ft | '+W+' ft | '+T+' in | '+Q)
        elif style==1:
            rows.append(M+' - '+cue+' - '+L+' ft by '+W+' ft, '+T+' in thick, quantity '+Q)
        elif style==2:
            rows.append(M+': '+cue+', '+L+' ft x '+W+' ft x '+T+' in, qty '+Q)
        elif style==3:
            rows.append(M+' / '+cue+' / L '+L+' ft / W '+W+' ft / T '+T+' in / Q '+Q)
        elif style==4:
            rows.append(M+', '+cue+', '+L+' ft by '+W+' ft, '+T+' in, '+Q+' off')
        elif style==5:
            rows.append(M+' '+cue+' '+L+'ft x '+W+'ft x '+T+'in qty '+Q)
        elif style==6:
            rows.append(M+' - '+cue+' - '+L+' ft / '+W+' ft / '+T+' in / '+Q)
        elif style==7:
            rows.append(M+': '+cue+'; plan '+L+' ft by '+W+' ft; depth '+T+' in; count '+Q)
        elif style==8:
            rows.append(M+' | '+cue+' | '+L+' x '+W+' ft | '+T+' in | '+Q)
        else:
            rows.append(M+' '+cue+' ('+L+' ft x '+W+' ft, '+T+' in) x '+Q)
    return '\n'.join(rows)

def make_input(seed,n,facts):
    style=n%10
    rows=make_rows(seed,n,facts,style)
    p=facts['project_name']; s=facts['sheet_no']; mix=facts['mix_psi']; waste=facts['waste_percent']; base=fmt(facts['base_in']); truck=fmt(facts['truck_capacity_cy'])
    mixcue=MIX_CUES[mix][h(seed,n,'mixcue')%2]
    waste_s=str(waste)+'%' if h(seed,n,'wastes')%2==0 else str(waste)+' percent'
    if style==0:
        return f'''STRUCTURAL PLAN - TITLE BLOCK
Project: {p}
Sheet {s}
GENERAL NOTES
1. Concrete compressive strength: {mixcue}.
2. Waste and overage allowance: {waste_s}.
3. Compacted stone base under slabs on grade: {base} in.
4. Ready-mix truck capacity: {truck} CY.
CONCRETE SCHEDULE
Mark | Type | Length (ft) | Width (ft) | Thickness (in) | Qty
{rows}'''
    if style==1:
        return f'''PROJECT MANUAL EXCERPT
Project Name: {p}
Drawing No. {s}
SPECIFICATION NOTES
- Specified concrete compressive strength {mixcue}.
- Allow {waste_s} for waste and overage.
- Slabs on grade receive {base} in compacted stone base.
- Each ready-mix truck load holds {truck} cubic yards.
ELEMENT SCHEDULE
{rows}'''
    if style==2:
        return f'''PLAN SET COVER SHEET
{s}  {p}
STRUCTURAL SPECIFICATIONS
Concrete strength {mixcue}; waste factor {waste_s}; base thickness {base} in; truck capacity {truck} CY.
SCHEDULE OF CONCRETE ELEMENTS
{rows}'''
    if style==3:
        return f'''DRAWING {s}
PROJECT {p}
NOTES:
Concrete: {mixcue}
Overage: {waste_s}
Base: {base} in compacted stone
Truck: {truck} CY
CONCRETE ELEMENT LIST
{rows}'''
    if style==4:
        return f'''CIVIL/STRUCTURAL ISSUE
Project: {p}
Sheet: {s}
Materials and placement notes:
- {mixcue} concrete.
- Include {waste_s} waste.
- {base} in stone base below slabs.
- Truck capacity {truck} CY.
Bill of concrete elements:
{rows}'''
    if style==5:
        return f'''BLUEPRINT TITLE BLOCK
{p}
{s}
SPEC NOTES
Compressive strength {mixcue}; waste {waste_s}; base {base} in; truck {truck} CY.
CONCRETE QUANTITY SCHEDULE
{rows}'''
    if style==6:
        return f'''STRUCTURAL SPECIFICATION SHEET
Project {p} / Sheet {s}
A. Concrete mix: {mixcue}
B. Waste allowance: {waste_s}
C. Stone base: {base} in
D. Truck capacity: {truck} CY
ELEMENT SCHEDULE
{rows}'''
    if style==7:
        return f'''PLAN REVIEW PACKET
Project name: {p}
Sheet no. {s}
Review notes:
Specified strength is {mixcue}.
Waste and overage is {waste_s}.
Base under slabs is {base} in.
One truck load is {truck} CY.
Concrete elements:
{rows}'''
    if style==8:
        return f'''ISSUE FOR CONSTRUCTION
{p} - {s}
GENERAL NOTES
Concrete strength: {mixcue}
Waste: {waste_s}
Base: {base} in
Truck: {truck} CY
SCHEDULE
{rows}'''
    return f'''PROJECT DOCUMENT
Title: {p}
Sheet: {s}
Specification summary:
{mixcue} concrete, {waste_s} waste, {base} in base, {truck} CY trucks.
Concrete schedule:
{rows}'''

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--seed',required=True)
    ap.add_argument('--per-task',type=int,required=True)
    args=ap.parse_args()
    ids=set()
    for i in range(args.per_task):
        facts=make_facts(args.seed,i)
        inp=make_input(args.seed,i,facts)
        idv='v-'+hashlib.sha256((args.seed+'-'+str(i)+'-id').encode()).hexdigest()[:12]
        while idv in ids:
            idv='v-'+hashlib.sha256((args.seed+'-'+str(i)+'-id-'+str(len(ids))).encode()).hexdigest()[:12]
        ids.add(idv)
        row={'id':idv,'sample_no':392,'input':inp,'facts':facts}
        print(json.dumps(row,separators=(',',':')))

if __name__=='__main__':
    main()
