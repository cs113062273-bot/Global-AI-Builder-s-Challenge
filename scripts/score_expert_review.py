"""Scores a returned expert sheet against the product's sealed answers.

Usage: score_expert_review.py answers.csv "Reviewer name, role". Each CSV row is id,answer. Writes
reports/expert_review.json. Unsure answers are counted and left out of agreement.
"""
import csv
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json, write_json

UNSURE = {'', 'unsure'}


def agreement(pairs):
    n = len(pairs)
    if not n:
        return {'n': 0}
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[k] * right[k] for k in left) / n ** 2
    return {'n': n, 'agreement': round(observed, 3), 'cohen_kappa': round((observed - expected) / (1 - expected), 3) if expected < 1 else None}


def main():
    key = read_json(ROOT / 'benchmark/expert_review/key.json')['key']
    with open(sys.argv[1], newline='', encoding='utf8') as handle:
        answers = {row['id']: row['answer'].strip() for row in csv.DictReader(line for line in handle if not line.startswith('#'))}
    sections = {'S': 'use_statements', 'N': 'plant_identity', 'R': 'study_direction'}
    report = {'created_at': now(), 'reviewer': sys.argv[2], 'tier': 'HUMAN_EXPERT_REVIEW'}
    for prefix, name in sections.items():
        rows = [(i, a) for i, a in answers.items() if i.startswith(prefix) and i in key]
        kept = [(a, str(key[i]).casefold()) for i, a in rows if a.casefold() not in UNSURE]
        report[name] = {**agreement([(a.casefold(), b) for a, b in kept]), 'unsure': len(rows) - len(kept)}
    write_json(ROOT / 'reports/expert_review.json', report)
    print(report)


if __name__ == '__main__':
    main()
