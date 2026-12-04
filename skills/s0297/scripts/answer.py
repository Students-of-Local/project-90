#!/usr/bin/env python3
'''Answer key for s0297: decide the user notice for every log ticket.'''
from __future__ import annotations


def _decide(kind, audience, impact):
    none = ('no_notice', 'none', 'none')
    if audience == 'internal':
        return none
    banner = 'email_and_banner' if impact == 'outage' else 'status_banner'
    if kind == 'incident_open':
        if impact == 'none':
            return none
        return ('problem_alert', banner, 'immediate')
    if kind == 'incident_resolved':
        if impact == 'none':
            return none
        return ('resolution_notice', banner, 'same_day')
    if kind == 'planned_change':
        if impact == 'none':
            return ('change_announcement', 'release_notes', 'advance')
        return ('change_announcement', banner, 'advance')
    if kind == 'released_update':
        return ('update_notice', 'release_notes', 'routine')
    return none


def answer(facts):
    notices = []
    for e in facts['entries']:
        nt, ch, ur = _decide(e['kind'], e['audience'], e['impact'])
        notices.append({
            'ticket': e['ticket'],
            'system': e['system'],
            'notice_type': nt,
            'channel': ch,
            'urgency': ur,
        })
    return {'site': facts['site_name'], 'notices': notices}
