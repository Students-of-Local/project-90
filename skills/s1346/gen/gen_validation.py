import argparse
import hashlib
import json
import sys

def fmt_num(x):
    s = f'{x:.4f}'.rstrip('0').rstrip('.')
    if s in ('-0', ''):
        s = '0'
    return s

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, required=True)
    a = p.parse_args()
    n_rows = a.per_task
    site_ids = ['TX-4471', 'TX-8820', 'TX-1936', 'TX-6602', 'TX-3058', 'TX-9174', 'TX-2285', 'TX-7713', 'TX-5049', 'TX-6391']
    names = ['Ridgeway Relay Yard', 'Cedar Hollow Substation', 'Northgate Depot', 'Harbor Point Annex', 'Millbrook Service Yard', 'East Fork Relay', 'Summit Ridge Site', 'Lakeshore Work Area', 'Pinecrest Compound', 'Westfield Tower Lot']
    software = ['AtlasMap Pro', 'GeoTrace Studio', 'SiteMapper 9', 'Cartograph Field', 'TerraLocate', 'MapWorks GIS', 'VectorView', 'GridPoint Mapper']
    statuses = ['active', 'decommissioned', 'planned']
    cue_map = {
        'active': ['in service', 'active'],
        'decommissioned': ['decommissioned', 'removed'],
        'planned': ['planned', 'proposed']
    }
    templates = [
'''WORK ORDER PACKET
Dispatch {wo}. Crew assigned to {name}. Registry extract for tower {site_id}: position {lat_s}, {lon_s}; status column reads {status_phrase}. The {software} export reports {dist_s} km to the work area at {wlat_s}, {wlon_s}.
''',
'''SITE DISPATCH REGISTER
Row {wo}
Tower ID | Latitude | Longitude | Registry note
{site_id} | {lat_s} | {lon_s} | {status_phrase}
Work site: {name} ({wlat_s}, {wlon_s})
GIS export: {software}, distance {dist_s} km
''',
'''FIELD TICKET {wo}
Crew dispatched to {name}. Tower record {site_id} shows coordinates {lat_s} {lon_s} and is {status_phrase}. The {software} map layer measured {dist_s} km to the work area at {wlat_s} {wlon_s}.
''',
'''SERVICE LOG
Entry {wo}: {name} job. Site {site_id}, position {lat_s}/{lon_s}, registry: {status_phrase}. Mapping tool {software} output: {dist_s} km. Work area coordinates {wlat_s}/{wlon_s}.
''',
'''WORK PACKET {wo}
Location: {name}
GPS: {wlat_s}, {wlon_s}
Tower: {site_id}
GPS: {lat_s}, {lon_s}
Status: {status_phrase}
Map export ({software}): {dist_s} km
''',
'''DISPATCH NOTE {wo}
The {software} layer places {name} at {wlat_s}, {wlon_s}. Nearest registry tower is {site_id} at {lat_s}, {lon_s}; the registry marks it {status_phrase}. Export distance: {dist_s} km.
''',
'''TOWER WORK REGISTER
{wo} | {site_id} | {lat_s} | {lon_s} | {status_phrase}
Job location {name} at {wlat_s}, {wlon_s}; {software} distance {dist_s} km.
''',
'''FIELD MAP EXPORT {wo}
Source: {software}
Distance to job: {dist_s} km
Job: {name} ({wlat_s}, {wlon_s})
Registry tower {site_id} ({lat_s}, {lon_s}) status {status_phrase}.
''',
'''CREW ASSIGNMENT {wo}
Assigned to {name}. The site registry lists {site_id} at latitude {lat_s}, longitude {lon_s}, status {status_phrase}. Mapping software {software} gives {dist_s} km from the tower to the work location at {wlat_s}, {wlon_s}.
''',
'''WORK ORDER SLIP {wo}
Job site {name}, coordinates {wlat_s} {wlon_s}. Tower {site_id} is recorded at {lat_s} {lon_s} and is {status_phrase}. {software} export distance {dist_s} km.
'''
    ]
    for n in range(n_rows):
        d = hashlib.sha256(f'{a.seed}-{n}'.encode()).digest()
        site_id = site_ids[int.from_bytes(d[0:2], 'big') % len(site_ids)]
        name = names[int.from_bytes(d[2:4], 'big') % len(names)]
        software_name = software[int.from_bytes(d[4:6], 'big') % len(software)]
        status = statuses[n % len(statuses)]
        status_phrase = cue_map[status][d[6] % len(cue_map[status])]
        lat = round(-50 + (int.from_bytes(d[7:11], 'big') / 2**32) * 100, 4)
        lon = round(-170 + (int.from_bytes(d[11:15], 'big') / 2**32) * 340, 4)
        wlat = round(lat + (d[15] / 255 - 0.5) * 0.2, 4)
        wlon = round(lon + (d[16] / 255 - 0.5) * 0.2, 4)
        dist = round(0.4 + (int.from_bytes(d[17:19], 'big') / 65535) * 70, 1)
        if abs(lat) < 0.00005:
            lat = 0.0
        if abs(lon) < 0.00005:
            lon = 0.0
        if abs(wlat) < 0.00005:
            wlat = 0.0
        if abs(wlon) < 0.00005:
            wlon = 0.0
        vals = {
            'wo': f'WO-{n + 101}',
            'site_id': site_id,
            'lat_s': fmt_num(lat),
            'lon_s': fmt_num(lon),
            'status_phrase': status_phrase,
            'name': name,
            'wlat_s': fmt_num(wlat),
            'wlon_s': fmt_num(wlon),
            'software': software_name,
            'dist_s': fmt_num(dist)
        }
        text = templates[n % len(templates)].format(**vals)
        row = {
            'id': f'v-1346-{n:02d}',
            'sample_no': 1346,
            'input': text,
            'facts': {
                'site': {
                    'site_id': site_id,
                    'latitude': lat,
                    'longitude': lon,
                    'status': status
                },
                'work_location': {
                    'name': name,
                    'latitude': wlat,
                    'longitude': wlon
                },
                'mapping': {
                    'software': software_name,
                    'distance_km': dist
                }
            }
        }
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + chr(10))

if __name__ == '__main__':
    main()
