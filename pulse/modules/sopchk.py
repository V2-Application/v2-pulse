"""Excel-style report packs in Retail Operations: a workbook as it is, one page per pack with a tab per sheet.

  SOP     /sop-checklist   SOP-CHECKLIST-PAN-INDIA-<MON>-<YYYY>.xlsb      sopchk_spec.json   PULSE.SOPX_<KEY>   (load_sop_xlsb.py)
  YES-NO  /yes-no          STORE WISE YN\\<MON>\\<DD> (5 workbooks)       yesno_spec.json    PULSE.YNX_<KEY>    (load_yn_xlsb.py)
  GND     /gnd-tracker     PAN INDIA SSN WISE GND <DD-MM-YYYY> NEW.xlsx  gnd_spec.json      PULSE.GNDX_<KEY>   (load_gnd_xlsx.py)

One liner sheets (zone / region / cluster / store-wise) and Detailed sheets (the checklists). Every sheet keeps its own column names and
its grouped headers (group > sub-group > column, merged as in Excel), read from the pack's spec. The data is a snapshot of the workbook:
reload it with the loader. Store sheets are limited to the caller's stores. Each sheet is also a link report in its folder, filed in the
library matrix as One liner / Detailed. Gate: reports.view.

Small sheets are read from Snowflake ONCE per sheet and store scope (cached here and in the gateway) and paged / searched / filtered in
memory; sheets over BIG rows (the 100k-750k row FM / LOBM checklists) are paged, searched and filtered in Snowflake, one query per page."""
import copy
import csv
import hashlib
import io
import json
import os
import re
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from ..data import gateway
from . import hierfilter
from ..iam.context import Ctx
from ..web import require

VIEW = require("reports.view")
DB = "V2RETAIL.PULSE."
TREE_CODE = "RETAIL_OPS"
PAGE_ROWS = 200
CACHE_SECONDS = 1800
MAX_ROWS = 60000        # whole-sheet reads; larger sheets go through the BIG path
BIG = 50000
EXPORT_ROWS = 300000   # rows in one export (sheets whose spec has "export": true); filter first for more
RATE_PER_HOUR = 900     # live Snowflake reads per user per hour, as Gap Reports
MAX_VALUES = 2000       # values listed in a column filter
TOTAL_LABELS = ("TOTAL", "TTL")
# Retail Ops report packs whose rows follow the retail app's org hierarchy: a scoped user (zone / cluster head, store) sees only
# their own stores / clusters / zones / territories on every sheet, totals recomputed (2026-12-03)
HIER_PACKS = ("sopchk", "yn", "gnd", "opsd", "lart", "prodx", "stfx", "vvx", "vvm", "eyn", "hrd")
META_SECONDS = 600      # how often a Snowflake-built pack re-reads its report date / build time


def _load_spec(name):
    with open(os.path.join(os.path.dirname(__file__), name), encoding="utf-8") as fh:
        return json.load(fh)


# 2026-12-07 GAP REPORTS (user: gap reports of all Retail Ops reports in GAP REPORTS): a report's gap sheet = one of its own sheets
# filtered to the rows that miss (same columns and headers, live, login scope as usual; TOTAL rows dropped, the page's SUB TOTAL and
# STORE / CLUSTER / ZONE view work on the gap rows). Library: Retail Operations > GAP REPORTS > <folder>, matrix Gap one liner / detailed.
# pack code -> (folder under GAP REPORTS, [(sheet key, tab label, title, gap condition over the view's C-columns)]). Percentages are
# stored as fractions (1 = 100 %); a blank % (no budget) is not a gap.
def _gn(c):
    return "try_to_double(to_varchar(%s))" % c


def _below(*cs):
    return " or ".join("%s < 1" % _gn(c) for c in cs)


GAPS = {
    "sopchk": ("SOP CHECKLIST", [
        ("STORE", "GAP - STORE WISE", "SOP Gap - stores below 100% checklist completion (TD or MTD)", _below("C012", "C015"))]),
    "yn": ("YES NO", [
        ("ALL_STORE", "GAP - ALL YN", "Yes/No Gap - stores below 100% completion, all roles (TD or MTD)", _below("C010", "C013")),
        ("SM_STORE", "GAP - SM YN", "SM Yes/No Gap - stores below 100% completion (TD or MTD)", _below("C011", "C014")),
        ("ASM_STORE", "GAP - ASM YN", "ASM Yes/No Gap - stores below 100% completion (TD or MTD)", _below("C011", "C014")),
        ("FM_STORE", "GAP - FM YN", "FM Yes/No Gap - stores below 100% completion (TD or MTD)", _below("C012", "C015")),
        ("LOBM_STORE", "GAP - LOBM YN", "LOBM Yes/No Gap - stores below 100% completion (TD or MTD)", _below("C012", "C015"))]),
    "gnd": ("GND TRACKER", [
        ("STORE", "GAP - STORE WISE", "GND Gap - stores below 100% gondola compliance (TTL GND ACT vs BGT)", _below("C014")),
        ("GONDOLA", "GAP - GONDOLA", "GND Gap - gondola lines with TOTAL GAP (ACT differs from BGT)", "%s <> 0" % _gn("C022"))]),
    "lart": ("L-ART TAGGING", [
        ("STORE", "GAP - STORE WISE", "L-ART Gap - stores below 100% tagging (TD or MTD)", _below("C012", "C015")),
        ("RAW", "GAP - INCORRECT I-ROD", "L-ART Gap - tagging lines with INCORRECT I-ROD", "upper(to_varchar(C013)) = 'INCORRECT'")]),
    "stfx": ("ST FLR FIX DETAILS", [
        ("ST", "GAP - STORE WISE", "ST FLR FIX Gap - stores with ACT fixtures below BGT (TTL FIX)", "%s < %s" % (_gn("C025"), _gn("C010"))),
        ("FLR", "GAP - FLOOR WISE", "ST FLR FIX Gap - store floors with ACT fixtures below BGT (TTL FIX)", "%s < %s" % (_gn("C027"), _gn("C012")))]),
    "vvx": ("VV ARTICLE", [
        ("ST", "GAP - STORE WISE", "VV Article Gap - stores below 100% working vs BGT (TD or MTD)", _below("C022", "C025")),
        ("SUMMARY", "GAP - NOT APPROVED", "VV Article Gap - actions pending or rejected by CM", "lower(to_varchar(C022)) <> 'approved'")]),
    "vvm": ("VV MAJ CAT", [
        ("ST", "GAP - STORE WISE", "VV Maj Cat Gap - stores below 100% working vs BGT (TD or MTD)", _below("C019", "C022")),
        ("SUMMARY", "GAP - NOT APPROVED", "VV Maj Cat Gap - actions pending or rejected", "lower(to_varchar(C010)) <> 'approved'")]),
    "eyn": ("EMP WISE YN", [
        ("ST", "GAP - STORE WISE", "Emp Wise Yes/No Gap - stores below 100% compliance (T-1D or MTD)", _below("C010", "C012")),
        ("EMP", "GAP - EMP WISE", "Emp Wise Yes/No Gap - employees below 100% MTD compliance", _below("C026"))]),
    "hrd": ("HR DASHBOARD", [
        ("DASH", "GAP - STORE WISE", "HR Gap - stores with vacant seats or a uniform BGT vs ACT difference",
         "%s > 0 or %s <> 0" % (_gn("C020"), _gn("C008")))]),
}


# 2026-12-11 (user): GAP REMARKS - a last column on these gap sheets, written by the system: why the row is in the gap
# (which rule it fails and who / what caused it). (pack code, sheet key) -> Pack method that returns {store: remark}.
# (Replaces the typed ACTUAL REMARKS of earlier the same day - user: "i want system generated gap remarks".)
REMARK_SHEETS = {("eyn", "GAP_ST"): "_eyn_gap_why"}
REMARK_NAMES = 6        # employees named per role in a remark (the rest as "+N more")


def _add_gaps(pack):
    """The pack's gap sheets (GAPS), appended to its spec after its own sheets; folder group "GAP"."""
    g = GAPS.get(pack.code)
    if not g:
        return
    pack.folders = dict({"GAP": "/GAP REPORTS/" + g[0]}, **pack.folders)   # a pack's own GAP folder wins (stfx: Retail Support > REPORT FORMATS > GAP RPT)
    base = {s["key"]: s for s in pack.spec["sheets"]}
    for key, label, title, cond in g[1]:
        b = base.get(key)
        if not b or ("GAP_" + key) in base:
            continue
        s = copy.deepcopy(b)
        s.update(key="GAP_" + key, sheet=label, title=title, group="GAP", folder="GAP", matrix="gap", gap=cond)
        if (pack.code, s["key"]) in REMARK_SHEETS and s.get("store_col"):
            st = next(i for i, c in enumerate(s["columns"]) if c["col"] == s["store_col"])
            s["columns"].append({"col": "GAP_REMARKS", "groups": ["GAP REMARKS"], "name": "WHY IN GAP", "fmt": "text", "remark": True, "st": st})
        pack.spec["sheets"].append(s)


def _merge_folder(cur, tree, src, dst):
    """Folder src folded into dst (same tree): its reports (no duplicates), then its sub-folders (same-named ones merged in
    turn, the rest moved with their whole subtree); src is archived. Nothing is lost: every report link ends up under dst."""
    cur.execute("delete from nav.item i using nav.item k where i.folder_id = %s and k.folder_id = %s and k.report_id = i.report_id",
                (src["id"], dst["id"]))
    cur.execute("update nav.item set folder_id = %s where folder_id = %s", (dst["id"], src["id"]))
    cur.execute("select id, name, path from nav.folder where parent_id = %s and not is_archived", (src["id"],))
    for c in cur.fetchall():
        cur.execute("select id, name, path from nav.folder where parent_id = %s and lower(name) = lower(%s) and not is_archived",
                    (dst["id"], c["name"]))
        same = cur.fetchone()
        if same:
            _merge_folder(cur, tree, c, same)
            continue
        new = dst["path"] + str(c["id"]) + "/"
        cur.execute("update nav.folder set parent_id = %s where id = %s", (dst["id"], c["id"]))
        cur.execute("update nav.folder set path = %s || substr(path, %s) where tree = %s and section = 'reports' and path like %s",
                    (new, len(c["path"]) + 1, tree, c["path"] + "%"))
    cur.execute("update nav.folder set is_archived = true where id = %s", (src["id"],))


def _rename_top(cur, tree, old, new):
    """Top-level folder old becomes new: renamed when new does not exist yet, otherwise folded into it (_merge_folder)."""
    q = ("select id, name, path from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
         " and not is_archived order by created_at")
    cur.execute(q, (tree, old))
    for src in cur.fetchall():
        cur.execute(q, (tree, new))
        dst = cur.fetchone()
        if dst:
            _merge_folder(cur, tree, src, dst)
        else:
            cur.execute("update nav.folder set name = %s where id = %s", (new, src["id"]))


class Pack:
    def __init__(self, code, api, page, spec_file, folders, drop, tag, tree=TREE_CODE, new_folders=False, owner=None, retire=(), top=(), move=None, exclusive=False,
                 rename=None):
        self.code, self.page, self.tag = code, page, tag
        self.tree, self.new_folders = tree, new_folders   # department code or "central"; new_folders = create missing folders
        self.owner = owner or (tree if tree != "central" else TREE_CODE)
        self.spec = spec_file if isinstance(spec_file, dict) else _load_spec(spec_file)   # a dict: a spec built in code (rs_manpower.py)
        self.by_key = {s["key"]: s for s in self.spec["sheets"]}
        self.folders = folders          # sheet group -> library folder name ("" = every sheet)
        self.drop = drop                # report codes taken out of those folders (they stay in the catalog)
        self.top = top                  # top-level folders of the tree, created when missing and kept in this order
        self.move = move or {}          # existing folder name -> top folder it is moved under (with its sub-folders and reports)
        self.retire = retire            # "Parent/Child" folders to archive (emptied first), e.g. a folder this pack used to create
        self.exclusive = exclusive      # True: this pack's reports are listed ONLY in its own folders (links elsewhere removed)
        self.rename = rename or {}      # old top folder -> new top folder (renamed, or folded in when the new one exists), in order
        _add_gaps(self)                # GAP REPORTS sheets (GAPS)
        self.by_key = {s["key"]: s for s in self.spec["sheets"]}
        self.router = APIRouter(prefix=api)
        self._routes()

    def sheet(self, key):
        s = self.by_key.get(key)
        if not s:
            raise HTTPException(404, "No such sheet.")
        return s

    def _routes(self):
        r = self.router

        @r.get("")
        def sheets(d: str = "", ctx: Ctx = Depends(VIEW)):
            d = self._asof(d)
            rep, loaded = self._meta(ctx.user_id, d)
            return dict({"source": self.spec["source"], "loaded_at": loaded, "report": rep, "date": d or "", "dates": self._dates(ctx.user_id),
                    "xlsx": bool(self.spec.get("xlsx")), "hier": self.tree == TREE_CODE or self.code in HIER_PACKS, "sheets": [dict({k: s.get(k, "") for k in ("key", "sheet", "kind", "title", "rows", "group", "export", "click", "qhdr", "tabof", "sub", "drill")}, levels=self._levels(s),
                                    place=_finest(s))
                               for s in self.spec["sheets"] if not s.get("hidden")]}, **self._extra(ctx, d))

        @r.get("/export-book")
        def export_book(q: str = "", d: str = "", lvl: str = "", st: str = "", h: str = "", ctx: Ctx = Depends(VIEW)):
            """Every exportable sheet in one .xlsx workbook (packs whose spec has "xlsx", e.g. ST FLR FIX: both sheets, in the Excel's
            order). st = {sheet key: {"f": filters, "sort": "col:a|d", "h": [hidden], "w": {col: px}, "g": {group: 1 folded / 0 open},
            "fz": frozen column, "ug": the user's own column groups [[key, first, last]], "rm": Excel groups the user ungrouped}} as each sheet was left on the page; the search and the zone / region / cluster view apply to all."""
            if not self.spec.get("xlsx"):
                raise HTTPException(404, "This report has no workbook export.")
            d = self._asof(d)
            try:
                state = json.loads(st) if st else {}
                state = state if isinstance(state, dict) else {}
            except ValueError:
                state = {}
            from openpyxl import Workbook
            wb = Workbook()
            wb.remove(wb.active)
            for s in self.spec["sheets"]:
                if not s.get("export") or s.get("book") is False:   # "book": false = its own Export only (EBIDTA GL-WISE)
                    continue
                o = state.get(s["key"]) if isinstance(state.get(s["key"]), dict) else {}
                cols, keep, rows = self._export_rows(s, s["key"], ctx, q, json.dumps(o["f"]) if o.get("f") else "", str(o.get("sort") or ""), d, lvl, h)
                _xlsx_sheet(wb.create_sheet(), self.spec, s, cols, keep, rows, o.get("h"), o.get("w"), o.get("g"), o.get("fz"), o.get("ug"), o.get("rm"))
            out = io.BytesIO()
            wb.save(out)
            name = "%s %s.xlsx" % (self.tag, d or _fname(self._meta(ctx.user_id)[0]))
            return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": 'attachment; filename="%s"' % name.strip().replace('"', "")})

        @r.get("/{key}/export")
        def export(key: str, q: str = "", f: str = "", sort: str = "", d: str = "", lvl: str = "", h: str = "", nz: int = -1, ctx: Ctx = Depends(VIEW)):
            """The sheet as a CSV for Excel, with the page's search, column filters and sort applied (up to EXPORT_ROWS rows).
            Only sheets whose spec has "export": true."""
            s, d = self.sheet(key), self._asof(d)
            if not s.get("export"):
                raise HTTPException(404, "This sheet has no export.")
            cols, keep, rows = self._export_rows(s, key, ctx, q, f, sort, d, lvl, h)
            rows = _nonzero(s, rows, nz)
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow([" - ".join(list(cols[i].get("groups") or []) + [cols[i]["name"].replace(chr(10), " ")]) for i in keep])
            w.writerows([["" if r[i] is None else _csv_safe(r[i]) for i in keep] for r in rows])   # 08-Dec-2026 security: CSV formula injection
            name = "%s %s %s.csv" % (self.tag, s["sheet"], d or _fname(self._meta(ctx.user_id)[0]))
            return Response(chr(0xFEFF) + buf.getvalue(), media_type="text/csv; charset=utf-8",
                            headers={"Content-Disposition": 'attachment; filename="%s"' % name.strip().replace('"', "")})

        @r.get("/{key}/values")
        def values(key: str, col: int, q: str = "", f: str = "", d: str = "", vs: str = "", h: str = "", ctx: Ctx = Depends(VIEW)):
            """The values of one column (for its filter list), given the search and the OTHER columns' filters, with row counts.
            vs = the text typed in the filter's own search box: only values containing it (any case), so a value past the first
            MAX_VALUES can still be found (2026-12-11 user: EMP-CD search found only the first 2000 E-codes)."""
            s, d = self.sheet(key), self._asof(d)
            if not 0 <= col < len(s["columns"]):
                raise HTTPException(422, "No such column.")
            flt = _filters(f, len(s["columns"]))
            vs = vs.strip().lower()[:80]
            pick = hierfilter.parse(h)
            if s["rows"] > BIG:
                counts = self._sql_values(s, key, ctx, q, flt, col, d, vs, pick)
            else:
                counts = {}
                for row in _hcut(s, _apply(s, self._data(s, key, ctx, d), q, flt, skip=col), pick)[0]:
                    v = "" if row[col] is None else str(row[col])
                    if vs and vs not in v.lower():
                        continue
                    counts[v] = counts.get(v, 0) + 1
            vals = sorted(counts, key=_order(s["columns"][col]["fmt"] in ("num", "pct")))
            return {"col": col, "values": [[v, counts[v]] for v in vals[:MAX_VALUES]], "more": len(vals) > MAX_VALUES}

        @r.get("/{key}")
        def sheet(key: str, request: Request, q: str = "", f: str = "", offset: int = 0, sort: str = "", d: str = "", lvl: str = "",
                  h: str = "", n: int = 0, nz: int = -1, ctx: Ctx = Depends(VIEW)):
            s, d = self.sheet(key), self._asof(d)
            offset = max(0, offset)
            flt = _filters(f, len(s["columns"]))
            srt, sub = _sort(sort, len(s["columns"])), None
            lv = (lvl or "").upper()
            lv = lv if lv in LEVELS and self._levels(s) else ""
            cols, hide = _level_cols(s, lv) if lv else (self._columns(s, d, ctx.user_id), [])
            hide = sorted(set(hide) | set(_hidden(s)))   # + columns the spec hides (e.g. RM NAME while the app's Region layer is off)
            pick, hnote = hierfilter.parse(h), ""
            if s["rows"] > BIG:
                rows, total, hnote = self._sql_page(s, key, ctx, q, flt, offset, srt, d, pick)
            else:
                data, hnote = _hcut(s, _apply(s, self._data(s, key, ctx, d), q, flt), pick)
                data = _nonzero(s, data, nz)
                sub = _subtotal(s, data) if (s["kind"] == "one" or s.get("sub")) and not s.get("nosub") else None   # of the filtered stores, at every level ("nosub": a Retail Support SUMMARY tab, 16-Dec-2026)
                if lv:
                    data = _rollup(s, data, lv)
                    if sub:
                        sub = _label_total(s, sub, hide)
                if srt:   # Excel's Sort A to Z / Z to A: the TOTAL / TTL rows stay on top, blanks last either way
                    col, desc = srt
                    tot = [r for r in data if _is_total(r)]
                    body = [r for r in data if not _is_total(r)]
                    full = [r for r in body if r[col] not in (None, "")]
                    full.sort(key=lambda r: _order(True)(str(r[col])), reverse=desc)
                    data = tot + full + [r for r in body if r[col] in (None, "")]
                size = max(PAGE_ROWS, min(n, 2500))   # n: a bigger page, for a one liner that recounts its cards from the filtered rows (31-Dec-2026)
                rows, total = data[offset:offset + size], len(data)
            rows, sub = _show_total_label(s, rows, hide), (_show_total_label(s, [sub], hide)[0] if sub else sub)
            return {"key": key, "sheet": s["sheet"], "title": s["title"], "kind": s["kind"], "depth": s["depth"], "columns": cols,
                    "rows": rows, "total": total, "offset": offset, "page_rows": PAGE_ROWS, "level": lv, "hide": hide,
                    "source": self.spec["source"], "loaded_at": self._meta(ctx.user_id, d)[1], "date": d or "",
                    "subtotal": sub if s["rows"] <= BIG else None, "h": h if pick else "", "hnote": hnote}

    def _export_rows(self, s, key, ctx, q, f, sort, d, lvl, h=""):
        """An export's columns, the column indexes it keeps and its rows: the page's search, column filters, sort and level view applied."""
        flt, srt, pick = _filters(f, len(s["columns"])), _sort(sort, len(s["columns"])), hierfilter.parse(h)
        if s["rows"] > BIG:
            binds = {}
            where, parts = self._where(s, ctx, q, flt, binds, d=d, pick=pick)
            order = "ROW_NO"
            if srt:
                c, dd = s["columns"][srt[0]]["col"], " desc" if srt[1] else ""
                order = "nullif(%s, '') is null, try_to_double(%s)%s nulls last, lower(%s)%s, ROW_NO" % (c, c, dd, c, dd)
            sql = "select %s from %s %s order by %s limit %d" % (", ".join(c["col"] for c in s["columns"]), self._src(s, d),
                                                                ("where " + " and ".join(where)) if where else "", order, EXPORT_ROWS)
            names, raw = self._run(key, sql, binds, [key, "export", list(srt or [])] + parts, EXPORT_ROWS, ctx.user_id)
            idx = [names.index(c["col"]) for c in s["columns"]] if raw else []
            rows = [[r[i] for i in idx] for r in raw]
        else:
            rows = _hcut(s, _apply(s, self._data(s, key, ctx, d), q, flt), pick)[0][:EXPORT_ROWS]
        cols, keep = self._columns(s, d, ctx.user_id), [i for i in range(len(s["columns"])) if i not in _hidden(s)]
        lv = (lvl or "").upper()
        if lv in LEVELS and self._levels(s):   # the zone / region / cluster view: its label columns and the measures
            cols, hide = _level_cols(s, lv)
            rows = _rollup(s, rows, lv)
            keep = [i for i in keep if i not in hide]
        rows = _show_total_label(s, rows, [i for i in range(len(cols)) if i not in keep])
        return cols, keep, rows

    def _columns(self, s, d, uid):
        """The sheet's columns as shown (a pack whose headings change with each file, e.g. DAY-WISE RXL in dwrxlx.py, overrides this)."""
        return s["columns"]

    def _extra(self, ctx, d):
        """More keys of the sheet list (dwrxlx.py: upload allowed, the sheet opened first, filters it opens with)."""
        return {}

    def _levels(self, s):
        """A Retail Ops store-wise one liner (one row per store, with ZONE / REGION / CLUSTER columns) whose pack has no zone-wise
        sheet of its own (OPS Dashboard, Yes-No SM / ASM / FM / LOBM): the page offers View STORE / CLUSTER / REGION / ZONE, rolled up here."""
        if self.tree != TREE_CODE or s["kind"] != "one" or not s.get("store_col") or s["rows"] > BIG or "ZONE" not in _hier(s):
            return False
        return not any(o is not s and (o.get("group") or "") == (s.get("group") or "") and o["key"].upper().endswith("ZONE")
                       for o in self.spec["sheets"])

    # ---- Snowflake
    def _scope(self, s, ctx, binds, d=None, totals=False):
        """Store scope + the report date: a picked date reads the dated copy <table>_H (AS_OF = that date).
        totals=True (whole-sheet reads): the TOTAL rows come too, to be recomputed over the user's rows (_scoped)."""
        where, key = self._scope_sites(s, ctx, binds, totals)
        if s.get("gap"):   # a GAP REPORTS sheet: only the rows that miss, never the TOTAL rows (blank store)
            sc = s.get("store_col")
            where = where + ["(%s)" % s["gap"]] + (["nullif(trim(to_varchar(%s)), '') is not null" % sc] if sc else [])
        if d:
            binds["asof"] = d
            where, key = where + ["AS_OF = %(asof)s"], key + [d]
        return where, key

    def _src(self, s, d):
        t = "%s%s%s" % (DB, s["table"], "_H" if d else "")
        if s.get("terr_roll"):
            return _terr_roll(t, d, self.spec)
        if s.get("hier_join"):
            return _hier_join(t, s, self.spec)
        if s.get("ydfill"):   # EMP WISE: YD STATUS filled from that day's attendance when the build left it blank
            return _eyn_emp_filled(t, d)
        if s.get("yd"):   # 2026-12-21 user: YD STATUS (attendance) on the designation sheets too, from EMP WISE by EMP-CD (same report date)
            e = _eyn_emp_filled("%sEYN_EMP%s" % (DB, "_H" if d else ""), d)
            on = " and y.AS_OF = t.AS_OF" if d else ""
            return ("(select t.*, y.YDS from %s t left join (select C009 YEC%s, any_value(C013) YDS from %s where nullif(C009, '') is not null"
                    " group by C009%s) y on y.YEC = t.C009%s) t" % (t, ", AS_OF" if d else "", e, ", AS_OF" if d else "", on))
        return t

    def _asof(self, d):
        """A picked report date (YYYY-MM-DD) for a pack built in Snowflake; None = the latest build."""
        d = (d or "").strip()
        if not d or not self.spec.get("meta_table"):
            return None
        try:
            time.strptime(d, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(422, "Bad date.")
        return d

    def _dates(self, uid):
        """Report dates that have a dated copy, newest first (the date picker's choices)."""
        mt = self.spec.get("meta_table")
        if not mt:
            return []
        names, raw = self._run("dates", "select to_varchar(AS_OF, 'YYYY-MM-DD') D from %s%s_H order by 1 desc" % (DB, mt), {},
                               [int(time.time() // META_SECONDS)], 400, uid)
        return [r[0] for r in raw]

    def _scope_sites(self, s, ctx, binds, totals=False):
        """The user's rows (2026-12-03: by the retail app's org hierarchy, which the V2Pulse login scope is built from):
        a store-wise sheet -> its stores; a Retail Ops TERRITORY / ZONE / CLUSTER wise sheet -> the territories / zones / clusters
        whose stores are ALL in the user's scope (a zone head sees their zone and its clusters, not the rest of the territory);
        a Retail Ops sheet with neither (company-wide, e.g. ACTIVITY WISE) -> nothing for a scoped user."""
        hc = None if s.get("store_col") else self._scope_col(s)
        if not s.get("store_col") and (hc is None and self.code not in HIER_PACKS):
            return [], []
        if ctx.scope.all or not ctx.store_count:   # head-office / DC user with page access but no stores: all stores
            return [], ["ALL"]
        sites = sorted(ctx.scope.sites or [])
        if s.get("store_col"):
            col, vals, tag = s["store_col"], sites, "S"
        elif hc is None:
            return ["1=0"], ["NONE"]
        else:
            col, lv = s["columns"][hc[0]]["col"], hc[1]
            vals, tag = sorted(self._allowed(ctx, lv)), "H" + lv
        for i, v in enumerate(vals):
            binds["site%d" % i] = v
        cond = "%s in (%s)" % (col, ", ".join("%%(site%d)s" % i for i in range(len(vals)))) if vals else "1=0"
        totals = bool(totals) and self.code in HIER_PACKS
        if totals:   # TOTAL rows have the scope column blank
            cond = "(%s or nullif(trim(%s), '') is null)" % (cond, col)
        return [cond], [tag, sites or "NONE", totals]

    def _scope_col(self, s):
        """(column index, level) of a Retail Ops sheet's finest shown hierarchy column: CLUSTER, else ZONE, else TERRITORY."""
        if self.code not in HIER_PACKS:
            return None
        found = {}
        for i, c in enumerate(s["columns"]):
            if c.get("omit"):
                continue
            g = [str(x).strip().upper() for x in (c.get("groups") or [])]
            if g and g[0] not in ("HIERARCHY", "ZONE", "TERRITORY", "CLUSTER", "STORE"):
                continue
            n = " ".join(str(c["name"]).split()).upper()
            lv = "CLUSTER" if n in ("CLUSTER", "CL") else n if n in ("ZONE", "TERRITORY") else None
            if lv and lv not in found:
                found[lv] = i
        for lv in ("CLUSTER", "ZONE", "TERRITORY"):
            if lv in found:
                return found[lv], lv
        return None

    _HMAP = {}   # hour -> {level: {code: set(stores)}} from PULSE.V_STORE_HIERARCHY (the app's hierarchy; the login scope's source)

    def _allowed(self, ctx, lv):
        """The territory / zone / cluster codes all of whose stores are in the user's scope."""
        hr = int(time.time() // 3600)
        m = Pack._HMAP.get(hr)
        if m is None:
            raw, names = None, []
            for sql in ("select STORE_CODE, TERRITORY_CODE, ZONE_CODE, CLUSTER_CODE from %sV_STORE_HIERARCHY" % DB,
                        "select STORE_CODE, null as TERRITORY_CODE, ZONE_CODE, CLUSTER_CODE from %sV_STORE_HIERARCHY" % DB):
                try:
                    names, raw = self._run("hier", sql, {}, [hr], 5000, ctx.user_id)
                    break
                except HTTPException:
                    raw = None
            m = {"TERRITORY": {}, "ZONE": {}, "CLUSTER": {}}
            for r in raw or []:
                st = str(r[0] or "").strip().upper()
                for k, v in zip(("TERRITORY", "ZONE", "CLUSTER"), r[1:4]):
                    v = str(v or "").strip()
                    if st and v:
                        m[k].setdefault(v, set()).add(st)
            Pack._HMAP.clear()
            Pack._HMAP[hr] = m
        sites = {str(x).strip().upper() for x in (ctx.scope.sites or [])}
        return {code for code, sts in m.get(lv, {}).items() if sts <= sites}

    def _scoped(self, s, ctx, rows, ckey):
        """Whole-sheet read of a scoped user: the TOTAL rows recomputed over the user's own rows (never the company figure)."""
        if not ckey or ckey[0] in ("ALL", "NONE") or not isinstance(ckey[0], str) or len(ckey) < 3 or not ckey[2]:
            return rows
        tot = [r for r in rows if _is_total(r)]
        i = _store_idx(s) if ckey[0] == "S" else (self._scope_col(s) or (None,))[0]
        body = [r for r in rows if not _is_total(r) and (i is None or str(r[i] or "").strip() != "")]
        if not tot or not body:   # no rows of the user's own: no TOTAL either
            return body
        sub = _subtotal(s, body, every=True)
        out = []
        for t in tot:
            t = list(t)
            for i, c in enumerate(s["columns"]):
                if i and c["fmt"] in ("num", "pct") and not _no_sum(c):
                    t[i] = sub[i] if body else None
            out.append(t)
        return out + body

    def _run(self, key, sql, binds, parts, max_rows, uid):
        parts = list(parts) + [self._meta(uid)[1] if key not in ("meta", "dates") else "", hashlib.sha1(sql.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]]   # 08-Dec-2026 security: cache key only
        try:
            res = gateway.run_sql("%s:%s" % (self.code, key), sql, binds, parts, uid, cache_seconds=CACHE_SECONDS,
                                  max_rows=max_rows, bucket="bi", limit=RATE_PER_HOUR)
        except gateway.GatewayError as e:
            raise HTTPException(e.status, str(e)) from e
        names = [str(c).upper() for c in res["columns"]]
        return names, res["rows"]

    def _meta(self, uid, d=None):
        """(report date block, loaded at). A pack built in Snowflake from the retail app (spec "meta_table", e.g. Yes-No) reads them
        from that table, rebuilt every night; the time it was built also keys the caches, so a rebuild shows at once. Excel-snapshot
        packs keep the spec's."""
        mt = self.spec.get("meta_table")
        if not mt:
            return self.spec.get("report") or {}, self.spec["loaded_at"]
        hit = Pack._MEM.get(("meta", self.code, d))
        if hit and time.time() - hit[0] < META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(AS_OF, 'DD-Mon-YYYY') TD, dayname(AS_OF) DAY, to_varchar(MTD_FROM, 'DD-Mon-YYYY') MTD_FROM, MTD_DAYS, "
               "to_varchar(BUILT_AT, 'DD-Mon-YYYY HH24:MI') BUILT from %s%s%s" % (DB, mt, "_H where AS_OF = %(asof)s" if d else ""))
        names, raw = self._run("meta", sql, {"asof": d} if d else {}, [int(time.time() // META_SECONDS), d or ""], 1, uid)
        if not raw:
            raise HTTPException(404 if d else 503, "No report for that date." if d else "The report has not been built yet.")
        r = dict(zip(names, raw[0]))
        out = ({"title": "%s — %s" % (self.tag, r["TD"]), "td": r["TD"], "day": r["DAY"], "mtd_from": r["MTD_FROM"], "mtd_days": r["MTD_DAYS"]},
               r["BUILT"])
        Pack._MEM[("meta", self.code, d)] = (time.time(), out)
        return out

    _MEM = {}   # (pack, sheet, scope, snapshot) -> (time read, rows): small sheets as lists of rows in the spec's column order

    def _data(self, s, key, ctx, d=None):
        binds = {}
        where, ckey = self._scope(s, ctx, binds, d, totals=True)
        mk = json.dumps([self.code, key, ckey, self._meta(ctx.user_id)[1]], default=str)
        hit = Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        sql = "select %s from %s %s order by ROW_NO" % (", ".join(c["col"] for c in s["columns"] if not c.get("remark")), self._src(s, d),
                                                         ("where " + " and ".join(where)) if where else "")
        names, raw = self._run(key, sql, binds, [key, ckey], MAX_ROWS, ctx.user_id)
        # no rows (e.g. a user whose stores have none) -> no columns; a remark column (not in the table) is filled by _remarks
        idx = [None if c.get("remark") else names.index(c["col"]) for c in s["columns"]] if raw else []
        rows = self._scoped(s, ctx, [[None if i is None else r[i] for i in idx] for r in raw], ckey[:3] if ckey else ckey)
        rows = self._remarks(s, key, rows, ctx, d)
        if len(Pack._MEM) > 60:
            Pack._MEM.clear()
        Pack._MEM[mk] = (time.time(), rows)
        return rows

    # ---- GAP REMARKS (REMARK_SHEETS): why a row is in the gap, written from the report's own figures
    def _remarks(self, s, key, rows, ctx, d):
        """A sheet with a GAP REMARKS column: each store row gets its remark (TOTAL rows none)."""
        ri = [i for i, c in enumerate(s["columns"]) if c.get("remark")]
        st = _store_idx(s)
        fn = REMARK_SHEETS.get((self.code, key))
        if not ri or st is None or not rows or not fn:
            return rows
        m = getattr(self, fn)(s, rows, ctx, d)
        out = []
        for r in rows:
            v = None if _is_total(r) else m.get(str(r[st] or "").strip().upper())
            r = list(r)
            for i in ri:
                r[i] = v
            out.append(r)
        return out

    def _eyn_gap_why(self, s, rows, ctx, d):
        """Emp Wise Yes/No GAP - STORE WISE: a store is in the gap when its T-1D % or MTD % is below 100% (GAPS). The remark says
        which, with ACH / BGT, and who: T-1D - the staff with checklists due yesterday who did not fill them all (by role, e-code
        filled/due); MTD - the roles below 100% and their staff below 100% (e-code filled/due)."""
        e = self.sheet("EMP")
        ec = {c["col"]: i for i, c in enumerate(e["columns"])}
        sc = {c["col"]: i for i, c in enumerate(s["columns"])}
        emps = {}
        for r in self._data(e, "EMP", ctx, d):
            if not _is_total(r):
                emps.setdefault(str(r[ec["C007"]] or "").strip().upper(), []).append(r)

        def n(v):
            try:
                return float(v)
            except (TypeError, ValueError):
                return None

        def pct(v):
            return "%.1f%%" % (v * 100)

        def who(rs, b, a):
            """Staff short of their due checklists, worst first, grouped by role: 'FM V27913 0/4, V21300 1/4; LOBM V1 0/2'."""
            short = [r for r in rs if (n(r[ec[b]]) or 0) > (n(r[ec[a]]) or 0)]
            short.sort(key=lambda r: ((n(r[ec[a]]) or 0) / (n(r[ec[b]]) or 1), str(r[ec["C009"]])))
            by = {}
            for r in short:
                by.setdefault(str(r[ec["C012"]] or "OTHER"), []).append("%s %d/%d" % (r[ec["C009"]], n(r[ec[a]]) or 0, n(r[ec[b]]) or 0))
            order = ("SM", "ASM", "FM", "LOBM", "LP", "ELECTRICIAN", "OTHER")
            parts = []
            for g in sorted(by, key=lambda g: order.index(g) if g in order else 99):
                xs = by[g]
                parts.append("%s %s%s" % (g, ", ".join(xs[:REMARK_NAMES]), " +%d more" % (len(xs) - REMARK_NAMES) if len(xs) > REMARK_NAMES else ""))
            return len(short), "; ".join(parts)

        out = {}
        for r in rows:
            if _is_total(r):
                continue
            st = str(r[sc["C007"]] or "").strip().upper()
            rs = emps.get(st, [])
            td, mtd = n(r[sc["C010"]]), n(r[sc["C012"]])
            b1 = sum(n(x[ec["C018"]]) or 0 for x in rs)
            a1 = sum(min(n(x[ec["C019"]]) or 0, n(x[ec["C018"]]) or 0) for x in rs)
            b3 = sum(n(x[ec["C022"]]) or 0 for x in rs)
            a3 = sum(min(n(x[ec["C023"]]) or 0, n(x[ec["C022"]]) or 0) for x in rs)
            msg = []
            if td is not None and td < 1:
                k, txt = who(rs, "C018", "C019")
                msg.append("T-1D %s (%d/%d filled): %d checklist%s not filled by %d staff - %s" % (
                    pct(td), a1, b1, b1 - a1, "" if b1 - a1 == 1 else "s", k, txt))
            elif td is None:
                msg.append("T-1D: no checklist due (all off / no record)")
            else:
                msg.append("T-1D OK 100%")
            if mtd is not None and mtd < 1:
                low = []
                for g, cc in (("SM", "C014"), ("ASM", "C016"), ("FM", "C018"), ("LOBM", "C020"), ("LP", "C022"), ("ELECTRICIAN", "C024"),
                              ("OTHER", "C026")):
                    v = n(r[sc[cc]])
                    if v is not None and v < 1:
                        low.append((v, "%s %s" % (g, pct(v))))
                low.sort()
                k, txt = who(rs, "C022", "C023")
                msg.append("MTD %s (%d/%d filled): below 100%% - %s. Staff short MTD: %s" % (
                    pct(mtd), a3, b3, ", ".join(x[1] for x in low) or "-", txt or "-"))
            elif mtd is not None:
                msg.append("MTD OK 100%")
            out[st] = " | ".join(msg)
        return out

    def _where(self, s, ctx, q, flt, binds, skip=None, d=None, pick=None):
        where, ckey = self._scope(s, ctx, binds, d)
        hw = _hwhere(s, pick, binds)   # the Territory / Zone / Cluster / Store filter (17-Dec-2026)
        if hw is not None:
            where.append(hw)
        q = q.strip()[:80]
        if q:
            binds["q"] = q
            texts = [c["col"] for c in s["columns"] if c["fmt"] == "text"]
            where.append("(%s)" % " or ".join("%s ilike '%%%%' || %%(q)s || '%%%%'" % c for c in texts))
        for n, vs in sorted(flt.items()):
            if n == skip:
                continue
            col, parts, blank = s["columns"][n]["col"], [], "" in vs
            for i, v in enumerate(sorted(x for x in vs if x != "")):
                binds["f%d_%d" % (n, i)] = v
                parts.append("%%(f%d_%d)s" % (n, i))
            conds = (["%s in (%s)" % (col, ", ".join(parts))] if parts else []) + (["%s is null" % col] if blank else [])
            where.append("(%s)" % " or ".join(conds) if conds else "1=0")
        return where, [ckey, q, sorted((k, sorted(v)) for k, v in flt.items() if k != skip), "%s:%s" % pick if pick else ""]

    def _sql_page(self, s, key, ctx, q, flt, offset, srt=None, d=None, pick=None):
        binds = {}
        if pick and _hwhere(s, pick, {}) is None:   # a big sheet the filter cannot place (no store / zone / cluster column): as it is
            return self._sql_page(s, key, ctx, q, flt, offset, srt, d)[:2] + ("noplace",)
        where, parts = self._where(s, ctx, q, flt, binds, d=d, pick=pick)
        order = "ROW_NO"
        if srt:   # numbers by value, then text; blanks last
            c, dd = s["columns"][srt[0]]["col"], " desc" if srt[1] else ""   # not d: that is the picked report date, used by _src below
            order = "nullif(%s, '') is null, try_to_double(%s)%s nulls last, lower(%s)%s, ROW_NO" % (c, c, dd, c, dd)
        sql = "select %s, count(*) over () as TOTAL_ROWS from %s %s order by %s limit %d offset %d" % (
            ", ".join(c["col"] for c in s["columns"]), self._src(s, d), ("where " + " and ".join(where)) if where else "", order, PAGE_ROWS, offset)
        names, raw = self._run(key, sql, binds, [key, "page", offset, list(srt or [])] + parts, PAGE_ROWS, ctx.user_id)
        idx = [names.index(c["col"]) for c in s["columns"]] if raw else []
        total = int(raw[0][names.index("TOTAL_ROWS")]) if raw else 0
        if not raw and offset:   # past the end: count only
            total = offset
        return [[r[i] for i in idx] for r in raw], total, ""

    def _sql_values(self, s, key, ctx, q, flt, col, d=None, vs="", pick=None):
        binds = {}
        where, parts = self._where(s, ctx, q, flt, binds, skip=col, d=d, pick=pick)
        c = s["columns"][col]["col"]
        if vs:
            binds["vs"] = vs
            where.append("to_varchar(%s) ilike '%%%%' || %%(vs)s || '%%%%'" % c)
            parts = parts + ["vs", vs]
        sql = "select %s as V, count(*) as N from %s %s group by 1 order by 2 desc limit %d" % (
            c, self._src(s, d), ("where " + " and ".join(where)) if where else "", MAX_VALUES + 1)
        names, raw = self._run(key, sql, binds, [key, "values", col] + parts, MAX_VALUES + 1, ctx.user_id)
        if not raw:
            return {}
        iv, inn = names.index("V"), names.index("N")
        return {("" if r[iv] is None else str(r[iv])): int(r[inn]) for r in raw}

    # ---- library
    def seed(self, cur):
        """One link report per sheet, in its folder, matrix column One liner / Detailed (idempotent)."""
        tree = self.tree if self.tree == "central" or ":" in self.tree else "dept:" + self.tree   # custom:<slug> sections too (T-code master)
        for old, new in self.rename.items():
            _rename_top(cur, tree, old, new)
        for path in self.retire:
            f = None
            for part in path.split("/"):
                cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                            " and lower(name) = lower(%s) and not is_archived order by created_at limit 1", (tree, f["id"] if f else None, part))
                f = cur.fetchone()
                if not f:
                    break
            if f:
                cur.execute("delete from nav.item where folder_id = %s", (f["id"],))
                cur.execute("update nav.folder set is_archived = true where id = %s", (f["id"],))
        top = {}
        for n, name in enumerate(self.top):
            cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                        " and not is_archived order by created_at limit 1", (tree, name))
            f = cur.fetchone()
            if not f:
                fid = uuid.uuid4()
                cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,'',%s,%s) returning id, path",
                            (fid, tree, name, "/%s/" % fid, 10 * (n + 1)))
                f = cur.fetchone()
            cur.execute("update nav.folder set sort_order = %s where id = %s", (10 * (n + 1), f["id"]))
            top[name.lower()] = f
        for name, parent in self.move.items():
            p = top.get(parent.lower())
            cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                        " and not is_archived", (tree, name))
            for f in cur.fetchall() if p else []:
                # a folder of the same name already under the parent (one made again at the top by an older pack): moving would break
                # the unique name rule, so the top copy is merged into it instead
                cur.execute("select id, name, path from nav.folder where tree = %s and section = 'reports' and parent_id = %s"
                            " and lower(name) = lower(%s) and id <> %s and not is_archived", (tree, p["id"], name, f["id"]))
                keep = cur.fetchone()
                if keep:   # 12-Nov-2026: merge the top-level copy into it (its reports, then its sub-folders) and archive the copy
                    # 14-Dec-2026: through _merge_folder, at every depth. The one-level merge here moved the copy's sub-folders
                    # under keep as they were, so a sub-folder both had (GAP RPT > MAJ CAT COUNTING, made again at the top by an
                    # older pack on 14-Dec) broke the unique sibling-name rule - start-up failed (dev deploy run #56 health check)
                    _merge_folder(cur, tree, dict(f, name=name), keep)
                    continue
                new = p["path"] + str(f["id"]) + "/"
                cur.execute("update nav.folder set parent_id = %s where id = %s", (p["id"], f["id"]))
                cur.execute("update nav.folder set path = %s || substr(path, %s) where tree = %s and path like %s",
                            (new, len(f["path"]) + 1, tree, f["path"] + "%"))
        folder_ids = {}
        for group, name in self.folders.items():
            if "/" in name:   # a nested path such as "KARMA/Project", walked (and created when missing) from the top of the tree
                f = None
                for part in name.strip("/").split("/"):   # "/REPORTS" = the top-level REPORTS folder, never a nested one
                    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                                " and lower(name) = lower(%s) and not is_archived order by created_at limit 1",
                                (tree, f["id"] if f else None, part))
                    nxt = cur.fetchone()
                    if not nxt and (self.new_folders or group == "GAP"):   # GAP REPORTS/<report> made for every pack
                        fid = uuid.uuid4()
                        cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,'',%s,"
                                    " (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = 'reports' and tree = %s"
                                    " and parent_id is not distinct from %s)) returning id, path",
                                    (fid, tree, f["id"] if f else None, part, (f["path"] if f else "/") + str(fid) + "/", tree, f["id"] if f else None))
                        nxt = cur.fetchone()
                    f = nxt
                    if not f:
                        break
                if f:
                    folder_ids[group] = f["id"]
                continue
            cur.execute("select id from nav.folder where tree = %s and section = 'reports' and lower(name) = lower(%s) and not is_archived"
                        " order by (parent_id is null), created_at limit 1", (tree, name))
            f = cur.fetchone()
            if not f and self.new_folders:
                fid = uuid.uuid4()
                cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,'',%s,"
                            " (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = 'reports' and tree = %s"
                            " and parent_id is null)) returning id", (fid, tree, name, "/%s/" % fid, tree))
                f = cur.fetchone()
            if f:
                folder_ids[group] = f["id"]
                cur.execute("update nav.folder set description = '' where id = %s and description = 'Test'", (f["id"],))
                cur.execute("delete from nav.item i using rpt.report r where i.folder_id = %s and i.report_id = r.id and r.code like any(%s)",
                            (f["id"], self.drop))
        placed = {}
        for n, s in enumerate(self.spec["sheets"]):
            fid = folder_ids.get(s.get("folder") or s.get("group", "")) or folder_ids.get("")   # a sheet's own "folder" wins over its group
            if not fid or s.get("nolink"):   # "nolink" (15-Dec-2026, BGV / DOC trackers): a tab of the page, no library link of its own
                continue
            code = "%s-%s" % (self.code, s["key"].lower().replace("_", "-"))
            # "mkind" (15-Dec-2026, INSTALLED FIXTURE VS BGT FIX GAP REPORT): the library section when it is not the sheet's kind
            matrix = ("gap_" if s.get("matrix") == "gap" else "report_") + (s.get("mkind") or ("one" if s["kind"] == "one" else "detail"))
            desc = "%s sheet of %s (%s rows), same columns and grouped headers as the Excel." % (s["sheet"], self.spec["source"], s["rows"])
            cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                        " values (%s,%s,%s,%s,%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update"
                        " set name = excluded.name, description = excluded.description, url = excluded.url, matrix = excluded.matrix returning id",
                        (code, s.get("link_title") or s["title"], desc, "central" if self.tree == "central" else "department", self.owner,
                         # "link_q" (23-Dec-2026, RETAIL INTERVIEW TRACKER): more of the link's query, e.g. view=one (app.js: only that tab row)
                         "%s?sheet=%s%s" % (self.page, s["key"], "&" + s["link_q"] if s.get("link_q") else ""), [self.tag, "Excel"], matrix))
            rpt = cur.fetchone()["id"]
            placed[rpt] = fid
            cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (fid, rpt))
            if not cur.fetchone():
                cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (fid, rpt, 100 + n))
        if self.exclusive:   # e.g. moved from REPORTS into REPORTS/<report>, or a gap sheet into GAP RPT/<report>: each sheet is
            # linked only in its own folder (old links elsewhere are dropped). 14-Dec-2026 (user: SALE PLAN's DAY-WISE RXL
            # reports added to B&M > SALES vanished at the next start): only within the pack's OWN tree - a link another
            # department files in its tree (Paste design / Add report) is kept.
            for rpt, fid in placed.items():
                cur.execute("delete from nav.item i using nav.folder f where f.id = i.folder_id and i.report_id = %s"
                            " and i.folder_id <> %s and f.tree = %s", (rpt, fid, tree))


# 23-Dec-2026 (user, CCTV MONITORING REPORT: "for hierarchy first of all display territory code, territory name, zone code, zone name,
# cluster code, cluster name" - in all sheets): a sheet with "hier_join": {"by": "store" | "zone" | "cluster", "col": "C004"} gets
# H1..H6 = territory code / name, zone code / name, cluster code / name from the pack's "hier_src" store view (columns ST, ZONE, ZM,
# REGION, RM, AREA, CM: CCTVX_STORES, the Retail Ops hierarchy - there ZONE holds the territory, REGION the zone, AREA the cluster).
# A zone-wise sheet has no cluster (H5 / H6 blank). When H1 is the sheet's first column, a TOTAL row (no place) shows its own label
# there, so TOTAL / TTL rows are still found by their first column.
_HIER_BY = {
    "store": "select ST K, ZONE H1, ZM H2, REGION H3, RM H4, AREA H5, CM H6 from %s",
    "zone": "select REGION K, any_value(ZONE) H1, any_value(ZM) H2, REGION H3, any_value(RM) H4, null H5, null H6 from %s"
            " where REGION is not null group by REGION",
    "cluster": "select AREA K, any_value(ZONE) H1, any_value(ZM) H2, any_value(REGION) H3, any_value(RM) H4, AREA H5, any_value(CM) H6"
               " from %s where AREA is not null group by AREA",
}


def _hier_join(t, s, spec):
    hj = s["hier_join"]
    hs = _HIER_BY[hj["by"]] % (DB + spec["hier_src"])
    first = s["columns"][0]["col"] == "H1"
    h1 = ("iff(h.K is null and upper(trim(to_varchar(x.C001))) in ('TOTAL', 'TTL', 'SUB TOTAL'), x.C001, h.H1)" if first else "h.H1")
    return ("(select x.*, %s H1, h.H2, h.H3, h.H4, h.H5, h.H6 from %s x left join (%s) h on h.K = upper(trim(to_varchar(x.%s)))) t"
            % (h1, t, hs, hj["col"]))


def _terr_roll(t, d, spec):
    """24-Dec-2026 (user: "region is removed from the retail app hierarchy - remove REGION-WISE-DISC-RPT, add territory wise and
    zone wise"): CCTV TERRITORY-WISE-DISC-RPT = the zone-wise sheet (CCTVX_REGION, one row per zone) summed per territory of
    the pack's "hier_src" store view. Counts / scores / weeks summed; COMP% = MTD DISC ATR / MTD NO OF DISC; CW VS LW = (this
    week - last week) / last week, the current week as the build's (least(5, ceil(day(AS_OF) / 7)) - 1). The TTL row stays."""
    hs = ("select REGION K, any_value(ZONE) TER, any_value(ZM) TERN from %s%s where REGION is not null group by REGION"
          % (DB, spec["hier_src"]))
    sums = ", ".join("sum(try_to_double(to_varchar(x.C%03d))) C%03d" % (i, i) for i in list(range(3, 9)) + list(range(10, 15)))
    asof = ", x.AS_OF" if d else ""
    cw = ("least(5, ceil(day(g.AS_OF) / 7)) - 1" if d else
          "(select least(5, ceil(day(max(AS_OF)) / 7)) - 1 from %s%s)" % (DB, spec["meta_table"]))
    wk = "case %s when 2 then (C011 - C010) / nullif(C010, 0) when 3 then (C012 - C011) / nullif(C011, 0)" \
         " when 4 then (C013 - C012) / nullif(C012, 0) when 5 then (C014 - C013) / nullif(C013, 0) end" % cw
    keep = ", ".join("g.C%03d" % i for i in list(range(3, 9)) + list(range(10, 15)))
    return ("(select row_number() over (order by iff(g.H1 = 'TTL', 0, 1), g.H1) ROW_NO%s, g.H1, g.H2, %s,"
            " g.C007 / nullif(g.C006, 0) C009, %s C015 from ("
            "select iff(upper(trim(to_varchar(x.C001))) in ('TOTAL', 'TTL'), 'TTL', coalesce(h.TER, 'NOT IN HIERARCHY')) H1,"
            " any_value(h.TERN) H2%s, %s from %s x left join (%s) h on h.K = upper(trim(to_varchar(x.C001))) group by 1%s) g) t"
            % (", g.AS_OF" if d else "", keep, wk, asof, sums, t, hs, ", x.AS_OF" if d else ""))


def _eyn_emp_filled(t, d):
    """EYN_EMP (or EYN_EMP_H) with a blank YD STATUS (C013) filled from PULSE.V_EYN_ATTENDANCE for the report date.
    2026-12-21 user: the Snowflake build counts only days that have Karma checklist rows, so when the Karma copy is late
    every YD STATUS was blank although HRMS attendance was there. Same mapping as the build (MIS / half day = PRESENT)."""
    day = "%(asof)s" if d else "(select max(AS_OF) from %sEYN_METAV)" % DB
    return ("(select e.* exclude C013, coalesce(nullif(e.C013, ''), a.YS) C013 from %s e left join ("
            "select upper(trim(\"ECode\")) AEC, case when contains(upper(\"Status\"), \'LEAVE\') then 'LEAVE'"
            " when contains(upper(\"Status\"), \'WEEK\') or upper(trim(\"Status\")) = 'WO' then 'WEEK OFF'"
            " when contains(upper(\"Status\"), \'ABSENT\') and not contains(upper(\"Status\"), \'HALF\') and not contains(upper(\"Status\"), \'QUARTER\') then 'ABSENT'"
            " when nullif(trim(\"Status\"), '') is null then null else 'PRESENT' end YS"
            " from %sV_EYN_ATTENDANCE where \"AttendanceDate\"::date = %s"
            " qualify row_number() over (partition by upper(trim(\"ECode\")) order by iff(contains(upper(\"Status\"), \'ABSENT\')"
            " and not contains(upper(\"Status\"), \'HALF\'), 1, 0), \"Status\") = 1"
            ") a on a.AEC = upper(trim(e.C009)) and nullif(e.C009, '') is not null)" % (t, DB, day))


def _is_total(r):
    """TOTAL / TTL / SUB TOTAL in the first column, or in the second when the first is blank (TERRITORY moved before ZONE)."""
    v = str(r[0] or "").strip().upper()
    if not v and len(r) > 1:
        v = str(r[1] or "").strip().upper()
    return v in TOTAL_LABELS


def _show_total_label(s, rows, hide):
    """TOTAL rows whose label sits in a hidden column (RM, column 0): the label also in the first shown column if that one is blank."""
    hs = set(hide)
    if 0 not in hs or s.get("asis"):   # "asis" (DAY-WISE RXL): the Excel's own summary rows, labels where the Excel has them
        return rows
    first = next((i for i in range(len(s["columns"])) if i not in hs), None)
    out = []
    for r in rows:
        if first is not None and _is_total(r) and r[first] in (None, ""):
            r = list(r)
            r[first] = r[0]
        out.append(r)
    return out


def _hidden(s):
    """Indexes of the columns the spec omits ("omit": true): kept in the data (positions, TOTAL labels) but not shown or exported."""
    return [i for i, c in enumerate(s["columns"]) if c.get("omit")]


def _subtotal(s, data, every=False):
    """Excel's SUBTOTAL row: the measures summed over the rows left after search and filters (the TOTAL row is all rows); a
    percentage is recomputed from its block's summed ACT / BGT, never summed."""
    cols, body = s["columns"], [r for r in data if not _is_total(r)]
    out = ["SUB TOTAL"] + [None] * (len(cols) - 1)

    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0
    for i, c in enumerate(cols):
        if i and (c.get("groups") or c.get("sum") or every) and c["fmt"] == "num" and not (every and _no_sum(c)):   # "sum": a flat-headed measure (L-ART TAGGING)
            if every and re.search(r"AGEING|AGE\b|AVG|AVERAGE|RANK|%", " ".join(str(c["name"]).split()).upper()):   # level views: averaged
                xs = [float(r[i]) for r in body if _isnum(r[i])]
                out[i] = sum(xs) / len(xs) if xs else None
            else:
                out[i] = sum(num(r[i]) for r in body)
    by_col = {c["col"]: k for k, c in enumerate(cols)}
    for i, c in enumerate(cols):
        if c.get("ratio") and c["ratio"][0] in by_col and c["ratio"][1] in by_col:   # "ratio": [numerator col, denominator col]
            a, b = by_col[c["ratio"][0]], by_col[c["ratio"][1]]
            out[i] = (out[a] / out[b]) if out[a] is not None and out[b] else 0.0
            continue
        if not (i and c.get("groups") and c["fmt"] == "pct"):
            continue
        # the block's ACT and BGT: the nearest columns to the left named ACT* / BGT* (MAJ CAT ones skipped)
        a = b = None
        if every:   # level views: ACT / BGT inside the same block only, by looser names (VIDEO BGT, ACT VIDEO DUMP, PLAN)
            blk = []   # the number columns since the previous % of the same block
            for j in range(i - 1, 0, -1):
                if cols[j]["fmt"] == "pct" or (cols[j].get("groups") or [None])[0] != c["groups"][0]:
                    break
                if cols[j]["fmt"] == "num" and not cols[j]["name"].upper().strip().startswith("MAJ CAT"):
                    blk.append(j)
            a = next((j for j in blk if "ACT" in cols[j]["name"].upper()), None)
            b = next((j for j in blk if re.search(r"BGT|TGT|TARGET|PLAN", cols[j]["name"].upper())), None)
        else:
            for j in range(i - 1, 0, -1):
                n = cols[j]["name"].upper().strip()
                if cols[j]["fmt"] != "num" or n.startswith("MAJ CAT"):
                    continue
                if a is None and n.startswith("ACT"):
                    a = j
                elif b is None and n.startswith("BGT"):
                    b = j
                if a is not None and b is not None:
                    break
        if a is not None and b is not None:
            out[i] = (out[a] / out[b]) if out[b] else 0.0
        elif every:   # level views, no ACT / BGT pair in the block: the average of the stores
            xs = [float(r[i]) for r in body if _isnum(r[i])]
            out[i] = sum(xs) / len(xs) if xs else None
    if every:   # level views, flat % columns (no block): the average of the stores
        for i, c in enumerate(cols):
            if i and c["fmt"] == "pct" and not c.get("groups") and not c.get("ratio"):
                xs = [float(r[i]) for r in body if _isnum(r[i])]
                out[i] = sum(xs) / len(xs) if xs else None
    # 15-Dec-2026 (rs_xpack.py, Retail Support reports): "calc" = an arithmetic formula over other columns' sums (a % the explorer
    # works out from its summed counts, e.g. EX / ((HC before + HC) / 2)); "nosum" = a value that cannot be added up (blank)
    vals = None
    for i, c in enumerate(cols):
        if c.get("nosum"):
            out[i] = None
        elif c.get("calc"):
            if vals is None:
                vals = {cc["col"]: (out[k] or 0.0) for k, cc in enumerate(cols)}
            out[i] = _calc(c["calc"], vals)
    return out


def _calc(expr, vals):
    """expr: + - * / ( ) numbers, column names, max() / min() / round() only (rs_xpack writes it from the explorer's SQL)."""
    try:
        return float(eval(expr, {"__builtins__": {}, "max": max, "min": min, "round": round}, dict(vals)))  # noqa: S307
    except (ZeroDivisionError, TypeError, ValueError, NameError, SyntaxError):
        return None


def _isnum(v):
    try:
        float(v)
        return v not in (None, "")
    except (TypeError, ValueError):
        return False


LEVELS = ("TERRITORY", "ZONE", "REGION", "CLUSTER")
_HIER = {"TERRITORY": ("TERRITORY",), "ZONE": ("ZONE",), "ZM": ("ZONAL HEAD", "ZM", "ZM_NM", "ZM NAME", "ZH"), "REGION": ("REGION", "REG"),
         "RM": ("RM", "RM_NM", "RM NAME", "REG MANAGER"), "CLUSTER": ("CLUSTER", "CL"), "CM": ("CM NAME", "CM_NM", "CLUSTER MANAGER")}
_KEEP = {"TERRITORY": ("TERRITORY",), "ZONE": ("TERRITORY", "ZONE", "ZM"), "REGION": ("TERRITORY", "ZONE", "ZM", "REGION", "RM"),
         "CLUSTER": ("TERRITORY", "ZONE", "ZM", "REGION", "RM", "CLUSTER", "CM")}
_NO_SUM = ("S NO", "S.NO", "SNO", "SR NO", "SR.NO", "ROW")


def _no_sum(c):
    return " ".join(str(c["name"]).split()).upper() in _NO_SUM


def _hier(s):
    """{role: column index} of a sheet's flat (ungrouped) hierarchy columns, by their Excel names."""
    out = {}
    for i, c in enumerate(s["columns"]):
        if c.get("groups"):
            continue
        n = " ".join(str(c["name"]).split()).upper()
        for role, names in _HIER.items():
            if n in names and role not in out:
                out[role] = i
    return out


def _store_idx(s):
    return next((i for i, c in enumerate(s["columns"]) if c["col"] == s.get("store_col")), None)


# ---- the Territory / Zone / Cluster / Store filter (17-Dec-2026, pulse/modules/hierfilter.py + /theme/hier-filter.js)
_SCODE = re.compile(r"^(ST ?[-_]? ?CD|ST ?CODE|STORE ?CODE|STORE ?CD|STOREID|STORE ID|SITE|PLANT|EMP WORK LOC-CD)$")


def _places(s):
    """{TERRITORY / ZONE / CLUSTER / STORE: column index} of a sheet: its hierarchy columns and its store code column."""
    h = {k: v for k, v in _hier(s).items() if k in ("TERRITORY", "ZONE", "CLUSTER")}
    for i, c in enumerate(s["columns"]):   # also under a hierarchy heading band (Emp Wise YN SUMMARY: ZONE under "ZONE")
        g = [" ".join(str(x).split()).upper() for x in (c.get("groups") or [])]
        n = " ".join(str(c["name"]).split()).upper()
        if g and g[0] in ("HIERARCHY", "ZONE", "TERRITORY", "CLUSTER", "STORE") and n in ("TERRITORY", "ZONE", "CLUSTER") and n not in h:
            h[n] = i
    st = _store_idx(s)
    if st is None:
        st = next((i for i, c in enumerate(s["columns"]) if not c.get("remark") and _SCODE.match(" ".join(str(c["name"]).split()).upper())), None)
    if st is not None:
        h["STORE"] = st
    return h


def _finest(s):
    """The sheet's finest place level (STORE, CLUSTER, ZONE, TERRITORY) or "" for a sheet with none (e.g. ACTIVITY WISE)."""
    p = _places(s)
    return next((k for k in ("STORE", "CLUSTER", "ZONE", "TERRITORY") if k in p), "")


def _hcut(s, data, pick):
    """(rows of the pick, note): note "none" = the sheet has nothing at the pick's level (a zone-wise sheet, a cluster picked),
    "noplace" = the sheet has no place column at all (shown as it is). The TOTAL rows are recomputed over the rows kept."""
    if not pick:
        return data, ""
    p = _places(s)
    if not p:
        return data, "noplace"
    st = hierfilter._all_stores()[0]
    body, placed = [], False

    def g(r, k):
        return r[p[k]] if k in p else ""
    for r in data:
        if _is_total(r):
            continue
        ok = hierfilter.row_in(pick, g(r, "TERRITORY"), g(r, "ZONE"), g(r, "CLUSTER"), g(r, "STORE"), st)
        if ok is None:
            continue
        placed = True
        if ok:
            body.append(r)
    if not placed and any(not _is_total(r) for r in data):
        vals = [(g(r, "TERRITORY"), g(r, "ZONE"), g(r, "CLUSTER"), "") for r in data if not _is_total(r)]
        if hierfilter.foreign(vals) and not any(any(hierfilter.clean(*v)[:3]) for v in vals):
            return data, "nomatch"   # zones / clusters all named another way (e.g. ZONE-1): shown for all stores, said so
        return [], "none"
    if not body:   # nothing of the pick on this sheet (e.g. GRT BGT VS ACT, territory 2 only, a T1 zone picked): no blank TOTAL row either
        return [], ""
    tot = [r for r in data if _is_total(r)]
    if tot:
        sub = _subtotal(s, body, every=True)
        out = []
        for t in tot:
            t = list(t)
            for i, c in enumerate(s["columns"]):
                if i and c["fmt"] in ("num", "pct") and not _no_sum(c):
                    t[i] = sub[i] if sub else None
            out.append(t)
        tot = out
    return tot + body, ""


def _hwhere(s, pick, binds):
    """The pick as a Snowflake condition for a big sheet (paged in Snowflake); None when the sheet cannot be cut."""
    if not pick:
        return None
    p, (k, v) = _places(s), pick
    if "STORE" in p:
        codes = sorted(hierfilter.picked_stores(pick) or [])
        for i, c in enumerate(codes):
            binds["hs%d" % i] = c
        col = s["columns"][p["STORE"]]["col"]
        return "upper(trim(to_varchar(%s))) in (%s)" % (col, ", ".join("%%(hs%d)s" % i for i in range(len(codes)))) if codes else "1=0"
    binds["hv"], binds["hvl"] = v, v + "-%"
    for lv in ("CLUSTER", "ZONE", "TERRITORY"):
        if lv in p and {"T": 0, "Z": 1, "C": 2}.get(k, 9) <= ("TERRITORY", "ZONE", "CLUSTER").index(lv):
            col = "upper(trim(to_varchar(%s)))" % s["columns"][p[lv]]["col"]
            return "(%s = %%(hv)s or %s like %%(hvl)s)" % (col, col) if lv != {"T": "TERRITORY", "Z": "ZONE", "C": "CLUSTER"}[k] else "%s = %%(hv)s" % col
    return None


# 08-Dec-2026 security: CSV formula injection - a text cell starting with = + - @ (or tab / CR) that is not a plain number
# gets a leading apostrophe, so Excel shows it as text instead of running it. Numbers (also "-5" as text) are unchanged.
def _csv_safe(v):
    if isinstance(v, str) and re.match(r"^[^|]{1,60}\|(\?sheet=|/[a-z])", v):   # "LABEL|link" (a page link): the label
        v = v.split("|", 1)[0]
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        if v[:1] in ("+", "-") and all(ch in "0123456789.,% +-" for ch in v[1:]):
            return v   # a signed number / percentage such as -1,234.5 or +12%, or a "-" / "--" placeholder
        return "'" + v
    return v


def _fname(rep):
    """The date / period part of an export's file name: the pack's own "fname" (EBIDTA: the period picked), else its report date."""
    return rep.get("fname") or rep.get("td", "")


def _xlsx_sheet(ws, spec, s, cols, keep, rows, h=None, w=None, g=None, fz=None, ug=None, rm=None):
    """One sheet of the workbook export (spec "xlsx", e.g. ST FLR FIX) in the Excel's layout: the grouped header rows merged and coloured
    ("gbg" / "bg"), the Excel's column groups ("ol" on the columns, outline level 1, +/- right of each group) folded as left on the page
    (g = {group: 1 folded / 0 open}, else "olc"), the page's hidden columns (h), its widths (w, px) and frozen columns (fz), the TOTAL rows
    bold on the total colour, numbers / dates typed, links clickable, the header frozen with a filter row."""
    import datetime
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    hid = {int(x) for x in h if str(x).lstrip("-").isdigit()} if isinstance(h, list) else set()
    wid = {}
    for k, v in (w.items() if isinstance(w, dict) else []):
        try:
            wid[int(k)] = float(v)
        except (TypeError, ValueError):
            pass
    g = g if isinstance(g, dict) else {}
    cfg = spec.get("xlsx") if isinstance(spec.get("xlsx"), dict) else {}
    tot_fill = PatternFill("solid", fgColor=str(cfg.get("tot", "#FBE4D5")).lstrip("#"))
    fills = {}

    def fill(c):
        c = (c or "").lstrip("#")
        return fills.setdefault(c, PatternFill("solid", fgColor=c)) if c else PatternFill()
    thin = Side(style="thin", color="808080")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    hfont, bold, mid = Font(bold=True, size=10), Font(bold=True), Alignment(horizontal="center", vertical="center", wrap_text=True)
    wrap = Alignment(wrap_text=True, vertical="top")
    ws.title = re.sub(r"[\[\]:*?/\\]", "", s["sheet"])[:31] or "Sheet"
    cs = [cols[i] for i in keep]
    depth = max([int(s.get("depth") or 1)] + [len(c.get("groups") or []) + 1 for c in cs])
    # header: row r holds each column's r-th group merged across neighbours with the same groups so far; the name spans to the bottom
    for r in range(depth):
        j = 0
        while j < len(cs):
            gr = list(cs[j].get("groups") or [])
            if r == len(gr):
                cell = ws.cell(row=r + 1, column=j + 1, value=cs[j]["name"].strip())
                cell.fill, cell.font, cell.alignment = fill(cs[j].get("bg")), hfont, mid
                for rr in range(r, depth):
                    ws.cell(row=rr + 1, column=j + 1).border = box
                if depth - r > 1:
                    ws.merge_cells(start_row=r + 1, start_column=j + 1, end_row=depth, end_column=j + 1)
                j += 1
            elif r < len(gr):
                span = 1
                while j + span < len(cs) and list(cs[j + span].get("groups") or [])[:r + 1] == gr[:r + 1]:
                    span += 1
                gb = cs[j].get("gbg")
                cell = ws.cell(row=r + 1, column=j + 1, value=gr[r] or None)
                cell.fill = fill(gb[r] if gb is not None and r < len(gb) else cs[j].get("bg"))
                cell.font, cell.alignment = hfont, mid
                for jj in range(j, j + span):
                    ws.cell(row=r + 1, column=jj + 1).border = box
                if span > 1:
                    ws.merge_cells(start_row=r + 1, start_column=j + 1, end_row=r + 1, end_column=j + span)
                j += span
            else:
                j += 1
    for n, row in enumerate(rows):
        tot = str(row[0] or "").strip().upper() in TOTAL_LABELS + ("SUB TOTAL",)
        for j, i in enumerate(keep):
            v, f = row[i], cols[i].get("fmt")
            if v is None or v == "":
                v = None
            elif f in ("num", "pct"):
                try:
                    x = float(v)
                    v = int(x) if x.is_integer() and f == "num" else x
                except (ValueError, TypeError):
                    pass
            elif f == "date" and isinstance(v, str) and re.match(r"^\d{4}-\d{2}-\d{2}", v):
                v = datetime.date(int(v[:4]), int(v[5:7]), int(v[8:10]))
            if isinstance(v, str) and re.match(r"^[^|]{1,60}\|(\?sheet=|/[a-z])", v):   # "LABEL|link" (a page link): the label
                v = v.split("|", 1)[0]
            cell = ws.cell(row=depth + n + 1, column=j + 1, value=v)
            if cell.data_type == "f":   # 08-Dec-2026 security: a cell value starting with "=" is written as text, never as a formula
                cell.data_type = "s"
            link =isinstance(v, str) and (v.lower().startswith(("http://", "https://")) or v.startswith("\\\\"))
            if link:
                cell.hyperlink, cell.style = v, "Hyperlink"
            cell.border = box
            if f == "num":
                cell.number_format = "#,##0.00" if isinstance(v, float) else "#,##0"
            elif f == "pct":
                cell.number_format = "0.0%"
            elif f == "date":
                cell.number_format = "DD-MMM-YYYY"
            if tot:
                cell.fill, cell.font = tot_fill, bold
    # column groups: the Excel's ("ol") less the ones the user ungrouped on the page (rm), plus the user's own (ug = [[key, first, last]])
    rm = {str(x) for x in rm} if isinstance(rm, (dict, list)) else set()
    gm = {i: str(c["ol"]) for i, c in enumerate(cols) if c.get("ol") and str(c["ol"]) not in rm}
    for u in (ug if isinstance(ug, list) else []):
        try:
            k, a, b = str(u[0]), int(u[1]), int(u[2])
        except (TypeError, ValueError, IndexError):
            continue
        for i in range(max(0, a), min(len(cols) - 1, b) + 1):
            gm[i] = k
    folded = {}
    for i, k in gm.items():
        if k not in folded:
            folded[k] = bool(g[k]) if k in g else (bool(cols[i].get("olc")) and not k.startswith("u"))
    for j, i in enumerate(keep):
        c = cs[j]
        dim = ws.column_dimensions[get_column_letter(j + 1)]
        if i in wid:
            dim.width = max(2.0, round(wid[i] / 7.0, 1))
        else:
            ln = max([len(x) for x in str(c["name"]).split("\n")] + [len(str(r[i])) for r in rows[:300] if r[i] is not None and not
                                                                     str(r[i]).lower().startswith(("http", "\\\\"))] + [6])
            dim.width = min(40, ln + 2)
        if i in gm:
            dim.outline_level = 1
            if folded[gm[i]]:
                dim.hidden = True
                if j + 1 >= len(keep) or keep[j + 1] not in gm:   # the column right of a folded group carries its + (adjacent groups are one run in Excel)
                    ws.column_dimensions[get_column_letter(j + 2)].collapsed = True
        if i in hid:
            dim.hidden = True
    ws.sheet_properties.outlinePr.summaryRight = True
    ws.sheet_format.outlineLevelCol = 1 if folded else 0
    for r in range(depth):
        ws.row_dimensions[r + 1].height = 30 if r == depth - 1 else 18
    ws.auto_filter.ref = "A%d:%s%d" % (depth, get_column_letter(max(1, len(cs))), depth + len(rows))
    try:
        fz = int(fz)
    except (TypeError, ValueError):
        fz = -1
    ws.freeze_panes = ws.cell(row=depth + 1, column=(sum(1 for i in keep if i <= fz) if fz >= 0 else 0) + 1)


def _level_cols(s, lv):
    """The columns of the zone / region / cluster view (the store code column becomes the store count) and the ones it hides:
    store-only text columns (names, dates, statuses), serial numbers and the hierarchy columns below the level."""
    h, cols, st = _hier(s), [dict(c) for c in s["columns"]], _store_idx(s)
    keep = {h[r] for r in _KEEP[lv] if r in h}
    if st is not None:
        cols[st].update(name="STORES", fmt="num", groups=[])
    hide = [i for i, c in enumerate(cols) if i != st and i not in keep and (c["fmt"] not in ("num", "pct") or _no_sum(c))]
    return cols, hide


def _natural(v):
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", str(v or "").upper()) if t]


def _label_total(s, row, hide):
    """A TOTAL / SUB TOTAL row: its label also in the first hierarchy column the level view shows (column 0 may be hidden, e.g. RM)."""
    row = list(row)
    first = min((i for i in _hier(s).values() if i not in hide), default=None)
    if first:
        row[first] = row[0]
    return row


def _rollup(s, data, lv):
    """Store rows -> one row per zone / region / cluster: numbers summed (AGEING / AVG columns averaged), a % recomputed from its
    block's summed ACT / BGT as in the SUB TOTAL (else the average of the stores), the store code column = number of stores;
    the TOTAL rows stay on top."""
    h, cols, st = _hier(s), s["columns"], _store_idx(s)
    keys = [h[r] for r in LEVELS[:LEVELS.index(lv) + 1] if r in h]
    names = [h[r] for r in _KEEP[lv] if r in h and h[r] not in keys]
    hide = _level_cols(s, lv)[1]
    tots = [_label_total(s, r, hide) for r in data if _is_total(r)]
    groups = {}
    for r in data:
        if not _is_total(r):
            groups.setdefault(tuple(str(r[k] or "").strip() for k in keys), []).append(r)
    out = []
    for n, (k, rs) in enumerate(sorted(groups.items(), key=lambda kv: [_natural(x) for x in kv[0]])):
        row = _subtotal(s, rs, every=True)
        row[0] = None
        for i, v in zip(keys, k):
            row[i] = v
        for i in names:   # the zone / region / cluster head: the name most of its stores carry
            vals = [str(r[i]).strip() for r in rs if r[i] not in (None, "")]
            row[i] = max(set(vals), key=vals.count) if vals else None
        for i, c in enumerate(cols):
            if _no_sum(c):
                row[i] = n + 1
        if st is not None:   # "distinct_stores": a sheet of several rows per store (STAFF DRESS STAFF WISE, 23-Dec-2026)
            row[st] = len({str(r[st] or "").strip() for r in rs}) if s.get("distinct_stores") else len(rs)
        out.append(row)
    return tots + out


def _nonzero(s, rows, nz):
    """nz = a column's index: only the rows that make up its figure (a number other than 0; a %: any value), the TOTAL rows out -
    what a one liner lists when a chart is clicked (31-Dec-2026). Otherwise the rows as they are."""
    if not 0 <= nz < len(s["columns"]):
        return rows
    pct = s["columns"][nz]["fmt"] == "pct"

    def has(v):
        try:
            return v not in (None, "") and (pct or float(v) != 0)
        except (TypeError, ValueError):
            return True
    return [r for r in rows if not _is_total(r) and has(r[nz])]


def _filters(f: str, ncols: int) -> dict:
    """f = JSON {"<column index>": [values]} as sent by the page's Excel-style column filters ("" = (Blanks))."""
    if not f:
        return {}
    try:
        raw = json.loads(f)
        return {int(k): {"" if v is None else str(v) for v in vs} for k, vs in raw.items() if 0 <= int(k) < ncols and isinstance(vs, list)}
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(422, "Bad column filter.")


def _sort(sort: str, ncols: int):
    """sort = "<column index>:a" or ":d" (Sort A to Z / Z to A) -> (index, descending) or None."""
    try:
        col, d = sort.split(":") if sort else ("", "")
        return (int(col), d == "d") if sort and 0 <= int(col) < ncols and d in ("a", "d") else None
    except ValueError:
        raise HTTPException(422, "Bad sort.")


def _apply(s, data, q, flt, skip=None):
    """Search and column filters, as Excel's AutoFilter: the TOTAL / TTL rows above the data stay, unfiltered."""
    q = q.strip().lower()[:80]
    texts = [n for n, c in enumerate(s["columns"]) if c["fmt"] == "text"]
    act = [(n, vs) for n, vs in flt.items() if n != skip]
    out = []
    for r in data:
        if _is_total(r):
            if skip is None:
                out.append(r)
            continue
        if q and not any(r[n] and q in str(r[n]).lower() for n in texts):
            continue
        if any(("" if r[n] is None else str(r[n])) not in vs for n, vs in act):
            continue
        out.append(r)
    return out


_DIGITS = re.compile(r"(\d+)")


def _natural(v):
    """Text in natural order (17-Dec-2026, user: ROUTE NO. filter ROUTE-1, ROUTE-2 ... ROUTE-10, not ROUTE-1, ROUTE-10, ROUTE-11 ...):
    the digit runs compare as numbers, the rest as text (any case)."""
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in _DIGITS.split(v.lower()) if p != "")


def _order(num):
    def key(v):
        if v == "":
            return (2, 0, ())
        if num:
            try:
                return (0, float(v), ())
            except ValueError:
                pass
        return (1, 0, _natural(v))
    return key


SOP = Pack("sopchk", "/api/v1/sop-checklist", "/sop-checklist", "sopchk_spec.json", {"": "SOP Checklist"},
           ["karma-sop-summary", "karma-sop-dashboard"], "SOP")
router = SOP.router
try:   # the Yes-No pack needs its spec (load_yn_xlsb.py); without it the SOP pack still works
    YN = Pack("yn", "/api/v1/yes-no", "/yes-no", "yesno_spec.json",
              {"ALL": "YES/NO", "SM": "SM YES NO", "ASM": "ASM YES NO", "FM": "FM Yes No", "LOBM": "LOBM Yes No"},
              ["karma-%-summary", "karma-%-dashboard"], "Yes-No")
    yn_router = YN.router
except FileNotFoundError:
    YN, yn_router = None, APIRouter()


try:   # PAN INDIA SSN WISE GND tracker (load_gnd_xlsx.py), in SCORE-CARD > GND TRACKER
    GND = Pack("gnd", "/api/v1/gnd-tracker", "/gnd-tracker", "gnd_spec.json", {"": "GND TRACKER"}, [], "GND")
    gnd_router = GND.router
except FileNotFoundError:
    GND, gnd_router = None, APIRouter()


try:   # IT PROJECT TRACKER (PENDING / DONE), live views over KARMA.IT_PROJECT_TRACKER_*, in IT > IT PROJECT TRACKER
    ITPT = Pack("itpt", "/api/v1/it-project-tracker", "/it-project-tracker", "itpt_spec.json", {"": "IT PROJECT TRACKER"}, [], "IT Projects",
                tree="IT_ADMIN", new_folders=True)
    itpt_router = ITPT.router
except FileNotFoundError:
    ITPT, itpt_router = None, APIRouter()


try:   # Audit Excel-style reports (0003 SYS STK, 0005 PRD, CASH SHORT EXCESS, MAJ CAT COUNTING), live views PULSE.AUDX_* over GOLD stock, SAP cash book + MB52 and the retail app, in Audit > <report>
    AUDX = Pack("audx", "/api/v1/audit-reports", "/audit-reports", "audx_spec.json", {"STK": "0003 SYS STK", "PRD": "0005 PRD", "CSE": "CASH SHORT EXCESS",
                 "MJC": "/REPORT FORMATS/MAJ CAT COUNTING", "GAP": "/REPORT FORMATS/GAP RPT/MAJ CAT COUNTING"}, ["audx-mjc-gap%"],
                "Audit", tree="AUDIT", new_folders=True, retire=("MAJ CAT COUNTING/GAP",),
                # 14-Dec-2026 (user's list): the 15 Audit folders in this order. Old folders are renamed or folded in with their
                # reports: REPORTS -> REPORT FORMATS, ABP -> PLANNING, INVENTORY -> REPORT FORMATS, AUDIT-COCKPIT -> REVIEW SCORE CARD.
                rename={"REPORTS": "REPORT FORMATS", "MASTERS": "MASTER", "YES-NO": "Y/N", "MAKERCHECKER": "MAKER/CHECKER", "T-CODE": "T_CODE",
                        "ABP": "PLANNING", "INVENTORY": "REPORT FORMATS", "AUDIT-COCKPIT": "REVIEW SCORE CARD"},
                top=("MASTER", "PLANNING", "PROJECT", "TASK TRACKER", "ISSUE TRACKER", "HR", "Y/N", "SOP", "MAKER/CHECKER", "T_CODE",
                     "RESOLUTION TRACKER", "REPORT FORMATS", "REVIEW SCORE CARD", "SUB DEPT", "DEPT STRUCTURE"),
                move={n: "REPORT FORMATS" for n in ("0003 SYS STK", "0005 PRD", "CASH SHORT EXCESS", "BANKING SHORT EXCESS", "MAJ CAT COUNTING",
                                                   "CCTV", "GAP RPT")},
                exclusive=True)   # 24-Nov-2026: Audit gap reports live in GAP RPT/<report> only (one sub-folder per report), CCTV under REPORTS
    audx_router = AUDX.router
except FileNotFoundError:
    AUDX, audx_router = None, APIRouter()


try:   # OPS DASHBOARD (STR-DASHBOARD xlsb layout: 6 dashboard sheets), PULSE.OPSX_* built in Snowflake (build_opsdash_sql.py), in Retail Operations > OPS Dashboard RPT
    OPSD = Pack("opsd", "/api/v1/ops-dashboard", "/ops-dashboard", "opsdash_spec.json", {"": "OPS Dashboard RPT"}, [], "OPS Dashboard",
                new_folders=True)
    opsd_router = OPSD.router
except FileNotFoundError:
    OPSD, opsd_router = None, APIRouter()


try:   # L-ART TAGGING REPORT (ZONE / REGION / CLUSTER / STORE WISE + RAW DATA), PULSE.LARX_* built in Snowflake from the retail app's
    # Article Tagging (build_lart_sql.py, inside the OPS Dashboard build), in Retail Operations > REPORTS
    LART = Pack("lart", "/api/v1/lart-tagging", "/lart-tagging", "lart_spec.json", {"": "/REPORTS/L-ART TAGGING"}, [], "L-ART Tagging",
                new_folders=True, exclusive=True)
    lart_router = LART.router
except FileNotFoundError:
    LART, lart_router = None, APIRouter()


try:   # PRODUCTIVITY REPORT MANPOWER PLAN (the retail app's SOMPS dashboard export layout), PULSE.PRODX_* built in Snowflake from the
    # retail app's daily manpower + cashier planning (build_prodx_sql.py, TASK_V2PULSE_PRODX), in Retail Operations > REPORTS
    PRODX = Pack("prodx", "/api/v1/productivity-report", "/productivity-report", "prodx_spec.json", {"": "/REPORTS/PRODUCTIVITY REPORT"}, [], "Productivity Report",
                  new_folders=True, exclusive=True)
    prodx_router = PRODX.router
except FileNotFoundError:
    PRODX, prodx_router = None, APIRouter()


# 29-Dec-2026 (user: "add columns for ACT STATUS approved status wise"; then "display properly status which are approved or not"),
# ST FLR FIX DETAILS 02-ST_WISE_SUMMARY: ACT STATUS (NO OF STORES) - APPROVED / CM PENDING / ZM PENDING / REJECTED / NOT SUBMITTED =
# 1 under the store's own ACT STATUS, 0 under the others; TTL STORES = 1. The TOTAL row (and the Zone / Cluster views, which add them up)
# = the number of stores in each status - as the retail app counts approvals (per store submission, not per floor).
STFX_STATUS = ["APPROVED", "CM PENDING", "ZM PENDING", "REJECTED", "NOT SUBMITTED"]
STFX_FIRST = 50   # C050-C055 in stfx_spec.json


class StfxPack(Pack):
    def _src(self, s, d):
        t = Pack._src(self, s, d)
        if s["key"].replace("GAP_", "", 1) != "ST":
            return t
        base = "%sSTFX_ST%s" % (DB, "_H" if d else "")
        cnt = ", ".join("count_if(upper(trim(C049)) = '%s') N%d" % (v, i) for i, v in enumerate(STFX_STATUS))
        sel = ["n.N%d C%03d" % (i, STFX_FIRST + i) for i in range(len(STFX_STATUS))] + ["n.NT C%03d" % (STFX_FIRST + len(STFX_STATUS))]
        return ("(select t.*, %s from %s t left join (select coalesce(upper(trim(C001)), 'TOTAL') K, %s, count(*) NT from %s"
                " where nullif(trim(C001), '') is not null and upper(trim(C001)) <> 'TOTAL'%s group by rollup(upper(trim(C001)))) n"
                " on n.K = upper(trim(t.C001))) t" % (", ".join(sel), t, cnt, base, " and AS_OF = %(asof)s" if d else ""))

try:   # ST FLR FIX DETAILS (ST_FLR_FIX DETAIL UPDATED.xlsx layout: 01-ST_FLR_FIX floor wise + 02-ST_WISE_SUMMARY), PULSE.STFX_* built in
    # Snowflake from the retail app's Retail Planning > ST FLR FIX (build_stfx.py, TASK_V2PULSE_STFX), in Retail Planning > PLANNING
    STFX = StfxPack("stfx", "/api/v1/st-flr-fix-details", "/st-flr-fix-details", "stfx_spec.json", {"": "/PLANNING/ST FLR FIX DETAILS",
                "GAP": "/REPORT FORMATS/GAP RPT/ST FLR FIX DETAILS"}, [],
                "ST FLR FIX Details", tree="custom:retailplanning", owner="RETAIL_OPS", new_folders=True, exclusive=True)   # was Retail Operations > RETAIL PLANNING until 15-Dec-2026
    stfx_router = STFX.router
except FileNotFoundError:
    STFX, stfx_router = None, APIRouter()


# LAYOUT ACT GND VS INSTALLED GND (22-Dec-2026, user: the two LAYOUT VS INSTD gap reports - STORE GAP and ST-FLR GAP - "in the
# ST FLR FIX Details format, two reports in one report as two tabs"): the ST FLR FIX Details page (Excel-style sheet tabs,
# Territory / Zone / Cluster / Store filter, report date, grouped headers, export) with the gap figures of the explorers
# "lo:gnd-gap-st" / "lo:gnd-gap-flr" (mis_pln_explorers.py): LAYOUT ACT GND = ST FLR FIX Details floor sheet (PULSE.STFX_FLR_H,
# the report date's copy), RETAIL VETTING / FINAL-ST-FLR- ACT PHYSICAL FIX block; INSTALLED GND = MRST floor installed fixtures
# (PULSE.V_PLN_M_ST_FLOOR, the DFS store-floor master, live - no daily copy). Floors matched on store + floor (full join).
# Live SQL, no table of its own: each sheet's "table" is a subquery (LggPack._src). One library link (STORE GAP opens first,
# ST-FLR GAP a tab of the page) in Retail Planning > PLANNING > LAYOUT > LAYOUT VS INSTD, replacing the two explorer links.
_LGG_ACT = [("C028", "WALL GND"), ("C029", "FLOOR GND"), ("C030", "IMP GND"), ("C031", "TTL DISC TBLE"), ("C033", "DISC QTY-1"),
            ("C035", "DISC QTY-2"), ("C037", "DISC QTY-3"), ("C038", "TW GLS CNTR"), ("C039", "PILLAR GND")]
# short group headings (22-Dec-2026 user: "fix the layout - columns, rows, text alignment"): the sources are in the page header
_LGG_G_INST, _LGG_G_LAY, _LGG_G_GAP = ("MRST", "LAYOUT ACT GND", "GAP (LAYOUT - INSTALLED)")
_LGG_STAT = ("case when HAS_LAY = 0 then 'NO LAYOUT (NOT IN ST FLR FIX)' when HAS_INST = 0 then 'NO INSTALLED (NOT IN MRST)'"
             " when coalesce(TTL, 0) = coalesce(INST, 0) then 'MATCH' when coalesce(TTL, 0) > coalesce(INST, 0)"
             " then 'LAYOUT MORE THAN INSTALLED' else 'LAYOUT LESS THAN INSTALLED' end")
_LGG_BOTH = "HAS_LAY = 1 and HAS_INST = 1"
_LGG_HEAD = [("ST CD", "text", "ST_CD"), ("ST NM", "text", "ST_NM"), ("TERRITORY", "text", "TER"), ("ZONE", "text", "ZN"),
             ("CL", "text", "CL"), ("CM", "text", "CM"), ("ST OP DT", "date", "OPDT")]
# sheet key -> [(name, group or None, fmt, SQL over the joined row x, summed in the TOTAL row)]
_LGG_COLS = {
    "ST": [(n, None, f, e, False) for n, f, e in _LGG_HEAD] + [
        ("FLOORS", None, "num", "N_FLR", True), ("ACT STATUS", None, "text", "ACT_STATUS", False),
        ("GAP STATUS", None, "text", _LGG_STAT, False), ("INSTALLED GND", _LGG_G_INST, "num", "INST", True),
        ("TTL FIX", _LGG_G_LAY, "num", "TTL", True), ("DC- GND", _LGG_G_LAY, "num", "DCG", True),
        ("DC PROCESS GND", _LGG_G_LAY, "num", "DCP", True),
        ("TTL FIX + DC", _LGG_G_LAY, "num", "coalesce(TTL, 0) + coalesce(DCG, 0) + coalesce(DCP, 0)", True),
        ("DIFF TTL FIX", _LGG_G_GAP, "num", "iff(%s, coalesce(TTL, 0) - coalesce(INST, 0), null)" % _LGG_BOTH, True),
        ("DIFF TTL FIX + DC", _LGG_G_GAP, "num",
         "iff(%s, coalesce(TTL, 0) + coalesce(DCG, 0) + coalesce(DCP, 0) - coalesce(INST, 0), null)" % _LGG_BOTH, True),
        ("FLOORS WITH GAP", _LGG_G_GAP, "num", "N_GAP", True)],
    "FLR": [(n, None, f, e, False) for n, f, e in _LGG_HEAD] + [
        ("FLR", None, "text", "FL", False), ("ACT STATUS", None, "text", "ACT_STATUS", False),
        ("GAP STATUS", None, "text", _LGG_STAT, False), ("INSTALLED GND", _LGG_G_INST, "num", "INST", True),
        ("TTL FIX", _LGG_G_LAY, "num", "TTL", True)] + [(n, _LGG_G_LAY, "num", "A_" + c, True) for c, n in _LGG_ACT] + [
        ("DC- GND", _LGG_G_LAY, "num", "DCG", True), ("DC PROCESS GND", _LGG_G_LAY, "num", "DCP", True),
        ("TTL FIX + DC", _LGG_G_LAY, "num", "coalesce(TTL, 0) + coalesce(DCG, 0) + coalesce(DCP, 0)", True),
        ("DIFF TTL FIX", _LGG_G_GAP, "num", "iff(%s, coalesce(TTL, 0) - coalesce(INST, 0), null)" % _LGG_BOTH, True),
        ("DIFF TTL FIX + DC", _LGG_G_GAP, "num",
         "iff(%s, coalesce(TTL, 0) + coalesce(DCG, 0) + coalesce(DCP, 0) - coalesce(INST, 0), null)" % _LGG_BOTH, True)],
}


# 22-Dec-2026 (user: "the format of LAYOUT ACT GND VS INSTALLED GND as the BGV TRACKER REPORT, no dashboard options, only the table"):
# the BGV TRACKER page (no Excel outline / Group columns / Territory-Zone filter bar), S.NO first, navy headings, GAP STATUS coloured
_LGG_HEADING = {"bg": "#1F4E78", "fg": "#FFFFFF"}
_LGG_RULES = {"GAP STATUS": [["eq", "MATCH", "good"], ["has", "LAYOUT", "bad"], ["has", "NO ", "warn"]]}
# column widths (px) and alignment of the BGV-format gap pages (also igg.py; user 22-Dec-2026: "fix the layout structure - columns,
# rows and text alignment"): every column a set width so the headings stay on 1-2 lines and the rows line up; short codes centred,
# names / statuses left, figures right (sopchk/app.js "cw" / "al")
GAP_LAYOUT = {"S.NO.": (95, "c"), "ST CD": (85, "c"), "ST NM": (170, "l"), "RDC": (70, "c"), "TERRITORY": (90, "c"), "ZONE": (80, "c"),
              "CL": (100, "c"), "CM": (170, "l"), "ST OP DT": (100, "c"), "FLR": (60, "c"), "ACT STATUS": (130, "l"),
              "GAP STATUS": (230, "l"), "DIV": (70, "c"), "SUB DIV": (90, "c"), "MAJ CAT": (190, "l"), "GAP": (70, "c")}


def gap_layout(name, fmt):
    cw, al = GAP_LAYOUT.get(name, (100, "r" if fmt == "num" else "l"))
    return {"cw": cw, "al": al}


def _lgg_sheet(key, sheet, kind, title, **more):
    cols = [dict({"name": "S.NO.", "groups": [], "fmt": "text", "col": "C001"}, **_LGG_HEADING, **gap_layout("S.NO.", "text"))]
    cols += [dict({"name": n, "groups": [g] if g else [], "fmt": f, "col": "C%03d" % (i + 2)}, **_LGG_HEADING, **gap_layout(n, f),
                  **({"sum": True} if t else {}), **({"rules": _LGG_RULES[n]} if n in _LGG_RULES else {}))
             for i, (n, g, f, _e, t) in enumerate(_LGG_COLS[key])]
    return dict({"key": key, "sheet": sheet, "kind": kind, "title": title, "table": "LGG_" + key, "depth": 2, "store_col": "C002",
                 "rows": 3000, "export": True, "columns": cols}, **more)


_LGG_SPEC = {
    "source": "ST FLR FIX Details (Retail app > Retail Planning > ST FLR FIX, PULSE.STFX_FLR_H for the report date) vs MRST floor "
              "installed fixtures (DFS store-floor master, PULSE.V_PLN_M_ST_FLOOR, live)",
    "loaded_at": "", "meta_table": "STFX_META", "xlsx": {"tot": "#FBE4D5"},
    "sheets": [_lgg_sheet("ST", "STORE GAP", "one", "LAYOUT ACT GND VS INSTALLED GND - store gap (store totals, DIFF = LAYOUT - INSTALLED)",
                          link_title="LAYOUT ACT GND VS INSTALLED GND", matrix="gap", mkind="detail"),
               _lgg_sheet("FLR", "ST-FLR GAP", "detail",
                          "LAYOUT ACT GND VS INSTALLED GND - store floor gap (every LAYOUT GND type, DIFF = LAYOUT - INSTALLED)",
                          nolink=True)],
}


def _lgg_src(key, d):
    """The sheet as a subquery: C001.. in the spec's column order, ROW_NO (TOTAL row 0) and AS_OF (the ST FLR FIX day read)."""
    day = "%(asof)s" if d else "(select max(AS_OF) from %sSTFX_FLR_H)" % DB
    lay = "%sSTFX_FLR_H where AS_OF = %s and nullif(trim(C001), '') is not null and upper(trim(C001)) <> 'TOTAL'" % (DB, day)
    acts = "".join(", sum(%s) A_%s" % (c, c) for c, _n in _LGG_ACT)
    a = ("select trim(C001) ST_CD, trim(to_varchar(C009)) FL, sum(C027) TTL, sum(C040) DCG, sum(C041) DCP%s,"
         " max(nullif(trim(C052), '')) ACT_STATUS from %s group by 1, 2" % (acts, lay))
    h = ("select trim(C001) ST_CD, max(C002) ST_NM, max(C004) TER, max(C003) ZN, max(C005) CL, max(C006) CM, max(C007) OPDT"
         " from %s group by 1" % lay)
    i = ("select trim(ST_CD) ST_CD, trim(FL) FL, round(max(INSTALLED_FIX), 0) INST, max(UPDATE_DT) INST_UPD from %sV_PLN_M_ST_FLOOR"
         " where nullif(trim(ST_CD), '') is not null group by 1, 2" % DB)
    f = ("select coalesce(a.ST_CD, i.ST_CD) ST_CD, coalesce(a.FL, i.FL) FL, i.INST, i.INST_UPD, a.TTL, a.DCG, a.DCP%s, a.ACT_STATUS,"
         " iff(a.ST_CD is null, 0, 1) HAS_LAY, iff(i.ST_CD is null, 0, 1) HAS_INST from a full join i on i.ST_CD = a.ST_CD and i.FL = a.FL"
         % "".join(", a.A_%s" % c for c, _n in _LGG_ACT))
    if key == "ST":   # the store's floors added up, the gap worked out on the store totals
        g = ("select ST_CD, null FL, sum(INST) INST, max(INST_UPD) INST_UPD, sum(TTL) TTL, sum(DCG) DCG, sum(DCP) DCP,"
             " listagg(distinct coalesce(ACT_STATUS, iff(HAS_LAY = 0, null, 'BLANK')), ' / ')"
             " within group (order by coalesce(ACT_STATUS, iff(HAS_LAY = 0, null, 'BLANK'))) ACT_STATUS,"
             " max(HAS_LAY) HAS_LAY, max(HAS_INST) HAS_INST, count(*) N_FLR,"
             " sum(iff(HAS_LAY = 1 and HAS_INST = 1 and coalesce(TTL, 0) <> coalesce(INST, 0), 1, 0)) N_GAP from f group by 1")
        status = "coalesce(nullif(g.ACT_STATUS, ''), 'NOT IN ST FLR FIX')"
        order = "x.ST_CD"
    else:
        g = "select * from f"
        status = "coalesce(g.ACT_STATUS, iff(g.HAS_LAY = 0, 'NOT IN ST FLR FIX', 'BLANK'))"
        order = "x.ST_CD, try_to_number(x.FL) nulls last, x.FL"
    # names / hierarchy: the ST FLR FIX sheet's own, else (a store only in MRST) the store master and the app's hierarchy
    x = ("select g.* exclude (ACT_STATUS), %s ACT_STATUS, coalesce(h.ST_NM, s.ST_NM, g.ST_CD) ST_NM, coalesce(h.TER, v.TER) TER,"
         " coalesce(h.ZN, v.ZN) ZN, coalesce(h.CL, v.CL) CL, h.CM, h.OPDT from g left join h on h.ST_CD = g.ST_CD"
         " left join (select trim(ST_CD) SC, max(ST_NM) ST_NM from %sV_PLN_STORE group by 1) s on s.SC = g.ST_CD"
         " left join (select upper(trim(STORE_CODE)) SC, max(TERRITORY_CODE) TER, max(ZONE_CODE) ZN, max(CLUSTER_CODE) CL"
         " from %sV_STORE_HIERARCHY group by 1) v on v.SC = upper(g.ST_CD)" % (status, DB, DB))
    cols = _LGG_COLS[key]
    body = ", ".join("%s C%03d" % (e, n + 2) for n, (_nm, _g, _f, e, _t) in enumerate(cols))
    tot = ", ".join(("sum(C%03d)" % (n + 2) if t else "null") + " C%03d" % (n + 2) for n, (_nm, _g, _f, _e, t) in enumerate(cols))
    # C001 = S.NO. (TOTAL on the total row, as the BGV TRACKER REPORT)
    return ("(with a as (%s), h as (%s), i as (%s), f as (%s), g as (%s), x as (%s),"
            " b as (select %s, row_number() over (order by %s) ROW_NO, to_date(%s) AS_OF from x)"
            " select to_varchar(ROW_NO) C001, b.* from b union all select 'TOTAL', %s, 0 ROW_NO, max(AS_OF) AS_OF from b) t"
            % (a, h, i, f, g, x, body, order, day, tot))


class LggPack(Pack):
    def _src(self, s, d):
        return _lgg_src(s["key"], d)

    def seed(self, cur, *a, **k):
        """Pack.seed, then the two explorer links this report replaces taken out of every LAYOUT VS INSTD folder (Pack's own "drop"
        works on top-level folders only; this one is nested). The explorers stay in the catalog and open by their URL."""
        super().seed(cur, *a, **k)
        cur.execute("delete from nav.item i using nav.folder f, rpt.report r where f.id = i.folder_id and r.id = i.report_id"
                    " and lower(f.name) = 'layout vs instd' and r.code = any(%s)", (list(self.drop),))


LGG = LggPack("lgg", "/api/v1/layout-gnd-gap", "/layout-gnd-gap", _LGG_SPEC, {"": "/PLANNING/LAYOUT/LAYOUT VS INSTD"},
              ["pln-lo-gnd-gap-st", "pln-lo-gnd-gap-flr"], "Layout vs Installed GND", tree="custom:retailplanning", owner="RETAIL_OPS",
              exclusive=True)
lgg_router = LGG.router


try:   # VV ARTICLE WORKING REPORT (ZONE / REGION / CLUSTER / ST-WISE / SUMMARY), PULSE.VVX_* built in Snowflake from the retail app's VV article
    # list + actions (KARMA_FEED.SP_VV_FEED, build_vvx_sql.py, TASK_V2PULSE_VVX), in Retail Operations > REPORTS > VV ARTICLE
    VVX = Pack("vvx", "/api/v1/vv-article-report", "/vv-article-report", "vvx_spec.json", {"": "/REPORTS/VV ARTICLE"}, [], "VV Article Report",
               new_folders=True, exclusive=True)
    vvx_router = VVX.router
except FileNotFoundError:
    VVX, vvx_router = None, APIRouter()


try:   # VV MAJ CAT WORKING REPORT (ZONE / REGION / CLUSTER / ST-WISE / SUMMARY), PULSE.VVM_* built in Snowflake from the retail app's VV maj-cat
    # list + actions (KARMA_FEED.SP_VVM_FEED, build_vvm_sql.py, TASK_V2PULSE_VVM), in Retail Operations > REPORTS > VV MAJ CAT
    VVM = Pack("vvm", "/api/v1/vv-majcat-report", "/vv-majcat-report", "vvm_spec.json", {"": "/REPORTS/VV MAJ CAT"}, [], "VV Maj Cat Report",
               new_folders=True, exclusive=True)
    vvm_router = VVM.router
except FileNotFoundError:
    VVM, vvm_router = None, APIRouter()


try:   # EMP WISE YN (SUMMARY / EMP WISE / DAY WISE / ST WISE / SM..ELECTRICIAN WISE), PULSE.EYN_* built in Snowflake from the retail app's Karma
    # Yes/No submissions + HRMS master / attendance (build_eyn_sql.py, TASK_V2PULSE_EYN), in Retail Operations > REPORTS > EMP WISE YN
    EYN = Pack("eyn", "/api/v1/emp-wise-yn", "/emp-wise-yn", "eyn_spec.json", {"": "/REPORTS/EMP WISE YN"}, [], "Emp Wise Yes/No",
               new_folders=True, exclusive=True)
    eyn_router = EYN.router
except FileNotFoundError:
    EYN, eyn_router = None, APIRouter()


try:   # HR DASHBOARD ONE LINER (HR DASHBOARD / CLUSTER / REG / ZONE WISE, ST SEAT WISE RAW, EMP MASTER, PUNCH DETAIL), PULSE.HRD_* built in Snowflake from HRMS
    # (employee view, seat master, attendance) + Karma uniform checklists (snowflake/hr-dashboard/build_hrd_sql.py, TASK_V2PULSE_HRD), in Retail Operations > HR
    # 31-Dec-2026 the one-liner's Filter button and chart clicks (rsmp/oneliner.js "drill"): the active stores behind the ZONE tab, with
    # the ZONE and ZM NM the tab is built by (OPSD_STORE) - a hidden sheet, so the DASH tab and its export stay as they are
    class HrdPack(Pack):
        def _src(self, s, d):
            t = super()._src(s, d)
            if s["key"] not in ("DASH", "ZONE_ST"):
                return t
            return ("(select t.*, o.OLZ, o.OLM from %s t left join (select upper(STORE_CODE) OST, any_value(ZONE_LABEL) OLZ, any_value(ZH) OLM"
                    " from %sOPSD_STORE group by 1) o on o.OST = upper(t.C001) and t.C005 = 'ACTIVE'%s) t"
                    % (t, DB, " where t.C005 = 'ACTIVE'" if s["key"] == "ZONE_ST" else ""))

    _hrd = _load_spec("hrd_spec.json")
    _dash = next(s for s in _hrd["sheets"] if s["key"] == "DASH")
    next(s for s in _hrd["sheets"] if s["key"] == "ZONE")["drill"] = "ZONE_ST"
    _hrd["sheets"].append(dict(copy.deepcopy(_dash), key="ZONE_ST", sheet="ACTIVE STORES", title="HR Dashboard One Liner - Active Stores",
                               nolink=True, hidden=True, book=False))
    _hrd["sheets"][-1]["columns"] += [{"col": "OLZ", "groups": [], "name": "ZONE", "fmt": "text"}, {"col": "OLM", "groups": [], "name": "ZM NM", "fmt": "text"}]
    _dash["columns"] += [dict(c, omit=True) for c in _hrd["sheets"][-1]["columns"][-2:]]   # the DASH tab: for the zone filter only, not shown or exported
    HRD = HrdPack("hrd", "/api/v1/hr-dashboard", "/hr-dashboard", _hrd, {"": "/HR"}, [], "HR Dashboard One Liner",
               new_folders=True, exclusive=True)
    hrd_router = HRD.router
except FileNotFoundError:
    HRD, hrd_router = None, APIRouter()


try:   # DO vs Scanning - DONE DH24 (01-MSA - DO-VS-SCANNING-DONE xlsb layout: DONE + DATA), PULSE.MSAX_* built in Snowflake (build_msax_sql.py), in SCM > DO VS SCANNING
    MSAX = Pack("msax", "/api/v1/do-vs-scanning", "/do-vs-scanning", "msax_spec.json", {"": "DO VS SCANNING"}, [], "DO vs Scanning",
                tree="WAREHOUSE", new_folders=True)
    msax_router = MSAX.router
except FileNotFoundError:
    MSAX, msax_router = None, APIRouter()


try:   # Karma app Projects (PENDING = not completed / COMPLETED), live views PULSE.KPRJ_* over KARMA.PROJECTS_REPORT, in Central > KARMA > Project
    KPRJ = Pack("kprj", "/api/v1/karma-projects", "/karma-projects", "kprj_spec.json", {"": "KARMA/Project"}, [], "Karma Projects",
                tree="central", new_folders=True, owner="IT_ADMIN")
    kprj_router = KPRJ.router
except FileNotFoundError:
    KPRJ, kprj_router = None, APIRouter()


try:   # FUNCTION WISE T-CODE MASTER (IT xlsx, sheet FUNCTION), Snowflake PULSE.TCODE_MASTER + PULSE.TCODE_<DEPT> views (2026-11-10),
    # in Reports > TCode: one folder per department, each with its department's sheet (overrides.js shows it in the folder)
    _tc_spec = _load_spec("tcode_spec.json")
    TCODE = Pack("tcode", "/api/v1/tcode-master", "/tcode-master", "tcode_spec.json",
                 {s["folder"]: s["folder"] for s in _tc_spec["sheets"] if s.get("folder")}, [], "T-Code Master",
                 tree="custom:tcode", new_folders=True, owner="IT_ADMIN")
    tcode_router = TCODE.router
except FileNotFoundError:
    TCODE, tcode_router = None, APIRouter()


try:   # MAKER CHECKER matrix (MAKER CHECKER.xlsx, SCM), Snowflake PULSE.MAKER_CHECKER + PULSE.MKCK_<DEPT> views (2026-11-26),
    # in Reports > Maker-Checker: one folder per department, like TCode (overrides.js PANELS shows the rows in the folder)
    _mk_spec = _load_spec("mkck_spec.json")
    MKCK = Pack("mkck", "/api/v1/maker-checker", "/maker-checker", "mkck_spec.json",
                {s["folder"]: s["folder"] for s in _mk_spec["sheets"] if s.get("folder")}, [], "Maker-Checker",
                tree="custom:makerchecker", new_folders=True, owner="IT_ADMIN")
    mkck_router = MKCK.router
except FileNotFoundError:
    MKCK, mkck_router = None, APIRouter()


# Karma app reports (build_karma_reports.py): live views PULSE.K<EMP|YND|TSK|ISS>_* over KARMA.*_REPORT (Karma sync ~04:00 IST),
# each in its own folder under Central > KARMA, one liner dashboards + the detail sheet
KARMA_PACKS = []
for _code, _page, _folder, _tag in (("kemp", "/karma-emp-report", "KARMA/Emp Report", "Karma Emp Report"),
                                    ("kynd", "/karma-detailed", "KARMA/Detailed", "Karma Detailed"),
                                    ("ktsk", "/karma-all-tasks", "KARMA/All Tasks", "Karma All Tasks"),
                                    ("kiss", "/karma-all-issues", "KARMA/All Issues", "Karma All Issues"),
                                    # the 4 issue trackers (build_issue_trackers_pulse.py): *_ISSUE_TRACKER-RPT workbook tabs, live PULSE.I<CEN|ADM|PRD|BAR>_*
                                    ("icen", "/karma-central-issue-tracker", "KARMA/All Issues/Central Issue Tracker", "Central Issue Tracker"),
                                    ("iadm", "/karma-admin-issue-tracker", "KARMA/All Issues/Admin Issue Tracker", "Admin Issue Tracker"),
                                    ("iprd", "/karma-product-issue-tracker", "KARMA/All Issues/Product Issue Tracker", "Product Issue Tracker"),
                                    ("ibar", "/karma-barcode-issue-tracker", "KARMA/All Issues/Barcode Issue Tracker", "Barcode Issue Tracker")):
    try:
        KARMA_PACKS.append(Pack(_code, "/api/v1" + _page, _page, _code + "_spec.json", {"": _folder}, [], _tag,
                                tree="central", new_folders=True, owner="IT_ADMIN"))
    except FileNotFoundError:
        pass
karma_routers = [p.router for p in KARMA_PACKS]


try:   # CCTV MONITORING REPORT (the 13 sheets of CCTV MONITORING REPORT <MON>-<YYYY>.xlsb, workbook colours), live views PULSE.CCTVX_* over the
    # retail app's CCTV module (KARMA_FEED.SP_CCTV_FEED, build_cctvx.py), in Audit > CCTV
    CCTVX = Pack("cctvx", "/api/v1/cctv-monitoring", "/cctv-monitoring", "cctvx_spec.json", {"": "/REPORT FORMATS/CCTV", "GAP": "/REPORT FORMATS/GAP RPT/CCTV"}, [], "CCTV Monitoring",
                 tree="AUDIT", new_folders=True, exclusive=True)
    cctvx_router = CCTVX.router
except FileNotFoundError:
    CCTVX, cctvx_router = None, APIRouter()


# Retail Operations > PROJECT TRACKER / TASK TRACKER / ISSUE TRACKER: the Central > KARMA Project / All Tasks / All Issues pages filtered to
# Retail Operations (views PULSE.RPRJ_* / RTSK_* / RISS_* from PULSE.SP_KARMA_RO_VIEWS; build_karma_ro_pages.py writes the specs)
RO_KARMA_PACKS = []
for _code, _page, _folder, _tag in (("rprj", "/retail-ops-project-tracker", "/PROJECT TRACKER", "Retail Ops Project Tracker"),
                                    ("rtsk", "/retail-ops-task-tracker", "/TASK TRACKER", "Retail Ops Task Tracker"),
                                    ("riss", "/retail-ops-issue-tracker", "/ISSUE TRACKER", "Retail Ops Issue Tracker")):
    try:
        RO_KARMA_PACKS.append(Pack(_code, "/api/v1" + _page, _page, _code + "_spec.json", {"": _folder}, [], _tag))
    except FileNotFoundError:
        pass
ro_karma_routers = [p.router for p in RO_KARMA_PACKS]


def seed(cur, rid=None):
    SOP.seed(cur)
    for p in (YN, GND, ITPT, AUDX, OPSD, LART, PRODX, STFX, LGG, VVX, VVM, EYN, HRD, MSAX, KPRJ, TCODE, MKCK, *KARMA_PACKS, *RO_KARMA_PACKS, CCTVX):
        if p:
            p.seed(cur)
    from . import dwrxlx   # Planning > SALE PLAN > DAY-WISE RXL TD-MTD SALES SUMMARY (the uploaded workbook as is)
    dwrxlx.seed(cur)
    from . import mis_plnprj_explorer   # Planning > PROJECT/TASK TRACKER > PLANNING - PROJECT TRACKER 2026-27 (31-Dec-2026, Excel grid + upload)
    mis_plnprj_explorer.seed(cur)
    from . import rocards   # Retail Operations > DASHBOARD CARD REPORTS: the Retail Ops Dashboard cards as reports (17-Dec-2026)
    rocards.seed(cur)
    from . import itinfra   # IT > IT INFRA REPORT (+ a link in Retail Operations > FUNCTION > IT), 18-Dec-2026
    itinfra.seed(cur)
    from . import instfix   # Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > INSTALLED FIXTURE VS BGT FIX GAP REPORT (15-Dec-2026)
    if instfix.INSTFIX:
        instfix.INSTFIX.seed(cur)
    from . import gndgx   # Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > GND GAP REPORT (L-ART layout, 15-Dec-2026)
    gndgx.seed(cur)
    from . import fxgp   # Retail Planning > PLANNING > LAYOUT > PAN-INDIA INST VS BGT FIX (live from MRST, 21-Dec-2026)
    fxgp.seed(cur)
    from . import igg   # LAYOUT > PAN-INDIA INST VS BGT FIX / INSTALLED VS ALLOCATION: installed GND vs current / allocation gaps (22-Dec-2026)
    igg.seed(cur)
    from . import mis_asn_explorers   # PO COMT > ASN > ASN DETAILED REPORT, the MIS grid /mis/asn-report (16-Dec-2026)
    mis_asn_explorers.seed(cur)
    from . import mis_pp_explorers   # PO COMT > PP > PP SAMPLE DETAILED / SUMMARY REPORT + DASHBOARD (16-Dec-2026)
    mis_pp_explorers.seed(cur)
    from . import mis_sampling   # PO COMT > PP > SAMPLING PRODUCTIVITY - ONE LINER / DETAIL, /mis/sampling-* (24-Dec-2026)
    mis_sampling.seed(cur)
    from . import mis_ppt_explorers   # PO COMT > PRESENTATION > PRESENTATION DETAILED REPORT, /mis/ppt-report (22-Dec-2026)
    mis_ppt_explorers.seed(cur)
    from . import mis_vgrt_explorers   # PO COMT > VENDOR GRT > detailed / summary / dashboard, /mis/vgrt-* (22-Dec-2026)
    mis_vgrt_explorers.seed(cur)
    from . import mis_vmeet   # PO COMT > VENDOR MEETING > NEXT 7 DAYS VENDOR MEETING, /mis/vmeet-summary (23-Dec-2026)
    mis_vmeet.seed(cur)
    from . import mis_vmeet_detail   # PO COMT > VENDOR MEETING > VENDOR MEETING DETAILED REPORT, /mis/vmeet-report (23-Dec-2026)
    mis_vmeet_detail.seed(cur)
    from . import bgvx   # Retail Support > DEPT STRUCTURE > 03-RETAIL HR > BGV TRACKER REPORT (15-Dec-2026)
    bgvx.seed(cur)
    from . import itrk   # Retail Support > DEPT STRUCTURE > 03-RETAIL HR > INTERVIEW > RETAIL INTERVIEW TRACKER (22-Dec-2026)
    itrk.seed(cur)
    from . import kkra   # Central > KARMA > KRA > KRA - PLANNED VS FILLED TASKS (31-Dec-2026)
    kkra.seed(cur)
    from . import pkit   # Retail Support > ISSUE TRACKER > PAN INDIA KARMA ISSUE TRACKER (24-Dec-2026)
    pkit.seed(cur)
    from . import bfit   # Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT > BENCH SM & ASM FITMENT GAP REPORT (23-Dec-2026)
    bfit.seed(cur)
    from . import hralign   # Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT > 4 ALIGNMENT gap reports (31-Dec-2026)
    hralign.seed(cur)
    from . import mis_plng_nat_explorer   # Planning > PLANNOGRAM & DPN > PLANOGRAM — NATIONAL MODEL as an Excel grid (24-Dec-2026)
    mis_plng_nat_explorer.seed(cur)
    from . import mis_plng_bom_explorer   # + ST BOM / ST BOM SUMMARY / CO BOM SUMMARY as Excel grids (28-Dec-2026)
    mis_plng_bom_explorer.seed(cur)
    from . import krvwrs   # Retail Support > Y/N: KARMA REVIEW Y/N - DEPARTMENT / SUB-DEPT WISE, Detailed (24-Dec-2026)
    krvwrs.seed(cur)
    from . import docgx   # Retail Support > DEPT STRUCTURE > 03-RETAIL HR > DOCUMENT COLLECTION TRACKER (15-Dec-2026)
    docgx.seed(cur)
    from . import bdsd   # BD > MASTER > SD REPORT + SD AREA MISMATCH GAP, territory / zone / region / store wise (22-Dec-2026)
    bdsd.seed(cur)
    from . import bdstore   # BD > MASTER / PROJECT / ISSUE TRACKER: the store-wise BD sheets, territory / zone / region / store wise (22-Dec-2026)
    bdstore.seed(cur)
    from . import bmtt   # B&M > TASK TRACKER > TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) (16-Dec-2026)
    bmtt.seed(cur)
    try:   # Audit > AUDIT-COCKPIT: link to the CEO-style Audit Cockpit page (audit_cockpit.py), after the Audit folders exist
        from . import audit_cockpit
        audit_cockpit.seed(cur)
    except ImportError:
        pass
