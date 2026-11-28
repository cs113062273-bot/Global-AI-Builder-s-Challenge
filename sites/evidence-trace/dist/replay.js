/* Online preview of Evidence Trace.
   The agent needs a 2.5 GB local model, so this static page cannot run it. It replays complete,
   unedited event streams recorded from the local agent, at a faster pace, through the same UI code. */
const BASE = new URL('./replay/', document.baseURI);
const realFetch = window.fetch.bind(window);
const index = realFetch(new URL('index.json', BASE)).then(r => r.json());
const SPEED = 5;                       // recorded seconds per replayed second
const norm = t => (t || '').toLowerCase().replace(/[’']/g, "'").replace(/[^a-z0-9']+/g, ' ').trim();
const json = value => new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json' } });
const refuse = detail => new Response(JSON.stringify({ detail }), { status: 404, headers: { 'Content-Type': 'application/json' } });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const OWN = 'This online preview replays recorded runs of the local agent; pick one of the claims below. To trace your own claim, install FoliaTrace: it is free and runs offline on a Windows laptop';

function stream(events, note) {
  const encoder = new TextEncoder();
  return new Response(new ReadableStream({
    async start(controller) {
      for (const e of events) {
        if (e.type === 'step' && e.status === 'running') await sleep(350);
        if (e.type === 'step' && e.status === 'done' && e.elapsed) await sleep(Math.min(9000, e.elapsed * 1000 / SPEED));
        const out = e.type === 'result' ? { ...e, trace: { ...e.trace, replayed: true, replay_note: note } } : e;
        controller.enqueue(encoder.encode(JSON.stringify(out) + '\n'));
      }
      controller.close();
    },
  }), { headers: { 'Content-Type': 'application/x-ndjson' } });
}

window.fetch = async (input, init = {}) => {
  const url = typeof input === 'string' ? input : input.url;
  const path = new URL(url, location.href).pathname;
  if (url.startsWith('/assets/')) return realFetch('./' + url.slice('/assets/'.length), init);
  const api = path.indexOf('/api/');
  if (api < 0) return realFetch(input, init);
  const route = path.slice(api), idx = await index;
  if (route === '/api/trace/examples') return json({ examples: idx.examples });
  if (route === '/api/health') return json(idx.health);
  if (route === '/api/reader/status') return json({ available: false, replay: true });   // no model runs in the preview
  if (route === '/api/benchmarks') return json(idx.benchmarks);
  if (route === '/api/trace/image') {
    const file = init.body && init.body.get ? init.body.get('file') : null;
    if (file && /^sample-tea-label/.test(file.name || '')) { await sleep(1000); return json(idx.photo); }
    return refuse(OWN);
  }
  if (route === '/api/trace') {
    const body = JSON.parse(init.body || '{}');
    const run = idx.runs.find(r => body.passage_id ? r.passage_id === body.passage_id && !body.topics : r.key === norm(body.text));
    if (!run) return refuse(OWN);
    const text = await realFetch(new URL('runs/' + run.file, BASE)).then(r => r.text());
    const events = text.split('\n').filter(Boolean).map(line => JSON.parse(line));
    return stream(events, `Recorded on ${run.recorded} by the local agent (Qwen3-4B, ${Math.round(run.seconds)} s) and replayed here ${SPEED}× faster. Install FoliaTrace to trace your own claims.`);
  }
  return refuse(OWN);
};
