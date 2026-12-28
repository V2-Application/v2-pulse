"""PLANOGRAM - ST BOM, ST BOM SUMMARY and CO BOM SUMMARY as MIS Excel grids (28-Dec-2026, V65022: "change the format of this like
you did for PLANOGRAM - NATIONAL MODEL"): the masters planogram2-st-bom / -st-bom-summary / -co-bom-summary (planogram2_reports.py)
on the explorer page CURRENT MRST DISPLAY GAP and PLANOGRAM - NATIONAL MODEL use (mis_plng_nat_explorer.py) - heading bands over the
columns, a frozen key column, Excel filter row, column / row selection, admin layout save and Excel download.

  page /mis/plng-st-bom          PULSE.V_PLNG2_ST_BOM          sheet 04-ST BOM, one row per store x MAJ CAT x month
  page /mis/plng-st-bom-summary  PULSE.V_PLNG2_ST_BOM_SUMMARY  sheet 05-ST BOM-SUMMARY, one row per store x accessory item x month
  page /mis/plng-co-bom-summary  PULSE.V_PLNG2_CO_BOM_SUMMARY  sheet 06-CO-BOM SUMMARY, one row per accessory item x month

DATA: the same live views the masters read (DFS Planogram uploads; nothing built or scheduled). One grid row = one row of the view,
in the sheet's order (MONTH NO, then EXCEL ROW / SR NO). Columns and headings = the masters' own lists (ST_ALL, STS_ALL, CO_COLS); a
heading "ACC BOM / SHELF" is band ACC BOM over column SHELF, the others sit under the band of OWN_BAND. MONTH (DEC-2026 ... or SHEET)
is a column and a drill level: filter it for one month. TOTAL / SUB TOTAL: quantities summed; ST AREA = MAX (one figure per store),
BGT FIX% averaged (a sum of shares means nothing over stores / months).

LIBRARY: Planning (MERCH) > PLANNOGRAM & DPN: each card opens its grid (seed() below, from sopchk.seed) in place of the master's card
(planogram2_reports.XL_REPLACED keeps the masters defined, not filed). Not on a local run with PULSE_SKIP_DEPLOY_FOLDERS=1 - the live
library changes when the deployed server, which has the pages, starts."""
import collections
import os
import re
import time

from .mis_explorer_engine import Explorer, make_reader
from .planogram2_reports import ST_ALL, ST_TEXT, STS_ALL, STS_TEXT, CO_COLS, TREE, FOLDER

SCH = "V2RETAIL.PULSE"
HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|COMBINATION|MAJ_CAT|FATHER_ATTR|CHILD_ATTR|CHILD_ATTR_2|ART_DESC)$")


def _lv(*keys):
    """LEVELS from (key, label, column) - the drill levels and filter pills."""
    return collections.OrderedDict((k, (lab, col, None)) for k, lab, col in keys)


# one dict per grid: page / api / engine key, master + its library code, the view, columns [(col, sheet heading, kind)] with kind
# d = text (a dimension), m = number; the band of a column whose heading has no "BAND / " part; key columns (yellow heading, frozen)
GRIDS = [
    dict(slug="plng-st-bom", key="plngsb", master="planogram2-st-bom", title="PLANOGRAM — ST BOM", stem="PLANOGRAM_ST_BOM",
         view=f"{SCH}.V_PLNG2_ST_BOM", grain=["MONTH_ID", "EXCEL_ROW"], dates=("ST_OP_DATE",),
         cols=[("MONTH", "MONTH", "d")] + [(c, l, "d" if c in ST_TEXT or c == "ST_OP_DATE" else "m") for c, l in ST_ALL],
         band={**{c: "STORE" for c in ("MONTH", "RDC", "ST_CD", "ST_NM", "ST_AREA", "BOOKFOLD_ST_STATUS", "ST_OP_DATE", "STATUS")},
               **{c: "PRODUCT" for c in ("SEG", "DIV", "SUB_DIV", "MAJ_CAT", "COMBINATION", "SSN", "DPN", "DISP_STATUS", "FL")},
               "BGT_FIX": "FIXTURE", "BGT_FIX_PCT": "FIXTURE", "DISP_STK_QTY": "DISPLAY"},
         agg={"ST_AREA": "MAX", "BGT_FIX_PCT": "AVG"}, frozen="_d_MAJ_CAT", yellow={"_d_MAJ_CAT", "m_BGT_FIX", "m_DISP_STK_QTY"},
         levels=_lv(("MONTH", "MONTH", "MONTH"), ("RDC", "RDC", "RDC"), ("ST", "STORE", "ST_NM"), ("SEG", "SEG", "SEG"),
                    ("DIV", "DIV", "DIV"), ("SUB_DIV", "SUB-DIV", "SUB_DIV"), ("MAJ_CAT", "MAJ CAT", "MAJ_CAT"), ("FL", "FL", "FL")),
         presets={"store": ["MONTH", "ST", "DIV", "MAJ_CAT"], "product": ["MONTH", "SEG", "DIV", "SUB_DIV", "MAJ_CAT"]},
         tiles={"T_N": "COUNT(*)", "T_FIX": "SUM(BGT_FIX)", "T_QTY": "SUM(DISP_STK_QTY)"},
         search=["ST_NM", "ST_CD", "MAJ_CAT", "SUB_DIV", "DIV"],
         note="PLANOGRAM - ST BOM: DFS Planogram > ST BOM (sheet 04-ST BOM), the latest loaded batch - the national model spread over "
              "every store, one row per store x MAJ CAT x month with its fixtures and accessory BOM, live. MONTH = each calculated month "
              "or SHEET (as uploaded): filter MONTH for one month. TOTAL / SUB TOTAL: quantities summed, ST AREA = max, BGT FIX% averaged.",
         desc="DFS Planogram > ST BOM (sheet 04-ST BOM) as an Excel grid, like CURRENT MRST: store x MAJ CAT fixtures and accessory BOM "
              "for every month under the sheet's headings - filters, frozen MAJ CAT, column groups, Excel download. Live (changes with "
              "every ST BOM upload in DFS)."),
    dict(slug="plng-st-bom-summary", key="plngss", master="planogram2-st-bom-summary", title="PLANOGRAM — ST BOM SUMMARY",
         stem="PLANOGRAM_ST_BOM_SUMMARY", view=f"{SCH}.V_PLNG2_ST_BOM_SUMMARY", grain=["MONTH_ID", "EXCEL_ROW"], dates=("OP_DT",),
         cols=[("MONTH", "MONTH", "d")] + [(c, l, "d" if c in STS_TEXT or c == "OP_DT" else "m") for c, l in STS_ALL],
         band={**{c: "STORE" for c in ("MONTH", "ST_CD", "STATUS", "TAG_DC", "ST_AREA", "OP_DT", "ST_NM")},
               **{c: "ITEM" for c in ("FATHER_ATTR", "REF_ART", "ARTICLE", "CHILD_ATTR", "CHILD_ATTR_2")},
               "TTL_FIX_ACC_BOM_QTY": "ACC BOM", "ADD_FIX_ACC_BOM_QTY": "ACC BOM",
               **{c: "STOCK" for c in ("BGT_MBQ", "ST_STK", "SHORT_QTY", "EXCESS_QTY")}},
         agg={"ST_AREA": "MAX"}, frozen="_d_ST_NM", yellow={"_d_CHILD_ATTR_2", "m_BGT_MBQ", "m_SHORT_QTY"},
         levels=_lv(("MONTH", "MONTH", "MONTH"), ("TAG_DC", "TAG DC", "TAG_DC"), ("ST", "STORE", "ST_NM"),
                    ("FATHER", "FATHER ATTRIBUTES", "FATHER_ATTR"), ("ITEM", "CHILD ATTRIBUTE 2", "CHILD_ATTR_2")),
         presets={"store": ["MONTH", "ST", "FATHER", "ITEM"], "product": ["MONTH", "FATHER", "ITEM"]},
         tiles={"T_N": "COUNT(*)", "T_MBQ": "SUM(BGT_MBQ)", "T_STK": "SUM(ST_STK)", "T_SHORT": "SUM(SHORT_QTY)"},
         search=["ST_NM", "ST_CD", "CHILD_ATTR_2", "ARTICLE", "FATHER_ATTR"],
         note="PLANOGRAM - ST BOM SUMMARY: DFS Planogram > ST BOM Summary (sheet 05-ST BOM-SUMMARY), the latest loaded batch - one row per "
              "store x accessory item x month: total and additional fixture accessory BOM, BGT MBQ, store stock, short and excess, live. "
              "Filter MONTH for one month. TOTAL / SUB TOTAL: quantities summed, ST AREA = max.",
         desc="DFS Planogram > ST BOM Summary (sheet 05-ST BOM-SUMMARY) as an Excel grid, like CURRENT MRST: store x accessory item - "
              "accessory BOM, BGT MBQ, store stock, short and excess for every month - filters, frozen store, column groups, Excel "
              "download. Live (changes with every ST BOM upload in DFS)."),
    dict(slug="plng-co-bom-summary", key="plngcs", master="planogram2-co-bom-summary", title="PLANOGRAM — CO BOM SUMMARY",
         stem="PLANOGRAM_CO_BOM_SUMMARY", view=f"{SCH}.V_PLNG2_CO_BOM_SUMMARY", grain=["MONTH_ID", "SEQ"], dates=(),
         cols=[("MONTH", "MONTH", "d"), ("SR_NO", "SR NO", "d")] + [(c, l, "m" if c in ("BGT_MBQ", "ST_STK", "ST_SHORT", "ST_EXCESS", "PR")
                                                                    else "d") for c, l in CO_COLS if c not in ("MONTH", "MONTH_ID", "SEQ")],
         band={**{c: "ITEM" for c in ("MONTH", "SR_NO", "FATHER_ATTR", "ARTICLE", "REF_ART", "ART_DESC")},
               **{c: "STOCK" for c in ("BGT_MBQ", "ST_STK", "ST_SHORT", "ST_EXCESS", "PR")}},
         agg={}, frozen="_d_ART_DESC", yellow={"_d_ART_DESC", "m_BGT_MBQ", "m_PR"},
         levels=_lv(("MONTH", "MONTH", "MONTH"), ("FATHER", "FATHER ATTRIBUTES", "FATHER_ATTR"), ("ITEM", "ART DEC", "ART_DESC")),
         presets={"store": ["MONTH", "FATHER", "ITEM"], "product": ["FATHER", "ITEM"]},
         tiles={"T_N": "COUNT(*)", "T_MBQ": "SUM(BGT_MBQ)", "T_STK": "SUM(ST_STK)", "T_PR": "SUM(PR)"},
         search=["ART_DESC", "ARTICLE", "FATHER_ATTR"],
         note="PLANOGRAM - CO BOM SUMMARY: DFS Planogram > CO BOM Summary (sheet 06-CO-BOM SUMMARY) - company level, one row per "
              "accessory item x month: the ST BOM Summary summed over every store - BGT MBQ, store stock, short, excess and PR (= short), "
              "live. Filter MONTH for one month.",
         desc="DFS Planogram > CO BOM Summary (sheet 06-CO-BOM SUMMARY) as an Excel grid, like CURRENT MRST: one row per accessory item "
              "and month - BGT MBQ, store stock, short, excess and PR - filters, frozen item, column groups, Excel download. Live."),
]


def _split(g, col, label):
    """Sheet heading -> (band, column name): 'ACC BOM / SHELF' -> ('ACC BOM', 'SHELF')."""
    parts = [p.strip() for p in label.split(" / ")]
    if len(parts) > 1:
        return parts[0], " ".join(parts[1:])
    return g["band"].get(col, "STORE"), label


def _build(g):
    items = []   # ("d", col, name, band) | ("m", id, col, name, band, sql)
    for c, l, k in g["cols"]:
        b, n = _split(g, c, l)
        if k == "d":
            items.append(("d", c, n, b))
        else:
            fn = g["agg"].get(c, "SUM")
            items.append(("m", "m_" + c, c, n, b, f"ROUND(AVG({c}), 2)" if fn == "AVG" else f"{fn}({c})"))
    dims = [(x[1], x[2]) for x in items if x[0] == "d"]
    meas = [{"id": x[1], "col": x[2], "label": x[3], "kind": "measure", "fmt": "q", "qty": False, "sql": x[5], "band": x[4],
             "shown": True} for x in items if x[0] == "m"]
    view, dates = g["view"], g["dates"]
    # dates as DD-MM-YYYY text (a dimension like the other text columns); CO BOM SUMMARY's SR NO = SEQ as text (SEQ stays the grain)
    rep = ", ".join(f"TO_CHAR({d}, 'DD-MM-YYYY') AS {d}" for d in dates)
    src = (f"(SELECT * REPLACE ({rep}) FROM {view})" if rep else
           f"(SELECT *, SEQ::VARCHAR AS SR_NO FROM {view})" if "SEQ" in g["grain"] else f"(SELECT * FROM {view})")
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in meas:
            groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": gn, "cols": cs} for gn, cs in groups.items()]
        cols = sorted({m["col"] for m in meas} | {c for c, _l in dims} | set(g["grain"]))
        return {"groups": gl, "byId": {c["id"]: c for gg in gl for c in gg["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = read(f"SELECT COUNT(*), COUNT(DISTINCT MONTH), CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE FROM {view}")
        n, nm, td = rows[0] if rows else (0, 0, None)
        td = str(td or "")[:10]
        ready = {"run_id": td, "as_of": td, "status": "OK", "started_at": None, "finished_at": None, "rows": int(n or 0),
                 "requested_by": None, "build_id": f"{td}:{int(n or 0)}:{int(nm or 0)}"}
        val = {"ready": ready if n else None, "latest": ready if n else None, "history": [ready] if n else [],
               "cat": catalogue() if n else None, "notices": [g["note"]]}
        cache.update(at=time.time(), val=val)
        return val

    read, connect = make_reader("mis-" + g["slug"])
    exp = Explorer(
        key=g["key"], prefix="/api/v1/mis/" + g["slug"], name=g["title"], read=read, connect=connect, meta=meta,
        source=lambda ready, keys=None, _s=src: _s, source_label=view.replace("V2RETAIL.", "") + " (DFS Planogram, live)",
        levels=g["levels"], presets=g["presets"], cfg_table=f"{SCH}.{g['stem']}_CFG",   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        # no COUNT(DISTINCT ..) tiles: the Detail grid sums each tile over its rows, so a distinct count came out as the row count
        tile_sql=g["tiles"], grain=g["grain"], first_dims=dims, unique_grain=True, detail_levels=[],
        level_order={k: "1" for k in g["levels"]}, search=g["search"], rank_sql="COUNT(*)", sort_re=r"^$", file_stem=g["stem"])
    engine_config = exp.config

    def layout():
        order, groups = [], []
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            band = x[3] if x[0] == "d" else x[4]
            order.append(cid)
            if groups and groups[-1]["name"] == band:
                groups[-1]["cols"].append(cid)
            else:
                groups.append({"name": band, "cols": [cid]})
        return {"order": order, "groups": groups, "frozen": {g["frozen"]: 1}}

    def formats():
        out = {}
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            f = {"head": dict(HEAD_Y if cid in g["yellow"] else HEAD), "cell": dict(CELL)}
            if x[0] == "d" and LEFT.search(x[1]):
                f["cell"]["al"] = "l"
            if x[0] == "m":
                f["num"] = {"dec": 2 if g["agg"].get(x[2]) == "AVG" else 0, "sep": "in"}
            out[cid] = f
        return out

    def config(refresh=False):
        """Until an admin saves a layout, the sheet's bands and order above are the layout (nothing is written)."""
        v = engine_config(refresh)
        if not v.get("updated_by"):
            v = dict(v, layout=dict(layout(), **(v.get("layout") or {})))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    exp.config = config
    return exp


EXPS = {g["slug"]: _build(g) for g in GRIDS}
routers = [e.router for e in EXPS.values()]
MASTERS = {g["master"] for g in GRIDS}


def _report(cur, g):
    """The grid's report row (code <master>-xl, a link to its page) - made or updated, its id."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s, %s, %s, 'department', 'MERCH', 'Data Platform', 'link', %s, %s, 'report_detail')"
                " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url"
                " returning id", (g["master"] + "-xl", g["title"], g["desc"], "/mis/" + g["slug"],
                                  ["planogram", "dfs", "planning", "bom", "Excel"]))
    return cur.fetchone()["id"]


def seed(cur):
    """Each grid's card in Planning > PLANNOGRAM & DPN, where its master's card was (same place and name), the master's card taken out."""
    # 28-Dec-2026 (user: "all 3 reports should open like" PLANOGRAM - NATIONAL MODEL, i.e. /reports/view/<code>-xl): the report rows
    # are made on every start, also on a local run - not filed anywhere, they only give the master's address a report page to open
    for g in GRIDS:
        _report(cur, g)
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":   # a local run on the live database: no card moved
        return
    for g in GRIDS:
        code = g["master"] + "-xl"
        cur.execute("select f.id from nav.folder f join nav.item i on i.folder_id = f.id left join mst.master m on m.id = i.master_id"
                    " left join rpt.report r on r.id = i.report_id where f.tree = %s and not f.is_archived and (m.code = %s or r.code = %s)"
                    " order by (m.code is null), f.sort_order limit 1", (TREE, g["master"], code))
        f = cur.fetchone()
        if not f:
            cur.execute("select id from nav.folder where tree = %s and section = 'reports' and name = %s and not is_archived"
                        " order by (parent_id is null) desc, sort_order limit 1", (TREE, FOLDER))
            f = cur.fetchone()
        if not f:
            continue
        rid = _report(cur, g)
        cur.execute("select i.sort_order from nav.item i join mst.master m on m.id = i.master_id where i.folder_id = %s and m.code = %s",
                    (f["id"], g["master"]))
        old = cur.fetchone()
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, %s)",
                        (f["id"], rid, old["sort_order"] if old else 20))
        cur.execute("delete from nav.item i using mst.master m where m.id = i.master_id and i.folder_id = %s and m.code = %s",
                    (f["id"], g["master"]))
