"""Answer key for family s0511: map revision job sheet."""
from __future__ import annotations

BANDS = 'CDEFGHJKLMNPQRSTUVWX'


def _rhu(num, den):
    # integer division rounded to nearest, halves up
    return (2 * num + den) // (2 * den)


def answer(facts):
    old = int(facts['original_scale_denominator'])
    new = int(facts['new_scale_denominator'])
    route = int(facts['route_length_mm'])
    ci = int(facts['contour_interval_m'])
    if new < old:
        change = 'enlarge'
    elif new > old:
        change = 'reduce'
    else:
        change = 'same'
    elevs = [int(s['elevation_m']) for s in facts['stations']]
    bottom = (min(elevs) // ci) * ci
    top = (max(elevs) // ci + 1) * ci
    out_st = []
    prev = None
    for s in facts['stations']:
        lon = int(s['lon_deg']) * 60 + int(s['lon_min'])
        if s['lon_hemisphere'] == 'west':
            lon = -lon
        zone = (lon + 10800) // 360 + 1
        lat = int(s['lat_deg']) * 60 + int(s['lat_min'])
        if s['lat_hemisphere'] == 'south':
            lat = -lat
        idx = (lat + 4800) // 480
        idx = max(0, min(19, idx))
        e = int(s['elevation_m'])
        if e % ci != 0:
            cls = 'between'
        elif e % (5 * ci) == 0:
            cls = 'index'
        else:
            cls = 'intermediate'
        rise = 0 if prev is None else e - prev
        prev = e
        out_st.append({
            'name': s['name'],
            'utm_zone': zone,
            'latitude_band': BANDS[idx],
            'contour_class': cls,
            'rise_from_previous_m': rise,
        })
    return {
        'map_title': facts['map_title'],
        'scale_change': change,
        'route_length_new_mm': _rhu(route * old, new),
        'route_ground_m': _rhu(route * old, 1000),
        'profile_axis_bottom_m': bottom,
        'profile_axis_top_m': top,
        'stations': out_st,
    }
