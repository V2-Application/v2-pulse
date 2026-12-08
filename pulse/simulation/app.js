// Simulation (/simulation). Reads /api/v1/simulation (catalog, Store Revival + Stock rebalancing) through the normal
// V2Pulse session, so the caller's permission and store scope apply. DOM is built with textContent only.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };

  // ------------------------------------------------------------------ plumbing
  function csrf() {
    var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }
  function api(method, url, body) {
    var opts = { method: method, credentials: "same-origin", headers: { Accept: "application/json" } };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.headers["X-CSRF-Token"] = csrf();
      opts.body = JSON.stringify(body);
    }
    // 08-Dec-2026 security: every non-GET call carries the CSRF token, with or without a body
    if (method !== "GET") opts.headers["X-CSRF-Token"] = csrf();
    return fetch(url, opts).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (d) { return { ok: r.ok, status: r.status, data: d }; });
    });
  }
  function el(tag, attrs, text) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function inr(v) {
    if (v === null || v === undefined || isNaN(v)) return "–";
    var a = Math.abs(v), s = v < 0 ? "−" : "";
    if (a >= 1e7) return s + "₹" + (a / 1e7).toFixed(2) + " Cr";
    if (a >= 1e5) return s + "₹" + (a / 1e5).toFixed(1) + " L";
    return s + "₹" + Math.round(a).toLocaleString("en-IN");
  }
  function units(v) { return v === null || v === undefined ? "–" : Math.round(Math.abs(v)).toLocaleString("en-IN"); }
  function pct(v) { return v === null || v === undefined ? "–" : Math.round(v * 100) + "%"; }
  function signed(v, f) { return (v > 0 ? "+" : v < 0 ? "−" : "") + f(Math.abs(v)); }
  function stateRow(tbody, cols, text) {
    clear(tbody);
    var tr = el("tr"), td = el("td", { "class": "state", colspan: String(cols) }, text);
    tr.appendChild(td); tbody.appendChild(tr);
  }
  function fillSelect(sel, items, current, allLabel) {
    clear(sel);
    if (allLabel) sel.appendChild(el("option", { value: "" }, allLabel));
    items.forEach(function (it) {
      var o = el("option", { value: it.value }, it.label);
      if (it.value === current) o.selected = true;
      sel.appendChild(o);
    });
  }
  function setPressed(attr, value) {
    Array.prototype.forEach.call(document.querySelectorAll("[" + attr + "]"), function (b) {
      b.setAttribute("aria-pressed", b.getAttribute(attr) === value ? "true" : "false");
    });
  }

  // ------------------------------------------------------------------ simulator switching
  var current = "store-revival", rebInited = false;
  function switchSim(key) {
    current = key;
    Array.prototype.forEach.call(document.querySelectorAll("#sims .chip"), function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-key") === key ? "true" : "false");
    });
    // Use display, not the hidden attribute: the page's `.sim { display:grid }` overrides `[hidden]`.
    $("revival").style.display = key === "store-revival" ? "" : "none";
    $("rebal").style.display = key === "rebalancing" ? "" : "none";
    if (key === "rebalancing" && !rebInited) { rebInited = true; rebStart(); }
  }

  // ================================================================== Store Revival
  var opts = null, last = null, timer = null, seq = 0;
  var st = { scope: "store", store: "", zone: "", div: "", cat: "", target: 0.85, mode: "raise", basis: "peer", cap: true };
  try {
    var saved = localStorage.getItem("pulse.sim.store");
    if (saved) st.store = saved;
  } catch (e) { /* storage blocked */ }

  var HINTS = {
    raise: "Tops up categories below the target. Categories already above it are left alone.",
    set: "Also takes stock out of categories above the target, which shows lost sales.",
    peer: "Sell-through of well-stocked stores in the same category. Conservative.",
    own: "This store's own 30-day sell-through, capped at 100%. Optimistic for fast sellers."
  };

  function fillCategories() {
    var list = opts.categories.filter(function (c) { return !st.div || c.div === st.div; })
      .map(function (c) { return c.maj_cat; });
    list = list.filter(function (v, i) { return list.indexOf(v) === i; }).sort();
    if (st.cat && list.indexOf(st.cat) < 0) st.cat = "";
    fillSelect($("cat"), list.map(function (m) { return { value: m, label: m }; }), st.cat, "All categories (" + list.length + ")");
  }
  function storeHint() {
    var s = opts.stores.filter(function (x) { return x.code === st.store; })[0];
    $("storeHint").textContent = s ? (s.zone || "") + " · RDC " + (s.rdc || "–") + " · " + inr(s.sale_v_l30d) + " sales last 30 days" : "";
  }
  function initPickers(d) {
    opts = d;
    if (!opts.stores.some(function (s) { return s.code === st.store; })) {
      var top = opts.stores.slice().sort(function (a, b) { return (b.sale_v_l30d || 0) - (a.sale_v_l30d || 0); })[0];
      st.store = top ? top.code : "";
    }
    st.zone = opts.zones[0] || "";
    fillSelect($("store"), opts.stores.map(function (s) { return { value: s.code, label: s.code + " · " + (s.name || "") }; }), st.store);
    fillSelect($("zone"), opts.zones.map(function (z) { return { value: z, label: z }; }), st.zone);
    var divs = opts.categories.map(function (c) { return c.div; }).filter(function (v, i, a) { return v && a.indexOf(v) === i; }).sort();
    fillSelect($("div"), divs.map(function (v) { return { value: v, label: v }; }), st.div, "All divisions");
    fillCategories();
    storeHint();
    $("modeHint").textContent = HINTS[st.mode];
    $("basisHint").textContent = HINTS[st.basis];
  }
  function schedule(delay) { clearTimeout(timer); timer = setTimeout(run, delay === undefined ? 350 : delay); }
  function run() {
    if (!opts) return;
    var body = { scope: st.scope, code: st.scope === "store" ? st.store : st.scope === "zone" ? st.zone : null,
                 div: st.div || null, maj_cat: st.cat || null, target: st.target, mode: st.mode, basis: st.basis, cap: st.cap };
    if (st.scope !== "all" && !body.code) return;
    var my = ++seq;
    $("results").classList.add("busy");
    api("POST", "/api/v1/simulation/store-revival/run", body).then(function (res) {
      if (my !== seq) return;
      $("results").classList.remove("busy");
      if (!res.ok || !res.data || !res.data.data) {
        showError(res.data && (res.data.detail || res.data.title) || "The simulation could not run. Try again in a moment.");
        return;
      }
      last = res.data.data;
      render(last);
    }).catch(function () {
      if (my !== seq) return;
      $("results").classList.remove("busy");
      showError("Could not reach V2Pulse. Check the connection and try again.");
    });
  }
  function showError(msg) {
    clear($("notes"));
    $("notes").appendChild(el("div", { "class": "warnline", role: "alert" }, msg));
    $("csv").disabled = true;
  }
  function render(d) {
    var t = d.totals, neg = t.extra_sales < 0;
    $("kHero").classList.toggle("neg", neg);
    $("kSale").textContent = signed(t.extra_sales, inr);
    $("kSalePct").textContent = t.sales_base ? signed(100 * t.extra_sales / t.sales_base, function (v) { return v.toFixed(1); }) +
      "% of " + inr(t.sales_base) + " sales" : " ";
    $("kUnits").textContent = signed(t.units, units);
    $("kCats").textContent = t.changed.toLocaleString("en-IN") + " of " + t.rows_used.toLocaleString("en-IN") + " store-categories change";
    $("kValue").textContent = inr(t.stock_value);
    $("kFr").textContent = pct(t.fill_before) + " → " + pct(t.fill_after);
    $("kFrS").textContent = t.stores > 1 ? t.stores + " stores" : "of MBQ";

    clear($("notes"));
    var note = [];
    if (d.as_of) note.push("Snapshot " + d.as_of + ".");
    if (t.skipped) note.push(t.skipped.toLocaleString("en-IN") + " store-categories skipped: too few well-stocked stores to estimate demand, or no sales price.");
    if (d.truncated) note.push("The table shows the top " + d.rows.length + " changes; the totals include all of them.");
    if (note.length) $("notes").appendChild(el("p", { "class": "hint" }, note.join(" ")));

    var box = $("divBars"); clear(box);
    if (!d.by_div.length) box.appendChild(el("div", { "class": "state" }, "Nothing to change for this selection."));
    var max = Math.max.apply(null, d.by_div.map(function (x) { return Math.abs(x.extra_sales); }).concat([1]));
    d.by_div.slice(0, 12).forEach(function (x) {
      var row = el("div", { "class": "bar" });
      row.appendChild(el("span", { "class": "mono" }, x.div || "–"));
      var tr = el("span", { "class": "track" }), f = el("span", { "class": "fill" + (x.extra_sales < 0 ? " neg" : "") });
      f.style.width = (100 * Math.abs(x.extra_sales) / max).toFixed(1) + "%";
      tr.appendChild(f); row.appendChild(tr);
      row.appendChild(el("span", { "class": "val" }, signed(x.extra_sales, inr)));
      box.appendChild(row);
    });

    var many = st.scope !== "store";
    var head = $("thead"); clear(head);
    (many ? ["Store"] : []).concat(["Category", "Fill rate", "MBQ", "Stock", "Units", "Sell-through", "Extra sales"]).forEach(function (h, i, arr) {
      head.appendChild(el("th", { "class": i >= arr.length - 5 ? "r" : "" }, h));
    });
    var tb = $("tbody");
    if (!d.rows.length) { stateRow(tb, many ? 8 : 7, "Nothing to change for this selection."); }
    else {
      clear(tb);
      d.rows.forEach(function (r) {
        var tr = el("tr");
        if (many) {
          var c = el("td"); c.appendChild(el("span", { "class": "mono" }, r.store)); c.appendChild(el("br"));
          c.appendChild(el("span", { "class": "hint" }, r.store_name || "")); tr.appendChild(c);
        }
        var cat = el("td"); cat.appendChild(el("span", { "class": "mono" }, r.maj_cat)); cat.appendChild(el("br"));
        cat.appendChild(el("span", { "class": "hint" }, r.div || "")); tr.appendChild(cat);
        var fr = el("td"), bar = el("span", { "class": "frbar" }), i0 = el("i"), b1 = el("b");
        var w0 = Math.min(r.fr_before || 0, 1.2) / 1.2 * 100, w1 = Math.min(r.fr_after || 0, 1.2) / 1.2 * 100;
        i0.style.width = w0.toFixed(1) + "%"; b1.style.left = Math.min(w0, w1).toFixed(1) + "%"; b1.style.width = Math.abs(w1 - w0).toFixed(1) + "%";
        bar.appendChild(i0); bar.appendChild(b1); fr.appendChild(bar);
        fr.appendChild(el("span", { "class": "mono" }, pct(r.fr_before) + "→" + pct(r.fr_after))); tr.appendChild(fr);
        tr.appendChild(el("td", { "class": "r" }, units(r.mbq)));
        tr.appendChild(el("td", { "class": "r" }, units(r.stock)));
        tr.appendChild(el("td", { "class": "r" }, signed(r.units, units)));
        tr.appendChild(el("td", { "class": "r" }, pct(r.rate)));
        tr.appendChild(el("td", { "class": "r " + (r.extra_sales >= 0 ? "up" : "down") }, signed(r.extra_sales, inr)));
        tb.appendChild(tr);
      });
    }
    $("csv").disabled = !d.rows.length;
  }
  function downloadCsv() {
    if (!last || !last.rows.length) return;
    var cols = ["store", "store_name", "zone", "div", "maj_cat", "mbq", "stock", "units", "rate", "extra_sales", "fr_before", "fr_after"];
    // 08-Dec-2026 security: CSV formula injection - a text cell starting with = + - @ tab CR gets a leading '
    var esc = function (v) { var s = v === null || v === undefined ? "" : String(v); if (/^[=+\-@\t\r]/.test(s) && !/^[-+]?\d[\d,]*(\.\d+)?(e[-+]?\d+)?%?$/i.test(s)) s = "'" + s; return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    var lines = [cols.join(",")].concat(last.rows.map(function (r) { return cols.map(function (c) { return esc(r[c]); }).join(","); }));
    var blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
    var a = el("a", { href: URL.createObjectURL(blob), download: "store-revival-" + (last.as_of || "latest") + ".csv" });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function wire() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-scope]"), function (b) {
      b.addEventListener("click", function () {
        st.scope = b.getAttribute("data-scope"); setPressed("data-scope", st.scope);
        $("storeField").hidden = st.scope !== "store"; $("zoneField").hidden = st.scope !== "zone"; schedule(0);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-mode]"), function (b) {
      b.addEventListener("click", function () {
        st.mode = b.getAttribute("data-mode"); setPressed("data-mode", st.mode); $("modeHint").textContent = HINTS[st.mode]; schedule(0);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-basis]"), function (b) {
      b.addEventListener("click", function () {
        st.basis = b.getAttribute("data-basis"); setPressed("data-basis", st.basis); $("basisHint").textContent = HINTS[st.basis]; schedule(0);
      });
    });
    $("store").addEventListener("change", function (e) {
      st.store = e.target.value; storeHint();
      try { localStorage.setItem("pulse.sim.store", st.store); } catch (err) { /* storage blocked */ }
      schedule(0);
    });
    $("zone").addEventListener("change", function (e) { st.zone = e.target.value; schedule(0); });
    $("div").addEventListener("change", function (e) { st.div = e.target.value; fillCategories(); schedule(0); });
    $("cat").addEventListener("change", function (e) { st.cat = e.target.value; schedule(0); });
    $("target").addEventListener("input", function (e) {
      st.target = Number(e.target.value) / 100; $("targetOut").textContent = e.target.value; schedule();
    });
    $("cap").addEventListener("change", function (e) { st.cap = e.target.checked; schedule(0); });
    $("csv").addEventListener("click", downloadCsv);
    $("controls").addEventListener("submit", function (e) { e.preventDefault(); });
  }

  // ================================================================== Stock rebalancing
  var ropts = null, rlast = null, rtimer = null, rseq = 0;
  var rst = { scope: "all", code: "", zone: "", cluster: "", div: "", cat: "", level: "cat", donor: "", mode: "report",
              keep: 1, horizon: "none", max_km: 150, prio: "near", min_q: 10, skip_bad: true };
  function rebApplyMode() {
    var whatif = rst.mode === "whatif";
    ["rHorField", "rKeepField", "rPrioField"].forEach(function (id) { var e = $(id); if (e) e.style.display = whatif ? "" : "none"; });
    if (!whatif) {  // report mode always uses the official settings
      rst.horizon = "none"; setPressed("data-rhor", "none");
      rst.keep = 1; setPressed("data-rkeep", "1");
      rst.prio = "near"; setPressed("data-rprio", "near");
    }
  }

  function rebFillCats() {
    var list = ropts.categories.filter(function (c) { return !rst.div || c.div === rst.div; }).map(function (c) { return c.maj_cat; });
    list = list.filter(function (v, i) { return list.indexOf(v) === i; }).sort();
    if (rst.cat && list.indexOf(rst.cat) < 0) rst.cat = "";
    fillSelect($("rCat"), list.map(function (m) { return { value: m, label: m }; }), rst.cat, "All categories (" + list.length + ")");
  }
  function rebInitPickers(d) {
    ropts = d;
    rst.zone = d.zones[0] || "";
    rst.cluster = d.clusters[0] || "";
    // Default to the category with the most store-cats, so results show immediately instead of an empty prompt.
    if (!rst.cat && d.categories.length) {
      var top = d.categories.slice().sort(function (a, b) { return (b.n || 0) - (a.n || 0); })[0];
      if (top) { rst.div = top.div || ""; rst.cat = top.maj_cat; }
    }
    fillSelect($("rZone"), d.zones.map(function (z) { return { value: z, label: z }; }), rst.zone);
    fillSelect($("rCluster"), d.clusters.map(function (z) { return { value: z, label: z }; }), rst.cluster);
    var divs = d.categories.map(function (c) { return c.div; }).filter(function (v, i, a) { return v && a.indexOf(v) === i; }).sort();
    fillSelect($("rDiv"), divs.map(function (v) { return { value: v, label: v }; }), rst.div, "All divisions");
    rebFillCats();
    var stores = (d.stores || []).map(function (s) { return { value: s.st_cd, label: s.st_cd + " · " + (s.st_nm || "") }; });
    fillSelect($("rDonor"), stores, rst.donor, "All donors");
    $("rCatHint").textContent = d.as_of ? "Snapshot " + d.as_of + ". Showing one category; change it, pick a division, or a zone/cluster." : "";
  }
  function rebSchedule(delay) { clearTimeout(rtimer); rtimer = setTimeout(rebRun, delay === undefined ? 350 : delay); }
  function rebError(msg) {
    clear($("rebNotes"));
    $("rebNotes").appendChild(el("div", { "class": "warnline", role: "alert" }, msg));
    $("rCsv").disabled = true;
  }
  function rebRun() {
    if (!ropts) return;
    if (rst.scope === "all" && !rst.div && !rst.cat) {
      clear($("rebFulfil")); $("rebFulfil").appendChild(el("div", { "class": "state" }, "Pick a division or category, or switch scope to a zone / cluster."));
      clear($("rebBars")); $("rebBars").appendChild(el("div", { "class": "state" }, "Pick a division or category, or a zone / cluster."));
      ["rkUnits", "rkTr", "rkCov", "rkExNd"].forEach(function (id) { $(id).textContent = "–"; });
      $("rCsv").disabled = true;
      return;
    }
    var body = { scope: rst.scope, code: rst.scope === "zone" ? rst.zone : rst.scope === "cluster" ? rst.cluster : null,
                 div: rst.div || null, maj_cat: rst.cat || null, donor: rst.donor || null, mode: rst.mode,
                 keep: rst.keep, horizon: rst.horizon, max_km: rst.max_km, prio: rst.prio, min_q: rst.min_q, skip_bad: rst.skip_bad };
    var ep = rst.level === "style" ? "/api/v1/simulation/rebalancing/variants" : "/api/v1/simulation/rebalancing/run";
    var my = ++rseq;
    $("rebResults").classList.add("busy");
    api("POST", ep, body).then(function (res) {
      if (my !== rseq) return;
      $("rebResults").classList.remove("busy");
      if (!res.ok || !res.data || !res.data.data) {
        rebError(res.data && (res.data.detail || res.data.title) || "The simulation could not run. Try again in a moment.");
        return;
      }
      rlast = res.data.data;
      rebRender(rlast);
    }).catch(function () {
      if (my !== rseq) return;
      $("rebResults").classList.remove("busy");
      rebError("Could not reach V2Pulse. Check the connection and try again.");
    });
  }
  function rebRender(d) {
    var style = rst.level === "style";
    var t = d.totals || {};
    if (style) {
      var ct = d.cat_totals || {};
      $("rkUnits").textContent = units(t.style_moved);
      $("rkUnitsS").textContent = (t.styles || 0).toLocaleString("en-IN") + " styles · " + units(t.unallocated) + " unmatched";
      $("rkTr").textContent = Number(t.style_lines || 0).toLocaleString("en-IN");
      $("rkTrS").textContent = "style transfer lines";
      $("rkCov").textContent = pct(ct.covered);
      $("rkCovS").textContent = units(ct.need) + " units short (category)";
      $("rkExNd").textContent = units(ct.excess) + " / " + units(ct.need);
    } else {
      $("rkUnits").textContent = units(t.moved);
      $("rkUnitsS").textContent = (t.store_cats || 0).toLocaleString("en-IN") + " store-categories in scope";
      $("rkTr").textContent = Number(t.transfers || 0).toLocaleString("en-IN");
      $("rkTrS").textContent = (t.donors || 0).toLocaleString("en-IN") + " donors → " + (t.receivers || 0).toLocaleString("en-IN") + " receivers";
      $("rkCov").textContent = pct(t.covered);
      $("rkCovS").textContent = units(t.need) + " units short";
      $("rkExNd").textContent = units(t.excess) + " / " + units(t.need);
    }

    clear($("rebNotes"));
    var note = [];
    note.push(rst.mode === "whatif" ? "Live what-if — not the official report." : "Matches the official Inter Store Transfer report.");
    if (d.as_of) note.push("Snapshot " + d.as_of + ".");
    if (rst.donor) note.push("Donor " + rst.donor + " only.");
    if (style && t.unallocated) note.push(units(t.unallocated) + " units had no shared style to move (left unmatched).");
    if (d.truncated) note.push("Showing the top " + d.rows.length + " lines; totals include all.");
    if (note.length) $("rebNotes").appendChild(el("p", { "class": "hint" }, note.join(" ")));

    var box = $("rebBars"); clear(box);
    var cats = (d.by_cat || []).filter(function (c) { return c.moved > 0; });
    if (!cats.length) box.appendChild(el("div", { "class": "state" }, "No transfers for this selection."));
    var max = Math.max.apply(null, cats.map(function (x) { return x.moved; }).concat([1]));
    cats.slice(0, 12).forEach(function (x) {
      var row = el("div", { "class": "bar" });
      row.appendChild(el("span", { "class": "mono" }, x.maj_cat));
      var tr = el("span", { "class": "track" }), f = el("span", { "class": "fill" });
      f.style.width = (100 * x.moved / max).toFixed(1) + "%";
      tr.appendChild(f); row.appendChild(tr);
      row.appendChild(el("span", { "class": "val" }, units(x.moved)));
      box.appendChild(row);
    });

    $("rebFulfilH").textContent = style ? "Fulfilment by donor → receiver → style" : "Fulfilment by donor";
    renderFulfil(d.rows || [], style);
    $("rCsv").disabled = !(d.rows && d.rows.length);
  }
  function renderFulfil(rows, style) {
    var box = $("rebFulfil"); clear(box);
    if (!rows.length) { box.appendChild(el("div", { "class": "state" }, "No transfers for this selection. Try a longer horizon, a smaller minimum, or MBQ only.")); return; }
    var donors = {}, order = [];
    rows.forEach(function (r) {
      var g = donors[r.from];
      if (!g) { g = donors[r.from] = { code: r.from, name: r.from_name, sent: 0, exByCat: {}, legs: [] }; order.push(r.from); }
      g.sent += r.units;
      if (r.from_excess != null && !style) g.exByCat[r.maj_cat] = r.from_excess;
      g.legs.push(r);
    });
    order.sort(function (a, b) { return donors[b].sent - donors[a].sent; });
    order.forEach(function (code) {
      var g = donors[code];
      var extra = 0, k; for (k in g.exByCat) extra += g.exByCat[k];
      var card = el("div", { "class": "fgroup" });
      var h = el("div", { "class": "fhead" });
      h.appendChild(el("span", { "class": "mono" }, g.code));
      h.appendChild(el("span", { "class": "fname" }, " " + (g.name || "")));
      h.appendChild(el("span", { "class": "fmeta" }, extra ? (units(g.sent) + " sent · " + units(extra) + " extra") : (units(g.sent) + " sent")));
      card.appendChild(h);
      if (style) {
        var recv = {}, rorder = [];
        g.legs.forEach(function (r) {
          var x = recv[r.to];
          if (!x) { x = recv[r.to] = { code: r.to, name: r.to_name, units: 0, lines: [] }; rorder.push(r.to); }
          x.units += r.units; x.lines.push(r);
        });
        rorder.sort(function (a, b) { return recv[b].units - recv[a].units; });
        rorder.forEach(function (rc) {
          var x = recv[rc];
          var rl = el("div", { "class": "frecv" });
          rl.appendChild(el("span", { "class": "arrow" }, "→ "));
          rl.appendChild(el("span", { "class": "mono" }, x.code));
          rl.appendChild(el("span", { "class": "fname" }, " " + (x.name || "") + " — " + units(x.units) + " pcs"));
          card.appendChild(rl);
          x.lines.forEach(function (r) {
            var s = el("div", { "class": "fstyle" });
            s.appendChild(el("span", { "class": "mono" }, r.gen_art));
            s.appendChild(el("span", { "class": "sdesc" }, " " + (r.gen_art_desc || "")));
            s.appendChild(el("span", { "class": "fqty" }, (r.to_need != null ? r.to_need : r.units) + " short → " + r.units + " filled"));
            card.appendChild(s);
          });
        });
      } else {
        g.legs.sort(function (a, b) { return b.units - a.units; });
        g.legs.forEach(function (r) {
          var short = r.to_need != null ? r.to_need : r.units;
          var rl = el("div", { "class": "frecv" });
          rl.appendChild(el("span", { "class": "arrow" }, "→ "));
          rl.appendChild(el("span", { "class": "mono" }, r.to));
          rl.appendChild(el("span", { "class": "fname" }, " " + (r.to_name || "") + ": " + short + " short → " + r.units + " filled"));
          if (r.maj_cat) { rl.appendChild(document.createTextNode(" ")); rl.appendChild(el("span", { "class": "pill" }, r.maj_cat)); }
          if (short > r.units) { rl.appendChild(document.createTextNode(" ")); rl.appendChild(el("span", { "class": "pill warn" }, (short - r.units) + " still short")); }
          if (r.same_cluster) { rl.appendChild(document.createTextNode(" ")); rl.appendChild(el("span", { "class": "pill" }, "same cluster")); }
          if (r.km != null) rl.appendChild(el("span", { "class": "fkm" }, " · " + Math.round(r.km) + " km"));
          card.appendChild(rl);
        });
      }
      box.appendChild(card);
    });
  }
  function rebDownloadCsv() {
    if (!rlast || !rlast.rows || !rlast.rows.length) return;
    var cols = rst.level === "style"
      ? ["from", "from_name", "to", "to_name", "maj_cat", "div", "gen_art", "gen_art_desc", "to_need", "units", "km", "same_cluster"]
      : ["from", "from_name", "to", "to_name", "maj_cat", "div", "from_excess", "to_need", "units", "km", "same_cluster"];
    // 08-Dec-2026 security: CSV formula injection - a text cell starting with = + - @ tab CR gets a leading '
    var esc = function (v) { var s = v === null || v === undefined ? "" : String(v); if (/^[=+\-@\t\r]/.test(s) && !/^[-+]?\d[\d,]*(\.\d+)?(e[-+]?\d+)?%?$/i.test(s)) s = "'" + s; return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    var lines = [cols.join(",")].concat(rlast.rows.map(function (r) { return cols.map(function (c) { return esc(r[c]); }).join(","); }));
    var blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
    var a = el("a", { href: URL.createObjectURL(blob), download: "rebalancing-" + rst.level + "-" + rst.horizon + "-" + (rlast.as_of || "latest") + ".csv" });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function rebWire() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-rscope]"), function (b) {
      b.addEventListener("click", function () {
        rst.scope = b.getAttribute("data-rscope"); setPressed("data-rscope", rst.scope);
        $("rZoneField").style.display = rst.scope === "zone" ? "" : "none"; $("rClusterField").style.display = rst.scope === "cluster" ? "" : "none"; rebSchedule(0);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-rhor]"), function (b) {
      b.addEventListener("click", function () { rst.horizon = b.getAttribute("data-rhor"); setPressed("data-rhor", rst.horizon); rebSchedule(0); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-rkeep]"), function (b) {
      b.addEventListener("click", function () { rst.keep = Number(b.getAttribute("data-rkeep")); setPressed("data-rkeep", b.getAttribute("data-rkeep")); rebSchedule(0); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-rprio]"), function (b) {
      b.addEventListener("click", function () { rst.prio = b.getAttribute("data-rprio"); setPressed("data-rprio", rst.prio); rebSchedule(0); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-rmode]"), function (b) {
      b.addEventListener("click", function () { rst.mode = b.getAttribute("data-rmode"); setPressed("data-rmode", rst.mode); rebApplyMode(); rebSchedule(0); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-rlevel]"), function (b) {
      b.addEventListener("click", function () { rst.level = b.getAttribute("data-rlevel"); setPressed("data-rlevel", rst.level); rebSchedule(0); });
    });
    $("rDonor").addEventListener("change", function (e) { rst.donor = e.target.value; rebSchedule(0); });
    $("rZone").addEventListener("change", function (e) { rst.zone = e.target.value; rebSchedule(0); });
    $("rCluster").addEventListener("change", function (e) { rst.cluster = e.target.value; rebSchedule(0); });
    $("rDiv").addEventListener("change", function (e) { rst.div = e.target.value; rebFillCats(); rebSchedule(0); });
    $("rCat").addEventListener("change", function (e) { rst.cat = e.target.value; rebSchedule(0); });
    $("rKm").addEventListener("input", function (e) { rst.max_km = Number(e.target.value); $("rKmOut").textContent = e.target.value; rebSchedule(); });
    $("rMin").addEventListener("input", function (e) { rst.min_q = Number(e.target.value); $("rMinOut").textContent = e.target.value; rebSchedule(); });
    $("rSkip").addEventListener("change", function (e) { rst.skip_bad = e.target.checked; rebSchedule(0); });
    $("rCsv").addEventListener("click", rebDownloadCsv);
    $("rXlsx").addEventListener("click", function () {
      var p = new URLSearchParams({ scope: rst.scope, keep: rst.keep, horizon: rst.horizon, max_km: rst.max_km,
                                    prio: rst.prio, min_q: rst.min_q, skip_bad: rst.skip_bad ? 1 : 0, level: rst.level, mode: rst.mode });
      if (rst.scope === "zone") p.set("code", rst.zone);
      if (rst.scope === "cluster") p.set("code", rst.cluster);
      if (rst.donor) p.set("donor", rst.donor);
      window.location.href = "/api/v1/simulation/rebalancing/export?" + p.toString();
    });
    $("rebControls").addEventListener("submit", function (e) { e.preventDefault(); });
  }
  // Data line + Refresh: when the rebalancing input (PULSE.IST_BGT_INPUT) was last rebuilt. Refresh re-checks it,
  // reloads the pickers (keeping the current choices) and re-runs the plan.
  function rebDate(s) {
    var d = new Date(String(s).slice(0, 10) + "T00:00:00");
    return isNaN(d) ? String(s) : d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  }
  function rebFreshness(force) {
    var t = $("rFreshText");
    if (!t) return Promise.resolve();
    t.textContent = "Checking when the data was last updated…";
    return api("GET", "/api/v1/simulation/rebalancing/freshness" + (force ? "?refresh=1" : "")).then(function (r) {
      var d = r.ok && r.data && r.data.data;
      if (!d || !d.as_of) { t.textContent = "Last update time is not available right now."; return; }
      var u = d.updated_ist ? String(d.updated_ist).replace("T", " ").slice(0, 16) : "";
      var when = u ? rebDate(u) + ", " + u.slice(11, 16) + " IST" : "time not known";
      t.textContent = "Stock as of " + rebDate(d.as_of) + " · last updated " + when + " · checked " +
        new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
    });
  }
  function rebReload() {
    return api("GET", "/api/v1/simulation/rebalancing/options").then(function (o) {
      if (!o.ok || !o.data || !o.data.data) { rebError((o.data && o.data.detail) || "Options could not load."); return; }
      ropts = o.data.data;
      rebFillCats();
      $("rCatHint").textContent = ropts.as_of ? "Snapshot " + ropts.as_of + ". Showing one category; change it, pick a division, or a zone/cluster." : "";
      rebSchedule(0);
    });
  }
  function rebRefresh() {
    var b = $("rRefresh"), t = $("rFreshText");
    var done = function () { b.disabled = false; b.textContent = "Refresh"; };
    b.disabled = true; b.textContent = "Rebuilding…";
    t.textContent = "Rebuilding the stock and MBQ data from Snowflake. This takes about a minute…";
    api("POST", "/api/v1/simulation/rebalancing/rebuild", {}).then(function (r) {
      var d = r.ok && r.data && r.data.data;
      var note = !r.ok ? "Rebuild could not run: " + ((r.data && r.data.detail) || ("error " + r.status)) + ". Showing the current data."
               : d && !d.rebuilt ? (d.message || "").replace(/^SKIPPED: /, "Not rebuilt: ") + "." : "";
      return Promise.all([rebFreshness(true), rebReload()]).then(function () {
        if (note) t.textContent = t.textContent + " · " + note;
      });
    }).then(done, function () { t.textContent = "Rebuild failed to start. Try again in a moment."; done(); });
  }
  function rebStart() {
    rebWire();
    rebApplyMode();
    rebFreshness(false);
    $("rRefresh").addEventListener("click", rebRefresh);
    api("GET", "/api/v1/simulation/rebalancing/options").then(function (o) {
      if (!o.ok || !o.data || !o.data.data) { rebError((o.data && o.data.detail) || "Options could not load."); return; }
      rebInitPickers(o.data.data);
      rebSchedule(0);
    });
  }

  // ------------------------------------------------------------------ start
  function start() {
    wire();
    api("GET", "/api/v1/simulation/catalog").then(function (res) {
      var box = $("sims"); clear(box);
      if (!res.ok || !res.data) {
        box.appendChild(el("div", { "class": "warnline", role: "alert" },
          res.status === 403 ? "You do not have access to Simulation yet. Ask the V2Pulse team." : "Simulation could not load. Try again in a moment."));
        $("revival").hidden = true;
        return;
      }
      (res.data.data || []).forEach(function (s) {
        var b = el("button", { "class": "chip", type: "button", "data-key": s.key, title: s.description || "",
                               "aria-pressed": s.key === current ? "true" : "false" }, s.name);
        if (s.status !== "live") { b.disabled = true; b.appendChild(el("small", {}, "soon")); }
        else { b.addEventListener("click", function () { switchSim(s.key); }); }
        box.appendChild(b);
      });
      if (res.data.user) $("who").textContent = (res.data.user.name || "") + (res.data.user.scope ? " · " + res.data.user.scope : "");
      return api("GET", "/api/v1/simulation/store-revival/options").then(function (o) {
        if (!o.ok || !o.data || !o.data.data) { showError((o.data && o.data.detail) || "Store list could not load."); return; }
        if (!o.data.data.stores.length) { showError("No stores in your scope have fill-rate data."); return; }
        initPickers(o.data.data);
        schedule(0);
      });
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
