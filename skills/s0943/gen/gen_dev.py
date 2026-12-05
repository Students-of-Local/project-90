import argparse
import hashlib
import json
import sys

FACILITY_CONFIGS = [
    ("golf_course", ["Pine Valley Golf Course", "Rolling Green Golf Course", "Oak Ridge Golf Course"], "golf course"),
    ("tennis_court", ["Metro Center Tennis Court", "Westside Park Tennis Court", "Bayside Tennis Court"], "tennis court"),
    ("bowling_alley", ["Harbor Lanes Bowling Alley", "Sunset Bowl Bowling Alley", "Grand Pin Bowling Alley"], "bowling alley"),
    ("softball_diamond", ["Cedar Hollow Softball Diamond", "Riverside Field Softball Diamond", "North End Softball Diamond"], "softball diamond")
]

HOLDERS = [
    "Senior League", "Youth Night", "Rec League Game", "Morning Club", "Varsity Practice",
    "Community Tourney", "Staff Association", "Weekend Scramble", "Civic Association"
]

GROUPS = [
    "Maple Street Church", "Dunn Family", "Oak Co Staff", "Lee Scouts", "Ridge Club",
    "Pat Team", "Fire Dept Team", "Mills Family", "City Hospital Crew", "Apex Social Club",
    "Riverview Alumni", "Starlight Youth", "Falcon Athletics"
]

def get_hash_int(seed, sample_no, idx, salt, mod):
    h = hashlib.sha256(f"{seed}-{sample_no}-{idx}-{salt}".encode()).hexdigest()
    return int(h, 16) % mod

def generate_case(seed, sample_no, idx):
    case_id = f"d-s{seed}-t{sample_no}-{idx:02d}"
    
    # Facility selection
    fac_idx = (idx + seed * 2) % 4
    ftype, fnames, fcue = FACILITY_CONFIGS[fac_idx]
    fname = fnames[(idx // 4 + seed) % len(fnames)]
    
    # Dates
    month = 5 + (idx % 5)
    day = 10 + ((idx * 3 + seed) % 18)
    schedule_date = f"2026-{month:02d}-{day:02d}"
    
    # Hours and limits
    open_hour = 8 + (idx % 3)  # 8, 9, 10
    close_hour = 20 + (idx % 3) # 20, 21, 22
    max_hours = 2 + (idx % 3)  # 2, 3, 4
    
    # Existing bookings
    num_existing = 1 + ((idx + seed) % 3) # 1, 2, or 3
    existing_bookings = []
    cur_t = open_hour + 1
    for eb_i in range(num_existing):
        if cur_t + 2 >= close_hour:
            break
        holder = HOLDERS[(idx * 2 + eb_i + seed) % len(HOLDERS)]
        dur = 2 if (eb_i + idx) % 2 == 0 else 1
        existing_bookings.append({
            "holder": holder,
            "start_hour": cur_t,
            "end_hour": cur_t + dur
        })
        cur_t += dur + 2
        
    # Requests
    num_reqs = 3 + ((idx + seed * 3) % 4) # 3, 4, 5, 6
    requests = []
    # generate a mix: inside hours, conflict, over limit, outside hours
    for req_i in range(num_reqs):
        req_id = f"REQ-{100 + idx * 10 + req_i}"
        grp = GROUPS[(idx * 3 + req_i + seed * 2) % len(GROUPS)]
        
        # vary requested parameters
        variant = (req_i + idx + seed) % 4
        if variant == 0:
            # try within bounds
            r_start = open_hour + req_i
            r_dur = max(1, min(max_hours, 2))
        elif variant == 1:
            # over limit
            r_start = open_hour + 1
            r_dur = max_hours + 1
        elif variant == 2:
            # outside hours (either starts before open or ends after close)
            if req_i % 2 == 0:
                r_start = open_hour - 1
                r_dur = 2
            else:
                r_start = close_hour - 1
                r_dur = 2
        else:
            # likely conflict or regular
            r_start = existing_bookings[0]["start_hour"] if existing_bookings else open_hour + 2
            r_dur = 2
            
        requests.append({
            "request_id": req_id,
            "group_name": grp,
            "start_hour": r_start,
            "hours": r_dur
        })
        
    facts = {
        "schedule_date": schedule_date,
        "facility_name": fname,
        "facility_type": ftype,
        "open_hour": open_hour,
        "close_hour": close_hour,
        "max_hours": max_hours,
        "existing_bookings": existing_bookings,
        "requests": requests
    }
    
    # Layout variations: 0 = table/register, 1 = running prose, 2 = packet / memo
    layout = (idx + seed) % 3
    
    # Surface variations: name first vs mid, thousands commas vs plain (not applicable to small hours, but date/req counts)
    # labels: 'operating hours' vs 'open/close', 'booking limit' vs 'max duration'
    lim_syn = ["booking limit", "maximum duration", "session cap"][idx % 3]
    
    if layout == 0:
        # Register / Table format
        # String fact at first words
        doc = []
        doc.append(f"{fname} DAILY RESERVATION REGISTER")
        doc.append(f"Classification: {fcue}")
        doc.append(f"Schedule Date: {schedule_date}")
        doc.append(f"Operating Schedule: Facility opens at {open_hour}:00 and closes at {close_hour}:00.")
        doc.append(f"Policy: {lim_syn} is {max_hours} hours per single reservation.")
        doc.append("")
        doc.append("CURRENT ACTIVE BOOKINGS:")
        doc.append("Holder | Start Time | End Time")
        doc.append("--------------------------------")
        for eb in existing_bookings:
            doc.append(f"{eb['holder']} | {eb['start_hour']}:00 | {eb['end_hour']}:00")
        doc.append("")
        doc.append("INCOMING RESERVATION REQUESTS (IN ORDER RECEIVED):")
        doc.append("Request ID | Requesting Group | Start Hour | Requested Duration")
        doc.append("----------------------------------------------------------------")
        for r in requests:
            doc.append(f"{r['request_id']} | {r['group_name']} | {r['start_hour']}:00 | {r['hours']} hours")
        input_text = "\n".join(doc)
        
    elif layout == 1:
        # Running prose
        # Facility name mid-sentence
        eb_prose = []
        for eb in existing_bookings:
            eb_prose.append(f"{eb['holder']} is scheduled from {eb['start_hour']}:00 to {eb['end_hour']}:00")
        eb_str = "; ".join(eb_prose)
        
        req_prose = []
        for r in requests:
            req_prose.append(f"request {r['request_id']} by {r['group_name']} for {r['hours']} hours starting at {r['start_hour']}:00")
        req_str = "; ".join(req_prose)
        
        input_text = (
            f"Official booking log for date {schedule_date}. We are reviewing the operations of {fname}, "
            f"a community {fcue}. For this day, open hour is {open_hour}:00 and close hour is {close_hour}:00. "
            f"Management has enacted a strict {lim_syn} of {max_hours} hours. "
            f"Existing commitments already logged on the schedule include: {eb_str}. "
            f"The administration has received new booking petitions in the following sequence: {req_str}. "
            f"Evaluate each request in order."
        )
        
    else:
        # Packet of short documents / memos
        doc = []
        doc.append("=== FACILITY OPERATING SHEET ===")
        doc.append(f"Asset: {fname} ({fcue})")
        doc.append(f"Target Date: {schedule_date}")
        doc.append(f"Standard Hours: Opens at {open_hour} (24h) and closes at {close_hour} (24h).")
        doc.append(f"Rules: {lim_syn} set to {max_hours} hours.")
        doc.append("")
        doc.append("=== RECORD OF PRE-EXISTING SLOTS ===")
        for i, eb in enumerate(existing_bookings, 1):
            doc.append(f"Slot #{i}: Assigned to {eb['holder']}, start hour {eb['start_hour']}, end hour {eb['end_hour']}.")
        doc.append("")
        doc.append("=== QUEUE OF NEW PETITIONS ===")
        for r in requests:
            doc.append(f"Petition {r['request_id']}: Submitted by {r['group_name']}, requested start hour {r['start_hour']}, length {r['hours']} hours.")
        input_text = "\n".join(doc)
        
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()
    
    sample_no = 943
    for idx in range(args.per_task):
        case = generate_case(args.seed, sample_no, idx)
        print(json.dumps(case))

if __name__ == "__main__":
    main()
