"""Selected factual reading notes, kept separate from automated evidence relations."""
from copy import deepcopy
from src.evidence.integrity import publication_excluded


def active_reading_sets(sets, taxon_ids, condition_ids, withdrawn=(), *, publications=None):
    taxa, conditions, excluded = set(taxon_ids), set(condition_ids), set(withdrawn)
    result = []
    for item in sets:
        if item['id'] in excluded or not taxa.intersection(item['taxon_ids']) or not conditions.intersection(item['condition_ids']):
            continue
        item = deepcopy(item)
        item['studies'] = [s for s in item['studies']
                           if not publication_excluded(s['publication'], excluded)
                           and not publication_excluded((publications or {}).get(s['publication']['id'], {}), excluded)]
        if item['studies']:
            result.append(item)
    return result
