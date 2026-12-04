'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let D, RUN = null, selectedTerm = null, currentDoc = 'nhs1500';

const FINDINGS = [
  ['H9 PILOT', 'A schema from the question, then a graph', 'An agent read only the NHS question and proposed facets (part of the service, what went wrong, what should change) and the relations between them. Each answer is split into statements; the graph counts respondents per value and per relation.'],
  ['H9 RUN 2', 'Requiring "nothing to change" cut uncodable answers from 36 to 15', 'On the same 100 answers, schema v2 coded 22 of the 36 answers v1 could not place, and linked problems to fixes (rude or unhelpful, fixed by staff behaviour change). But v2 dropped the praise/criticism facet that v1 had.'],
  ['NHS RUN', 'No saturation on longer answers', 'Over all 1,500 NHS dev answers, each 500-answer window added 11-13 new active terms (49 live terms at the end). The stopping rule needs fewer than 2 per 1,000.'],
  ['NHS RUN', '37% of "improve" answers are praise', 'Once "no suggestion or praise" was split, praise grew its own subtree: staff manner, punctuality, communication, reliability. Many people explain their rating instead of suggesting a change.'],
  ['FIXED', 'Review terms could not name each other', 'A review split was refused and 99 answers were sent to the wrong term. Fixed, and the run rebuilt by exactly replaying all saved agent replies.'],
  ['OPEN', 'Same text under two terms', '"Did not answer" sits under two terms because a review assignment did not update the text cache. Fixed for future runs; this run keeps the split.'],
  ['OPEN', 'Thresholds too loose for term centroids', 'On both datasets the merge and parent flags fire on nearly every pair of terms, because they are calibrated on single answers. Next fix: calibrate on centroids.'],
  ['FINDING', 'The BES seed was US-centric', 'The question says "the country" without naming it, so the seed had Medicare and Congress but no Covid, Brexit or climate terms. The first batch of answers added all three.'],
];

async function init() {
  D = await (await fetch('data/site.json')).json();
  setRun(D.runs[0].id);
  $('#snapshot').textContent = 'Snapshot ' + (D.commit || '');
  $('#commit').textContent = D.commit ? 'Commit ' + D.commit : '';
  $('#run-switch').innerHTML = D.runs.map(r => `<button class="nav-btn" data-run="${r.id}">${esc(r.name)}</button>`).join('');
  $$('#run-switch [data-run]').forEach(b => b.onclick = () => { location.hash = '#codebook/' + b.dataset.run; });
  renderOverview(); renderCodebook(); if (D.qgraph && D.qgraph.length) initGraph(); renderHypotheses(); renderPapers(); renderDocNav();
  $$('#main-nav .nav-btn').forEach(b => b.onclick = () => { location.hash = '#' + b.dataset.view; });
  $$('[data-go]').forEach(b => b.onclick = () => { location.hash = '#' + b.dataset.go; });
  window.addEventListener('hashchange', route); route();
}

function route() {
  const h = decodeURIComponent(location.hash.slice(1)) || 'overview';
  let [view, arg] = h.split('/');
  if (!document.getElementById(view) || !$('#' + view).classList.contains('view')) view = 'overview';
  $$('.view').forEach(v => v.classList.toggle('active', v.id === view));
  $$('#main-nav .nav-btn').forEach(b => { const on = b.dataset.view === view; b.classList.toggle('active', on); b.setAttribute('aria-current', on ? 'page' : 'false'); });
  if (view === 'docs') showDoc(arg || currentDoc);
  if (view === 'graph' && D.qgraph && D.qgraph.length) {
    const [r, f, t] = (arg || '').split(':');
    if (r && r !== QG.id && D.qgraph.some(x => x.id === r)) { QG = D.qgraph.find(x => x.id === r); renderGraph(); }
    if (f && t) selectValue(f + ':' + t, false); else if (r) selectValue(null, false);
  }
  if (view === 'codebook') {
    const [r, t] = (arg || '').split(':');
    if (r && r !== RUN.id && D.runs.some(x => x.id === r)) { setRun(r); renderCodebook(); }
    if (t) selectTerm(t, false); else if (r) clearTerm();
  }
  window.scrollTo(0, 0);
}

function setRun(id) {
  RUN = D.runs.find(r => r.id === id) || D.runs[0];
  D.codebook = RUN.codebook; D.counts = RUN.counts;
}
function clearTerm() {
  selectedTerm = null;
  $$('#tree .node').forEach(n => n.classList.remove('selected'));
  $('#term-detail').innerHTML = '<div class="empty-detail"><div class="empty-glyph">◉</div><strong>Select a term</strong><p>Its definition, include and exclude rules, distinctness test and change history appear here.</p></div>';
}
const terms = () => Object.values(D.codebook.terms).filter(t => t.id !== 'ROOT');
const live = () => terms().filter(t => ['active', 'provisional'].includes(t.status));

function renderOverview() {
  const nLive = r => Object.values(r.codebook.terms).filter(t => t.id !== 'ROOT' && ['active', 'provisional'].includes(t.status)).length;
  const stats = [
    [D.runs.length, 'datasets piloted (' + D.runs.map(r => r.counts.answers).join(' + ') + ' answers coded)'],
    [D.runs.map(nLive).join(' / '), 'codebook terms grown from 5-term seeds (' + D.runs.map(r => r.id.toUpperCase()).join(' / ') + ')'],
    [D.hypotheses.length, 'falsifiable hypotheses'],
    [D.papers.length, 'papers, each checked against OpenAlex'],
  ];
  $('#stat-grid').innerHTML = stats.map(x => `<div class="stat-card"><strong>${esc(x[0])}</strong><span>${esc(x[1])}</span></div>`).join('');
  $('#findings').innerHTML = FINDINGS.map(([k, b, p]) => `<div class="finding"><span class="tier-pill ${k === 'OPEN' ? 'pending' : k === 'FIXED' ? 'b' : ''}">${k}</span><b>${esc(b)}</b><p>${esc(p)}</p></div>`).join('')
    + `<div class="finding" style="grid-column:1/-1"><p>Write-ups: <a href="#graph">H9 question graph</a> · <a href="#docs/h9v2">H9 run 2</a> · <a href="#docs/h9pilot">H9 pilot</a> · <a href="#docs/h9plan">H9 plan</a> · <a href="#docs/nhs1500">NHS full dev run</a> · <a href="#docs/nhs">NHS pilot</a> · <a href="#docs/pilot">BES pilot</a> · Plan: <a href="#docs/plan">Codebook from the question alone</a></p></div>`;
}

function renderCodebook() {
  const cb = D.codebook, prim = D.counts.primary || {}, L = live();
  $$('#run-switch [data-run]').forEach(b => b.classList.toggle('active', b.dataset.run === RUN.id));
  $('#run-note').innerHTML = `${esc(RUN.note)} · ${D.counts.answers} answers, ${D.counts.distinct_texts} distinct texts · <a href="#docs/${RUN.doc}">write-up</a>`;
  $('#bar-note').textContent = `HIERARCHY · bar = answers with this primary code (of ${D.counts.answers})`;
  $('#question').textContent = cb.question;
  $('#term-count').textContent = L.length;
  const max = Math.max(...L.map(t => prim[t.id] || 0), 1);
  const kids = p => L.filter(t => t.parent === p).sort((a, b) => (prim[b.id] || 0) - (prim[a.id] || 0) || a.label.localeCompare(b.label));
  const rows = [];
  const walk = (p, d) => kids(p).forEach(t => {
    const n = prim[t.id] || 0;
    rows.push(`<button class="node d${d} ${t.status}" data-term="${t.id}"><span class="lab">${d ? '<span class="elbow">└</span>' : ''}<i class="key-dot ${t.status === 'active' ? 'active-dot' : 'provisional-dot'}"></i><strong>${esc(t.label)}</strong><span class="tid">${t.id}</span></span><span class="bar"><i style="width:${(100 * n / max).toFixed(1)}%"></i></span><span class="n">${n}</span></button>`);
    walk(t.id, d + 1);
  });
  walk('ROOT', 0);
  const unc = prim.UNCODABLE || 0;
  rows.push(`<div class="node d0" style="cursor:default"><span class="lab"><i class="key-dot" style="background:#c9cfd1"></i><strong class="muted">Uncodable</strong></span><span class="bar"><i style="width:${(100 * unc / max).toFixed(1)}%;background:#c9cfd1"></i></span><span class="n">${unc}</span></div>`);
  $('#tree').innerHTML = rows.join('');
  $$('#tree [data-term]').forEach(b => b.onclick = () => { location.hash = '#codebook/' + RUN.id + ':' + b.dataset.term; });
  clearTerm();

  const actions = [...new Set(cb.log.map(e => e.action))];
  $('#log-filter').innerHTML = '<option value="all">All actions</option>' + actions.map(a => `<option value="${a}">${a.replace('_', ' ')}</option>`).join('');
  $('#log-filter').onchange = renderLog; renderLog();
}

const label = id => (D.codebook.terms[id] || {}).label || id;
const termLink = id => D.codebook.terms[id] && id !== 'ROOT' ? `<a href="#codebook/${RUN.id}:${id}">${esc(label(id))}</a>` : esc(id === 'ROOT' ? 'the question (root)' : id);

function describe(e) {
  const by = e.introduced_by ? ` <small>Source: ${esc(e.introduced_by === 'seed' ? 'seed (question only)' : e.introduced_by === 'review' ? 'review' : 'tag batch ' + e.introduced_by.split('_')[0])}</small>` : '';
  switch (e.action) {
    case 'add': return `Added ${termLink(e.term)} under ${termLink(e.parent)} as ${esc(e.status)}.${by}`;
    case 'refused': return `Refused proposal <strong>${esc(e.label)}</strong>: ${esc(e.why)}. Its answers were mapped to ${termLink(e.mapped_to)}.${by}`;
    case 'promote': return `Promoted ${termLink(e.term)} to active. <small>Evidence: ${esc(typeof e.evidence === 'string' ? e.evidence : `${e.evidence.uses} answers by answer ${e.evidence.window_end}`)}</small>`;
    case 'set_parent': return `Moved ${termLink(e.term)} from ${termLink(e.old)} to ${termLink(e.new)}. <small>Reason: ${esc(e.reason)}</small>`;
    case 'set_rule': return `Rewrote the ${esc(e.field)} rule of ${termLink(e.term)}. <small>Reason: ${esc(e.reason)}</small>`;
    case 'version': return `Codebook version ${e.version + 1} frozen (${esc(e.note)}).`;
    default: return esc(JSON.stringify(e));
  }
}

function renderLog() {
  const f = $('#log-filter').value;
  $('#log').innerHTML = D.codebook.log.filter(e => f === 'all' || e.action === f).map(e =>
    `<div class="log-row"><span class="v">v${e.version}</span><span class="act ${e.action}">${esc(e.action.replace('_', ' '))}</span><p>${describe(e)}</p></div>`).join('');
}

function selectTerm(id, push = true) {
  const t = D.codebook.terms[id]; if (!t) return;
  selectedTerm = id;
  $$('#tree .node').forEach(n => n.classList.toggle('selected', n.dataset.term === id));
  const prim = (D.counts.primary || {})[id] || 0, any = (D.counts.any || {})[id] || 0;
  const hist = D.codebook.log.filter(e => [e.term, e.new, e.old, e.mapped_to].includes(id));
  const children = live().filter(x => x.parent === id);
  $('#term-detail').innerHTML = `
    <div class="detail-type"><i class="key-dot ${t.status === 'active' ? 'active-dot' : 'provisional-dot'}"></i>${esc(t.status)} · ${t.id}</div>
    <div class="detail-title">${esc(t.label)}</div>
    <p class="detail-copy">${esc(t.definition)}</p>
    <div class="term-rule"><h4>INCLUDE</h4><p>${esc(t.include)}</p></div>
    <div class="term-rule"><h4>EXCLUDE</h4><p>${esc(t.exclude)}</p></div>
    <div class="term-rule"><h4>DISTINCTNESS TEST</h4><p>${esc(t.distinct_test)}</p></div>
    ${examplesHtml(id)}
    <div class="detail-section"><h4>USE IN FIRST ${D.counts.answers} ANSWERS</h4><p class="detail-copy">${prim} as primary code · ${any} in any position</p></div>
    <div class="detail-section"><h4>PLACE IN THE CODEBOOK</h4><div class="chips">
      <span class="chip" style="cursor:default">parent: ${t.parent === 'ROOT' ? 'root' : esc(label(t.parent))}</span>
      ${children.map(c => `<button class="chip" data-t="${c.id}">child: ${esc(c.label)}</button>`).join('')}
      ${(t.nearest || []).map(n => `<button class="chip" data-t="${n}">nearest: ${esc(label(n))}</button>`).join('')}</div></div>
    ${t.aliases && t.aliases.length ? `<div class="detail-section"><h4>ALIASES</h4><p class="detail-copy">${t.aliases.map(esc).join(' · ')}</p></div>` : ''}
    <div class="detail-section"><h4>HISTORY</h4><ul class="hist">${hist.map(e => `<li><span class="mono">v${e.version} · ${esc(e.action.replace('_', ' '))}</span>${describe(e)}</li>`).join('')}</ul></div>`;
  $$('#term-detail [data-t]').forEach(b => b.onclick = () => { location.hash = '#codebook/' + RUN.id + ':' + b.dataset.t; });
  if (window.innerWidth < 1100) $('#term-detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function examplesHtml(id) {
  const ex = ((RUN.examples || {})[id] || {}).examples || [];
  if (!ex.length) return '';
  return `<div class="detail-section"><h4>EXAMPLE ANSWERS</h4><ul class="examples">${ex.map(e =>
    `<li>“${esc(e.text)}”${e.n > 1 ? `<span>×${e.n}</span>` : ''}</li>`).join('')}</ul>
    <p class="ex-note">Most common wordings among answers with this primary code, by a fixed rule; possible names and sensitive health content are excluded. <a href="#docs/${RUN.doc}">How they were chosen</a></p></div>`;
}

// ---------------------------------------------------------------- H9 question graph
let QG = null, QSEL = null;
const REL_COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#6a4ce2'];   // fixed categorical order
function initGraph() {
  QG = D.qgraph[0];
  $('#qg-switch').innerHTML = D.qgraph.map(r => `<button class="nav-btn" data-qg="${r.id}">${esc(r.name)}</button>`).join('');
  $$('#qg-switch [data-qg]').forEach(b => b.onclick = () => { location.hash = '#graph/' + b.dataset.qg; });
  $('#qg-min').onchange = () => { drawGraph(); selectValue(QSEL, false); };
  renderGraph();
}
const qVal = id => { const [f] = id.split(':'); return (QG.vocab[f] || []).find(v => v.id === id); };
const qN = id => { const n = QG.graph.nodes.find(x => `${x.facet}:${x.term}` === id); return n ? n.respondents : 0; };
const qLink = id => { const v = qVal(id); return v ? `<button class="vlink" data-v="${esc(id)}">${esc(v.label.replace(/_/g, ' '))}</button>` : esc(id); };
const qLabel = s => String(s).replace(/_/g, ' ');

function renderGraph() {
  const s = QG.schema;
  $$('#qg-switch [data-qg]').forEach(b => b.classList.toggle('active', b.dataset.qg === QG.id));
  $('#qg-note').textContent = QG.note;
  $('#qg-answers').textContent = QG.answers;
  $('#qg-question').textContent = s.question;
  $('#qg-intent').textContent = 'Intent: ' + s.intent;
  $('#qg-facets').innerHTML = s.facets.map(f => `<div class="qg-facet"><b>${esc(f.name)}</b><span class="card-id">${esc(f.id)} · ${f.cardinality === 'one' ? 'every statement' : 'optional'}</span><p>${esc(f.captures)}</p><p><i>Distinct because:</i> ${esc(f.distinct_test)}</p></div>`).join('')
    + `<div class="qg-rel"><strong>Relations:</strong> ${s.relations.map(r => `${esc(r.from)} <em>${esc(r.name)}</em> ${esc(r.to)}`).join(' · ')}<br><strong>One statement:</strong> ${esc(s.statement_rule)}<br><strong>This run:</strong> ${QG.graph.statements} statements from ${QG.answers - QG.graph.uncodable} coded answers; ${QG.graph.uncodable} answers uncodable.</div>`;
  $('#qg-legend').innerHTML = s.relations.map((r, i) => `<span><i style="background:${REL_COLORS[i]}"></i>${esc(r.from)} ${esc(r.name)} ${esc(r.to)}</span>`).join('');
  drawGraph();
  $('#qg-rows').innerHTML = QG.graph.edges.slice(0, 40).map(e => `<tr><td>${e.respondents}</td><td>${qLink(e.source)} <em>${esc(e.name)}</em> ${qLink(e.target)}</td></tr>`).join('');
  bindValueLinks('#qg-rows');
  selectValue(null, false);
}

function drawGraph() {
  const s = QG.schema, min = +$('#qg-min').value;
  // the facet with most relations goes in the middle column
  const deg = f => s.relations.filter(r => r.from === f.id || r.to === f.id).length;
  const fac = [...s.facets].sort((a, b) => deg(b) - deg(a));
  const cols = fac.length === 3 ? [fac[1], fac[0], fac[2]] : fac;
  const W = 1040, top = 40, step = 34, padX = 235;
  const colX = i => cols.length === 1 ? W / 2 : padX + i * (W - 2 * padX) / (cols.length - 1);
  const pos = {};
  let H = 0;
  cols.forEach((f, i) => {
    const vals = (QG.vocab[f.id] || []).filter(v => qN(v.id) > 0).sort((a, b) => qN(b.id) - qN(a.id));
    vals.forEach((v, j) => { pos[v.id] = { x: colX(i), y: top + 16 + j * step, side: i === 0 ? -1 : i === cols.length - 1 ? 1 : 0 }; });
    H = Math.max(H, top + 16 + vals.length * step);
  });
  const edges = QG.graph.edges.filter(e => e.respondents >= min && pos[e.source] && pos[e.target]);
  const maxE = Math.max(1, ...QG.graph.edges.map(e => e.respondents)), maxN = Math.max(1, ...QG.graph.nodes.map(n => n.respondents));
  const relIdx = Object.fromEntries(s.relations.map((r, i) => [r.id, i]));
  const path = (a, b) => { const mx = (a.x + b.x) / 2; return `M${a.x},${a.y} C${mx},${a.y} ${mx},${b.y} ${b.x},${b.y}`; };
  let g = `<svg viewBox="0 0 ${W} ${H + 10}" width="100%" role="img" aria-label="Graph of facet values and relations">`;
  cols.forEach((f, i) => { g += `<text class="col" x="${colX(i)}" y="18" text-anchor="middle">${esc(f.name.toUpperCase())}</text>`; });
  edges.forEach(e => {
    g += `<path class="e" data-s="${esc(e.source)}" data-t="${esc(e.target)}" d="${path(pos[e.source], pos[e.target])}" stroke="${REL_COLORS[relIdx[e.relation]] || '#999'}" stroke-width="${(1.5 + 9 * e.respondents / maxE).toFixed(1)}"><title>${esc(qLabel(e.source_label))} ${esc(e.name)} ${esc(qLabel(e.target_label))}: ${e.respondents} respondents</title></path>`;
  });
  Object.entries(pos).forEach(([id, p]) => {
    const v = qVal(id), n = qN(id), r = 4 + 13 * Math.sqrt(n / maxN);
    const tx = p.side < 0 ? p.x - r - 6 : p.x + r + 6, anchor = p.side < 0 ? 'end' : 'start';
    g += `<g class="n" data-v="${esc(id)}" tabindex="0"><circle cx="${p.x}" cy="${p.y}" r="${r.toFixed(1)}" fill="${v.status === 'active' ? '#4c9385' : '#d1a45c'}" stroke="#fff" stroke-width="2"/><text x="${tx}" y="${p.y + 4}" text-anchor="${anchor}">${esc(qLabel(v.label))} · ${n}</text><title>${esc(qLabel(v.label))}: ${n} respondents (${v.status})</title></g>`;
  });
  $('#qg-svg').innerHTML = g + '</svg>';
  $$('#qg-svg .n').forEach(n => { n.onclick = () => go(n.dataset.v); n.onkeydown = ev => { if (ev.key === 'Enter') go(n.dataset.v); }; });
}
const go = id => { location.hash = '#graph/' + QG.id + ':' + id; };
function bindValueLinks(sel) { $$(sel + ' [data-v]').forEach(b => b.onclick = () => go(b.dataset.v)); }

function selectValue(id, push = true) {
  QSEL = id && qVal(id) ? id : null;
  $$('#qg-svg .n').forEach(n => { n.classList.toggle('sel', n.dataset.v === QSEL); });
  $$('#qg-svg .e').forEach(e => { const on = QSEL && (e.dataset.s === QSEL || e.dataset.t === QSEL); e.classList.toggle('hi', !!on); e.classList.toggle('dim', !!QSEL && !on); });
  if (!QSEL) {
    $('#qg-detail').innerHTML = '<div class="empty-detail"><div class="empty-glyph">◉</div><strong>Select a value</strong><p>Its definition, rules, the relations it takes part in, example answers and how it entered the vocabulary appear here.</p></div>';
    return;
  }
  const v = qVal(QSEL), [f] = QSEL.split(':'), fac = QG.schema.facets.find(x => x.id === f);
  const rel = QG.graph.edges.filter(e => e.source === QSEL || e.target === QSEL);
  const ex = QG.examples[QSEL] || [];
  const tid = QSEL.split(':')[1];
  const log = QG.log.filter(e => e.facet === f && (e.term === tid || (e.action === 'refused' && e.mapped_to === tid)));
  const near = (v.nearest || []).map(x => qLink(f + ':' + x)).join(', ');
  $('#qg-detail').innerHTML = `<div class="detail-type">${esc(fac ? fac.name : f)} · ${esc(v.status)}</div><div class="detail-title">${esc(qLabel(v.label))}</div>
    <p class="detail-copy">${esc(v.definition)}</p>
    <div class="term-rule"><h4>INCLUDE</h4><p>${esc(v.include)}</p></div><div class="term-rule"><h4>EXCLUDE</h4><p>${esc(v.exclude)}</p></div>
    <div class="detail-section"><h4>RESPONDENTS</h4><p class="detail-copy">${qN(QSEL)} of ${QG.answers} answers in this run.</p></div>
    <div class="detail-section"><h4>RELATIONS (${rel.length})</h4>${rel.slice(0, 12).map(e => `<div class="qg-edge-row"><span>${qLink(e.source)} <em>${esc(e.name)}</em> ${qLink(e.target)}</span><b>${e.respondents}</b></div>`).join('') || '<p class="detail-copy">None in this run.</p>'}</div>
    ${ex.length ? `<div class="detail-section"><h4>EXAMPLE ANSWERS</h4><ul class="examples">${ex.map(t => `<li>“${esc(t)}”</li>`).join('')}</ul><p class="ex-note">Most common wordings among answers whose first statement uses this value, by a fixed rule; possible names and sensitive health content are excluded.</p></div>` : ''}
    <div class="detail-section"><h4>HOW IT ENTERED</h4><p class="detail-copy">${v.introduced_by === 'schema' ? 'Starter value from the schema agent, which saw only the question.' : 'Proposed while encoding (' + esc(v.introduced_by) + ').'}${near ? ' Nearest values named: ' + near + '.' : ''}</p>${v.distinct_test && v.distinct_test !== 'first value' ? `<p class="detail-copy"><i>Distinctness test:</i> ${esc(v.distinct_test)}</p>` : ''}
    <ul class="hist">${log.map(e => `<li><span class="mono">${esc(e.action)}${e.at ? ' · ' + esc(e.at.slice(0, 16).replace('T', ' ')) : ''}</span>${e.action === 'promote' ? 'Promoted to active (' + esc((e.evidence || {}).respondents) + ' respondents).' : e.action === 'add' ? 'Added as ' + esc(e.status) + '.' : esc(e.why || '')}</li>`).join('')}</ul></div>`;
  bindValueLinks('#qg-detail');
  if (push) go(QSEL);
}

function renderHypotheses() {
  $('#hyp-count').textContent = D.hypotheses.length;
  const tracks = { P: 'Prediction-powered', G: 'Graph-assisted', A: 'Active review', 'G/A': 'Graph + active', L: 'LLM pipeline' };
  const md = s => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>');
  $('#hyp-list').innerHTML = D.hypotheses.map(h => {
    const st = h.status.split(/[:\s]/)[0];
    return `<div class="hyp"><div class="hid">${esc(h.id)}<small>${esc(tracks[h.track] || h.track)}</small></div><div>
      <h3>${md(h.hypothesis)}</h3>
      <dl><dt>STATUS</dt><dd><span class="status-pill ${st}">${esc(st)}</span> ${md(h.status.slice(st.length).replace(/^[:\s]+/, ''))}</dd>
      <dt>BASELINE</dt><dd>${md(h.baseline)}</dd><dt>DECIDED BY</dt><dd>${md(h.outcome)}</dd>
      <dt>CHECKED BY</dt><dd>${md(h.check)}</dd><dt>NOVELTY</dt><dd>${md(h.novelty)}</dd></dl></div></div>`;
  }).join('');
}

function renderPapers() {
  $('#paper-count').textContent = D.papers.length;
  $('#papers-checked').textContent = 'Checked ' + D.papers_checked + '.';
  $('#strand-filter').innerHTML += D.strands.map(s => `<option value="${s}">${s.replace(/_/g, ' ')}</option>`).join('');
  const draw = () => {
    const q = $('#paper-search').value.toLowerCase(), s = $('#strand-filter').value;
    const rows = D.papers.filter(p => (s === 'all' || p.strand === s) && (!q || [p.title, p.authors, p.venue].join(' ').toLowerCase().includes(q)));
    $('#paper-results').textContent = `${rows.length} of ${D.papers.length} papers`;
    $('#paper-rows').innerHTML = rows.map(p => `<tr><td><div class="paper-title">${p.doi ? `<a href="https://doi.org/${esc(p.doi)}" target="_blank" rel="noopener">${esc(p.title)}</a>` : esc(p.title)}</div><div class="paper-sub">${esc(p.doi || '')}${p.open_access ? ' · open access' : ''}${p.in_memo ? ' · cited in memo' : ''}</div></td><td>${esc(p.venue)}<div class="paper-sub">${esc(p.year)}</div></td><td>${esc(p.authors)}</td><td><span class="status-tag">${esc((p.strand || '').replace(/_/g, ' '))}</span></td></tr>`).join('');
  };
  $('#paper-search').oninput = draw; $('#strand-filter').onchange = draw; draw();
}

function renderDocNav() {
  let g = '', h = '';
  D.docs.forEach(d => { if (d.group !== g) { g = d.group; h += `<div class="grp">${esc(g)}</div>`; } h += `<a href="#docs/${d.id}" data-doc="${d.id}">${esc(d.title)}</a>`; });
  $('#doc-nav').innerHTML = h;
}

function showDoc(id) {
  const d = D.docs.find(x => x.id === id) || D.docs[0];
  currentDoc = d.id;
  $$('#doc-nav a').forEach(a => a.classList.toggle('active', a.dataset.doc === d.id));
  $('#doc-body').innerHTML = `<div class="doc-src"><span>${esc(d.path)}</span><a href="${esc(d.url)}" target="_blank" rel="noopener">View on GitHub ↗</a></div>` + d.html;
}

init().catch(e => { document.querySelector('main').insertAdjacentHTML('afterbegin', `<p style="padding:30px">Could not load site data: ${esc(e.message)}</p>`); });
