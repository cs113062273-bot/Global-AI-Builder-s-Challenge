"""Explicitly AI-authored source-disjoint discourse challenge audit, not expert gold."""
import sys
from pathlib import Path
from collections import Counter
from sklearn.metrics import f1_score, confusion_matrix, accuracy_score
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.nlp.extract import statement_role


def main():
    path = ROOT / 'benchmark/use_role_audit.json'
    lock = read_json(ROOT / 'benchmark/use_role_audit.lock.json')
    assert digest(path.read_bytes()) == lock['sha256']
    sources = {p['id']: p['title'] + '\n\n' + p['text'] for name in ('passages.json', 'fernie_passages.json') for p in read_json(DATA / name)}
    labels = ['THERAPEUTIC_USE_RECORDED', 'ADVERSE_EFFECT_RECORDED', 'CONTEXT_ONLY_OR_UNCLEAR']
    rows = read_json(path)
    assert not {r['source_id'] for r in rows if r['split'] == 'development'} & {r['source_id'] for r in rows if r['split'] == 'heldout'}
    predictions = []
    for r in rows:
        assert sources[r['source_id']][r['start']:r['end']] == r['text']
        predictions.append({**r, 'predicted_role': statement_role(r['text'])})
    metrics = {}
    for split in ('development', 'heldout'):
        part = [r for r in predictions if r['split'] == split]
        actual, predicted = [r['expected_role'] for r in part], [r['predicted_role'] for r in part]
        metrics[split] = {'n': len(part), 'support': dict(Counter(actual)), 'accuracy': accuracy_score(actual, predicted), 'macro_f1': f1_score(actual, predicted, labels=labels, average='macro', zero_division=0), 'all_use_baseline_macro_f1': f1_score(actual, [labels[0]]*len(actual), labels=labels, average='macro', zero_division=0), 'confusion_matrix': confusion_matrix(actual, predicted, labels=labels).tolist()}
    write_json(ROOT / 'reports/use_role_audit.json', {'created_at': now(), 'tier': 'AI_AUTHORED_CHALLENGE_NOT_EXPERT_GOLD', 'scope': lock['method'] + ' ' + lock.get('post_evaluation_use', ''), 'labels': labels, 'metrics': metrics, 'predictions': predictions, 'annotation_sha256': lock['sha256']})
    print(metrics)


if __name__ == '__main__':
    main()
