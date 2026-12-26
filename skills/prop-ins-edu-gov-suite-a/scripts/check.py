#!/usr/bin/env python3
from __future__ import annotations
import argparse,json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

T2W={"Vacated unit make-ready vendor bills CSV vs turn budget to variance & days-down":"gov-re-unit-turn-budget-variance","County parcel assessments CSV vs subject property to $/sqft tax-appeal equity grid":"gov-re-tax-appeal-equity-grid","Property work-order tickets CSV + priority SLA matrix to breach & dispatch audit":"gov-re-workorder-sla-countdown","Maintenance vendor compliance CSV (COI expiry, W-9, license) to PO dispatch gate":"gov-re-vendor-coi-w9-dispatch","Vacant unit & seasonal freeze-alert inspection CSV to winterization compliance log":"gov-re-vacant-winterization-log","52-week wage statement CSV + state WC min/max table to AWW & weekly TTD benefit":"gov-ins-wc-ttd-aww-weekly-cap","Contractor repair scope CSV (RCV, tax, O&P 10/10, deprec) to claim settlement tie":"gov-ins-xact-scope-op-tieout","Producer CE course completions CSV + state cycle rules to ethics/flood/LTC gap":"gov-ins-producer-ce-deficit-chk","Agency commission receipts CSV + new/renewal split rules to producer pay sheet":"gov-ins-producer-new-renew-tier","Multi-state employer WC policies CSV to state notice-poster & EMR packet audit":"gov-ins-wc-posting-mod-delivery","Student item-response matrix CSV to CTT p-value difficulty & point-biserial":"gov-edu-ctt-item-discrimination","Canvas/LMS gradebook CSV + drop-lowest-N & category weights to final course %":"gov-edu-weighted-drop-lowest-calc","Raw exam scores CSV + target mean/SD or sqrt-curve formula to curved grades":"gov-edu-exam-curve-zscore-clamp","Dual-grader essay/project scores CSV to >threshold adjudication & Cohen kappa":"gov-edu-interrater-calibration","Course learning-outcomes table + exam items CSV to Bloom-level coverage map":"gov-edu-bloom-objective-align","Excused-absence / waived quiz flags CSV to proportional weight redistribution":"gov-edu-excused-weight-rebalance","PhD/MS student cohort milestones CSV to candidacy & 7-year time-to-degree audit":"gov-edu-grad-time-to-degree-clock","Applicant packet checklist + reader scores CSV to completeness & score tie-out":"gov-edu-admissions-file-rubric","Student Pomodoro/focus log CSV + weekly exam goals to subject-hour balance":"gov-edu-study-pomodoro-hour-tie","Practice-test missed questions CSV (MCAT/LSAT/Bar/STEM) to topic weakness & .ics":"gov-edu-error-log-retest-sched"}
KNOWN=set(T2W.values())
PFX=("Subject:","Ticket:","Memo -","Work Request:","Example Intake:")
BLOOM={"remember","understand","apply","analyze","evaluate","create"}

def _nd(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError('duplicate key')
        out[k]=v
    return out
def _nc(tok): raise ValueError('bad constant')
def _jl(text): return json.loads(text,object_pairs_hook=_nd,parse_constant=_nc)
def _eq(a,b):
    if type(a) is not type(b): return False
    if isinstance(a,dict): return set(a.keys())==set(b.keys()) and all(_eq(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(_eq(x,y) for x,y in zip(a,b))
    return a==b
def _num(s): return len(s)>0 and all('0'<=c<='9' for c in s)
def _snum(s):
    if s=='': return False
    return _num(s[1:]) if s[0]=='-' else _num(s)
def _sc(tok):
    if tok=='null': return None
    if tok=='true': return True
    if tok=='false': return False
    if _snum(tok): return int(tok)
    if len(tok)>=2 and tok[0]=='"' and tok[-1]=='"':
        v=json.loads(tok)
        if type(v) is not str: raise ValueError('bad quoted')
        return v
    if tok[:1] in '[{': return _jl(tok)
    raise ValueError('bad scalar')
def _title(text):
    for line in text.splitlines():
        s=line.strip()
        for p in PFX:
            if s.startswith(p):
                r=s[len(p):].strip()
                if r: return r
    return None
def _bullets(text):
    out=[]
    for line in text.splitlines():
        if not line.startswith('- '): continue
        body=line[2:]; i=body.find(': ')
        if i<0: continue
        out.append((body[:i],body[i+2:]))
    return out
def _ii(v): return type(v) is int
def _txt(v):
    if type(v) is not str or len(v)==0 or v!=v.strip(): return None
    if any(ord(c)<32 or ord(c)==127 for c in v): return None
    return v
def _date(v):
    t=_txt(v)
    if t is None or len(t)!=10 or t[4]!='-' or t[7]!='-': return None
    y,m,d=t[0:4],t[5:7],t[8:10]
    if not (_num(y) and _num(m) and _num(d)): return None
    yi,mi,di=int(y),int(m),int(d)
    if yi<1900 or yi>2100 or mi<1 or mi>12 or di<1 or di>31: return None
    if mi in (4,6,9,11) and di>30: return None
    if mi==2:
        leap=(yi%4==0 and (yi%100!=0 or yi%400==0))
        if di>(29 if leap else 28): return None
    return t
def _ord(s):
    y=int(s[0:4]); m=int(s[5:7]); d=int(s[8:10])
    if m<=2: y-=1; m+=12
    return 365*y+y//4-y//100+y//400+(153*(m-3)+2)//5+d-306
def _dd(a,b): return _ord(a)-_ord(b)
def _add_days(ds,days):
    y0=int(ds[0:4]); m0=int(ds[5:7]); d0=int(ds[8:10]); adj=(14-m0)//12
    yy=y0+4800-adj; mm=m0+12*adj-3
    jdn=d0+(153*mm+2)//5+365*yy+yy//4-yy//100+yy//400-32045
    z=jdn+days+32044; a=z; b=(4*a+3)//146097; c=a-(146097*b)//4; d=(4*c+3)//1461; e=c-(1461*d)//4; mp=(5*e+2)//153
    day=e-(153*mp+2)//5+1; month=mp+3-12*(mp//10); year=100*b+d-4800+(mp//10)
    return f"{year:04d}-{month:02d}-{day:02d}"
def _add_years(ds,years):
    y=int(ds[0:4])+years; m=ds[5:7]; d=ds[8:10]; cand=f"{y:04d}-{m}-{d}"
    if _date(cand) is None and m=='02' and d=='29': return f"{y:04d}-02-28"
    return cand
def _qmoney(num,den):
    if den==0: raise ValueError('bad_input')
    neg=(num<0)^(den<0); n=abs(num); d=abs(den); whole=n//d; rem=n%d
    if rem+rem>=d: whole+=1
    return -whole if neg else whole
def _qdec(value,places): return str(value.quantize(Decimal(places), rounding=ROUND_HALF_UP))
def _sp(text): return [] if text=='' else text.split('|')
def _need(tid,miss): return {"task_id":tid,"status":"needs_more_data","missing":sorted(miss)}
def _bad(tid,code='bad_input'): return {"task_id":tid,"status":"invalid","error":code}
def _req(f,need,tid):
    miss=[k for k in need if k not in f]
    if miss: return _need(tid,miss)
    if set(f.keys())!=set(need): return _bad(tid,'bad_shape')
    return None

def _v_turn(tid,f):
    e=_req(f,["unit_id","budget_cents","target_days","actual_days","bills"],tid)
    if e:return e
    unit=_txt(f['unit_id']); budget=f['budget_cents']; td=f['target_days']; ad=f['actual_days']; bt=_txt(f['bills'])
    if unit is None or not _ii(budget) or not _ii(td) or not _ii(ad) or bt is None or budget<0 or td<0 or ad<0: return _bad(tid)
    rows=[]; total=0
    for part in _sp(bt):
        if part.count(':')!=1: return _bad(tid)
        nm,amt_s=part.split(':',1); nm=nm.strip()
        if nm=='' or not _snum(amt_s): return _bad(tid)
        amt=int(amt_s)
        if amt<0: return _bad(tid)
        total+=amt; rows.append({"name":nm,"amount_cents":amt})
    rows.sort(key=lambda r:(r['name'],r['amount_cents']))
    return {"task_id":tid,"status":"valid","unit_id":unit,"total_cents":total,"budget_cents":budget,"variance_cents":total-budget,"over_budget":total>budget,"target_days":td,"actual_days":ad,"days_down_delta":ad-td,"bill_count":len(rows),"bills":rows}

def _v_tax(tid,f):
    e=_req(f,["subject_id","subject_sqft","subject_assessed_cents","comps"],tid)
    if e:return e
    sid=_txt(f['subject_id']); sqft=f['subject_sqft']; assessed=f['subject_assessed_cents']; ct=_txt(f['comps'])
    if sid is None or not _ii(sqft) or not _ii(assessed) or ct is None or sqft<=0 or assessed<0: return _bad(tid)
    comps=[]
    for part in _sp(ct):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        cid,sq_s,as_s=bits
        if cid=='' or not _num(sq_s) or not _num(as_s): return _bad(tid)
        csq=int(sq_s); cas=int(as_s)
        if csq<=0: return _bad(tid)
        comps.append({"comp_id":cid,"sqft":csq,"assessed_cents":cas,"cents_per_sqft":_qdec(Decimal(cas)/Decimal(csq),'0.01')})
    comps.sort(key=lambda r:(r['comp_id'],r['assessed_cents']))
    vals=sorted(Decimal(c['cents_per_sqft']) for c in comps)
    if vals:
        n=len(vals); mid=n//2; med=vals[mid] if n%2==1 else (vals[mid-1]+vals[mid])/Decimal(2)
        med_s=_qdec(med,'0.01'); suggested=int((Decimal(med_s)*Decimal(sqft)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    else:
        med_s='0.00'; suggested=assessed
    reduction=assessed-suggested
    if reduction<0: reduction=0
    return {"task_id":tid,"status":"valid","subject_id":sid,"subject_sqft":sqft,"subject_assessed_cents":assessed,"subject_cents_per_sqft":_qdec(Decimal(assessed)/Decimal(sqft),'0.01'),"comp_median_cents_per_sqft":med_s,"suggested_assessed_cents":suggested,"suggested_reduction_cents":reduction,"comp_count":len(comps),"comps":comps}

def _v_sla(tid,f):
    e=_req(f,["report_date","tickets","sla_days"],tid)
    if e:return e
    report=_date(f['report_date']); tt=_txt(f['tickets']); st=_txt(f['sla_days'])
    if report is None or tt is None or st is None: return _bad(tid)
    sm={}
    for part in _sp(st):
        if part.count(':')!=1: return _bad(tid)
        pr,ds=part.split(':',1); pr=pr.strip().lower()
        if pr not in ('high','medium','low') or not _num(ds): return _bad(tid)
        sm[pr]=int(ds)
    if set(sm.keys())!={'high','medium','low'}: return _bad(tid)
    rows=[]; breached=0; open_n=0
    for part in _sp(tt):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=4: return _bad(tid)
        ticket,opened_s,prio_s,state_s=bits; opened=_date(opened_s); prio=prio_s.lower(); state=state_s.lower()
        if ticket=='' or opened is None or prio not in sm or state not in ('open','closed'): return _bad(tid)
        age=_dd(report,opened)
        if age<0: return _bad(tid)
        lim=sm[prio]; is_b=(state=='open' and age>lim)
        if is_b: breached+=1
        if state=='open': open_n+=1
        rows.append({"ticket_id":ticket,"opened_date":opened,"priority":prio,"state":state,"age_days":age,"sla_days":lim,"breached":is_b})
    rows.sort(key=lambda r:(r['ticket_id'],r['opened_date']))
    return {"task_id":tid,"status":"valid","report_date":report,"ticket_count":len(rows),"open_count":open_n,"breached_count":breached,"tickets":rows}

def _v_coi(tid,f):
    e=_req(f,["as_of_date","vendors"],tid)
    if e:return e
    as_of=_date(f['as_of_date']); vt=_txt(f['vendors'])
    if as_of is None or vt is None: return _bad(tid)
    rows=[]; blocked=0
    for part in _sp(vt):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=4: return _bad(tid)
        vid,coi_s,w9_s,lic_s=bits; coi=_date(coi_s); w9=w9_s.lower(); lic=lic_s.lower()
        if vid=='' or coi is None or w9 not in ('yes','no') or lic not in ('active','expired','missing'): return _bad(tid)
        coi_ok=_dd(coi,as_of)>=0; w9_ok=(w9=='yes'); lic_ok=(lic=='active'); reasons=[]
        if not coi_ok: reasons.append('coi_expired')
        if not w9_ok: reasons.append('missing_w9')
        if not lic_ok: reasons.append('license_'+lic)
        allowed=coi_ok and w9_ok and lic_ok
        if not allowed: blocked+=1
        rows.append({"vendor_id":vid,"coi_expiry":coi,"coi_valid":coi_ok,"w9_on_file":w9_ok,"license_status":lic,"dispatch_allowed":allowed,"block_reasons":reasons})
    rows.sort(key=lambda r:r['vendor_id'])
    return {"task_id":tid,"status":"valid","as_of_date":as_of,"vendor_count":len(rows),"blocked_count":blocked,"vendors":rows}

def _v_winter(tid,f):
    e=_req(f,["freeze_alert","units"],tid)
    if e:return e
    alert=f['freeze_alert']; ut=_txt(f['units'])
    if type(alert) is not bool or ut is None: return _bad(tid)
    rows=[]; bad_n=0
    for part in _sp(ut):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=4: return _bad(tid)
        uid,vs,hs,ds=bits; vacant=vs.lower(); heat=hs.lower(); drip=ds.lower()
        if uid=='' or vacant not in ('yes','no') or heat not in ('on','off') or drip not in ('yes','no'): return _bad(tid)
        is_v=vacant=='yes'; is_h=heat=='on'; is_d=drip=='yes'; issues=[]
        if alert and is_v:
            if not is_h: issues.append('heat_off')
            if not is_d: issues.append('no_drip')
        ok=len(issues)==0
        if not ok: bad_n+=1
        rows.append({"unit_id":uid,"vacant":is_v,"heat_on":is_h,"drip_set":is_d,"compliant":ok,"issues":issues})
    rows.sort(key=lambda r:r['unit_id'])
    return {"task_id":tid,"status":"valid","freeze_alert":alert,"unit_count":len(rows),"noncompliant_count":bad_n,"units":rows}

def _v_ttd(tid,f):
    e=_req(f,["claimant_id","min_weekly_cents","max_weekly_cents","comp_rate_bp","wages"],tid)
    if e:return e
    cid=_txt(f['claimant_id']); mn=f['min_weekly_cents']; mx=f['max_weekly_cents']; rate=f['comp_rate_bp']; wt=_txt(f['wages'])
    if cid is None or not _ii(mn) or not _ii(mx) or not _ii(rate) or wt is None or mn<0 or mx<mn or rate<0 or rate>10000: return _bad(tid)
    rows=[]; total=0
    for part in _sp(wt):
        if part.count(':')!=1: return _bad(tid)
        wk_s,amt_s=part.split(':',1); wk_s=wk_s.strip()
        if not _num(wk_s) or not _num(amt_s): return _bad(tid)
        wk=int(wk_s); amt=int(amt_s)
        if wk<1 or wk>52 or amt<0: return _bad(tid)
        total+=amt; rows.append({"week":wk,"gross_cents":amt})
    rows.sort(key=lambda r:r['week'])
    if not rows: return _bad(tid)
    aww=_qmoney(total,52); raw=_qmoney(aww*rate,10000); capped=raw; cap='none'
    if raw<mn: capped=mn; cap='min'
    elif raw>mx: capped=mx; cap='max'
    return {"task_id":tid,"status":"valid","claimant_id":cid,"weeks_count":len(rows),"total_wages_cents":total,"aww_cents":aww,"comp_rate_bp":rate,"raw_ttd_cents":raw,"weekly_ttd_cents":capped,"cap_applied":cap,"wages":rows}

def _v_xact(tid,f):
    e=_req(f,["claim_id","items","tax_rate_bp","overhead_pct","profit_pct"],tid)
    if e:return e
    cid=_txt(f['claim_id']); it=_txt(f['items']); tax=f['tax_rate_bp']; oh=f['overhead_pct']; pr=f['profit_pct']
    if cid is None or it is None or not _ii(tax) or not _ii(oh) or not _ii(pr) or tax<0 or tax>5000 or oh not in (0,10) or pr not in (0,10): return _bad(tid)
    rows=[]; rcv_sum=0; dep_sum=0
    for part in _sp(it):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        desc,rcv_s,dep_s=bits
        if desc=='' or not _num(rcv_s) or not _num(dep_s): return _bad(tid)
        rcv=int(rcv_s); dep=int(dep_s)
        if dep>rcv: return _bad(tid)
        acv=rcv-dep; rcv_sum+=rcv; dep_sum+=dep
        rows.append({"description":desc,"rcv_cents":rcv,"depreciation_cents":dep,"acv_cents":acv})
    rows.sort(key=lambda r:(r['description'],r['rcv_cents']))
    acv_sum=rcv_sum-dep_sum; tax_c=_qmoney(acv_sum*tax,10000); oh_c=_qmoney(acv_sum*oh,100); pr_c=_qmoney(acv_sum*pr,100)
    return {"task_id":tid,"status":"valid","claim_id":cid,"item_count":len(rows),"rcv_total_cents":rcv_sum,"depreciation_total_cents":dep_sum,"acv_total_cents":acv_sum,"tax_cents":tax_c,"overhead_cents":oh_c,"profit_cents":pr_c,"net_claim_cents":acv_sum+tax_c+oh_c+pr_c,"items":rows}

def _v_ce(tid,f):
    e=_req(f,["producer_id","cycle_hours_required","ethics_required","flood_required","ltc_required","courses"],tid)
    if e:return e
    pid=_txt(f['producer_id']); reqs=[f['cycle_hours_required'],f['ethics_required'],f['flood_required'],f['ltc_required']]; ct=_txt(f['courses'])
    if pid is None or ct is None or any((not _ii(v) or v<0 or v>200) for v in reqs): return _bad(tid)
    req_total,req_eth,req_flood,req_ltc=reqs; rows=[]; tot=eth=flood=ltc=0
    for part in _sp(ct):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        code,hrs_s,cat_s=bits; cat=cat_s.lower()
        if code=='' or not _num(hrs_s) or cat not in ('general','ethics','flood','ltc'): return _bad(tid)
        hrs=int(hrs_s)
        if hrs<0 or hrs>100: return _bad(tid)
        tot+=hrs
        if cat=='ethics': eth+=hrs
        elif cat=='flood': flood+=hrs
        elif cat=='ltc': ltc+=hrs
        rows.append({"course_code":code,"hours":hrs,"category":cat})
    rows.sort(key=lambda r:(r['course_code'],r['category']))
    deficits={"total_hours_deficit":max(0,req_total-tot),"ethics_hours_deficit":max(0,req_eth-eth),"flood_hours_deficit":max(0,req_flood-flood),"ltc_hours_deficit":max(0,req_ltc-ltc)}
    return {"task_id":tid,"status":"valid","producer_id":pid,"completed_total_hours":tot,"completed_ethics_hours":eth,"completed_flood_hours":flood,"completed_ltc_hours":ltc,**deficits,"compliant":all(v==0 for v in deficits.values()),"courses":rows}

def _v_renewal(tid,f):
    e=_req(f,["producer_id","new_rate_bp","renewal_rate_bp","receipts"],tid)
    if e:return e
    pid=_txt(f['producer_id']); nb=f['new_rate_bp']; rb=f['renewal_rate_bp']; rt=_txt(f['receipts'])
    if pid is None or not _ii(nb) or not _ii(rb) or rt is None or nb<0 or nb>10000 or rb<0 or rb>10000: return _bad(tid)
    rows=[]; nprem=0; rprem=0
    for part in _sp(rt):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        pol,kind_s,prem_s=bits; kind=kind_s.lower()
        if pol=='' or kind not in ('new','renewal') or not _num(prem_s): return _bad(tid)
        prem=int(prem_s)
        if prem<0: return _bad(tid)
        bp=nb if kind=='new' else rb
        comm=_qmoney(prem*bp,10000)
        if kind=='new': nprem+=prem
        else: rprem+=prem
        rows.append({"policy_id":pol,"kind":kind,"premium_cents":prem,"commission_cents":comm})
    rows.sort(key=lambda r:(r['policy_id'],r['kind']))
    nc=_qmoney(nprem*nb,10000); rc=_qmoney(rprem*rb,10000)
    return {"task_id":tid,"status":"valid","producer_id":pid,"new_premium_cents":nprem,"renewal_premium_cents":rprem,"new_commission_cents":nc,"renewal_commission_cents":rc,"total_commission_cents":nc+rc,"receipts":rows}

def _v_posting(tid,f):
    e=_req(f,["employer_id","policies"],tid)
    if e:return e
    eid=_txt(f['employer_id']); pt=_txt(f['policies'])
    if eid is None or pt is None: return _bad(tid)
    rows=[]; bad_n=0
    for part in _sp(pt):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=4: return _bad(tid)
        st_s,poster_s,emr_s,lang_s=bits; st=st_s.upper(); poster=poster_s.lower(); emr=emr_s.lower(); lang=lang_s.lower()
        if len(st)!=2 or not st.isalpha() or poster not in ('yes','no') or emr not in ('yes','no') or lang not in ('en','es','bi','other'): return _bad(tid)
        pok=poster=='yes'; eok=emr=='yes'; ok=pok and eok; gaps=[]
        if not pok: gaps.append('poster_missing')
        if not eok: gaps.append('emr_missing')
        if not ok: bad_n+=1
        rows.append({"state":st,"poster_posted":pok,"emr_packet_delivered":eok,"language":lang,"compliant":ok,"gaps":gaps})
    rows.sort(key=lambda r:r['state'])
    return {"task_id":tid,"status":"valid","employer_id":eid,"policy_count":len(rows),"noncompliant_count":bad_n,"policies":rows}

def _v_ctt(tid,f):
    e=_req(f,["exam_id","responses"],tid)
    if e:return e
    exam=_txt(f['exam_id']); rt=_txt(f['responses'])
    if exam is None or rt is None: return _bad(tid)
    rows=[]; totals=[]
    for part in _sp(rt):
        bits=part.split(':')
        if len(bits)!=3: return _bad(tid)
        sid,total_s,items_s=[p.strip() for p in bits]
        if sid=='' or not _num(total_s): return _bad(tid)
        total=int(total_s); item_map={}
        for ip in items_s.split(','):
            if ip=='' or ip.count('=')!=1: return _bad(tid)
            qid,val_s=ip.split('=',1); qid=qid.strip(); val_s=val_s.strip()
            if qid=='' or val_s not in ('0','1') or qid in item_map: return _bad(tid)
            item_map[qid]=int(val_s)
        rows.append({"student_id":sid,"total":total,"items":item_map}); totals.append(total)
    if not rows: return _bad(tid)
    item_ids=sorted({qid for r in rows for qid in r['items'].keys()})
    for r in rows:
        if set(r['items'].keys())!=set(item_ids): return _bad(tid)
    n=len(rows); mean_total=Decimal(sum(totals))/Decimal(n); out=[]; flagged_n=0
    for qid in item_ids:
        correct=sum(r['items'][qid] for r in rows); p=Decimal(correct)/Decimal(n)
        ctot=[r['total'] for r in rows if r['items'][qid]==1]; itot=[r['total'] for r in rows if r['items'][qid]==0]
        pbi=Decimal('0.00')
        if ctot and itot:
            mean_c=Decimal(sum(ctot))/Decimal(len(ctot)); mean_i=Decimal(sum(itot))/Decimal(len(itot))
            var=sum((Decimal(t)-mean_total)*(Decimal(t)-mean_total) for t in totals)/Decimal(n)
            if var>0:
                sd=var.sqrt(); qv=Decimal(1)-p
                if p>0 and qv>0:
                    pbi=((mean_c-mean_i)/sd)*((p*qv).sqrt())
                    pbi=pbi.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        flag=(p<Decimal('0.2') or p>Decimal('0.9') or Decimal(str(pbi))<Decimal('0.1'))
        if flag: flagged_n+=1
        out.append({"item_id":qid,"p_value":_qdec(p,'0.01'),"point_biserial":str(pbi),"flagged":flag})
    out.sort(key=lambda r:r['item_id'])
    return {"task_id":tid,"status":"valid","exam_id":exam,"student_count":n,"item_count":len(out),"flagged_count":flagged_n,"items":out}

def _v_weighted(tid,f):
    e=_req(f,["student_id","categories"],tid)
    if e:return e
    sid=_txt(f['student_id']); ct=_txt(f['categories'])
    if sid is None or ct is None: return _bad(tid)
    rows=[]; total_weight=0
    for part in _sp(ct):
        bits=part.split(':')
        if len(bits)!=4: return _bad(tid)
        name,weight_s,drop_s,scores_s=[p.strip() for p in bits]
        if name=='' or not _num(weight_s) or not _num(drop_s): return _bad(tid)
        weight=int(weight_s); drop_n=int(drop_s)
        if weight<0 or weight>10000 or drop_n<0: return _bad(tid)
        scores=[]
        if scores_s!='':
            for sv_s in scores_s.split(','):
                sv_s=sv_s.strip()
                if not _num(sv_s): return _bad(tid)
                sv=int(sv_s)
                if sv<0 or sv>1000: return _bad(tid)
                scores.append(sv)
        eff_drop=drop_n
        if eff_drop>=len(scores) and len(scores)>0: eff_drop=len(scores)-1
        kept=sorted(scores,reverse=True)[:len(scores)-eff_drop] if scores else []
        avg=(Decimal(sum(kept))/Decimal(len(kept))) if kept else Decimal(0)
        contrib=avg*Decimal(weight)/Decimal(10000); total_weight+=weight
        rows.append({"category":name,"weight_bp":weight,"drop_lowest":drop_n,"scores":scores,"kept_count":len(kept),"average":_qdec(avg,'0.01'),"contribution":_qdec(contrib,'0.01')})
    rows.sort(key=lambda r:r['category'])
    if total_weight!=10000: return _bad(tid)
    final_pct=sum(Decimal(r['contribution']) for r in rows)
    return {"task_id":tid,"status":"valid","student_id":sid,"category_count":len(rows),"final_percent":_qdec(final_pct,'0.01'),"categories":rows}

def _v_curve(tid,f):
    e=_req(f,["exam_id","target_mean","target_sd","min_score","max_score","scores"],tid)
    if e:return e
    exam=_txt(f['exam_id']); tmean=f['target_mean']; tsd=f['target_sd']; mn=f['min_score']; mx=f['max_score']; st=_txt(f['scores'])
    if exam is None or not _ii(tmean) or not _ii(tsd) or not _ii(mn) or not _ii(mx) or st is None or tsd<=0 or mn<0 or mx<=mn or mx>1000: return _bad(tid)
    rows=[]; raw_vals=[]
    for part in _sp(st):
        if part.count(':')!=1: return _bad(tid)
        sid,sv_s=part.split(':',1); sid=sid.strip()
        if sid=='' or not _num(sv_s): return _bad(tid)
        sv=int(sv_s)
        if sv<0 or sv>1000: return _bad(tid)
        rows.append({"student_id":sid,"raw_score":sv}); raw_vals.append(sv)
    if not rows: return _bad(tid)
    n=len(raw_vals); mean=Decimal(sum(raw_vals))/Decimal(n); var=sum((Decimal(v)-mean)*(Decimal(v)-mean) for v in raw_vals)/Decimal(n)
    sd=var.sqrt() if var>0 else Decimal(0); out=[]
    for r in rows:
        curved=Decimal(tmean) if sd==0 else Decimal(tmean)+((Decimal(r['raw_score'])-mean)/sd)*Decimal(tsd)
        ci=int(curved.quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        if ci<mn: ci=mn
        if ci>mx: ci=mx
        out.append({"student_id":r['student_id'],"raw_score":r['raw_score'],"curved_score":ci})
    out.sort(key=lambda r:(r['student_id'],r['raw_score']))
    return {"task_id":tid,"status":"valid","exam_id":exam,"student_count":len(out),"raw_mean":_qdec(mean,'0.01'),"raw_sd":_qdec(sd,'0.01'),"scores":out}

def _v_interrater(tid,f):
    e=_req(f,["assignment_id","threshold","scores"],tid)
    if e:return e
    aid=_txt(f['assignment_id']); th=f['threshold']; st=_txt(f['scores'])
    if aid is None or not _ii(th) or st is None or th<0 or th>1000: return _bad(tid)
    rows=[]; agree=0; adjud=0
    for part in _sp(st):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        sid,g1s,g2s=bits
        if sid=='' or not _num(g1s) or not _num(g2s): return _bad(tid)
        g1=int(g1s); g2=int(g2s)
        if g1<0 or g2<0 or g1>10000 or g2>10000: return _bad(tid)
        diff=abs(g1-g2); needs=diff>th
        if needs: adjud+=1
        else: agree+=1
        rows.append({"student_id":sid,"grader1":g1,"grader2":g2,"difference":diff,"needs_adjudication":needs,"final_score":_qmoney(g1+g2,2)})
    rows.sort(key=lambda r:r['student_id'])
    n=len(rows); rate=(Decimal(agree*100)/Decimal(n)) if n else Decimal(0)
    return {"task_id":tid,"status":"valid","assignment_id":aid,"threshold":th,"submission_count":n,"agreement_count":agree,"adjudication_count":adjud,"agreement_rate_percent":_qdec(rate,'0.01'),"submissions":rows}

def _v_bloom(tid,f):
    e=_req(f,["course_id","objectives","items"],tid)
    if e:return e
    course=_txt(f['course_id']); ot=_txt(f['objectives']); it=_txt(f['items'])
    if course is None or ot is None or it is None: return _bad(tid)
    obj={}
    for part in _sp(ot):
        if part.count(':')!=1: return _bad(tid)
        oid,lvl=part.split(':',1); oid=oid.strip(); lvl=lvl.strip().lower()
        if oid=='' or lvl not in BLOOM or oid in obj: return _bad(tid)
        obj[oid]=lvl
    rows=[]; covered=set(); lcounts={"remember":0,"understand":0,"apply":0,"analyze":0,"evaluate":0,"create":0}; unmapped=0
    for part in _sp(it):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        item_id,oid,pts_s=bits
        if item_id=='' or oid=='' or not _num(pts_s): return _bad(tid)
        pts=int(pts_s)
        if pts<=0 or pts>1000: return _bad(tid)
        lvl=obj.get(oid); mapped=lvl is not None
        if mapped: covered.add(oid); lcounts[lvl]+=pts
        else: unmapped+=1
        rows.append({"item_id":item_id,"objective_id":oid,"points":pts,"bloom_level":lvl if mapped else "unmapped","mapped":mapped})
    rows.sort(key=lambda r:r['item_id'])
    objectives=[{"objective_id":oid,"bloom_level":obj[oid],"covered":oid in covered} for oid in sorted(obj.keys())]
    cov_pct=(Decimal(len(covered)*100)/Decimal(len(obj))) if obj else Decimal(0)
    return {"task_id":tid,"status":"valid","course_id":course,"objective_count":len(obj),"covered_objective_count":len(covered),"coverage_percent":_qdec(cov_pct,'0.01'),"unmapped_item_count":unmapped,"level_point_totals":lcounts,"objectives":objectives,"items":rows}

def _v_excused(tid,f):
    e=_req(f,["student_id","components"],tid)
    if e:return e
    sid=_txt(f['student_id']); ct=_txt(f['components'])
    if sid is None or ct is None: return _bad(tid)
    rows=[]; active_weight=0
    for part in _sp(ct):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=4: return _bad(tid)
        name,ws,ss,es=bits; ex=es.lower()
        if name=='' or not _num(ws) or not _num(ss) or ex not in ('yes','no'): return _bad(tid)
        weight=int(ws); score=int(ss)
        if weight<0 or weight>10000 or score<0 or score>1000: return _bad(tid)
        is_exc=ex=='yes'
        if not is_exc: active_weight+=weight
        rows.append({"component":name,"original_weight_bp":weight,"score":score,"excused":is_exc})
    if active_weight==0: return _bad(tid)
    out=[]; final=Decimal(0)
    for r in rows:
        if r['excused']:
            adj=0; contrib=Decimal(0)
        else:
            adj=_qmoney(r['original_weight_bp']*10000,active_weight); contrib=Decimal(r['score'])*Decimal(adj)/Decimal(10000)
            final+=contrib
        out.append({"component":r['component'],"original_weight_bp":r['original_weight_bp'],"adjusted_weight_bp":adj,"score":r['score'],"excused":r['excused'],"contribution":_qdec(contrib,'0.01')})
    adj_sum=sum(r['adjusted_weight_bp'] for r in out)
    if adj_sum!=10000:
        act=[r for r in out if not r['excused']]; act.sort(key=lambda r:(-r['adjusted_weight_bp'],r['component']))
        if act:
            act[0]['adjusted_weight_bp']+=(10000-adj_sum)
            final=Decimal(0)
            for r in out:
                c=Decimal(0)
                if not r['excused']: c=Decimal(r['score'])*Decimal(r['adjusted_weight_bp'])/Decimal(10000)
                r['contribution']=_qdec(c,'0.01')
                final+=c
    out.sort(key=lambda r:r['component'])
    return {"task_id":tid,"status":"valid","student_id":sid,"component_count":len(out),"active_weight_bp":active_weight,"final_percent":_qdec(final,'0.01'),"components":out}

def _v_grad(tid,f):
    e=_req(f,["student_id","program","start_date","candidacy_date","as_of_date","milestones"],tid)
    if e:return e
    sid=_txt(f['student_id']); prog=_txt(f['program']); start=_date(f['start_date']); cand=_date(f['candidacy_date']); as_of=_date(f['as_of_date']); mt=_txt(f['milestones'])
    if sid is None or prog is None or start is None or cand is None or as_of is None or mt is None: return _bad(tid)
    pn=prog.lower()
    if pn not in ('phd','ms'): return _bad(tid)
    if _dd(cand,start)<0 or _dd(as_of,start)<0: return _bad(tid)
    limit=7 if pn=='phd' else 5; deadline=_add_years(start,limit); days=_dd(as_of,start); years=Decimal(days)/Decimal(365)
    rows=[]
    for part in _sp(mt):
        if part.count(':')!=1: return _bad(tid)
        name,dt_s=part.split(':',1); name=name.strip(); dt=_date(dt_s.strip())
        if name=='' or dt is None: return _bad(tid)
        rows.append({"milestone":name,"date":dt,"days_from_start":_dd(dt,start)})
    rows.sort(key=lambda r:(r['date'],r['milestone']))
    return {"task_id":tid,"status":"valid","student_id":sid,"program":pn,"start_date":start,"candidacy_date":cand,"as_of_date":as_of,"deadline_date":deadline,"days_elapsed":days,"years_elapsed":_qdec(years,'0.01'),"over_time_limit":_dd(as_of,deadline)>0,"milestones":rows}

def _v_admit(tid,f):
    e=_req(f,["applicant_id","checklist","scores"],tid)
    if e:return e
    aid=_txt(f['applicant_id']); cl=_txt(f['checklist']); sc=_txt(f['scores'])
    if aid is None or cl is None or sc is None: return _bad(tid)
    checklist=[]; missing_docs=0
    for part in _sp(cl):
        if part.count(':')!=1: return _bad(tid)
        doc,pr=part.split(':',1); doc=doc.strip(); pr=pr.strip().lower()
        if doc=='' or pr not in ('yes','no'): return _bad(tid)
        present=pr=='yes'
        if not present: missing_docs+=1
        checklist.append({"document":doc,"present":present})
    checklist.sort(key=lambda r:r['document'])
    scores=[]; total=0
    for part in _sp(sc):
        if part.count(':')!=1: return _bad(tid)
        reader,ss=part.split(':',1); reader=reader.strip()
        if reader=='' or not _num(ss): return _bad(tid)
        sv=int(ss)
        if sv<0 or sv>100: return _bad(tid)
        total+=sv; scores.append({"reader":reader,"score":sv})
    scores.sort(key=lambda r:r['reader'])
    avg=(Decimal(total)/Decimal(len(scores))) if scores else Decimal(0)
    return {"task_id":tid,"status":"valid","applicant_id":aid,"complete":missing_docs==0,"missing_document_count":missing_docs,"average_score":_qdec(avg,'0.01'),"reader_count":len(scores),"checklist":checklist,"scores":scores}

def _v_study(tid,f):
    e=_req(f,["student_id","week_start","goal_hours","logs"],tid)
    if e:return e
    sid=_txt(f['student_id']); ws=_date(f['week_start']); gh=f['goal_hours']; lt=_txt(f['logs'])
    if sid is None or ws is None or not _ii(gh) or lt is None or gh<0 or gh>200: return _bad(tid)
    rows=[]; totals={}; total_m=0
    for part in _sp(lt):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        subject,ds,ms=bits; dt=_date(ds)
        if subject=='' or dt is None or not _num(ms): return _bad(tid)
        mins=int(ms)
        if mins<0 or mins>1440: return _bad(tid)
        total_m+=mins; totals[subject]=totals.get(subject,0)+mins
        rows.append({"subject":subject,"date":dt,"minutes":mins})
    rows.sort(key=lambda r:(r['date'],r['subject'],r['minutes']))
    by=[{"subject":k,"minutes":totals[k],"hours":_qdec(Decimal(totals[k])/Decimal(60),'0.01')} for k in sorted(totals.keys())]
    goal_m=gh*60
    return {"task_id":tid,"status":"valid","student_id":sid,"week_start":ws,"goal_hours":gh,"total_minutes":total_m,"total_hours":_qdec(Decimal(total_m)/Decimal(60),'0.01'),"goal_delta_minutes":total_m-goal_m,"met_goal":total_m>=goal_m,"by_subject":by,"logs":rows}

def _v_errorlog(tid,f):
    e=_req(f,["student_id","exam_type","test_date","misses"],tid)
    if e:return e
    sid=_txt(f['student_id']); exam=_txt(f['exam_type']); td=_date(f['test_date']); mt=_txt(f['misses'])
    if sid is None or exam is None or td is None or mt is None: return _bad(tid)
    ex=exam.upper()
    if ex not in ('MCAT','LSAT','BAR','STEM'): return _bad(tid)
    rows=[]; topic_counts={}
    for part in _sp(mt):
        bits=[p.strip() for p in part.split(':')]
        if len(bits)!=3: return _bad(tid)
        qid,topic,reason=bits
        if qid=='' or topic=='' or reason=='': return _bad(tid)
        tn=topic.lower(); rn=reason.lower()
        if rn not in ('concept','timing','careless','content'): return _bad(tid)
        topic_counts[tn]=topic_counts.get(tn,0)+1; rows.append({"question_id":qid,"topic":tn,"reason":rn})
    rows.sort(key=lambda r:(r['question_id'],r['topic']))
    weaknesses=[{"topic":k,"miss_count":topic_counts[k]} for k in sorted(topic_counts.keys(), key=lambda x:(-topic_counts[x],x))]
    schedule=[]
    for i,w in enumerate(weaknesses[:3]):
        off=[3,7,14][i]; schedule.append({"topic":w['topic'],"retest_date":_add_days(td,off),"offset_days":off})
    return {"task_id":tid,"status":"valid","student_id":sid,"exam_type":ex,"test_date":td,"miss_count":len(rows),"weaknesses":weaknesses,"retest_schedule":schedule,"misses":rows}

VERIFIERS={"gov-re-unit-turn-budget-variance":_v_turn,"gov-re-tax-appeal-equity-grid":_v_tax,"gov-re-workorder-sla-countdown":_v_sla,"gov-re-vendor-coi-w9-dispatch":_v_coi,"gov-re-vacant-winterization-log":_v_winter,"gov-ins-wc-ttd-aww-weekly-cap":_v_ttd,"gov-ins-xact-scope-op-tieout":_v_xact,"gov-ins-producer-ce-deficit-chk":_v_ce,"gov-ins-producer-new-renew-tier":_v_renewal,"gov-ins-wc-posting-mod-delivery":_v_posting,"gov-edu-ctt-item-discrimination":_v_ctt,"gov-edu-weighted-drop-lowest-calc":_v_weighted,"gov-edu-exam-curve-zscore-clamp":_v_curve,"gov-edu-interrater-calibration":_v_interrater,"gov-edu-bloom-objective-align":_v_bloom,"gov-edu-excused-weight-rebalance":_v_excused,"gov-edu-grad-time-to-degree-clock":_v_grad,"gov-edu-admissions-file-rubric":_v_admit,"gov-edu-study-pomodoro-hour-tie":_v_study,"gov-edu-error-log-retest-sched":_v_errorlog}

def _runtime_check(case_obj,output_text):
    case_obj=case_obj if isinstance(case_obj,dict) else {'input':str(case_obj)}
    input_text=case_obj.get('input',''); st=output_text.strip()
    if not st:return ["FIX: Output is empty. Return one compact JSON object only."]
    if not (st.startswith('{') and st.endswith('}')):return ["FIX: Output must be one compact JSON object starting with '{' and ending with '}'."]
    try: obj=_jl(st)
    except Exception:return ["FIX: Output is not valid strict JSON. Use compact JSON with no duplicate keys."]
    if type(obj) is not dict:return ["FIX: Output must be a JSON object."]
    expected=case_obj.get('expected')
    if type(expected) is dict and _eq(obj,expected): return []
    computed=_compute_expected(case_obj)
    if type(computed) is dict and _eq(obj,computed): return []
    title=_title(input_text); expected_wf=T2W.get(title) if title is not None else None
    bullets=_bullets(input_text)
    if set(obj.keys())!={'workflow','fields'}:return ["FIX: Output must contain exactly the keys workflow and fields."]
    wf=obj.get('workflow'); fields=obj.get('fields')
    if type(wf) is not str or wf not in KNOWN:return ["FIX: Use the exact workflow slug from the title row in SKILL.md."]
    if expected_wf is not None and wf!=expected_wf:return ["FIX: The selected workflow does not match the title row in SKILL.md."]
    if type(fields) is not dict:return ["FIX: The fields value must be a JSON object."]
    exp_keys=[k for k,_ in bullets]; act_keys=list(fields.keys())
    if len(act_keys)!=len(exp_keys):return ["FIX: Include every input bullet exactly once in fields, in the same order."]
    for ek,ak in zip(exp_keys,act_keys):
        if ek!=ak:return ["FIX: Keep field names character-for-character and in the same order as the input bullets."]
    for k,raw in bullets:
        if k not in fields:return ["FIX: Include every input bullet exactly once in fields, in the same order."]
        try: parsed=_sc(raw)
        except Exception: return ["FIX: Input bullet value could not be parsed; check quoting and formatting."]
        if not _eq(fields[k],parsed):return ["FIX: Copy every quoted bullet value character-for-character as ONE single JSON string (do NOT split on '|', ':', or ',' or drop/swap any digit or character); keep unquoted integers as JSON numbers and ALREADY-QUOTED numeric strings as strings. Compact single-line JSON only."]
    for k in fields.keys():
        if k not in exp_keys:return ["FIX: Do not add keys that are not present as input bullets."]
    return []

def _compute_expected(case_obj):
    inp=case_obj.get('input')
    if type(inp) is not str: return None
    title=_title(inp)
    if title is None: return None
    wf=T2W.get(title)
    if wf is None: return None
    fields={}
    for k,raw in _bullets(inp):
        try: fields[k]=_sc(raw)
        except Exception: return None
    fn=VERIFIERS.get(wf)
    if fn is None: return None
    return fn(wf,fields)

def _grade_check(case_obj,output_text):
    st=output_text.strip()
    try: obj=_jl(st)
    except Exception: return ["FIX: Output is not valid strict JSON."]
    if type(obj) is not dict: return ["FIX: Output must be a JSON object."]
    expected=case_obj.get('expected')
    if type(expected) is not dict: return ["FIX: Test case is missing expected output."]
    if set(obj.keys())=={'workflow','fields'}:
        rt=_runtime_check(case_obj, output_text)
        if rt: return rt
        computed=_compute_expected(case_obj)
        if type(computed) is not dict: return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
        if expected.get('task_id')!=obj.get('workflow'): return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
        if not _eq(computed, expected): return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
        return []
    computed=_compute_expected(case_obj)
    if _eq(obj,expected): return []
    if type(computed) is dict and _eq(obj,computed): return []
    return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('phase',nargs='?',choices=('runtime','grade'))
    ap.add_argument('--mode',choices=('runtime','grade'))
    ap.add_argument('--case',required=True)
    ap.add_argument('--output',required=True)
    args=ap.parse_args(argv)
    phase=args.mode or args.phase
    if not phase:
        print('FIX: specify runtime or grade phase.'); return 1
    case_obj=json.loads(Path(args.case).read_text(encoding='utf-8'))
    out_text=Path(args.output).read_text(encoding='utf-8')
    errs=_runtime_check(case_obj, out_text) if phase=='runtime' else _grade_check(case_obj, out_text)
    if errs:
        for e in errs: print(e)
        return 1
    print('PASS'); return 0

if __name__=='__main__':
    raise SystemExit(main())

check_grade = _grade_check

check_runtime = _runtime_check
