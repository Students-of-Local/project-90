import argparse
import hashlib
import json

SAMPLE_NO = 512

DATABASES = [
    'Coastal Habitat Atlas',
    'National Hydrography Dataset',
    'Regional Land Cover Grid',
    'Watershed Boundary Dataset',
    'Soil Survey Geographic Database',
    'Global Surface Water Explorer',
    'National Elevation Dataset',
    'Protected Areas Database',
    'Riparian Corridor Inventory',
    'Urban Tree Canopy Layer'
]

PROJECTS = [
    'Cedar Basin',
    'North Fork',
    'Harbor Reach',
    'Mica Ridge',
    'Lowland Fen',
    'Stone Creek',
    'Pine Hollow',
    'Delta Marsh',
    'Granite Pass',
    'Willow Flats'
]

AREAS = [12480, 8600, 23750, 4150, 31200, 9900, 17640, 5600, 28100, 7350]
COVS = [9860, 12000, 18400, 3900, 25000, 8700, 15300, 5200, 22000, 6900]
RES = [30.0, 10.0, 5.0, 1.0, 60.0, 0.5, 15.0, 2.0, 90.0, 120.0]

ACCESS = ['direct_download', 'api_request', 'license_application', 'not_available']
ACCESS_PHRASES = {
    'direct_download': 'direct download',
    'api_request': 'api request',
    'license_application': 'license application',
    'not_available': 'not available'
}

TEMPLATES = [
'''GIS data acquisition memo
Project: {project}
Study region: {area} km2.
Catalog candidate: {db}; coverage {cov} km2; native resolution {res} m.
Access route: {access}.''',
'''Data request ticket {ticket}
Requester needs existing geographic coverage for {project}. The candidate layer is {db}. Its footprint is {cov} km2 at {res} m resolution. The study area is {area} km2. Obtain via {access}.''',
'''Procurement note - {project}
We are sourcing an existing dataset named {db}. The region of interest measures {area} km2. The vendor lists coverage of {cov} km2 and a native grid of {res} m. Handling: {access}.''',
'''Catalog extract for {project}
Record: {db}
Spatial extent: {cov} km2
Grid spacing: {res} m
Study boundary area: {area} km2
Delivery channel: {access}''',
'''Field scoping sheet
Study area {area} km2. Need a database covering the basin; shortlisted {db} has {cov} km2 coverage and {res} m native resolution. Acquisition route noted as {access}.''',
'''Acquisition log entry {ticket}
Task: obtain existing geographic information for {project}.\nSelected source: {db}.\nCoverage: {cov} km2; resolution: {res} m.\nArea to be studied: {area} km2.\nMethod: {access}.''',
'''Memo to GIS desk
For {project}, the study region is {area} km2. We will use {db}, which covers {cov} km2 at {res} m. Please arrange {access}.''',
'''Dataset screening worksheet
Candidate {db}
Native resolution {res} m
Coverage {cov} km2
Project study area {area} km2
Access status: {access}''',
'''Work order {ticket}
Location: {project}
Area of interest: {area} km2
Existing database to pull: {db}
Its coverage is {cov} km2; native resolution is {res} m.
Pull method: {access}.''',
'''Research data plan - {project}
We need an existing geographic database for a {area} km2 study region. The chosen product is {db}. It provides {cov} km2 of coverage at {res} m resolution. The plan calls for {access}.'''
]

def digest(seed, i, salt):
    return hashlib.sha256(f'{seed}-{i}-{salt}'.encode()).digest()

def fmt_int(n):
    return f'{n:,}'

def fmt_res(x):
    if float(x).is_integer():
        return str(int(x))
    return str(x)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, required=True)
    args = p.parse_args()
    n = args.per_task
    for i in range(n):
        d = digest(args.seed, i, 'row')
        access = ACCESS[(i + d[0]) % len(ACCESS)]
        db = DATABASES[(i * 3 + d[1]) % len(DATABASES)]
        project = PROJECTS[(i + d[2]) % len(PROJECTS)]
        area = AREAS[(i * 2 + d[3]) % len(AREAS)]
        cov = COVS[(i + d[4]) % len(COVS)]
        res = RES[(i * 5 + d[5]) % len(RES)]
        ticket = 'REQ-' + str(1000 + d[6] % 9000)
        access_phrase = ACCESS_PHRASES[access]
        text = TEMPLATES[i % len(TEMPLATES)].format(
            project=project,
            area=fmt_int(area),
            cov=fmt_int(cov),
            res=fmt_res(res),
            db=db,
            access=access_phrase,
            ticket=ticket
        )
        row = {
            'id': f'v-{d.hex()[:8]}-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'study_area_km2': area,
                'selected_database': db,
                'coverage_km2': cov,
                'resolution_m': res,
                'access_method': access
            }
        }
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
