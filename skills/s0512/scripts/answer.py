# Answer key for family s0512: screen listed geographic databases against a request
# and name the route for obtaining each suitable one.


def _fit(d, f):
    if d['status'] == 'retired':
        return 'retired'
    if d['theme'] != f['required_theme']:
        return 'wrong_theme'
    if d['coverage_area'] != f['study_area'] and d['coverage_area'] != f['parent_area']:
        return 'wrong_area'
    if d['year'] < f['min_year']:
        return 'too_old'
    if d['scale_denominator'] > f['max_scale_denominator']:
        return 'too_coarse'
    if d['format'] == 'pdf_map':
        return 'no_gis_format'
    return 'suitable'


def answer(facts):
    results = []
    count = 0
    for d in facts['datasets']:
        fit = _fit(d, facts)
        if fit == 'suitable':
            count += 1
            route = d['access']
        else:
            route = 'none'
        results.append({
            'title': d['title'],
            'access_point': d['access_point'],
            'fit': fit,
            'obtain_route': route,
        })
    return {
        'search_outcome': 'sources_found' if count > 0 else 'none_suitable',
        'suitable_count': count,
        'results': results,
    }
