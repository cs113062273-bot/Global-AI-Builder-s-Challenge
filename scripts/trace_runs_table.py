"""Rewrite the run table in reports/trace_2026-11-25/README.md from the recorded NDJSON streams,
so the table always describes the files next to it."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/trace_2026-11-25'
SHORT = {'human_benefit': 'benefit', 'human_mixed': 'mixed', 'human_no_benefit': 'no benefit', 'lab_only': 'lab only',
         'no_answer': 'no result', 'not_studied': 'not studied', 'unread': 'not classified'}


def abbreviate(name):
    parts = name.split()
    return f'{parts[0][0]}. {" ".join(parts[1:])}' if len(parts) > 1 else name


def row(path):
    trace = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()][-1]['trace']
    names = '; '.join(f"{i['label']}: {', '.join(s['name'] for s in i['species'])}" for i in trace.get('identities') or [])
    grid = '; '.join(f"{abbreviate(c['species'])} × {c['topic']}: {SHORT[c['level']]}" + (' (shared)' if c.get('pooled') else '')
                     for c in trace['cells'])
    searched = [c for c in trace['cells'] if (c.get('challenge') or {}).get('searched')]
    found = [c for c in searched if c['challenge'].get('found')]
    verdict = trace['verdict']
    lookups = trace.get('pubmed_lookups') or []
    return (f"| {path.stem} | {round(trace.get('elapsed_seconds') or 0)} | {names} | {grid} | {len(searched)} ({len(found)}) | "
            f"{verdict.get('by')}: {len(verdict.get('sentences') or [])} / {len(verdict.get('rejected') or [])} | "
            f"{len(lookups)} (+{sum(x.get('added') or 0 for x in lookups)}) |")


def main():
    readme = OUT / 'README.md'
    text = readme.read_text(encoding='utf-8')
    header = ('| Run | Seconds | Species traced | Grid | Challenged cells (contrary study read) | '
              'Answer: sentences passed / blocked | PubMed lookups (+abstracts) |\n|---|---|---|---|---|---|---|\n')
    table = header + '\n'.join(row(p) for p in sorted(OUT.glob('*.ndjson'))) + '\n'
    text = re.sub(r'\| Run \| Seconds.*?(?=\n\n|\Z)', table.rstrip('\n'), text, flags=re.S)
    readme.write_text(text.rstrip('\n') + '\n', encoding='utf-8')
    print(table)


if __name__ == '__main__':
    main()
