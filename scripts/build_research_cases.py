"""Generate inspectable hero-case hand-offs using the real pipeline and isolated state."""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, write_json, now, digest
from src.pipeline import Pipeline
from src.graph.store import GraphStore
from src.evidence.brief import research_brief, brief_markdown


def main():
    output = ROOT / 'reports' / 'research_cases'
    output.mkdir(parents=True, exist_ok=True)
    cases = []
    with tempfile.TemporaryDirectory(prefix='foliatrace-cases-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'cases.sqlite'))
        for title, slug in [('MINT.', 'mint'), ('CAMOMILE.', 'camomile'), ('FEVERFEW OR FEATHERFEW.', 'feverfew'), ('THYME.', 'thyme')]:
            passage = next(x for x in p.passages if x['title'] == title)
            result = p.analyze(title + '\n\n' + passage['text'], source={k: v for k, v in passage.items() if k != 'text'}, method='bm25', persist=False)
            brief = research_brief(result)
            content = brief_markdown(brief)
            (output / f'{slug}.md').write_text(content, encoding='utf-8', newline='\n')
            write_json(output / f'{slug}.json', brief)
            cases.append({'case': slug, 'source_id': passage['id'], 'run_id': result['run_id'], 'markdown_sha256': digest(content), 'names': len(brief['names']), 'evidence_records': len(result['evidence'])})
        write_json(output / 'manifest.json', {'created_at': now(), 'code_fingerprint': p.code_fingerprint, 'snapshot_sha256': p.snapshot, 'method': 'bm25', 'scope': 'Generated source-backed research task hand-offs, not human user-study results or independent historical validation.', 'cases': cases})
    print('Generated four source-backed research briefs in reports/research_cases')


if __name__ == '__main__':
    main()
