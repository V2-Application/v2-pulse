/* MIS Workspace - PRESET LIBRARY (18-Nov-2026, user: "a file manager where it is the user's choice which presets show in
   which folder / sub folder / n number of folders; in it no other user can change anything, just view the presets as saved").
   Folders any depth; a folder's creator owns it and alone renames / moves / deletes it, makes sub-folders in it and files
   presets into it. Everyone else browses and opens (view only - the server refuses their changes too).
   A filed preset is a link: it OPENS HERE, in this page (MIS.embed with the report's ?rpt= / ?preset=; user: "open preset
   here, not route me to a different page"), as its owner saved it, in the viewer's own screen; "Preset Library" in the
   crumbs comes back to the folder.
   VIEW like Windows File Explorer (user, 18-Nov-2026): Extra large / Large / Medium / Small icons, List, Details, Tiles,
   Content; Details pane, Preview pane; Show > Navigation pane, Compact view, Item check boxes; Sort by name / report /
   owner / date. Click selects, double-click (or Enter) opens; on a phone a tap opens.
   Server: pulse/modules/mis_preset_library.py (/api/v1/mis/preset-lib). */
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/preset-lib";
  var MODES = [["xl", "Extra large icons"], ["lg", "Large icons"], ["md", "Medium-sized icons"], ["sm", "Small icons"], ["list", "List"],
    ["details", "Details"], ["tiles", "Tiles"], ["content", "Content"]];
  var SORTS = [["name", "Name"], ["report", "Report / type"], ["owner", "Saved by / owner"], ["date", "Date saved"]];

  function css() {
    if (document.getElementById("plib-css")) return;
    document.head.appendChild(el("style", { id: "plib-css", text: [
      "html.plib-home .content{padding-bottom:16px}",
      ".plib{display:grid;border:1px solid var(--line);border-radius:10px;background:var(--surface);height:calc(100vh - 230px);min-height:420px;overflow:hidden;grid-template-rows:auto auto minmax(0,1fr) auto}",
      ".plib-bar{grid-column:1/-1;display:flex;flex-wrap:wrap;align-items:center;gap:6px;padding:8px 10px;border-bottom:1px solid var(--line)}",
      ".plib-cmd{grid-column:1/-1;display:flex;flex-wrap:wrap;align-items:center;gap:4px;padding:5px 8px;border-bottom:1px solid var(--line)}",
      ".plib-cmd .btn{display:inline-flex;align-items:center;gap:5px}",
      ".plib-cmd .vr{width:1px;height:20px;background:var(--line);margin:0 4px}",
      ".plib-cmd .sp{flex:1}",
      ".plib-crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:2px;font-weight:600;min-width:0;flex:1}",
      ".plib-crumbs button{border:0;background:none;color:var(--accent,#2a78d6);cursor:pointer;padding:2px 4px;border-radius:4px;font:inherit}",
      ".plib-crumbs button:hover{background:var(--hover,rgba(0,0,0,.05))}.plib-crumbs .cur{color:inherit;cursor:default}.plib-crumbs .sep{color:var(--muted);padding:0 1px}",
      ".plib-q{width:240px;max-width:100%}",
      ".plib-side{border-right:1px solid var(--line);overflow:auto;padding:6px 0}",
      ".plib-mid{display:flex;flex-direction:column;min-width:0;min-height:0}",
      ".plib-note{padding:6px 10px;font-size:12px;border-bottom:1px solid var(--line)}",
      ".plib-note.ro{background:#fff7e0}.plib-note.mine{background:#eaf7ee}",
      "@media (prefers-color-scheme: dark){:root:not([data-theme=light]) .plib-note.ro{background:#3a3020}:root:not([data-theme=light]) .plib-note.mine{background:#1d3324}}",
      ":root[data-theme=dark] .plib-note.ro{background:#3a3020}:root[data-theme=dark] .plib-note.mine{background:#1d3324}",
      ".plib-list{overflow:auto;flex:1;min-height:0;outline:none}",
      ".plib-pane{border-left:1px solid var(--line);overflow:auto;padding:12px;font-size:13px;min-width:0}",
      ".plib-pane h3{margin:8px 0 2px;font-size:15px;word-break:break-word}.plib-pane .big{display:flex;justify-content:center;padding:10px 0}",
      ".plib-pane dl{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;margin:10px 0}.plib-pane dt{color:var(--muted)}.plib-pane dd{margin:0;word-break:break-word}",
      ".plib-pane .chips span{display:inline-block;border:1px solid var(--line);border-radius:9px;padding:0 6px;margin:1px 2px 1px 0;font-size:12px}",
      ".plib-pane .muted{color:var(--muted)}",
      ".plib-status{grid-column:1/-1;display:flex;align-items:center;gap:10px;padding:3px 10px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}",
      ".plib-status .sp{flex:1}.plib-status button{border:0;background:none;cursor:pointer;color:var(--muted);padding:2px;border-radius:4px}",
      ".plib-status button.on{color:inherit;background:var(--hover,rgba(0,0,0,.08))}",
      // folder / preset icon colours
      ".plib .ico-f{color:#d9a23a}.plib .ico-p{color:var(--accent,#2a78d6)}",
      // DETAILS (table)
      ".plib-t{width:100%;border-collapse:collapse;font-size:13px}",
      ".plib-t th{position:sticky;top:0;z-index:1;background:var(--surface);text-align:left;font-weight:600;font-size:12px;color:var(--muted);padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap;cursor:pointer;user-select:none}",
      ".plib-t th:hover{color:inherit}.plib-t td{padding:5px 8px;border-bottom:1px solid var(--line);vertical-align:middle}",
      ".plib.compact .plib-t td{padding:2px 8px}.plib.compact .plib-t th{padding:3px 8px}",
      ".plib-t .nm{display:flex;align-items:center;gap:7px;min-width:0}.plib-t .nm span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
      ".plib-t .sub{color:var(--muted);font-size:12px}.plib-t .act{white-space:nowrap;text-align:right;width:1%}",
      ".plib-t .act button{border:0;background:none;cursor:pointer;color:var(--muted);padding:3px;border-radius:4px}.plib-t .act button:hover{color:inherit;background:var(--hover,rgba(0,0,0,.06))}",
      // every item, any view
      ".plib-it{cursor:default;user-select:none}.plib-it:hover{background:var(--hover,rgba(0,0,0,.04))}",
      ".plib-it.sel,.plib-it.sel:hover{background:var(--sel,rgba(42,120,214,.16))}.plib-it.miss{opacity:.55}.plib-it.miss .nmx{text-decoration:line-through}",
      ".plib-it input[type=checkbox]{margin:0;flex:none}",
      // ICONS (xl / lg / md / sm)
      ".plib-grid{display:grid;gap:4px;padding:10px;align-content:start}",
      ".plib-grid.xl{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}.plib-grid.lg{grid-template-columns:repeat(auto-fill,minmax(118px,1fr))}",
      ".plib-grid.md{grid-template-columns:repeat(auto-fill,minmax(96px,1fr))}",
      ".plib-grid .plib-it{display:flex;flex-direction:column;align-items:center;text-align:center;padding:8px 4px;border-radius:6px;position:relative}",
      ".plib-grid .plib-it .nmx{font-size:12.5px;line-height:1.25;word-break:break-word;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;margin-top:4px}",
      ".plib-grid .plib-it .rp{font-size:11px;color:var(--muted);display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden}",
      ".plib-grid .plib-it input[type=checkbox]{position:absolute;top:5px;left:5px}",
      ".plib-grid.sm{grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:1px}",
      ".plib-grid.sm .plib-it,.plib-cols .plib-it{flex-direction:row;text-align:left;gap:6px;padding:3px 6px;align-items:center}",
      ".plib-grid.sm .plib-it .nmx,.plib-cols .plib-it .nmx{margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block;font-size:13px}",
      ".plib-grid.sm .plib-it input[type=checkbox]{position:static}",
      // LIST (columns, top to bottom)
      ".plib-cols{column-width:230px;column-gap:8px;padding:8px 10px}.plib-cols .plib-it{display:flex;break-inside:avoid;border-radius:4px}",
      // TILES
      ".plib-grid.tiles{grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:6px}",
      ".plib-grid.tiles .plib-it{flex-direction:row;text-align:left;align-items:center;gap:10px;padding:8px}",
      ".plib-grid.tiles .plib-it .tx{min-width:0}.plib-grid.tiles .plib-it .nmx{margin:0;font-weight:600;-webkit-line-clamp:2}",
      ".plib-grid.tiles .plib-it .rp{-webkit-line-clamp:2}.plib-grid.tiles .plib-it input[type=checkbox]{position:static}",
      // CONTENT
      ".plib-content .plib-it{display:flex;align-items:center;gap:12px;padding:9px 12px;border-bottom:1px solid var(--line)}",
      ".plib.compact .plib-content .plib-it{padding:4px 12px}.plib.compact .plib-grid .plib-it{padding:4px}",
      ".plib-content .tx{min-width:0;flex:1}.plib-content .nmx{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
      ".plib-content .rp{font-size:12px;color:var(--muted)}.plib-content .rt{text-align:right;font-size:12px;color:var(--muted);white-space:nowrap}",
      ".plib-own{font-size:11px;padding:1px 6px;border-radius:9px;border:1px solid var(--line);color:var(--muted);white-space:nowrap}.plib-own.me{border-color:#3c9a5f;color:#3c9a5f}",
      // tree
      ".plib-node{display:flex;align-items:center;gap:4px;padding:3px 8px 3px 0;cursor:pointer;font-size:13px;white-space:nowrap}",
      ".plib.compact .plib-node{padding-top:1px;padding-bottom:1px}",
      ".plib-node:hover{background:var(--hover,rgba(0,0,0,.04))}.plib-node.on{background:var(--sel,rgba(42,120,214,.12));font-weight:600}",
      ".plib-node .tw{width:16px;text-align:center;color:var(--muted);flex:none;font-size:10px}.plib-node svg{color:#d9a23a;flex:none}",
      ".plib-node .c{color:var(--muted);font-size:11px;margin-left:auto;padding-left:6px}",
      ".plib-empty{padding:28px 16px;text-align:center;color:var(--muted)}",
      // menus
      ".plib-menu{min-width:230px;padding:4px 0;font-size:13px}.plib-menu button{display:flex;align-items:center;gap:10px;width:100%;border:0;background:none;padding:6px 12px;cursor:pointer;text-align:left;color:inherit;font:inherit}",
      ".plib-menu button:hover{background:var(--hover,rgba(0,0,0,.06))}.plib-menu .dot{width:14px;text-align:center;flex:none}",
      ".plib-menu hr{border:0;border-top:1px solid var(--line);margin:4px 0}.plib-menu h6{margin:6px 12px 2px;font-size:11px;color:var(--muted);font-weight:600;text-transform:uppercase;letter-spacing:.04em}",
      // add-presets picker
      ".plib-pick{max-height:52vh;overflow:auto;border:1px solid var(--line);border-radius:6px;margin-top:8px}",
      ".plib-pick h5{margin:0;padding:6px 8px;font-size:12px;background:var(--surface);position:sticky;top:0;border-bottom:1px solid var(--line)}",
      ".plib-pick label{display:flex;gap:8px;align-items:center;padding:4px 8px;font-size:13px;cursor:pointer}.plib-pick label:hover{background:var(--hover,rgba(0,0,0,.04))}.plib-pick label.had{color:var(--muted)}",
      "@media (max-width:760px){.plib{grid-template-columns:minmax(0,1fr)!important;height:auto;min-height:60vh}.plib-side,.plib-pane{display:none}.plib-t .hide-sm{display:none}.plib-q{width:100%}}"
    ].join("\n") }));
  }

  // ── shared by this page and by an opened preset (28-Dec-2026, Nikhil: "I don't see any button in the preset where I add
  // tabs"): the tabs editor and its presets picker; core.js opens it from the bar above an opened preset ──
  function myId() { return String((M.me && M.me.emp_code) || ""); }
  function editItemTabs(id, name, after, more) {
    editTabs(id, name, Object.assign({ url: API + "/items/" + id + "/tabs", where: "CENTRAL-REPORTS", ro: "View only: you do not have the right to change its tabs.", after: after,
      note: "The first tab is this preset itself. Add presets of any MIS report as more tabs; type in a tab's box to rename it (up to 40 characters). “Sub tab” puts a tab under the main tab above it. The presets keep their own names." }, more || {}));
  }
  M.editItemTabs = editItemTabs;
  function editTabs(iid, title, o) {
    css(); o = o || {}; var url = o.url || API + "/rl-tabs/" + iid;
    var list = el("div", { style: { marginTop: "6px" } }, el("div", { "class": "plib-empty", html: '<span class="spin"></span> Reading…' }));
    var add = el("button", { type: "button", "class": "btn sm" }, [M.icon("plus", 14), el("span", { text: "Add presets as tabs" })]);
    add.disabled = true;   // until the tabs are read
    var save = el("button", { type: "button", "class": "btn primary", text: "Save tabs", disabled: "disabled" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
    var note = el("div", { "class": "muted small", text: o.note || "The first tab is the published preset itself. Each tab opens its own preset, view only. A tab label is up to 40 characters. “Sub tab” puts a tab under the main tab above it." });
    var m = M.modal("Tabs of “" + title + "”", [note, list, el("div", { style: { marginTop: "8px" } }, add)], [no, save], { wide: true });
    no.addEventListener("click", function () { m.close(); });
    var T = [], first = null, canEdit = false;
    function paint() {
      var bx = list.closest(".modal-b"), at = bx ? bx.scrollTop : 0;   // a long list stays where it was
      M.clear(list);
      var rows = [first].concat(T);
      rows.forEach(function (t, i) {
        var lab = el("input", { type: "text", maxlength: "40", value: t.label, "aria-label": "Tab label", style: { flex: "0 1 170px", width: "170px", minWidth: "110px" } });
        lab.addEventListener("input", function () { t.label = lab.value; });
        var info = el("span", { "class": "muted small", style: { flex: "1 1 150px", minWidth: "0", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }, text: t.name + " · " + t.report + " · " + (t.owner === myId() ? "you" : t.owner_name) + (t.missing ? " · no longer saved" : ""), title: t.name + " - " + t.report });
        var r = el("div", { "class": "plib-tabrow", style: { display: "flex", flexWrap: "wrap", alignItems: "center", gap: "4px 8px", padding: "4px 0 4px " + (t.sub ? "26px" : "0"), borderBottom: "1px solid var(--line)" } }, [el("b", { text: String(i + 1), style: { minWidth: "18px", textAlign: "right" } }), lab, info]);
        if (i > 0 && canEdit) {
          var sb = el("input", { type: "checkbox", checked: t.sub ? "checked" : null });
          sb.addEventListener("change", function () { t.sub = sb.checked; paint(); });
          r.appendChild(el("label", { "class": "small", style: { display: "flex", gap: "4px", alignItems: "center", whiteSpace: "nowrap", cursor: "pointer" }, title: "Show it under the main tab above it" }, [sb, el("span", { text: "Sub tab" })]));
          [["↑", -1, "Move up"], ["↓", 1, "Move down"]].forEach(function (mv) {
            var b = el("button", { type: "button", "class": "btn sm ghost", text: mv[0], title: mv[2], disabled: (mv[1] < 0 ? i === 1 : i === T.length) ? "disabled" : null });
            b.addEventListener("click", function () { var j = i - 1, k = j + mv[1]; var x = T[j]; T[j] = T[k]; T[k] = x; paint(); });
            r.appendChild(b);
          });
          var del = el("button", { type: "button", "class": "btn sm ghost", title: "Remove this tab", "aria-label": "Remove tab" }, [M.icon("x", 13)]);
          del.addEventListener("click", function () { T.splice(i - 1, 1); paint(); });
          r.appendChild(del);
        } else if (i === 0) r.appendChild(el("span", { "class": "muted small", text: "first tab" }));
        list.appendChild(r);
      });
      if (!T.length) list.appendChild(el("div", { "class": "muted small", style: { padding: "6px 0" }, text: "No more tabs yet - Add presets as tabs." }));
      if (bx) bx.scrollTop = at;
    }
    // how: "sub" = under the main tab in view (o.at, its place in the list), else a main tab at the end
    function pickTabs(how) {
      pickPresets(how === "sub" ? "Add presets as sub tabs" : "Add presets as tabs", [first].concat(T), function (picked) {
        var pos = T.length;
        if (how === "sub") { pos = Math.min(o.at || 0, T.length); while (pos < T.length && T[pos].sub) pos++; }
        T.splice.apply(T, [pos, 0].concat(picked.map(function (p) { return { label: p.name.slice(0, 40), api: p.api, owner: p.owner, name: p.name, report: p.report, owner_name: p.owner_name, sub: how === "sub" }; })));
        paint();
      });
    }
    add.addEventListener("click", function () { pickTabs(); });
    save.addEventListener("click", function () {
      var body = { first_label: first.label === first.name ? null : (first.label || "").trim().slice(0, 40) || null, tabs: T.map(function (t) { return { label: (t.label || "").trim() || t.name.slice(0, 40), api: t.api, owner: t.owner, name: t.name, sub: !!t.sub }; }) };
      M.action(save, "Saving…", function () { return M.api("PUT", url, body); }).then(function (r) {
        m.close(); M.toast("“" + title + "” now has " + (r && r.tabs) + " tab" + ((r && r.tabs) === 1 ? "" : "s") + " in " + (o.where || "the Report library") + ".", "ok"); if (o.after) o.after();
      }, function () { /* toasted */ });
    });
    M.get(url).then(function (r) {
      canEdit = !!r.can_edit; first = r.tabs[0]; T = r.tabs.slice(1);
      if (o.seed && canEdit && !T.length) { first.label = o.seed[0].label; T = o.seed.slice(1).filter(function (t) { return !t.missing; }).map(function (t) { return Object.assign({}, t); }); }
      if (!r.tabs_ready) { M.clear(list).appendChild(el("div", { "class": "notice bad", text: "Tabs need today's database update (migration 0042). Ask the V2Pulse administrator to run update.bat." })); return; }
      if (!canEdit) { note.textContent = o.ro || "View only: only whoever published it, that department's editors or an MIS admin can change its tabs."; }
      else save.disabled = add.disabled = false;
      paint();
      if (o.add && canEdit) pickTabs(o.add);
    }, function (e) { M.clear(list).appendChild(el("div", { "class": "notice bad", text: e.message })); });
  }
  // a picker over every explorer's presets (the Add presets list): tick and Add; `have` are greyed out
  function pickPresets(title, have, done) {
    var had = {}; (have || []).forEach(function (h) { had[h.api + "|" + h.owner + "|" + h.name] = true; });
    var pk = el("div", { "class": "plib-pick" }, el("div", { "class": "plib-empty", html: '<span class="spin"></span> Reading every explorer\'s presets…' }));
    var s2 = el("input", { type: "search", placeholder: "Search by preset, report or who saved it…", "aria-label": "Search presets", style: { width: "100%" } });
    var ok = el("button", { type: "button", "class": "btn primary", text: "Add", disabled: "disabled" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
    var cnt = el("span", { "class": "muted small", style: { marginRight: "auto" } });
    var bg = el("div", { "class": "modal-bg", role: "dialog", "aria-modal": "true", "aria-label": title, style: { zIndex: "1001" } });
    var sfp = sfPanel(function (objs) {
      M.get(API + "/presets?refresh=1").then(function (r) {
        all = r.presets || [];
        objs.forEach(function (o) { var p = all.filter(function (x) { return x.api === o.api && x.owner === o.owner && x.name === o.name; })[0]; if (p && !had[key(p)]) picked[key(p)] = p; });
        s2.value = ""; paintP(); tally();
      });
    });
    var mm = el("div", { "class": "modal wide" }, [el("div", { "class": "modal-h" }, [el("h2", { text: title })]), el("div", { "class": "modal-b" }, [s2, sfp, pk]), el("div", { "class": "modal-f" }, [cnt, no, ok])]);
    bg.appendChild(mm); document.body.appendChild(bg);
    function close() { bg.remove(); }
    no.addEventListener("click", close);
    var all = [], picked = {};
    function key(p) { return p.api + "|" + p.owner + "|" + p.name; }
    function tally() { var n = Object.keys(picked).length; cnt.textContent = n ? n + " picked" : ""; ok.disabled = !n; }
    function paintP() {
      M.clear(pk); var qq = s2.value.trim().toLowerCase(), by = {}, order = [];
      all.forEach(function (p) { if (qq && (p.name + " " + p.report + " " + p.owner_name + " " + p.owner).toLowerCase().indexOf(qq) < 0) return; if (!by[p.report]) { by[p.report] = []; order.push(p.report); } by[p.report].push(p); });
      if (!order.length) pk.appendChild(el("div", { "class": "plib-empty", text: "No preset matches." }));
      order.forEach(function (rep) {
        pk.appendChild(el("h5", { text: rep + " (" + by[rep].length + ")" }));
        by[rep].forEach(function (p) {
          var k = key(p), cb = el("input", { type: "checkbox", checked: had[k] || picked[k] ? "checked" : null, disabled: had[k] ? "disabled" : null });
          cb.addEventListener("change", function () { if (cb.checked) picked[k] = p; else delete picked[k]; tally(); });
          pk.appendChild(el("label", { "class": had[k] ? "had" : "" }, [cb, el("span", { text: p.name }), ownChip(p.owner === myId(), p.owner_name), el("span", { "class": "muted small", text: had[k] ? "already a tab" : String(p.saved_at || "").slice(0, 16) })]));
        });
      });
    }
    s2.addEventListener("input", M.debounce ? M.debounce(paintP, 150) : paintP);
    ok.addEventListener("click", function () { var l = Object.keys(picked).map(function (k) { return picked[k]; }); close(); done(l); });
    M.get(API + "/presets?refresh=1").then(function (r) { all = r.presets || []; paintP(); s2.focus(); }, function (e) { M.clear(pk).appendChild(el("div", { "class": "notice bad", text: e.message })); });
  }

  function ownChip(isMe, name) { return el("span", { "class": "plib-own" + (isMe ? " me" : ""), text: isMe ? "You" : name }); }
  // SNOWFLAKE TABLE / VIEW (18-Dec-2026, Nikhil: "search Snowflake - table or view - select and add"): MIS admins
  // search V2RETAIL (comma-separated: NAME, SCHEMA.NAME or part of a name), tick and Add; the objects are then picked
  // like presets (opened read only, /mis/sf-table). Server: modules/mis_sf_table.py
  function sfPanel(onAdded) {
    if (!(M.me && M.me.can && M.me.can.admin)) return null;
    var inp = el("input", { type: "search", placeholder: "e.g. V2RETAIL.SILVER.VW_MIS_DAY_WISE_RXL_SUMMARY, REPORTING.T_CR_MAJOR_CATEGORY_REPORT", "aria-label": "Search Snowflake tables and views", style: { flex: "1" } });
    var go = el("button", { type: "button", "class": "btn sm primary", text: "Search Snowflake" });
    var res = el("div", { "class": "plib-pick", style: { maxHeight: "30vh", display: "none" } });
    var addB = el("button", { type: "button", "class": "btn sm", text: "Add ticked", disabled: "disabled", style: { display: "none", marginTop: "6px" } });
    var box = el("div", { style: { display: "none", border: "1px dashed var(--line)", borderRadius: "8px", padding: "8px", margin: "8px 0" } }, [
      el("div", { "class": "muted small", style: { marginBottom: "6px" }, text: "Snowflake table / view (V2RETAIL). Separate several names with commas. Added ones open read only - every column, filters, paging." }),
      el("div", { style: { display: "flex", gap: "6px" } }, [inp, go]), res, addB]);
    var toggle = el("button", { type: "button", "class": "btn sm", style: { marginTop: "6px" } }, [M.icon("search", 14), el("span", { text: "Snowflake table / view" })]);
    toggle.addEventListener("click", function () { box.style.display = box.style.display === "none" ? "" : "none"; if (box.style.display === "") inp.focus(); });
    var tick = {};
    function run() {
      var qv = inp.value.trim(); if (!qv) return;
      res.style.display = ""; M.clear(res).appendChild(el("div", { "class": "plib-empty", html: '<span class="spin"></span> Searching Snowflake…' }));
      M.get(API.replace("/preset-lib", "/sf-table") + "/search?q=" + encodeURIComponent(qv)).then(function (r) {
        M.clear(res); tick = {};
        var o = r.objects || [];
        if (!o.length) { res.appendChild(el("div", { "class": "plib-empty", text: "No table or view in V2RETAIL matches." })); }
        o.forEach(function (x) {
          var cb = el("input", { type: "checkbox" });
          cb.addEventListener("change", function () { if (cb.checked) tick[x.name] = x; else delete tick[x.name]; addB.disabled = !Object.keys(tick).length; });
          res.appendChild(el("label", {}, [cb, el("span", { text: x.name }), el("span", { "class": "plib-own", text: x.type }),
            el("span", { "class": "muted small", text: (x.rows != null ? Number(x.rows).toLocaleString("en-IN") + " rows · " : "") + (x.changed ? "changed " + String(x.changed).slice(0, 16) : "") + (x.added ? " · already added" : "") })]));
        });
        addB.style.display = o.length ? "" : "none"; addB.disabled = true;
      }, function (e) { M.clear(res).appendChild(el("div", { "class": "notice bad", text: e.message })); });
    }
    go.addEventListener("click", run); inp.addEventListener("keydown", function (e) { if (e.key === "Enter") run(); });
    addB.addEventListener("click", function () {
      var names = Object.keys(tick); if (!names.length) return;
      M.action(addB, "Adding…", function () { return M.post(API.replace("/preset-lib", "/sf-table") + "/add", { objects: names }); }).then(function (r) {
        M.toast(names.length + " Snowflake object" + (names.length === 1 ? "" : "s") + " ready - ticked in the list below.", "ok");
        box.style.display = "none"; onAdded((r && r.objects) || []);
      }, function () { /* toasted */ });
    });
    return el("div", {}, [toggle, box]);
  }

  M.page("preset-library", {
    render: function (ctx) {
      css();
      // V2 WORKSPACE VIEWER (18-Nov-2026, user: "CENTRAL-REPORTS shows in the V2 workspace with view rights only - no folder
      // added, nothing modified; whatever is built in the MIS workspace's CENTRAL-REPORTS shows there live"): V2Pulse's
      // /reports?view=central-reports frames this page with ?embed=1&view=1 - no MIS menu, no create / edit command at all,
      // the same folders and presets read live; a preset opens in place, view only (as here)
      var VIEWER = /[?&]view=1(&|$)/.test(location.search);
      if (/[?&]embed=1(&|$)/.test(location.search) && !document.getElementById("plib-embed-css")) {
        document.documentElement.classList.add("mis-embed");
        document.head.appendChild(el("style", { id: "plib-embed-css", text: "html.mis-embed .side,html.mis-embed .mast-top,html.mis-embed #pa-root,html.mis-embed .title-row .sub{display:none!important}" +
          "html.mis-embed .app{grid-template-columns:minmax(0,1fr)!important}html.mis-embed .mast-in{padding-top:8px!important;padding-bottom:8px!important}html.mis-embed .content{padding:8px 10px 16px!important}" +
          "html.mis-embed .plib{height:calc(100vh - 120px)}html.mis-embed.plib-home header.mast{display:none!important}html.mis-embed.plib-home .plib{height:calc(100vh - 24px)}" }));
      }
      // in the V2 frame the library's own masthead repeats V2Pulse's heading: hidden while the folders show (an opened
      // preset brings it back - its tiles and the back button live there)
      document.documentElement.classList.add("plib-home");
      ctx.onLeave(function () { document.documentElement.classList.remove("plib-home"); });
      M.setHeader({ title: "CENTRAL-REPORTS", crumbs: [{ label: "CENTRAL-REPORTS" }],
        sub: VIEWER ? "The central reports, kept by the MIS team. Double-click a preset to open it - view only." :
          "Presets filed in folders, like a file manager. Double-click a preset to open it here. Only a folder's owner can change it; for everyone else it is view only. What is filed here shows live, view only, in the V2 workspace's CENTRAL-REPORTS." });
      var D = { folders: [], items: [], me: "" }, cur = M.store.get("plib.folder", null) || null, q = "", open = M.store.get("plib.open", {}) || {};
      var V = Object.assign({ mode: "details", nav: true, compact: false, checks: false, pane: "", sort: "name", desc: false }, M.store.get("plib.view", {}) || {});
      var sel = null, checked = {}, phone = function () { return window.innerWidth <= 760; };
      function saveV() { M.store.set("plib.view", V); }

      var side = el("nav", { "class": "plib-side", "aria-label": "Folders" });
      var crumbs = el("div", { "class": "plib-crumbs" });
      var find = el("input", { type: "search", "class": "plib-q", placeholder: "Search folders and presets…", "aria-label": "Search the library" });
      var refB = el("button", { type: "button", "class": "btn sm ghost", title: "Refresh", "aria-label": "Refresh" }, [M.icon("refresh", 14)]);
      var cmd = el("div", { "class": "plib-cmd" });
      var note = el("div", { "class": "plib-note" });
      var list = el("div", { "class": "plib-list", tabindex: "0", "aria-label": "Folder contents" });
      var pane = el("aside", { "class": "plib-pane", "aria-label": "Details" });
      var status = el("div", { "class": "plib-status" });
      var mid = el("div", { "class": "plib-mid" }, [note, list]);
      var box = el("div", { "class": "plib" }, [el("div", { "class": "plib-bar" }, [crumbs, find, refB]), cmd, side, mid, pane, status]);
      ctx.main.appendChild(box);
      // 20-Nov-2026 (user: "check screen size and use it accordingly"): the file manager fills the window down to its
      // bottom edge, whatever the screen, header or zoom (was a fixed 100vh - 230px from the old tall header)
      function fitBox() {
        if (!box.isConnected) { window.removeEventListener("resize", fitBox); return; }
        if (window.innerWidth <= 760) { box.style.height = ""; return; }   // phones: the page scrolls
        var top = box.getBoundingClientRect().top + window.scrollY;
        box.style.height = Math.max(420, Math.round(window.innerHeight - top - 16)) + "px";
      }
      window.addEventListener("resize", fitBox);
      ctx.onLeave(function () { window.removeEventListener("resize", fitBox); });
      requestAnimationFrame(fitBox); setTimeout(fitBox, 300);

      // ── data helpers ──
      // INDEXES (18-Nov-2026, user: "a folder can hold 100 or lots"): built once per load - folder by id, children and
      // presets per folder, preset totals - so every draw stays instant however big the library grows
      var IX = { by: {}, kid: {}, its: {}, tot: {} };
      function reindex() {
        IX = { by: {}, kid: {}, its: {}, tot: {} };
        D.folders.forEach(function (f) { IX.by[f.id] = f; });
        D.folders.forEach(function (f) { var p = f.parent_id && IX.by[f.parent_id] ? f.parent_id : ""; (IX.kid[p] = IX.kid[p] || []).push(f); });
        D.items.forEach(function (i) { (IX.its[i.folder_id] = IX.its[i.folder_id] || []).push(i); });
        Object.keys(IX.kid).forEach(function (k) { IX.kid[k].sort(function (a, b) { return cmpName(a.name, b.name); }); });
      }
      function F(id) { return (id && IX.by[id]) || null; }
      function cmpName(a, b) { return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" }); }
      function kids(id) { return IX.kid[id || ""] || []; }
      function itemsIn(id) { return (id && IX.its[id]) || []; }
      function mine(f) { return !VIEWER && !!f && f.owner === D.me; }   // the V2 viewer owns nothing: no command changes anything
      // RIGHTS (30-Dec-2026): the server says what this person may do with each folder / preset (its owner, or a rule of the REPORT ACCESS page)
      function may(x, right) { return !VIEWER && !!x && (x.can || []).indexOf(right) >= 0; }
      function mayMove(x) { return x.f ? may(x.f, "folder.move") : may(x.i, "preset.move"); }
      function mayDrop(x) { return x.f ? may(x.f, "folder.delete") : may(x.i, "preset.remove"); }
      function path(id) { var out = [], f = F(id), n = 0; while (f && n++ < 30) { out.unshift(f); f = F(f.parent_id); } return out; }
      function count(id, d) {
        if (IX.tot[id] !== undefined) return IX.tot[id];
        if ((d || 0) > 40) return 0;
        var n = itemsIn(id).length; kids(id).forEach(function (k) { n += count(k.id, (d || 0) + 1); });
        return (IX.tot[id] = n);
      }
      function where(id) { return path(id).map(function (f) { return f.name; }).join(" › ") || "CENTRAL-REPORTS"; }
      function icoF(sz) { var s = M.icon("folder", sz); s.classList.add("ico-f"); s.setAttribute("fill", "#f6cd62"); s.setAttribute("stroke", "#d39a2c"); if (sz >= 40) s.setAttribute("stroke-width", "1.2"); return s; }
      function icoP(sz) { var s = M.icon("star", sz); s.classList.add("ico-p"); return s; }
      function kOf(x) { return x.f ? "f:" + x.f.id : "p:" + x.i.id; }

      // OPEN IN PLACE: the preset's explorer inside this page (its ?rpt= and the one-time ?preset=)
      // 28-Dec-2026: a filed preset with more presets as TABS opens with a row of tabs above the report (core.js MIS.embed)
      function nTabs(it) { return (it.tabs || []).length; }
      function openPreset(it) {
        if (it.missing) { M.toast("This preset is no longer saved - its owner may have renamed or deleted it.", "bad"); return; }
        if (!it.page) { M.toast("This preset's report is not available.", "bad"); return; }
        var u = new URL(it.page, location.origin), id = u.pathname.replace(/^\/mis\//, ""), qs = {};
        u.searchParams.forEach(function (v, k) { qs[k] = v; });
        qs.preset = "@" + it.owner + ":" + it.name;
        // 18-Nov-2026 (user: "view rights only in the V2 workspace, edit and full rights in the MIS workspace"): opened here
        // the report has every right (the V2 workspace's Report library opens the same presets view only - ?ro=1)
        // nothing of the layout, design and saving allowed (30-Dec-2026) = the same view-only page; else the single rights are locked in it
        var deny = (it.deny || []).join(","), ro = VIEWER || M.LOCK.every(function (k) { return (it.deny || []).indexOf(k) >= 0; });
        if (ro) qs.ro = "1"; if (deny) qs.deny = deny; if (!VIEWER) qs.li = it.id;
        if (M.embed && M.TABS.some(function (t) { return t.id === id; })) M.embed(id, it.name + " · " + it.report, qs, (nTabs(it) ? it.tabs : [Object.assign({ label: it.name }, it)]).map(function (t) { return M.presetTab(t, ro, deny, VIEWER ? "" : it.id); }), 0,
          may(it, "preset.tabs") ? { id: it.id, name: it.name } : null);
        else M.go(it.page + (it.page.indexOf("?") >= 0 ? "&" : "?") + "preset=" + encodeURIComponent(qs.preset));
      }
      function go(id) { showN = SHOWN; cur = id || null; sel = null; checked = {}; M.store.set("plib.folder", cur); path(cur).forEach(function (f) { open[f.id] = true; }); M.store.set("plib.open", open); draw(); }
      function activate(x) { if (x.f) { q = ""; find.value = ""; go(x.f.id); } else openPreset(x.i); }

      function load() {
        return M.get(API + "/tree").then(function (r) {
          if (!ctx.alive()) return;
          D = { folders: r.folders || [], items: r.items || [], me: String(r.me || ""), can_top: r.can_top !== false }; reindex();
          if (cur && !F(cur)) cur = null;
          draw();
        }, function (e) { M.clear(list).appendChild(el("div", { "class": "notice bad", text: "The library could not be loaded: " + e.message })); });
      }

      // ── what the current view lists ──
      function entries() {
        var rows = [], qq = q.toLowerCase();
        if (qq) {
          D.folders.forEach(function (f) { if (f.name.toLowerCase().indexOf(qq) >= 0) rows.push({ f: f, where: true }); });
          D.items.forEach(function (i) { if ((i.name + " " + i.report + " " + i.owner_name + " " + (i.tabs || []).map(function (t) { return t.label + " " + t.name; }).join(" ")).toLowerCase().indexOf(qq) >= 0) rows.push({ i: i, where: true }); });
        } else {
          kids(cur).forEach(function (f) { rows.push({ f: f }); });
          if (cur) itemsIn(cur).forEach(function (i) { rows.push({ i: i }); });
        }
        function val(x) {
          if (V.sort === "report") return x.f ? "" : x.i.report;
          if (V.sort === "owner") return x.f ? (mine(x.f) ? "" : x.f.owner_name) : (x.i.owner === D.me ? "" : x.i.owner_name);
          if (V.sort === "date") return x.f ? String(x.f.created_at || "") : String(x.i.saved_at || "");
          return x.f ? x.f.name : x.i.name;
        }
        rows.sort(function (a, b) {   // folders first, as File Explorer
          if (!!a.f !== !!b.f) return a.f ? -1 : 1;
          var c = cmpName(val(a), val(b)) || cmpName(a.f ? a.f.name : a.i.name, b.f ? b.f.name : b.i.name);
          return V.desc ? -c : c;
        });
        return rows;
      }

      // ── left: navigation pane ──
      function drawSide() {
        M.clear(side);
        var root = el("div", { "class": "plib-node" + (cur ? "" : " on"), style: { paddingLeft: "6px" } }, [el("span", { "class": "tw" }), icoF(15), el("span", { text: "CENTRAL-REPORTS" })]);
        root.addEventListener("click", function () { go(null); });
        side.appendChild(root);
        (function walk(pid, depth) {
          kids(pid).forEach(function (f) {
            var has = kids(f.id).length > 0, isOpen = !!open[f.id];
            var tw = el("span", { "class": "tw", text: has ? (isOpen ? "▾" : "▸") : "" });
            var n = el("div", { "class": "plib-node" + (cur === f.id ? " on" : ""), style: { paddingLeft: (6 + depth * 14) + "px" }, title: f.name + " - " + (mine(f) ? "your folder" : "owned by " + f.owner_name) },
              [tw, icoF(15), el("span", { text: f.name }), el("span", { "class": "c", text: String(count(f.id) || "") })]);
            tw.addEventListener("click", function (e) { e.stopPropagation(); open[f.id] = !isOpen; M.store.set("plib.open", open); drawSide(); });
            n.addEventListener("click", function () { go(f.id); });
            side.appendChild(n);
            if (has && isOpen) walk(f.id, depth + 1);
          });
        })(null, 1);
      }

      // ── top: address bar, command bar (New / Sort / View / actions / Details) ──
      function menu(anchor, items) {
        var m = el("div", { "class": "plib-menu", role: "menu" });
        items.forEach(function (it) {
          if (it === "-") { m.appendChild(el("hr")); return; }
          if (it.h) { m.appendChild(el("h6", { text: it.h })); return; }
          var b = el("button", { type: "button", role: "menuitem" }, [el("span", { "class": "dot", text: it.on ? (it.check ? "✓" : "•") : "" }), it.icon ? M.icon(it.icon, 15) : null, el("span", { text: it.label })]);
          b.addEventListener("click", function () { M.closePop(); it.fn(); });
          m.appendChild(b);
        });
        M.popover(anchor, m);
      }
      function cbtn(icon, label, fn, cls) { var b = el("button", { type: "button", "class": "btn sm " + (cls || "ghost"), title: label }, [icon ? M.icon(icon, 15) : null, el("span", { text: label })]); b.addEventListener("click", function () { fn(b); }); return b; }
      function selected() {   // the items an action applies to: the ticked ones, else the selected one
        var all = entries(), ks = Object.keys(checked).filter(function (k) { return checked[k]; });
        if (!ks.length && sel) ks = [sel];
        return all.filter(function (x) { return ks.indexOf(kOf(x)) >= 0; });
      }
      function drawCmd() {
        M.clear(cmd);
        var f = F(cur), can = cur ? may(f, "folder.create") : !VIEWER && D.can_top, canItems = cur && may(f, "preset.add") && !q;
        if (can) cmd.appendChild(cbtn("plus", cur ? "New sub-folder" : "New folder", function () { newFolder(); }));
        if (canItems) cmd.appendChild(cbtn("plus", "Add presets", function () { addPresets(); }, "primary"));
        cmd.appendChild(el("span", { "class": "vr" }));
        var s = selected(), one = s.length === 1 ? s[0] : null;
        if (one) cmd.appendChild(cbtn("play", "Open", function () { activate(one); }));
        // 18-Dec-2026: any MIS user publishes a preset into a Report library > Static reports folder (view only there)
        if (one && one.i && !one.i.missing && may(one.i, "preset.publish")) cmd.appendChild(cbtn("upload", "Publish to Report library", function () { publishRL(one.i); }));
        // 28-Dec-2026 (Nikhil): more presets shown as tabs of this one, each tab with its own name - the folder's owner only
        if (one && one.i && may(one.i, "preset.tabs")) cmd.appendChild(cbtn("cols", nTabs(one.i) > 1 ? "Edit tabs (" + nTabs(one.i) + ")" : "Add tabs", function () { itemTabs(one.i); }));
        if (one && one.f && may(one.f, "folder.rename")) cmd.appendChild(cbtn("edit", "Rename", function () { renameFolder(one.f); }));
        if (s.length && s.every(mayMove)) cmd.appendChild(cbtn("chev", "Move", function () { moveMany(s); }));
        if (s.length && s.every(mayDrop)) {
          cmd.appendChild(cbtn("trash", s.every(function (x) { return x.i; }) ? "Take out of folder" : "Delete", function () { deleteMany(s); }));
        }
        if (s.length) cmd.appendChild(el("span", { "class": "vr" }));
        if (!VIEWER) cmd.appendChild(cbtn("density", "Report library list", function () { publishedList(); }));
        cmd.appendChild(cbtn("sort", "Sort", function (b) {
          menu(b, SORTS.map(function (x) { return { label: x[1], on: V.sort === x[0], fn: function () { V.sort = x[0]; saveV(); drawList(); } }; })
            .concat(["-", { label: "Ascending", on: !V.desc, fn: function () { V.desc = false; saveV(); drawList(); } }, { label: "Descending", on: V.desc, fn: function () { V.desc = true; saveV(); drawList(); } }]));
        }));
        cmd.appendChild(cbtn("view", "View", function (b) {
          menu(b, MODES.map(function (x) { return { label: x[1], icon: "density", on: V.mode === x[0], fn: function () { V.mode = x[0]; saveV(); drawList(); drawStatus(); } }; })
            .concat(["-", { label: "Details pane", on: V.pane === "details", fn: function () { V.pane = V.pane === "details" ? "" : "details"; saveV(); layout(); drawPane(); } },
              { label: "Preview pane", on: V.pane === "preview", fn: function () { V.pane = V.pane === "preview" ? "" : "preview"; saveV(); layout(); drawPane(); } },
              "-", { h: "Show" },
              { label: "Navigation pane", check: true, on: V.nav, fn: function () { V.nav = !V.nav; saveV(); layout(); } },
              { label: "Compact view", check: true, on: V.compact, fn: function () { V.compact = !V.compact; saveV(); layout(); } },
              { label: "Item check boxes", check: true, on: V.checks, fn: function () { V.checks = !V.checks; if (!V.checks) checked = {}; saveV(); drawList(); drawCmd(); } }]));
        }));
        cmd.appendChild(el("span", { "class": "sp" }));
        var dp = cbtn("info", "Details", function () { V.pane = V.pane === "details" ? "" : "details"; saveV(); layout(); drawPane(); drawCmd(); });
        if (V.pane === "details") dp.classList.add("on");
        cmd.appendChild(dp);
      }
      function drawBar() {
        M.clear(crumbs);
        var p = path(cur);
        var home = el("button", { type: "button", "class": p.length ? "" : "cur", text: "CENTRAL-REPORTS" });
        home.addEventListener("click", function () { go(null); }); crumbs.appendChild(home);
        p.forEach(function (f, i) {
          crumbs.appendChild(el("span", { "class": "sep", text: "›" }));
          var b = el("button", { type: "button", "class": i === p.length - 1 ? "cur" : "", text: f.name });
          b.addEventListener("click", function () { go(f.id); }); crumbs.appendChild(b);
        });
        var f = F(cur);
        M.clear(note); note.className = "plib-note";
        if (VIEWER) note.appendChild(el("span", { text: "View only: the central reports as the MIS team keeps them. Double-click a preset to open it; nothing here can be changed." }));
        else if (!cur && !D.can_top) note.appendChild(el("span", { text: "Open any folder or preset you see here. What you may change shows as buttons above." }));
        else if (!cur) note.appendChild(el("span", { text: "Make your own folders and file presets in them. Folders other people made are view only for you: open their presets, nothing else." }));
        else if (mine(f)) { note.classList.add("mine"); note.appendChild(el("span", { text: "Your folder: you choose what it holds, rename, move or delete it. Everyone else can only open its presets, unless they were given more rights." })); }
        else if (may(f, "folder.create") || may(f, "folder.rename") || may(f, "folder.move") || may(f, "folder.delete") || may(f, "preset.add")) { note.classList.add("mine"); note.appendChild(el("span", { text: "This folder belongs to " + f.owner_name + " (" + f.owner + "). You were given rights to change it: the buttons above are what you may do." })); }
        else { note.classList.add("ro"); note.appendChild(el("span", { text: "View only: this folder belongs to " + f.owner_name + " (" + f.owner + "). Open any preset; to keep one as your own, open it and use Presets › Copy." })); }
      }
      function layout() {
        var cols = [];
        if (V.nav) cols.push("240px"); cols.push("minmax(0,1fr)"); if (V.pane) cols.push("300px");
        box.style.gridTemplateColumns = cols.join(" ");
        side.style.display = V.nav ? "" : "none"; pane.style.display = V.pane ? "" : "none";
        box.classList.toggle("compact", !!V.compact);
      }

      // ── the items, in the chosen view ──
      // DOUBLE-CLICK (28-Dec-2026): the first click selects and adds buttons to the command bar, which can wrap to a second line
      // and move the list under the mouse - the second click opens the item first clicked, wherever the list is by then
      var last = null;
      box.addEventListener("click", function (e) {
        if (e.detail !== 2 || !last || Date.now() - last.at > 700 || Math.abs(e.clientX - last.px) > 5 || Math.abs(e.clientY - last.py) > 5) return;
        var x = last.x; last = null; e.stopPropagation(); e.preventDefault(); activate(x);
      }, true);
      function pick(x, e) {
        var k = kOf(x);
        if (phone() && !V.checks) { activate(x); return; }
        last = e.ctrlKey || e.metaKey ? null : { x: x, at: Date.now(), px: e.clientX, py: e.clientY };
        if (V.checks && (e.ctrlKey || e.metaKey || e.target.type === "checkbox")) { checked[k] = !checked[k]; }
        else if (e.ctrlKey || e.metaKey) { checked[k] = !checked[k]; if (sel && !checked[sel]) checked[sel] = true; }
        else { checked = {}; sel = k; }
        drawList(true); drawPane(); drawCmd(); drawStatus();
      }
      function item(x, tag, kidsFn) {
        var k = kOf(x), on = sel === k || !!checked[k];
        var n = el(tag, { "class": "plib-it" + (on ? " sel" : "") + (x.i && x.i.missing ? " miss" : ""), "data-k": k,
          title: x.f ? x.f.name + " (folder)" : x.i.name + " - " + x.i.report + (x.i.missing ? " (no longer saved)" : "") });
        var cb = V.checks ? el("input", { type: "checkbox", checked: checked[k] ? "checked" : null, "aria-label": "Select" }) : null;
        if (cb) cb.addEventListener("click", function (e) { e.stopPropagation(); checked[k] = cb.checked; drawList(true); drawPane(); drawCmd(); drawStatus(); });
        kidsFn(n, cb);
        n.addEventListener("click", function (e) { pick(x, e); });
        return n;
      }
      function sub(x) {   // the second line: report / folder contents
        if (x.f) { var n = count(x.f.id); return "Folder · " + n + " preset" + (n === 1 ? "" : "s"); }
        return x.i.report + (nTabs(x.i) > 1 ? " · " + nTabs(x.i) + " tabs" : "");
      }
      var SHOWN = 300, showN = SHOWN;
      function drawList(keepScroll) {
        var y = list.scrollTop; M.clear(list);
        var allRows = entries(), rows = allRows.slice(0, showN);
        if (!rows.length) {
          var msg = q ? "Nothing in the library matches “" + q + "”." : VIEWER ? (cur ? "This folder is empty." : "Nothing has been filed in CENTRAL-REPORTS yet.") : !cur ? "No folders yet. Use New folder to make one, then file presets in it."
            : may(F(cur), "preset.add") ? "This folder is empty. Use Add presets to file presets here, or New sub-folder." : "This folder is empty.";
          list.appendChild(el("div", { "class": "plib-empty", text: msg })); return;
        }
        var m = V.mode;
        if (m === "details") {
          var hd = function (key, label, cls) {
            var th = el("th", { "class": cls || "", text: label + (V.sort === key ? (V.desc ? " ▾" : " ▴") : "") });
            th.addEventListener("click", function () { if (V.sort === key) V.desc = !V.desc; else { V.sort = key; V.desc = false; } saveV(); drawList(); });
            return th;
          };
          var tb = el("tbody");
          list.appendChild(el("table", { "class": "plib-t" }, [el("thead", {}, el("tr", {}, [hd("name", "Name"), hd("report", "Report / type", "hide-sm"),
            hd("owner", "Saved by / owner", "hide-sm"), hd("date", q ? "In folder" : "Date saved", "hide-sm"), el("th", { "class": "act" })])), tb]));
          rows.forEach(function (x) {
            tb.appendChild(item(x, "tr", function (n, cb) {
              var act = el("td", { "class": "act" });
              var ob = el("button", { type: "button", title: "Open", "aria-label": "Open" }, [M.icon("play", 14)]);
              ob.addEventListener("click", function (e) { e.stopPropagation(); activate(x); });
              if (!(x.i && x.i.missing)) act.appendChild(ob);
              n.appendChild(el("td", {}, el("div", { "class": "nm" }, [cb, x.f ? icoF(16) : icoP(15), el("span", { "class": "nmx", text: x.f ? x.f.name : x.i.name })])));
              n.appendChild(el("td", { "class": "sub hide-sm", text: sub(x) }));
              n.appendChild(el("td", { "class": "hide-sm" }, x.f ? ownChip(mine(x.f), x.f.owner_name) : ownChip(x.i.owner === D.me, x.i.owner_name)));
              n.appendChild(el("td", { "class": "sub hide-sm", text: x.where ? where(x.f ? x.f.parent_id : x.i.folder_id) : x.f ? String(x.f.created_at || "").slice(0, 16) : x.i.missing ? "no longer saved" : String(x.i.saved_at || "").slice(0, 16).replace("T", " ") }));
              n.appendChild(act);
            }));
          });
        } else if (m === "list") {
          var cl = el("div", { "class": "plib-cols" });
          rows.forEach(function (x) { cl.appendChild(item(x, "div", function (n, cb) { if (cb) n.appendChild(cb); n.appendChild(x.f ? icoF(16) : icoP(15)); n.appendChild(el("span", { "class": "nmx", text: x.f ? x.f.name : x.i.name })); })); });
          list.appendChild(cl);
        } else if (m === "content") {
          var ct = el("div", { "class": "plib-content" });
          rows.forEach(function (x) {
            ct.appendChild(item(x, "div", function (n, cb) {
              if (cb) n.appendChild(cb);
              n.appendChild(x.f ? icoF(30) : icoP(28));
              n.appendChild(el("div", { "class": "tx" }, [el("div", { "class": "nmx", text: x.f ? x.f.name : x.i.name }), el("div", { "class": "rp", text: sub(x) + (x.where ? " · in " + where(x.f ? x.f.parent_id : x.i.folder_id) : "") })]));
              n.appendChild(el("div", { "class": "rt" }, [x.f ? ownChip(mine(x.f), x.f.owner_name) : ownChip(x.i.owner === D.me, x.i.owner_name),
                el("div", { text: x.f ? "Created " + String(x.f.created_at || "").slice(0, 10) : x.i.missing ? "no longer saved" : "Saved " + String(x.i.saved_at || "").slice(0, 16).replace("T", " ") })]));
            }));
          });
          list.appendChild(ct);
        } else {   // xl / lg / md / sm / tiles
          var sz = { xl: 88, lg: 60, md: 40, sm: 16, tiles: 40 }[m] || 40;
          var g = el("div", { "class": "plib-grid " + m });
          rows.forEach(function (x) {
            g.appendChild(item(x, "div", function (n, cb) {
              if (cb) n.appendChild(cb);
              n.appendChild(x.f ? icoF(sz) : icoP(Math.round(sz * 0.9)));
              if (m === "tiles") n.appendChild(el("div", { "class": "tx" }, [el("div", { "class": "nmx", text: x.f ? x.f.name : x.i.name }), el("div", { "class": "rp", text: sub(x) }),
                el("div", { "class": "rp", text: x.f ? (mine(x.f) ? "Your folder" : "Owner: " + x.f.owner_name) : "Saved by " + (x.i.owner === D.me ? "you" : x.i.owner_name) })]));
              else { n.appendChild(el("span", { "class": "nmx", text: x.f ? x.f.name : x.i.name })); if (m === "xl" || m === "lg") n.appendChild(el("span", { "class": "rp", text: sub(x) })); }
            }));
          });
          list.appendChild(g);
        }
        if (allRows.length > rows.length) {
          var mb = el("button", { type: "button", "class": "btn sm", style: { margin: "8px auto 14px", display: "block" }, text: "Show more (" + (allRows.length - rows.length) + " more)" });
          mb.addEventListener("click", function () { showN += SHOWN; drawList(true); });
          list.appendChild(mb);
        }
        if (keepScroll) list.scrollTop = y;
      }
      function drawStatus() {
        M.clear(status);
        var rows = entries(), s = selected();
        status.appendChild(el("span", { text: rows.length + " item" + (rows.length === 1 ? "" : "s") }));
        if (s.length) status.appendChild(el("span", { text: s.length + " selected" }));
        status.appendChild(el("span", { "class": "sp" }));
        [["details", "density", "Details"], ["lg", "dash", "Large icons"]].forEach(function (b) {
          var x = el("button", { type: "button", "class": V.mode === b[0] ? "on" : "", title: b[2], "aria-label": b[2] }, [M.icon(b[1], 15)]);
          x.addEventListener("click", function () { V.mode = b[0]; saveV(); drawList(); drawStatus(); });
          status.appendChild(x);
        });
      }

      // ── right: Details pane / Preview pane ──
      var pvSeq = 0;
      function drawPane() {
        if (!V.pane) return;
        M.clear(pane);
        var s = selected(), x = s.length === 1 ? s[0] : null;
        if (s.length > 1) { pane.appendChild(el("div", { "class": "plib-empty", text: s.length + " items selected" })); return; }
        if (!x) {   // nothing selected: the folder itself
          var f = F(cur), nf = kids(cur).length, np = cur ? itemsIn(cur).length : 0;
          pane.appendChild(el("div", { "class": "big" }, icoF(72)));
          pane.appendChild(el("h3", { text: f ? f.name : "CENTRAL-REPORTS" }));
          pane.appendChild(el("dl", {}, [el("dt", { text: "Contains" }), el("dd", { text: nf + " folder" + (nf === 1 ? "" : "s") + ", " + np + " preset" + (np === 1 ? "" : "s") }),
            el("dt", { text: "Owner" }), el("dd", { text: f ? (mine(f) ? "You" : f.owner_name + " (" + f.owner + ")") : "Everyone - top level" }),
            el("dt", { text: "Your access" }), el("dd", { text: !f || (f.can || []).length && !VIEWER ? "You can change it" : "View only" })]));
          pane.appendChild(el("div", { "class": "muted", text: "Select a folder or preset to see its details." }));
          return;
        }
        if (x.f) {
          var n = count(x.f.id), sf = kids(x.f.id);
          pane.appendChild(el("div", { "class": "big" }, icoF(72)));
          pane.appendChild(el("h3", { text: x.f.name }));
          pane.appendChild(el("dl", {}, [el("dt", { text: "Type" }), el("dd", { text: "Folder" }), el("dt", { text: "Location" }), el("dd", { text: where(x.f.parent_id) }),
            el("dt", { text: "Contains" }), el("dd", { text: sf.length + " sub-folder" + (sf.length === 1 ? "" : "s") + ", " + n + " preset" + (n === 1 ? "" : "s") + " in all" }),
            el("dt", { text: "Owner" }), el("dd", { text: mine(x.f) ? "You" : x.f.owner_name + " (" + x.f.owner + ")" }),
            el("dt", { text: "Created" }), el("dd", { text: String(x.f.created_at || "").slice(0, 16) }),
            el("dt", { text: "Your access" }), el("dd", { text: (x.f.can || []).length && !VIEWER ? "You can change it" : "View only" })]));
          if (V.pane === "preview") {   // the folder's contents
            var lst = el("div", {});
            sf.forEach(function (k) { lst.appendChild(el("div", { style: { display: "flex", gap: "6px", alignItems: "center", padding: "2px 0" } }, [icoF(14), el("span", { text: k.name })])); });
            itemsIn(x.f.id).forEach(function (i) { lst.appendChild(el("div", { style: { display: "flex", gap: "6px", alignItems: "center", padding: "2px 0" } }, [icoP(13), el("span", { text: i.name })])); });
            if (!lst.childNodes.length) lst.appendChild(el("div", { "class": "muted", text: "Empty folder" }));
            pane.appendChild(lst);
          }
          pane.appendChild(openBtn(x));
          return;
        }
        var it = x.i;
        pane.appendChild(el("div", { "class": "big" }, icoP(64)));
        pane.appendChild(el("h3", { text: it.name }));
        pane.appendChild(el("dl", {}, [el("dt", { text: "Report" }), el("dd", { text: it.report }), el("dt", { text: "Saved by" }), el("dd", { text: it.owner === D.me ? "You" : it.owner_name + " (" + it.owner + ")" }),
          el("dt", { text: "Saved" }), el("dd", { text: it.missing ? "No longer saved" : String(it.saved_at || "").slice(0, 16).replace("T", " ") }),
          el("dt", { text: "Folder" }), el("dd", { text: where(it.folder_id) }), el("dt", { text: "Filed by" }), el("dd", { text: it.added_by === D.me ? "You" : String(it.added_by || "") }),
          el("dt", { text: "Filed on" }), el("dd", { text: String(it.added_at || "").slice(0, 16) })]));
        if (!it.missing) pane.appendChild(openBtn(x));
        if (nTabs(it) > 1 || may(it, "preset.tabs")) pane.appendChild(tabsBox(it));
        if (may(it, "preset.publish")) pane.appendChild(rlBox(it));
        if (V.pane === "preview" && !it.missing) {   // what the preset shows
          var pv = el("div", { "class": "muted", html: '<span class="spin"></span> Reading the preset…' }), my = ++pvSeq;
          pane.appendChild(pv);
          M.get(API + "/preset?api=" + encodeURIComponent(it.api) + "&owner=" + encodeURIComponent(it.owner) + "&name=" + encodeURIComponent(it.name)).then(function (r) {
            if (my !== pvSeq || !pv.isConnected) return;
            var nice = function (k) { return String(k).replace(/^_d_/, "").replace(/_/g, " "); };
            var chips = function (arr) { return el("dd", { "class": "chips" }, (arr && arr.length ? arr : ["–"]).map(function (v) { return el("span", { text: nice(v) }); })); };
            var fl = Object.keys(r.filters || {});
            var dl = el("dl", {}, [el("dt", { text: "View" }), el("dd", { text: r.view }), el("dt", { text: "Drill path" }), chips(r.levels),
              el("dt", { text: "Rows level" }), chips(r.rows_level), el("dt", { text: "Filters" }),
              el("dd", { "class": "chips" }, fl.length ? fl.map(function (k) { var v = r.filters[k] || []; return el("span", { text: nice(k) + ": " + v.slice(0, 4).join(", ") + (v.length > 4 ? " +" + (v.length - 4) : "") }); }) : [el("span", { text: "none" })]),
              el("dt", { text: "Column filters" }), el("dd", { text: String(r.col_filters || 0) }),
              el("dt", { text: "Own columns" }), el("dd", { text: r.own_columns ? r.own_columns + " columns" : "the columns everyone sees" }),
              el("dt", { text: "Sort" }), el("dd", { text: r.sort ? nice(r.sort) + (r.desc ? " (largest first)" : " (smallest first)") : "standard" })]);
            pv.replaceWith(el("div", {}, [el("h6", { text: "What it shows", style: { margin: "10px 0 0", fontSize: "11px", textTransform: "uppercase", color: "var(--muted)" } }), dl]));
          }, function (e) { if (my === pvSeq && pv.isConnected) pv.textContent = "Preview not available: " + e.message; });
        }
      }
      function openBtn(x) { var b = el("button", { type: "button", "class": "btn sm primary", style: { marginTop: "8px" } }, [M.icon("play", 14), el("span", { text: x.f ? "Open folder" : "Open preset" })]); b.addEventListener("click", function () { activate(x); }); return b; }
      function draw() { layout(); drawSide(); drawBar(); drawCmd(); drawList(); drawPane(); drawStatus(); }

      // keyboard: Enter opens, arrows move, Backspace = up a folder, Ctrl+A ticks all, Delete = delete / take out (owner)
      list.addEventListener("keydown", function (e) {
        var rows = entries(), i = rows.findIndex(function (x) { return kOf(x) === sel; });
        if (e.key === "Enter" && i >= 0) { e.preventDefault(); activate(rows[i]); }
        else if ((e.key === "ArrowDown" || e.key === "ArrowRight") && rows.length) { e.preventDefault(); sel = kOf(rows[Math.min(rows.length - 1, i + 1)]); checked = {}; drawList(true); drawPane(); drawCmd(); drawStatus(); }
        else if ((e.key === "ArrowUp" || e.key === "ArrowLeft") && rows.length) { e.preventDefault(); sel = kOf(rows[Math.max(0, i - 1)]); checked = {}; drawList(true); drawPane(); drawCmd(); drawStatus(); }
        else if (e.key === "Backspace" && cur && !q) { e.preventDefault(); go(F(cur).parent_id || null); }
        else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "a") { e.preventDefault(); rows.forEach(function (x) { checked[kOf(x)] = true; }); drawList(true); drawPane(); drawCmd(); drawStatus(); }
        else if (e.key === "Delete") { var s = selected(); if (s.length && s.every(mayDrop)) deleteMany(s); }
        else return;
        var n = list.querySelector('[data-k="' + sel + '"]'); if (n) n.scrollIntoView({ block: "nearest" });
      });
      list.addEventListener("click", function (e) { if (e.target === list || e.target.classList.contains("plib-grid") || e.target.classList.contains("plib-cols")) { sel = null; checked = {}; drawList(true); drawPane(); drawCmd(); drawStatus(); } });

      // ── changes (owner only - the server checks again) ──
      function ask(title, label, value, okLabel) {
        return new Promise(function (res) {
          var inp = el("input", { type: "text", value: value || "", maxlength: "80", "aria-label": label, style: { width: "100%" } });
          var ok = el("button", { type: "button", "class": "btn primary", text: okLabel || "OK" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
          var m = M.modal(title, [el("label", { "class": "muted small", text: label }), inp], [no, ok], { onClose: function () { res(null); } });
          function done() { var v = inp.value.replace(/\s+/g, " ").trim(); if (!v) { inp.focus(); return; } res(v); m.close(); }
          ok.addEventListener("click", done); no.addEventListener("click", function () { m.close(); });
          inp.addEventListener("keydown", function (e) { if (e.key === "Enter") done(); });
          setTimeout(function () { inp.select(); }, 0);
        });
      }
      function fail(e) { M.toast(e.message, "bad"); }
      function newFolder() {
        ask(cur ? "New sub-folder in “" + F(cur).name + "”" : "New folder", "Folder name", "", "Create").then(function (n) {
          if (!n) return;
          M.api("POST", API + "/folders", { name: n, parent_id: cur }).then(function (r) { M.toast("Folder “" + n + "” made.", "ok"); sel = "f:" + (r && r.id); load(); }, fail);
        });
      }
      function renameFolder(f) {
        ask("Rename folder", "Folder name", f.name, "Rename").then(function (n) {
          if (!n || n === f.name) return;
          M.api("PUT", API + "/folders/" + f.id, { name: n }).then(function () { M.toast("Renamed to “" + n + "”.", "ok"); load(); }, fail);
        });
      }
      function pickFolder(title, exclude, allowRoot, fits) {   // a folder that takes them, not inside the folders being moved
        return new Promise(function (res) {
          var bad = {}; (exclude || []).forEach(function (id) { (function mark(x) { bad[x] = true; kids(x).forEach(function (k) { mark(k.id); }); })(id); });
          var s = el("select", { "aria-label": "Folder", style: { width: "100%" } });
          if (allowRoot) s.appendChild(el("option", { value: "", text: "CENTRAL-REPORTS (top level)" }));
          (function walk(pid, depth) { kids(pid).forEach(function (f) { if (fits(f) && !bad[f.id]) s.appendChild(el("option", { value: f.id, text: new Array(depth + 1).join("    ") + f.name })); if (!bad[f.id]) walk(f.id, depth + 1); }); })(null, 0);
          if (!s.options.length) { M.toast("There is no other folder you may move it to.", "bad"); res(undefined); return; }
          var ok = el("button", { type: "button", "class": "btn primary", text: "Move" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
          var m = M.modal(title, [el("label", { "class": "muted small", text: "Move to" }), s], [no, ok], { onClose: function () { res(undefined); } });
          ok.addEventListener("click", function () { res(s.value); m.close(); }); no.addEventListener("click", function () { m.close(); });
        });
      }
      function moveMany(s) {
        var fs = s.filter(function (x) { return x.f; }), is = s.filter(function (x) { return x.i; });
        pickFolder(s.length === 1 ? "Move “" + (s[0].f ? s[0].f.name : s[0].i.name) + "”" : "Move " + s.length + " items", fs.map(function (x) { return x.f.id; }), !is.length && D.can_top, function (f) {
          return (!is.length || may(f, "preset.add")) && (!fs.length || may(f, "folder.create") && fs.every(function (x) { return x.f.owner === f.owner; }));
        }).then(function (to) {
          if (to === undefined || (is.length && !to)) return;
          var calls = fs.map(function (x) { return function () { return M.api("PUT", API + "/folders/" + x.f.id, { move: true, parent_id: to || null }); }; })
            .concat(is.filter(function (x) { return x.i.folder_id !== to; }).map(function (x) { return function () { return M.api("PUT", API + "/items/" + x.i.id, { parent_id: to }); }; }));
          calls.reduce(function (p, fn) { return p.then(fn); }, Promise.resolve()).then(function () { M.toast("Moved.", "ok"); checked = {}; sel = null; load(); }, function (e) { fail(e); load(); });
        });
      }
      function deleteMany(s) {
        var fs = s.filter(function (x) { return x.f; }), is = s.filter(function (x) { return x.i; });
        var n = fs.reduce(function (a, x) { return a + count(x.f.id); }, 0);
        var txt = (fs.length ? fs.length + " folder" + (fs.length === 1 ? "" : "s") + " (with " + n + " preset link" + (n === 1 ? "" : "s") + " and every sub-folder) will go from the library for everyone. " : "") +
          (is.length ? is.length + " preset" + (is.length === 1 ? "" : "s") + " will be taken out of the folder. " : "") + "The presets themselves stay with their owners.";
        // 18-Dec-2026 (Nikhil: "if I remove presets here, still visible in the Report library?" -> "ask each time"): the
        // presets going (picked, or inside the folders being deleted) that are also PUBLISHED in the Report library are
        // listed with a tick box each, to take them out there too (unticked: the Report library keeps them)
        var keys = {};
        is.forEach(function (x) { keys[x.i.api + "|" + x.i.owner + "|" + x.i.name] = true; });
        fs.forEach(function (x) { (function walk(id) { itemsIn(id).forEach(function (i) { keys[i.api + "|" + i.owner + "|" + i.name] = true; }); kids(id).forEach(function (k) { walk(k.id); }); })(x.f.id); });
        M.get(API + "/rl-all").then(function (r) { return (r.items || []).filter(function (p) { return keys[p.api + "|" + p.owner + "|" + p.name]; }); }, function () { return []; }).then(function (pubs) {
          var title = fs.length ? "Delete?" : "Take out of the folder?", boxes = [];
          var body = [el("p", { style: "margin:0", text: txt })];
          if (pubs.length) {
            body.push(el("h6", { text: "Also published in the Report library", style: { margin: "14px 0 4px", fontSize: "11px", textTransform: "uppercase", color: "var(--muted)" } }));
            body.push(el("div", { "class": "muted small", style: { marginBottom: "6px" }, text: "Tick to take them out there too. Unticked, they stay in the Report library (view only)." }));
            pubs.forEach(function (p) {
              var cb = p.can_remove ? el("input", { type: "checkbox" }) : null;
              if (cb) boxes.push({ cb: cb, p: p });
              body.push(el("label", { style: { display: "flex", gap: "8px", alignItems: "center", padding: "3px 0", cursor: cb ? "pointer" : "default" } }, [cb || el("span", { style: { width: "13px" } }),
                el("span", { text: p.title + " — " + p.path.join(" › ") + " · " + mxLabel(p.matrix) + (cb ? "" : " (published by " + (p.published_by || "someone else") + " - only they or that department's editors can take it out)") })]));
            });
          }
          var ok = el("button", { type: "button", "class": "btn danger", text: fs.length ? "Delete" : "Take out" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
          var m = M.modal(title, body, [no, ok], { wide: pubs.length > 0 });
          no.addEventListener("click", function () { m.close(); });
          ok.addEventListener("click", function () {
            m.close();
            var rl = boxes.filter(function (b) { return b.cb.checked; }).map(function (b) { return b.p; });
            var calls = fs.map(function (x) { return function () { return M.api("DELETE", API + "/folders/" + x.f.id); }; })
              .concat(is.map(function (x) { return function () { return M.api("DELETE", API + "/items/" + x.i.id); }; }))
              .concat(rl.map(function (p) { return function () { return M.api("DELETE", API + "/rl-published/" + p.id); }; }));
            calls.reduce(function (pr, fn) { return pr.then(fn); }, Promise.resolve()).then(function () {
              if (fs.some(function (x) { return x.f.id === cur || path(cur).some(function (pp) { return pp.id === x.f.id; }); })) { cur = null; M.store.set("plib.folder", null); }
              M.toast(rl.length ? "Done - also taken out of " + rl.length + " Report library folder" + (rl.length === 1 ? "" : "s") + "." : pubs.length ? "Done - the Report library keeps its copies." : "Done.", "ok");
              checked = {}; sel = null; load();
            }, function (e) { fail(e); load(); });
          });
        });
      }

      // PUBLISHED TO REPORT LIBRARY (18-Dec-2026, Nikhil): every preset published in Reports > Static reports - also
      // those in no CENTRAL-REPORTS folder - with its folder and column; change the column or take it out from here
      function tabsCell(p) {
        var n = (p.more_tabs || []).length, td = el("td", { "class": "sub", title: n ? "Tabs: " + [p.title].concat(p.more_tabs).join(" | ") : "One preset, no tabs" });
        td.appendChild(el("span", { text: n ? (n + 1) + " tabs" : "–" }));
        if (p.can_remove) {
          var b = el("button", { type: "button", "class": "btn sm ghost", style: { marginLeft: "4px" }, title: "Edit tabs" }, [M.icon("cols", 13)]);
          b.addEventListener("click", function () { var mb = document.querySelector(".modal-bg"); if (mb) mb.remove(); editTabs(p.id, p.title, { after: drawPane }); });
          td.appendChild(b);
        }
        return td;
      }

      // TABS EDITOR (18-Dec-2026, Nikhil): the published preset is the first tab; add presets of any MIS report as more
      // tabs, each with a short label (PR-PO, TRF IN, PURCHASE ...), reorder or remove them. Saved all at once.
      // 28-Dec-2026: the same editor for a preset filed in a CENTRAL-REPORTS folder (itemTabs). o: {url, note, where, seed
      // (tabs to start from), after (called once saved)}
      function itemTabs(it) {
        editItemTabs(it.id, it.name, load);
      }
      function tabsBox(it) {   // Details pane: the tabs, in order
        var b = null;
        if (may(it, "preset.tabs")) { b = el("button", { type: "button", "class": "btn sm", style: { marginTop: "6px" } }, [M.icon("cols", 14), el("span", { text: nTabs(it) > 1 ? "Edit tabs" : "Add tabs" })]); b.addEventListener("click", function () { itemTabs(it); }); }
        return el("div", { style: { marginTop: "12px" } }, [el("h6", { text: "Tabs", style: { margin: "0 0 4px", fontSize: "11px", textTransform: "uppercase", color: "var(--muted)" } }),
          nTabs(it) > 1 ? el("div", { style: { maxHeight: "40vh", overflow: "auto" } }, it.tabs.map(function (t, i) { return el("div", { style: { paddingLeft: t.sub ? "16px" : "0" }, text: (t.sub ? "– " : "") + t.label + (t.missing ? " (no longer saved)" : ""), title: t.name + " · " + t.report }); })) : el("div", { "class": "muted", text: "One preset, no tabs." }), b]);
      }
      function publishedList() {
        var q2 = el("input", { type: "search", placeholder: "Search by preset, report, department or folder…", "aria-label": "Search published presets", style: { width: "100%" } });
        var box = el("div", { "class": "plib-pick", style: { maxHeight: "60vh" } }, el("div", { "class": "plib-empty", html: '<span class="spin"></span> Reading…' }));
        var cnt = el("span", { "class": "muted small", style: { marginRight: "auto" } });
        var close = el("button", { type: "button", "class": "btn", text: "Close" });
        var m = M.modal("Report library list - every preset published to Reports › Static reports", [q2, box], [cnt, close], { wide: true });
        close.addEventListener("click", function () { m.close(); });
        var all = [];
        function paint() {
          M.clear(box); var qq = q2.value.trim().toLowerCase();
          var rows = all.filter(function (p) { return !qq || (p.title + " " + p.name + " " + p.report + " " + p.path.join(" ") + " " + p.published_by).toLowerCase().indexOf(qq) >= 0; });
          cnt.textContent = rows.length + " of " + all.length + " published";
          if (!rows.length) { box.appendChild(el("div", { "class": "plib-empty", text: all.length ? "Nothing matches." : "No preset has been published to the Report library yet." })); return; }
          var tb = el("tbody");
          box.appendChild(el("table", { "class": "plib-t" }, [el("thead", {}, el("tr", {}, ["Preset", "Report", "Department › folder", "Column", "Tabs", "Published by", ""].map(function (h) { return el("th", { text: h }); }))), tb]));
          rows.forEach(function (p) {
            var col = el("td");
            if (p.can_remove) {
              var ms = el("select", { "aria-label": "Column", style: { fontSize: "12px" } });
              if (!p.matrix) ms.appendChild(el("option", { value: "", text: "by its name" }));
              MX.forEach(function (x) { ms.appendChild(el("option", { value: x[0], text: x[1], selected: p.matrix === x[0] ? "selected" : null })); });
              ms.addEventListener("change", function () { if (!ms.value) return; M.api("PUT", API + "/rl-published/" + p.id, { matrix: ms.value }).then(function () { p.matrix = ms.value; M.toast("Now under " + mxLabel(ms.value) + ".", "ok"); }, fail); });
              col.appendChild(ms);
            } else col.textContent = mxLabel(p.matrix);
            var act = el("td", { "class": "act" });
            if (p.can_remove) {
              var x = el("button", { type: "button", title: "Take out of the Report library", "aria-label": "Take out" }, [M.icon("trash", 14)]);
              x.addEventListener("click", function () { rlTakeOut(p, function () { all = all.filter(function (y) { return y.id !== p.id; }); paint(); }); });
              act.appendChild(x);
            }
            tb.appendChild(el("tr", { "class": p.missing ? "plib-it miss" : "" }, [
              el("td", {}, el("div", { "class": "nm" }, [icoP(14), el("span", { "class": "nmx", text: p.title + (p.missing ? " (no longer saved)" : ""), title: p.name + " · saved by " + p.owner_name })])),
              el("td", { "class": "sub", text: p.report }), el("td", { "class": "sub", text: p.path.join(" › ") }), col, tabsCell(p),
              el("td", { "class": "sub", text: p.mine ? "You" : p.published_by }), act]));
          });
        }
        q2.addEventListener("input", M.debounce ? M.debounce(paint, 150) : paint);
        M.get(API + "/rl-all").then(function (r) { all = r.items || []; paint(); }, function (e) { M.clear(box).appendChild(el("div", { "class": "notice bad", text: e.message })); });
      }
      // ADD PRESETS: every preset of every explorer (yours and everyone's shared ones), by report; tick and Add
      function addPresets() {
        var f = F(cur); if (!may(f, "preset.add")) return;
        var pk = el("div", { "class": "plib-pick" }, el("div", { "class": "plib-empty", html: '<span class="spin"></span> Reading every explorer\'s presets…' }));
        var s = el("input", { type: "search", placeholder: "Search by preset, report or who saved it…", "aria-label": "Search presets", style: { width: "100%" } });
        var ok = el("button", { type: "button", "class": "btn primary", text: "Add" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
        var cnt = el("span", { "class": "muted small", style: { marginRight: "auto" } });
        var sfp = sfPanel(function (objs) {   // added: reload the list and tick them
          M.get(API + "/presets?refresh=1").then(function (r) {
            all = r.presets || [];
            objs.forEach(function (o) { var p = all.filter(function (x) { return x.api === o.api && x.owner === o.owner && x.name === o.name; })[0]; if (p && !had[key(p)]) picked[key(p)] = p; });
            s.value = ""; paint(); tally();
          });
        });
        var m = M.modal("Add presets to “" + f.name + "”", [s, sfp, pk], [cnt, no, ok], { wide: true });
        var all = [], picked = {}, had = {};
        itemsIn(f.id).forEach(function (i) { had[i.api + "|" + i.owner + "|" + i.name] = true; });
        function key(p) { return p.api + "|" + p.owner + "|" + p.name; }
        function paint() {
          M.clear(pk); var qq = s.value.trim().toLowerCase(), by = {}, order = [];
          all.forEach(function (p) {
            if (qq && (p.name + " " + p.report + " " + p.owner_name + " " + p.owner).toLowerCase().indexOf(qq) < 0) return;
            if (!by[p.report]) { by[p.report] = []; order.push(p.report); } by[p.report].push(p);
          });
          if (!order.length) pk.appendChild(el("div", { "class": "plib-empty", text: all.length ? "No preset matches." : "Nobody has saved a preset yet." }));
          order.forEach(function (rep) {
            pk.appendChild(el("h5", { text: rep + " (" + by[rep].length + ")" }));
            by[rep].forEach(function (p) {
              var k = key(p), cb = el("input", { type: "checkbox", checked: had[k] || picked[k] ? "checked" : null, disabled: had[k] ? "disabled" : null });
              cb.addEventListener("change", function () { if (cb.checked) picked[k] = p; else delete picked[k]; tally(); });
              pk.appendChild(el("label", { "class": had[k] ? "had" : "" }, [cb, el("span", { text: p.name }), ownChip(p.owner === D.me, p.owner_name),
                el("span", { "class": "muted small", text: had[k] ? "already in the folder" : String(p.saved_at || "").slice(0, 16) })]));
            });
          });
        }
        function tally() { var n = Object.keys(picked).length; cnt.textContent = n ? n + " picked" : ""; ok.disabled = !n; }
        s.addEventListener("input", M.debounce ? M.debounce(paint, 150) : paint);
        no.addEventListener("click", function () { m.close(); });
        ok.addEventListener("click", function () {
          var items = Object.keys(picked).map(function (k) { var p = picked[k]; return { api: p.api, owner: p.owner, name: p.name }; });
          if (!items.length) return;
          M.action(ok, "Adding…", function () { return M.post(API + "/folders/" + f.id + "/items", { items: items }); }).then(function (r) {
            m.close(); M.toast((r && r.added) + " preset" + ((r && r.added) === 1 ? "" : "s") + " filed in “" + f.name + "”.", "ok"); load();
          }, function () { /* toasted */ });
        });
        tally();
        M.get(API + "/presets?refresh=1").then(function (r) { all = r.presets || []; paint(); }, function (e) { M.clear(pk).appendChild(el("div", { "class": "notice bad", text: e.message })); });
      }

      // ── REPORT LIBRARY (18-Dec-2026, Nikhil: "add presets in the Static reports folders, managed from the MIS
      // workspace"): a preset is published into any Report library > Static reports folder (any department, Central or
      // custom tree). There it opens VIEW ONLY - also for people without MIS access. Server: modules/report_presets.py ──
      var RL = null;   // {trees, folders} - read once per visit
      // 18-Dec-2026 (Nikhil: "ask me also where to show - report or gap, one liner or detail"): the folder's four columns
      var MX = [["report_one", "Report · One liner"], ["report_detail", "Report · Detailed"], ["gap_one", "Gap · One liner"], ["gap_detail", "Gap · Detailed"]];
      function mxLabel(k) { var m = MX.filter(function (x) { return x[0] === k; })[0]; return m ? m[1] : "by its name"; }
      function mxGuess(name) { var gap = /GAP/i.test(name), one = /ONE\s*-?\s*LINER/i.test(name); return (gap ? "gap" : "report") + (one ? "_one" : "_detail"); }
      function rlTargets() { return RL ? Promise.resolve(RL) : M.get(API + "/rl-targets").then(function (r) { RL = r; return r; }); }
      function rlList(it) { return M.get(API + "/rl-published?api=" + encodeURIComponent(it.api) + "&owner=" + encodeURIComponent(it.owner) + "&name=" + encodeURIComponent(it.name)).then(function (r) { return r.items || []; }); }
      function rlTakeOut(p, after) {
        M.confirm("Take it out of the Report library?", "“" + p.path.join(" › ") + "” will no longer list this preset. The preset itself stays with its owner.", "Take out", true).then(function (y) {
          if (!y) return;
          M.api("DELETE", API + "/rl-published/" + p.id).then(function () { M.toast("Taken out of " + p.path.join(" › ") + ".", "ok"); after(); }, fail);
        });
      }
      function rlRows(box, it, items) {   // the folders a preset is published in, each with Take out
        M.clear(box);
        if (!items.length) { box.appendChild(el("div", { "class": "muted", text: "Not in the Report library yet." })); return; }
        items.forEach(function (p) {
          var row = el("div", { style: { display: "flex", alignItems: "center", gap: "6px", padding: "3px 0" } }, [icoF(14), el("span", { style: { flex: "1", minWidth: "0", wordBreak: "break-word" }, text: p.path.join(" › ") + (p.title && p.title !== it.name ? " (as “" + p.title + "”)" : "") + (p.can_remove ? "" : " · " + mxLabel(p.matrix)) })]);
          if (p.can_remove) {
            var ms = el("select", { "aria-label": "Column in the folder", title: "Column in the folder", style: { maxWidth: "150px", fontSize: "12px" } });
            if (!p.matrix) ms.appendChild(el("option", { value: "", text: "Column: by its name" }));
            MX.forEach(function (m) { ms.appendChild(el("option", { value: m[0], text: m[1], selected: p.matrix === m[0] ? "selected" : null })); });
            ms.addEventListener("change", function () {
              if (!ms.value) return;
              M.api("PUT", API + "/rl-published/" + p.id, { matrix: ms.value }).then(function () { p.matrix = ms.value; M.toast("Now shown under " + mxLabel(ms.value) + " in " + p.path.join(" › ") + ".", "ok"); }, fail);
            });
            row.appendChild(ms);
            var tb = el("button", { type: "button", "class": "btn sm ghost", title: "Tabs - more presets in this report", "aria-label": "Tabs" }, [M.icon("cols", 13)]);
            tb.addEventListener("click", function () { M.closePop(); var mb = document.querySelector(".modal-bg"); if (mb && mb.contains(tb)) mb.remove(); editTabs(p.id, p.title || it.name, { after: drawPane }); });
            row.appendChild(tb);
            var x = el("button", { type: "button", "class": "btn sm ghost", title: "Take out of this folder", "aria-label": "Take out of this folder" }, [M.icon("x", 13)]);
            x.addEventListener("click", function () { rlTakeOut(p, function () { rlList(it).then(function (l) { rlRows(box, it, l); }); }); });
            row.appendChild(x);
          }
          box.appendChild(row);
        });
      }
      function rlBox(it) {   // Details pane: "In the Report library"
        var box = el("div", { "class": "muted", html: '<span class="spin"></span>' });
        var pub = el("button", { type: "button", "class": "btn sm", style: { marginTop: "6px" } }, [M.icon("upload", 14), el("span", { text: "Publish to Report library" })]);
        pub.addEventListener("click", function () { publishRL(it); });
        var wrap = el("div", { style: { marginTop: "12px" } }, [el("h6", { text: "In the Report library (Static reports)", style: { margin: "0 0 4px", fontSize: "11px", textTransform: "uppercase", color: "var(--muted)" } }), box, it.missing ? null : pub]);
        rlList(it).then(function (l) { if (box.isConnected) rlRows(box, it, l); }, function (e) { box.textContent = "Could not be read: " + e.message; });
        return wrap;
      }
      function publishRL(it) {
        var tree = el("select", { "aria-label": "Department", style: { width: "100%" } }, [el("option", { value: "", text: "Loading…" })]);
        var fold = el("select", { "aria-label": "Folder", size: "10", style: { width: "100%", marginTop: "4px" } });
        var ttl = el("input", { type: "text", maxlength: "120", value: it.name, "aria-label": "Name in the Report library", style: { width: "100%" } });
        var have = el("div", { "class": "muted small", html: '<span class="spin"></span>' });
        var guess = mxGuess(it.name), mxBox = el("div", { role: "radiogroup", "aria-label": "Show as", style: { display: "grid", gridTemplateColumns: "auto 1fr 1fr", gap: "4px 14px", alignItems: "center", marginTop: "2px" } });
        [["report", "Report"], ["gap", "Gap"]].forEach(function (g) {
          mxBox.appendChild(el("b", { text: g[1], style: { fontSize: "13px" } }));
          [["one", "One liner"], ["detail", "Detailed"]].forEach(function (d) {
            var v = g[0] + "_" + d[0];
            mxBox.appendChild(el("label", { style: { display: "flex", gap: "6px", alignItems: "center", cursor: "pointer" } }, [el("input", { type: "radio", name: "plib-mx", value: v, checked: v === guess ? "checked" : null }), el("span", { text: d[1] })]));
          });
        });
        function mxVal() { var r = mxBox.querySelector("input:checked"); return r ? r.value : ""; }
        var ok = el("button", { type: "button", "class": "btn primary", text: "Publish", disabled: "disabled" }), no = el("button", { type: "button", "class": "btn", text: "Cancel" });
        var m = M.modal("Publish “" + it.name + "” to the Report library", [
          el("div", { "class": "muted small", style: { marginBottom: "8px" }, text: it.report + " · saved by " + (it.owner === D.me ? "you" : it.owner_name) + ". It shows in the folder you pick under Reports › Static reports, view only for everyone who can see that folder (MIS access not needed). It stays a link: when " + (it.owner === D.me ? "you update" : "its owner updates") + " the preset, the Report library shows the change." }),
          el("label", { "class": "muted small", text: "Department / section" }), tree,
          el("label", { "class": "muted small", style: { display: "block", marginTop: "8px" }, text: "Folder" }), fold,
          el("label", { "class": "muted small", style: { display: "block", marginTop: "8px" }, text: "Name shown in the folder" }), ttl,
          el("label", { "class": "muted small", style: { display: "block", marginTop: "10px" }, text: "Show as (the folder's columns)" }), mxBox,
          el("h6", { text: "Already published in", style: { margin: "12px 0 4px", fontSize: "11px", textTransform: "uppercase", color: "var(--muted)" } }), have], [no, ok], { wide: true });
        no.addEventListener("click", function () { m.close(); });
        var T = null;
        function paintFolders() {
          M.clear(fold); var t = tree.value, by = {};
          (T.folders || []).forEach(function (f) { if (f.tree === t) (by[f.parent_id || ""] = by[f.parent_id || ""] || []).push(f); });
          (function walk(pid, d) { (by[pid] || []).forEach(function (f) { fold.appendChild(el("option", { value: f.id, text: new Array(d + 1).join("\u00a0\u00a0\u00a0\u00a0") + f.name })); walk(f.id, d + 1); }); })("", 0);
          if (!fold.options.length) fold.appendChild(el("option", { value: "", disabled: "disabled", text: "This section has no folders yet - an administrator makes them in Reports." }));
          ok.disabled = !fold.value;
        }
        fold.addEventListener("change", function () { ok.disabled = !fold.value; });
        fold.addEventListener("dblclick", function () { if (fold.value) ok.click(); });
        tree.addEventListener("change", function () { M.store.set("plib.rltree", tree.value); paintFolders(); });
        function refreshHave() { rlList(it).then(function (l) { rlRows(have, it, l); }, function (e) { have.textContent = e.message; }); }
        rlTargets().then(function (r) {
          T = r; M.clear(tree);
          (r.trees || []).forEach(function (t) { tree.appendChild(el("option", { value: t.tree, text: t.name })); });
          var last = M.store.get("plib.rltree", null); if (last && (r.trees || []).some(function (t) { return t.tree === last; })) tree.value = last;
          paintFolders();
        }, function (e) { M.clear(tree); tree.appendChild(el("option", { value: "", text: "Could not load: " + e.message })); });
        refreshHave();
        ok.addEventListener("click", function () {
          if (!fold.value) return;
          var where = tree.options[tree.selectedIndex].text + " › " + fold.options[fold.selectedIndex].text.trim();
          M.action(ok, "Publishing…", function () { return M.post(API + "/rl-publish", { api: it.api, owner: it.owner, name: it.name, folder_id: fold.value, title: ttl.value.trim() || null, matrix: mxVal() }); }).then(function (res) {
            M.toast("Published in Reports › Static reports › " + where + " under " + mxLabel(mxVal()) + " - view only there.", "ok"); refreshHave(); drawPane();
            // 18-Dec-2026 (Nikhil): "with this report, do you want to add more presets?" - yes: they show as tabs (PR-PO | TRF IN | ...)
            var shown = ttl.value.trim() || it.name;
            if (nTabs(it) > 1) {   // 28-Dec-2026: it already has tabs in CENTRAL-REPORTS - offer the same ones there
              M.confirm("Show the same tabs in the Report library?", "In CENTRAL-REPORTS “" + it.name + "” has " + nTabs(it) + " tabs: " + it.tabs.map(function (t) { return t.label; }).join(" | ") + ". They open next, ready to save for the Report library.", "Yes, same tabs").then(function (y) {
                if (y && res && res.id) { m.close(); editTabs(res.id, shown, { seed: it.tabs, after: drawPane }); }
              });
              return;
            }
            M.confirm("Add more presets to this report?", "“" + shown + "” can show more presets as tabs, like PR-PO | TRF IN | PURCHASE - one entry in " + where + ", a tab per preset. Presets of any MIS report can be added.", "Yes, add tabs").then(function (y) {
              if (y && res && res.id) { m.close(); editTabs(res.id, shown, { after: drawPane }); }
            });
          }, function () { /* toasted */ });
        });
      }
      find.addEventListener("input", M.debounce ? M.debounce(function () { q = find.value.trim(); sel = null; checked = {}; drawList(); drawCmd(); drawStatus(); drawPane(); }, 150) : function () { q = find.value.trim(); drawList(); });
      refB.addEventListener("click", function () { load(); });
      layout();
      list.appendChild(el("div", { "class": "plib-empty", html: '<span class="spin"></span> Loading…' }));
      return load();
    }
  });
})();
