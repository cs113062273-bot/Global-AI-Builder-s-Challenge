"""Same abstracts, same AI readings, two gates: the gate before the applicability check
(reports/local/trace_before_scope.py, a copy of src/agent/trace.py taken on 2026-11-28 before the change)
and the current one as recorded in a panel run.

    .venv/Scripts/python.exe -m benchmark.trace_eval.compare_gate reports/trace_eval/scope_panel.json

For every study the agent read, the old gate is re-applied to the model's raw finding and chosen sentence.
Prints, per claim, the results the old gate would count that the new one sets aside (and why), and the
results the new one counts that the old one did not. Writes <panel>_gate_compare.json next to the panel.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.agent import trace as new  # noqa: E402

HUMAN = {'HUMAN_TRIAL', 'HUMAN_REVIEW', 'HUMAN_OBSERVATIONAL'}
PLANT_NOTES = ('not this plant', 'lists this plant', 'Neither the result sentence')


def load_old():
    spec = importlib.util.spec_from_file_location('trace_before', ROOT / 'reports/local/trace_before_scope.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def abstracts(wanted):
    """Abstracts as the agent read them: the local library, then PubMed records through the cached client."""
    from src.pipeline import Pipeline
    from src.ingestion.pubmed import fetch_records
    p = Pipeline()
    texts = {pid: (p.papermap.get(pid) or {}).get('abstract') for pid in wanted}
    missing = [pid[4:] for pid, text in texts.items() if not text and pid.startswith('PMID')]
    if missing and getattr(p, 'client', None) is not None:
        for row in fetch_records(p.client, missing):
            texts[f"PMID{row['pmid']}"] = row.get('abstract')
    return {k: v for k, v in texts.items() if v}


def main():
    panel_path = Path(sys.argv[1])
    old = load_old()
    data = json.loads(panel_path.read_text(encoding='utf-8'))
    texts = abstracts({s['paper_id'] for row in data['rows'] for s in (row.get('trace') or {}).get('studies') or []})
    out, totals = [], {'studies': 0, 'old_counted': 0, 'new_counted': 0, 'old_only': 0, 'new_only': 0, 'no_abstract': 0}
    for row in data['rows']:
        t = row.get('trace') or {}
        topics = {u['topic']: u for u in t.get('searched_topics') or []}
        claim_rows = {c['key'] for c in row['counted']} | {c['key'] for c in row['set_aside']}
        diff = []
        for s in t.get('studies') or []:
            r = s.get('reading') or {}
            if r.get('by') != 'ai' or s['key'] not in claim_rows | {k for c in t.get('cells', []) for k in c['studies'] if c['topic'] == (t.get('searched_topics') or [{}])[0].get('topic')}:
                continue
            abstract = texts.get(s['paper_id'])
            if not abstract:
                totals['no_abstract'] += 1
                continue
            use = topics.get(s['topic'], {'topic': s['topic']})
            stems = new.outcome_words(use['topic'], use.get('condition_ids'))
            window = new.reading_window(abstract, stems)
            pointer = next((w['id'] for w in window if w['start'] == r.get('quote_start')), -1)
            raw = {'finding': r.get('ai_finding') or r.get('finding'), 'design': r.get('design'), 'sentence_id': pointer}
            study = {**s, 'abstract': abstract, 'window': window}
            before = old.gate_study(study, raw, (s.get('rule_design'), s.get('rule_types') or []), stems, (), None,
                                    purpose=use.get('purpose'), narrow=old.narrow_condition(use['topic']))
            if any(n for n in r.get('gate_notes') or [] if any(p in n for p in PLANT_NOTES)):
                continue  # plant-identity checks are shared by both gates and not re-run here
            counted_old = before['design'] in HUMAN and before['finding'] != 'NOT_REPORTED'
            counted_new = r.get('design') in HUMAN and r.get('finding') != 'NOT_REPORTED'
            totals['studies'] += 1
            totals['old_counted'] += counted_old
            totals['new_counted'] += counted_new
            if counted_old != counted_new or (counted_old and before['finding'] != r.get('finding')):
                diff.append({'key': s['key'], 'title': s['title'][:120], 'old': before['finding'] if counted_old else 'not counted',
                             'new': r.get('finding') if counted_new else 'not counted', 'why_new': [n for n in r.get('gate_notes') or [] if n not in before['gate_notes']]})
                totals['old_only'] += counted_old and not counted_new
                totals['new_only'] += counted_new and not counted_old
        out.append({'id': row['id'], 'text': row['text'], 'agent': row['agent'], 'changes': diff})
        print(f"{row['id']}  {row['text']}")
        for d in diff:
            print(f"   {d['key']} {d['old']:>12} → {d['new']:<12} {d['title'][:70]}")
            for n in d['why_new']:
                print(f"        {n[:150]}")
    print(json.dumps(totals))
    panel_path.with_name(panel_path.stem + '_gate_compare.json').write_text(json.dumps({'totals': totals, 'claims': out}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
