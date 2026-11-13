"""Serve the public UI against an ephemeral QA database, without user records."""
import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ['FOLIATRACE_OFFLINE'] = '1'
os.environ['FOLIATRACE_PUBLIC_CORPUS_ONLY'] = '1'

from src.api import app as module
from src.graph.store import GraphStore
from src.pipeline import Pipeline
import uvicorn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8015)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='foliatrace-interface-review-') as folder:
        review = Pipeline(store=GraphStore(Path(folder) / 'review.sqlite'))
        module.pipeline = lambda: review
        uvicorn.run(module.app, host='127.0.0.1', port=args.port)


if __name__ == '__main__':
    main()
