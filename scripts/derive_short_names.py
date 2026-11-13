"""Short local names derived from the multilingual name lists already in the snapshot.

People write "Baldrian", "guimauve" or "bokvica"; Wikidata records "Echter Baldrian", "Guimauve
officinale" and "Женска боквица". The rules live in src/taxonomy/lexicon.short_forms. Build time
only: a short form that is also a frequent word of its language ("media" from "media luna") is
marked everyday, and the reader leaves it out rather than turn prose into plants.
"""
import sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wordfreq import available_languages, zipf_frequency
from src.common import DATA, ROOT, digest, now, read_json, write_json
from src.pipeline import Pipeline
from src.nlp.extract import normalize
from src.taxonomy.lexicon import short_forms

OUTPUT = DATA / 'short_names.json'
WORDFREQ = {'hr': 'sh', 'sr': 'sh'}


def main():
    loader = Pipeline.__new__(Pipeline)
    loader.use_lexicon, loader.snapshot = True, ''
    loader.taxa = read_json(DATA / 'taxa.json')
    known = {t['id'] for t in loader.taxa}
    loader.taxa += [t for t in read_json(DATA / 'taxa_extended.json')['taxa'] if t['id'] not in known]
    loader.load_core_taxa(DATA, derived=False)
    rows = short_forms(loader.taxa)
    species = defaultdict(set)
    for row in rows:
        species[(row['lang'], normalize(row['name']))].add(row['id'])
    for row in rows:
        code = WORDFREQ.get(row['lang'], row['lang'])
        # wordfreq answers in English for a language it lacks; that is no answer.
        frequency = zipf_frequency(row['name'], code) if code in available_languages() and ' ' not in row['name'] else 0
        # A common word stays when several species of the genus shorten to it ("lípa", "ruža", "пелин"),
        # unless it is very common ("siete", seven; "кафе", the drink).
        row['everyday'] = frequency >= 4.0 and not (len(species[(row['lang'], normalize(row['name']))]) >= 2 and frequency < 4.5)
    write_json(OUTPUT, {'scope': 'Short local names derived from longer recorded names of one genus. A name is a hypothesis to check against the passage.', 'licence': 'Derived from Wikidata (CC0) and the everyday-name table', 'names': rows})
    write_json(ROOT / 'data/short_names.lock.json', {'created_at': now(), 'file': 'data/demo/short_names.json', 'sha256': digest(OUTPUT.read_bytes()), 'names': len(rows), 'everyday': sum(r['everyday'] for r in rows)})
    print('short names', len(rows), 'everyday', sum(r['everyday'] for r in rows), flush=True)


if __name__ == '__main__':
    main()
