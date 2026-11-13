"""Blind test on books the rules were never written against.

Each entry of these two works states its own scientific name, which serves as the reference. Every
entry runs twice through the route a researcher's pasted text takes: as printed, and with all Latin
names hidden so only common and local names remain. A run depends on the network the first time;
responses are cached, so a repeat is reproducible.
"""
import collections
import json
import random
import re
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, write_json
from src.evidence.digest import HUMAN
from src.graph.store import GraphStore
from src.nlp.extract import normalize
from src.pipeline import Pipeline
from src.taxonomy.open_world import reconcile_scientific

SOURCE = {'id': 'user-provided', 'title': 'unseen book', 'licence': 'PUBLIC_DOMAIN_HISTORICAL_TEXT', 'url': None, 'context': '', 'community': None}
# Harding and the first Pardo draw exposed faults and were fixed against, so they are development.
# Everything under "blind" was run once, with the rules frozen and only the page layout looked at.
BOOKS = {
    'development': {'harding-1908': 34570, 'pardo-de-tavera-1901': 26393},
    'blind': {'henkel-1904': 76922, 'romero-1954': 55009, 'stockberger-1920': 62715, 'pardo-de-tavera-1901-fresh-entries': 26393},
}
# The same four books after their misses were read and fixed. No longer blind, so it stands beside
# the first run. The first run's Latin-hidden column ran after the printed text in one process, and
# the printed text taught the name index; that leak is closed, so this tier is the valid hidden figure.
BOOKS['revisited_after_blind'] = BOOKS['blind']
# Never opened while the rules were written. A Hausa vocabulary tests a language no rule was tuned on;
# the reader selects the local word, as someone holding this page would.
BOOKS['blind_round3'] = {'dalziel-1916-hausa': 74245}
# Waring's bazaar medicines of India, 1897: twelve Indian languages beside the author's binomial.
# Only the entry layout was read before this ran.
BOOKS['blind_round4'] = {'waring-1897-india': 58525}
# The same book after its misses were read and fixed: a development figure beside the first run.
BOOKS['revisited_round4'] = BOOKS['blind_round4']
# Broun and Massey's Flora of the Sudan, 1929: Arabic names over botanical descriptions, no uses to
# lean on. The reader selects the Arabic name. Only the entry layout was read before this ran.
BOOKS['blind_round5'] = {'broun-1929-sudan-arabic': 75659}
# Henkel's Wild Medicinal Plants of the United States, 1906: English common names over range and
# part used. A fresh draw of 60 entries; only the entry layout was read before this ran.
BOOKS['blind_round6'] = {'wild-plants-henkel-1906-usa': 79110}
# The same draw after its misses were read and fixed: a development figure.
BOOKS['revisited_round6'] = BOOKS['blind_round6']
SAMPLE, SEED = 60, 20261102
BINOMIAL = re.compile(r'([A-Z][a-z]+)\s+([A-Za-z][a-z]+)')


def book_text(client, number):
    text, _ = client.get(f'https://www.gutenberg.org/cache/epub/{number}/pg{number}.txt', max_bytes=4_000_000)
    return text.replace('\r\n', '\n')


def harding(text):
    """"Name.\\n\\nGenus species L.\\n\\n...Other Common Names--" blocks, closed by the next block."""
    marks = [m for m in re.finditer(r'^([A-Z][A-Za-z\'-]+(?: [A-Za-z\'-]+){0,3})\.\n\n(?:\s*\[Illustration[^\]]*\]\n\n)?([A-Z][a-z]+ [A-Za-z-]+)[^\n]*\n\n(?:[^\n]*\n\n){0,6}?Other Common Names--', text, re.M)]
    rows = []
    for mark, following in zip(marks, marks[1:] + [None]):
        body = text[mark.start():following.start() if following else min(mark.start() + 6000, len(text))]
        genus, epithet = mark[2].split()
        if genus in ('Pharmacopoeial', 'Synonym', 'Other', 'Part', 'Habitat', 'Description') or '--' in mark[2]:
            continue
        rows.append({'heading': mark[1], 'reference': f'{genus} {epithet.casefold()}', 'text': re.sub(r'\[Illustration[^\]]*\]', ' ', body)[:8000]})
    return rows


def pardo(text):
    """"_Genus species, Author._\\n\\nNom. Vulg.--names\\n\\nUses.--" blocks."""
    marks = list(re.finditer(r'^_([A-Z][a-z]+ [A-Za-z-]+)[^\n]*(?:\n[^\n]+)?\n\nNom\. Vulg\.', text, re.M))
    rows = []
    for mark, following in zip(marks, marks[1:] + [None]):
        body = text[mark.start():following.start() if following else min(mark.start() + 6000, len(text))]
        genus, epithet = mark[1].split()
        rows.append({'heading': mark[1], 'reference': f'{genus} {epithet.casefold()}', 'text': body[:8000]})
    return rows


def henkel(text):
    """Centred "Common Name.\\n_Genus species_ L.\\n\\n", then "=Label.=—" paragraphs."""
    marks = list(re.finditer(r'^ +([A-Z][^\n]{2,40})\.\n +_([A-Z][a-z]+ [a-z-]+)_[^\n]*\n\n', text, re.M))
    return blocks(text, marks, lambda m: m[1], lambda m: m[2])


def romero(text):
    """Centred "GENUS SPECIES\\n(_Ind. name_)\\n\\n" blocks."""
    marks = list(re.finditer(r'^ +([A-Z]{3,} [A-Z]{3,})[A-Z ]*\n +\(_Ind\.[^\n]*\n\n', text, re.M))
    return blocks(text, marks, lambda m: m[1], lambda m: m[1].capitalize())


def stockberger(text):
    """"NAME.\\n\\n\\nName, or other (_Genus species_) is ..." blocks."""
    marks = list(re.finditer(r'^([A-Z][A-Z\' -]{3,})\.\n\n\n[^\n]*(?:\n[^\n]+){0,3}?\(_([A-Z][a-z]+ [a-z-]+)_', text, re.M))
    return blocks(text, marks, lambda m: m[1], lambda m: m[2])


def dalziel(text):
    """"=hausa name=, Genus species, Author (Family); description" entries."""
    rows = []
    for mark in re.finditer(r'^=([^=\n]+)=(?: \([^)\n]*\))?, ([A-Z][a-z]+ [a-z-]+),[^\n]*(?:\n[^\n]+)*', text, re.M):
        rows.append({'heading': mark[1], 'reference': mark[2], 'text': mark.group(), 'select': mark[1]})
    return rows


def waring(text):
    """"N. +English heading.+ The part of Genus (Genus) species, _Author._", local names, numbered uses."""
    marks = list(re.finditer(r'^\d+\. \+([^+]{2,90})\+', text, re.M))
    rows = []
    for mark, following in zip(marks, marks[1:] + [None]):
        body = text[mark.start():following.start() if following else min(mark.start() + 6000, len(text))]
        # Epithets are often capitalised ("Acorus Calamus") and the heading may be the binomial itself.
        opening = body.split('\n\n')[0].replace('+', '').replace('Æ', 'Ae').replace('æ', 'ae')
        latin = re.search(r'\b([A-Z][a-z]{2,})(?: \([A-Z][a-z]+\))? ([A-Za-z][a-z-]{2,}),?\s+\(?_', opening)
        if latin:
            rows.append({'heading': mark[1].strip(' .'), 'reference': f'{latin[1]} {latin[2].casefold()}', 'text': body[:8000]})
    return rows


def henkel_wild(text):
    """"=Genus species= Author. =Family=", an optional synonym line, a line of common names, range."""
    marks = list(re.finditer(r'^=([A-Z][a-z]+ [a-z-]+)= [^\n]*\n', text, re.M))
    rows = []
    for mark, following in zip(marks, marks[1:] + [None]):
        body = text[mark.start():following.start() if following else min(mark.start() + 4000, len(text))]
        common = next((line.strip() for line in body.split('\n\n')[1:3] if line.strip() and not line.strip().startswith('_')), '')
        if common:
            rows.append({'heading': common.split(';')[0].strip(' .'), 'reference': mark[1], 'text': body[:6000]})
    return rows


def broun(text):
    """"N =Genus species= _Author._ ARABIC NAME (place)—Arab." then description and range."""
    marks = list(re.finditer(r'^\d+ =([A-Z][a-z]+) ([A-Za-zæœ-]+)[^=\n]*=(?P<rest>[^\n]*?)—Arab\.', text, re.M))
    starts = [m.start() for m in re.finditer(r'^\d+ =[A-Z]', text, re.M)]
    rows = []
    for mark in marks:
        # The Arabic name is the capitalised run after the author, before its place in brackets.
        named = re.search(r"((?:[^\W\d_a-z]|['’ -]){3,}?)\s*(?:\(|or\b|,|$)", re.sub(r'^\s*_[^_]*_\.?\s*', '', mark['rest']))
        if mark[2] in ('sp', 'spp') or not named or not named[1].strip(" -'’").isupper():
            continue
        end = next((s for s in starts if s > mark.start()), len(text))
        epithet = mark[2].replace('æ', 'ae').replace('œ', 'oe').casefold()
        rows.append({'heading': named[1].strip(), 'reference': f'{mark[1]} {epithet}', 'text': text[mark.start():end][:8000], 'select': named[1].strip()})
    return rows


def blocks(text, marks, heading, reference):
    rows = []
    for mark, following in zip(marks, marks[1:] + [None]):
        body = text[mark.start():following.start() if following else min(mark.start() + 6000, len(text))]
        genus, epithet = reference(mark).split()
        rows.append({'heading': heading(mark), 'reference': f'{genus.capitalize()} {epithet.casefold()}', 'text': re.sub(r'\[Illustration[^\]]*\]', ' ', body)[:8000]})
    return rows


def hide_latin(row):
    """Removes the reference, its short form, the genus and italic binomials in the prose.

    The list of local names stays: those are the words a reader of this text actually has.
    """
    genus, epithet = row['reference'].split()
    names, marker, prose = row['text'].partition('Nom. Vulg.')
    if marker:
        vulgar, uses, prose = prose.partition('Uses.--')
        text = 'Nom. Vulg.' + vulgar + uses + re.sub(r'_[A-Z][a-z]+ [A-Za-z-]+[^_\n]*_', ' ', prose)
    else:
        text = re.sub(r'_[A-Z][a-z]+ [A-Za-z-]+[^_\n]*_', ' ', names)
    text = re.sub(rf'\b{genus}\b\s+(?:\([A-Z][a-z]+\)\s+)?{epithet}\b', ' ', text, flags=re.I)
    text = re.sub(rf'\b{genus[0]}\.\s+{epithet}\b', ' ', text, flags=re.I)
    # "Abelmoschus (Hibiscus) esculentus": the bracketed older genus would still name the plant.
    text = re.sub(rf'\([A-Z][a-z]+\)\s+{epithet}\b', ' ', text)
    return re.sub(rf'\b{genus}\b', ' ', text, flags=re.I)


def run(p, row, text, accepted):
    result = p.analyze(text, source=SOURCE, method='bm25', persist=False, name_to_inspect=row.get('select'))
    ranked = [r['candidates'] for r in result['resolutions'] if r['candidates']]
    names = {normalize(c['name']) for group in ranked for c in group}
    leading = {normalize(group[0]['name']) for group in ranked}
    return {'listed': accepted in names, 'leading': accepted in leading, 'any_plant': bool(ranked), 'statements': sum(c['statement_role'] == 'THERAPEUTIC_USE_RECORDED' for c in result['historical_claims']), 'publications': len({e['paper']['id'] for e in result['evidence']}), 'human_rows': sum(r['human_studies'] > 0 for r in result['research_digest']), 'latency_ms': result['performance']['latency_ms']}


def summarise(rows):
    n = max(len(rows), 1)
    return {'entries': len(rows), 'reference_among_candidates': round(sum(r['listed'] for r in rows) / n, 3), 'reference_leads_its_name': round(sum(r['leading'] for r in rows) / n, 3), 'some_plant_found': round(sum(r['any_plant'] for r in rows) / n, 3), 'with_use_statements': round(sum(r['statements'] > 0 for r in rows) / n, 3), 'with_publications': round(sum(r['publications'] > 0 for r in rows) / n, 3), 'with_human_study_topic': round(sum(r['human_rows'] > 0 for r in rows) / n, 3)}


PARSERS = {'harding': harding, 'pardo': pardo, 'henkel': henkel, 'romero': romero, 'stockberger': stockberger, 'dalziel': dalziel, 'waring': waring, 'broun': broun, 'wild-plants': henkel_wild}


def draw(name, number, client):
    entries = next(parse for key, parse in PARSERS.items() if name.startswith(key))(book_text(client, number))
    if name.startswith('dalziel'):
        return random.Random(SEED).sample(entries, 120)
    if name.startswith('wild-plants'):
        return random.Random(SEED).sample(entries, SAMPLE)
    if name.startswith('pardo'):
        chosen = random.Random(SEED).sample(entries, SAMPLE)
        return [e for e in entries if e not in chosen] if name.endswith('fresh-entries') else chosen
    return entries


def main():
    tier = sys.argv[1] if len(sys.argv) > 1 else 'development'
    path = ROOT / 'reports/unseen_books.json'
    report = json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    report.update({'created_at': now(), 'rule': 'References are the books\' own scientific names, reconciled through GBIF. Latin names are then hidden so only common and local names remain.', 'caveat': 'In tiers.blind the as-printed column is the valid first run. Its Latin-hidden column is inflated: the printed text ran first and taught the name index. tiers.revisited_after_blind closes that leak but is no longer blind.'})
    report.setdefault('tiers', {})
    report['tiers'][tier] = {}
    with tempfile.TemporaryDirectory(prefix='foliatrace-books-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        for name, number in BOOKS[tier].items():
            printed, hidden, misses, skipped = [], [], [], 0
            for entry in draw(name, number, p.client):
                taxon = reconcile_scientific(p.client, entry['reference'])
                if not taxon:
                    skipped += 1
                    continue
                accepted = normalize(taxon['name'])
                printed.append(run(p, entry, entry['text'], accepted))
                hidden.append(run(p, entry, hide_latin(entry), accepted))
                if not printed[-1]['listed']:
                    misses.append({'heading': entry['heading'], 'reference': entry['reference'], 'as_printed': True})
                elif not hidden[-1]['listed']:
                    misses.append({'heading': entry['heading'], 'reference': entry['reference'], 'as_printed': False})
                print(name, entry['heading'], '->', printed[-1]['listed'], hidden[-1]['listed'], printed[-1]['statements'], printed[-1]['publications'], printed[-1]['human_rows'], flush=True)
            report['tiers'][tier][name] = {'gutenberg': number, 'reference_not_in_gbif': skipped, 'as_printed': summarise(printed), 'latin_names_hidden': summarise(hidden), 'misses': misses[:40]}
    report['code_fingerprint'] = p.code_fingerprint
    write_json(path, report)
    print(json.dumps({k: {x: y for x, y in v.items() if x != 'misses'} for k, v in report['tiers'][tier].items()}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
