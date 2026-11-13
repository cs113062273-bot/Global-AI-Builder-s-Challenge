"""Expose full Fernie chapters without importing identity-reference labels as aliases."""
import sys
import re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_historical_transfer import SOURCE_URL, heading_query
from bs4 import BeautifulSoup
from src.ingestion.client import ScientificClient
from src.common import ROOT, DATA, write_json, digest, now


def sections_v2(html):
    """Gutenberg uses both h3 and spaced uppercase p elements for chapter headings.

    Keep the h3 IDs stable; do not change the frozen older identity reference builder.
    Cross-reference-only headings also terminate the preceding chapter.
    """
    soup = BeautifulSoup(html, 'html.parser')
    current, h3_index = None, -1
    for element in soup.find_all(['h2', 'h3', 'p']):
        title = ' '.join(element.get_text(' ', strip=True).split())
        paragraph_heading = element.name == 'p' and 'margin-top: 3em' in element.get('style', '') and len(title) < 160 and re.match(r'^(?:\[\d+\]\s*)?[A-Z][A-Z\s\x27-]{2,}', title)
        if element.name in ('h2', 'h3') or paragraph_heading:
            if current:
                yield {**current, 'body': '\n\n'.join(current['parts'])}
            current = None
            if element.name == 'h3':
                h3_index += 1
                current = {'id': f'fernie-section-{h3_index}', 'title': title, 'anchor': element.get('id'), 'parts': [], 'heading_markup': 'h3'}
            elif paragraph_heading and h3_index > 0:
                current = {'id': 'fernie-subsection-' + element['id'], 'title': title, 'anchor': element.get('id'), 'parts': [], 'heading_markup': 'spaced_uppercase_paragraph'}
        elif current and element.name == 'p':
            current['parts'].append(title)
    if current:
        yield {**current, 'body': '\n\n'.join(current['parts'])}


def main():
    html, provenance = ScientificClient(offline=True).get(SOURCE_URL, max_bytes=3_000_000)
    records = []
    for s in sections_v2(html):
        if s['id'] == 'fernie-section-0' or heading_query(s['title']).upper() in ('INTRODUCTION', 'INDEX', 'PREFACE', 'CONTENTS') or len(s['body']) < 200:
            continue
        if len(s['body']) + len(s['title']) > 49500:
            raise ValueError('Chapter exceeds supported size; segment it explicitly')
        records.append({'id': s['id'], 'title': s['title'], 'text': s['body'], 'source_id': 'fernie-19352', 'licence': 'PUBLIC_DOMAIN_HISTORICAL_TEXT', 'url': SOURCE_URL + ('#' + s['anchor'] if s['anchor'] else ''), 'date': 1897, 'context': 'William Thomas Fernie, Herbal Simples, second edition, Bristol: John Wright, 1897. Historical therapeutic claims and author botanical names are source assertions, not modern validation.', 'community': None, 'collection': 'Fernie 1897', 'provenance': provenance, 'heading_markup': s['heading_markup']})
    path = DATA / 'fernie_passages.json'
    write_json(path, records)
    write_json(ROOT / 'data/second_corpus.lock.json', {'created_at': now(), 'file': 'data/demo/fernie_passages.json', 'sha256': digest(path.read_bytes()), 'sections': len(records), 'licence': 'PUBLIC_DOMAIN_HISTORICAL_TEXT', 'source_provenance': provenance, 'transform': 'v2: h3 and spaced-uppercase-paragraph chapter boundaries, including cross-reference-only separators; paragraph prose; whitespace normalized; original h3 IDs retained; no frozen identity labels imported.'})
    print('Second collection:', len(records), 'full historical plant chapters')


if __name__ == '__main__':
    main()
