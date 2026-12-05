#!/usr/bin/env python3
"""Answer key for s0794: radiology procedure documentation record."""
from __future__ import annotations


def _size_category(size):
    if size < 10:
        return 'under_10mm'
    if size <= 30:
        return '10_to_30mm'
    return 'over_30mm'


def answer(facts):
    contrast = sum(int(x) for x in facts.get('contrast_injections_ml', []))
    fluoro = sum(int(x) for x in facts.get('fluoro_run_seconds', []))
    specimens = len(facts.get('specimen_labels', []))
    impression = facts['impression']
    complication = facts['complication']
    notify = 'yes' if (impression in ('suspicious', 'malignant') or complication == 'major') else 'no'
    return {
        'accession': facts['accession'],
        'procedure': facts['procedure'],
        'operator': facts['operator'],
        'guidance': facts['guidance'],
        'contrast_total_ml': contrast,
        'fluoro_total_seconds': fluoro,
        'specimens_collected': specimens,
        'lesion_size_category': _size_category(facts['lesion_size_mm']),
        'interpretation': impression,
        'technical_result': facts['technical_result'],
        'complication': complication,
        'disposition': facts['disposition'],
        'notify_referrer': notify,
    }
