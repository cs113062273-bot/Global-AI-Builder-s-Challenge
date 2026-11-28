/* Evidence Trace: streams the local agent and builds the answer as it arrives. */
const $ = s => document.querySelector(s);
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };

const STEPS = [
  ['read', 'Read the claim', 'Find the plant name and the uses being claimed'],
  ['identify', 'Work out which plant', 'The species the name can refer to'],
  ['search', 'Search the studies', 'Rank species-named abstracts for each use'],
  ['studies', 'Read each study', 'Design, result and the sentence that says so'],
  ['challenge', 'Look for evidence against', 'Search for trials that found no difference'],
  ['compare', 'Compare across species', 'Does the answer change with the plant?'],
  ['verdict', 'Write the answer', 'Every sentence must cite a checked fact'],
];
const LEVEL = {
  human_benefit: ['Human benefit', 'benefit', 'Human studies report a benefit'],
  human_mixed: ['Human: mixed', 'mixed', 'Human results are mixed or uncertain'],
  human_no_benefit: ['Human: no benefit', 'nobenefit', 'Human studies found no benefit'],
  lab_only: ['Lab / animal only', 'lab', 'Only lab or animal results'],
  no_answer: ['No result found', 'none', 'Studies were read; none reports a result for this use'],
  not_studied: ['Not studied', 'empty', 'No abstracts name this species for this use'],
  unread: ['Not classified', 'none', 'Studies found; AI reader off, so results were not classified'],
};
const DESIGN = { HUMAN_TRIAL: 'Human trial', HUMAN_REVIEW: 'Systematic review', HUMAN_OBSERVATIONAL: 'Human observational', ANIMAL_OR_LAB: 'Lab / animal', OTHER: 'Other / narrative', NARRATIVE_REVIEW: 'Narrative review' };
const UNSCOPED = { BENEFIT: 'Benefit', MIXED: 'Mixed', NO_BENEFIT: 'No benefit' };
const FINDING = { BENEFIT: ['Reports benefit', 'benefit'], NO_BENEFIT: ['No benefit', 'nobenefit'], MIXED: ['Mixed', 'mixed'], NOT_REPORTED: ['No result on this use', 'none'] };

let trace = null, running = false, clock = null, started = 0, lastRequest = null, examples = [];
let claimScopes = new Map();   // taxon_id -> what the claim says was taken ("cranberry juice")

/* The claim's own preparation, route or group: shown once on the claim, then on every study. */
function noteScopes(identities) {
  claimScopes = new Map();
  for (const i of identities || []) if (i && i.scope_label) for (const s of i.species || []) claimScopes.set(s.taxon_id, i.scope_label);
  const legend = $('#claim-legend'); if (!legend) return;
  legend.querySelectorAll('.legend-chip.scope').forEach(n => n.remove());
  const labels = [...new Set((identities || []).map(i => i && i.scope_label).filter(Boolean))];
  const note = legend.querySelector('.claim-note');
  for (const label of labels) {
    const c = chip('Only studies of', label, 'scope');
    c.title = 'The claim names a preparation, route or group. A study counts only if its abstract tested the same one.';
    legend.insertBefore(c, note);
  }
}

function setState(text) { $('#agent-state').textContent = text; }

function renderSteps() {
  const list = $('#agent-steps'); list.replaceChildren();
  STEPS.forEach(([id, title, hint], i) => {
    const li = el('li', 'agent-step'); li.dataset.step = id; li.dataset.status = 'waiting';
    const mark = el('span', 'step-mark'); mark.append(el('span', 'step-num', String(i + 1)));
    const body = el('div', 'step-body');
    const head = el('div', 'step-head'); head.append(el('span', 'step-title', title), el('span', 'step-time'));
    body.append(head, el('p', 'step-tool'), el('p', 'step-detail', hint));
    li.append(mark, body); list.append(li);
  });
}

function updateStep(e) {
  const li = $(`.agent-step[data-step="${e.id}"]`); if (!li) return;
  li.dataset.status = e.status;
  if (e.tool) li.querySelector('.step-tool').textContent = e.tool;
  if (e.detail) li.querySelector('.step-detail').textContent = e.detail;
  if (e.elapsed != null) li.querySelector('.step-time').textContent = e.elapsed < 1 ? '<1 s' : Math.round(e.elapsed) + ' s';
  if (e.status === 'running') setState(e.title + '…');
}

function tick() { const s = Math.floor((performance.now() - started) / 1000); $('#agent-clock').textContent = Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); }

/* ---------- claim ---------- */
function renderClaim(text, reading) {
  const marks = [];
  for (const span of reading.plant_spans || []) marks.push({ ...span, kind: 'plant' });
  for (const use of reading.uses || []) if (Number.isInteger(use.start)) marks.push({ start: use.start, end: use.end, kind: 'use', by: use.by });
  for (const other of reading.other_statements || []) marks.push({ start: other.start, end: other.end, kind: other.assertion === 'NEGATED_USE' ? 'negated' : 'question' });
  marks.sort((a, b) => a.start - b.start || b.end - a.end);
  const chars = Array.from(text), quote = $('#claim-text'); quote.replaceChildren();
  let at = 0;
  const shown = chars.length > 900 ? 900 : chars.length;
  for (const m of marks) {
    if (m.start < at || m.start >= shown) continue;
    quote.append(chars.slice(at, m.start).join(''));
    const mark = el('mark', 'claim-' + m.kind, chars.slice(m.start, Math.min(m.end, shown)).join(''));
    if (m.kind === 'use') mark.title = m.by === 'rules' ? 'Use found by the rule extractor' : 'Use found by the AI reader (exact quote verified)';
    quote.append(mark); at = Math.min(m.end, shown);
  }
  quote.append(chars.slice(at, shown).join('') + (chars.length > shown ? ' …' : ''));
  const legend = $('#claim-legend'); legend.replaceChildren();
  const plants = reading.plants.map(p => p.label);
  if (plants.length) legend.append(chip('Plant name', plants.join(', '), 'plant'));
  for (const use of reading.uses) legend.append(chip(use.by === 'you' ? 'Your use' : use.by === 'rules' ? 'Use · rules' : 'Use · AI', use.topic, 'use'));
  for (const other of reading.other_statements || []) legend.append(chip(other.assertion === 'NEGATED_USE' ? 'Denied, not searched' : 'Question, not a claim', other.text, 'muted'));
  const ai = reading.ai;
  const note = ai.used ? `AI reader: ${ai.accepted} use quote${ai.accepted === 1 ? '' : 's'} verified against the text${ai.rejected ? `, ${ai.rejected} rejected` : ''} · ${ai.elapsed_seconds}s`
    : ai.skipped_reason || (ai.error ? 'AI reader unavailable · rule extractor used' : 'Rule extractor');
  legend.append(el('span', 'claim-note', note));
  $('#claim-card').hidden = false;
}
function chip(label, value, kind) { const c = el('span', 'legend-chip ' + kind); c.append(el('small', null, label), el('b', null, value)); return c; }

/* ---------- fork ---------- */
function normSplits(identities, splits) {
  if (!splits) return {};
  const values = Object.values(splits);
  if (values.length && typeof values[0] === 'boolean') return { [identities[0].label]: splits };
  return splits;
}

function renderFork(identities, cells, topics, splits) {
  if (!Array.isArray(identities)) identities = [identities];
  const host = $('#fork'); host.replaceChildren();
  const perName = normSplits(identities, splits);
  $('#fork-intro').textContent = identities.map(identity => {
    const n = identity.species.length;
    return n > 1 ? `“${identity.label}” is a common name for ${n} species${identity.more ? ` (plus ${identity.more} rarer reading${identity.more === 1 ? "" : "s"})` : ''}.`
      : `“${identity.label}” resolves to one species in this library.`;
  }).join(' ') + (identities.some(i => i.species.length > 1) ? ' A study of one species is not evidence for the others.' : '');
  identities.forEach((identity, index) => host.append(buildFork(identity, cells, topics, perName[identity.label] || {}, index === 0)));
  requestAnimationFrame(() => host.querySelectorAll('.fork-block').forEach(drawFork));
  const legend = $('#level-legend'); legend.replaceChildren();
  for (const key of ['human_benefit', 'human_mixed', 'human_no_benefit', 'lab_only', 'no_answer', 'not_studied']) { const li = el('li', 'cell-pill ' + LEVEL[key][1]); li.append(el('span', 'pill-dot'), el('span', null, LEVEL[key][2])); legend.append(li); }
  $('#fork-card').hidden = false;
}

// Each plant name is searched only for the uses claimed for it ("ginger settles nausea, rosemary improves memory").
const ownTopics = (identity, topics) => identity.topics ? topics.filter(t => identity.topics.includes(t.topic ?? t)) : topics;
function buildFork(identity, cells, topics, splits, heads) {
  topics = ownTopics(identity, topics);
  const block = el('div', 'fork-block');
  const n = identity.species.length;
  block.style.setProperty('--topics', topics.length);
  const grid = el('div', 'fork-grid');
  grid.append(el('div', 'fork-head name-head', heads ? 'The name' : ''), el('div', 'fork-head species-head', heads ? 'Species it can mean' : ''));
  for (const t of topics) {
    const h = el('div', 'fork-head topic-head'); h.append(el('span', 'topic-label', t.topic));
    if (splits[t.topic]) h.append(el('em', 'split-flag', 'Answer depends on the plant'));
    grid.append(h);
  }
  const corner = el('div', 'fork-name'); corner.append(el('strong', null, identity.label), el('small', null, n > 1 ? `${n} possible species` : '1 species'));
  corner.style.gridColumn = '1'; corner.style.gridRow = `2 / span ${Math.max(1, n)}`;
  grid.append(corner);
  identity.species.forEach((s, row) => {
    const sp = el('div', 'fork-species'); sp.dataset.row = row;
    const name = el('div', 'species-name');
    name.append(el('b', null, s.common || s.name), el('i', null, s.name));
    sp.append(name);
    const meta = el('div', 'species-meta', s.family && s.family !== 'Not in snapshot' ? s.family : '');
    if (s.note) { const f = el('span', 'flag trade', 'Sold under this name'); f.title = s.note; meta.append(f); }
    if (s.regulatory) meta.append(el('span', 'flag reg', 'EU monograph'));
    if (s.poisonous) meta.append(el('span', 'flag tox', 'Recorded as poisonous'));
    sp.append(meta);
    grid.append(sp);
    for (const t of topics) {
      const cell = (cells || []).find(c => c.taxon_id === s.taxon_id && c.topic === t.topic);
      const slot = el('div', 'fork-cell'); slot.dataset.row = row;
      if (!cell || !cell.level) { slot.append(el('span', 'cell-pill pending', cell ? 'Reading studies…' : 'Searching…')); }
      else {
        const [label, cls, long] = LEVEL[cell.level] || [cell.level, 'none', ''];
        const pill = el('button', 'cell-pill ' + cls); pill.type = 'button'; pill.id = 'cell-' + cell.key; pill.dataset.key = cell.key;
        pill.title = long + ' · click to see the studies'; pill.append(el('span', 'pill-dot'), el('span', null, label));
        const count = (cell.studies || []).length;
        const ch = cell.challenge;
        const aside = cell.scope_set_aside || [], unscoped = [...new Set(aside.map(a => UNSCOPED[a.finding]).filter(Boolean))];
        if (count) pill.append(el('small', null, `${count} read` + (cell.pooled ? ' · shared study' : '') + (aside.length ? ` · ${aside.length} not counted` : '') + (ch && ch.searched ? (ch.found ? ' · contrary result read' : ' · no contrary result found') : '')));
        if (unscoped.length && !HUMAN_LEVELS.includes(cell.level)) {
          const hint = el('small', 'pill-unscoped', 'Form not stated: ' + unscoped.join(', '));
          hint.title = 'Studies that did not say which form was taken report this. They are not counted for the claim.';
          pill.append(hint);
        }
        if (cell.pooled) { pill.classList.add('pooled'); pill.title = 'Every result here comes from studies that also cover another species or other ingredients, so they do not isolate this plant · click to see the studies'; }
        pill.addEventListener('click', () => focusStudies(cell));
        slot.append(pill);
      }
      grid.append(slot);
    }
  });
  const lines = el('div', 'fork-lines'); lines.setAttribute('aria-hidden', 'true');
  block.append(lines, grid);
  return block;
}

function drawFork(block) {
  const grid = block.querySelector('.fork-grid'), lines = block.querySelector('.fork-lines');
  const name = grid?.querySelector('.fork-name'), rows = [...(grid?.querySelectorAll('.fork-species') || [])];
  if (!name || !rows.length) return;
  const box = block.getBoundingClientRect(), from = name.getBoundingClientRect();
  const x0 = from.right - box.left + 8, y0 = from.top - box.top + from.height / 2;
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('width', box.width); svg.setAttribute('height', box.height);
  for (const row of rows) {
    const r = row.getBoundingClientRect(), x1 = r.left - box.left - 6, y1 = r.top - box.top + r.height / 2;
    if (x1 <= x0) continue;
    const path = document.createElementNS(ns, 'path');
    const mid = (x0 + x1) / 2;
    path.setAttribute('d', `M${x0},${y0} C${mid},${y0} ${mid},${y1} ${x1},${y1}`);
    svg.append(path);
    const dot = document.createElementNS(ns, 'circle'); dot.setAttribute('cx', x1); dot.setAttribute('cy', y1); dot.setAttribute('r', 3.5); svg.append(dot);
  }
  lines.replaceChildren(svg);
}
window.addEventListener('resize', () => { if (!$('#fork-card').hidden) document.querySelectorAll('#fork .fork-block').forEach(drawFork); });

/* ---------- studies ---------- */
function renderStudies(identity, cells, studies) {
  const host = $('#study-groups'); host.replaceChildren();
  for (const s of identity.species) {
    const own = studies.filter(x => x.taxon_id === s.taxon_id);
    const group = el('section', 'study-group');
    const head = el('header', 'study-group-head');
    const aside = own.filter(setAside), kept = own.filter(st => !setAside(st));
    head.append(el('b', null, s.common || s.name), el('i', null, s.name), el('span', null, own.length
      ? `${own.length} stud${own.length === 1 ? 'y' : 'ies'} read` + (aside.length ? ` · ${kept.length} with a result on this claim` : '') : 'No relevant species-named abstracts'));
    group.append(head);
    for (const st of kept) group.append(studyCard(st));
    if (aside.length) {
      const box = el('details', 'aside-group');
      const sum = el('summary');
      sum.append(el('b', null, `Read but not counted · ${aside.length}`), el('span', null, asideSummary(aside)));
      box.append(sum);
      for (const st of aside) box.append(studyCard(st));
      group.append(box);
    }
    host.append(group);
  }
  $('#studies-card').hidden = false;
}

/* A study the agent read whose sentence gives no counted result for this claim. */
const setAside = st => Boolean(st.reading) && st.reading.finding === 'NOT_REPORTED';
function asideReason(r) {
  if (!r) return '';
  if (r.scope && r.scope !== 'match' && r.scope_note) return r.scope_note;
  const note = [...(r.gate_notes || [])].reverse().find(n => /not counted/.test(n));
  return note ? note.replace(/\s*→\s*not counted\s*$/, '') : 'Its sentences give no result for this use';
}
function asideSummary(list) {
  const kinds = [];
  for (const st of list) {
    const r = st.reading || {}, n = r.scope_note || '';
    const k = r.scope === 'pooled' ? 'mixed preparations' : r.scope === 'unstated' ? 'did not say what was taken'
      : r.scope === 'other' ? (/by inhalation|by mouth|on the skin|in a bath|gave the plant by/.test(n) ? 'another route' : /was in |not .*children|adults/.test(n) ? 'another group' : 'another preparation')
      : /different outcome|reports .*not “/.test(asideReason(r)) ? 'another outcome' : 'no result on this use';
    if (!kinds.includes(k)) kinds.push(k);
  }
  return kinds.join(' · ');
}

function studyCard(st) {
  const card = el('article', 'study'); card.id = 'study-' + st.key; card.dataset.cell = st.cell;
  const r = st.reading, aside = setAside(st);
  if (aside) card.classList.add('is-aside');
  const top = el('div', 'study-top');
  const key = el('span', 'study-key', st.key);
  if (typeof st.ai_score === 'number') key.title = 'Cross-encoder relevance ' + st.ai_score.toFixed(1);
  top.append(key, el('span', 'study-topic', st.topic));
  if (r) {
    top.append(el('span', 'badge design', DESIGN[r.design] || r.design));
    if (!aside) { const [label, cls] = FINDING[r.finding] || [r.finding, 'none']; top.append(el('span', 'badge finding ' + cls, label)); }
    else if (r.unscoped_finding) { const [label, cls] = FINDING[r.unscoped_finding]; const b = el('span', 'badge finding muted ' + cls, label + ' · form not stated'); b.title = 'What the study reports. It does not say which form was taken, so it is not counted for this claim.'; top.append(b); }
  } else top.append(el('span', 'badge reading', 'Reading…'));
  if (st.challenge) { const b = el('span', 'badge challenge', 'Counter-evidence search'); b.title = 'Every result read so far reported benefit, so the agent searched on purpose for a human study of this plant and outcome that found no difference, and read it.'; top.append(b); }
  const wanted = claimScopes.get(st.taxon_id);
  if (r && r.scope === 'match' && wanted && !aside) { const b = el('span', 'badge scope-ok', '✓ Tested ' + wanted); b.title = 'The abstract tested what the claim names (preparation, route and group).'; top.append(b); }
  if (st.combination) { const b = el('span', 'badge pooled', 'Multi-ingredient product'); b.title = 'The study tested a product with several ingredients, so its result cannot be credited to this plant alone.'; top.append(b); }
  if ((st.pooled_with || []).length) { const b = el('span', 'badge pooled', 'Also covers ' + st.pooled_with.join(', ')); b.title = 'This study names more than one species of the same common name, so its result does not tell them apart.'; top.append(b); }
  if (r) top.append(el('span', 'study-by', r.by === 'ai' ? 'Read by Qwen3-4B' : 'Rules only'));
  card.append(top);
  if (aside) card.append(el('p', 'aside-reason', asideReason(r)));
  const title = el('h4', 'study-title');
  const link = el('a', null, (st.title || '').replace(/<[^>]+>/g, '')); link.href = st.url || '#'; link.target = '_blank'; link.rel = 'noopener';
  title.append(link, el('span', 'study-year', st.year ? ' · ' + st.year : ''));
  card.append(title);
  if (r && (st.window || []).length) {
    const excerpt = el('p', 'study-excerpt');
    for (const w of st.window) {
      const isQuote = r.quote_start === w.start;
      excerpt.append(isQuote ? el('mark', 'result-sentence', w.text) : el('span', null, w.text), ' ');
    }
    card.append(excerpt);
    if (r.quote_verified && r.finding !== 'NOT_REPORTED') card.append(el('p', 'study-proof', 'Sentence copied from the abstract by position: the model picked it but could not change a word.'));
  }
  const notes = ((r && r.gate_notes) || []).filter(n => !(aside && asideReason(r) === n.replace(/\s*→\s*not counted\s*$/, '')));
  if (notes.length) {
    const list = el('ul', 'gate-notes');
    for (const note of notes) list.append(el('li', null, note));
    card.append(list);
  }
  return card;
}

function revealStudy(card) { const box = card?.closest('details'); if (box) box.open = true; }

function focusStudies(cell) {
  const first = (cell.studies || []).find(k => !document.getElementById('study-' + k)?.classList.contains('is-aside')) || (cell.studies || [])[0];
  const target = first ? document.getElementById('study-' + first) : $('#studies-card');
  revealStudy(target);
  document.querySelectorAll('.study.flash').forEach(n => n.classList.remove('flash'));
  for (const key of cell.studies || []) document.getElementById('study-' + key)?.classList.add('flash');
  target?.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

/* ---------- verdict ---------- */
function renderVerdict(v) {
  $('#verdict-headline').textContent = v.headline;
  const by = $('#verdict-by'); const aiCount = v.sentences.filter(s => s.by !== 'template').length; by.textContent = v.by === 'ai' ? `Written by Qwen3-4B · ${aiCount}/${aiCount + v.rejected.filter(r => !r.reason.startsWith("headline")).length} sentences passed the citation check` : 'Template summary · ' + (v.fallback_reason || 'no generative model');
  by.className = 'verdict-by ' + v.by;
  const list = $('#verdict-sentences'); list.replaceChildren();
  for (const s of v.sentences) {
    const prose = plainProse(s.text);
    const li = el('li'); li.append(el('span', 'sentence-text', prose + ' '));
    if (s.by === 'template') { const tag = el('span', 'template-tag', 'template'); tag.title = 'The citation gate removed every AI sentence about this plant, so a fixed template sentence built from the grid is shown instead.'; li.append(tag, ' '); }
    for (const key of s.cites) {
      const c = el('button', 'cite', key); c.type = 'button';
      c.title = describeFact(key);
      c.addEventListener('click', () => jumpTo(key));
      li.append(c);
    }
    list.append(li);
  }
  const log = $('#gate-log');
  if (v.rejected && v.rejected.length) {
    log.hidden = false;
    log.querySelector('summary').textContent = `The citation gate blocked ${v.rejected.length} AI statement${v.rejected.length === 1 ? "" : "s"} — see why`;
    const ul = log.querySelector('ul'); ul.replaceChildren();
    for (const r of v.rejected) { const li = el('li'); li.append(el('s', null, r.text), el('small', null, '↳ ' + r.reason)); ul.append(li); }
  } else log.hidden = true;
  $('#verdict-card').hidden = false;
}

/* Next to the answer: one or two studies it rests on and one or two it read but did not count, each with the reason. */
function renderBasis(studies) {
  const host = $('#answer-basis'), list = $('#answer-basis-list'); list.replaceChildren();
  const all = (studies || []).filter(st => st.reading);
  const counted = all.filter(st => !setAside(st) && /^HUMAN/.test(st.reading.design || ''));
  const aside = all.filter(st => setAside(st) && st.reading.scope && st.reading.scope !== 'match')
    .concat(all.filter(st => setAside(st) && (!st.reading.scope || st.reading.scope === 'match') && /not counted/.test((st.reading.gate_notes || []).join(' '))));
  const short = t => (t || '').length > 90 ? t.slice(0, 88).replace(/\s+\S*$/, '') + '…' : (t || '');
  const line = (st, ok) => {
    const li = el('li', ok ? 'basis-in' : 'basis-out');
    const k = el('button', 'cite', st.key); k.type = 'button'; k.addEventListener('click', () => jumpTo(st.key));
    const wanted = claimScopes.get(st.taxon_id);
    const why = ok ? ((FINDING[st.reading.finding] || [st.reading.finding])[0] + (st.reading.scope === 'match' && wanted ? ' · tested ' + wanted : ''))
      : asideReason(st.reading);
    li.append(el('span', 'basis-mark', ok ? '✓ Counted' : '✕ Not counted'), k, el('span', 'basis-title', short(st.title)), el('span', 'basis-why', why));
    list.append(li);
  };
  counted.slice(0, 2).forEach(st => line(st, true));
  aside.slice(0, 2).forEach(st => line(st, false));
  host.hidden = !list.children.length;
}

function plainProse(text) { return text.replace(/\s*\((?:human results read|evidence level)[^)]*\)/gi, '').replace(/\s+([.,;])/g, '$1'); }
function describeFact(key) { const f = (trace?.facts || []).find(f => f.key === key); return f ? f.text : key; }
function jumpTo(key) {
  if (key.startsWith('S')) { const card = document.getElementById('study-' + key); revealStudy(card); card?.classList.add('flash'); card?.scrollIntoView({ behavior: 'smooth', block: 'center' }); setTimeout(() => card?.classList.remove('flash'), 2400); }
  else if (key.startsWith('C')) { const pill = document.getElementById('cell-' + key); pill?.classList.add('flash'); pill?.scrollIntoView({ behavior: 'smooth', block: 'center' }); setTimeout(() => pill?.classList.remove('flash'), 2400); }
  else $('#fork-card').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/* ---------- what the agent decided on its own (one glance) ---------- */
function agentMoves(t) {
  const moves = [], plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const ids = t.identities || [t.identity];
  const forked = ids.filter(i => (i.species || []).length > 1);
  if (forked.length) moves.push({ kind: 'fork', text: forked.map(i => `Split “${i.label}” into ${i.species.length} species`).join(' · '), target: '#fork-card' });
  const lookups = t.pubmed_lookups || [];
  const thin = lookups.filter(x => x.purpose !== 'counter-evidence' && !x.error && !x.skipped);
  if (thin.length) moves.push({ kind: 'search', text: `Searched PubMed for ${plural(thin.length, 'thin cell', 'thin cells')} (+${thin.reduce((a, x) => a + (x.added || 0), 0)} abstracts)` });
  const challenged = (t.cells || []).filter(c => c.challenge && c.challenge.searched);
  if (challenged.length) {
    const found = challenged.filter(c => c.challenge.found);
    moves.push({ kind: 'challenge', text: `Challenged ${plural(challenged.length, '“benefit” result', '“benefit” results')} · ${found.length ? plural(found.length, 'contrary human result found', 'contrary human results found') : 'no contrary human result found'}`,
                 target: found.length ? '#study-' + found[0].challenge.found : null });
  }
  const overruled = (t.studies || []).filter(s => s.reading && s.reading.by === 'ai' && (s.reading.gate_notes || []).length);
  if (overruled.length) moves.push({ kind: 'gate', text: `Checked and corrected ${plural(overruled.length, 'AI study reading', 'AI study readings')}`, target: '#study-' + overruled[0].key });
  const blocked = ((t.verdict || {}).rejected || []).filter(r => !r.reason.startsWith('headline'));
  if (blocked.length) moves.push({ kind: 'block', text: `Blocked ${plural(blocked.length, 'unsupported AI sentence', 'unsupported AI sentences')}`, target: '#gate-log' });
  return moves;
}
function renderMoves(t) {
  const host = $('#agent-moves'); host.replaceChildren();
  const moves = t && !t.stopped ? agentMoves(t) : [];
  for (const m of moves) {
    const li = el('li', 'agent-move ' + m.kind);
    const b = el(m.target ? 'button' : 'span', 'agent-move-body', m.text);
    if (m.target) { b.type = 'button'; b.addEventListener('click', () => { const n = document.querySelector(m.target); if (!n) return; if (n.tagName === 'DETAILS') n.open = true; n.classList.add('flash'); n.scrollIntoView({ behavior: 'smooth', block: 'center' }); setTimeout(() => n.classList.remove('flash'), 2400); }); }
    li.append(b); host.append(li);
  }
  host.hidden = !moves.length;
}

/* ---------- label check: what the grid means for the words on a package ---------- */
const HUMAN_LEVELS = ['human_benefit', 'human_mixed', 'human_no_benefit'];
function labelChecks(t) {
  const identities = t.identities || [t.identity], perName = normSplits(identities, t.splits), allTopics = (t.searched_topics || []).map(x => x.topic), out = [];
  const nice = s => s.common && s.common.toLowerCase() !== s.name.toLowerCase() ? [s.common + ' (', { i: s.name }, ')'] : [{ i: s.name }];
  for (const identity of identities) {
    const species = identity.species || [], label = identity.label, topics = ownTopics(identity, allTopics);
    if (!species.length) continue;
    if (identity.scope_label) {
      const ids = new Set(species.map(s => s.taxon_id)), mine = (t.cells || []).filter(c => ids.has(c.taxon_id) && topics.includes(c.topic));
      const aside = mine.flatMap(c => c.scope_set_aside || []), counted = mine.filter(c => HUMAN_LEVELS.includes(c.level));
      const unstated = aside.filter(a => a.scope === 'unstated'), other = aside.filter(a => a.scope !== 'unstated');
      const notes = [...new Set(other.map(a => a.note).filter(Boolean))].slice(0, 2);
      const said = unstated.filter(a => a.finding).map(a => `${a.key} ${(UNSCOPED[a.finding] || '').toLowerCase()}`);
      const n = x => `${x.length} ${x.length === 1 ? 'study' : 'studies'}`;
      out.push([`The claim names ${identity.scope_label}. `
        + (other.length ? `${n(other)} read here tested something else (${notes.join('; ')}). ` : '')
        + (unstated.length ? `${n(unstated)} did not say which form was taken` + (said.length ? ` (${said.join(', ')})` : '') + '; ' + (unstated.length === 1 ? 'it is' : 'they are') + ' shown but not counted. ' : '')
        + (counted.length ? `The grid counts only results for ${identity.scope_label}.` : `None of the studies read here gives a human result for ${identity.scope_label} itself.`)]);
    }
    const cellOf = (s, topic) => (t.cells || []).find(c => c.taxon_id === s.taxon_id && c.topic === topic);
    if (species.length === 1) {
      const s = species[0], human = topics.filter(topic => HUMAN_LEVELS.includes(cellOf(s, topic)?.level));
      out.push([`“${label}” points to one species in this library, `, ...nice(s), human.length ? `, so the name is not the weak point here; the study results are. Read the highlighted sentences for ${human.join(' and ')}.` : '. None of the studies read here gives a human result for this claim.']);
      continue;
    }
    // Uses with the same split (same species, same levels) share one bullet.
    const groups = new Map();
    for (const topic of topics) {
      const withHuman = species.filter(s => HUMAN_LEVELS.includes(cellOf(s, topic)?.level));
      const sig = (perName[label]?.[topic] && withHuman.length ? 'split:' : 'none:') + withHuman.map(s => s.taxon_id + '=' + cellOf(s, topic).level).join(',')
        + (withHuman.length ? '' : ':' + species.some(s => cellOf(s, topic)?.level === 'lab_only'));
      if (!groups.has(sig)) groups.set(sig, { topics: [], topic, withHuman, split: perName[label]?.[topic] && withHuman.length });
      groups.get(sig).topics.push(topic);
    }
    for (const g of groups.values()) {
      const uses = g.topics.join(' and '), level = s => (LEVEL[cellOf(s, g.topic)?.level]?.[0] || '').toLowerCase() + (cellOf(s, g.topic)?.pooled ? ', only from studies that also cover another species or ingredient' : '');
      if (g.split) {
        const rest = species.length - g.withHuman.length, parts = [`For ${uses}, the human studies read here are on `];
        g.withHuman.forEach((s, i) => { if (i) parts.push(' and '); parts.push(...nice(s), ` (${level(s)})`); });
        parts.push(rest > 0
          ? `. Look for ${g.withHuman.length === 1 ? 'that Latin name' : 'those Latin names'} on the ingredients list: “${label}” alone could also be ${rest === 1 ? 'a species' : rest + ' species'} with no human ${uses} result here.`
          : `. The results differ by species, so the Latin name on the ingredients list decides which one applies; “${label}” alone does not.`);
        out.push(parts);
      } else if (g.withHuman.length > 1 && g.withHuman.some(s => cellOf(s, g.topic)?.pooled)) {
        const parts = [`For ${uses}, the human results for `];
        g.withHuman.forEach((s, i) => { if (i) parts.push(' and '); parts.push(...nice(s)); });
        parts.push(` include a study that covers several of them together, so it cannot say which species the result belongs to. Open the cards marked “Also covers”.`);
        out.push(parts);
      } else if (!g.withHuman.length && topics.length <= 3) {
        const lab = species.filter(s => cellOf(s, g.topic)?.level === 'lab_only');
        out.push([`For ${uses}, none of the ${species.length} species called “${label}” has a human result in the studies read here` + (lab.length ? `; the only results are from lab or animal work.` : '.')]);
      }
    }
  }
  return out.slice(0, 5);
}
function renderLabelChecks(t) {
  const box = $('#label-check'), list = $('#label-check-list'); list.replaceChildren();
  const items = t && !t.stopped ? labelChecks(t) : [];
  for (const parts of items) { const li = el('li'); for (const part of parts) li.append(typeof part === 'string' ? part : el('i', null, part.i)); list.append(li); }
  box.hidden = !items.length;
}
function labelCheckText(parts) { return parts.map(part => typeof part === 'string' ? part : `*${part.i}*`).join(''); }

/* ---------- run ---------- */
let partial = {};
async function run(body, extra = {}) {
  if (running) return;
  running = true; lastRequest = body; partial = {}; trace = null;
  $('#trace-run').disabled = true;
  document.body.classList.add('trace-active');
  $('#trace-run-area').hidden = false;
  for (const id of ['claim-card', 'verdict-card', 'fork-card', 'studies-card', 'trace-actions']) $('#' + id).hidden = true; $('#label-check').hidden = true; $('#answer-basis').hidden = true;
  renderSteps(); if (extra.photo) addPhotoStep(extra.photo); $('#agent-note').textContent = ''; $('#agent-orb').dataset.state = 'running';
  started = performance.now(); tick(); clearInterval(clock); clock = setInterval(tick, 500);
  setState('Starting…');
  const preview = body.text || $('#trace-input').value;
  if (preview) { $('#claim-text').textContent = preview.slice(0, 900); const legend = $('#claim-legend'); legend.replaceChildren(el('span', 'claim-note pending-note', 'The agent is reading this text…')); $('#claim-card').hidden = false; }
  $('#trace-run-area').scrollIntoView({ behavior: 'smooth', block: 'start' });
  try {
    const response = await fetch('/api/trace', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!response.ok) { const e = await response.json().catch(() => ({})); throw new Error(typeof e.detail === 'string' ? e.detail : 'The agent could not start'); }
    const reader = response.body.getReader(), decoder = new TextDecoder(); let buffer = '';
    for (;;) {
      const { value, done } = await reader.read(); if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let nl; while ((nl = buffer.indexOf('\n')) >= 0) { const line = buffer.slice(0, nl).trim(); buffer = buffer.slice(nl + 1); if (line) handle(JSON.parse(line), body); }
    }
    if (buffer.trim()) handle(JSON.parse(buffer), body);
  } catch (error) {
    $('#agent-orb').dataset.state = 'error'; setState('Stopped');
    $('#agent-note').textContent = error.message + '. Nothing you entered was lost; edit the claim and try again.';
    document.querySelector('.agent-step[data-status="running"]')?.setAttribute('data-status', 'failed');
  } finally {
    running = false; clearInterval(clock); $('#trace-run').disabled = false;
  }
}

function handle(e, body) {
  if (e.type === 'start') {
    $('#agent-note').textContent = e.ai ? `Model: ${e.model} · runs on this computer · no cloud, no API key` : 'Local language model offline: the agent continues with rule-based tools and says so at each step.';
    partial.text = body.text || '';
  } else if (e.type === 'step') updateStep(e);
  else if (e.type === 'data') {
    partial[e.key] = e.value;
    if (e.key === 'reading') renderClaim(e.value.input || body.text || exampleText(body), e.value);
    if (e.key === 'identities') { partial.identities = e.value; partial.identity = allSpecies(e.value); noteScopes(e.value); renderFork(e.value, [], [], null); }
    if (e.key === 'identity') { partial.identities = [e.value]; partial.identity = e.value; noteScopes([e.value]); renderFork([e.value], [], [], null); }
    if (e.key === 'search') {
      partial.cells = e.value.cells; partial.studies = e.value.studies;
      const topics = uniqueTopics(e.value.cells);
      renderFork(partial.identities, e.value.cells.map(c => ({ ...c, level: null })), topics, null);
      renderStudies(partial.identity, e.value.cells, partial.studies);
    }
    if (e.key === 'readings') {
      for (const a of e.value.added || []) { partial.studies.push(a); const c = (partial.cells || []).find(x => x.key === a.cell); if (c && !c.studies.includes(a.key)) c.studies.push(a.key); }
      for (const r of e.value.studies) { const st = partial.studies.find(s => s.key === r.key); if (st) st.reading = r.reading; }
      renderStudies(partial.identity, partial.cells, partial.studies);
    }
    if (e.key === 'grid') {
      for (const c of e.value.cells) { const cell = partial.cells.find(x => x.key === c.key); if (cell) { cell.level = c.level; cell.pooled = c.pooled; cell.challenge = c.challenge; cell.scope_set_aside = c.scope_set_aside; } }
      renderFork(partial.identities, partial.cells, uniqueTopics(partial.cells), e.value.splits);
    }
    if (e.key === 'verdict') { renderVerdict(e.value); requestAnimationFrame(() => $('#verdict-card').scrollIntoView({ behavior: 'smooth', block: 'center' })); }
  } else if (e.type === 'result') finish(e.trace);
  else if (e.type === 'error') throw new Error(e.message);
}

function allSpecies(identities) { return { label: identities.map(i => i.label).join(' + '), species: identities.flatMap(i => i.species) }; }
function uniqueTopics(cells) { const seen = new Set(), out = []; for (const c of cells) if (!seen.has(c.topic)) { seen.add(c.topic); out.push({ topic: c.topic }); } return out; }
function exampleText(body) { return examples.find(x => x.passage_id && x.passage_id === body.passage_id)?.text || ''; }

function finish(t) {
  trace = t;
  if (t.reading) renderClaim(t.input, t.reading);
  if (t.stopped) {
    $('#agent-orb').dataset.state = 'error'; setState('Needs a different claim');
    $('#agent-note').textContent = 'The agent needs ' + t.stopped + '. Try “Echinacea tea helps you get over a cold faster.”';
    $('#trace-actions').hidden = false; $('#trace-open-desk').hidden = true; return;
  }
  const more = (t.other_topics || []).filter(Boolean);
  if (more.length && lastRequest) {
    const row = el('div', 'more-uses'); row.append(el('span', null, `Also in the text (${more.length}) · trace one instead:`));
    for (const topic of more.slice(0, 12)) { const b = el('button', 'more-use', topic); b.type = 'button'; b.addEventListener('click', () => run({ ...lastRequest, topics: [topic], fresh: false })); row.append(b); }
    $('#claim-legend').append(row);
  }
  // Full studies (with reading windows) arrive with the final record.
  const identities = t.identities || [t.identity];
  partial.identity = allSpecies(identities);
  noteScopes(identities);
  renderFork(identities, t.cells, t.searched_topics, t.splits);
  renderStudies(partial.identity, t.cells, t.studies);
  if (t.verdict) renderVerdict(t.verdict);
  renderBasis(t.studies);
  renderLabelChecks(t);
  renderMoves(t);
  $('#agent-orb').dataset.state = 'done';
  setState(t.replayed ? 'Saved run replayed' : `Done in ${Math.round(t.elapsed_seconds)} s`);
  if (t.replayed) $('#agent-note').textContent = t.replay_note || 'Replayed from a saved run of the same claim with the same code. Use “Run again live” to watch the agent work.';
  if (t.replay_note && t.elapsed_seconds) { const s = Math.round(t.elapsed_seconds); $('#agent-clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')} when recorded`; }
  $('#trace-rerun').hidden = !t.replayed || Boolean(t.replay_note);
  $('#trace-open-desk').hidden = Boolean(t.replay_note);
  $('#trace-scope').textContent = t.scope || '';
  $('#trace-actions').hidden = false;
}

/* ---------- exports ---------- */
function download(name, type, text) { const a = el('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500); }
function briefMarkdown(t) {
  const lines = [`# Evidence trace: ${(t.identities || [t.identity]).map(i => i.label).join(' + ') || 'claim'}`, '', `> ${t.input.slice(0, 600).replace(/\n+/g, ' ')}`, '', `## Answer`, '', `**${t.verdict.headline}**`, ''];
  for (const s of t.verdict.sentences) lines.push(`- ${plainProse(s.text)} [${s.cites.join(', ')}]`);
  const checks = labelChecks(t);
  if (checks.length) { lines.push('', '### Before you trust the label', ''); for (const parts of checks) lines.push('- ' + labelCheckText(parts)); }
  lines.push('', '## Which plant? Which evidence?', '', '| Species | ' + t.searched_topics.map(x => x.topic).join(' | ') + ' |', '|---|' + t.searched_topics.map(() => '---|').join(''));
  for (const s of allSpecies(t.identities || [t.identity]).species) lines.push(`| ${s.common ? s.common + ' ' : ''}*${s.name}* | ` + t.searched_topics.map(x => { const c = t.cells.find(c => c.taxon_id === s.taxon_id && c.topic === x.topic); return c ? `${LEVEL[c.level][0]} (${c.key})` : '—'; }).join(' | ') + ' |');
  lines.push('', '## Studies read', '');
  for (const st of t.studies) { const r = st.reading || {}; lines.push(`- **${st.key}** ${st.species} · ${st.topic} — ${(st.title || '').replace(/<[^>]+>/g, '')} (${st.year || 'n.d.'}) ${st.url || ''}`, `  - ${DESIGN[r.design] || r.design}; ${FINDING[r.finding]?.[0] || r.finding}${r.quote && r.finding !== 'NOT_REPORTED' ? `: “${r.quote}”` : ''}`); }
  lines.push('', '---', t.scope || '', `Generated by FoliaTrace Evidence Trace (${t.version}) · model ${t.model || 'none'}`);
  return lines.join('\n');
}

/* ---------- boot ---------- */
async function boot() {
  try {
    const [ex, health, reader] = await Promise.all([
      fetch('/api/trace/examples').then(r => r.json()),
      fetch('/api/health').then(r => r.json()),
      fetch('/api/reader/status').then(r => r.json()).catch(() => ({ available: false })),
    ]);
    examples = ex.examples || [];
    const host = $('#trace-examples'); host.replaceChildren();
    for (const x of examples) {
      const b = el('button', 'example-chip'); b.type = 'button';
      b.append(el('span', null, x.label)); b.title = x.kind;
      b.addEventListener('click', () => {
        $('#trace-input').value = x.passage_id ? x.text + (x.text.length >= 400 ? ' …' : '') : x.text;
        $('#trace-input').dataset.passage = x.passage_id || '';
        run(x.passage_id ? { passage_id: x.passage_id } : { text: x.text });
      });
      host.append(b);
    }
    const engines = $('#trace-engines'); engines.replaceChildren();
    const item = (ok, name, detail) => { const li = el('li', ok ? 'ok' : 'off'); li.append(el('span', 'engine-dot'), el('b', null, name), el('span', null, detail)); return li; };
    if (health.replay) engines.append(
      item(true, 'Recorded runs', `${health.replay} runs of the local agent, replayed ${health.replay_speed || 5}× faster`),
      item(true, 'Qwen3-4B + MiniLM', 'recorded on a laptop'),
      item(true, 'No cloud AI · no API key', 'the full app runs on your own computer'));
    else engines.append(
      item(reader.available, 'Qwen3-4B reader', reader.available ? 'local · ready' : 'offline · rules take over'),
      item(health.reranker_installed, 'MiniLM cross-encoder', health.reranker_installed ? 'local · ready' : 'not installed'),
      item(true, (health.abstracts_available || 0).toLocaleString() + ' abstracts', health.offline ? 'searched on this computer' : 'on this computer · PubMed fills thin spots'),
      item(true, 'No cloud AI · no API key', health.offline ? 'nothing leaves this computer' : 'the claim stays here; only plant names and outcome words are looked up online'));
    fetch('/api/benchmarks').then(r => r.json()).then(m => {
      const t = m.trace_eval?.summary, ref = m.trace_reference?.summary; if (!t && !ref) return;
      const li = el('li', 'ok tested'); const a = el('a', null, 'see the evaluation'); a.href = '#evaluation';
      a.addEventListener('click', e => { e.preventDefault(); window.dispatchEvent(new CustomEvent('foliatrace:show-view', { detail: { view: 'evaluation' } })); });
      if (ref) li.append(el('span', 'engine-dot'), el('b', null, `Checked against NIH on ${ref.claims} reference claims`),
        el('span', null, `${ref.agree} agree · ${ref.partial} partial · ${ref.overclaim} overclaims ·`), a);
      else li.append(el('span', 'engine-dot'), el('b', null, `Tested on ${t.claims} labelled claims`),
        el('span', null, `AI reader finds ${t.ai_plus_rules.found}/${t.ai_plus_rules.gold_uses} claimed uses · rules alone ${t.rules_only.found}/${t.rules_only.gold_uses} ·`), a);
      engines.append(li);
      const sc = m.trace_scope?.summary;
      if (sc && sc.holdout) {
        const groups = ['regression', 'holdout', 'holdout2', 'paraphrase', 'codex4', 'codex6'].map(g => sc[g]).filter(Boolean);
        const sum = k => groups.reduce((n, g) => n + (g[k] || 0), 0);
        const li2 = el('li', 'ok tested'); li2.append(el('span', 'engine-dot'), el('b', null, `${sum('claims')} claims checked study by study, by hand`),
          el('span', null, `${sum('pass')} fully correct · ${sum('claims_with_misattribution')} with a citation that does not fit the claim`));
        engines.append(li2);
      }
    }).catch(() => {});
  } catch { /* the composer still works; errors appear when a run starts */ }
}

$('#trace-form').addEventListener('submit', event => {
  event.preventDefault();
  const text = $('#trace-input').value.trim(), passage = $('#trace-input').dataset.passage;
  if (passage) return run({ passage_id: passage });
  if (text.length < 3) { $('#trace-input').focus(); return; }
  run({ text });
});
$('#trace-input').addEventListener('input', () => { $('#trace-input').dataset.passage = ''; });
window.addEventListener('foliatrace:trace', event => {
  const d = event.detail || {}; if (!d.passage_id) return;
  $('#trace-input').value = (d.preview || '').slice(0, 600); $('#trace-input').dataset.passage = d.passage_id;
  run({ passage_id: d.passage_id, ...(d.topics && d.topics.length ? { topics: d.topics } : {}) });
});
$('#trace-input').addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) $('#trace-form').requestSubmit(); });
$('#trace-rerun').addEventListener('click', () => lastRequest && run({ ...lastRequest, fresh: true }));
$('#trace-new').addEventListener('click', () => { $('#trace-input').value = ''; $('#trace-input').dataset.passage = ''; document.body.classList.remove('trace-active'); $('#trace-run-area').hidden = true; window.scrollTo({ top: 0, behavior: 'smooth' }); $('#trace-input').focus(); });
$('#trace-open-desk').addEventListener('click', () => trace && window.dispatchEvent(new CustomEvent('foliatrace:open-run', { detail: { runId: trace.run_id } })));
$('#trace-download-json').addEventListener('click', () => trace && download(`foliatrace-trace-${trace.run_id}.json`, 'application/json', JSON.stringify(trace, null, 2)));
$('#trace-download-md').addEventListener('click', () => trace && download(`foliatrace-trace-${trace.run_id}.md`, 'text/markdown', briefMarkdown(trace)));
/* ---------- photo input (multimodal) ---------- */
function addPhotoStep(photo) {
  const li = el('li', 'agent-step photo-step'); li.dataset.status = 'done';
  const mark = el('span', 'step-mark'); mark.append(el('span', 'step-num', '0'));
  const body = el('div', 'step-body'), head = el('div', 'step-head');
  head.append(el('span', 'step-title', 'See the photo'), el('span', 'step-time', photo.elapsed_seconds < 1 ? '<1 s' : Math.round(photo.elapsed_seconds) + ' s'));
  body.append(head, el('p', 'step-tool', 'Windows OCR (offline, on this computer)'), el('p', 'step-detail', `${photo.lines} line${photo.lines === 1 ? '' : 's'} of text read from the image`));
  li.append(mark, body); $('#agent-steps').prepend(li);
}
function fileToDataUrl(blob) { return new Promise((resolve, reject) => { const r = new FileReader(); r.onload = () => resolve(r.result); r.onerror = reject; r.readAsDataURL(blob); }); }
async function readPhoto(blob, name) {
  if (running) return;
  if (blob.size > 8000000) { $('#photo-preview').hidden = false; $('#photo-title').textContent = 'This image is larger than 8 MB. Try a smaller photo.'; return; }
  $('#photo-img').src = await fileToDataUrl(blob);
  $('#photo-preview').hidden = false; $('#photo-preview').dataset.state = 'reading';
  $('#photo-title').textContent = 'Reading the photo…'; $('#photo-meta').textContent = name;
  try {
    const form = new FormData(); form.append('file', blob, name);
    const response = await fetch('/api/trace/image', { method: 'POST', body: form });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The photo could not be read');
    $('#trace-input').value = data.text; $('#trace-input').dataset.passage = '';
    $('#photo-preview').dataset.state = 'done';
    $('#photo-title').textContent = `Read ${data.lines} line${data.lines === 1 ? '' : 's'} of text from the photo`;
    $('#photo-meta').textContent = `${data.engine} · ${data.elapsed_seconds} s · check the text below, then the agent starts`;
    run({ text: data.text }, { photo: data });
  } catch (error) {
    $('#photo-preview').dataset.state = 'error';
    $('#photo-title').textContent = error.message;
    $('#photo-meta').textContent = 'Your text box is unchanged. You can also type or paste the words.';
  }
}
$('#trace-photo').addEventListener('change', event => { const f = event.target.files?.[0]; if (f) readPhoto(f, f.name); event.target.value = ''; });
$('#trace-sample-photo').addEventListener('click', async () => { const r = await fetch('/assets/samples/tea-label.jpg'); readPhoto(await r.blob(), 'sample-tea-label.jpg (rendered sample)'); });
$('#photo-clear').addEventListener('click', () => { $('#photo-preview').hidden = true; $('#photo-img').removeAttribute('src'); });
const composer = $('#trace-form');
composer.addEventListener('dragover', e => { if ([...(e.dataTransfer?.items || [])].some(i => i.type.startsWith('image/'))) { e.preventDefault(); composer.classList.add('dropping'); } });
composer.addEventListener('dragleave', () => composer.classList.remove('dropping'));
composer.addEventListener('drop', e => { const f = [...(e.dataTransfer?.files || [])].find(f => f.type.startsWith('image/')); composer.classList.remove('dropping'); if (f) { e.preventDefault(); readPhoto(f, f.name); } });
boot();
