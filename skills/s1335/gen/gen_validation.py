import argparse
import hashlib
import json
import sys

CLIENTS = [
    "Harbor Supply Co",
    "Lumen Retail Group",
    "Cedar Point Cinemas",
    "Beacon Hotel Group",
    "Maple Street Studios",
    "Orion Conference Center",
    "Granite Peak Museum",
    "Willow Creek Library",
    "Summit Fitness Club",
    "Pioneer Lecture Hall",
    "Coastal Meeting Rooms",
    "Ironwood Community Center",
    "Fairview Banquet Hall",
    "Newbridge Aquarium",
    "Stonegate Office Park",
    "Riverbend Playhouse",
    "Highland Expo Center",
    "Meadow Park Pavilion",
    "Crestline Auditorium",
    "Bayfront Trade Center",
]

INTERVALS = [30, 45, 60, 90, 120, 180, 270, 365]

TEST_CUES = ["test report", "test"]
MAINT_CUES = ["maintenance report", "maintenance"]
PASS_CUES = ["passed", "pass"]
FAIL_CUES = ["failed", "fail"]

TEMPLATES = [
    "WORK ORDER PACKET\nTechnician: D. Reyes\nAccount: {client}\nOrder no. {wo}\nAttached is the {rt} for the ceiling-mounted projector array; the rack {res} every check. Recurring service interval set to {interval} days.",
    "SERVICE REGISTER\nWO / ACCOUNT / REPORT / OUTCOME / INTERVAL\n{wo} | {client} | {rt} | {res} | {interval} days",
    "PREVENTIVE MAINTENANCE SCHEDULE\nSite: {client}\nReference: {wo}\nEntry type: {rt}\nBench note: {res} on power-up.\nNext visit due in {interval} days.",
    "AV SYSTEM {rt}\nClient: {client}\nJob {wo}\nFunctional check result: {res}\nRe-test scheduled after {interval} days.",
    "INVOICE\nBill to: {client}\nWork order {wo}\n1 x on-site {rt} ... {res}\nService interval on this cycle: {interval} days.",
    "FIELD SERVICE LOG\nCrew: A. Nowak\n{wo} - {client}\n{rt} carried out; equipment {res}.\nFollow-up booked {interval} days out.",
    "From: dispatch desk\nRe: {client} / {wo}\nPlease file the {rt}. Site contact confirms the system {res}.\nKeep the account on its {interval}-day cycle.",
    "SERVICE_EXPORT (see codebook rev3)\nwo_ref,account,doc_type,test_result,svc_interval_days\n{wo},{client},{rt},{res},{interval}",
    "SERVICE BOOK - entry\nClient ........ {client}\nOrder ......... {wo}\nReport ........ {rt}\nStatus ........ {res}\nInterval ...... {interval} days",
    "WORK ORDER CLOSEOUT\n{wo}\nCustomer: {client}\nClosing document: {rt}\nFinal status: {res}\nPreventive interval: {interval} days\nSigned, shop supervisor.",
]


def digest(seed, n, salt=""):
    return hashlib.sha256(("{0}-{1}-{2}".format(seed, n, salt)).encode()).hexdigest()


def pick(seq, hexs):
    return seq[int(hexs, 16) % len(seq)]


def gen_wo(seed, n, used):
    for attempt in range(2000):
        hh = digest(seed, n, "wo" + str(attempt))
        wo = "WO-" + str(int(hh[:4], 16) % 9000 + 1000)
        if wo not in used:
            used.add(wo)
            return wo
    wo = "WO-" + str(9500 + n)
    used.add(wo)
    return wo


def make_row(seed, n, sample_no, offset, used_wo, used_inputs):
    if n == 0:
        rt = "test"
    elif n == 1:
        rt = "maintenance"
    else:
        rt = pick(["test", "maintenance"], digest(seed, n, "rt"))
    if n == 0:
        res = "pass"
    elif n == 1:
        res = "fail"
    else:
        res = pick(["pass", "fail"], digest(seed, n, "res"))
    if rt == "test":
        rt_phrase = pick(TEST_CUES, digest(seed, n, "rtc"))
    else:
        rt_phrase = pick(MAINT_CUES, digest(seed, n, "rtc"))
    if res == "pass":
        res_phrase = pick(PASS_CUES, digest(seed, n, "resc"))
    else:
        res_phrase = pick(FAIL_CUES, digest(seed, n, "resc"))
    wo = gen_wo(seed, n, used_wo)
    client = pick(CLIENTS, digest(seed, n, "cl"))
    interval = pick(INTERVALS, digest(seed, n, "int"))
    tidx = (n + offset) % len(TEMPLATES)
    body = TEMPLATES[tidx].format(wo=wo, client=client, rt=rt_phrase, res=res_phrase, interval=interval)
    norm = " ".join(body.lower().split())
    if norm in used_inputs:
        body = body + "\nBatch ref " + str(n) + "."
        norm = " ".join(body.lower().split())
    used_inputs.add(norm)
    facts = {
        "work_order_id": wo,
        "client": client,
        "report_type": rt,
        "result": res,
        "interval_days": interval,
    }
    return {
        "id": "v-{0}-{1:02d}".format(sample_no, n),
        "sample_no": sample_no,
        "input": body,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 1335
    offset = int(hashlib.sha256(("{0}-offset".format(seed)).encode()).hexdigest(), 16) % len(TEMPLATES)
    used_wo = set()
    used_inputs = set()
    for n in range(n_rows):
        row = make_row(seed, n, sample_no, offset, used_wo, used_inputs)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
