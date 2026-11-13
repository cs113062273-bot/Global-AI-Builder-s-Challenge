"""Rights-filtered Evidence Inference corpus, preserving upstream article splits.

Selection uses article IDs, never class labels or model predictions. The earlier
52 audit cases and every article containing them are excluded from every split.
"""
import csv
import io
import re
import sys
from collections import defaultdict, Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient
from src.ingestion.tls import tls_context

BASE = ROOT / 'benchmark' / 'direction_corpus'


def main():
    cache = ROOT / '.cache' / 'evidence-inference'
    cache.mkdir(parents=True, exist_ok=True)
    raw = {}
    paths = ['annotations/prompts_merged.csv', 'annotations/annotations_merged.csv', 'annotations/README.md', 'LICENSE']
    paths += ['annotations/splits/' + x + '_article_ids.txt' for x in ('train', 'validation', 'test')]
    for name in paths:
        target = cache / name.replace('/', '_')
        existing = cache / name.split('/')[-1]
        if existing.exists() and name.endswith('.csv'):
            target = existing
        if not target.exists():
            with urlopen('https://raw.githubusercontent.com/jayded/evidence-inference/master/' + name, timeout=40, context=tls_context()) as r:
                target.write_bytes(r.read(12_000_000))
        raw[name] = target.read_text(encoding='utf-8')
    excluded_articles = {c['paper']['id'].replace('PMC', '') for f in ('external_clinical_direction.json', 'external_transfer_direction.json') for c in read_json(ROOT / 'benchmark/gold' / f)}
    # Upstream authors flag incorrect/questionable/malformed prompts; exclude all.
    caveat = raw['annotations/README.md'].split('# Caveat:', 1)[-1]
    flagged = set(re.findall(r'\b\d{2,}\b', caveat))
    prompts = {p['PromptID']: p for p in csv.DictReader(io.StringIO(raw['annotations/prompts_merged.csv'])) if p['PMCID'] not in excluded_articles and p['PromptID'] not in flagged}
    annotations = defaultdict(list)
    for a in csv.DictReader(io.StringIO(raw['annotations/annotations_merged.csv'])):
        if a['PromptID'] in prompts and a['Valid Label'].lower() in ('true', '1') and a['Valid Reasoning'].lower() in ('true', '1') and a['Annotations'].strip():
            annotations[a['PromptID']].append(a)
    usable = {pid for pid, rows in annotations.items() if len({r['Label Code'] for r in rows}) == 1 and rows[0]['Label Code'] in ('-1', '0', '1')}
    candidates = {prompts[pid]['PMCID'] for pid in usable}
    splits = {}
    for split, cap in [('train', 650), ('validation', 150), ('test', 200)]:
        ids = set(re.findall(r'\d+', raw['annotations/splits/' + split + '_article_ids.txt'])) & candidates
        splits[split] = sorted(ids, key=lambda x: digest('direction-corpus-v1:' + x))[:cap]
    assert not any(set(splits[a]) & set(splits[b]) for a, b in [('train', 'test'), ('train', 'validation'), ('test', 'validation')])
    client = ScientificClient()
    rights = {}
    all_ids = sorted(set().union(*map(set, splits.values())))
    requests = []
    for start in range(0, len(all_ids), 70):
        group = all_ids[start:start + 70]
        query = ' OR '.join('EXT_ID:PMC' + x for x in group)
        # EPMC's EXT_ID is provider dependent; PMCID is the explicit field.
        query = ' OR '.join('PMCID:PMC' + x for x in group)
        records, meta = client.json('https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + urlencode({'query': query, 'format': 'json', 'resultType': 'core', 'pageSize': 100}))
        requests.append(meta)
        for r in records.get('resultList', {}).get('result', []):
            pmc = r.get('pmcid', '').replace('PMC', '')
            if r.get('license', '').lower().strip() in ('cc by', 'cc-by', 'cc0'):
                rights[pmc] = {'id': r['pmcid'], 'title': r.get('title'), 'authors': r.get('authorString'), 'doi': r.get('doi'), 'licence': r['license'], 'url': 'https://europepmc.org/articles/' + r['pmcid'], 'provenance': meta}
        print(f'Rights checked {min(start + 70, len(all_ids))}/{len(all_ids)}; approved {len(rights)}', flush=True)
    manifest = {'created_at': now(), 'source': 'https://github.com/jayded/evidence-inference', 'selection': 'Upstream article splits; deterministic SHA256 article order with caps train=650/validation=150/test=200; no class-based selection; approved article rights; upstream caveat prompts excluded; all earlier 52 audit-case articles excluded.', 'annotation_licence': 'MIT', 'article_licences': ['CC BY', 'CC0'], 'upstream_files': {p: digest(s) for p, s in raw.items()}, 'excluded_previous_audit_articles': sorted(excluded_articles), 'excluded_upstream_flagged_prompts': sorted(flagged), 'requests': requests, 'splits': {}}
    BASE.mkdir(parents=True, exist_ok=True)
    for split, ids in splits.items():
        selected = set(ids) & set(rights)
        rows = []
        for pid in sorted(usable, key=int):
            p = prompts[pid]
            if p['PMCID'] not in selected:
                continue
            a = max(annotations[pid], key=lambda r: len(r['Annotations']))
            rows.append({'id': 'ei-' + pid, 'paper': rights[p['PMCID']], 'intervention': p['Intervention'], 'comparator': p['Comparator'], 'outcome': p['Outcome'], 'evidence': a['Annotations'], 'label': int(a['Label Code']), 'annotation_count': len(annotations[pid]), 'label_tier': 'EXTERNAL_PUBLISHED_HUMAN_ANNOTATIONS', 'scope': 'Relative outcome direction on supplied annotated evidence; not efficacy, historical identity or end-to-end extraction.'})
        path = BASE / (split + '.json')
        write_json(path, rows)
        manifest['splits'][split] = {'n': len(rows), 'articles': len(selected), 'labels': dict(Counter(r['label'] for r in rows)), 'sha256': digest(path.read_bytes())}
    (BASE / 'UPSTREAM_LICENSE.txt').write_text(raw['LICENSE'], encoding='utf-8', newline='\n')
    write_json(BASE / 'manifest.json', manifest)
    print(manifest['splits'], flush=True)


if __name__ == '__main__':
    main()
