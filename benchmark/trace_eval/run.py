"""Evaluate Evidence Trace step 1 (reading the claim): rules only vs AI + rules.

Usage (app on :8010 and the Qwen reader on :8011 running):
    .venv/Scripts/python.exe -m benchmark.trace_eval.run

Both modes call the agent's own step-1 code through POST /api/trace/read; the only
difference is use_ai. Writes reports/trace_eval/claims_step1.json. The gold labels
in claims.json were written by hand before this script was first run.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
API = 'http://127.0.0.1:8010'


def matches(topic, accepted):
    t = topic.casefold()
    return any(a in t or (len(t) >= 4 and t in a) for a in accepted)


def score(predicted, gold_uses, not_searched):
    hit = [any(matches(p, g) for p in predicted) for g in gold_uses]
    correct = [p for p in predicted if any(matches(p, g) for g in gold_uses)]
    leaked = [p for p in predicted if any(matches(p, g) for g in not_searched) and not any(matches(p, g) for g in gold_uses)]
    return {'predicted': predicted, 'recall_hits': sum(hit), 'gold': len(gold_uses), 'correct': len(correct),
            'extra': len(predicted) - len(correct), 'searched_denied_or_question': leaked}


def main():
    import sys
    name = sys.argv[1] if len(sys.argv) > 1 else 'claims'
    gold = json.loads((ROOT / f'benchmark/trace_eval/{name}.json').read_text(encoding='utf-8'))
    rows = []
    with httpx.Client(timeout=600, trust_env=False) as client:
        for claim in gold['claims']:
            result = {}
            for mode, use_ai in (('rules', False), ('ai_plus_rules', True)):
                started = time.monotonic()
                read = client.post(API + '/api/trace/read', json={'text': claim['text'], 'use_ai': use_ai}).json()
                labels = [n['label'].casefold() for n in read['names']]
                result[mode] = {**score(read['uses'], claim['uses'], claim['not_searched']),
                                'plant_found': any(claim['plant'] in l or l in claim['plant'] for l in labels),
                                'names': read['names'], 'not_searched_reported': read['not_searched'],
                                'ai': read['ai'], 'seconds': round(time.monotonic() - started, 1)}
            rows.append({'id': claim['id'], 'text': claim['text'], 'plant_expected': claim['plant'], **result})
            print(claim['id'], result['rules']['predicted'], '|', result['ai_plus_rules']['predicted'],
                  '| plant', result['ai_plus_rules']['plant_found'], flush=True)

    def total(mode):
        valid = [r[mode] for r in rows]
        gold_n = sum(r['gold'] for r in valid)
        hits = sum(r['recall_hits'] for r in valid)
        predicted = sum(len(r['predicted']) for r in valid)
        correct = sum(r['correct'] for r in valid)
        return {'gold_uses': gold_n, 'found': hits, 'recall': round(hits / gold_n, 3) if gold_n else None,
                'predicted': predicted, 'precision': round(correct / predicted, 3) if predicted else None,
                'denied_or_question_uses_searched': sum(len(r['searched_denied_or_question']) for r in valid),
                'plant_name_found': sum(r['plant_found'] for r in valid),
                'claims_fully_correct': sum(r['recall_hits'] == r['gold'] and r['extra'] == 0 and not r['searched_denied_or_question'] and r['plant_found'] for r in valid)}

    summary = {'claims': len(rows), 'rules_only': total('rules'), 'ai_plus_rules': total('ai_plus_rules'),
               'median_seconds_ai': sorted(r['ai_plus_rules']['seconds'] for r in rows)[len(rows) // 2]}
    out = ROOT / f'reports/trace_eval/{name}_step1.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'version': gold['version'], 'run_at': time.strftime('%Y-%m-%d %H:%M'), 'summary': summary, 'rows': rows}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
