/* HR Head Cockpit (read-only): 12 RAG KPIs in four groups; a card drills company -> location type -> location -> employee / seat.
   Data: /api/v1/hrck/cockpit and /cockpit/drill (pulse/modules/hr_cockpit.py). Numbers: Snowflake PULSE.HR_CKPT_FACT. */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const BLOCKS = [['MP', 'Manpower vs budget'], ['ATT', 'Attendance'], ['LIFE', 'Exits & F&F'], ['COST', 'Cost & care']];
  const RAGW = { R: 'Red', A: 'Amber', G: 'Green', N: 'No data' };

  const nf = (v, d) => Number(v).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });
  const F = {
    inr: v => v == null ? '–' : Math.abs(v) >= 1e7 ? '₹' + nf(v / 1e7, 2) + ' Cr' : Math.abs(v) >= 1e5 ? '₹' + nf(v / 1e5, 1) + ' L' : '₹' + nf(v, 0),
    pct: v => v == null ? '–' : nf(v, 1) + '%',
    int: v => v == null ? '–' : nf(v, 0),
    txt: v => v == null ? '' : v,
    date: v => v ? new Date(v + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: '2-digit' }) : '–',
    mon: v => v ? new Date(v + 'T00:00:00').toLocaleDateString('en-IN', { month: 'short', year: 'numeric' }) : '–',
  };
  const NUM = { inr: 1, pct: 1, int: 1 };

  const K = {
    SEAT_FILL: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} budget seats filled · ${F.int(r.x1)} vacant`,
      cols: [['tgt', 'Budget seats', 'int'], ['act', 'Filled', 'int'], ['x1', 'Vacant', 'int'], ['val', 'Filled %', 'pct'], ['x2', 'Excess employees', 'int']],
      item: 'Vacant seats', iw: 'vacant seats', icols: [['name', 'Designation', 'txt'], ['t1', 'Department', 'txt'], ['t2', 'Sub-department', 'txt'], ['tgt', 'Budget seats', 'int'],
        ['act', 'Filled', 'int'], ['x1', 'Vacant', 'int'], ['val', 'Filled %', 'pct'], ['x2', 'Excess on this seat type', 'int']] },
    JOIN_EXIT: { sub: r => `${F.int(r.act)} joined · ${F.int(r.tgt)} left`,
      cols: [['act', 'Joined', 'int'], ['tgt', 'Left', 'int'], [r => (r.act || 0) - (r.tgt || 0), 'Net change', 'int'], ['val', 'Joiners vs exits', 'pct'], ['x1', 'Active employees', 'int']] },
    SM_ASM_SHORT: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} stores · SM short ${F.int(r.x1)} · ASM short ${F.int(r.x2)}`,
      cols: [['name', 'Store', 'txt'], ['t1', 'Status', 'txt'], ['x1', 'SM short', 'int'], ['x2', 'ASM short', 'int'], ['x3', 'All designations short', 'int'], ['x4', 'Excess', 'int'],
        ['t2', 'Zone / region', 'txt'], ['t3', 'Opening date', 'date']] },
    ATT_PCT: { sub: r => `${F.int(r.act)} present of ${F.int(r.tgt)} marked days · ${F.int(r.x2)} employees`,
      cols: [['val', 'Attendance', 'pct'], ['act', 'Present days', 'int'], ['x1', 'Absent days', 'int'], ['x3', 'Leave days', 'int'], ['x2', 'Employees', 'int']] },
    ABSENT_7: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} employees absent 7+ days`,
      cols: [['act', 'Absent 7+ days', 'int'], ['tgt', 'Employees', 'int'], ['val', 'Share', 'pct'], ['x1', 'All absent days', 'int']],
      item: 'Employees', iw: 'employees', icols: [['code', 'E-code', 'txt'], ['name', 'Name', 'txt'], ['t1', 'Designation', 'txt'], ['t2', 'Department', 'txt'],
        ['x1', 'Absent days', 'int'], ['x2', 'Present days', 'int'], ['x3', 'Leave days', 'int']] },
    MISS_PUNCH: { sub: r => `${F.int(r.act)} miss-punch days of ${F.int(r.tgt)} marked`,
      cols: [['act', 'Miss-punch days', 'int'], ['tgt', 'Marked days', 'int'], ['val', 'Share', 'pct'], ['x1', 'Employees', 'int']],
      item: 'Employees', iw: 'employees', icols: [['code', 'E-code', 'txt'], ['name', 'Name', 'txt'], ['t1', 'Designation', 'txt'], ['t2', 'Department', 'txt'],
        ['x1', 'Miss-punch days', 'int'], ['x2', 'Present days', 'int']] },
    ATTRITION: { sub: r => `${F.int(r.act)} separated since the 26th · ${F.int(r.x1)} active`,
      cols: [['act', 'Separated (cycle)', 'int'], ['x1', 'Active', 'int'], ['val', 'Attrition', 'pct'], ['x2', 'Separated, 90 days', 'int']],
      item: 'Employees', iw: 'separated employees', icols: [['code', 'E-code', 'txt'], ['name', 'Name', 'txt'], ['t1', 'Designation', 'txt'], ['t3', 'Separated on', 'date'],
        ['x1', 'Days worked', 'int'], ['t2', 'Reason', 'wrap']] },
    EARLY_EXIT: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} exits in 90 days had worked < 90 days`,
      cols: [['act', 'Exits < 90 days', 'int'], ['tgt', 'All exits, 90 days', 'int'], ['val', 'Share', 'pct'], ['x1', 'Active', 'int']],
      item: 'Employees', iw: 'early exits', icols: [['code', 'E-code', 'txt'], ['name', 'Name', 'txt'], ['t1', 'Designation', 'txt'], ['t3', 'Separated on', 'date'],
        ['x1', 'Days worked', 'int'], ['t2', 'Reason', 'wrap']] },
    FNF_AGED: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} pending F&F are over 45 days old`,
      cols: [['act', 'Over 45 days', 'int'], ['tgt', 'Pending F&F', 'int'], ['val', 'Share', 'pct']],
      item: 'Employees', iw: 'employees', icols: [['code', 'E-code', 'txt'], ['name', 'Name', 'txt'], ['t1', 'Designation', 'txt'], ['t3', 'Leaving date', 'date'],
        ['x1', 'Days since leaving', 'int'], ['x2', 'Gross salary', 'inr'], ['t2', 'Separation type', 'txt']] },
    STORE_COST: { sub: r => `CTC ${F.inr(r.act)} on sale ${F.inr(r.tgt)} · ${F.mon(r.data_dt)} · ${F.inr(r.x2)} a head`,
      cols: [['act', 'Salary CTC', 'inr'], ['tgt', 'Net sale', 'inr'], ['val', 'Cost to sale', 'pct'], ['x1', 'Employees paid', 'int'], ['x2', 'CTC per head', 'inr']] },
    CTC_MOM: { sub: r => `${F.mon(r.data_dt)} CTC ${F.inr(r.act)} vs ${F.inr(r.tgt)} · heads ${F.int(r.x1)} vs ${F.int(r.x2)}`,
      cols: [['act', 'CTC, last closed month', 'inr'], ['tgt', 'CTC, month before', 'inr'], ['val', 'Change', 'pct'], ['x1', 'Employees', 'int'], ['x2', 'Employees, month before', 'int']] },
    MEDI_CARD: { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)} non-ESIC staff have no medical card`,
      cols: [['act', 'Without card', 'int'], ['tgt', 'Non-ESIC employees', 'int'], ['val', 'Share', 'pct']],
      item: 'Employees', iw: 'employees', icols: [['code', 'E-code', 'txt'], ['name', 'Name', 'txt'], ['t1', 'Designation', 'txt'], ['t2', 'Department', 'txt'], ['t3', 'Joined', 'date']] },
  };

  const GEN = { sub: r => `${F.int(r.act)} of ${F.int(r.tgt)}`, cols: [['act', 'Actual', 'int'], ['tgt', 'Base', 'int'], ['val', 'Value', 'pct']] };
  const KK = kpi => K[kpi] || GEN;
  let DATA = null, BY = {}, ST = null, lastFocus = null;

  function api(path) {
    return fetch(path, { credentials: 'same-origin', headers: { Accept: 'application/json' } }).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (r.status === 401) { location.href = '/?next=' + encodeURIComponent(location.pathname); throw new Error('Sign in'); }
      if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : (j.title || ('HTTP ' + r.status)));
      return j.data;
    });
  }
  const fmtVal = (k, v) => (k.kpi === 'CTC_MOM' && v > 0 ? '+' : '') + F.pct(v);
  const target = k => String(k.rule_text || '').split('·')[0].replace(/^\s*Green\s*/, 'Target ').trim();
  const monthly = k => k.kpi === 'STORE_COST' || k.kpi === 'CTC_MOM';

  // ---- main page ----
  function load() {
    api('/api/v1/hrck/cockpit').then(d => { DATA = d; BY = {}; d.kpis.forEach(k => { BY[k.kpi] = k; }); render(); })
      .catch(e => { $('main').innerHTML = `<p class="warnbar">Could not load the cockpit: ${esc(e.message)}</p>`; $('sub').textContent = ''; });
  }

  function render() {
    const d = DATA;
    const built = d.built_at ? new Date(d.built_at.replace(' ', 'T')).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '–';
    $('sub').textContent = `All locations · updated ${built} · refreshes 07:35, 10:35, 13:35`;
    const cnt = { R: 0, A: 0, G: 0 };
    d.kpis.forEach(k => { const r = k.co && k.co.rag; if (cnt[r] != null) cnt[r]++; });
    $('tally').innerHTML = `<b class="R">${cnt.R}</b> red · <b class="A">${cnt.A}</b> amber · <b class="G">${cnt.G}</b> green`;
    let h = '';
    const bad = (d.runs || []).filter(r => r.status !== 'OK');
    if (bad.length) h += `<p class="warnbar">Part of today's refresh failed (${bad.map(r => esc(r.section)).join(', ')}); some cards may be missing.</p>`;
    for (const [b, name] of BLOCKS) {
      const ks = d.kpis.filter(k => k.block === b).sort((x, y) => x.sort - y.sort);
      h += `<section aria-label="${esc(name)}"><h2>${esc(name)}</h2><div class="cards">${ks.map(card).join('')}</div></section>`;
    }
    h += `<details class="defs" id="defs"><summary>How each KPI is measured</summary><dl>${d.kpis.map(k =>
      `<dt>${esc(k.title)}</dt><dd>${esc(k.def)} ${esc(k.rule_text)}. <span style="opacity:.75">Source: ${esc(k.src)}.</span></dd>`).join('')}</dl>
      <p>All HRMS locations. Attendance and attrition follow the HR cycle from the 26th; cost cards use the last closed salary month.</p></details>`;
    $('main').innerHTML = h;
  }

  function card(k) {
    const r = k.co, rag = (r && r.rag) || 'N', m = K[k.kpi] || GEN;
    const stale = r && r.data_dt && (new Date(DATA.as_of) - new Date(r.data_dt)) / 864e5 > (monthly(k) ? 62 : 2);
    const when = r && monthly(k) ? F.mon(r.data_dt) : '';
    // 08-Dec-2026 security: API values in attributes are escaped
    return `<button class="card ${esc(rag)}" type="button" data-kpi="${esc(k.kpi)}" aria-label="${esc(k.title)}: ${r ? esc(fmtVal(k, r.val)) : 'no data'}, ${RAGW[rag]}">
      <div class="ct"><span class="dot"></span>${esc(k.title)}</div>
      <div class="cv">${r ? esc(fmtVal(k, r.val)) : '–'}</div>
      <div class="cs">${r ? esc(m.sub(r)) : 'No data today'}</div>
      <div class="cf"><span>${esc(target(k))}</span><span class="${stale ? 'old' : ''}">${stale ? 'Source is behind' : esc(when)}</span></div>
    </button>`;
  }

  // ---- drill panel ----
  function openDrawer() { lastFocus = document.activeElement; $('dr').classList.add('open'); document.body.style.overflow = 'hidden'; $('dclose').focus(); }
  function closeDrawer() { $('dr').classList.remove('open'); document.body.style.overflow = ''; ST = null; if (lastFocus) lastFocus.focus(); }

  function drill(kpi, lvl, div, mj) {
    const k = BY[kpi], co = k.co || {};
    ST = { kpi, lvl, div: div || null, mj: mj || null, rows: null, filter: 'ALL', q: '', sort: null };
    if (!$('dr').classList.contains('open')) openDrawer();
    $('dtitle').textContent = k.title;
    $('dval').className = 'pill ' + (co.rag || 'N'); $('dval').textContent = co.val != null ? fmtVal(k, co.val) : '';
    crumbs(); tools();
    $('dbody').innerHTML = '<p class="empty">Loading…</p>';
    const q = new URLSearchParams({ kpi, lvl });
    if (div) q.set('div', div);
    if (mj) q.set('mj', mj);
    api('/api/v1/hrck/cockpit/drill?' + q).then(d => {
      if (!ST || ST.kpi !== kpi || ST.lvl !== lvl || ST.div !== (div || null) || ST.mj !== (mj || null)) return;
      ST.rows = d.rows; ST.truncated = d.truncated; table();
    }).catch(e => { $('dbody').innerHTML = `<p class="empty">Could not load: ${esc(e.message)}</p>`; });
  }

  function crumbs() {
    const m = KK(ST.kpi), sep = '<span class="sep">/</span>';
    const p = [ST.lvl === 'DIV' ? '<span class="cur">All location types</span>' : '<button type="button" data-c="DIV">All location types</button>'];
    if (ST.div) p.push(ST.lvl === 'MJ' ? `<span class="cur">${esc(ST.div)}</span>` : `<button type="button" data-c="MJ">${esc(ST.div)}</button>`);
    if (ST.mj) p.push(`<span class="cur">${esc(ST.mj)}</span>`);
    else if (ST.lvl === 'ITEM') p.push(`<span class="cur">${esc(m.item)}</span>`);
    $('crumbs').innerHTML = p.join(sep);
  }

  function tools() {
    const hint = ST.lvl === 'DIV' ? 'Click a row to see its locations'
      : ST.lvl === 'MJ' && KK(ST.kpi).item ? `Click a location to see its ${esc(KK(ST.kpi).iw)}` : '';
    $('dtools').innerHTML = `<div class="seg" role="group" aria-label="Filter">${['ALL', 'R', 'A', 'G'].map(x =>
      `<button type="button" data-f="${x}" aria-pressed="${ST.filter === x}">${x === 'ALL' ? 'All' : RAGW[x]}</button>`).join('')}</div>
      <input type="search" id="dq" placeholder="Search" value="${esc(ST.q)}" aria-label="Search rows">
      ${hint ? `<span class="hint">${hint}</span>` : ''}
      <button class="btn" id="dcsv" type="button">Download CSV</button>`;
  }

  function colsFor() {
    const m = KK(ST.kpi);
    if (ST.lvl === 'ITEM') return ST.mj ? m.icols : [['mj', 'Location', 'txt'], ...m.icols];
    if (ST.lvl === 'DIV') return [['code', 'Location type', 'txt'], ...m.cols, [r => r.n, 'Locations', 'int'], [r => r.nr, 'Red', 'int']];
    return [['code', 'Location', 'txt'], ...(ST.kpi === 'SM_ASM_SHORT' ? [] : [['name', 'Name', 'txt']]), ...m.cols];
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
    const cols = colsFor(), rows = visibleRows(), m = KK(ST.kpi);
    const canDrill = ST.lvl === 'DIV' || (ST.lvl === 'MJ' && m.item);
    if (!rows.length) { $('dbody').innerHTML = `<p class="empty">${(ST.rows || []).length ? 'No row matches the filter.' : 'Nothing at this level.'}</p>`; ST.view = []; return; }
    let h = '<table><thead><tr><th aria-label="Status"></th>';
    cols.forEach((c, i) => { const s = ST.sort && ST.sort.i === i ? (ST.sort.dir > 0 ? ' ↑' : ' ↓') : ''; h += `<th class="${NUM[c[2]] ? 'n' : ''}" data-s="${i}" scope="col">${esc(c[1])}${s}</th>`; });
    h += (canDrill ? '<th aria-label="Open"></th>' : '') + '</tr></thead><tbody>';
    rows.forEach((r, i) => {
      // 08-Dec-2026 security: r.rag comes from the API - escaped in the class attribute
      h += `<tr class="${esc(r.rag || 'N')}${canDrill ? ' go' : ''}" data-i="${i}"><td class="d"><span class="dot" title="${RAGW[r.rag || 'N']}"></span></td>`;
      cols.forEach(c => {
        const v = cell(r, c), f = c[2];
        h += f === 'wrap' ? `<td class="w">${esc(v)}</td>` : `<td class="${NUM[f] ? 'n' : ''}">${esc((F[f] || F.txt)(v))}</td>`;
      });
      if (canDrill) h += '<td><span class="arrow">›</span></td>';
      h += '</tr>';
    });
    h += '</tbody></table>';
    if (ST.truncated) h += '<p class="foot">Showing the first rows only; download the CSV or narrow the search.</p>';
    else if (ST.lvl === 'ITEM') h += '<p class="foot">Up to 300 rows per location.</p>';
    $('dbody').innerHTML = h;
    ST.view = rows;
  }

  function csv() {
    if (!ST) return;
    const cols = [['div', 'Location type', 'txt'], ...colsFor().filter(c => c[0] !== 'div'), [r => RAGW[r.rag || 'N'], 'Status', 'txt']];
    // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ (or tab/CR) get a leading '
    const q = v => { let s = v == null ? '' : String(v); if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s) && !/^[+-]?\d+(\.\d+)?$/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const lines = [cols.map(c => q(c[1])).join(',')].concat((ST.view || []).map(r => cols.map(c => q(cell(r, c))).join(',')));
    const blob = new Blob(['﻿' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
    const u = URL.createObjectURL(blob), el = document.createElement('a');
    el.href = u; el.download = `hr-cockpit-${ST.kpi}-${ST.lvl}-${DATA.as_of}.csv`; document.body.appendChild(el); el.click(); el.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000);
  }

  // ---- events ----
  $('main').addEventListener('click', e => { const c = e.target.closest('.card'); if (c) drill(c.dataset.kpi, 'DIV'); });
  $('crumbs').addEventListener('click', e => {
    const b = e.target.closest('button[data-c]'); if (!b || !ST) return;
    if (b.dataset.c === 'DIV') drill(ST.kpi, 'DIV'); else drill(ST.kpi, 'MJ', ST.div);
  });
  $('dtools').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b || !ST) return;
    if (b.id === 'dcsv') { csv(); return; }
    if (b.dataset.f) { ST.filter = b.dataset.f; $('dtools').querySelectorAll('[data-f]').forEach(x => x.setAttribute('aria-pressed', x.dataset.f === ST.filter)); table(); }
  });
  $('dtools').addEventListener('input', e => { if (e.target.id === 'dq' && ST) { ST.q = e.target.value; table(); } });
  $('dbody').addEventListener('click', e => {
    if (!ST) return;
    const th = e.target.closest('th[data-s]');
    if (th) { const i = +th.dataset.s; ST.sort = ST.sort && ST.sort.i === i ? { i, dir: -ST.sort.dir } : { i, dir: -1 }; table(); return; }
    const tr = e.target.closest('tr.go'); if (!tr) return;
    const r = ST.view[+tr.dataset.i];
    if (ST.lvl === 'DIV') drill(ST.kpi, 'MJ', r.code);
    else if (ST.lvl === 'MJ') drill(ST.kpi, 'ITEM', r.div, r.code);
  });
  $('dclose').addEventListener('click', closeDrawer);
  $('scrim').addEventListener('click', closeDrawer);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('dr').classList.contains('open')) closeDrawer(); });
  $('defBtn').addEventListener('click', () => { const d = $('defs'); if (d) { d.open = true; d.scrollIntoView({ behavior: 'smooth' }); } });

  load();
})();
