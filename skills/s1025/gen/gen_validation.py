import argparse
import hashlib
import json

def digest(seed, n, salt=''):
    return hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).digest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    n_rows = args.per_task
    sample_no = 1025
    first_names = ['Maya', 'Liam', 'Ava', 'Noah', 'Sofia', 'Ethan', 'Zara', 'Owen', 'Nina', 'Caleb', 'Priya', 'Jonah', 'Elena', 'Marcus', 'Iris', 'Theo']
    last_names = ['Chen', 'Patel', 'Brooks', 'Nguyen', 'Rivera', 'Khan', 'Foster', 'Mendez', 'Okafor', 'Singh', 'Lopez', 'Reed', 'Haddad', 'Kim', 'Diaz', 'Walsh']
    programs = ['Harbor Skills Bridge', 'Northside Family Literacy', 'Cedar Grove Job Readiness', 'Riverbend Youth Mentoring', 'Maple Street Digital Access', 'Sunrise Senior Wellness', 'Eastgate Housing Stability', 'Pinecrest Career Launch', 'Lakeshore Community Arts', 'Westfield Adult Education', 'Brookhaven Health Navigator', 'Fairview Small Business Lab']
    places = ['Room 114', 'Desk 3', 'Window B', 'Suite 210', 'Table 6', 'Counter 2', 'Office 12', 'Lobby kiosk', 'Annex 4', 'Station 7']
    staff = ['A. Morgan', 'J. Lee', 'R. Patel', 'T. Nguyen', 'S. Brooks', 'M. Diaz']
    nl = chr(10)
    for i in range(n_rows):
        d = digest(args.seed, i)
        first = first_names[(d[0] + i * 3) % len(first_names)]
        last = last_names[(d[1] + i * 5) % len(last_names)]
        applicant = f'{first} {last}'
        program = programs[(d[2] + i * 7) % len(programs)]
        seats = 1 + (d[3] % 30)
        eligible_value = 'no' if i % 5 == 4 else 'yes'
        contact_value = ['email', 'phone', 'mail'][i % 3]
        if eligible_value == 'yes':
            eligible_cue = ['meets eligibility', 'qualifies'][d[4] % 2]
        else:
            eligible_cue = ['does not meet', 'fails eligibility'][d[4] % 2]
        if contact_value == 'email':
            contact_cue = ['email', 'e-mail'][d[5] % 2]
        elif contact_value == 'phone':
            contact_cue = ['phone', 'call'][d[5] % 2]
        else:
            contact_cue = ['postal', 'letter'][d[5] % 2]
        place = places[d[6] % len(places)]
        staff_name = staff[d[7] % len(staff)]
        template = i % 10
        if template == 0:
            text = f'COMMUNITY PROGRAM ENROLLMENT REQUEST{nl}Program applied to: {program}{nl}Applicant name: {applicant}{nl}Open seats at request: {seats}{nl}Eligibility review: {eligible_cue}{nl}Preferred acceptance notice: {contact_cue}{nl}Front desk use only: received at {place}.'
        elif template == 1:
            text = f'Front Desk Intake Log{nl}Time 09:{10 + i}:00 | Window {place}{nl}Name on request: {applicant}{nl}Program: {program}{nl}Seats open: {seats}{nl}Screening result: {eligible_cue}{nl}Notice by: {contact_cue}{nl}Staff initials: {staff_name}.'
        elif template == 2:
            text = f'PROGRAM SERVICES DESK MEMO{nl}To: Enrollment Team{nl}Re: {applicant}{nl}Program requested: {program}{nl}Capacity check: {seats} seats remaining{nl}Eligibility: {eligible_cue}{nl}Acceptance notice channel: {contact_cue}{nl}Please process at {place}.'
        elif template == 3:
            text = f'Application summary (online portal export){nl}record_id: APP-{1000 + i}{nl}applicant_name = {applicant}{nl}program_name = {program}{nl}seats_remaining = {seats}{nl}eligibility_status = {eligible_cue}{nl}contact_preference = {contact_cue}{nl}Submitted from {place}.'
        elif template == 4:
            text = f'Enrollment packet cover sheet{nl}Applicant: {applicant}{nl}Program: {program}{nl}Open seats: {seats}{nl}Eligibility determination: {eligible_cue}{nl}Send acceptance notice via: {contact_cue}{nl}Packet prepared at {place}.'
        elif template == 5:
            text = f'Message slip{nl}Applicant: {applicant}{nl}Regarding: {program}{nl}Seats available: {seats}{nl}Eligibility note: {eligible_cue}{nl}Contact preference: {contact_cue}{nl}Taken by {staff_name} at {place}.'
        elif template == 6:
            text = f'Intake request{nl}Applicant name: {applicant}{nl}Program requested: {program}{nl}Number of open seats: {seats}{nl}Eligibility finding: {eligible_cue}{nl}Preferred notice: {contact_cue}{nl}Desk location: {place}.'
        elif template == 7:
            text = f'Program roster - new requests{nl}Row {i + 1}: {applicant} | {program} | seats {seats} | {eligible_cue} | notice {contact_cue} | desk {place}'
        elif template == 8:
            text = f'Case note{nl}Individual: {applicant}{nl}Applied program: {program}{nl}Seat count at intake: {seats}{nl}Eligibility: {eligible_cue}{nl}Acceptance notification preference: {contact_cue}{nl}Location: {place}{nl}Worker: {staff_name}.'
        else:
            text = f'WAITLIST AND CAPACITY WORKSHEET{nl}Program column: {program}{nl}Applicant row: {applicant}{nl}Open-seat cell: {seats}{nl}Eligibility column entry: {eligible_cue}{nl}Contact column entry: {contact_cue}{nl}Sheet location: {place}.'
        facts = {'applicant': applicant, 'program': program, 'seats_remaining': seats, 'eligible': eligible_value, 'contact_method': contact_value}
        row = {'id': f'v-1025-{i:02d}', 'sample_no': sample_no, 'input': text, 'facts': facts}
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
