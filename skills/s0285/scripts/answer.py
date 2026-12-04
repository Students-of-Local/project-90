"""Answer key for s0285: file handoff notes into three system documents."""
from __future__ import annotations

DOCS = ['design_specification', 'installation_instructions', 'system_information']

KIND_MAP = {
    'architecture_decision': ('design_specification', 'architecture'),
    'interface_contract': ('design_specification', 'interfaces'),
    'data_model': ('design_specification', 'data_model'),
    'prerequisite': ('installation_instructions', 'before_you_begin'),
    'install_step': ('installation_instructions', 'procedure'),
    'configuration_step': ('installation_instructions', 'procedure'),
    'verification_step': ('installation_instructions', 'post_install_checks'),
    'support_contact': ('system_information', 'contacts'),
    'capacity_limit': ('system_information', 'limits'),
    'known_issue': ('system_information', 'troubleshooting'),
    'recovery_info': ('system_information', 'operations'),
}


def answer(facts):
    items = []
    counts = {d: 0 for d in DOCS}
    for entry in facts['entries']:
        doc, section = KIND_MAP[entry['kind']]
        counts[doc] += 1
        items.append({'entry_id': entry['entry_id'], 'document': doc, 'section': section})
    return {
        'system': facts['system_name'],
        'release': facts['release_label'],
        'items': items,
        'design_count': counts['design_specification'],
        'install_count': counts['installation_instructions'],
        'info_count': counts['system_information'],
        'missing_documents': [d for d in DOCS if counts[d] == 0],
    }
