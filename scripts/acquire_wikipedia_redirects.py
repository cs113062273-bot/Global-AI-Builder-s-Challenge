"""English names that Wikipedia editors point at a plant's article (CC BY-SA 4.0).

"Margosa" and "Neem" lead to Azadirachta indica, "Cubeb" to Piper cubeba, "Cassia alata" to Senna
alata. A redirect is an editor's judgement that the words name this plant; it is still a hypothesis
for the passage, and a single everyday word among them is marked so the reader can leave it out.
"""
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient

OUTPUT = DATA / 'wikipedia_redirects.json'
API = 'https://en.wikipedia.org/w/api.php?'
BINOMIAL = re.compile(r'[A-Z][a-z-]+ (?:[x×] )?[a-z-]+')
COMMON = re.compile(r"[A-Za-z][A-Za-z'’ -]{3,39}")
# "Scarlet berries" describes a plant part; it does not name one plant.
DESCRIPTIVE = re.compile(r"(?i)(?:red|white|black|scarlet|yellow|blue|green|purple|orange|pink|brown|golden) (?:berries|berry|leaves|leaf|flowers?|roots?|seeds?|fruits?|bark)")


def main():
    client = ScientificClient(interval=0.1)
    taxa = read_json(DATA / 'taxa_gazetteer.json')['taxa']
    by_title = {}
    for taxon in taxa:
        if taxon.get('enwiki'):
            by_title.setdefault(taxon['enwiki'], taxon)
    # Most species carry no article title in the gazetteer; Wikidata's sitelink supplies it.
    missing = [t for t in taxa if not t.get('enwiki') and t.get('wikidata')]
    for start in range(0, len(missing), 50):
        chunk = {t['wikidata']: t for t in missing[start:start + 50]}
        body, _ = client.json('https://www.wikidata.org/w/api.php?' + urlencode({'action': 'wbgetentities', 'ids': '|'.join(chunk), 'props': 'sitelinks', 'sitefilter': 'enwiki', 'format': 'json'}))
        for qid, entity in body.get('entities', {}).items():
            title = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
            if title and qid in chunk:
                by_title.setdefault(title, chunk[qid])
    # Curated species live outside the gazetteer; their binomial redirects to the article itself.
    held = {t['id'] for t in by_title.values()}
    for file in ('taxa.json', 'taxa_core.json', 'taxa_extended.json'):
        body = read_json(DATA / file)
        for taxon in body['taxa'] if isinstance(body, dict) else body:
            if taxon['id'] not in held and BINOMIAL.fullmatch(taxon['name']):
                by_title.setdefault(taxon['name'], taxon)
                held.add(taxon['id'])
    titles = sorted(by_title)
    names = []
    for start in range(0, len(titles), 50):
        chunk = titles[start:start + 50]
        query = {'action': 'query', 'prop': 'redirects', 'rdnamespace': 0, 'rdlimit': 'max', 'titles': '|'.join(chunk), 'redirects': 1, 'format': 'json'}
        while True:
            body, _ = client.json(API + urlencode(query))
            # A recorded title may itself redirect ("Ricinus communis" to "Ricinus"); follow it.
            moved = {r['to']: by_title[r['from']] for r in body.get('query', {}).get('redirects', []) if r['from'] in by_title}
            moved.update({n['to']: moved.get(n['from']) or by_title.get(n['from']) for n in body.get('query', {}).get('normalized', []) if moved.get(n['from']) or by_title.get(n['from'])})
            for page in body.get('query', {}).get('pages', {}).values():
                taxon = by_title.get(page.get('title')) or moved.get(page.get('title'))
                if not taxon:
                    continue
                # An article titled by its common name ("Cubeb") names the plant as surely as a redirect.
                for redirect in [{'title': page['title']}] + page.get('redirects', []):
                    wording, _, qualifier = redirect['title'].partition(' (')
                    # "Fig (plant)" names the fig; "Blackberry (Morus)" says the bare word means something else.
                    if qualifier and qualifier.rstrip(')').casefold() not in ('plant', 'herb', 'tree', 'shrub', 'flower', 'spice', 'botany', 'species', 'genus'):
                        continue
                    wording = wording.strip()
                    if wording.casefold() == taxon['name'].casefold():
                        continue
                    kind = 'SYNONYM' if BINOMIAL.fullmatch(wording) else 'VERNACULAR' if COMMON.fullmatch(wording) and len(wording.split()) <= 4 and not DESCRIPTIVE.fullmatch(wording) else None
                    if kind and not any(n['id'] == taxon['id'] and n['name'] == wording for n in names[-60:]):
                        names.append({'name': wording, 'kind': kind, 'id': taxon['id'], 'accepted': taxon['name'], 'article': page['title']})
            if 'continue' not in body:
                break
            query.update(body['continue'])
        if start % 1000 == 0:
            print(start, len(names), flush=True)
    # Build-time only: a single word that is also a frequent English word ("Burgundy", a cultivar;
    # "Robin") is marked, and the reader leaves it out rather than turn prose into plants.
    from wordfreq import zipf_frequency
    for row in names:
        # "Bael fruit" and "Great willowherb" have a binomial's shape; an everyday English word in
        # either place makes them common names. "Lawsonia alba" and "Aloe vera" stay binomials.
        genus, epithet = row['name'].split()[0], row['name'].split()[-1]
        if row['kind'] == 'SYNONYM' and (zipf_frequency(genus, 'en') >= 4.3 or zipf_frequency(epithet, 'en') >= 4.0):
            row['kind'] = 'VERNACULAR'
        row['everyday'] = row['kind'] == 'VERNACULAR' and ' ' not in row['name'] and zipf_frequency(row['name'], 'en') >= 3.5
    names = [row for row in names if not DESCRIPTIVE.fullmatch(row['name'])]
    write_json(OUTPUT, {'scope': 'English Wikipedia redirects to species articles: editor-recorded common names and older binomials. A name is a hypothesis to check against the passage.', 'licence': 'CC-BY-SA-4.0', 'url': 'https://en.wikipedia.org/wiki/Help:Redirect', 'names': names})
    write_json(ROOT / 'data/wikipedia_redirects.lock.json', {'created_at': now(), 'file': 'data/demo/wikipedia_redirects.json', 'sha256': digest(OUTPUT.read_bytes()), 'articles': len(titles), 'names': len(names)})
    print('articles', len(titles), 'names', len(names), flush=True)


if __name__ == '__main__':
    main()
