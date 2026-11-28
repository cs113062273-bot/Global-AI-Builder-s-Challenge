"""Run Evidence Trace on the applicability panel (preparation, route, population, cause).

    .venv/Scripts/python.exe -m benchmark.trace_eval.run_scope [--ids C01,N07] [--out name] [--baseline]

Needs the app on http://127.0.0.1:8010 with the local reader. Each claim is traced fresh. Output:
reports/trace_eval/scope_panel[_name].json with every counted and set-aside study, so each counted result
can be checked by hand against its abstract. Hand checks live in benchmark/trace_eval/scope_checks.json
and are applied by --score.
"""
from __future__ import annotations

import re
import statistics
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from public_source import public_events  # noqa: E402
from benchmark.trace_eval.run_reference import trace, CLASS  # noqa: E402

HUMAN = {'HUMAN_TRIAL', 'HUMAN_REVIEW', 'HUMAN_OBSERVATIONAL'}


def claim_cells(t, claim):
    names = claim['species'].split('|')
    cells = [c for c in t.get('cells', []) if any(c['species'] == n or (' ' not in n and c['species'].split()[0] == n) for n in names)]
    # The claim names one use; a split use keeps every part. Other uses the reader found are ignored.
    first = (t.get('searched_topics') or [{}])[0].get('topic')
    return [c for c in cells if c['topic'] == first]


def summarize(t, claim):
    cells = claim_cells(t or {}, claim)
    by_key = {s['key']: s for s in (t or {}).get('studies', [])}
    rank = {'benefit': 3, 'mixed': 2, 'no_benefit': 1, 'none': 0}
    best = max((CLASS.get(c['level'], 'none') for c in cells), key=rank.get, default='none')
    counted, aside = [], []
    for c in cells:
        for k in c['studies']:
            s = by_key[k]
            r = s.get('reading') or {}
            row = {'key': k, 'cell': c['key'], 'species': s['species'], 'title': s['title'], 'year': s.get('year'), 'url': s.get('url'),
                   'design': r.get('design'), 'finding': r.get('finding'), 'ai_finding': r.get('ai_finding'), 'scope': r.get('scope'),
                   'scope_note': r.get('scope_note'), 'quote': r.get('quote'), 'gate_notes': r.get('gate_notes'), 'challenge': bool(s.get('challenge'))}
            if r.get('design') in HUMAN and r.get('finding') not in (None, 'NOT_REPORTED'):
                counted.append(row)
            elif r.get('scope') in ('other', 'unstated', 'pooled') or any('→ not counted' in n for n in r.get('gate_notes') or []):
                aside.append(row)
    ident = next((i for i in (t or {}).get('identities') or [] if any(s['taxon_id'] in {c['taxon_id'] for c in cells} for s in i['species'])), {})
    return {'agent': best, 'cells': [(c['species'], c['topic'], c['level']) for c in cells], 'claim_scope': ident.get('scope'),
            'counted': counted, 'set_aside': aside, 'verdict': (t or {}).get('verdict')}


def score(rows, checks):
    out = {}
    # Every counted study needs a hand judgement keyed by PMID: "ok: why" or "bad: why". A study without one is
    # unchecked, and a claim with an unchecked study does not pass: a missing judgement is never read as correct.
    for group in ('regression', 'holdout', 'holdout2', 'paraphrase', 'codex4', 'codex6'):
        mine = [r for r in rows if r['group'] == group]
        if not mine:
            continue
        passed = misattributed = unchecked_claims = 0
        for r in mine:
            judged = {k: v for k, v in checks.get(r['id'], {}).items()
                      if isinstance(v, str) and re.match(r'(?:ok|bad): \S.{9,}', v)}
            pmid = lambda c: (c.get('url') or '').rstrip('/').rsplit('/', 1)[-1]
            bad = [c['key'] for c in r['counted'] if judged.get(pmid(c), '').startswith('bad')]
            unchecked = [c['key'] for c in r['counted'] if not judged.get(pmid(c))]
            applicable = [c for c in r['counted'] if judged.get(pmid(c), '').startswith('ok')]
            ok = bool(not bad and not unchecked and r['agent'] in r['accept'] and (not r['answerable'] or applicable))
            r['misattributed'], r['unchecked'], r['pass'] = bad, unchecked, ok
            passed += ok
            misattributed += bool(bad)
            unchecked_claims += bool(unchecked)
        out[group] = {'claims': len(mine), 'pass': passed, 'claims_with_misattribution': misattributed, 'claims_unchecked': unchecked_claims}
    for r in rows:
        if r.get('restates'):
            base = next((x for x in rows if x['id'] == r['restates']), None)
            r['same_as_restated'] = bool(base) and base['agent'] == r['agent']
    if any(r.get('restates') for r in rows):
        out['paraphrase']['same_class_as_original'] = sum(bool(r.get('same_as_restated')) for r in rows if r.get('restates'))
    return out


def main():
    args = sys.argv[1:]
    panel = json.loads((ROOT / 'benchmark/trace_eval/scope_claims.json').read_text(encoding='utf-8'))
    name = args[args.index('--out') + 1] if '--out' in args else ''
    out = ROOT / 'reports/trace_eval' / (f'scope_panel_{name}.json' if name else 'scope_panel.json')
    if '--score' in args:
        data = json.loads(out.read_text(encoding='utf-8'))
        checks = json.loads((ROOT / 'benchmark/trace_eval' / (f'scope_checks_{name}.json' if name else 'scope_checks.json')).read_text(encoding='utf-8'))['checks']
        data['summary'] = {**data.get('summary', {}), **score(data['rows'], checks)}
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
        print(json.dumps(data['summary'], indent=1))
        return
    ids = set(args[args.index('--ids') + 1].split(',')) if '--ids' in args else None
    rows = []
    if out.exists() and ids:
        rows = [r for r in json.loads(out.read_text(encoding='utf-8'))['rows'] if r['id'] not in ids]
    for claim in panel['claims']:
        if ids and claim['id'] not in ids:
            continue
        started = time.monotonic()
        t = trace(claim['text'], True)
        row = {**claim, **summarize(t, claim), 'seconds': round(time.monotonic() - started, 1),
               'trace': public_events([{'trace': t}])[0]['trace'] if t else None}
        rows.append(row)
        print(f"{claim['id']} → {row['agent']:<10} {row['seconds']:>6}s  counted {len(row['counted'])} · set aside {len(row['set_aside'])} · {row['cells']}", flush=True)
        for c in row['counted']:
            print(f"    + {c['key']} {c['finding']:<11} {c['scope'] or '-':<8} {c['title'][:90]}", flush=True)
            print(f"        “{(c['quote'] or '')[:220]}”", flush=True)
        for c in row['set_aside']:
            print(f"    - {c['key']} {c['scope'] or '-':<8} {c['title'][:80]} :: {(c['scope_note'] or (c['gate_notes'] or [''])[-1])[:120]}", flush=True)
        print(f"    headline: {(row['verdict'] or {}).get('headline')}", flush=True)
    order = {c['id']: i for i, c in enumerate(panel['claims'])}
    rows.sort(key=lambda r: order[r['id']])
    summary = {'claims': len(rows), 'run_at': time.strftime('%Y-%m-%d %H:%M'), 'median_seconds': round(statistics.median(r['seconds'] for r in rows), 1) if rows else None}
    out.write_text(json.dumps({'summary': summary, 'panel': {k: panel[k] for k in ('description', 'rules', 'groups')}, 'rows': rows},
                              ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
