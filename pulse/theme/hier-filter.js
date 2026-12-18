/* Territory / Zone / Cluster / Store filter - ONE component for the Retail Ops Dashboard and every Retail Operations report
   (17-Dec-2026). Lists from /api/v1/hier-filter (the active stores of the caller, the dashboard's own store master).
   - Cascade: each list holds only what fits the picks above it; a new pick clears the lists under it.
   - Auto-fill: a store or cluster picked first fills in its cluster / zone / territory.
   - The pick ("scope") is the deepest level: "" | "T:T1" | "Z:T1-Z1" | "C:T1-Z1-C01" | "P:<store code>". It is kept in the
     address (?h=) and for the browser tab (sessionStorage), so the next Retail Ops report opens on the same pick.
   Use:  HierFilter.mount(box, { onChange: function (scope) {...} })                 -> builds the four lists in box
         HierFilter.mount(null, { ids: {T:"fT",Z:"fZ",C:"fC",P:"fP"}, onChange })    -> drives lists already on the page
   Helpers: HierFilter.scope(), .set(scope), .stores() (code -> {code,name,state,zone,cluster,territory}), .label(scope),
            .hidden(scope) (place levels a pick makes pointless: territory -> TERRITORY; zone -> + ZONE; cluster / store -> + CLUSTER,
            STATE, REGION, SLAB), .rowIn(scope, {territory, zone, cluster, store}) (true / false / null = cannot be placed). */
(function () {
  if (window.HierFilter) return;
  var KEY = "pulse-ro-hier", ORDER = ["T", "Z", "C", "P"];
  var HIDE = { T: ["TERRITORY"], Z: ["TERRITORY", "ZONE"], C: ["TERRITORY", "ZONE", "CLUSTER", "STATE", "REGION", "SLAB"],
               P: ["TERRITORY", "ZONE", "CLUSTER", "STATE", "REGION", "SLAB"] };
  var D = null, P = null, HF = { T: "", Z: "", C: "", P: "" }, subs = [], els = {};
  function up(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim().toUpperCase(); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function nat(a, b) { return a.localeCompare(b, "en", { numeric: true }); }
  function load() {
    if (!P) P = fetch("/api/v1/hier-filter", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error("Store list could not be read (" + r.status + ")."); return r.json(); })
      .then(function (d) { D = { st: {}, zh: d.zone_heads || {}, ch: d.cluster_heads || {} }; (d.stores || []).forEach(function (a) { D.st[a.code] = a; }); return D; })
      .catch(function (e) { P = null; throw e; });
    return P;
  }
  function scopeOf(h) { return h.P ? "P:" + h.P : h.C ? "C:" + h.C : h.Z ? "Z:" + h.Z : h.T ? "T:" + h.T : ""; }
  function valid(s) { return /^[TZCP]:[A-Za-z0-9 _.\/-]{1,40}$/.test(s || ""); }
  function fill(h, s) {   // a scope -> the four picks, upper levels filled from the store master
    h.T = h.Z = h.C = h.P = "";
    if (!s || !valid(s)) return h;
    var k = s[0], v = up(s.slice(2)), st = D ? D.st : {};
    h[k] = v;
    if (k === "P") { var a = st[v] || {}; h.C = a.cluster || ""; }
    if ((h.C || h.P) && !h.Z) {
      var b = h.P ? st[h.P] || {} : null;
      if (!b) for (var c in st) if (st[c].cluster === h.C) { b = st[c]; break; }
      h.Z = (b || {}).zone || "";
    }
    if (h.Z && !h.T) h.T = /^T\d+-/.test(h.Z) ? h.Z.split("-")[0] : "";
    return h;
  }
  function initial() {
    var q = new URLSearchParams(location.search).get("h");
    if (q !== null) return valid(q) ? q : "";
    try { var v = sessionStorage.getItem(KEY) || ""; return valid(v) ? v : ""; } catch (e) { return ""; }
  }
  function keep(s) {   // the address and the tab remember the pick
    try { sessionStorage.setItem(KEY, s); } catch (e) { /* no storage */ }
    try {
      var u = new URL(location.href);
      if (s) u.searchParams.set("h", s); else u.searchParams.delete("h");
      history.replaceState(history.state, "", u.pathname + u.search + u.hash);
    } catch (e) { /* old browser */ }
  }
  function lists() {
    if (!D) return;
    var all = Object.keys(D.st).map(function (k) { return D.st[k]; });
    function uniq(xs) { var o = {}; xs.forEach(function (x) { if (x) o[x] = 1; }); return Object.keys(o).sort(nat); }
    var inT = all.filter(function (a) { return !HF.T || a.territory === HF.T; }), inZ = inT.filter(function (a) { return !HF.Z || a.zone === HF.Z; }),
        inC = inZ.filter(function (a) { return !HF.C || a.cluster === HF.C; });
    function put(k, label, vals, name) {
      var el = els[k]; if (!el) return;
      if (HF[k] && vals.indexOf(HF[k]) < 0) vals = [HF[k]].concat(vals);   // a pick the caller cannot see stays shown
      el.innerHTML = '<option value="">' + label + "</option>" + vals.map(function (x) {
        return '<option value="' + esc(x) + '"' + (x === HF[k] ? " selected" : "") + ">" + esc(name(x)) + "</option>"; }).join("");
    }
    put("T", "ALL TERRITORIES", uniq(all.map(function (a) { return a.territory; })), function (x) { return "TERRITORY " + x; });
    put("Z", "ALL ZONES", uniq(inT.map(function (a) { return a.zone; })), function (x) { return x + (D.zh[x] ? " · " + D.zh[x] : ""); });
    put("C", "ALL CLUSTERS", uniq(inZ.map(function (a) { return a.cluster; })), function (x) { return x + (D.ch[x] ? " · " + D.ch[x] : ""); });
    put("P", "ALL STORES", uniq(inC.map(function (a) { return a.code; })), sname);
  }
  function sname(c) { var a = D && D.st[c]; return a && a.name && a.name !== c ? a.name + " (" + c + ")" : c; }
  function emit() { var s = scopeOf(HF); keep(s); lists(); subs.forEach(function (f) { try { f(s); } catch (e) { if (window.console) console.error(e); } }); }
  function pick(k, v) {
    HF[k] = up(v);
    ORDER.slice(ORDER.indexOf(k) + 1).forEach(function (j) { HF[j] = ""; });   // a new pick clears the levels under it
    fill(HF, scopeOf(HF));   // a store / cluster picked first: its cluster / zone / territory follow
    emit();
  }
  var CSS = ".hfbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 10px}.hfbar label{display:inline-flex;gap:5px;align-items:center;" +
            "font-size:12px;font-weight:600;color:var(--muted,#64748b)}.hfbar select{max-width:200px;font:inherit;font-size:12px;font-weight:500;padding:5px 7px;" +
            "border:1px solid var(--line,#cbd5e1);border-radius:8px;background:var(--card,#fff);color:var(--ink,#0f172a)}.hfbar .hfnote{font-size:11.5px;color:var(--muted,#64748b)}";
  function mount(box, o) {
    o = o || {};
    if (o.onChange) subs.push(o.onChange);
    if (box) {
      if (!document.getElementById("hf-css")) { var st = document.createElement("style"); st.id = "hf-css"; st.textContent = CSS; document.head.appendChild(st); }
      box.classList.add("hfbar");
      box.setAttribute("role", "group"); box.setAttribute("aria-label", "Territory, zone, cluster and store filter");
      box.innerHTML = [["T", "Territory"], ["Z", "Zone"], ["C", "Cluster"], ["P", "Store"]].map(function (x) {
        return '<label>' + x[1] + ' <select data-hf="' + x[0] + '" class="' + (o.selectClass || "") + '" aria-label="' + x[1] + ' filter"><option value="">ALL</option></select></label>';
      }).join("") + '<span class="hfnote" data-hfnote></span>';
      ORDER.forEach(function (k) { els[k] = box.querySelector('[data-hf="' + k + '"]'); });
    } else if (o.ids) {
      ORDER.forEach(function (k) { els[k] = document.getElementById(o.ids[k]); });
    }
    ORDER.forEach(function (k) { if (els[k]) els[k].addEventListener("change", function () { pick(k, els[k].value); }); });
    var s0 = initial();
    return load().then(function () { fill(HF, s0); keep(scopeOf(HF)); lists(); return scopeOf(HF); })
      .catch(function (e) { var n = box && box.querySelector("[data-hfnote]"); if (n) n.textContent = e.message; fill(HF, s0); return scopeOf(HF); });
  }
  function rowIn(s, r) {   // true / false, or null when the row has nothing at the pick's level
    if (!s) return true;
    var k = s[0], v = up(s.slice(2)), st = D ? D.st : {};
    var code = up(r.store), cl = up(r.cluster), z = up(r.zone), t = up(r.territory);
    if (code) { if (k === "P") return code === v; var a = st[code]; if (a) return (k === "T" ? a.territory : k === "Z" ? a.zone : a.cluster) === v; }
    if (k === "P") return null;
    if (cl) return k === "C" ? cl === v : cl.indexOf(v + "-") === 0;
    if (k === "C") return null;
    if (z) return k === "Z" ? z === v : z.indexOf(v + "-") === 0;
    if (k === "Z") return null;
    return t ? t === v : null;
  }
  window.HierFilter = {
    mount: mount, load: load, rowIn: rowIn,
    scope: function () { return scopeOf(HF); },
    set: function (s) { fill(HF, valid(s) ? s : ""); emit(); },
    on: function (f) { subs.push(f); },
    stores: function () { return D ? D.st : {}; },
    picks: function () { return { T: HF.T, Z: HF.Z, C: HF.C, P: HF.P }; },
    hidden: function (s) { s = s === undefined ? scopeOf(HF) : s; return s ? HIDE[s[0]] || [] : []; },
    level: function (s) { s = s === undefined ? scopeOf(HF) : s; return s ? { T: "territory", Z: "zone", C: "cluster", P: "store" }[s[0]] : ""; },
    label: function (s) {
      s = s === undefined ? scopeOf(HF) : s; if (!s) return "ALL STORES";
      var v = up(s.slice(2));
      return s[0] === "T" ? "TERRITORY " + v : s[0] === "Z" ? v + (D && D.zh[v] ? " · " + D.zh[v] : "") : s[0] === "C" ? v + (D && D.ch[v] ? " · " + D.ch[v] : "") : sname(v);
    },
    note: function (t) { var n = document.querySelector(".hfbar [data-hfnote]"); if (n) n.textContent = t || ""; }
  };
})();
