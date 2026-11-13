"""Local plant names recorded by field ethnobotanists, from the tables of open-access studies.

Wikidata has 120 Albanian plant labels for 10,056 medicinal species, and blind round 9 showed it:
"sanëz" and "dëllinjë" found nothing. Field studies print what people call each plant beside the
botanist's identification. This reads those tables from Europe PMC (CC BY, CC BY-SA or CC0 only):
a column of binomials is the species, a local-name column gives the names, and its language comes
from the column heading ("Albanian name") or, when the study names one community only, from the
title. Each name keeps the study it came from. Latin names are reconciled exactly through GBIF.
"""
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode
from wordfreq import available_languages, zipf_frequency
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, digest, now, write_json
from src.ingestion.client import ScientificClient

EUROPE_PMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/'
GBIF = 'https://api.gbif.org/v1/'
OUTPUT = DATA / 'field_study_names.json'
REGIONS = ['Albania', 'Albanian', 'Kosovo', 'Macedonia', 'Montenegro', 'Serbia', 'Croatia', 'Bosnia', 'Slovenia', 'Bulgaria', 'Greece', 'Romania',
           'Arbereshe', 'Italy', 'Poland', 'Hungary', 'Czech', 'Slovakia', 'Ukraine', 'Turkey', 'Balkan', 'Balkans', 'Epirus', 'Dalmatia', 'Istria']
QUERY = '(TITLE:ethnobotan* OR TITLE:"medicinal plants" OR TITLE:"wild food" OR TITLE:"plant uses" OR TITLE:"folk medicine" OR TITLE:ethnopharmacolog* OR TITLE:ethnoveterinary) AND ({}) AND OPEN_ACCESS:y AND HAS_FT:y'
LICENCES = ('cc by', 'cc0', 'cc by-sa')
# Heading words and community names. Cyrillic and Greek languages keep only names in their own script,
# because pasted text in them is in that script; Serbian and Bosnian Latin share the hr table.
LANGUAGE_WORDS = [(r'albanian|shqip|arb[eë]r', 'sq'), (r'macedonian', 'mk'), (r'bosnia|bosniak|serbian|serbo|croatian|montenegr', 'hr'), (r'sloven', 'sl'),
                  (r'bulgarian', 'bg'), (r'turkish|\bturks\b', 'tr'), (r'greek', 'el'), (r'(?<!a)romanian', 'ro'), (r'italian', 'it'), (r'polish', 'pl'),
                  (r'hungarian|magyar', 'hu'), (r'czech', 'cs'), (r'slovak', 'sk'), (r'ukrainian', 'uk')]
COUNTRIES = [(r'\balbania\b|\balbanians\b', 'sq'), (r'\bserbia\b|\bcroatia\b|\bbosnia\b|\bmontenegro\b|\bdalmatia\b', 'hr'), (r'\bslovenia\b', 'sl'), (r'\bbulgaria\b', 'bg'),
             (r'\bgreece\b|\bepirus\b', 'el'), (r'\bromania\b', 'ro'), (r'\bpoland\b', 'pl'), (r'\bhungary\b', 'hu'), (r'\bczech\b', 'cs'), (r'\bslovakia\b', 'sk'),
             (r'\bukraine\b', 'uk'), (r'\bturkey\b|\bt[uü]rkiye\b', 'tr'), (r'\bitaly\b', 'it'), (r'\bgorani\b|\baromanian|\bvlachs?\b|\bromani\b|\bpomaks?\b|\bkosovo\b|\bmacedonia\b|\bistria\b|\bbalkans?\b|tyrol|tirol|alto adige|ladin|occitan|sardinia|walser|cimbr|friul|aosta|valdost|franco-proven|libya', 'MIXED'),
             # Migrants keep the names of where they came from: "Bissau-Guinean community living in Italy".
             (r'migra|immigra|diaspora|refugee|newcomer|transnational', 'MIXED')]
SCRIPT = {'el': r'[Ͱ-Ͽἀ-῿]', 'bg': r'[Ѐ-ӿ]', 'mk': r'[Ѐ-ӿ]', 'uk': r'[Ѐ-ӿ]'}
NAME_HEADING = re.compile(r'local|folk|vernacular|popular|dialect|vernac|\bname', re.I)
NOT_NAME_HEADING = re.compile(r'scientific|botanical|latin|taxon|taxa|species|family|english|voucher|herbarium|code|plant name and|translation|meaning|etymolog|patholog|disease|disorder|treated|ailment|uses?b|preparation|part\(?s?\)? used|administration|locality|region|district|village|province|area', re.I)
# A table cell can hold an everyday word ("čaj", tea); a frequent single word is marked, as for short names.
WORDFREQ = {'hr': 'sh', 'sr': 'sh'}
BINOMIAL = re.compile(r'^\s*[×x]?\s*([A-Z][a-z]+)\s+(?:[×x]\s*)?([a-z][a-z-]+)')


# Studies of several communities tag each name: "Bredhi<sup>ALB</sup>, Petrovac<sup>BOG</sup>".
NAME_TAGS = {'ALB': 'sq', 'BOS': 'hr', 'BOG': 'hr', 'GOR': 'hr', 'SER': 'hr', 'SRB': 'hr', 'CRO': 'hr', 'MNE': 'hr', 'TUR': 'tr', 'MAC': 'mk', 'MAK': 'mk', 'ROM': 'ro', 'GRE': 'el'}


def text_of(node):
    """Cell text, with superscripts kept apart as ⟪…⟫ so a language tag is not glued to the name."""
    if node is None:
        return ''
    parts = []

    def walk(element):
        if element.tag == 'sup':
            parts.append(f" ⟪{''.join(element.itertext())}⟫ ")
        else:
            parts.append(element.text or '')
            for child in element:
                walk(child)
        if element is not node:
            parts.append(element.tail or '')
    walk(node)
    return re.sub(r'\s+', ' ', ''.join(parts)).strip()


def table_rows(table):
    """Header cells and body rows of one JATS table; row and column spans are not expanded."""
    head = [text_of(c) for row in table.iter('thead') for tr in row.iter('tr') for c in tr if c.tag in ('th', 'td')]
    body = [[text_of(c) for c in tr if c.tag in ('th', 'td')] for part in table.iter('tbody') for tr in part.iter('tr')]
    if not head and body:
        head, body = body[0], body[1:]
    return head, body


def heading_language(heading):
    found = {code for pattern, code in LANGUAGE_WORDS if re.search(pattern, heading, re.I)}
    return found.pop() if len(found) == 1 else None


def paper_language(title, abstract):
    """The community a title names ("Arbëreshë ... in Southern Italy" is Albanian), else its one country.
    The abstract is not read: it names other countries in passing ("exhibits from Libya, kept in Italy")."""
    found = {code for pattern, code in COUNTRIES if re.search(pattern, title + ' ' + abstract, re.I) and code == 'MIXED'}
    community = {code for pattern, code in LANGUAGE_WORDS if re.search(pattern, title, re.I)}
    if len(community) == 1 and not re.search(r'migra|immigra|diaspora|refugee', title + ' ' + abstract, re.I):
        return community.pop()
    found |= {code for pattern, code in COUNTRIES if re.search(pattern, title, re.I)}
    return found.pop() if len(found) == 1 and 'MIXED' not in found else None


def tagged_names(cell, language):
    """(name, language) pairs; a name's own tag overrides the column's language, other marks are dropped."""
    for name in split_names(cell):
        tag = re.search(r'⟪\s*([A-Za-z]{3})\s*⟫', name)
        own = NAME_TAGS.get(tag[1].upper()) if tag else None
        name = re.sub(r'\s*⟪[^⟫]*⟫\s*', ' ', name).strip()
        if (own or language) and len(name) >= 3:
            yield name, own or language


def split_names(cell):
    # Two names a line break joined: "Abete biancoAbæd" is "Abete bianco" and "Abæd".
    cell = re.sub(r'(?<=[a-zà-ÿăâîșțçëšžčćđğıöüé])(?=[A-ZÀ-ÞĂÂÎȘȚÇËŠŽČĆĐĞİÖÜ])', ', ', cell)
    cell = re.sub(r'\([^)]*\)|\[[^\]]*\]|[“”"‘’\'«»*†‡§¹²³⁴⁵⁶⁷⁸⁹⁰]|\b(?:lit|syn|cf|also|or)\.?\s', ' ', cell)
    for part in re.split(r'[,;/|\n]| or | - ', cell):
        name = re.sub(r'^[\s.:–-]+|[\s.:–-]+$|\s+', ' ', part).strip(' .:–-')
        plain = re.sub(r'\s*⟪[^⟫]*⟫\s*', ' ', name).strip()
        # Region codes ("LIG", "SIC") and places ("Ermenek District") sit in some name columns.
        if re.fullmatch(r'[A-Z]{2,4}', plain) or re.search(r'\b(?:district|village|province|region|county|area)\b', plain, re.I) or re.search(r'^[A-Z]\.\s|[a-z]sp\.?$|\bspp?\.', plain):
            continue
        if 3 <= len(plain) <= 40 and not re.search(r'\d|n\.\s*a\.|^-+$|^none$|^unknown$|^not ', plain, re.I) and len(plain.split()) <= 4:
            yield name


def species_of(client, cache, cell):
    m = BINOMIAL.match(cell)
    if not m:
        return None
    name = f'{m[1]} {m[2]}'
    if name not in cache:
        match, _ = client.json(f'{GBIF}species/match?' + urlencode({'name': name, 'kingdom': 'Plantae', 'strict': 'true'}))
        ok = match.get('matchType') == 'EXACT' and match.get('kingdom') == 'Plantae' and match.get('speciesKey') and match.get('rank') in ('SPECIES', 'SUBSPECIES', 'VARIETY', 'FORM')
        cache[name] = {'id': f"gbif:{match['speciesKey']}", 'name': match['species']} if ok else None
    return cache[name]


def main():
    client = ScientificClient(interval=0.25)
    papers = {}
    for start in range(0, len(REGIONS), 6):
        query = QUERY.format(' OR '.join(REGIONS[start:start + 6]))
        cursor = '*'
        while cursor:
            body, _ = client.json(EUROPE_PMC + 'search?' + urlencode({'query': query, 'format': 'json', 'pageSize': 100, 'resultType': 'core', 'cursorMark': cursor}))
            for row in body.get('resultList', {}).get('result', []):
                if row.get('pmcid') and (row.get('license') or '').lower() in LICENCES:
                    papers[row['pmcid']] = row
            following = body.get('nextCursorMark')
            cursor = following if following and following != cursor and body.get('resultList', {}).get('result') else None
    print('open papers', len(papers), flush=True)
    names, cache, used = defaultdict(dict), {}, []
    for pmcid, paper in sorted(papers.items()):
        try:
            xml, _ = client.get(EUROPE_PMC + f'{pmcid}/fullTextXML', max_bytes=20_000_000)
            root = ET.fromstring(xml.encode('utf8'))
        except Exception as error:  # noqa: BLE001 - one unreadable article must not stop the rest
            print(pmcid, 'unreadable', type(error).__name__, flush=True)
            continue
        default = paper_language(paper.get('title', ''), paper.get('abstractText', ''))
        source = {'pmcid': pmcid, 'doi': paper.get('doi'), 'title': paper.get('title'), 'year': paper.get('pubYear'), 'licence': paper.get('license')}
        url = f"https://doi.org/{paper['doi']}" if paper.get('doi') else f'https://europepmc.org/article/PMC/{pmcid}'
        count = 0
        for table in root.iter('table'):
            head, body = table_rows(table)
            if len(body) < 5 or not head:
                continue
            width = max(len(r) for r in body)
            # Rows a merged cell leaves blank do not count against the column.
            species_column = next((i for i in range(width) if sum(bool(len(r) > i and BINOMIAL.match(r[i])) for r in body) >= .5 * max(1, sum(bool(len(r) > i and r[i].strip()) for r in body))), None)
            if species_column is None:
                continue
            for i, heading in enumerate(head):
                # "Local name", or a column headed only by a community ("Albanian", "Bosniaks").
                alone = heading_language(heading) and len(heading.split()) <= 3 and not NOT_NAME_HEADING.search(heading) and not re.search(r'use|part|preparation|ailment', heading, re.I)
                if i == species_column or not (NAME_HEADING.search(heading) or alone) or NOT_NAME_HEADING.search(heading) and not heading_language(heading):
                    continue
                for row in body:
                    # A row a merged cell shortens has its columns shifted; only full rows line up with the heading.
                    if len(row) <= max(i, species_column) or len(row) < len(head):
                        continue
                    taxon = species_of(client, cache, row[species_column])
                    if not taxon:
                        continue
                    genus = taxon['name'].split()[0].casefold()
                    for name, language in tagged_names(row[i], heading_language(heading) or default):
                        if genus in name.casefold() or BINOMIAL.match(name) and name.split()[0].casefold() in {t['name'].split()[0].casefold() for t in cache.values() if t}:
                            continue
                        if language in SCRIPT and not re.search(SCRIPT[language], name) or language not in SCRIPT and re.search(r'[Ͱ-ϿЀ-ӿ]', name):
                            continue
                        entry = names[taxon['id']].setdefault((name, language), {'name': name, 'lang': language, 'url': url, 'sources': []})
                        if pmcid not in entry['sources']:
                            entry['sources'].append(pmcid)
                            count += 1
        if count:
            used.append({**source, 'names': count})
            print(pmcid, paper.get('pubYear'), default, count, paper.get('title', '')[:70], flush=True)
    species = {t['id']: t['name'] for t in cache.values() if t}
    for rows in names.values():
        for row in rows.values():
            # A table cell can carry the study's English gloss ("Seasoning", "boiled", "Fever").
            row['english_gloss'] = all(zipf_frequency(word, 'en') >= 3.0 for word in re.findall(r'[^\W\d_]+', row['name'])) and (row['lang'] not in available_languages() or zipf_frequency(row['name'], row['lang']) < zipf_frequency(row['name'], 'en'))
            code = WORDFREQ.get(row['lang'], row['lang'])
            # wordfreq answers in English for a language it lacks (Albanian); that is no answer.
            row['everyday'] = row.pop('english_gloss') or code in available_languages() and ' ' not in row['name'] and zipf_frequency(row['name'], code) >= 4.0
    taxa = [{'id': key, 'name': species[key], 'names': sorted(rows.values(), key=lambda r: (r['lang'], r['name']))} for key, rows in names.items()]
    write_json(OUTPUT, {'taxa': sorted(taxa, key=lambda t: t['name']), 'studies': used,
                        'scope': 'Local names printed beside a botanical identification in open-access field studies. A name is what the study recorded in one place; it is a retrieval hypothesis, not an identification.',
                        'licence': 'Names are facts taken from CC BY, CC BY-SA or CC0 articles; each name links its study.'})
    write_json(ROOT / 'data/field_study_names.lock.json', {'created_at': now(), 'file': 'data/demo/field_study_names.json', 'sha256': digest(OUTPUT.read_bytes()), 'taxa': len(taxa), 'studies': len(used), 'names': sum(len(t['names']) for t in taxa), 'query': QUERY, 'regions': REGIONS})
    print('studies', len(used), 'taxa', len(taxa), 'names', sum(len(t['names']) for t in taxa), flush=True)


if __name__ == '__main__':
    main()
