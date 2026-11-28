"""Build the static online preview of Evidence Trace (sites/evidence-trace/dist).

The page is the product's own Evidence Trace UI (frontend/trace.js, theme.css) with a small
fetch shim (sites/evidence-trace/replay.js) that replays complete event streams recorded from
the local agent. Nothing is re-written by hand: each run file is the agent's NDJSON output.

    .venv/Scripts/python.exe scripts/build_trace_site.py [manifest]

The manifest (default reports/trace_2026-11-25/runs.json) lists the recorded runs. The local
app must be running on http://127.0.0.1:8010 so health and evaluation numbers are current.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from public_source import public_events  # noqa: E402
SITE =ROOT / 'sites' / 'evidence-trace'
DIST = SITE / 'dist'
API = 'http://127.0.0.1:8010'


def norm(text):
    return re.sub(r"[^a-z0-9']+", ' ', (text or '').lower().replace('’', "'")).strip()


def get(path):
    with urllib.request.urlopen(API + path, timeout=30) as response:
        return json.load(response)


def page():
    html = (ROOT / 'frontend' / 'index.html').read_text(encoding='utf-8')
    html = re.sub(r'/assets/(style|theme)\.css\?v=[\d.]+', r'\1.css', html)
    html = re.sub(r'\s*<script src="/assets/app\.js[^"]*" type="module">\s*</script>', '', html)
    html = re.sub(r'<script src="/assets/trace\.js[^"]*" type="module">',
                  '<script src="replay.js" type="module"></script>\n  <script src="trace.js" type="module">', html)
    html = html.replace('<link href="theme.css" rel="stylesheet"/>', '<link href="theme.css" rel="stylesheet"/>\n  <link href="replay.css" rel="stylesheet"/>')
    html = html.replace('<body data-interface="research-os">', '<body data-interface="research-os" data-view="trace" class="replay">')
    html = html.replace('id="view-trace" hidden=""', 'id="view-trace"')
    html = re.sub(r'(<h1 id="view-heading">)\s*Explore\s*', r'\1Evidence Trace', html)
    html = re.sub(r'(<span class="mode" id="system-state"[^>]*>)\s*Connecting…\s*', r'\1Online preview · recorded runs', html)
    banner = ('<p class="replay-banner">Online preview: these are recorded runs of the local agent, replayed. '
              'The full app runs the AI on your own computer, free and offline.</p>')
    html = html.replace('<header class="trace-hero" id="trace-hero">', banner + '\n     <header class="trace-hero" id="trace-hero">', 1)
    # Research-desk views need the local server; drop them from the static page.
    # They all sit between the trace view and </main>; the shell footer and dialogs belong to the desk too.
    start, end = html.index('<section aria-label="Knowledge library"'), html.index('</main>')
    html = html[:start] + html[end:]
    html = re.sub(r'(</main>)\s*<footer>.*?</footer>', r'\1', html, count=1, flags=re.S)
    html = re.sub(r'\s*<dialog .*?</dialog>', '', html, flags=re.S)
    return html


def main():
    manifest_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'reports' / 'trace_2026-11-25' / 'runs.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / 'replay' / 'runs').mkdir(parents=True)
    for name in ('style.css', 'theme.css', 'trace.js'):
        shutil.copy2(ROOT / 'frontend' / name, DIST / name)
    shutil.copytree(ROOT / 'frontend' / 'samples', DIST / 'samples')
    for name in ('replay.js', 'replay.css'):
        shutil.copy2(SITE / name, DIST / name)
    (DIST / 'index.html').write_text(page(), encoding='utf-8')

    runs, examples = [], []
    for item in manifest['runs']:
        source = manifest_path.parent / item['file']
        events = [json.loads(line) for line in source.read_text(encoding='utf-8').splitlines() if line.strip()]
        result = events[-1]
        if result.get('type') != 'result':
            raise SystemExit(f'{source} is not a complete run')
        # Each study keeps only the sentence its label rests on, with title and PubMed link; abstracts
        # are not redistributed (publisher rights; see data/NOTICE.md).
        events = public_events(events)
        result = events[-1]
        (DIST / 'replay' / 'runs' / source.name).write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in events) + '\n', encoding='utf-8')
        trace = result['trace']
        runs.append({'file': source.name, 'key': norm(item.get('text') or trace['input']), 'passage_id': item.get('passage_id'),
                     'recorded': item['recorded'], 'seconds': trace.get('elapsed_seconds') or 0})
        if item.get('label'):
            examples.append({k: item[k] for k in ('label', 'kind', 'text', 'passage_id') if item.get(k)})
    health = get('/api/health')
    benchmarks = get('/api/benchmarks')
    index = {'runs': runs, 'examples': examples, 'photo': json.loads((manifest_path.parent / manifest['photo']).read_text(encoding='utf-8')),
             'health': {**{k: health.get(k) for k in ('abstracts_available', 'reranker_installed', 'papers', 'taxa', 'version')}, 'replay': len(runs), 'replay_speed': 5},
             'benchmarks': {'trace_eval': {'summary': (benchmarks.get('trace_eval') or {}).get('summary')},
                            'trace_reference': {'summary': (benchmarks.get('trace_reference') or {}).get('summary')} if benchmarks.get('trace_reference') else None,
                            'trace_scope': {'summary': (benchmarks.get('trace_scope') or {}).get('summary')} if benchmarks.get('trace_scope') else None}}
    (DIST / 'replay' / 'index.json').write_text(json.dumps(index, ensure_ascii=False), encoding='utf-8')
    size = sum(f.stat().st_size for f in DIST.rglob('*') if f.is_file())
    print(f'Built {DIST} · {len(runs)} recorded runs · {size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
