"""Select on validation, evaluate once on disjoint test articles, export local model."""
import sys
import json
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joblib
import numpy as np
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from src.common import ROOT, now, read_json, write_json, digest
from src.evidence.outcome_model import make_model, model_input
from src.evidence.direction import outcome_direction


def score(expected, actual):
    answered = [i for i, x in enumerate(actual) if x != 99]
    return {'n': len(expected), 'accuracy': float(accuracy_score(expected, actual)), 'accuracy_when_answered': float(accuracy_score([expected[i] for i in answered], [actual[i] for i in answered])) if answered else None, 'macro_f1': float(f1_score(expected, actual, labels=[-1, 0, 1], average='macro', zero_division=0)), 'labels': [-1, 0, 1, 99], 'confusion_matrix': confusion_matrix(expected, actual, labels=[-1, 0, 1, 99]).tolist(), 'coverage': len(answered) / len(actual)}


def main():
    base = ROOT / 'benchmark/direction_corpus'
    manifest = read_json(base / 'manifest.json')
    data = {s: read_json(base / (s + '.json')) for s in ('train', 'validation', 'test')}
    for s, rows in data.items():
        if digest((base / (s + '.json')).read_bytes()) != manifest['splits'][s]['sha256']:
            raise ValueError('Corpus changed after acquisition: ' + s)
        if len(rows) < 20:
            raise ValueError('Too few examples for ' + s)
    papers = {s: {r['paper']['id'] for r in rows} for s, rows in data.items()}
    assert not (papers['train'] & papers['test'] or papers['validation'] & papers['test'] or papers['train'] & papers['validation'])
    x = {s: [model_input(r['evidence'], r['outcome'], r['intervention'], r['comparator']) for r in rows] for s, rows in data.items()}
    y = {s: [r['label'] for r in rows] for s, rows in data.items()}
    models, development = {}, {}
    for chars, c in [(False, 1.0), (True, 0.5), (True, 2.0), (True, 8.0)]:
        name = ('word_char' if chars else 'word') + '_C' + str(c)
        model = make_model(c, characters=chars)
        model.fit(x['train'], y['train'])
        models[name] = model
        development[name] = score(y['validation'], model.predict(x['validation']).tolist())
        print(name, 'validation', development[name]['macro_f1'], flush=True)
    selected = max(development, key=lambda k: (development[k]['macro_f1'], development[k]['accuracy']))
    actual = models[selected].predict(x['test']).tolist()
    baseline = [outcome_direction(r['evidence'], r['outcome'], aware=True)['code'] for r in data['test']]
    baseline = [99 if v is None else v for v in baseline]
    majority = Counter(y['train']).most_common(1)[0][0]
    results = {'selected_supervised': score(y['test'], actual), 'lexical_outcome_aware': score(y['test'], baseline), 'train_majority': score(y['test'], [majority] * len(actual))}
    lexical_answered = [i for i, value in enumerate(baseline) if value != 99]
    shared_subset = {'n': len(lexical_answered), 'supervised_accuracy': float(accuracy_score([y['test'][i] for i in lexical_answered], [actual[i] for i in lexical_answered])), 'lexical_accuracy': float(accuracy_score([y['test'][i] for i in lexical_answered], [baseline[i] for i in lexical_answered])), 'scope': 'Both methods compared only where lexical rules emit a label. Different coverage/precision trade-offs must remain visible.'}
    # Paired article bootstrap: repeat entire article groups, not independent prompts.
    rng = np.random.default_rng(20261021)
    groups = sorted(papers['test'])
    indices = {g: [i for i, r in enumerate(data['test']) if r['paper']['id'] == g] for g in groups}
    deltas = []
    for _ in range(1000):
        ii = [i for g in rng.choice(groups, size=len(groups), replace=True) for i in indices[g]]
        yy = [y['test'][i] for i in ii]
        deltas.append(f1_score(yy, [actual[i] for i in ii], labels=[-1, 0, 1], average='macro', zero_division=0) - f1_score(yy, [baseline[i] for i in ii], labels=[-1, 0, 1], average='macro', zero_division=0))
    path = ROOT / '.cache/outcome_model.joblib'
    path.parent.mkdir(exist_ok=True)
    joblib.dump(models[selected], path)
    report = {'created_at': now(), 'scope': 'Outcome direction on supplied human-selected evidence with explicit intervention, comparator and outcome. Not historical identity, abstract extraction, clinical benefit or therapeutic efficacy.', 'label_tier': 'EXTERNAL_PUBLISHED_HUMAN_ANNOTATIONS', 'split': 'Upstream article-disjoint train/validation/test; all earlier audit articles excluded. Selection uses validation only; no test-driven parameter changes.', 'corpus_sha256': digest((base / 'manifest.json').read_bytes()), 'selected_method': selected, 'selection_metric': 'Validation macro-F1, accuracy tie-break', 'development': development, 'test': results, 'test_articles': len(groups), 'delta_macro_f1_vs_lexical_article_bootstrap_95': [float(np.quantile(deltas, .025)), float(np.quantile(deltas, .975))], 'model_sha256': digest(path.read_bytes()), 'model_bytes': path.stat().st_size, 'limitations': ['Three-way prediction always emits a direction; no calibrated confidence or clinical reliability guarantee.', 'Published annotations contain residual noise; unanimous available labels and author caveat exclusions do not remove all errors.', 'Rights filtering and article caps change the original task distribution.', 'These prompts/spans are supplied by annotators; performance does not measure retrieving or extracting the right span from a whole abstract.']}
    report['both_answered_subset'] = shared_subset
    write_json(ROOT / 'reports/outcome_model.json', report)
    write_json(ROOT / 'reports/outcome_predictions.json', [{'id': r['id'], 'paper_id': r['paper']['id'], 'expected': r['label'], 'predicted': int(a), 'lexical': b} for r, a, b in zip(data['test'], actual, baseline)])
    print(json.dumps({'selected': selected, 'test': results, 'delta_ci': report['delta_macro_f1_vs_lexical_article_bootstrap_95']}, indent=2))


if __name__ == '__main__':
    main()
