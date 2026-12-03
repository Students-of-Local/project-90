import argparse
import hashlib
import json
import sys

def dg(seed,n,salt=''):
    return hashlib.sha256((seed+'-'+str(n)+'-'+salt).encode()).digest()

def pick(d,arr,off=0):
    return arr[d[off%len(d)]%len(arr)]

def col(table,name,sql,key,null):
    return {'table_name':table,'column_name':name,'sql_type':sql,'key_role':key,'nullability':null}

def rel(child,parent,fk,null,uniq):
    return {'child_table':child,'parent_table':parent,'fk_column':fk,'fk_nullability':null,'uniqueness':uniq}

def step(name,owner,kind,nxt):
    return {'step_name':name,'owner':owner,'step_kind':kind,'next_step':nxt}

subjects=['Order Management','Inventory Control','Customer Billing','Supplier Onboarding','Returns Processing','Warehouse Receiving','Payment Reconciliation','Catalog Maintenance','Shipment Tracking','Quality Assurance','Freight Audit','Labor Scheduling']
processes=['Order Fulfilment','Stock Replenishment','Invoice Approval','Vendor Setup','Return Authorization','Inbound Putaway','Settlement Review','Item Enrichment','Dispatch Handoff','Inspection Loop','Carrier Selection','Shift Planning']
tables=['orders','customers','inventory','suppliers','returns','receipts','payments','catalog','shipments','inspections','freight','shifts']
owners=['Order Desk','Warehouse Team','Dispatch','Finance','Procurement','Quality','Logistics','Planning']
steps=['Receive request','Validate details','Check stock','Pick items','Ship order','Close record','Review exception','Approve release','Post entry','Archive file']
sqls=['integer','decimal','varchar','date','timestamp']

def key_cue(k):
    return {'primary':'primary key','foreign':'foreign key','none':'no key'}[k]

def null_cue(x):
    return 'NOT NULL' if x=='not_null' else 'NULLABLE'

def uniq_cue(u):
    return 'unique index' if u=='unique' else 'plain index'

def kind_cue(k):
    return {'start':'start event','task':'task','decision':'decision gateway','end':'end event'}[k]

def col_line(c):
    return c['table_name']+'.'+c['column_name']+' | '+c['sql_type'].upper()+' | '+key_cue(c['key_role'])+' | '+null_cue(c['nullability'])

def rel_line(r):
    return r['child_table']+'.'+r['fk_column']+' references '+r['parent_table']+' ('+null_cue(r['fk_nullability'])+', '+uniq_cue(r['uniqueness'])+')'

def step_line(s):
    return s['step_name']+' | '+s['owner']+' | '+kind_cue(s['step_kind'])+' | '+s['next_step']

def build_facts(seed,n):
    d=dg(seed,n)
    subject=subjects[d[0]%len(subjects)]
    process=processes[d[1]%len(processes)]
    p=tables[d[2]%len(tables)]
    c=tables[(d[2]+3)%len(tables)]
    fk_null='nullable' if n%2 else 'not_null'
    uniq='unique' if n%2 else 'plain'
    cols=[
        col(p,'id',sqls[n%5],'primary','not_null'),
        col(p,'label',sqls[(n+1)%5],'none','nullable' if n%2 else 'not_null'),
        col(c,'id',sqls[(n+2)%5],'primary','not_null'),
        col(c,'parent_ref',sqls[(n+3)%5],'foreign',fk_null),
        col(c,'note',sqls[(n+4)%5],'none','nullable')
    ]
    rels=[rel(c,p,'parent_ref',fk_null,uniq)]
    off=d[3]%len(steps)
    names=[steps[(off+i)%len(steps)] for i in range(5)]
    ow=[owners[(d[4]+i)%len(owners)] for i in range(5)]
    st=[
        step(names[0],ow[0],'start',names[1]),
        step(names[1],ow[1],'task',names[2]),
        step(names[2],ow[2],'decision',names[3]),
        step(names[3],ow[3],'task',names[4]),
        step(names[4],ow[4],'end','none')
    ]
    return {'subject_area':subject,'process_name':process,'columns':cols,'relationships':rels,'steps':st}

def t0(f,doc):
    lines=['# Metadata Design Packet '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'','## Source columns','| table.column | SQL type | key | null rule |','|---|---|---|---|']
    for c in f['columns']:
        lines.append('| '+col_line(c)+' |')
    lines+=['','## Foreign key links']
    for r in f['relationships']:
        lines.append('- '+rel_line(r))
    lines+=['','## Process map','| step | owner | BPMN type | next |','|---|---|---|---|']
    for s in f['steps']:
        lines.append('| '+step_line(s)+' |')
    return '\n'.join(lines)

def t1(f,doc):
    lines=['DOC '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Columns in packet order:']
    for i,c in enumerate(f['columns']):
        lines.append(str(i+1)+'. '+c['table_name']+'.'+c['column_name']+' declared '+c['sql_type'].upper()+' with '+key_cue(c['key_role'])+' and '+null_cue(c['nullability']))
    lines.append('Relationships:')
    for i,r in enumerate(f['relationships']):
        lines.append('R'+str(i+1)+': '+rel_line(r))
    lines.append('Steps:')
    for i,s in enumerate(f['steps']):
        lines.append('S'+str(i+1)+': '+s['step_name']+' performed by '+s['owner']+', '+kind_cue(s['step_kind'])+', next '+s['next_step'])
    return '\n'.join(lines)

def t2(f,doc):
    lines=['Change request '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Columns in packet order:']
    for c in f['columns']:
        lines.append('- '+c['table_name']+'.'+c['column_name']+' '+c['sql_type'].upper()+' '+key_cue(c['key_role'])+' '+null_cue(c['nullability']))
    lines.append('Relationships:')
    for r in f['relationships']:
        lines.append('- '+r['child_table']+'.'+r['fk_column']+' -> '+r['parent_table']+' '+null_cue(r['fk_nullability'])+' '+uniq_cue(r['uniqueness']))
    lines.append('Steps:')
    for s in f['steps']:
        lines.append('- '+s['step_name']+' / '+s['owner']+' / '+kind_cue(s['step_kind'])+' / '+s['next_step'])
    return '\n'.join(lines)

def t3(f,doc):
    lines=['Process Mapping Appendix '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Column register:']
    for c in f['columns']:
        lines.append(c['table_name']+'.'+c['column_name']+' :: '+c['sql_type'].upper()+' :: '+key_cue(c['key_role'])+' :: '+null_cue(c['nullability']))
    lines.append('Relationship register:')
    for r in f['relationships']:
        lines.append(r['child_table']+'.'+r['fk_column']+' -> '+r['parent_table']+' :: '+null_cue(r['fk_nullability'])+' :: '+uniq_cue(r['uniqueness']))
    lines.append('Step register:')
    for s in f['steps']:
        lines.append(s['step_name']+' :: '+s['owner']+' :: '+kind_cue(s['step_kind'])+' :: '+s['next_step'])
    return '\n'.join(lines)

def t4(f,doc):
    lines=['doc_id,subject_area,process_name',doc+','+f['subject_area']+','+f['process_name'],'table.column,sql_type,key_role,nullability']
    for c in f['columns']:
        lines.append(c['table_name']+'.'+c['column_name']+','+c['sql_type'].upper()+','+key_cue(c['key_role'])+','+null_cue(c['nullability']))
    lines.append('child_table,parent_table,fk_column,fk_nullability,uniqueness')
    for r in f['relationships']:
        lines.append(r['child_table']+','+r['parent_table']+','+r['fk_column']+','+null_cue(r['fk_nullability'])+','+uniq_cue(r['uniqueness']))
    lines.append('step_name,owner,step_kind,next_step')
    for s in f['steps']:
        lines.append(s['step_name']+','+s['owner']+','+kind_cue(s['step_kind'])+','+s['next_step'])
    return '\n'.join(lines)

def t5(f,doc):
    lines=['ADR '+doc,'Context: Subject area: '+f['subject_area']+'; Process name: '+f['process_name'],'Decision: record the following metadata.']
    for c in f['columns']:
        lines.append('* '+c['table_name']+'.'+c['column_name']+' is '+c['sql_type'].upper()+', '+key_cue(c['key_role'])+', '+null_cue(c['nullability']))
    lines.append('Relationships:')
    for r in f['relationships']:
        lines.append('* '+r['child_table']+'.'+r['fk_column']+' points to '+r['parent_table']+' with '+null_cue(r['fk_nullability'])+' and '+uniq_cue(r['uniqueness']))
    lines.append('Process flow:')
    for s in f['steps']:
        lines.append('* '+s['step_name']+' ('+s['owner']+') '+kind_cue(s['step_kind'])+' then '+s['next_step'])
    return '\n'.join(lines)

def t6(f,doc):
    lines=['Sprint documentation bundle '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Metadata inventory:']
    for c in f['columns']:
        lines.append('  '+c['table_name']+'.'+c['column_name']+' :: '+c['sql_type'].upper()+' :: '+key_cue(c['key_role'])+' :: '+null_cue(c['nullability']))
    lines.append('Relationship register:')
    for r in f['relationships']:
        lines.append('  '+r['child_table']+'.'+r['fk_column']+' -> '+r['parent_table']+' :: '+null_cue(r['fk_nullability'])+' :: '+uniq_cue(r['uniqueness']))
    lines.append('Flow outline:')
    for i,s in enumerate(f['steps']):
        lines.append('  '+str(i+1)+') '+s['step_name']+' by '+s['owner']+' as '+kind_cue(s['step_kind'])+' next '+s['next_step'])
    return '\n'.join(lines)

def t7(f,doc):
    lines=['Audit worksheet '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Checklist:']
    for c in f['columns']:
        lines.append('[ ] '+c['table_name']+'.'+c['column_name']+' '+c['sql_type'].upper()+' '+key_cue(c['key_role'])+' '+null_cue(c['nullability']))
    for r in f['relationships']:
        lines.append('[ ] link '+r['child_table']+'.'+r['fk_column']+' to '+r['parent_table']+' '+null_cue(r['fk_nullability'])+' '+uniq_cue(r['uniqueness']))
    for s in f['steps']:
        lines.append('[ ] step '+s['step_name']+' owner '+s['owner']+' type '+kind_cue(s['step_kind'])+' next '+s['next_step'])
    return '\n'.join(lines)

def t8(f,doc):
    lines=['Release documentation '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Column schedule:']
    for c in f['columns']:
        lines.append(c['table_name']+'.'+c['column_name']+' '+c['sql_type'].upper()+' '+key_cue(c['key_role'])+' '+null_cue(c['nullability']))
    lines.append('Foreign key schedule:')
    for r in f['relationships']:
        lines.append(r['child_table']+'.'+r['fk_column']+' to '+r['parent_table']+' '+null_cue(r['fk_nullability'])+' '+uniq_cue(r['uniqueness']))
    lines.append('Process schedule:')
    for s in f['steps']:
        lines.append(s['step_name']+' | '+s['owner']+' | '+kind_cue(s['step_kind'])+' | '+s['next_step'])
    return '\n'.join(lines)

def t9(f,doc):
    lines=['Handoff memo '+doc,'Subject area: '+f['subject_area'],'Process name: '+f['process_name'],'Attached metadata:']
    for c in f['columns']:
        lines.append('- '+c['table_name']+'.'+c['column_name']+' '+c['sql_type'].upper()+' '+key_cue(c['key_role'])+' '+null_cue(c['nullability']))
    lines.append('Attached relationships:')
    for r in f['relationships']:
        lines.append('- '+r['child_table']+'.'+r['fk_column']+' references '+r['parent_table']+' '+null_cue(r['fk_nullability'])+' '+uniq_cue(r['uniqueness']))
    lines.append('Attached flow:')
    for s in f['steps']:
        lines.append('- '+s['step_name']+' / '+s['owner']+' / '+kind_cue(s['step_kind'])+' / '+s['next_step'])
    return '\n'.join(lines)

templates=[t0,t1,t2,t3,t4,t5,t6,t7,t8,t9]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--seed',required=True)
    ap.add_argument('--per-task',type=int,default=10)
    args=ap.parse_args()
    nrows=args.per_task
    for n in range(nrows):
        f=build_facts(args.seed,n)
        doc=hashlib.sha256((args.seed+'-'+str(n)+'-doc').encode()).hexdigest()[:8]
        inp=templates[n%len(templates)](f,doc)
        row={'id':'v-s0311-'+str(n).zfill(2),'sample_no':311,'input':inp,'facts':f}
        sys.stdout.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')

if __name__=='__main__':
    main()
