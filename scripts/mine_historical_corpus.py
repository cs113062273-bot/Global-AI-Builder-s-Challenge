"""Build a source-attributed, browsable corpus of traditional-use records offline."""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, write_json, read_json
from src.pipeline import Pipeline
from src.graph.store import GraphStore
from src.nlp.corpus import mine_corpus


def main():
    with tempfile.TemporaryDirectory(prefix='foliatrace-corpus-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'corpus.sqlite'))
        path = ROOT / 'reports/corpus_mining.json'
        result = mine_corpus(p, previous=read_json(path) if path.exists() else None)
        write_json(path, result)
        print('Mined', len(result['records']), 'source-attested use records across', result['collections'], flush=True)


if __name__ == '__main__':
    main()
