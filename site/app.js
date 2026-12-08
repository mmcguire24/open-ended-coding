'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let D, RUN = null, selectedTerm = null, currentDoc = 'nhs1500';

const FINDINGS = [   // [tag, headline, text, doc id]; newest first
  ['H10–H12 ENTITIES', 'Named entities are reliable but sparse; cross-question links fail their tests', 'Names linked to Wikidata on 25,000 ANES 2020 answers to five questions, joined by respondent to the public closed items. Extraction reproduces (α 0.89, persons 0.97), but only 36 % of answers name anything specific. All three pre-stated graph tests fail: KB-checked party attribution tracks knowledge no better than answer length (H10), cross-question links add nothing to vote prediction while embeddings win easily (H11), and entity classes are no more stable 2016→2020 than flat codes (H12). The descriptive issue-ownership test shows what crossing questions can reveal: COVID-19, the most-named problem, is tied to neither party, while Trump as a problem carries into Republican dislikes for a third of respondents and Social Security into Democratic likes at eight times chance.', 'h10entities'],
  ['H9 ANES', 'On party dislikes, extended + chains adds nothing', 'The same procedure on ANES "what do you dislike about the party": only 1 of 5 schemas asked for chains (inflation: 5 of 5), so no link was added; the one proposed facet, comparison to the other party, was used in 2.6 % of answers and failed the 3 % gate. The schema stays as it was. About a quarter of fresh answers (53 of 200) still have a missed point, spread over many small kinds.', 'h9xanes'],
  ['H9 COMBINED R2', 'With a shared value map, links raise chain recall but not the score', 'Second round of the combined run on 400 new answers, with both arms scored against one value map. Links lifted the hand-coded chains recovered from 52 to 74 of 333 (25 of 40 link edges right), but edge F1 moved by only +0.004 (CI −0.008 to +0.016), because only about 15 % of answers get a link. Link reliability stayed below the gate (α 0.45, CI 0.20–0.66 on 100 answers). Pooled over 600 answers, the links\' own effect is +0.0075 (CI +0.0003 to +0.014).', 'h9cx2stepf'],
  ['H9 COMBINED', 'Extended facets plus chain links: no gain, and links are unreliable', 'Run 6\'s extended schema with chain links added, encoded with its vocabulary frozen (5 minutes instead of 35). On the same 200 fresh answers it scored below the extended schema alone (−0.022, CI includes 0), because one value was aligned differently; with a shared value map it was +0.006. Links were mostly right (14 of 17) but rare, and their α fell to 0.39. The extended schema is the best graph so far (F1 0.665, +0.034 over its star).', 'h9cxstepf'],
  ['H9 CHAINS', 'Links between statements pass the graph test, but add little', 'A schema that lets a facet link to itself lets the encoder draw cause → cause chains where an answer states them (19 % of answers; link α 0.70). On 200 fresh inflation answers the chain graph beat the star (+0.036, CI +0.010 to +0.062), the pre-stated rule. But the graph without links did almost as well (+0.033); the links themselves added +0.009 (CI includes 0). 20 of 32 drawn links match the hand-coded chains.', 'h9cstepf'],
  ['H9 EXTENSION', 'New facets from missed points: reliable, but no help to the graph', 'An audit of missed points proposed three facets; two passed the use, overlap and reliability gates (perceived motive α 0.87, policy instrument α 0.92). On 200 fresh inflation answers the extended graph beat the star (+0.030, CI +0.008 to +0.052), but the original schema did too (+0.028): the extension added +0.007 (CI includes 0). The win reverses when the alignment maps "stimulus spending" to demand instead of government spending.', 'h9xstepf'],
  ['H9 STEP F', 'The graph did not beat a star of causes', 'On 200 inflation narratives with hand-coded causal graphs, edge F1 graph − star = −0.013 (−0.029 to +0.002). The question-only schema has no cause → cause relation, so it cannot draw chains like Covid → supply.', 'h9stepf'],
  ['H9 BES FRESH', 'H9\'s recall advantage replicates on fresh data', 'On 10,000 unused BES answers H9 recovered 24 of 46 categories against B1\'s 16 (+0.17), but its AMI stayed lower (−0.038). A split review split nothing: the merged "cost of living / economy" value was not flagged, and the model kept it when asked.', 'h9fresh'],
  ['H9 / H8 BES', 'Confirmatory test: H8 rejected, H9 mixed', 'H9 beat every method on category recovery (23 of 44, rare 12 of 31) but lost to the one-shot codebook B1 on AMI (0.84 vs 0.88). H8 tied the baselines on recovery and did no better than a probe that saw no answers.', 'h89bes'],
  ['FACETS', 'Weak facets fail on whether to fill them, not on which value', 'Where both codings fill ANES target, MIP direction or CFPB consequence, they agree at α 0.70–0.88; the drop to 0.43–0.69 comes from one coding filling the facet and the other not. Scoring only the first value lifts topic facets (+0.05 to +0.11) but not these.', 'h9alpha1'],
  ['OPEN', 'Links are right but rare and unreliable', 'Two thirds of chain links match the hand-coded chains, but only about 15 % of answers get one, and link α sits between 0.4 and 0.7 across three checks. Next: ask the encoder to quote the connecting words for each link and check them in code; or keep links as a descriptive layer. Also open: hierarchical values (named actors such as Biden under federal government), see the plan\'s follow-ups.', 'h9cx2stepf'],
];

async function init() {
  D = await (await fetch('data/site.json', { cache: 'no-cache' })).json();   // always revalidate: results change often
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
  $('#findings').innerHTML = FINDINGS.map(([k, b, p, d]) => `<div class="finding"><span class="tier-pill ${k === 'OPEN' ? 'pending' : k === 'FIXED' ? 'b' : ''}">${k}</span><b>${esc(b)}</b><p>${esc(p)}</p>${d ? `<a class="finding-link" href="#docs/${d}">Read the write-up →</a>` : ''}</div>`).join('')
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
let QG = null, QSEL = null, QPARTY = '';
// one group's view of a run (ANES: only the answers about one party). Node and edge counts become that group's
// counts; dot area and line width keep the full run's scale so the views can be compared by eye.
function partyView(base, gname) {
  const pick = x => ({ ...x, respondents: (x.by_group || {})[gname] || 0, by_group: undefined });
  const g = base.graph;
  return { ...base, answers: g.groups.answers[gname], party: gname,
    scaleN: Math.max(1, ...g.nodes.map(n => n.respondents)), scaleE: Math.max(1, ...g.edges.map(e => e.respondents)),
    graph: { ...g, groups: null, nodes: g.nodes.map(pick).filter(n => n.respondents),
      edges: g.edges.map(pick).filter(e => e.respondents).sort((a, b) => b.respondents - a.respondents) } };
}
const REL_COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#6a4ce2'];   // fixed categorical order
// datasets, by run-id prefix, in display order; a run's name is "dataset · run" and the picker shows the run part
const QDS = [['narr', 'Inflation narratives'], ['cfpb', 'CFPB student loans'], ['mip', 'ANES most important problem'],
             ['anes', 'ANES party dislikes'], ['v', 'NHS patient feedback']];
const dsOf = id => (QDS.find(([k]) => id.startsWith(k)) || QDS[QDS.length - 1])[0];
const runPart = name => name.includes(' · ') ? name.slice(name.indexOf(' · ') + 3) : name;
let QLAYOUT = null, QSORT = 'link';      // null: columns unless the question defines groups (then network)
function initGraph() {
  QG = D.qgraph[0];
  const have = new Set(D.qgraph.map(r => dsOf(r.id)));
  $('#qg-ds').innerHTML = QDS.filter(([k]) => have.has(k)).map(([k, n]) => `<button class="nav-btn" role="tab" data-ds="${k}">${esc(n)}</button>`).join('');
  $$('#qg-ds [data-ds]').forEach(b => b.onclick = () => { location.hash = '#graph/' + D.qgraph.find(r => dsOf(r.id) === b.dataset.ds).id; });
  $('#qg-run').onchange = e => { location.hash = '#graph/' + e.target.value; };
  $$('#qg-color [data-c]').forEach(b => b.onclick = () => { QCOLOR = b.dataset.c; renderGraph(); });
  $$('#qg-party [data-p]').forEach(b => b.onclick = () => { QPARTY = b.dataset.p; renderGraph(); });
  $$('#qg-layout [data-l]').forEach(b => b.onclick = () => { QLAYOUT = b.dataset.l; renderGraph(); });
  $$('#qg-sort [data-s]').forEach(b => b.onclick = () => { QSORT = b.dataset.s; renderGraph(); });
  $('#qg-min').onchange = () => { drawGraph(); selectValue(QSEL, false); };
  renderGraph();
}
const qVal = id => { const [f] = id.split(':'); return (QG.vocab[f] || []).find(v => v.id === id); };
const qN = id => { const n = QG.graph.nodes.find(x => `${x.facet}:${x.term}` === id); return n ? n.respondents : 0; };
const qLink = id => { const v = qVal(id); return v ? `<button class="vlink" data-v="${esc(id)}">${esc(v.label.replace(/_/g, ' '))}</button>` : esc(id); };
const qLabel = s => String(s).replace(/_/g, ' ');

function renderGraph() {
  const QB = D.qgraph.find(x => x.id === QG.id);
  if (!QB.graph.groups) QPARTY = '';
  QG = QPARTY ? partyView(QB, QPARTY) : QB;
  const s = QG.schema;
  $('#qg-party').style.display = QB.graph.groups ? '' : 'none';
  $$('#qg-party [data-p]').forEach(b => b.classList.toggle('active', b.dataset.p === QPARTY));
  const ds = dsOf(QB.id);
  $$('#qg-ds [data-ds]').forEach(b => { b.classList.toggle('active', b.dataset.ds === ds); b.setAttribute('aria-selected', b.dataset.ds === ds); });
  $('#qg-run').innerHTML = D.qgraph.filter(r => dsOf(r.id) === ds).map(r => `<option value="${r.id}"${r.id === QB.id ? ' selected' : ''}>${esc(runPart(r.name))}</option>`).join('');
  const layout = QLAYOUT || (QB.graph.groups ? 'net' : 'cols');
  $$('#qg-layout [data-l]').forEach(b => b.classList.toggle('active', b.dataset.l === layout));
  $('#qg-layout [data-l="net"]').textContent = QB.graph.groups && !QG.party ? 'party lean' : 'network';
  $('#qg-sort').style.display = layout === 'cols' ? '' : 'none';
  $$('#qg-sort [data-s]').forEach(b => b.classList.toggle('active', b.dataset.s === QSORT));
  $('#qg-note').textContent = QG.note;
  $('#qg-answers').textContent = QB.answers;
  $('#qg-question').textContent = s.question;
  $('#qg-intent').textContent = 'Intent: ' + s.intent;
  $('#qg-facets').innerHTML = s.facets.map(f => `<div class="qg-facet${f.provisional ? ' prov' : ''}"><b>${esc(f.name)}</b><span class="card-id">${esc(f.id)} · ${f.cardinality === 'one' ? 'every statement' : 'optional'}${f.provisional ? ' · <span class="prov-tag">added by extension review</span>' : ''}</span><p>${esc(f.captures)}</p><p><i>Distinct because:</i> ${esc(f.distinct_test)}</p></div>`).join('')
    + `<div class="qg-rel"><strong>Relations:</strong> ${s.relations.map(r => `${esc(r.from)} <em>${esc(r.name)}</em> ${esc(r.to)}`).join(' · ')}<br><strong>One statement:</strong> ${esc(s.statement_rule)}<br><strong>This run:</strong> ${QB.graph.statements} statements from ${QB.answers - QB.graph.uncodable} coded answers; ${QB.graph.uncodable} answers uncodable.</div>`;
  const G = QG.graph.groups;
  $('#qg-color').style.display = G ? '' : 'none';
  $$('#qg-color [data-c]').forEach(b => b.classList.toggle('active', b.dataset.c === QCOLOR));
  $('#qg-legend').innerHTML = (QCOLOR === 'lean' && G
    ? `<span><i class="dot" style="background:${leanColor(1)}"></i>said mostly about the ${esc(Object.keys(G.answers).sort().reverse()[0])}</span><span><i class="dot" style="background:${leanColor(0)}"></i>about both equally</span><span><i class="dot" style="background:${leanColor(-1)}"></i>mostly about the ${esc(Object.keys(G.answers).sort().reverse()[1])}</span><span class="rel-note">Lean: share of one party's answers using the value against the other party's share, so the two parties' different numbers of answers do not tilt it.</span>`
    : s.facets.map((f, i) => `<span><i class="dot" style="background:${REL_COLORS[i % REL_COLORS.length]}"></i>${esc(f.name)}</span>`).join(''))
    + (G && layout === 'net' ? `<span class="rel-note">One lane per facet. Left-right position: how much more a value is said about one party than the other, using each party's share of its own answers. Dot area: respondents. Select a value to highlight its relations.</span>` : '')
    + (QG.party ? `<span class="rel-note">Showing only the ${QG.answers} answers about the ${esc(QG.party)}. Dot area and line width keep the scale of the view with both parties.</span>` : '')
    + `<span class="rel-note">Lines: ${s.relations.map(r => `${esc(r.from)} <em>${esc(r.name)}</em> ${esc(r.to)}`).join(' · ')}</span>`;
  drawGraph();
  const topE = Math.max(1, ...QG.graph.edges.slice(0, 1).map(e => e.respondents));
  $('#qg-rows').innerHTML = QG.graph.edges.slice(0, 40).map(e => `<tr><td class="cnt"><span class="cbar" style="width:${(4 + 106 * e.respondents / topE).toFixed(0)}px"></span><b>${e.respondents}</b></td><td>${qLink(e.source)} <em>${esc(e.name)}</em> ${qLink(e.target)}</td></tr>`).join('');
  bindValueLinks('#qg-rows');
  selectValue(null, false);
}

let QCOLOR = 'facet';
const PARTY = { 'Republican Party': '#c4473a', 'Democratic Party': '#2f6db5' };
// diverging: Republican red <- grey midpoint -> Democratic blue (t = +1 Republican, -1 Democratic)
function leanColor(t) {
  const mix = (a, b, u) => a.map((x, i) => Math.round(x + (b[i] - x) * u));
  const R = [196, 71, 58], M = [185, 192, 196], D = [47, 109, 181];
  const c = t >= 0 ? mix(M, R, Math.min(1, t)) : mix(M, D, Math.min(1, -t));
  return `rgb(${c.join(',')})`;
}
function qNode(id) { const [f, t] = id.split(':'); return QG.graph.nodes.find(n => n.facet === f && n.term === t) || {}; }
function drawGraph() {
  const layout = QLAYOUT || (QG.graph.groups ? 'net' : 'cols');
  return layout === 'cols' ? drawColumns() : drawNetwork();
}
function drawColumns() {
  // One column per facet. A facet's column is its depth along the schema's relations (sources left), so every
  // relation runs left to right; facets at the same depth stack in one column. Values are sorted by respondents.
  const s = QG.schema, min = +$('#qg-min').value;
  const fcol = Object.fromEntries(s.facets.map((f, i) => [f.id, REL_COLORS[i % REL_COLORS.length]]));
  const lvl = Object.fromEntries(s.facets.map(f => [f.id, 0]));
  for (let k = 0; k < s.facets.length; k++) s.relations.forEach(r => { if (r.from !== r.to && r.from in lvl && r.to in lvl) lvl[r.to] = Math.max(lvl[r.to], Math.min(lvl[r.from] + 1, s.facets.length - 1)); });
  const L = Math.max(...Object.values(lvl)) + 1, W = 1040, ROW = 25, HEAD = 34, maxN = QG.scaleN || Math.max(1, ...QG.graph.nodes.map(n => n.respondents));
  const lw0 = Math.max(120, ...s.facets.filter(f => lvl[f.id] === 0).flatMap(f => (QG.vocab[f.id] || []).filter(v => qN(v.id) > 0)
    .map(v => (qLabel(v.label) + ' ' + qN(v.id)).length * 6.3)),
    ...s.facets.filter(f => lvl[f.id] === 0).map(f => f.name.length * 7.4 - 14)) + 30;       // the first column's labels sit left of its dots
  const X0 = L === 1 ? 40 : Math.min(380, lw0), X = l => L === 1 ? X0 : X0 + l * (W - X0 - 270) / (L - 1);
  const pos = {}, heads = [], colH = Array(L).fill(16);
  // Order. "size": each facet's values by respondents. "link": the level with the fewest values is the anchor and is
  // sorted by size; every other level, working outward from the anchor, groups each value under the already-placed
  // neighbour it shares most respondents with (in that neighbour's order), by size within a group, unlinked last.
  const vals = Object.fromEntries(s.facets.map(f => [f.id, (QG.vocab[f.id] || []).filter(v => qN(v.id) > 0).map(v => v.id)
    .sort((a, b) => qN(b) - qN(a))]));
  const levels = [...Array(L).keys()], nOf = l => s.facets.filter(f => lvl[f.id] === l).reduce((k, f) => k + vals[f.id].length, 0);
  const anchor = levels.reduce((a, b) => nOf(b) < nOf(a) ? b : a, 0);
  const place = l => s.facets.filter(f => lvl[f.id] === l).forEach(f => {
    if (!vals[f.id].length) return;
    heads.push({ x: X(l), y: colH[l] + 12, t: f.name, l, c: fcol[f.id] }); colH[l] += HEAD;
    vals[f.id].forEach(id => { pos[id] = { x: X(l), y: colH[l] + ROW / 2, l, f: f.id, n: qN(id), r: 3.5 + 9 * Math.sqrt(qN(id) / maxN) }; colH[l] += ROW; });
    colH[l] += 14;
  });
  const w = {};    // respondents shared by two values, both directions
  QG.graph.edges.forEach(e => {
    w[e.source] = w[e.source] || {}; w[e.target] = w[e.target] || {};
    w[e.source][e.target] = e.respondents; w[e.target][e.source] = e.respondents;
  });
  place(anchor);
  [...levels].sort((a, b) => Math.abs(a - anchor) - Math.abs(b - anchor)).filter(l => l !== anchor).forEach(l => {
    if (QSORT === 'link') s.facets.filter(f => lvl[f.id] === l).forEach(f => {
      const key = id => {
        const nb = Object.entries(w[id] || {}).filter(([t]) => pos[t]).sort((a, b) => b[1] - a[1])[0];
        return nb ? pos[nb[0]].y : 1e9;
      };
      vals[f.id].sort((a, b) => key(a) - key(b) || qN(b) - qN(a));
    });
    place(l);
  });
  const H = Math.max(...colH) + 10;
  const lw = id => qLabel(qVal(id).label).length * 6.1 + 30;      // label plus count, approximate width
  const all = QG.graph.edges.filter(e => pos[e.source] && pos[e.target]);
  const maxE = QG.scaleE || Math.max(1, ...all.map(e => e.respondents));
  let g = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Facet values in columns; bands join values that respondents put in the same statement, wider for more respondents">`;
  g += '<defs><marker id="qg-arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0L8,4L0,8z" fill="#5b6b72"/></marker></defs>';
  heads.forEach(h => { g += `<text class="col" x="${h.l === 0 && L > 1 ? h.x + 14 : h.x - 4}" y="${h.y}" text-anchor="${h.l === 0 && L > 1 ? 'end' : 'start'}">${esc(h.t.toUpperCase())}</text>`; });
  all.filter(e => e.respondents >= min).sort((a, b) => b.respondents - a.respondents).forEach(e => {
    let a = pos[e.source], b = pos[e.target], sid = e.source, tid = e.target;
    if (a.f === b.f) {        // a link within one facet (plan 15): a directed arc beside the column, away from its labels
      const sg = a.l === 0 && L > 1 ? 1 : -1, xa = a.x + sg * (a.r + 2), xb = b.x + sg * (b.r + 6), bend = sg * (14 + 0.35 * Math.abs(b.y - a.y));
      g += `<path class="e" data-s="${esc(e.source)}" data-t="${esc(e.target)}" d="M${xa.toFixed(1)},${a.y.toFixed(1)} C${(xa + bend).toFixed(1)},${a.y.toFixed(1)} ${(xb + bend).toFixed(1)},${b.y.toFixed(1)} ${xb.toFixed(1)},${b.y.toFixed(1)}" stroke="${fcol[a.f]}" stroke-width="${(1 + 5 * e.respondents / maxE).toFixed(1)}" marker-end="url(#qg-arr)"><title>${esc(qLabel(e.source_label))} ${esc(e.name)} ${esc(qLabel(e.target_label))}: ${e.respondents} respondents</title></path>`;
      return;
    }
    if (a.l > b.l) [a, b, sid, tid] = [b, a, tid, sid];
    const x1 = a.x + (a.l === 0 ? a.r : a.r + lw(sid)), x2 = b.x - b.r - 2, mx = (x1 + x2) / 2;
    g += `<path class="e" data-s="${esc(e.source)}" data-t="${esc(e.target)}" d="M${x1.toFixed(1)},${a.y.toFixed(1)} C${mx.toFixed(1)},${a.y.toFixed(1)} ${mx.toFixed(1)},${b.y.toFixed(1)} ${x2.toFixed(1)},${b.y.toFixed(1)}" stroke="${fcol[pos[sid].f]}" stroke-width="${(1 + 11 * e.respondents / maxE).toFixed(1)}"><title>${esc(qLabel(e.source_label))} ${esc(e.name)} ${esc(qLabel(e.target_label))}: ${e.respondents} respondents</title></path>`;
  });
  Object.entries(pos).forEach(([id, p]) => {
    const v = qVal(id), left = p.l === 0 && L > 1;
    g += `<g class="n" data-v="${esc(id)}" tabindex="0"><circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${p.r.toFixed(1)}" fill="${fcol[p.f]}" fill-opacity="${v.status === 'active' ? 1 : 0.45}" stroke="#fff" stroke-width="1.5"/>`
      + `<text x="${(p.x + (left ? -1 : 1) * (p.r + 6)).toFixed(1)}" y="${(p.y + 4).toFixed(1)}" text-anchor="${left ? 'end' : 'start'}">${esc(qLabel(v.label))} <tspan class="cnt">${p.n}</tspan></text>`
      + `<title>${esc(qLabel(v.label))} (${esc(p.f)}): ${p.n} respondents, ${esc(v.status)}</title></g>`;
  });
  $('#qg-svg').innerHTML = g + '</svg>';
  $$('#qg-svg .n').forEach(n => { n.onclick = () => go(n.dataset.v); n.onkeydown = ev => { if (ev.key === 'Enter') go(n.dataset.v); }; });
}
function drawNetwork() {
  if (QG.graph.groups) return drawLanes();
  return drawForce();
}
function drawLanes() {
  // Party-lean map. One horizontal lane per facet. A value's x is its lean: the share of Republican answers using it
  // against the share of Democratic answers, (r - d) / (r + d), so the two parties' different numbers of answers do
  // not tilt it; Republican left, Democratic right, as the party rings. Dot area: respondents. Within a lane, larger
  // values are placed first on the lane's centre line and smaller ones move to the nearest free row.
  const s = QG.schema, min = +$('#qg-min').value, G = QG.graph.groups;
  const gnames = Object.keys(G.answers).sort().reverse(), [ga, gb] = gnames;
  const lean = id => { const b = qNode(id).by_group || {}, ra = (b[ga] || 0) / G.answers[ga], rb = (b[gb] || 0) / G.answers[gb]; return ra + rb ? (ra - rb) / (ra + rb) : 0; };
  const fcol = Object.fromEntries(s.facets.map((f, i) => [f.id, REL_COLORS[i % REL_COLORS.length]]));
  const W = 1040, L = 190, Rt = 900, cx = (L + Rt) / 2, hw = (Rt - L) / 2, ROW = 21, maxN = QG.scaleN || Math.max(1, ...QG.graph.nodes.map(n => n.respondents));
  const X = id => cx - lean(id) * hw;
  const pos = {}, lanes = [];
  let y = 70;
  s.facets.forEach(f => {
    const vals = (QG.vocab[f.id] || []).filter(v => qN(v.id) > 0).sort((a, b) => qN(b.id) - qN(a.id));
    if (!vals.length) return;
    const boxes = [], rows = [];
    vals.forEach(v => {
      const n = qN(v.id), r = 3.5 + 11 * Math.sqrt(n / maxN), x = X(v.id), lab = `${qLabel(v.label)} ${n}`;
      const w = lab.length * 6.1 + r + 8, right = x + r + 4 + w <= W - 8;        // label right of the dot when it fits
      const bx0 = right ? x - r : x - r - 4 - w + r, bw = w + r;
      for (let k = 0; k < 40; k++) {
        const row = k === 0 ? 0 : (k % 2 ? 1 : -1) * Math.ceil(k / 2);
        const hit = boxes.some(o => o.row === row && bx0 < o.x + o.w + 6 && o.x < bx0 + bw + 6);
        if (!hit) { boxes.push({ row, x: bx0, w: bw }); rows.push(row); pos[v.id] = { x, row, r, n, f: f.id, right, lab }; break; }
      }
    });
    const lo = Math.min(0, ...rows), hi = Math.max(0, ...rows);
    const mid = y + 26 + (-lo) * ROW;
    vals.forEach(v => { if (pos[v.id]) pos[v.id].y = mid + pos[v.id].row * ROW; });
    lanes.push({ f, top: y, mid, bottom: mid + hi * ROW + 18 });
    y = mid + hi * ROW + 30;
  });
  const H = y + 10;
  let g = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Party-lean map: one lane per facet; a value's left-right position is how much more it is said about one party than the other">`;
  // axis: party ends, centre line, lane bands
  g += `<line x1="${cx}" y1="44" x2="${cx}" y2="${H - 8}" stroke="#c9d3d7" stroke-dasharray="3 4"/>`;
  [[L, ga], [Rt, gb]].forEach(([x, gname]) => {
    g += `<circle cx="${x}" cy="26" r="11" fill="#fff" stroke="${PARTY[gname] || '#172b3a'}" stroke-width="3"/><text class="gl" x="${x}" y="30" text-anchor="middle">${esc(gname[0])}</text>`
      + `<text class="axis" x="${x + (x < cx ? 18 : -18)}" y="30" text-anchor="${x < cx ? 'start' : 'end'}">said more about the ${esc(gname)} (${G.answers[gname]} answers)</text>`;
  });
  g += `<text class="axis" x="${cx}" y="58" text-anchor="middle">equally about both</text>`;
  lanes.forEach((ln, i) => {
    if (i % 2 === 0) g += `<rect x="0" y="${ln.top + 8}" width="${W}" height="${ln.bottom - ln.top}" fill="#f6f8f7"/>`;
    g += `<text class="col" x="8" y="${ln.top + 24}">${esc(ln.f.name.toUpperCase())}</text>`;
  });
  // relations: faint curves, highlighted on selection
  const all = QG.graph.edges.filter(e => pos[e.source] && pos[e.target] && e.respondents >= min);
  const maxE = QG.scaleE || Math.max(1, ...all.map(e => e.respondents));
  all.forEach(e => {
    const a = pos[e.source], b = pos[e.target], my = (a.y + b.y) / 2, mx = (a.x + b.x) / 2 + (a.y < b.y ? 30 : -30);
    g += `<path class="e lane" data-s="${esc(e.source)}" data-t="${esc(e.target)}" d="M${a.x.toFixed(1)},${a.y.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}" stroke="#8a9aa3" stroke-width="${(0.8 + 6 * e.respondents / maxE).toFixed(1)}"><title>${esc(qLabel(e.source_label))} ${esc(e.name)} ${esc(qLabel(e.target_label))}: ${e.respondents} respondents</title></path>`;
  });
  Object.entries(pos).forEach(([id, p]) => {
    const v = qVal(id), fill = QCOLOR === 'lean' ? leanColor(lean(id)) : fcol[p.f];
    g += `<g class="n" data-v="${esc(id)}" tabindex="0"><circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${p.r.toFixed(1)}" fill="${fill}" fill-opacity="${v.status === 'active' ? 1 : 0.45}" stroke="#fff" stroke-width="1.5"/>`
      + `<text x="${(p.x + (p.right ? 1 : -1) * (p.r + 4)).toFixed(1)}" y="${(p.y + 4).toFixed(1)}" text-anchor="${p.right ? 'start' : 'end'}">${esc(qLabel(v.label))} <tspan class="cnt">${p.n}</tspan></text>`
      + `<title>${esc(qLabel(v.label))} (${esc(p.f)}): ${p.n} respondents; lean ${lean(id).toFixed(2)} (+1: only about the ${esc(ga)}, -1: only about the ${esc(gb)})</title></g>`;
  });
  $('#qg-svg').innerHTML = g + '</svg>';
  $$('#qg-svg .n').forEach(n => { n.onclick = () => go(n.dataset.v); n.onkeydown = ev => { if (ev.key === 'Enter') go(n.dataset.v); }; });
}
function drawForce() {
  // Force-directed network: one dot per facet value, coloured by facet; lines join values held in the same
  // statement by a schema relation. The layout is deterministic (fixed start, fixed number of steps).
  const s = QG.schema, min = +$('#qg-min').value;
  const fcol = Object.fromEntries(s.facets.map((f, i) => [f.id, REL_COLORS[i % REL_COLORS.length]]));
  const W = 1040, H = 660, maxN = QG.scaleN || Math.max(1, ...QG.graph.nodes.map(n => n.respondents));
  const nodes = [];
  s.facets.forEach((f, fi) => {
    const vals = (QG.vocab[f.id] || []).filter(v => qN(v.id) > 0);
    const ang = 2 * Math.PI * fi / s.facets.length;
    vals.forEach((v, j) => nodes.push({ id: v.id, f: f.id, n: qN(v.id), r: 4 + 15 * Math.sqrt(qN(v.id) / maxN),
      x: Math.cos(ang) * 260 + Math.cos(j * 2.4) * (20 + 9 * j), y: Math.sin(ang) * 200 + Math.sin(j * 2.4) * (20 + 9 * j) }));
  });
  // groups the question itself defines (ANES: the party asked about) become nodes; each value is pulled toward a
  // group in proportion to the share of that group's answers that use it, so group size does not bias the layout
  const G = QG.graph.groups, gnames = G ? Object.keys(G.answers).sort().reverse() : [];
  gnames.forEach((gname, k) => nodes.push({ id: 'group:' + gname, group: gname, n: G.answers[gname], r: 22,
    x: (k ? 1 : -1) * 420, y: 0, pinned: true }));
  if (G) nodes.forEach(n => { if (!n.group) n.x *= 0.5; });
  const idx = Object.fromEntries(nodes.map((n, i) => [n.id, i]));
  const all = QG.graph.edges.filter(e => e.source in idx && e.target in idx);
  const maxE = QG.scaleE || Math.max(1, ...all.map(e => e.respondents));
  const glinks = [];
  if (G) nodes.forEach(n => { if (!n.group) gnames.forEach(gname => {
    const k = (qNode(n.id).by_group || {})[gname] || 0;
    if (k) glinks.push({ v: n.id, g: 'group:' + gname, k, rate: k / G.answers[gname] });
  }); });
  const maxRate = Math.max(1e-9, ...glinks.map(l => l.rate));
  const lean = id => { const b = qNode(id).by_group || {}, [ga, gb] = gnames, ra = (b[ga] || 0) / G.answers[ga], rb = (b[gb] || 0) / G.answers[gb]; return ra + rb ? (ra - rb) / (ra + rb) : 0; };
  for (let it = 0, T = 40; it < 500; it++, T *= 0.992) {
    const dx = nodes.map(() => 0), dy = nodes.map(() => 0);
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i], b = nodes[j], x = a.x - b.x, y = a.y - b.y, d = Math.max(1, Math.hypot(x, y));
      const gap = a.r + b.r + 34, f = 5200 / (d * d) + (d < gap ? (gap - d) * 0.6 : 0);
      dx[i] += x / d * f; dy[i] += y / d * f; dx[j] -= x / d * f; dy[j] -= y / d * f;
    }
    all.forEach(e => {
      const i = idx[e.source], j = idx[e.target], a = nodes[i], b = nodes[j];
      const x = b.x - a.x, y = b.y - a.y, d = Math.max(1, Math.hypot(x, y));
      const f = (d - 90) * 0.02 * (0.4 + Math.log1p(e.respondents) / Math.log1p(maxE));
      dx[i] += x / d * f; dy[i] += y / d * f; dx[j] -= x / d * f; dy[j] -= y / d * f;
    });
    glinks.forEach(l => {
      const i = idx[l.v], j = idx[l.g], a = nodes[i], b = nodes[j];
      const x = b.x - a.x, d = Math.max(1, Math.abs(x)), f = (d - 60) * 0.05 * (l.rate / maxRate);
      dx[i] += x / d * f;              // the party pulls sideways only, so left-right position reads as party lean
    });
    nodes.forEach((n, i) => {
      if (n.pinned) return;
      dx[i] -= n.x * (G ? 0.004 : 0.012); dy[i] -= n.y * 0.016;
      const m = Math.hypot(dx[i], dy[i]), k = m > T ? T / m : 1;
      n.x += dx[i] * k; n.y += dy[i] * k;
    });
  }
  // fit into the frame, leaving room for labels on the right
  const xs = nodes.map(n => n.x), ys = nodes.map(n => n.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  // with party nodes the two axes are scaled separately: left-right reads as party lean, up-down only spreads labels
  const sc = Math.min((W - 260) / Math.max(1, x1 - x0), (H - 60) / Math.max(1, y1 - y0));
  const sx = G ? (W - 200) / Math.max(1, x1 - x0) : sc, sy = G ? (H - 90) / Math.max(1, y1 - y0) : sc;
  nodes.forEach(n => { n.x = (G ? 100 : 40) + (n.x - x0) * sx; n.y = (G ? 50 : 30) + (n.y - y0) * sy; });
  const edges = all.filter(e => e.respondents >= min);
  const path = (a, b) => {
    const mx = (a.x + b.x) / 2 + (b.y - a.y) * 0.12, my = (a.y + b.y) / 2 - (b.x - a.x) * 0.12;
    return `M${a.x.toFixed(1)},${a.y.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`;
  };
  let g = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Network of facet values: dots coloured by facet, lines join values that respondents put in the same statement">`;
  glinks.filter(l => l.k >= min).forEach(l => {
    const a = nodes[idx[l.v]], b = nodes[idx[l.g]];
    g += `<path class="e g" data-s="${esc(l.v)}" data-t="${esc(l.g)}" d="${path(a, b)}" stroke="${PARTY[l.g.slice(6)] || '#5b6d77'}" stroke-dasharray="3 4" stroke-width="${(0.8 + 4 * l.rate / maxRate).toFixed(1)}"><title>${esc(qLabel(qVal(l.v).label))}: ${l.k} of ${G.answers[l.g.slice(6)]} answers about the ${esc(l.g.slice(6))}</title></path>`;
  });
  edges.forEach(e => {
    const a = nodes[idx[e.source]], b = nodes[idx[e.target]];
    g += `<path class="e" data-s="${esc(e.source)}" data-t="${esc(e.target)}" d="${path(a, b)}" stroke="#8a9aa3" stroke-width="${(1 + 8 * e.respondents / maxE).toFixed(1)}"><title>${esc(qLabel(e.source_label))} ${esc(e.name)} ${esc(qLabel(e.target_label))}: ${e.respondents} respondents</title></path>`;
  });
  // labels: largest values first; skip a label that would overlap one already placed or a dot (name stays in the tooltip)
  const boxes = [], lab = {};
  [...nodes].sort((a, b) => (b.group ? 1e9 : b.n) - (a.group ? 1e9 : a.n)).forEach(n => {
    const t = n.group ? `${n.group} · ${n.n}` : `${qLabel(qVal(n.id).label)} · ${n.n}`, w = t.length * (n.group ? 7 : 6.1);
    for (const side of n.group ? [2] : [1, -1, 2, -2]) {      // right of the dot, left, above, below (groups: above)
      const bx = Math.abs(side) === 2 ? { x: n.group ? (n.x < W / 2 ? n.x - n.r : n.x + n.r - w) : n.x - w / 2, y: side > 0 ? n.y - n.r - 18 : n.y + n.r + 3, w, h: 15 }
        : { x: side > 0 ? n.x + n.r + 4 : n.x - n.r - 4 - w, y: n.y - 8, w, h: 15 };
      const hitBox = boxes.some(o => bx.x < o.x + o.w && o.x < bx.x + bx.w && bx.y < o.y + o.h && o.y < bx.y + bx.h);
      const hitDot = nodes.some(m => m !== n && Math.hypot(m.x - Math.max(bx.x, Math.min(m.x, bx.x + w)), m.y - Math.max(bx.y, Math.min(m.y, bx.y + 15))) < m.r + 2);
      if (!hitBox && !hitDot && bx.x > 0 && bx.x + w < W) { boxes.push(bx); lab[n.id] = { t, side }; break; }
    }
  });
  nodes.filter(n => n.group).forEach(n => {
    const lb = lab[n.id] || { t: n.group, side: 2 };
    g += `<g class="grp"><circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="${n.r}" fill="#fff" stroke="${PARTY[n.group] || '#172b3a'}" stroke-width="4"/><text class="gl" x="${n.x.toFixed(1)}" y="${(n.y + 5).toFixed(1)}" text-anchor="middle">${esc(n.group[0])}</text>`
      + `<text class="gname" x="${(n.x < W / 2 ? n.x - n.r : n.x + n.r).toFixed(1)}" y="${(n.y - n.r - 8).toFixed(1)}" text-anchor="${n.x < W / 2 ? 'start' : 'end'}">${esc(lb.t)}</text></g>`;
  });
  nodes.filter(n => !n.group).forEach(n => {
    const v = qVal(n.id), fill = QCOLOR === 'lean' && G ? leanColor(lean(n.id)) : fcol[n.f];
    g += `<g class="n" data-v="${esc(n.id)}" tabindex="0"><circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="${n.r.toFixed(1)}" fill="${fill}" fill-opacity="${v.status === 'active' ? 1 : 0.45}" stroke="#fff" stroke-width="2"/>`
      + (lab[n.id] ? (({ t, side }) => Math.abs(side) === 2
          ? `<text x="${n.x.toFixed(1)}" y="${(side > 0 ? n.y - n.r - 6 : n.y + n.r + 14).toFixed(1)}" text-anchor="middle">${esc(t)}</text>`
          : `<text x="${(n.x + side * (n.r + 4)).toFixed(1)}" y="${(n.y + 4).toFixed(1)}" text-anchor="${side > 0 ? 'start' : 'end'}">${esc(t)}</text>`)(lab[n.id]) : '')
      + `<title>${esc(qLabel(v.label))} (${esc(n.f)}): ${n.n} respondents, ${esc(v.status)}</title></g>`;
  });
  $('#qg-svg').innerHTML = g + '</svg>';
  $$('#qg-svg .n').forEach(n => { n.onclick = () => go(n.dataset.v); n.onkeydown = ev => { if (ev.key === 'Enter') go(n.dataset.v); }; });
}
const go = id => { location.hash = '#graph/' + QG.id + ':' + id; };
function bindValueLinks(sel) { $$(sel + ' [data-v]').forEach(b => b.onclick = () => go(b.dataset.v)); }

const qEdgeEx = e => (QG.edge_examples || {})[e.relation + '|' + e.source + '|' + e.target];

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
    <div class="detail-section"><h4>RESPONDENTS</h4><p class="detail-copy">${qN(QSEL)} of ${QG.answers} answers${QG.party ? ' about the ' + esc(QG.party) : ''} in this run.${QG.graph.groups ? ' ' + Object.keys(QG.graph.groups.answers).sort().reverse().map(gn => `${esc(gn)}: ${(qNode(QSEL).by_group || {})[gn] || 0} of ${QG.graph.groups.answers[gn]} answers (${Math.round(100 * ((qNode(QSEL).by_group || {})[gn] || 0) / QG.graph.groups.answers[gn])} %)`).join('; ') + '.' : ''}</p></div>
    ${QG.shares && QG.shares[QSEL] ? `<div class="detail-section"><h4>SHARE OF EACH PARTY'S ANSWERS (95 % INTERVAL)</h4>${Object.entries(QG.shares[QSEL]).map(([gn, d]) => `<div class="qg-edge-row"><span>${esc(gn)}: ${d.k} of ${d.n}</span><b>${(100 * d.share).toFixed(0)} % <span class="ci">(${(100 * d.ci[0]).toFixed(0)}–${(100 * d.ci[1]).toFixed(0)})</span></b></div>`).join('')}<p class="ex-note">Intervals resample respondents (2,000 bootstrap draws). They describe these answers; party differences are tested in the linked write-up.${QG.reliability && QG.reliability[QSEL.split(':')[0]] != null ? ` Coding reliability for this facet: α ${QG.reliability[QSEL.split(':')[0]].toFixed(2)}${QG.reliability[QSEL.split(':')[0]] < 0.667 ? ' (low: read with care)' : ''}.` : ''}</p></div>` : ''}
    <div class="detail-section"><h4>RELATIONS (${rel.length})</h4>${rel.slice(0, 12).map(e => { const x = qEdgeEx(e); return `<div class="qg-edge-item${x ? ' has-ex' : ''}"><div class="qg-edge-row"${x ? ' role="button" tabindex="0" aria-expanded="false" title="Show an example answer"' : ''}><span>${qLink(e.source)} <em>${esc(e.name)}</em> ${qLink(e.target)}</span><b>${e.respondents}${x ? '<i class="ex-caret" aria-hidden="true">›</i>' : ''}</b></div>${x ? `<p class="edge-ex" hidden>“${esc(x)}”</p>` : ''}</div>`; }).join('') || '<p class="detail-copy">None in this run.</p>'}${rel.slice(0, 12).some(qEdgeEx) ? '<p class="ex-note">Click a relation to see one answer that states it: the most common wording among answers with a statement joining these two values, with the same filters as the value examples. Answers of at least 5 words are preferred. Relations with fewer than 2 respondents have no example. Every quote was read before publishing.</p>' : ''}</div>
    ${ex.length ? `<div class="detail-section"><h4>EXAMPLE ANSWERS</h4><ul class="examples">${ex.map(t => `<li>“${esc(t)}”</li>`).join('')}</ul><p class="ex-note">Most common wordings among answers whose first statement uses this value, by a fixed rule; possible names and sensitive health content are excluded${QG.graph.groups ? ' (ANES: names are kept, since they are mostly public figures and ANES redacts identifying details; the examples were read before publishing)' : ''}.</p></div>` : ''}
    <div class="detail-section"><h4>HOW IT ENTERED</h4><p class="detail-copy">${v.introduced_by === 'schema' ? 'Starter value from the schema agent, which saw only the question.' : 'Proposed while encoding (' + esc(v.introduced_by) + ').'}${near ? ' Nearest values named: ' + near + '.' : ''}</p>${v.distinct_test && v.distinct_test !== 'first value' ? `<p class="detail-copy"><i>Distinctness test:</i> ${esc(v.distinct_test)}</p>` : ''}
    <ul class="hist">${log.map(e => `<li><span class="mono">${esc(e.action)}${e.at ? ' · ' + esc(e.at.slice(0, 16).replace('T', ' ')) : ''}</span>${e.action === 'promote' ? 'Promoted to active (' + esc((e.evidence || {}).respondents) + ' respondents).' : e.action === 'add' ? 'Added as ' + esc(e.status) + '.' : esc(e.why || '')}</li>`).join('')}</ul></div>`;
  bindValueLinks('#qg-detail');
  $$('#qg-detail .qg-edge-item.has-ex > .qg-edge-row').forEach(r => {
    const toggle = ev => {
      if (ev.target.closest('a, button')) return;            // value links still navigate
      if (ev.type === 'keydown' && ev.key !== 'Enter' && ev.key !== ' ') return;
      ev.preventDefault();
      const p = r.nextElementSibling, open = p.hidden;
      p.hidden = !open; r.setAttribute('aria-expanded', String(open)); r.parentElement.classList.toggle('open', open);
    };
    r.addEventListener('click', toggle); r.addEventListener('keydown', toggle);
  });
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
