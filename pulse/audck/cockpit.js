(function () {
  const $ = id => document.getElementById(id);
  // 08-Dec-2026 security: esc also encodes the single quote (defence in depth for attribute values)
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = v => v === null || v === undefined || v === '' || isNaN(+v) ? null : +v;
  const f = (v, d = 0) => { v = num(v); return v === null ? '–' : v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d }); };
  const lakh = v => num(v) === null ? '–' : '₹' + f(v / 1e5, 2) + ' L';
  const PLABEL = { OPEN: 'Open now', TD: 'TD', L7D: 'L-7D', MTD: 'MTD', YTD: 'YTD' };
  const UNIT = { HU: 'HUs', CASES: 'cases' };
  const unitOf = (r, p) => UNIT[r.metric] || (p === 'OPEN' ? 'locations' : 'gap items');
  // the cockpit's blocks: parameter numbers of GOLD.AUDIT_COCKPIT_PARAM
  const BLOCKS = [
    { name: 'In transit', c: '--t-pur', seqs: [1, 2, 3, 4, 5, 6] },
    { name: 'Store stock', c: '--t-inv', seqs: [7, 8, 9, 13, 15] },
    { name: 'Cash & banking', c: '--t-fund', seqs: [11, 12, 17] },
  ];
  let DATA = null, P = 'MTD', Z = '';
  try { P = localStorage.getItem('audCockpitPeriod') || 'MTD'; } catch (e) { /* storage off */ }

  function api(path) {
    return fetch(path, { credentials: 'same-origin', headers: { Accept: 'application/json' } }).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (r.status === 401) { location.href = '/?next=' + encodeURIComponent(location.pathname); throw new Error('Sign in'); }
      if (!r.ok) throw new Error(j.detail || j.error || ('HTTP ' + r.status));
      return j.data;
    });
  }

  function load() {
    $('main').innerHTML = '<p class="note">Loading the cockpit…</p>';
    api('/api/v1/audit-cockpit' + (Z ? '?zone=' + encodeURIComponent(Z) : '')).then(d => {
      DATA = d;
      const sel = $('zone');
      if (sel.options.length === 1) d.zones.forEach(z => sel.insertAdjacentHTML('beforeend', `<option>${esc(z)}</option>`));
      render();
    }).catch(e => { $('main').innerHTML = `<p class="warnbar">${esc(e.message)}</p>`; });
  }

  function render() {
    document.querySelectorAll('#per button').forEach(b => b.setAttribute('aria-pressed', b.dataset.p === P));
    $('sub').textContent = `${PLABEL[P]} · ${Z || 'all zones'} · refreshed ${DATA.refreshed || '–'} · YTD from 1 April`;
    const by = {}; DATA.rows.forEach(r => by[r.seq] = r);
    const known = new Set(BLOCKS.flatMap(b => b.seqs));
    const extra = DATA.rows.filter(r => !known.has(r.seq)).map(r => r.seq);
    const blocks = extra.length ? BLOCKS.concat([{ name: 'Other', c: '--t-exp', seqs: extra }]) : BLOCKS;
    $('main').innerHTML = blocks.map(b => {
      const rows = b.seqs.map(s => by[s]).filter(Boolean);
      if (!rows.length) return '';
      return `<section class="blk" style="--c:var(${b.c})"><div class="bh"><span class="dot"></span><h2>${esc(b.name)}</h2>
        <span class="tag">${rows.length} parameter${rows.length === 1 ? '' : 's'}</span></div>${rows.map(rowHtml).join('')}</section>`;
    }).join('');
  }

  function rowHtml(r) {
    const per = P === 'OPEN' && !r.snapshot ? null : P;     // event parameters have no open position
    const c = per ? r.cells[per] || {} : {};
    const n = num(c.n);
    const chip = (p, label, tone, show) => {
      const x = r.cells[p] || {}, cnt = num(x.n);
      const v = show === 'val' ? lakh(x.val) : show === 'loc' ? f(x.loc) : f(x.n);
      const dis = !cnt;
      return `<button class="chip ${dis ? 'na' : tone}" ${dis ? 'disabled' : ''} data-seq="${esc(r.seq)}" data-per="${esc(p)}"
        data-title="${esc(r.parameter + ' · ' + r.sub + ' · ' + PLABEL[p])}"><div class="l">${esc(label)}</div><div class="v num">${v}</div>
        <div class="s">${show === 'n' ? esc(unitOf(r, p)) : show === 'loc' ? 'locations' : 'value'}</div></button>`;
    };
    const chips = [];
    if (r.snapshot) chips.push(chip('OPEN', 'Open now', 'warn', 'n'));
    ['TD', 'L7D', 'MTD', 'YTD'].forEach(p => chips.push(chip(p, PLABEL[p] + ' gaps', p === P ? 'bad' : '', 'n')));
    if (per) { chips.push(chip(per, PLABEL[per] + ' locations', '', 'loc')); chips.push(chip(per, PLABEL[per] + ' value', '', 'val')); }
    const title = r.journey ? `${r.parameter} · ${r.journey}` : r.parameter;
    return `<div class="row ${n ? '' : 'empty'}"><div class="pl"><b>${esc(title)}</b><small>${esc(r.sub)} · ${esc(r.gap)}</small>
        <span class="fr">Data date ${esc(r.data_date || '–')}</span></div>
      <div class="hl"><div class="v num">${per ? f(c.n) : '–'}</div><div class="s">${per ? `${esc(unitOf(r, per))} · ${PLABEL[per]}` : 'no open position (event)'}</div>
        <div class="m">${per ? `${f(c.loc)} locations · ${lakh(c.val)}` : ''}</div></div>
      <div class="chips">${chips.join('')}</div></div>`;
  }

  // ---- drill ---------------------------------------------------------------------------------------------------------
  const DCOL = [['zone', 'Zone', 't'], ['region', 'Region', 't'], ['cluster', 'Cluster', 't'], ['location', 'Location', 't'],
    ['location_name', 'Name', 't'], ['items', 'Gap items', 'n'], ['val', 'Value ₹', 'n'], ['open_items', 'Open now', 'n'],
    ['ytd_gap_days', 'YTD gap days', 'n'], ['max_aging_days', 'Max ageing (days)', 'n'], ['last_gap_date', 'Last gap date', 't']];
  let DROWS = [], DTITLE = '';
  function openDrill(btn) {
    DTITLE = btn.dataset.title; $('dtitle').textContent = DTITLE; $('dsub').textContent = 'Loading…'; $('dbody').innerHTML = '';
    $('dr').classList.add('open'); document.body.style.overflow = 'hidden';
    const q = new URLSearchParams({ seq: btn.dataset.seq, period: btn.dataset.per }); if (Z) q.set('zone', Z);
    api('/api/v1/audit-cockpit/drill?' + q).then(d => {
      DROWS = d.rows || [];
      $('dsub').textContent = `${DROWS.length} location${DROWS.length === 1 ? '' : 's'}${d.truncated ? ' (first rows only)' : ''}`;
      draw();
    }).catch(e => { $('dsub').textContent = ''; $('dbody').innerHTML = `<p class="note" style="padding:16px">${esc(e.message)}</p>`; });
  }
  function draw() {
    $('dbody').innerHTML = `<table><thead><tr>${DCOL.map((c, i) => `<th class="${c[2]}" data-i="${i}">${esc(c[1])}</th>`).join('')}</tr></thead>
      <tbody>${DROWS.map(r => `<tr>${DCOL.map(c => `<td class="${c[2] === 'n' ? 'n num' : ''}">${c[2] === 'n' ? f(r[c[0]]) : esc(r[c[0]])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    $('dbody').querySelectorAll('th').forEach(th => th.onclick = () => {
      const [k, , t] = DCOL[+th.dataset.i]; const dir = th.dataset.dir === 'a' ? -1 : 1;
      DROWS.sort((a, b) => t === 't' ? dir * String(a[k] ?? '').localeCompare(String(b[k] ?? '')) : dir * ((num(a[k]) ?? -1e18) - (num(b[k]) ?? -1e18)));
      draw(); $('dbody').querySelectorAll('th')[+th.dataset.i].dataset.dir = dir === 1 ? 'a' : 'd';
    });
  }
  function closeDrill() { $('dr').classList.remove('open'); document.body.style.overflow = ''; }
  function csv() {
    // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ (or tab/CR) get a leading ' so Excel shows them as text
    const q = v => { let t = String(v ?? ''); if (typeof v === 'string' && /^[=+\-@\t\r]/.test(t) && !/^[+-]?\d+(\.\d+)?$/.test(t)) t = "'" + t; return '"' + t.replace(/"/g, '""') + '"'; };
    const lines = [DCOL.map(c => q(c[1])).join(',')].concat(DROWS.map(r => DCOL.map(c => q(r[c[0]])).join(',')));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv' }));
    a.download = (DTITLE || 'audit-cockpit').replace(/[^\w.-]+/g, '_') + '.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  document.querySelectorAll('#per button').forEach(b => b.onclick = () => {
    P = b.dataset.p; try { localStorage.setItem('audCockpitPeriod', P); } catch (e) { /* storage off */ }
    if (DATA) render();
  });
  $('zone').onchange = () => { Z = $('zone').value; load(); };
  $('main').addEventListener('click', ev => { const b = ev.target.closest('.chip'); if (b && !b.disabled) openDrill(b); });
  $('scrim').onclick = closeDrill; $('dclose').onclick = closeDrill; $('dcsv').onclick = csv;
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') closeDrill(); });
  load();
})();
