"""Acquire attributable CC BY JATS Methods and abstract Results for selected papers."""
import argparse
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient


def text(element):
    return ' '.join(''.join(element.itertext()).split()) if element is not None else ''


def acquire(pmcid, client, methods_sections=None):
    url = f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML'
    body, metadata = client.get(url)
    root = ET.fromstring(body)
    ids = {text(e).upper().removeprefix('PMC') for e in root.findall('.//article-id') if e.get('pub-id-type') in ('pmc', 'pmcid')}
    if pmcid.removeprefix('PMC') not in ids:
        raise ValueError('Full-text identifier does not match requested paper: ' + pmcid)
    rights = ' '.join(ET.tostring(e, encoding='unicode') for e in root.findall('.//permissions/license'))
    licence = re.search(r'https?://creativecommons\.org/licenses/by/([\d.]+)/?', rights)
    if not licence:
        raise ValueError('Only explicit CC BY full-text licences are imported: ' + pmcid)
    licence_url = licence.group().rstrip('/') + '/'
    title = text(root.find('.//article-title'))
    paragraphs, table_references = [], {}

    def append_table(child, path):
        caption = text(child.find('caption'))
        headers = [text(cell) for row in child.findall('.//thead/tr') for cell in row if cell.tag in ('th', 'td')]
        if not re.search(r'mouthwash|intervention|treatment|formulation', caption, re.I):
            return
        rows, value = [], caption + '\n' + ' | '.join(headers)
        for row in child.findall('.//tbody/tr'):
            cells = [text(cell) for cell in row if cell.tag in ('td', 'th')]
            if not cells:
                continue
            row_text = ' | '.join(cells)
            start = len(value) + 1
            value += '\n' + row_text
            rows.append({'cells': cells, 'text': row_text, 'start': start, 'end': len(value)})
        if not rows:
            return
        table_id = child.get('id')
        if not table_id:
            raise ValueError('Methods table has no source anchor: ' + pmcid)
        identifier = f'fulltext:{pmcid}:methods-table:{table_id}'
        if any(p['id'] == identifier for p in paragraphs):
            return
        paragraphs.append({
            'id': identifier, 'paper_id': pmcid,
            'source_kind': 'FULL_TEXT_METHODS_TABLE', 'reading_role': 'INTERVENTION_FORMULATIONS',
            'section': ' / '.join((*path, text(child.find('label')), caption)),
            'referenced_from_methods_section': ' / '.join(path),
            'text': value, 'text_sha256': digest(value), 'headers': headers, 'rows': rows,
            'text_format': 'TABLE_CELLS_TRANSCRIBED_WITH_PIPE_SEPARATORS; offsets refer to this transcription, not source prose',
            'url': f'https://europepmc.org/articles/{pmcid}#{table_id}',
            'licence': 'CC BY ' + licence.group(1), 'licence_url': licence_url,
            'document_sha256': metadata['sha256'],
        })

    def walk(section, path=(), methods=False, anchor=''):
        if section.tag == 'sec':
            heading = text(section.find('title'))
            path = (*path, heading) if heading else path
            methods = methods or bool(re.search(r'\bmethods\b', heading, re.I))
            anchor = section.get('id') or anchor
        for child in section:
            if child.tag == 'sec':
                walk(child, path, methods, anchor)
            elif child.tag == 'p' and methods and text(child):
                for reference in child.findall('.//xref'):
                    if reference.get('ref-type') == 'table':
                        for identifier in reference.get('rid', '').split():
                            table_references[identifier] = path
                value = text(child)
                paragraphs.append({
                    'id': f'fulltext:{pmcid}:methods:{len(paragraphs)}', 'paper_id': pmcid,
                    'source_kind': 'FULL_TEXT_METHODS', 'section': ' / '.join(path),
                    'text': value, 'text_sha256': digest(value),
                    'url': f'https://europepmc.org/articles/{pmcid}' + ('#' + anchor if anchor else ''),
                    'licence': 'CC BY ' + licence.group(1), 'licence_url': licence_url,
                    'document_sha256': metadata['sha256'],
                })
            elif child.tag == 'table-wrap' and methods:
                append_table(child, path)

    article_body = root.find('body')
    if article_body is None:
        raise ValueError('No article body: ' + pmcid)
    walk(article_body)
    for table in root.findall('.//table-wrap'):
        if table.get('id') in table_references:
            append_table(table, table_references[table.get('id')])
    if not paragraphs:
        raise ValueError('No explicitly headed Methods section: ' + pmcid)
    results = []
    for abstract in root.findall('.//article-meta/abstract'):
        if abstract.get('{http://www.w3.org/XML/1998/namespace}lang', 'en') != 'en':
            continue
        for section in abstract.iter('sec'):
            heading = text(section.find('title'))
            if heading.casefold() != 'results' and section.get('sec-type') != 'results':
                continue
            for paragraph in section.findall('p'):
                value = text(paragraph)
                if not value:
                    continue
                results.append({
                    'id': f'fulltext:{pmcid}:abstract-results:{len(results)}', 'paper_id': pmcid,
                    'source_kind': 'JATS_ABSTRACT_RESULTS', 'section': 'Abstract / Results',
                    'text': value, 'text_sha256': digest(value),
                    'url': f'https://europepmc.org/articles/{pmcid}' + ('#' + section.get('id') if section.get('id') else ''),
                    'licence': 'CC BY ' + licence.group(1), 'licence_url': licence_url,
                    'document_sha256': metadata['sha256'],
                    'scope': 'Author-reported Results paragraph for the study intervention and population; no inferred condition-specific direction or causal effect.',
                })
    if not results:
        # Some JATS abstracts put explicit numbered headings inside one paragraph.
        # Import only the bounded Results segment; never infer a missing section.
        for abstract in root.findall('.//article-meta/abstract'):
            if abstract.get('{http://www.w3.org/XML/1998/namespace}lang', 'en') != 'en':
                continue
            for paragraph in abstract.findall('p'):
                original = text(paragraph)
                match = re.search(r'\(\d+\)\s*Results[.:]\s*(.+?)(?=\(\d+\)\s*(?:Discussion|Conclusions?)[.:])', original, re.I)
                if not match:
                    continue
                value = match.group(1).strip()
                results.append({
                    'id': f'fulltext:{pmcid}:abstract-results:{len(results)}', 'paper_id': pmcid,
                    'source_kind': 'JATS_ABSTRACT_RESULTS', 'section': 'Abstract / explicitly numbered Results',
                    'text': value, 'text_sha256': digest(value), 'url': f'https://europepmc.org/articles/{pmcid}',
                    'licence': 'CC BY ' + licence.group(1), 'licence_url': licence_url,
                    'document_sha256': metadata['sha256'],
                    'extraction': 'EXPLICIT_NUMBERED_RESULTS_HEADING_WITHIN_JATS_ABSTRACT_PARAGRAPH',
                    'scope': 'Author-reported Results for the study intervention and population; no inferred condition-specific direction or causal effect.',
                })
    if methods_sections:
        paragraphs = [context for context in paragraphs if any(section.casefold() in context['section'].casefold() for section in methods_sections)]
        if not paragraphs:
            raise ValueError('No Methods excerpts match the requested sections: ' + pmcid)
    return {'paper_id': pmcid, 'title': title, 'provenance': metadata,
            'licence': 'CC BY ' + licence.group(1), 'licence_url': licence_url,
            'extraction': 'JATS_METHODS_PARAGRAPHS_REFERENCED_FORMULATION_TABLES_AND_EXPLICIT_ABSTRACT_RESULTS; source-local offsets',
            'selected_methods_sections': methods_sections or ['All Methods sections'],
            'contexts': paragraphs, 'reported_results': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pmcid', action='append')
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--methods-section', action='append', help='Keep only Methods paths containing this heading; repeat to select multiple sections')
    args = parser.parse_args()
    path = ROOT / 'data/demo/study_methods.json'
    dataset = read_json(path) if path.exists() else {'schema_version': '1.0', 'papers': {}}
    client = ScientificClient(offline=args.offline)
    for pmcid in args.pmcid or ['PMC13013221']:
        if not re.fullmatch(r'PMC\d+', pmcid):
            raise ValueError('Expected PMCID')
        record = acquire(pmcid, client, args.methods_section)
        dataset['papers'][pmcid] = record
        print(f"{pmcid}: {len(record['contexts'])} Methods excerpts (paragraphs/tables) and {len(record['reported_results'])} abstract Results excerpts; {record['licence']}")
    dataset['generated_at'] = now()
    write_json(path, dataset)
    write_json(ROOT / 'data/study_methods.lock.json', {
        'schema_version': '1.0', 'path': 'data/demo/study_methods.json',
        'sha256': digest(path.read_bytes()), 'paper_ids': sorted(dataset['papers']),
        'scope': 'Selected licensed Methods paragraphs/formulation-table rows and explicitly headed abstract Results; not systematic full-text coverage',
    })


if __name__ == '__main__':
    main()
