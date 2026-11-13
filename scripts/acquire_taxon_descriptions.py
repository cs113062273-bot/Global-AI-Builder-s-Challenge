"""Short modern plant descriptions from English Wikipedia (CC BY-SA 4.0) for the identity matrix."""
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import DATA, read_json, write_json
from src.ingestion.client import ScientificClient

WANTED = re.compile(r'^(description|morphology|characteristics|botany|habitat|distribution|ecology|taxonomy and description|description and ecology|distribution and habitat|habitat and distribution|ecology and habitat)', re.I)


def sections(body):
    """Keep lead and descriptive sections; the rest of an article is about uses and culture."""
    parts = re.split(r'\n={2,}\s*(.+?)\s*={2,}\n', '\n' + body)
    kept = [parts[0].strip()[:900]]
    for title, text in zip(parts[1::2], parts[2::2]):
        if WANTED.match(title.strip()):
            kept.append(text.strip()[:1100])
    return '\n'.join(k for k in kept if k)[:2400]


def main():
    client = ScientificClient(interval=0.05)
    rows = read_json(DATA / 'taxa_core.json')['taxa'] + read_json(DATA / 'taxa.json')
    output = {}
    for taxon in rows:
        if taxon['id'] in output:
            continue
        url = 'https://en.wikipedia.org/w/api.php?' + urlencode({'action': 'query', 'prop': 'extracts', 'explaintext': 1, 'exsectionformat': 'wiki', 'format': 'json', 'redirects': 1, 'titles': taxon['name']})
        body, _ = client.json(url)
        page = next(iter(body['query']['pages'].values()))
        text = page.get('extract')
        if not text:
            continue
        output[taxon['id']] = {'name': taxon['name'], 'title': page['title'], 'url': 'https://en.wikipedia.org/wiki/' + quote(page['title'].replace(' ', '_')), 'licence': 'CC-BY-SA-4.0', 'text': sections(text)}
    write_json(DATA / 'taxon_descriptions.json', {'descriptions': output, 'scope': 'Lead and descriptive sections of English Wikipedia articles, used to compare historical descriptions with modern ones. Attribution and licence are kept per record.'})
    print('Descriptions:', len(output), 'of', len(rows), flush=True)


if __name__ == '__main__':
    main()
