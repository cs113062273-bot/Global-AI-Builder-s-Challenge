"""What the EMA's herbal committee concluded, plant by plant and indication by indication.

The HMPC files each indication as well-established use, which needs clinical evidence, or as
traditional use, which rests on long use alone. Only that class, the indication wording and the
page link are kept. EMA documents remain the authoritative text.
"""
import io

import re
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pypdf import PdfReader
from scripts.acquire_duke_ethnobotany import reconcile
from src.common import ROOT, DATA, digest, now, write_json
from src.ingestion.client import ScientificClient
from src.ingestion.tls import tls_context

TABLE = 'https://www.ema.europa.eu/en/documents/report/medicines-output-herbal_medicines-report_en.xlsx'
SITE = 'https://www.ema.europa.eu'
OUTPUT = DATA / 'ema_herbal.json'
PDFS = ROOT / '.cache' / 'ema'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
INDICATION = re.compile(r'(?P<traditional>Traditional\s+)?(?:her\s*bal\s+)?(?:medicinal\s+product|medicine)\s+(?:used\s+)?(?:for|to|in)\s+(?P<text>[^.]{10,260}?)\s*\.', re.I)


def fetch(url):
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 (FoliaTrace noncommercial research prototype)'})
    with urlopen(request, timeout=60, context=tls_context()) as response:
        return response.read()


def cell_text(cell, strings):
    value = cell.find(f'{NS}v')
    if value is None:
        inline = cell.find(f'{NS}is')
        return ''.join(t.text or '' for t in inline.iter(f'{NS}t')) if inline is not None else ''
    return strings[int(value.text)] if cell.get('t') == 's' else value.text


def table_rows(raw):
    book = zipfile.ZipFile(io.BytesIO(raw))
    strings = [''.join(t.text or '' for t in item.iter(f'{NS}t')) for item in ET.fromstring(book.read('xl/sharedStrings.xml')).findall(f'{NS}si')]
    rows = [{re.match(r'[A-Z]+', c.get('r')).group(): cell_text(c, strings) for c in row.findall(f'{NS}c')} for row in ET.fromstring(book.read('xl/worksheets/sheet1.xml')).iter(f'{NS}row')]
    header = next(i for i, row in enumerate(rows) if row.get('A') == 'Latin name')
    names = rows[header]
    return [{names[k]: v for k, v in row.items() if k in names} for row in rows[header + 1:] if row.get('A')]


def monograph_link(page):
    links = re.findall(r'href="(/en/documents/herbal-monograph/[^"]+\.pdf)"', page)
    final = [l for l in links if '/herbal-monograph/' in l and 'draft' not in l and 'superseded' not in l and 'revision' not in l.split('/')[-1][:9]]
    return (final or [None])[0]


def pdf_text(url):
    path = PDFS / (digest(url)[:24] + '.pdf')
    if not path.exists():
        path.write_bytes(fetch(url))
        time.sleep(0.5)
    return ' '.join(' '.join(page.extract_text() or '' for page in PdfReader(str(path)).pages).split())


def indications(text):
    """Section 4.1 of a monograph; a heading "Traditional" or the word itself marks that class."""
    start = text.find('Therapeutic indications')
    end = text.find('Posology', start) if start >= 0 else -1
    if start < 0 or end < 0:
        return []
    section = text[start:end]
    rows = []
    for match in INDICATION.finditer(section):
        rows.append({'class': 'TRADITIONAL' if match['traditional'] else 'WELL_ESTABLISHED', 'indication': ' '.join(match['text'].split())})
    return rows


def species_of(client, botanical):
    """"Fragaria vescaL.;Fragaria moschataWeston" keeps the authors glued to the names."""
    found = {}
    for genus, hybrid, epithet in re.findall(r'([A-Z][a-z]+) (x |× )?([a-z-]+?)(?=[A-Z(]| |;|$)', botanical):
        taxon = reconcile(client, f'{genus} {epithet}')
        if taxon:
            found[taxon['id']] = taxon
    return list(found.values())


def main():
    PDFS.mkdir(parents=True, exist_ok=True)
    client = ScientificClient(interval=0.1)
    raw = fetch(TABLE)
    seen = {}
    for row in table_rows(raw):
        if row.get('Herbal medicine URL'):
            held = seen.setdefault(row['Herbal medicine URL'], row)
            # A substance repeats per therapeutic area, and only some rows carry the botanical name.
            held['Botanical name'] = held.get('Botanical name') or row.get('Botanical name', '')
    plants, unread = [], []
    for url, row in seen.items():
        if not row.get('Status', '').startswith('F') or 'monograph' not in row.get('Outcome of European assessment', '') or row.get('Combination') == 'Yes':
            continue
        try:
            link = monograph_link(fetch(url).decode('utf8', 'ignore'))
            time.sleep(0.5)
            found = indications(pdf_text(SITE + link)) if link else []
        except Exception as error:
            unread.append({'url': url, 'error': str(error)[:80]})
            continue
        if not found:
            unread.append({'url': url, 'error': 'no indication read'})
            continue
        plants.append({'latin': row['Latin name'], 'common': row.get('English common name', ''), 'botanical': row.get('Botanical name', ''), 'species': species_of(client, row.get('Botanical name', '')), 'areas': [a for a in row.get('Therapeutic area', '').split(';') if a], 'url': url, 'monograph': SITE + link, 'indications': found})
        print(len(plants), row['Latin name'], sorted({i['class'][:4] for i in found}), flush=True)
    write_json(OUTPUT, {'scope': 'EMA Committee on Herbal Medicinal Products, EU herbal monographs: indication class and wording. Traditional use is a regulatory class resting on long use, not a finding of no effect.', 'url': TABLE, 'plants': plants})
    write_json(ROOT / 'data/ema_herbal.lock.json', {'created_at': now(), 'source': TABLE, 'source_sha256': digest(raw), 'file': 'data/demo/ema_herbal.json', 'sha256': digest(OUTPUT.read_bytes()), 'herbal_substances_listed': len(seen), 'monographs_read': len(plants), 'unread': unread})
    print('read', len(plants), 'unread', len(unread), flush=True)


if __name__ == '__main__':
    main()
