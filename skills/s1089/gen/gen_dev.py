import argparse
import hashlib
import json
import string
import sys
import datetime

FIRST = ["Dana", "Marisol", "Tobias", "Wen", "Priya", "Leandro", "Ingrid", "Kofi", "Hana", "Rafael",
         "Noor", "Beatrix", "Anselm", "Yusra", "Corwin", "Selma", "Dmitri", "Odalys", "Emeka", "Lucinda"]
LAST = ["Reyes", "Vance", "Okafor", "Lindqvist", "Marchetti", "Banerjee", "Hollis", "Takeda", "Brandt",
        "Quintero", "Abara", "Whitlock", "Nowak", "Farouk", "Delacroix", "Mbeki", "Petrov", "Sullivan",
        "Ferreira", "Haddad"]
CATS = ["billing", "delivery", "product_defect", "account_access", "other"]
CUES = {
    "billing": ["invoice", "charge", "refund"],
    "delivery": ["shipment", "late", "tracking"],
    "product_defect": ["broken", "defective", "faulty"],
    "account_access": ["login", "password", "locked"],
    "other": ["general"],
}
PHR = {
    "invoice": ("The invoice I received lists an amount I never agreed to.",
                "the invoice lists an amount the customer never agreed to"),
    "charge": ("There is a charge on my statement that I do not recognize.",
               "an unrecognized charge appears on the statement"),
    "refund": ("I was promised a refund and it has not arrived.",
               "a promised refund has not arrived"),
    "shipment": ("My shipment has not come and nobody can tell me where it is.",
                 "the shipment has not arrived and its location is unknown"),
    "late": ("My order arrived late and missed the event it was bought for.",
             "the order arrived late and missed the event it was bought for"),
    "tracking": ("The tracking page has not updated for days.",
                 "the tracking page has shown no movement for days"),
    "broken": ("The unit arrived broken in the box.", "the unit arrived broken in the box"),
    "defective": ("The device you sent me is defective.", "the device that was sent is defective"),
    "faulty": ("The power adapter is faulty and will not hold power.",
               "the power adapter is faulty and will not hold power"),
    "login": ("I cannot complete the login to my account.", "the customer cannot complete the login"),
    "password": ("The password reset email never arrives.",
                 "the password reset email never arrives"),
    "locked": ("My account is locked after too many attempts.",
               "the account is locked after too many attempts"),
    "general": ("I have a general complaint: the plan summary you mailed me has wrong information.",
                "a general complaint that the mailed plan summary has wrong information"),
}
ACTIONS = {
    "billing": ["Corrected the amount on the statement", "Posted a credit to the account",
                "Reissued the corrected bill copy", "Removed the duplicate fee",
                "Updated the payment plan record", "Sent written confirmation of the adjustment"],
    "delivery": ["Opened a carrier trace", "Rebooked the parcel for redelivery",
                 "Corrected the address on the order", "Upgraded the courier service",
                 "Sent the dispatch confirmation", "Asked the warehouse to hold the parcel"],
    "product_defect": ["Issued a return authorization", "Shipped a replacement unit",
                       "Logged the fault with engineering", "Arranged courier pickup of the returned unit",
                       "Applied the warranty extension", "Updated the product record with the batch number"],
    "account_access": ["Reset the credentials", "Verified identity by phone", "Cleared the security hold",
                       "Re-enabled two-step verification", "Updated the recovery email",
                       "Sent confirmation to the registered address"],
    "other": ["Updated the contact preferences", "Mailed the requested document",
              "Corrected the name spelling on file", "Answered the plan terms question in writing",
              "Added a note to the customer profile", "Scheduled a call with the account manager"],
}
DONE_W = ["completed", "done", "applied"]
PEND_W = ["pending", "not started", "awaiting approval"]
OWNERS = ["Tier 2", "Back office", "Field team", "Supervisor"]
CHANNELS = ["phone", "email", "chat", "web form"]
QUEUES = ["Tier 1 queue", "Escalations", "Customer care"]
LAB_ID = ["Case ID", "Case no.", "Ticket", "Reference"]
LAB_CUST = ["Customer", "Customer name", "Account holder", "Client"]
LAB_OPEN = ["Opened", "Open date", "Date opened", "Created"]
LAB_REQ = ["Corrective actions required", "Required changes", "Req'd actions", "Changes needed"]
LAB_APP = ["Completed", "Changes applied", "Actions done", "Fixes applied"]
LAB_DAYS = ["Days to resolution", "Resolved in (days)", "Open-to-close days", "Time to resolve, days"]


def H(seed, n, kk):
    return int(hashlib.sha256(f"{seed}-{n}-{kk}".encode()).hexdigest()[:12], 16)


def dd(n):
    return f"{n} day" if n == 1 else f"{n} days"


def toks(s):
    t = s.lower()
    for ch in string.punctuation:
        t = t.replace(ch, " ")
    return set(t.split())


def valid(text, f):
    T = toks(text)
    for key in ("customer_name", "case_id", "opened_date"):
        if f[key] not in text:
            return False
    for key in ("changes_required", "changes_applied", "resolved_on_time_days", "follow_up_offset_days"):
        if str(f[key]) not in T:
            return False
    cat = f["problem_category"]
    if not any(c in T for c in CUES[cat]):
        return False
    for oc in CATS:
        if oc == cat:
            continue
        for c in CUES[oc]:
            if c in T:
                return False
    return True


def layout_a(c):
    k = c["k"]
    nm = c["name"]
    f_id = f"{c['lab_id']}: {c['cid']}"
    f_open = f"{c['lab_open']}: {c['opened']}"
    f_cust = f"{c['lab_cust']}: {nm}"
    extra = [f"Channel: {c['chan']}", f"Agent {c['agent']}"]
    if c["name_first"]:
        out = [f"{nm} - support case review"]
        parts = [f_id, f_open] + extra
    else:
        out = [f"Support case review - {c['queue']}"]
        parts = [f_cust, f_id, f_open] + extra
    r = k(60) % len(parts)
    parts = parts[r:] + parts[:r]
    out.append(" | ".join(parts))
    out.append(f"Complaint on file: {c['third']}. Order {c['order']}, value ${c['amount']}.")
    out.append("Seq | Action | Owner | Status")
    for j, (act, st) in enumerate(c["items"]):
        out.append(f"{j + 1} | {act} | {OWNERS[(j + k(61)) % 4]} | {st}")
    foot = f"{c['lab_req']}: {c['req']} | {c['lab_app']}: {c['app']} | {c['lab_days']}: {c['days']}"
    out.append(foot)
    tail = f"Follow-up check scheduled {dd(c['off'])} after resolution."
    if k(62) % 2 == 0:
        tail += f" Closed on {c['closed']}."
    out.append(tail)
    return "\n".join(out)


def layout_b(c):
    k = c["k"]
    nm = c["name"]
    if c["name_first"]:
        intro = f"{nm} contacted support on {c['opened']} and the case was logged as {c['cid']}."
    elif k(63) % 2 == 0:
        intro = f"Case {c['cid']} was opened on {c['opened']} for customer {nm}."
    else:
        intro = f"On {c['opened']}, support opened {c['cid']} after hearing from {nm}."
    s = [intro]
    s.append(f"According to the intake note, {c['third']} (order {c['order']}, value ${c['amount']}, handled on {c['chan']} by agent {c['agent']}).")
    if k(64) % 2 == 0:
        s.append(f"The problem required {c['req']} corrective actions.")
    else:
        s.append(f"Resolving it needed {c['req']} changes in total.")
    lst = "; ".join(f"{a.lower()} ({st})" for a, st in c["items"])
    s.append(f"The change log shows {c['app']} of the {c['req']} recorded as completed: {lst}.")
    if k(65) % 2 == 0:
        s.append(f"The agent closed the case {dd(c['days'])} after it was opened.")
    else:
        s.append(f"Time from opening to resolution was {dd(c['days'])}.")
    s.append(f"A follow-up check is set for {dd(c['off'])} after resolution.")
    return " ".join(s)


def layout_c(c):
    k = c["k"]
    nm = c["name"]
    docs = []
    if c["name_first"]:
        d1 = f"{nm} - message received {c['opened']}\nHello, {c['first']} Please fix this soon."
    else:
        d1 = f"== Customer message ==\nHello, {c['first']} Please fix this soon.\nRegards, {nm}"
    docs.append(d1)
    docs.append(f"== CRM record ==\n{c['lab_id']} {c['cid']}; opened {c['opened']}; order {c['order']}; value ${c['amount']}; agent {c['agent']}\n{c['lab_req']}: {c['req']}")
    log = ["== Change log =="] + [f"- {a}: {st}" for a, st in c["items"]]
    log.append(f"{c['lab_app']}: {c['app']}")
    docs.append("\n".join(log))
    docs.append(f"== Closure note ==\nResolution logged after {dd(c['days'])}. Follow-up check {dd(c['off'])} after resolution.")
    if k(66) % 2 == 0 and not c["name_first"]:
        docs[2], docs[3] = docs[3], docs[2]
    return "\n\n".join(docs)


def build(seed, n, salt):
    i = seed * 10 + n
    k = lambda x: H(seed, n, x + salt * 1000)
    cat = CATS[i % 5]
    cue = CUES[cat][k(1) % len(CUES[cat])]
    scen = ["full", "partial", "none", "partial", "full"][(i + i // 5) % 5]
    if scen == "partial":
        req = 2 + k(2) % 5
        app = 1 + k(3) % (req - 1)
    elif scen == "full":
        req = 1 + k(2) % 6
        app = req
    else:
        req = 1 + k(2) % 5
        app = 0
    days = 0 if k(4) % 17 == 0 else 1 + k(4) % 30
    off = [7, 10, 14, 21, 30, 45, 60, 90][k(5) % 8]
    opened_d = datetime.date(2025, 1, 6) + datetime.timedelta(days=k(6) % 540)
    closed_d = opened_d + datetime.timedelta(days=days)
    name = FIRST[k(7) % 20] + " " + LAST[k(8) % 20]
    if k(9) % 6 == 0:
        name = FIRST[k(7) % 20] + " " + LAST[k(8) % 20] + "-" + LAST[(k(8) + 7) % 20]
    prefix = ["CS-", "CASE-", "SR-", "TKT-"][k(10) % 4]
    if k(11) % 2 == 0:
        cid = prefix + str(10000 + k(12) % 89999)
    else:
        cid = prefix + str(100000 + k(12) % 899999)
    order = 4000000 + k(13) % 5000000
    dollars = 20 + k(14) % 2400
    cents = k(15) % 100
    if dollars >= 1000 and k(16) % 2 == 0:
        amount = f"{dollars // 1000},{dollars % 1000:03d}.{cents:02d}"
    else:
        amount = f"{dollars}.{cents:02d}"
    agent = "A" + str(1000 + k(17) % 9000)
    start = k(18) % 6
    acts = [ACTIONS[cat][(start + j) % 6] for j in range(req)]
    order_idx = sorted(range(req), key=lambda j: k(30 + j))
    done = set(order_idx[:app])
    items = []
    for j in range(req):
        if j in done:
            items.append((acts[j], DONE_W[k(40 + j) % 3]))
        else:
            items.append((acts[j], PEND_W[k(50 + j) % 3]))
    first, third = PHR[cue]
    c = {
        "k": k, "name": name, "cid": cid, "opened": opened_d.isoformat(), "closed": closed_d.isoformat(),
        "req": req, "app": app, "days": days, "off": off, "order": order, "amount": amount,
        "agent": agent, "items": items, "first": first, "third": third,
        "chan": CHANNELS[k(19) % 4], "queue": QUEUES[k(20) % 3],
        "lab_id": LAB_ID[k(21) % 4], "lab_cust": LAB_CUST[k(22) % 4], "lab_open": LAB_OPEN[k(23) % 4],
        "lab_req": LAB_REQ[k(24) % 4], "lab_app": LAB_APP[k(25) % 4], "lab_days": LAB_DAYS[k(26) % 4],
        "name_first": (i // 3) % 3 == 0,
    }
    lay = i % 3
    text = [layout_a, layout_b, layout_c][lay](c)
    facts = {
        "case_id": cid,
        "customer_name": name,
        "problem_category": cat,
        "changes_required": req,
        "changes_applied": app,
        "resolved_on_time_days": days,
        "follow_up_offset_days": off,
        "opened_date": opened_d.isoformat(),
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text = facts = None
        for salt in range(40):
            text, facts = build(a.seed, n, salt)
            key = " ".join(text.lower().split())
            if valid(text, facts) and key not in seen:
                break
        seen.add(" ".join(text.lower().split()))
        row = {"id": f"d-s{a.seed}-t1089-{n:02d}", "sample_no": 1089, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
