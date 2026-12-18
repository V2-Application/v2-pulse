/* MIS Workspace - SNOWFLAKE TABLE / VIEW (18-Dec-2026, Nikhil: "search Snowflake - table or view - select and add").
   A table / view an MIS admin added in CENTRAL-REPORTS (Add presets > Snowflake table / view), opened READ ONLY:
   every column, paging, sort (click a heading), a filter per column (contains), search all columns; Excel download only
   with MIS export rights. Opened as /mis/sf-table?t=V2RETAIL.SCHEMA.NAME - in CENTRAL-REPORTS, in a Report library
   folder or as a tab (framed with ?embed=1).
   Server: pulse/modules/mis_sf_table.py (/api/v1/mis/sf-table). */
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/sf-table";

  function css() {
    if (document.getElementById("sft-css")) return;
    document.head.appendChild(el("style", { id: "sft-css", text: [
      ".sft{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:10px;background:var(--surface);overflow:hidden;min-height:360px}",
      ".sft-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px 10px;border-bottom:1px solid var(--line)}",
      ".sft-bar .sp{flex:1}.sft-bar .ro{font-size:11.5px;padding:2px 8px;border-radius:10px;border:1px solid #e2c26b;background:#fff7e0;color:#7a5a00}",
      ".sft-wrap{overflow:auto;flex:1;min-height:0}",
      ".sft-t{border-collapse:separate;border-spacing:0;font-size:12.5px;min-width:100%}",
      ".sft-t th{position:sticky;top:0;z-index:2;background:var(--surface);text-align:left;font-weight:600;padding:6px 8px;border-bottom:1px solid var(--line);border-right:1px solid var(--line);white-space:nowrap;cursor:pointer;user-select:none}",
      ".sft-t tr.f th{top:31px;padding:3px 4px;cursor:default}.sft-t tr.f input{width:100%;min-width:70px;font-size:12px;padding:2px 4px}",
      ".sft-t td{padding:4px 8px;border-bottom:1px solid var(--line);border-right:1px solid var(--line);white-space:nowrap;max-width:420px;overflow:hidden;text-overflow:ellipsis}",
      ".sft-t td.n{text-align:right;font-variant-numeric:tabular-nums}.sft-t tbody tr:hover td{background:var(--hover,rgba(0,0,0,.03))}",
      ".sft-foot{display:flex;align-items:center;gap:8px;padding:6px 10px;border-top:1px solid var(--line);font-size:12.5px;color:var(--muted)}.sft-foot .sp{flex:1}",
      ".sft-foot input{width:60px}"
    ].join("\n") }));
  }

  M.page("sf-table", {
    render: function (ctx) {
      css();
      if (/[?&]embed=1(&|$)/.test(location.search) && !document.getElementById("sft-embed-css")) {
        document.documentElement.classList.add("mis-embed");
        document.head.appendChild(el("style", { id: "sft-embed-css", text: "html.mis-embed .side,html.mis-embed .mast-top,html.mis-embed #pa-root,html.mis-embed header.mast{display:none!important}" +
          "html.mis-embed .app{grid-template-columns:minmax(0,1fr)!important}html.mis-embed .content{padding:6px 8px 8px!important}" }));
      }
      var t = (M.qs ? M.qs("t") : new URLSearchParams(location.search).get("t")) || "";   // in place (MIS.embed) or framed
      M.setHeader({ title: t.split(".").pop() || "Snowflake table", crumbs: [{ label: "CENTRAL-REPORTS", href: "/mis/preset-library" }, { label: t }],
        sub: "A Snowflake table / view, read only: every column as it is in Snowflake." });
      if (!t) { ctx.main.appendChild(el("div", { "class": "notice bad", text: "No table given." })); return; }
      var S = { page: 1, size: 100, sort: null, desc: false, q: "", filters: {} }, COLS = [], NUM = {}, total = 0, canExport = false, seq = 0;
      var q = el("input", { type: "search", placeholder: "Search all columns…", "aria-label": "Search all columns", style: { width: "260px" } });
      var xl = el("button", { type: "button", "class": "btn sm", style: { display: "none" } }, [M.icon("down", 14), el("span", { text: "Excel" })]);
      var info = el("span", { "class": "muted small" });
      var wrap = el("div", { "class": "sft-wrap" }, el("div", { "class": "plib-empty", style: { padding: "24px", textAlign: "center" }, html: '<span class="spin"></span> Reading…' }));
      var foot = el("div", { "class": "sft-foot" });
      var box = el("div", { "class": "sft" }, [el("div", { "class": "sft-bar" }, [el("b", { text: t }), info, el("span", { "class": "sp" }), q, xl, el("span", { "class": "ro", text: "Read only" })]), wrap, foot]);
      ctx.main.appendChild(box);
      function fit() { if (!box.isConnected) { window.removeEventListener("resize", fit); return; } var top = box.getBoundingClientRect().top + window.scrollY; box.style.height = Math.max(360, Math.round(window.innerHeight - top - 12)) + "px"; }
      window.addEventListener("resize", fit); ctx.onLeave(function () { window.removeEventListener("resize", fit); }); requestAnimationFrame(fit);
      function body() { return { page: S.page, size: S.size, sort: S.sort, desc: S.desc, q: S.q || null, filters: S.filters }; }
      var thead = null, tbody = null;
      function build() {
        M.clear(wrap);
        var hr = el("tr"), fr = el("tr", { "class": "f" });
        COLS.forEach(function (c) {
          var th = el("th", { title: c.name + " · " + c.type, text: c.name });
          th.addEventListener("click", function () { if (S.sort === c.name) S.desc = !S.desc; else { S.sort = c.name; S.desc = false; } S.page = 1; heads(); load(); });
          hr.appendChild(th);
          var fi = el("input", { type: "search", placeholder: "contains…", "aria-label": "Filter " + c.name });
          fi.addEventListener("input", M.debounce ? M.debounce(function () { var v = fi.value.trim(); if (v) S.filters[c.name] = v; else delete S.filters[c.name]; S.page = 1; load(); }, 350) : function () {});
          fr.appendChild(el("th", {}, fi));
        });
        thead = el("thead", {}, [hr, fr]); tbody = el("tbody");
        wrap.appendChild(el("table", { "class": "sft-t" }, [thead, tbody]));
      }
      function heads() { if (!thead) return; var ths = thead.querySelectorAll("tr:first-child th"); COLS.forEach(function (c, i) { ths[i].textContent = c.name + (S.sort === c.name ? (S.desc ? " ▾" : " ▴") : ""); }); }
      function fmt(v, num) {
        if (v === null || v === undefined) return "";
        if (num && typeof v === "number") return v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
        return String(v);
      }
      function drawFoot() {
        M.clear(foot);
        var pages = Math.max(1, Math.ceil(total / S.size)), a = total ? (S.page - 1) * S.size + 1 : 0, b = Math.min(total, S.page * S.size);
        foot.appendChild(el("span", { text: a + "–" + b + " of " + total.toLocaleString("en-IN") + " rows · " + COLS.length + " columns" }));
        foot.appendChild(el("span", { "class": "sp" }));
        function nb(lab, pg, dis) { var x = el("button", { type: "button", "class": "btn sm", text: lab, disabled: dis ? "disabled" : null }); x.addEventListener("click", function () { S.page = pg; load(); }); return x; }
        foot.appendChild(nb("« First", 1, S.page <= 1)); foot.appendChild(nb("‹ Prev", S.page - 1, S.page <= 1));
        var pi = el("input", { type: "number", min: "1", max: String(pages), value: String(S.page), "aria-label": "Page" });
        pi.addEventListener("change", function () { var v = Math.max(1, Math.min(pages, parseInt(pi.value, 10) || 1)); S.page = v; load(); });
        foot.appendChild(el("span", { text: "Page" })); foot.appendChild(pi); foot.appendChild(el("span", { text: "of " + pages }));
        foot.appendChild(nb("Next ›", S.page + 1, S.page >= pages)); foot.appendChild(nb("Last »", pages, S.page >= pages));
      }
      function load() {
        var my = ++seq;
        if (tbody) tbody.style.opacity = ".5";
        return M.post(API + "/rows?t=" + encodeURIComponent(t), body()).then(function (r) {
          if (my !== seq || !ctx.alive()) return;
          total = r.total || 0; M.clear(tbody); tbody.style.opacity = "";
          if (!r.rows.length) tbody.appendChild(el("tr", {}, el("td", { colspan: String(COLS.length || 1), text: "No rows match.", style: { padding: "16px", color: "var(--muted)" } })));
          r.rows.forEach(function (row) {
            var tr = el("tr");
            row.forEach(function (v, i) { var num = NUM[COLS[i] && COLS[i].name]; tr.appendChild(el("td", { "class": num ? "n" : "", text: fmt(v, num), title: v === null ? "" : String(v) })); });
            tbody.appendChild(tr);
          });
          drawFoot();
        }, function (e) { if (my === seq) { M.clear(wrap).appendChild(el("div", { "class": "notice bad", text: e.message })); } });
      }
      q.addEventListener("input", M.debounce ? M.debounce(function () { S.q = q.value.trim(); S.page = 1; load(); }, 400) : function () {});
      xl.addEventListener("click", function () {
        M.action(xl, "Preparing…", function () {
          return fetch(API + "/export?t=" + encodeURIComponent(t), { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRF-Token": M.csrf() }, body: JSON.stringify(body()) })
            .then(function (r) { if (!r.ok) throw new Error("The Excel could not be made (" + r.status + ")."); return r.blob(); })
            .then(function (b) { var a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = t.split(".").pop() + ".xlsx"; document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000); });
        }).catch(function () { /* toasted */ });
      });
      return M.get(API + "/columns?t=" + encodeURIComponent(t)).then(function (r) {
        if (!ctx.alive()) return;
        COLS = r.columns || []; NUM = {}; COLS.forEach(function (c) { NUM[c.name] = !!c.num; });
        canExport = !!r.can_export; xl.style.display = canExport ? "" : "none";
        info.textContent = (r.type || "Table") + " · " + COLS.length + " columns";
        build(); return load();
      }, function (e) { M.clear(wrap).appendChild(el("div", { "class": "notice bad", text: e.message })); });
    }
  });
})();
