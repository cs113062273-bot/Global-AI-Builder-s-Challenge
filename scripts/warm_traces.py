"""Re-run the built-in examples, the photo sample and showcase claims fresh; save each NDJSON stream
and the replay-site manifest to reports/trace_2026-11-25/."""
import json, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from public_source import public_events  # noqa: E402  (abstracts are not republished)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/trace_2026-11-25'
OUT.mkdir(parents=True, exist_ok=True)
API = 'http://127.0.0.1:8010'
TODAY = time.strftime('%Y-%m-%d')


def run(body, name):
    req = urllib.request.Request(API + '/api/trace', data=json.dumps({**body, 'fresh': True}).encode(), headers={'Content-Type': 'application/json'})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1500) as r:
        lines = [l.decode('utf-8').strip() for l in r if l.strip()]
    events = public_events([json.loads(l) for l in lines])
    (OUT / f'{name}.ndjson').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in events) + '\n', encoding='utf-8')
    last = events[-1]
    print(name, round(time.time() - t), last['type'], (last.get('trace') or {}).get('verdict', {}).get('headline'), flush=True)


examples = json.load(urllib.request.urlopen(API + '/api/trace/examples'))['examples']
names = ['chamomile', 'echinacea', 'st_johns_wort', 'valerian', 'bedtime_blend', 'culpeper_camomile']
manifest = {'photo': 'photo_ocr.json', 'runs': []}
for x, name in zip(examples, names):
    body = {'passage_id': x['passage_id']} if x.get('passage_id') else {'text': x['text']}
    run(body, name)
    manifest['runs'].append({'file': f'{name}.ndjson', 'label': x['label'], 'kind': x['kind'], 'text': x['text'], 'passage_id': x.get('passage_id'), 'recorded': TODAY})
photo = json.loads((ROOT / 'reports/trace_2026-11-14/photo_ocr.json').read_text(encoding='utf-8'))
(OUT / 'photo_ocr.json').write_text(json.dumps(photo, ensure_ascii=False, indent=1), encoding='utf-8')
run({'text': photo['text']}, 'photo_tea_label')
manifest['runs'].append({'file': 'photo_tea_label.ndjson', 'text': photo['text'], 'recorded': TODAY})
showcase = [  # claims that are not built-in examples
    ('ginseng', 'New claim', 'Ginseng for energy', 'Ginseng gives you energy and improves memory.'),
    ('cinnamon', 'New claim', 'Cinnamon and blood sugar', 'Cinnamon lowers blood sugar.'),
    ('peppermint_ibs', 'New claim', 'Peppermint oil for IBS', 'Peppermint oil eases IBS.'),
    ('peppermint_tea_ibs', 'New claim · tea, not oil', 'Peppermint tea for IBS', 'Peppermint tea relieves irritable bowel syndrome.'),
    ('cranberry_juice', 'New claim · juice, not capsules', 'Cranberry juice for UTIs', 'Cranberry juice prevents urinary tract infections.'),
]
for name, kind, label, text in showcase:
    run({'text': text}, name)
    manifest['runs'].append({'file': f'{name}.ndjson', 'label': label, 'kind': kind, 'text': text, 'recorded': TODAY})
run({'text': examples[1]['text'], 'use_ai': False}, 'echinacea_ai_off')
(OUT / 'runs.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
print('done')
