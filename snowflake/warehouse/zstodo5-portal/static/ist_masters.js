// Masters tab (view only) shared by /ist and /ist0005: list of masters the plan reads + searchable viewer.
(function () {
  const css = `.mst-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px;margin-bottom:14px}
.mst-card{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:#fbfcfe;cursor:pointer}
.mst-card:hover{border-color:var(--brand2)} .mst-card.on{border-color:var(--brand);background:#e8eef6}
.mst-card .n{font-weight:600} .mst-card .u{font-size:12.5px;color:var(--ink2);margin:4px 0}
.mst-card .m{font-size:12px;color:var(--ink2);overflow-wrap:anywhere} .mst-card .old{color:#8a4b00;font-weight:600}
.mst-bar{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin:6px 0 10px}
.mst-bar div{display:flex;flex-direction:column;gap:4px}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const num = v => typeof v === 'number' ? (Number.isInteger(v) ? v.toLocaleString('en-IN') : (Math.abs(v) < 1 ? v.toFixed(4) : v.toLocaleString('en-IN', {maximumFractionDigits: 2}))) : esc(v);
  const S = {};   // per page: {list, key, view, f}

  function draw(el, page) {
    const s = S[page];
    if (!s.list) { el.innerHTML = s.err ? `<div class="msg">${esc(s.err)}</div>` : '<div class="loading">Loading masters…</div>'; return; }
    const cards = s.list.map(m => `<div class="mst-card${m.key === s.key ? ' on' : ''}" data-k="${m.key}"><div class="n">${esc(m.name)}</div>
      <div class="u">${esc(m.used)}</div><div class="m">${esc(m.tables.join(' + '))}</div>
      <div class="m">${m.rows != null ? num(m.rows) + ' rows · ' : ''}refreshed <span class="${m.age_days > 30 ? 'old' : ''}">${esc(m.refreshed || '—')}</span>${m.age_days > 30 ? ` (${m.age_days} days)` : ''}</div></div>`).join('');
    let v = '<p class="note">Click a master to view it. View only — masters are maintained at their source; nothing can be changed here.</p>';
    if (s.key) {
      const m = s.list.find(x => x.key === s.key) || {};
      const q = new URLSearchParams(Object.fromEntries(Object.entries(s.f).filter(([, x]) => x))).toString();
      v = `<h3 style="margin:4px 0">${esc(m.name)}</h3>
        <div class="mst-bar"><div><label>Store</label><input id="mst_store" value="${esc(s.f.store)}" placeholder="e.g. HD22, HB05"></div>
        <div><label>Major category contains</label><input id="mst_cat" value="${esc(s.f.cat)}" placeholder="e.g. JEANS"></div>
        <div><label>Any text</label><input id="mst_q" value="${esc(s.f.q)}" placeholder="value, name …"></div>
        <button class="btn pri" id="mst_go">Show</button>
        <a class="btn" href="/api/istmasters/${page}/${s.key}/export${q ? '?' + q : ''}">⬇ Excel</a></div>`;
      const d = s.view;
      if (!d) v += '<div class="loading">Loading…</div>';
      else if (d.err) v += `<div class="msg">${esc(d.err)}</div>`;
      else v += `<div class="tw"><table><thead><tr>${d.cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>` +
        d.rows.map(r => '<tr>' + r.map(x => `<td class="${typeof x === 'number' ? 'n' : ''}">${num(x)}</td>`).join('') + '</tr>').join('') +
        `</tbody></table></div><p class="note">${d.rows.length.toLocaleString()} rows${d.more ? ` (first ${d.max} — filter by store / category or download Excel for more)` : ''}.</p>`;
    }
    el.innerHTML = `<div class="mst-list">${cards}</div>${v}`;
  }

  function load(el, page) {
    const s = S[page];
    s.view = null; draw(el, page);
    const id = s.seq = (s.seq || 0) + 1;   // only the latest request may draw (an older, slower one is dropped)
    const q = new URLSearchParams(Object.fromEntries(Object.entries(s.f).filter(([, x]) => x))).toString();
    fetch(`/api/istmasters/${page}/${s.key}${q ? '?' + q : ''}`).then(r => r.json()).then(d => {
      if (id !== s.seq) return;
      s.view = d.ok ? d : {err: d.error}; draw(document.querySelector('#mstBox') || el, page);
    }).catch(e => { if (id !== s.seq) return; s.view = {err: e.message}; draw(document.querySelector('#mstBox') || el, page); });
  }

  window.ISTMasters = {
    render(sel, page) {
      const el = document.querySelector(sel);
      const s = S[page] = S[page] || {list: null, key: null, view: null, f: {store: '', cat: '', q: ''}};
      draw(el, page);
      if (!s.list && !s.loading) {
        s.loading = true;
        fetch(`/api/istmasters/${page}`).then(r => r.json()).then(d => {
          if (!d.ok) throw new Error(d.error); s.list = d.masters; draw(document.querySelector(sel), page);
        }).catch(e => { s.err = 'Could not load masters: ' + e.message; draw(document.querySelector(sel), page); });
      }
      el.onclick = e => {
        e.stopPropagation();   // keep the page's own table click handlers out of this panel
        const c = e.target.closest('.mst-card');
        if (c) { s.key = c.dataset.k; load(el, page); return; }
        if (e.target.id === 'mst_go') {
          s.f = {store: el.querySelector('#mst_store').value.trim(), cat: el.querySelector('#mst_cat').value.trim(), q: el.querySelector('#mst_q').value.trim()};
          load(el, page);
        }
      };
      el.onkeydown = e => { if (e.key === 'Enter' && e.target.closest('.mst-bar')) el.querySelector('#mst_go').click(); };
    }
  };
})();
