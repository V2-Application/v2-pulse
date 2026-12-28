/* 28-Dec-2026 (V64150): LORRY RUNNING KM DC TO HUB and HUB TO STORE (masters scm-lorry-running-km-dc-hub / -hub-store).
   1. VEHICLE PRODUCTIVITY box on the left of the table: vehicles per band 0-25, 25-50, 50-75 (red, the lower the darker), 75 % and
      above (green).
      - Productivity = Act km / BGT km of the vehicle. A band starts at its lower limit: exactly 25 % is in 25-50, 75 % in 75 and above.
      - Days: the newest day, like the day cards; with a DATE filter over several days = the vehicle's total Act km / total BGT km of
        those days; hold days count with their full BGT km, as in the page's Productivity card (view, 28-Dec-2026).
      - Follows the page's search and filters. A vehicle whose only days are GPS-problem days (GPS PENDING, GPS DOUBTFUL, ...) has no
        usable km: shown apart as "Not counted", so the numbers add up to the total.
      - A click shows only that band's vehicles in the page's own table ("dont open new table, based on selected condition change the
        table"): it adds normal page filters (so the cards, paging and Excel follow), marked "lp". The box itself ignores the marked
        filters and keeps every count. New dates / filters / search -> the band is worked out again. Click again, Total, or removing
        one of its filter chips = all vehicles again.
   2. Clear borders on the cards, bands and table cells of these pages.
   3. Full screen icon beside the Columns button: only the table (its rows and page buttons) on the whole screen, browser full screen
      too. Esc or the icon again = back.
   Reads /lorrykpi, /rows and /summary of the master. No data change. */
(function () {
  var CODES = ['scm-lorry-running-km-dc-hub', 'scm-lorry-running-km-hub-store'];
  var B = [['b1', '0 - 25%', 0, 0.25], ['b2', '25 - 50%', 0.25, 0.5], ['b3', '50 - 75%', 0.5, 0.75], ['b4', '75% and above', 0.75, Infinity]];
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var st = { key: null, data: null, err: null, band: null, sync: false }, cache = {};

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function n(v) { v = Number(v); return isNaN(v) ? 0 : v; }
  function dt(s) { return s.slice(8, 10) + '-' + MON[+s.slice(5, 7) - 1] + '-' + s.slice(0, 4); }
  function code() { var m = /^\/masters\/view\/([^\/]+)\/?$/.exec(location.pathname); return m && CODES.indexOf(m[1]) >= 0 ? m[1] : null; }

  /* ---------- the page's search + filters (address ?q= and ?f=) ---------- */
  function ask() {
    var u = new URLSearchParams(location.search), f = [];
    try { f = JSON.parse(u.get('f') || '[]'); } catch (e) { /* not a filter list */ }
    if (!Array.isArray(f)) f = [];
    return { q: (u.get('q') || '').trim(), f: f.filter(function (x) { return !x.lp; }), mine: f.filter(function (x) { return x.lp; }) };
  }
  function setF(list, replace) {
    var u = new URL(location.href);
    if (list.length) u.searchParams.set('f', JSON.stringify(list)); else u.searchParams.delete('f');
    u.searchParams.delete('page');
    history[replace ? 'replaceState' : 'pushState'](history.state, '', u.toString());
    window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }));
  }
  function bandFilters(b) {                                           // the table filters of one band; [] = nothing to show
    var d = st.data, L = [];
    if (!pick(b).length) return L;
    function add(col, op, value) { L.push({ col: col, op: op, value: value, lp: b }); }
    if (d.range) { add('LORRY_NO', 'in', pick(b).map(function (v) { return v.LORRY_NO; }).sort()); return L; }
    if (d.addDay) add('RUN_DATE', 'eq', d.day);
    if (b === 'x') { add('DAY_STATUS', 'starts', 'GPS'); return L; }
    var x = B.filter(function (y) { return y[0] === b; })[0];
    if (x[2] > 0) add('PRODUCTIVITY', 'gte', String(x[2]));
    if (x[3] < Infinity) add('PRODUCTIVITY', 'lt', String(x[3]));
    if (b === 'b1' && pick('x').length) add('DAY_STATUS', 'in', ['RUNNING', 'HOLD', 'NO GPS']);   // GPS-problem rows carry 0 % too
    return L;
  }

  /* ---------- the counts ---------- */
  function get(c, path, o) {
    var s = new URLSearchParams();
    Object.keys(o).forEach(function (k) { if (o[k] !== '') s.set(k, o[k]); });
    return fetch('/api/v1/masters/' + c + '/' + path + '?' + s, { credentials: 'same-origin', headers: { Accept: 'application/json' } }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (j) { return j.data; });
  }
  function bucket(p) { return B.filter(function (b) { return p >= b[2] && p < b[3]; })[0][0]; }
  function kind(s) { return s === 'RUNNING' ? 'R' : s === 'HOLD' || s === 'NO GPS' ? 'H' : 'X'; }   // X = GPS problem, not counted
  async function load(c, a) {
    var k = await get(c, 'lorrykpi', { q: a.q, filters: a.f.length ? JSON.stringify(a.f) : '' });
    if (!k.day) return { txt: 'no rows', V: [] };
    var V = [], range = k.ranged && k.r_from !== k.r_to;
    if (!range) {
      var f = JSON.stringify(a.f.concat([{ col: 'RUN_DATE', op: 'eq', value: k.day }])), page = 1, got;
      do {
        got = await get(c, 'rows', { q: a.q, filters: f, sort: 'LORRY_NO', dir: 'asc', page: page++, size: 500 });
        V = V.concat(got);
      } while (got.length === 500);
      V = V.map(function (v) { return { LORRY_NO: v.LORRY_NO, K: kind(v.DAY_STATUS), P: n(v.PRODUCTIVITY) }; });
    } else {
      var by = {};
      (await get(c, 'summary', { by: 'LORRY_NO,DAY_STATUS', q: a.q, filters: JSON.stringify(a.f) })).forEach(function (x) {
        var v = by[x.LORRY_NO];
        if (!v) { v = by[x.LORRY_NO] = { LORRY_NO: x.LORRY_NO, R: 0, H: 0, X: 0, b: 0, a: 0 }; V.push(v); }
        v[kind(x.DAY_STATUS)] += n(x.__ROWS); v.b += n(x.BGT_KM); v.a += n(x.ACT_KM);
      });
      V.forEach(function (v) { v.K = v.R ? 'R' : v.H ? 'H' : 'X'; v.P = v.b ? Math.round(v.a / v.b * 1e4) / 1e4 : 0; });
    }
    V.forEach(function (v) { v.B = v.K === 'X' ? 'x' : bucket(v.P); });
    return { txt: range ? dt(k.r_from) + ' to ' + dt(k.r_to) : dt(k.day), range: range, day: k.day, addDay: !k.ranged, V: V };
  }
  function pick(b) { return b === 'all' ? st.data.V : st.data.V.filter(function (v) { return v.B === b; }); }

  /* ---------- drawing ---------- */
  function css() {
    if (document.getElementById('px-lp-css')) return;
    var s = el('style'); s.id = 'px-lp-css';
    // float: the table card (overflow hidden) takes the width that is left, whatever its height
    s.textContent = '.px-lp{float:left;width:206px;margin-right:12px;overflow:hidden}.px-lp-h{padding:8px 12px;border-bottom:1px solid var(--border)}' +
      '.px-lp-h strong{display:block;font-size:13px}.px-lp-h span,.px-lp button small{font-size:11.5px;color:var(--muted,#64748b)}' +
      '.px-lp button{display:flex;width:100%;align-items:center;justify-content:space-between;gap:8px;padding:7px 12px;border:0;border-bottom:1px solid var(--border);background:none;text-align:left;font-size:13px;cursor:pointer;color:inherit}' +
      '.px-lp button:last-child{border-bottom:0;background:var(--surface-2)}.px-lp button small{display:block}.px-lp button b{font-size:17px;font-variant-numeric:tabular-nums}' +
      '.px-lp button.b1{background:rgba(220,38,38,.55)}.px-lp button.b2{background:rgba(220,38,38,.32)}.px-lp button.b3{background:rgba(220,38,38,.14)}.px-lp button.b4{background:rgba(22,163,74,.30)}' +
      '.px-lp button.b1 small{color:inherit}.px-lp button:hover:not(:disabled){box-shadow:inset 0 0 0 1px var(--brand)}.px-lp button[aria-pressed="true"]{box-shadow:inset 0 0 0 3px var(--brand)}' +
      '.px-lp button:disabled{cursor:default}.px-lp p{margin:0;padding:10px 12px;font-size:12.5px}' +
      // "add border to the fields in running report": cards, bands and table cells of these pages only
      'html[data-lp]{--lp-b:#8a97a8}html[data-lp] .px-lp,html[data-lp] main div.card.overflow-hidden{border-color:var(--lp-b)}' +
      'html[data-lp] main section.card[aria-label]{border-top-color:var(--lp-b);border-right-color:var(--lp-b);border-bottom-color:var(--lp-b)}' +
      'html[data-lp] .px-lp-h,html[data-lp] .px-lp button:not(:last-child){border-bottom-color:var(--lp-b)}' +
      'html[data-lp] main table.data td{line-height:round(up,1.4em,1px)}' +   // whole-pixel rows: else lines drop out on the frozen column
      'html[data-lp] main table.data th,html[data-lp] main table.data td{border-right:1px solid var(--lp-b);border-bottom:1px solid var(--lp-b)}' +
      // full screen
      'html[data-lpfull]{overflow:hidden}html[data-lpfull] .px-lp-grid{position:fixed!important;inset:38px 0 0 0;z-index:40;margin:0!important;border-radius:0!important;display:flex;flex-direction:column;background:var(--surface)}' +
      'html[data-lpfull] .px-lp-grid>.overflow-auto{flex:1 1 auto;min-height:0!important;max-height:none!important}html[data-lpfull] .px-lp-grid>:not(.overflow-auto){flex:none}' +
      '.px-lp-bar{display:none}html[data-lpfull] .px-lp-bar{display:flex;position:fixed;left:0;right:0;top:0;height:38px;z-index:40;align-items:center;justify-content:space-between;padding:0 8px 0 12px;background:var(--surface);font-size:14px;font-weight:600}' +
      'html[data-lpfull] .prm-btn,html[data-lpfull] #pa-root{display:none!important}' +
      '@media(max-width:900px){.px-lp{float:none;width:auto;margin:0 0 12px}}';
    document.head.appendChild(s);
  }
  function paintBox(box) {
    var h = el('div', 'px-lp-h'); h.appendChild(el('strong', '', 'Vehicle productivity'));
    h.appendChild(el('span', '', st.data ? st.data.txt : 'Act km / BGT km')); box.appendChild(h);
    if (!st.data) { box.appendChild(el('p', 'muted', st.err ? 'Could not load: ' + st.err : 'Loading\u2026')); return; }
    var L = B.map(function (b) { return [b[0], b[1]]; });
    if (pick('x').length) L.push(['x', 'Not counted', 'GPS data problem']);
    L.push(['all', 'Total vehicles']);
    L.forEach(function (x) {
      var R = pick(x[0]), b = el('button'), t = el('span', '', x[1]), hold = R.filter(function (v) { return v.K === 'H'; }).length, on = st.band === x[0];
      var sub = x[2] || (x[0] === 'b1' && hold ? 'incl. ' + hold + ' on hold' : '');
      if (sub) t.appendChild(el('small', '', sub));
      b.type = 'button'; b.className = x[0]; b.disabled = !R.length;
      b.title = !R.length ? 'No vehicles' : on || x[0] === 'all' ? 'Show all vehicles in the table' : 'Show only these vehicles in the table';
      b.setAttribute('aria-pressed', String(on)); b.appendChild(t); b.appendChild(el('b', '', String(R.length)));
      b.addEventListener('click', function () {
        var a = ask();
        if (x[0] === 'all' || st.band === x[0]) { if (a.mine.length) setF(a.f); } else setF(a.f.concat(bandFilters(x[0])));
        soon();
      });
      box.appendChild(b);
    });
  }
  function grid() {                                                   // the card with the page's table
    var g = null;
    document.querySelectorAll('main div.card.overflow-hidden > .overflow-auto').forEach(function (t) { g = t.parentNode; });
    return g;
  }
  function drop() { document.querySelectorAll('.px-lp').forEach(function (e) { e.remove(); }); }
  function paint() {
    var g = grid(); if (!g) return;
    drop();
    var box = el('aside', 'card px-lp'); box.setAttribute('aria-label', 'Vehicle productivity'); paintBox(box);
    g.parentNode.insertBefore(box, g);
  }

  /* ---------- full screen ---------- */
  var ROOT = document.documentElement;
  function icon(d) { return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + d + '"/></svg>'; }
  function iconButton(cls, name, d, on) {
    var b = el('button', 'btn btn-sm ' + cls); b.type = 'button'; b.title = name; b.setAttribute('aria-label', name); b.innerHTML = icon(d);
    b.addEventListener('click', function () { full(on); });
    return b;
  }
  function full(on) {
    if (on && !grid()) return;
    ROOT.toggleAttribute('data-lpfull', on);
    if (on && !document.fullscreenElement && ROOT.requestFullscreen) ROOT.requestFullscreen().catch(function () { /* the table still fills the page */ });
    if (!on && document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(function () {});
    setTimeout(function () { window.dispatchEvent(new Event('resize')); }, 200);
  }
  function fullButton(g) {
    g.classList.add('px-lp-grid');
    var bar = document.querySelector('.px-lp-bar'), h = document.querySelector('main h1'), t = h ? h.textContent.trim() : '';
    if (!bar) {
      bar = el('div', 'px-lp-bar'); bar.appendChild(el('span'));
      bar.appendChild(iconButton('px-lp-exit', 'Back to the report (Esc)', 'M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5', false)); document.body.appendChild(bar);
    }
    if (bar.firstChild.textContent !== t) bar.firstChild.textContent = t;
    if (document.querySelector('.px-lp-full')) return;
    var c = null; document.querySelectorAll('main .toolbar button').forEach(function (b) { if (!c && /^\s*Columns\s*\d*\s*$/.test(b.textContent)) c = b; });
    if (!c) return;
    var host = c.parentNode, ref = c;
    if (getComputedStyle(host).display.indexOf('flex') < 0) { ref = host; host = host.parentNode; }   // the button's popover wrapper
    host.insertBefore(iconButton('px-lp-full', 'Table in full screen', 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5', true), ref.nextSibling);
  }
  document.addEventListener('fullscreenchange', function () { if (!document.fullscreenElement && ROOT.hasAttribute('data-lpfull')) full(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && ROOT.hasAttribute('data-lpfull') && !document.fullscreenElement) full(false); });

  /* ---------- keep in step with the page ---------- */
  function sync(a) {                                                  // the band's filters in the address against what they should be
    if (!a.mine.length) { st.sync = false; return; }
    var want = bandFilters(a.mine[0].lp);
    if (JSON.stringify(want) === JSON.stringify(a.mine)) { st.sync = false; return; }
    var redo = st.sync; st.sync = false;                              // redo: new dates / filters; else the user removed one of its chips
    setF(redo ? a.f.concat(want) : a.f, true);
  }
  function check() {
    var c = code(), g = c && grid();
    ROOT.toggleAttribute('data-lp', !!c);
    if (!c) {
      drop(); st.key = null; document.querySelectorAll('.px-lp-full,.px-lp-bar').forEach(function (e) { e.remove(); });
      if (ROOT.hasAttribute('data-lpfull')) full(false);
      return;
    }
    css();
    if (!g) { drop(); if (ROOT.hasAttribute('data-lpfull')) full(false); return; }
    fullButton(g);
    var a = ask(), key = c + JSON.stringify([a.q, a.f]), band = a.mine.length ? a.mine[0].lp : null;
    if (key !== st.key) {
      st.key = key; st.data = null; st.err = null; st.band = band; st.sync = true; paint();
      var hit = cache[key];
      if (!hit || Date.now() - hit.at > 3e5) hit = cache[key] = { at: Date.now(), p: load(c, a) };
      hit.p.then(function (d) { if (st.key === key) { st.data = d; sync(ask()); st.band = ask().mine.length ? ask().mine[0].lp : null; paint(); } },
                 function (e) { delete cache[key]; if (st.key === key) { st.err = String(e && e.message || e); paint(); } });
      return;
    }
    if (st.data) { sync(a); a = ask(); band = a.mine.length ? a.mine[0].lp : null; }
    var box = document.querySelector('.px-lp');
    if (band !== st.band || !box || box.nextElementSibling !== g) { st.band = band; paint(); }   // another band, or the page redrew around it
  }
  var pend = 0;
  function soon() { if (pend) return; pend = 1; setTimeout(function () { pend = 0; try { check(); } catch (e) { /* never break the page */ } }, 200); }
  new MutationObserver(soon).observe(ROOT, { childList: true, subtree: true });
  window.addEventListener('popstate', soon);
})();
