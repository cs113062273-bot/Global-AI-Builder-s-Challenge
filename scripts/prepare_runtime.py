"""Prepare the actual research configuration; no paid service or private data."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--lightweight', action='store_true', help='Skip retrieval-model downloads; existing models remain available')
    args = parser.parse_args()
    def run(script):
        subprocess.run([sys.executable, str(ROOT / 'scripts' / script)], cwd=ROOT, check=True)
    if not all((ROOT / '.cache' / name).exists() for name in ('study_model.joblib', 'outcome_model.joblib')):
        print('Preparing local study/outcome proposals from bundled training data (CPU, no network).', flush=True)
        run('build_index.py')
    if not args.lightweight:
        for folder, script in [('minilm', 'setup_model.py'), ('reranker', 'setup_reranker.py')]:
            lock_path = ROOT / 'data' / ('models.lock.json' if folder == 'minilm' else 'reranker.lock.json')
            lock = json.loads(lock_path.read_text(encoding='utf8'))
            if all((ROOT / 'models' / folder / entry['local']).is_file() and hashlib.sha256((ROOT / 'models' / folder / entry['local']).read_bytes()).hexdigest() == entry['sha256'] for entry in lock['files']):
                print(folder + ': pinned artifacts verified.', flush=True)
                continue
            if args.offline:
                print(f'{folder}: pinned artifacts missing or invalid; unavailable offline. Keyword analysis and local study proposals remain usable; rerun online for AI search.', flush=True)
                continue
            run(script)
    print('Runtime prepared. The product reports installed AI and actual abstract coverage.', flush=True)


if __name__ == '__main__':
    main()
