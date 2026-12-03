'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let D, selectedTerm = null, currentDoc = 'pilot';

const FINDINGS = [
  ['FINDING', 'The seed was US-centric', 'The question says "the country" without naming it, so the seed had Medicare and Congress but no Covid, Brexit or climate terms. The first batch of answers added all three.'],
  ['FINDING', 'Covid dominates early answers', '176 of the first 500 answers have Covid-19 as their primary code. The term did not exist in the seed; the answers created it.'],
  ['BUG FIXED', 'Forward references were refused', '"Cost of living and inflation" pointed to a term proposed later in the same reply and was refused. Fixed after the pilot, with a test. The pilot run still carries it.'],
  ['OPEN', 'Rules can name missing terms', 'Some include/exclude rules send answers to labels that do not exist. The governance check covers ids, not labels quoted in rule text.'],
  ['OPEN', 'Parent threshold too loose', 'Calibrated on single answers, it grouped 9 of 13 top-level terms. Term centroids sit closer together than single answers do.'],
  ['COST', 'About $0.12 per 500 answers by API', 'About 9k input and 4k output tokens at Opus 5.5 prices, before thinking tokens. The pilot itself ran on fresh Haiku sub-agents.'],
];

async function init() {
  D = await (await fetch('data/site.json')).json();
  $('#snapshot').textContent = 'Snapshot ' + (D.commit || '');
  $('#commit').textContent = D.commit ? 'Commit ' + D.commit : '';
  renderOverview(); renderCodebook(); renderHypotheses(); renderPapers(); renderDocNav();
  $$('.nav-btn').forEach(b => b.onclick = () => { location.hash = '#' + b.dataset.view; });
  $$('[data-go]').forEach(b => b.onclick = () => { location.hash = '#' + b.dataset.go; });
  window.addEventListener('hashchange', route); route();
}

function route() {
  const h = decodeURIComponent(location.hash.slice(1)) || 'overview';
  let [view, arg] = h.split('/');
  if (!document.getElementById(view) || !$('#' + view).classList.contains('view')) view = 'overview';
  $$('.view').forEach(v => v.classList.toggle('active', v.id === view));
  $$('.nav-btn').forEach(b => { const on = b.dataset.view === view; b.classList.toggle('active', on); b.setAttribute('aria-current', on ? 'page' : 'false'); });
  if (view === 'docs') showDoc(arg || currentDoc);
  if (view === 'codebook' && arg) selectTerm(arg, false);
  window.scrollTo(0, 0);
}

const terms = () => Object.values(D.codebook.terms).filter(t => t.id !== 'ROOT');
const live = () => terms().filter(t => ['active', 'provisional'].includes(t.status));

function renderOverview() {
  const c = D.counts, L = live();
  const stats = [
    [c.answers, 'development answers coded so far'],
    [L.length, `codebook terms (${L.filter(t => t.status === 'active').length} active) from a 5-term seed`],
    [D.hypotheses.length, 'falsifiable hypotheses'],
    [D.papers.length, 'papers, each checked against OpenAlex'],
  ];
  $('#stat-grid').innerHTML = stats.map(x => `<div class="stat-card"><strong>${esc(x[0])}</strong><span>${esc(x[1])}</span></div>`).join('');
  $('#findings').innerHTML = FINDINGS.map(([k, b, p]) => `<div class="finding"><span class="tier-pill ${k === 'OPEN' ? 'pending' : k === 'BUG FIXED' ? 'b' : ''}">${k}</span><b>${esc(b)}</b><p>${esc(p)}</p></div>`).join('')
    + `<div class="finding" style="grid-column:1/-1"><p>Full write-up: <a href="#docs/pilot">Milestone 2 pilot</a> · Plan: <a href="#docs/plan">Codebook from the question alone</a></p></div>`;
}

function renderCodebook() {
  const cb = D.codebook, prim = D.counts.primary || {}, L = live();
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
  $$('#tree [data-term]').forEach(b => b.onclick = () => { location.hash = '#codebook/' + b.dataset.term; });

  const actions = [...new Set(cb.log.map(e => e.action))];
  $('#log-filter').innerHTML += actions.map(a => `<option value="${a}">${a.replace('_', ' ')}</option>`).join('');
  $('#log-filter').onchange = renderLog; renderLog();
}

const label = id => (D.codebook.terms[id] || {}).label || id;
const termLink = id => D.codebook.terms[id] && id !== 'ROOT' ? `<a href="#codebook/${id}">${esc(label(id))}</a>` : esc(id === 'ROOT' ? 'the question (root)' : id);

function describe(e) {
  const by = e.introduced_by ? ` <small>Source: ${esc(e.introduced_by === 'seed' ? 'seed (question only)' : e.introduced_by === 'review' ? 'review' : 'tag batch ' + e.introduced_by.split('_')[0])}</small>` : '';
  switch (e.action) {
    case 'add': return `Added ${termLink(e.term)} under ${termLink(e.parent)} as ${esc(e.status)}.${by}`;
    case 'refused': return `Refused proposal <strong>${esc(e.label)}</strong>: ${esc(e.why)}. Its answers were mapped to ${termLink(e.mapped_to)}.${by}`;
    case 'promote': return `Promoted ${termLink(e.term)} to active. <small>Evidence: ${esc(typeof e.evidence === 'string' ? e.evidence : `${e.evidence.uses} answers by answer ${e.evidence.window_end}`)}</small>`;
    case 'set_parent': return `Moved ${termLink(e.term)} from ${termLink(e.old)} to ${termLink(e.new)}. <small>Reason: ${esc(e.reason)}</small>`;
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
    <div class="detail-section"><h4>USE IN FIRST 500 ANSWERS</h4><p class="detail-copy">${prim} as primary code · ${any} in any position</p></div>
    <div class="detail-section"><h4>PLACE IN THE CODEBOOK</h4><div class="chips">
      <span class="chip" style="cursor:default">parent: ${t.parent === 'ROOT' ? 'root' : esc(label(t.parent))}</span>
      ${children.map(c => `<button class="chip" data-t="${c.id}">child: ${esc(c.label)}</button>`).join('')}
      ${(t.nearest || []).map(n => `<button class="chip" data-t="${n}">nearest: ${esc(label(n))}</button>`).join('')}</div></div>
    ${t.aliases && t.aliases.length ? `<div class="detail-section"><h4>ALIASES</h4><p class="detail-copy">${t.aliases.map(esc).join(' · ')}</p></div>` : ''}
    <div class="detail-section"><h4>HISTORY</h4><ul class="hist">${hist.map(e => `<li><span class="mono">v${e.version} · ${esc(e.action.replace('_', ' '))}</span>${describe(e)}</li>`).join('')}</ul></div>`;
  $$('#term-detail [data-t]').forEach(b => b.onclick = () => { location.hash = '#codebook/' + b.dataset.t; });
  if (window.innerWidth < 1100) $('#term-detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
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
