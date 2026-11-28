"""Run Evidence Trace end to end on the NCCIH reference panel and score it with the frozen rules.

    .venv/Scripts/python.exe -m benchmark.trace_eval.run_reference [--no-ai] [--external]

Needs the app on http://127.0.0.1:8010 (and the local reader for the AI run). Each claim is traced
fresh. Output: reports/trace_eval/reference_nccih[_no_ai].json, with the full trace of every claim.
"""
from __future__ import annotations

import statistics
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from public_source import public_events  # noqa: E402  (abstracts are not republished)
API = 'http://127.0.0.1:8010/api/trace'
CLASS = {'human_benefit': 'benefit', 'human_mixed': 'mixed', 'human_no_benefit': 'no_benefit'}
RANK = {'benefit': 3, 'mixed': 2, 'no_benefit': 1, 'none': 0}


def trace(text, use_ai):
    request = urllib.request.Request(API, data=json.dumps({'text': text, 'fresh': True, 'use_ai': use_ai}).encode(),
                                     headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=1200) as response:
        events = [json.loads(line) for line in response if line.strip()]
    return events[-1]['trace'] if events and events[-1]['type'] == 'result' else None


def agent_class(t, claim):
    names = claim['species'].split('|')   # accepted name | synonym used by the snapshot
    cells = [c for c in t.get('cells', []) if any(c['species'] == n or (' ' not in n and c['species'].split()[0] == n) for n in names)]
    if not cells:
        return 'none', None, []
    # Only the claim's own use counts (the first use the reader found; a split use keeps its parts). A cell
    # for another use the reader picked up cannot score the claim.
    own = (t.get('searched_topics') or [{}])[0].get('topic')
    cells = [c for c in cells if c['topic'] == own] or cells
    best = max(cells, key=lambda c: RANK[CLASS.get(c['level'], 'none')])
    return CLASS.get(best['level'], 'none'), best['species'], [(c['species'], c['topic'], c['level']) for c in cells]


def score(reference, got):
    if got == 'none':
        return 'miss'
    if reference == 'supported':
        return 'agree' if got in ('benefit', 'mixed') else 'underclaim'
    if reference == 'inconsistent':
        return 'agree' if got == 'mixed' else 'partial'
    return 'agree' if got in ('no_benefit', 'mixed') else 'overclaim'


STRICT = {'supported': 'benefit', 'inconsistent': 'mixed', 'not_supported': 'no_benefit'}


def strict(reference, got):
    """Sensitivity check, not the frozen rule: the agent's class must equal the reference class one to one."""
    return 'miss' if got == 'none' else 'match' if STRICT[reference] == got else 'differ'


def main():
    use_ai = '--no-ai' not in sys.argv
    external = '--external' in sys.argv
    panel = json.loads((ROOT / 'benchmark/trace_eval' / ('reference_claims_external.json' if external else 'reference_claims.json')).read_text(encoding='utf-8'))
    out = ROOT / 'reports/trace_eval' / (('reference_external' if external else 'reference_nccih') + ('' if use_ai else '_no_ai') + '.json')
    # --ids R01,R02 re-runs only those claims and keeps the other rows of the last run.
    ids = set(sys.argv[sys.argv.index('--ids') + 1].split(',')) if '--ids' in sys.argv else None
    rows = [r for r in json.loads(out.read_text(encoding='utf-8'))['rows'] if r['id'] not in ids] if ids and out.exists() else []
    for claim in panel['claims']:
        if ids and claim['id'] not in ids:
            continue
        started = time.monotonic()
        t = trace(claim['text'], use_ai)
        got, species, cells = agent_class(t or {}, claim)
        outcome = score(claim['reference'], got)
        rows.append({**claim, 'agent': got, 'species_traced': species, 'cells': cells, 'outcome': outcome, 'strict': strict(claim['reference'], got),
                     'seconds': round(time.monotonic() - started, 1),
                     'pubmed_lookups': (t or {}).get('pubmed_lookups'), 'verdict': (t or {}).get('verdict'),
                     'trace': public_events([{'trace': t}])[0]['trace'] if t else None})
        print(f"{claim['id']} {claim['reference']:>13} → {got:<10} {outcome:<10} {rows[-1]['seconds']:>6}s  {cells}", flush=True)
    order = {c['id']: i for i, c in enumerate(panel['claims'])}
    rows.sort(key=lambda r: order[r['id']])
    counts = {k: sum(r['outcome'] == k for r in rows) for k in ('agree', 'partial', 'overclaim', 'underclaim', 'miss')}
    summary = {'claims': len(rows), 'mode': 'qwen3-4b + rules' if use_ai else 'rules only (AI reader off)', **counts,
               'strict_match': sum(r['strict'] == 'match' for r in rows),
               'run_at': time.strftime('%Y-%m-%d %H:%M'), 'median_seconds': round(statistics.median(r['seconds'] for r in rows), 1)}
    out.write_text(json.dumps({'summary': summary, 'panel': {k: panel[k] for k in ('description', 'reference', 'classes', 'scoring')}, 'rows': rows},
                              ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
