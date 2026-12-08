/* B&M Head Cockpit: 12 RAG KPIs in four blocks; a tile drills company -> division -> category -> item; any row can get an
   action (owner + due date). Data: /api/v1/bm/cockpit, /cockpit/drill, /actions, /owners (pulse/modules/bm_cockpit.py). */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const BLOCKS = [['SALE', 'Sale & margin', '--t-sale'], ['INV', 'Inventory health', '--t-inv'], ['BUY', 'Buying', '--t-buy'], ['SUPPLY', 'Supply', '--t-sup']];
  const RAGW = { R: 'RED', A: 'AMBER', G: 'GREEN', N: 'NO DATA' };

  // ---- number formats ----
  const nf = (v, d) => Number(v).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });
  const F = {
    inr: v => v == null ? '–' : Math.abs(v) >= 1e7 ? '₹' + nf(v / 1e7, 2) + ' Cr' : Math.abs(v) >= 1e5 ? '₹' + nf(v / 1e5, 1) + ' L' : '₹' + nf(v, 0),
    pcs: v => v == null ? '–' : Math.abs(v) >= 1e5 ? nf(v / 1e5, 1) + ' L' : Math.abs(v) >= 1e3 ? nf(v / 1e3, 1) + ' K' : nf(v, 0),
    kpcs: v => v == null ? '–' : F.pcs(v * 1000),           // PR / GRC report in thousand pcs
    pct: v => v == null ? '–' : nf(v, 1) + '%',
    days: v => v == null ? '–' : v >= 999 ? 'no sale' : nf(v, 0) + ' d',
    int: v => v == null ? '–' : nf(v, 0),
    txt: v => v == null ? '' : v,
    date: v => v ? new Date(v + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '–',
  };
  const raw = { inr: 1, pcs: 1, kpcs: 1, pct: 1, days: 1, int: 1 };
  const otdOrig = r => r.tgt ? r.x1 / r.tgt * 100 : null;

  // ---- per-KPI wording and drill columns: [field | fn, label, format] ----
  const K = {
    SALE_ACH: { sub: r => `Sale ${F.inr(r.act)} vs budget ${F.inr(r.tgt)}`,
      cols: [['act', 'Sale (budgeted days)', 'inr'], ['tgt', 'Budget', 'inr'], ['val', 'Achievement', 'pct'], ['x1', 'All sale', 'inr']] },
    GM_PCT: { sub: r => `GM ${F.inr(r.act)} on sale ${F.inr(r.tgt)}`,
      cols: [['act', 'GM', 'inr'], ['tgt', 'Sale', 'inr'], ['val', 'GM %', 'pct']] },
    SELL_THRU: { sub: r => `${F.pcs(r.act)} pcs sold in 30 days · stock ${F.pcs(r.x1)} pcs`,
      cols: [['act', 'Sale qty, 30 d', 'pcs'], ['x1', 'Closing stock qty', 'pcs'], ['val', 'Sell-through', 'pct']] },
    COVER_DAYS: { sub: r => `Stock ${F.inr(r.act)} · cost of sale ${F.inr(r.tgt)} a day`,
      cols: [['act', 'Stock value', 'inr'], ['x1', 'Stock qty', 'pcs'], ['tgt', 'Cost of sale / day', 'inr'], ['val', 'Cover', 'days']] },
    AGED_180: { sub: r => `${F.inr(r.act)} of ${F.inr(r.tgt)} stock`,
      cols: [['act', 'Older than 180 d', 'inr'], ['tgt', 'Stock value', 'inr'], ['x1', 'Aged qty', 'pcs'], ['val', 'Aged %', 'pct']],
      item: 'Articles', iw: 'articles', icols: [['code', 'Generic article', 'txt'], ['name', 'Description', 'txt'], ['act', 'Older than 180 d', 'inr'], ['tgt', 'Stock value', 'inr'],
        ['val', 'Aged %', 'pct'], ['x1', 'Aged qty', 'pcs'], ['x2', 'Oldest (days)', 'int'], ['n', 'Plants', 'int']] },
    C_ART: { sub: r => `${F.inr(r.act)} of ${F.inr(r.tgt)} stock`,
      cols: [['act', 'C-article stock', 'inr'], ['tgt', 'Stock value', 'inr'], ['x1', 'C-article qty', 'pcs'], ['val', 'Share', 'pct']],
      item: 'C articles', iw: 'C articles', icols: [['code', 'Generic article', 'txt'], ['name', 'Description', 'txt'], ['act', 'Stock value', 'inr'], ['x1', 'Qty', 'pcs'], ['n', 'Locations', 'int']] },
    OTB_UTIL: { sub: r => `${F.pcs(r.act)} pcs committed vs ${F.pcs(r.tgt)} budget · next month ${F.pct(r.x2 ? r.x1 / r.x2 * 100 : null)}`,
      cols: [['act', 'GRC + PO + WIP', 'pcs'], ['tgt', 'Budget', 'pcs'], ['val', 'Used', 'pct'], ['x3', 'OTB left (− = over)', 'pcs'],
        ['x1', 'Next month committed', 'pcs'], ['x2', 'Next month budget', 'pcs'], ['t1', 'Note', 'txt']] },
    PR_GRC_PACE: { sub: r => `GRC ${F.kpcs(r.x2)} on PR ${F.kpcs(r.x1)} pcs`,
      cols: [['x1', 'PR', 'kpcs'], ['x2', 'GRC', 'kpcs'], ['act', 'GRC capped at PR', 'kpcs'], ['tgt', 'Due by today', 'kpcs'], ['val', 'Pace', 'pct'], ['t1', 'Reason', 'txt']] },
    DUP_PO: { sub: r => `${F.int(r.n)} re-ordered POs · ${F.inr(r.act)} pending`,
      cols: [['n', 'Re-ordered POs', 'int'], ['act', 'Their pending value', 'inr'], ['tgt', 'All pending', 'inr'], ['val', 'Share', 'pct']],
      item: 'POs', iw: 'POs', icols: [['code', 'PO', 'txt'], ['name', 'Vendor', 'txt'], ['act', 'Pending value', 'inr'], ['t1', 'Design', 'txt'], ['t2', 'First ordered', 'date'], ['t3', 'This PO dated', 'date']] },
    PO_RED: { sub: r => `${F.int(r.n)} Red POs · ${F.inr(r.act)} of ${F.inr(r.tgt)} pending`,
      cols: [['n', 'Red POs', 'int'], ['act', 'Red pending', 'inr'], ['tgt', 'All pending', 'inr'], ['val', 'Share', 'pct']],
      item: 'POs', iw: 'POs', icols: [['code', 'PO', 'txt'], ['name', 'Vendor', 'txt'], ['act', 'Red pending', 'inr'], ['x1', 'Days past ex-factory', 'int'], ['t1', 'Priority', 'txt'],
        ['t2', 'Why Red', 'wrap'], ['t3', 'Suggested action', 'wrap']] },
    TNA_GAP: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} open POs · ${F.inr(r.x1)} pending`,
      cols: [['act', 'POs in a gap', 'int'], ['tgt', 'Open POs', 'int'], ['val', 'Share', 'pct'], ['x1', 'Their pending value', 'inr']],
      item: 'POs', iw: 'POs', icols: [['code', 'PO', 'txt'], ['name', 'Vendor', 'txt'], ['t1', 'Gaps', 'wrap'], ['x1', 'Worst gap (days)', 'int'], ['x2', 'Pending value', 'inr'],
        ['t2', 'Routing stage', 'txt'], ['t3', 'T&A owner', 'txt']] },
    VND_OTD: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} lines on time · vs original date ${F.pct(otdOrig(r))}`,
      cols: [['act', 'Lines on time', 'int'], ['tgt', 'Lines due', 'int'], ['val', 'On time', 'pct'], [otdOrig, 'On time vs original date', 'pct'], ['x2', 'Late, still pending', 'inr'], ['n', 'Vendors', 'int']],
      item: 'Vendors', iw: 'vendors', icols: [['code', 'Vendor', 'txt'], ['name', 'Name', 'txt'], ['val', 'On time', 'pct'], ['tgt', 'Lines due', 'int'], ['act', 'On time', 'int'],
        [otdOrig, 'vs original date', 'pct'], ['x2', 'Late, still pending', 'inr'], ['t1', 'City', 'txt'], ['t2', 'Grade', 'txt']] },
    STK_VS_PR: { sub: r => `MSA ${F.pcs(r.x1)} + stores ${F.pcs(r.x2)} vs PR ${F.pcs(r.x3)} (${F.pcs(r.x4)} to come) · sale MTD ${F.pcs(r.x5)} pcs`,
      cols: [['val', 'Cover incl. PR to come', 'days'], [r => r.tgt ? ((r.x1 || 0) + (r.x2 || 0)) / r.tgt : null, 'Cover, stock only', 'days'],
        ['x1', 'MSA stock', 'pcs'], ['x2', 'Store stock', 'pcs'], [r => (r.x1 || 0) + (r.x2 || 0), 'MSA + store', 'pcs'],
        ['x3', 'PR this month', 'pcs'], [r => (r.x3 || 0) - (r.x4 || 0), 'PR received (GRC)', 'pcs'], ['x4', 'PR to come', 'pcs'],
        ['x5', 'Sale MTD qty', 'pcs'], ['x6', 'Sale MTD ₹', 'inr'], [r => r.tgt ? r.tgt * monthDays() : null, 'Month sale (projected)', 'pcs'],
        ['t1', 'Note', 'txt']] },
  };
  // days in the month of the sale data (projected month sale = daily rate x days)
  const monthDays = () => { const d = new Date(((DATA && BY.STK_VS_PR && BY.STK_VS_PR.co && BY.STK_VS_PR.co.data_dt) || DATA.as_of) + 'T00:00:00'); return new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate(); };

  let DATA = null, BY = {}, ST = null, ACTS = null;
  let lastFocus = null;

  function api(path, opt = {}) {
    const o = { credentials: 'same-origin', headers: { Accept: 'application/json' }, ...opt };
    if (o.method && o.method !== 'GET') {
      const m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/);
      o.headers['X-CSRF-Token'] = m ? decodeURIComponent(m[1]) : '';
      o.headers['Content-Type'] = 'application/json';
    }
    return fetch(path, o).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (r.status === 401) { location.href = '/?next=' + encodeURIComponent(location.pathname); throw new Error('Sign in'); }
      if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : (j.title || j.error || ('HTTP ' + r.status)));
      return j.data;
    });
  }
  function toast(t) { const e = $('toast'); e.textContent = t; e.style.display = 'block'; clearTimeout(toast.t); toast.t = setTimeout(() => { e.style.display = 'none'; }, 2600); }
  const today = () => new Date().toISOString().slice(0, 10);
  const addDays = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };

  // direction: higher is better, lower is better, or a band
  const dir = k => (k.g_lo != null && k.g_hi == null) ? 1 : (k.g_hi != null && k.g_lo == null) ? -1 : 0;
  const fmtVal = (k, v) => k.unit === 'days' ? F.days(v) : F.pct(v);

  // ---- main page ----
  function load() {
    return api('/api/v1/bm/cockpit').then(d => { DATA = d; BY = {}; d.kpis.forEach(k => { BY[k.kpi] = k; }); render(); })
      .catch(e => { $('main').innerHTML = `<p class="warnbar">Could not load the cockpit: ${esc(e.message)}</p>`; $('sub').textContent = ''; });
  }

  // 08-Dec-2026 security: KPI codes, RAG values, action ids / status from the API are escaped in attributes and text
  function render() {
    const d = DATA;
    const built = d.built_at ? new Date(d.built_at.replace(' ', 'T')).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '–';
    $('sub').textContent = `APP + GM · built ${built} IST · refreshes 07:20, 11:20, 15:20`;
    const a = d.actions || {};
    $('actBtn').innerHTML = `Actions · <b>${a.open || 0}</b> open${a.overdue ? ` · <b class="od">${a.overdue} overdue</b>` : ''}`;
    const cnt = { R: 0, A: 0, G: 0, N: 0 };
    d.kpis.forEach(k => { cnt[(k.co && k.co.rag) || 'N']++; });
    const bad = (d.runs || []).filter(r => r.status !== 'OK');
    let h = '';
    if (bad.length) h += `<p class="warnbar">Part of today's build failed (${bad.map(r => esc(r.section)).join(', ')}); those tiles may be missing.</p>`;
    // focus: red company KPIs with their worst divisions
    const reds = d.kpis.filter(k => k.co && k.co.rag === 'R');
    const focus = reds.map(k => {
      const worst = k.divs.filter(x => x.rag === 'R').slice(0, 3).map(x => x.code).join(', ');
      return `<button class="fitem" type="button" data-kpi="${esc(k.kpi)}"><b>${esc(k.title)}</b> ${esc(fmtVal(k, k.co.val))}${worst ? ` · worst ${esc(worst)}` : ''}</button>`;
    }).join('') || '<span class="note">No KPI is Red at company level.</span>';
    h += `<div class="sum"><div class="box"><div class="cnt">
        <div><b style="color:var(--bad)">${cnt.R}</b><span>Red</span></div><div><b style="color:var(--warn)">${cnt.A}</b><span>Amber</span></div>
        <div><b style="color:var(--good)">${cnt.G}</b><span>Green</span></div></div></div>
      <div class="box focus"><h2>Focus now</h2><div class="flist">${focus}</div></div>
      <div class="box"><div class="note">Actions</div><div class="cnt"><div><b>${a.open || 0}</b><span>open</span></div>
        <div><b style="color:var(--bad)">${a.overdue || 0}</b><span>overdue</span></div><div><b>${a.due_week || 0}</b><span>due in 7 d</span></div>
        <div><b style="color:var(--good)">${a.done_week || 0}</b><span>done, 7 d</span></div></div></div></div>`;
    h += '<div class="grid">';
    for (const [b, name, c] of BLOCKS) {
      const ks = d.kpis.filter(k => k.block === b).sort((x, y) => x.sort - y.sort);
      h += `<section class="blk" style="--c:var(${c})" aria-label="${esc(name)}"><div class="bh"><span class="dot"></span><h2>${esc(name)}</h2>
        <span class="tag">${ks.filter(k => k.co && k.co.rag === 'R').length} Red of ${ks.length}</span></div>${ks.map(tile).join('')}</section>`;
    }
    h += '</div>';
    h += `<details class="defs" id="defs"><summary>How each KPI is measured and coloured</summary><dl>${d.kpis.map(k =>
      `<dt>${esc(k.title)}</dt><dd>${esc(k.def)} <b>${esc(k.rule_text)}</b>. Source: ${esc(k.src)}.</dd>`).join('')}</dl>
      <p class="note">Scope: apparel (Mens, Ladies, Kids) and general merchandise, without scrap. Thresholds sit in Snowflake table PULSE.BM_CKPT_KPI; the next build applies a change.</p></details>`;
    $('main').innerHTML = h;
  }

  function tile(k) {
    const r = k.co, rag = (r && r.rag) || 'N', m = K[k.kpi];
    const ab = (DATA.actions.by_kpi || {})[k.kpi];
    let trend = '';
    for (const [p, lbl] of [[k.prev, 'last build'], [k.wk, 'a week ago']]) {
      if (!p || p.val == null || !r || r.val == null) continue;
      const dlt = r.val - p.val, dd = dir(k);
      const cls = Math.abs(dlt) < 0.05 || dd === 0 ? '' : (dlt > 0) === (dd > 0) ? 'up' : 'dn';
      trend += `<span class="${cls}">${dlt >= 0 ? '▲' : '▼'} ${k.unit === 'days' ? nf(Math.abs(dlt), 0) + ' d' : nf(Math.abs(dlt), 1) + ' pts'}</span> vs ${lbl} · `;
    }
    const stale = r && r.data_dt && (new Date(DATA.as_of) - new Date(r.data_dt)) / 864e5 > 2;
    const divs = k.divs.map(x => `<button class="dv ${esc(x.rag || 'N')}" type="button" data-kpi="${esc(k.kpi)}" data-div="${esc(x.code)}"
        title="${esc(x.code)}: ${esc(fmtVal(k, x.val))} (${RAGW[x.rag || 'N']})">${esc(x.code)} ${esc(k.unit === 'days' ? (x.val >= 999 ? '∞' : nf(x.val || 0, 0)) : nf(x.val || 0, 0))}</button>`).join('');
    return `<div class="tile ${esc(rag)}" role="button" tabindex="0" data-kpi="${esc(k.kpi)}" aria-label="${esc(k.title)}: ${r ? esc(fmtVal(k, r.val)) : 'no data'}, ${RAGW[rag]}">
      <span class="bar"></span><div class="tin">
        <div><div class="tt">${esc(k.title)} <span class="rag ${esc(rag)}">${RAGW[rag]}</span>${ab ? ` <span class="abadge ${ab.overdue ? 'od' : ''}">${ab.open} action${ab.open > 1 ? 's' : ''}${ab.overdue ? `, ${ab.overdue} overdue` : ''}</span>` : ''}</div>
          <div class="val">${r ? esc(fmtVal(k, r.val)) : '–'}</div>
          <div class="rule">${esc(k.rule_text || '')}</div>
          <div class="subl">${r ? esc(m.sub(r)) : 'No data in today\'s build'}</div>
          ${trend ? `<div class="trend">${trend.replace(/ · $/, '')}</div>` : ''}</div>
        <div class="right">
          ${r ? `<div class="mjc">Categories: <b class="R">${r.nr || 0} Red</b> · <b class="A">${r.na || 0} Amber</b> · <b class="G">${r.ng || 0} Green</b></div>` : ''}
          <div class="divs">${divs}</div>
          ${r ? `<div class="fresh ${stale ? 'old' : ''}">Data of ${esc(F.date(r.data_dt))}${stale ? ' · ⚠ source is behind' : ''}</div>` : ''}
        </div></div></div>`;
  }

  // ---- drill drawer ----
  function openDrawer() { lastFocus = document.activeElement; $('dr').classList.add('open'); document.body.style.overflow = 'hidden'; $('dclose').focus(); }
  function closeDrawer() { $('dr').classList.remove('open'); document.body.style.overflow = ''; ST = null; ACTS = null; if (lastFocus) lastFocus.focus(); }

  function drill(kpi, lvl, div, mj) {
    const k = BY[kpi];
    ST = { mode: 'kpi', kpi, lvl, div: div || null, mj: mj || null, rows: null, filter: 'ALL', q: '', sort: null };
    if (!$('dr').classList.contains('open')) openDrawer();
    $('dtitle').textContent = k.title;
    const co = k.co || {};
    $('drag').className = 'rag ' + (co.rag || 'N'); $('drag').textContent = co.val != null ? `${fmtVal(k, co.val)} · ${RAGW[co.rag || 'N']}` : '';
    $('ddef').textContent = `${k.def} ${k.rule_text}.`;
    crumbs();
    $('dbody').innerHTML = '<p class="empty">Loading…</p>';
    tools();
    const q = new URLSearchParams({ kpi, lvl });
    if (div) q.set('div', div);
    if (mj) q.set('mj', mj);
    api('/api/v1/bm/cockpit/drill?' + q).then(d => {
      if (!ST || ST.kpi !== kpi || ST.lvl !== lvl || ST.div !== (div || null) || ST.mj !== (mj || null)) return;
      ST.rows = d.rows; ST.truncated = d.truncated; table();
    }).catch(e => { $('dbody').innerHTML = `<p class="empty">Could not load: ${esc(e.message)}</p>`; });
  }

  function crumbs() {
    const m = K[ST.kpi];
    const parts = [`<button type="button" data-c="DIV">All divisions</button>`];
    if (ST.div) parts.push(ST.lvl === 'MJ' && !ST.mj ? `<span class="cur">${esc(ST.div)}</span>` : `<button type="button" data-c="MJ">${esc(ST.div)}</button>`);
    if (ST.mj) parts.push(`<span class="cur">${esc(ST.mj)}</span>`);
    if (ST.lvl === 'ITEM') parts.push(`<span class="cur">${esc(m.item)}</span>`);
    let extra = '';
    if (m.item && ST.lvl === 'MJ' && ST.div) extra = ` <button type="button" class="btn sm" data-c="ITEMDIV">All ${esc(m.iw)} in ${esc(ST.div)}</button>`;
    if (m.item && ST.lvl === 'DIV') extra = ` <span class="note">· click a division, then a category, to see its ${esc(m.iw)}</span>`;
    $('crumbs').innerHTML = parts.join(' <span class="note">›</span> ') + extra;
  }

  function tools() {
    const f = ST.filter;
    $('dtools').innerHTML = `<div class="seg" role="group" aria-label="RAG filter">${['ALL', 'R', 'A', 'G'].map(x =>
      `<button type="button" data-f="${x}" aria-pressed="${f === x}">${x === 'ALL' ? 'All' : RAGW[x][0] + RAGW[x].slice(1).toLowerCase()}</button>`).join('')}</div>
      <input type="search" id="dq" placeholder="Search" value="${esc(ST.q)}" aria-label="Search rows">`;
  }

  function colsFor() {
    const m = K[ST.kpi];
    if (ST.lvl === 'ITEM') return ST.mj ? m.icols : [['mj', 'Category', 'txt'], ...m.icols];
    const head = ST.lvl === 'DIV' ? [['code', 'Division', 'txt']] : [['code', 'Category', 'txt']];
    const tail = ST.lvl === 'DIV' ? [[r => r.nr, 'Red cat.', 'int'], [r => r.na, 'Amber cat.', 'int'], [r => r.ng, 'Green cat.', 'int']] : [];
    return [...head, ...m.cols, ...tail];
  }
  const cell = (r, c) => typeof c[0] === 'function' ? c[0](r) : r[c[0]];

  function visibleRows() {
    let rows = (ST.rows || []).slice();
    if (ST.filter !== 'ALL') rows = rows.filter(r => (r.rag || 'N') === ST.filter);
    if (ST.q) { const q = ST.q.toLowerCase(); rows = rows.filter(r => [r.code, r.name, r.mj, r.div, r.t1, r.t2, r.t3].some(v => v && String(v).toLowerCase().includes(q))); }
    if (ST.sort) {
      const c = colsFor()[ST.sort.i], s = ST.sort.dir;
      rows.sort((a, b) => { const x = cell(a, c), y = cell(b, c); if (x == null) return 1; if (y == null) return -1; return (x > y ? 1 : x < y ? -1 : 0) * s; });
    }
    return rows;
  }

  function table() {
    const cols = colsFor(), rows = visibleRows(), m = K[ST.kpi];
    const canDrill = ST.lvl === 'DIV' || (ST.lvl === 'MJ' && m.item);
    const actCol = DATA.can_act;
    if (!rows.length) { $('dbody').innerHTML = `<p class="empty">${(ST.rows || []).length ? 'No row matches the filter.' : 'Nothing at this level.'}</p>`; return; }
    let h = '<table><thead><tr><th aria-label="RAG" style="width:6px;padding:0"></th><th>RAG</th><th>Action</th>';
    cols.forEach((c, i) => { const n = raw[c[2]] ? ' n' : ''; const s = ST.sort && ST.sort.i === i ? (ST.sort.dir > 0 ? ' ▲' : ' ▼') : ''; h += `<th class="${n}" data-s="${i}" scope="col">${esc(c[1])}${s}</th>`; });
    h += (canDrill ? '<th aria-label="Open"></th>' : '') + '</tr></thead><tbody>';
    rows.forEach((r, i) => {
      h += `<tr class="${esc(r.rag || 'N')}${canDrill ? ' drill' : ''}" data-i="${i}"><td class="rc"></td><td><span class="rag ${esc(r.rag || 'N')}">${esc(r.rag || '–')}</span></td>`;
      const a = r.action;
      h += '<td>' + (a ? `<button type="button" class="own ${a.overdue ? 'od' : ''}" data-act="${esc(a.id)}" title="${esc(a.note)}">${esc(a.owner_name)} · ${esc(F.date(a.due_date))}${a.overdue ? ' · overdue' : ''}</button>`
        : actCol ? `<button type="button" class="btn sm" data-assign="${i}">Assign</button>` : '') + '</td>';
      cols.forEach(c => {
        const v = cell(r, c), f = c[2];
        h += f === 'wrap' ? `<td class="wrap">${esc(v)}</td>` : `<td class="${raw[f] ? 'n' : ''}">${esc((F[f] || F.txt)(v))}</td>`;
      });
      if (canDrill) h += '<td class="go" aria-hidden="true">›</td>';
      h += '</tr>';
    });
    h += '</tbody></table>';
    if (ST.truncated) h += '<p class="note" style="padding:8px 12px">Showing the first rows only; download the CSV or narrow the search.</p>';
    if (ST.lvl === 'ITEM') h += `<p class="note" style="padding:8px 12px">Items are the largest per category (up to 100 articles, 200 vendors or 300 POs).</p>`;
    $('dbody').innerHTML = h;
    ST.view = rows;
  }

  function csv() {
    let cols, rows, name;
    if (ST && ST.mode === 'kpi') {
      cols = [['div', 'Division', 'txt'], ...colsFor().filter(c => c[0] !== 'div'), ['rag', 'RAG', 'txt']]; rows = ST.view || []; name = `bm-cockpit-${ST.kpi}-${ST.lvl}`;
      rows = rows.map(r => ({ ...r, _own: r.action ? `${r.action.owner_name} (${r.action.due_date})` : '' }));
      cols.push(['_own', 'Action owner (due)', 'txt']);
    } else if (ACTS) {
      cols = [['id', 'Id', 'txt'], [a => (BY[a.kpi] || {}).title || a.kpi, 'KPI', 'txt'], ['lvl', 'Level', 'txt'], ['code', 'Row', 'txt'], ['name', 'Name', 'txt'], ['div', 'Division', 'txt'], ['mj', 'Category', 'txt'],
        ['owner_code', 'Owner code', 'txt'], ['owner_name', 'Owner', 'txt'], ['due_date', 'Due', 'txt'], ['status', 'Status', 'txt'], ['note', 'Note', 'txt'], ['created_by_name', 'Raised by', 'txt'], ['created_at', 'Raised at', 'txt']];
      rows = ACTS.view || []; name = 'bm-cockpit-actions';
    } else return;
    // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ (or tab/CR) get a leading ' (numbers unchanged)
    const q = v => { let s = v == null ? '' : String(v); if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s) && !/^[+-]?\d+(\.\d+)?$/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const lines = [cols.map(c => q(c[1])).join(',')].concat(rows.map(r => cols.map(c => q(cell(r, c))).join(',')));
    const blob = new Blob(['﻿' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
    const u = URL.createObjectURL(blob), el = document.createElement('a');
    el.href = u; el.download = `${name}-${DATA.as_of}.csv`; document.body.appendChild(el); el.click(); el.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000);
  }

  // ---- assign / edit an action ----
  let DLG = null;
  function assign(row) {
    DLG = { mode: 'new', row, kpi: ST.kpi, lvl: ST.lvl, owner: null };
    $('atitle').textContent = 'Assign an action';
    const k = BY[ST.kpi];
    $('arow').textContent = `${k.title} · ${ST.lvl === 'DIV' ? 'Division' : ST.lvl === 'MJ' ? 'Category' : K[ST.kpi].item.replace(/s$/, '')} ${row.code}${row.name && row.name !== row.code ? ' – ' + row.name : ''} · ${fmtVal(k, row.val)} ${RAGW[row.rag || 'N']}`;
    $('aowner').value = ''; $('aowner').disabled = false; $('adue').value = addDays(7); $('adue').min = today(); $('anote').value = ''; $('aerr').textContent = '';
    $('opick').style.display = 'none';
    $('adlg').showModal(); $('aowner').focus();
  }
  function editAction(a) {
    DLG = { mode: 'edit', a, owner: { emp_code: a.owner_code, display_name: a.owner_name } };
    $('atitle').textContent = 'Update action';
    $('arow').textContent = `${(BY[a.kpi] || {}).title || a.kpi} · ${a.code}${a.name && a.name !== a.code ? ' – ' + a.name : ''} · raised by ${a.created_by_name || a.created_by}`;
    $('aowner').value = `${a.owner_name} (${a.owner_code})`; $('adue').value = a.due_date; $('adue').min = ''; $('anote').value = a.note || ''; $('aerr').textContent = '';
    $('opick').style.display = 'none';
    $('adlg').showModal();
  }
  let ot = null;
  function ownerSearch() {
    const q = $('aowner').value.trim();
    if (DLG) DLG.owner = null;
    clearTimeout(ot);
    if (q.length < 2) { $('opick').style.display = 'none'; return; }
    ot = setTimeout(() => api('/api/v1/bm/owners?q=' + encodeURIComponent(q)).then(list => {
      $('opick').innerHTML = list.length ? list.map((u, i) => `<button type="button" role="option" data-o="${i}">${esc(u.display_name)} <small>${esc(u.emp_code)} · ${esc(u.designation || '')} · ${esc(u.hr_department || u.location_name || '')}</small></button>`).join('')
        : '<div class="note" style="padding:6px 8px">No active employee matches.</div>';
      $('opick').style.display = 'block'; $('opick')._list = list;
    }).catch(e => { $('aerr').textContent = e.message; }), 250);
  }
  function saveAction(ev) {
    ev.preventDefault();
    const due = $('adue').value, note = $('anote').value.trim();
    if (!DLG.owner) { $('aerr').textContent = 'Pick the owner from the list.'; return; }
    if (!due) { $('aerr').textContent = 'Set a due date.'; return; }
    $('asave').disabled = true;
    let p;
    if (DLG.mode === 'new') {
      const r = DLG.row;
      p = api('/api/v1/bm/actions', { method: 'POST', body: JSON.stringify({ kpi: DLG.kpi, lvl: DLG.lvl, code: String(r.code), name: r.name || '', div: r.div || null, mj: r.mj || null,
        rag: r.rag || null, val: r.val, as_of: DATA.as_of, owner_code: DLG.owner.emp_code, due_date: due, note }) })
        .then(a => { r.action = { id: a.id, owner_code: a.owner_code, owner_name: a.owner_name, due_date: a.due_date, note: a.note, overdue: false }; toast(`Assigned to ${a.owner_name}`); });
    } else {
      p = api('/api/v1/bm/actions/' + DLG.a.id, { method: 'PUT', body: JSON.stringify({ owner_code: DLG.owner.emp_code, due_date: due, note }) })
        .then(() => toast('Action updated'));
    }
    p.then(() => { $('adlg').close(); refreshAfterAction(); }).catch(e => { $('aerr').textContent = e.message; }).finally(() => { $('asave').disabled = false; });
  }
  function refreshAfterAction() {
    if (ST && ST.mode === 'kpi') table();
    if (ACTS) loadActions();
    api('/api/v1/bm/cockpit').then(d => { DATA = d; BY = {}; d.kpis.forEach(k => { BY[k.kpi] = k; }); render(); }).catch(() => {});
  }

  // ---- actions list ----
  function openActions(status) {
    ST = null;
    ACTS = { status: status || 'open', mine: false, rows: null, q: '' };
    if (!$('dr').classList.contains('open')) openDrawer();
    $('dtitle').textContent = 'Actions'; $('drag').className = ''; $('drag').textContent = '';
    $('crumbs').innerHTML = ''; $('ddef').textContent = 'Every action raised on the cockpit. Mark it done when the row is fixed; the KPI colour shows whether it worked.';
    loadActions();
  }
  function actTools() {
    $('dtools').innerHTML = `<div class="seg" role="group" aria-label="Status">${[['open', 'Open'], ['overdue', 'Overdue'], ['done', 'Done'], ['dropped', 'Dropped'], ['all', 'All']].map(([s, l]) =>
      `<button type="button" data-as="${s}" aria-pressed="${ACTS.status === s}">${l}</button>`).join('')}</div>
      <div class="seg"><button type="button" data-mine="1" aria-pressed="${ACTS.mine}">Mine only</button></div>
      <input type="search" id="aq" placeholder="Search" value="${esc(ACTS.q)}" aria-label="Search actions">`;
  }
  function loadActions() {
    actTools();
    $('dbody').innerHTML = '<p class="empty">Loading…</p>';
    const q = new URLSearchParams({ status: ACTS.status }); if (ACTS.mine) q.set('mine', 'true');
    api('/api/v1/bm/actions?' + q).then(rows => { if (!ACTS) return; ACTS.rows = rows; actTable(); })
      .catch(e => { $('dbody').innerHTML = `<p class="empty">Could not load: ${esc(e.message)}</p>`; });
  }
  function actTable() {
    let rows = ACTS.rows || [];
    if (ACTS.q) { const q = ACTS.q.toLowerCase(); rows = rows.filter(a => [a.code, a.name, a.owner_name, a.owner_code, a.note, a.div, a.mj, (BY[a.kpi] || {}).title].some(v => v && String(v).toLowerCase().includes(q))); }
    ACTS.view = rows;
    if (!rows.length) { $('dbody').innerHTML = '<p class="empty">No actions here.</p>'; return; }
    const lv = { CO: 'Company', DIV: 'Division', MJ: 'Category', ITEM: 'Item' };
    let h = '<table class="acts"><thead><tr><th>Status</th><th>KPI</th><th>Row</th><th>Owner</th><th>Due</th><th>What to do</th><th>Raised</th><th></th></tr></thead><tbody>';
    rows.forEach((a, i) => {
      const st = a.overdue ? '<span class="st od">overdue</span>' : `<span class="st ${esc(a.status)}">${esc(a.status)}</span>`;
      const row = `${lv[a.lvl]} <b>${esc(a.code)}</b>${a.name && a.name !== a.code ? ' – ' + esc(a.name) : ''}${a.lvl === 'ITEM' && a.mj ? ` <span class="note">(${esc(a.mj)})</span>` : ''}`;
      const btns = !DATA.can_act ? '' : a.status === 'open'
        ? `<button type="button" class="btn sm" data-done="${i}">Done</button> <button type="button" class="btn sm" data-edit="${i}">Edit</button> <button type="button" class="btn sm" data-drop="${i}">Drop</button>`
        : `<button type="button" class="btn sm" data-reopen="${i}">Reopen</button>`;
      h += `<tr><td>${st}</td><td>${esc((BY[a.kpi] || {}).title || a.kpi)}${a.rag ? ` <span class="rag ${esc(a.rag)}">${esc(a.rag)}</span>` : ''}</td><td class="wrap">${row}</td>
        <td>${esc(a.owner_name)} <span class="note">${esc(a.owner_code)}</span></td><td>${esc(F.date(a.due_date))}</td>
        <td class="wrap">${esc(a.note)}${a.close_note ? `<br><span class="note">Closed: ${esc(a.close_note)}</span>` : ''}</td>
        <td><span class="note">${esc(a.created_by_name || a.created_by)} · ${esc(F.date((a.created_at || '').slice(0, 10)))}</span></td><td>${btns}</td></tr>`;
    });
    $('dbody').innerHTML = h + '</tbody></table>';
  }
  function setStatus(a, status) {
    let note = null;
    if (status !== 'open') { note = prompt(status === 'done' ? 'What was done? (optional)' : 'Why is it dropped? (optional)', ''); if (note === null) return; }
    api('/api/v1/bm/actions/' + a.id, { method: 'PUT', body: JSON.stringify(note === null ? { status } : { status, note }) })
      .then(() => { toast(status === 'open' ? 'Reopened' : status === 'done' ? 'Marked done' : 'Dropped'); refreshAfterAction(); })
      .catch(e => toast(e.message));
  }

  // ---- events ----
  $('main').addEventListener('click', e => {
    const dv = e.target.closest('.dv');
    if (dv) { e.stopPropagation(); drill(dv.dataset.kpi, 'MJ', dv.dataset.div); return; }
    const f = e.target.closest('.fitem'); if (f) { drill(f.dataset.kpi, 'DIV'); return; }
    const t = e.target.closest('.tile'); if (t) drill(t.dataset.kpi, 'DIV');
  });
  $('main').addEventListener('keydown', e => {
    const t = e.target.closest('.tile');
    if (t && e.target === t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); drill(t.dataset.kpi, 'DIV'); }
  });
  $('crumbs').addEventListener('click', e => {
    const b = e.target.closest('button[data-c]'); if (!b || !ST) return;
    if (b.dataset.c === 'DIV') drill(ST.kpi, 'DIV');
    else if (b.dataset.c === 'MJ') drill(ST.kpi, 'MJ', ST.div);
    else if (b.dataset.c === 'ITEMDIV') drill(ST.kpi, 'ITEM', ST.div);
  });
  $('dtools').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (ST && b.dataset.f) { ST.filter = b.dataset.f; tools(); table(); }
    if (ACTS && b.dataset.as) { ACTS.status = b.dataset.as; loadActions(); }
    if (ACTS && b.dataset.mine) { ACTS.mine = !ACTS.mine; loadActions(); }
  });
  $('dtools').addEventListener('input', e => {
    if (e.target.id === 'dq' && ST) { ST.q = e.target.value; table(); }
    if (e.target.id === 'aq' && ACTS) { ACTS.q = e.target.value; actTable(); }
  });
  $('dbody').addEventListener('click', e => {
    if (ACTS && !ST) {
      const b = e.target.closest('button'); if (!b) return;
      const pick = k => ACTS.view[+b.dataset[k]];
      if (b.dataset.done) setStatus(pick('done'), 'done');
      else if (b.dataset.drop) setStatus(pick('drop'), 'dropped');
      else if (b.dataset.reopen) setStatus(pick('reopen'), 'open');
      else if (b.dataset.edit) editAction(pick('edit'));
      return;
    }
    if (!ST) return;
    const th = e.target.closest('th[data-s]');
    if (th) { const i = +th.dataset.s; ST.sort = ST.sort && ST.sort.i === i ? { i, dir: -ST.sort.dir } : { i, dir: -1 }; table(); return; }
    const as = e.target.closest('button[data-assign]'); if (as) { assign(ST.view[+as.dataset.assign]); return; }
    const own = e.target.closest('button[data-act]');
    if (own) {
      api('/api/v1/bm/actions?status=open&kpi=' + encodeURIComponent(ST.kpi)).then(list => {
        const a = list.find(x => String(x.id) === own.dataset.act);
        if (a && DATA.can_act) editAction(a); else if (a) toast(`${a.owner_name} · due ${a.due_date}: ${a.note}`);
      }).catch(err => toast(err.message));
      return;
    }
    const tr = e.target.closest('tr.drill'); if (!tr) return;
    const r = ST.view[+tr.dataset.i];
    if (ST.lvl === 'DIV') drill(ST.kpi, 'MJ', r.code);
    else if (ST.lvl === 'MJ') drill(ST.kpi, 'ITEM', r.div, r.code);
  });
  $('dclose').addEventListener('click', closeDrawer);
  $('scrim').addEventListener('click', closeDrawer);
  $('dcsv').addEventListener('click', csv);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('dr').classList.contains('open') && !$('adlg').open) closeDrawer(); });
  $('actBtn').addEventListener('click', () => openActions('open'));
  $('defBtn').addEventListener('click', () => { const d = $('defs'); if (d) { d.open = true; d.scrollIntoView({ behavior: 'smooth' }); } });
  $('aowner').addEventListener('input', ownerSearch);
  $('opick').addEventListener('click', e => {
    const b = e.target.closest('button[data-o]'); if (!b) return;
    const u = $('opick')._list[+b.dataset.o]; DLG.owner = u; $('aowner').value = `${u.display_name} (${u.emp_code})`; $('opick').style.display = 'none'; $('adue').focus();
  });
  $('aform').addEventListener('submit', saveAction);
  $('acancel').addEventListener('click', () => $('adlg').close());

  load();
})();
