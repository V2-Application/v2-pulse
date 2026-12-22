"""VENDOR GRT DETAILED REPORT - the DCs' vendor GRT registers (CLA team Excel: Kolkata DC, Shed-C DC) as MIS Excel grids
(22-Dec-2026, user: "i have this report \\\\10.200.0.10\\dc kolkata\\...\\10- VENDOR GRT\\KOLKATA DC VENDOR GRT REPORT-2026-FINAL.xlsx
there are 2 report file Vender grt dispatch pending and Vender grt dispatch Done create dashboard, summary report, detailed report
inside vender grt under po comt"; then the Shed-C DC: "\\\\10.100.102.3\\dc\\02-SHED-C\\...\\04-VENDOR GRT\\
VENDOR GRT DISP PENDING-DEC-2026.xlsb kindly do it now"), one tab per status. Page /mis/vgrt-report?rpt=<code>, built like the PRESENTATION DETAILED REPORT (mis_ppt_explorers):

    vgrt-pending  DISPATCH PENDING  handed over to CLA, not sent back to the vendor  DAYS PENDING = handover to CLA -> today
    vgrt-done     DISPATCH DONE     sent back to the vendor                          DISPATCH TAT = handover to CLA -> dispatch

One row per GRT line of the sheet (a GRT NO can repeat); DC = KOLKATA / SHED-C (column, drill level, first level by default). GATE ENTRY TO TODAY / TO DISPATCH = days from the gate entry date.

DATA: PULSE.V_DC_VENDOR_GRT (snowflake/vendor-grt/01_v_dc_vendor_grt.sql) = the two sheets read by heading name from
BRONZE.DEPT_DASHBOARD_RAW, which the dept-dashboard copier fills at 10:00 and 18:30 IST from the share folder
(snowflake/dept-dashboards, MASTER.xlsx departments 'DC KOLKATA VENDOR GRT', 'DC SHED-C VENDOR GRT'). The newest copy of
each file is shown (Shed-C: only its newest monthly file). Shed-C's register has no gate entry no. / MAJ CAT / PO / inward
box-qty-value (blank / NOT GIVEN); its DATE is shown as G.E DATE and REC-DT (received by CLA) as HANDOVER DT.

LIBRARY: PO COMT > VENDOR GRT > "VENDOR GRT DETAILED REPORT" (seed() below, run at start-up from sopchk.seed; only into the
existing VENDOR GRT folder, and not on a local run with PULSE_SKIP_DEPLOY_FOLDERS=1)."""
import collections
import os
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
SRC = f"{SCH}.V_DC_VENDOR_GRT"
_read, _connect = make_reader("mis-vgrt-report")

# GRT REASON is free text: a reason group by the first keyword found (same list in the dashboard / summary, mis_vgrt_dashboard)
REASON_GROUPS = [
    ("WRONG / DIFFERENT ARTICLE", ("WRONG", "DIFFERENT", "MISMATCH")),
    ("COLOUR / SHADE", ("COLOUR", "COLOR", "SHADE")),
    ("SAMPLE RETURN", ("SAMPLE",)),
    ("TAG / LABEL / PRINT", ("TAG", "LABEL", "PRINT")),
    ("SIZE / FIT", ("SIZE", "FIT", "MEASUREMENT")),
    ("EXCESS / SHORT", ("EXCESS", "SHORT")),
    ("DAMAGE / DEFECT", ("DAMAGE", "DEFECT", "HOLE", "STAIN", "TORN", "GETTING OFF", "PASTING", "STONE", "QUALITY", "REJECT")),
]
REASON_SQL = ("CASE " + " ".join(
    "WHEN " + " OR ".join(f"UPPER(g.GRT_REASON) LIKE '%{w}%'" for w in words) + f" THEN '{name}'" for name, words in REASON_GROUPS)
    + " WHEN g.GRT_REASON IS NULL THEN 'NOT GIVEN' ELSE 'OTHER' END")


def reason_group(text):
    t = (text or "").upper()
    if not t:
        return "NOT GIVEN"
    for name, words in REASON_GROUPS:
        if any(w in t for w in words):
            return name
    return "OTHER"


# code, tab, WHERE, AGE heading, AGE SQL (days), GATE ENTRY AGE heading, its SQL
RPTS = [
    ("vgrt-pending", "DISPATCH PENDING", "g.STATUS = 'PENDING'", "DAYS PENDING (HANDOVER TO TODAY)",
     "GREATEST(0, DATEDIFF('day', g.HANDOVER_DT, td.D))", "GATE ENTRY TO TODAY (DAYS)", "GREATEST(0, DATEDIFF('day', g.GE_DATE, td.D))"),
    ("vgrt-done", "DISPATCH DONE", "g.STATUS = 'DONE'", "DISPATCH TAT (HANDOVER TO DISPATCH)",
     "GREATEST(0, DATEDIFF('day', g.HANDOVER_DT, g.DISPATCH_DT))", "GATE ENTRY TO DISPATCH (DAYS)",
     "GREATEST(0, DATEDIFF('day', g.GE_DATE, g.DISPATCH_DT))"),
]
AGE_BKT_SQL = ("CASE WHEN AGE IS NULL THEN 'NO DATE' WHEN AGE <= 3 THEN '0-3 DAYS' WHEN AGE <= 7 THEN '4-7 DAYS' "
               "WHEN AGE <= 15 THEN '8-15 DAYS' WHEN AGE <= 30 THEN '16-30 DAYS' ELSE '> 30 DAYS' END")


def _src(where, age, ge_age):
    return f"""(SELECT gt0.*, {AGE_BKT_SQL} AS AGE_BKT FROM (
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D)
SELECT COALESCE(g.GRT_NO, 'NOT GIVEN') AS GRT_NO, g.GE_NO, g.GE_DATE AS GE_DT, g.DC,
       COALESCE(g.DIV, 'NOT GIVEN') AS DIV, COALESCE(g.SUB_DIV, 'NOT GIVEN') AS SUB_DIV, COALESCE(g.MAJ_CAT, 'NOT GIVEN') AS MAJ_CAT,
       COALESCE(g.VENDOR_CODE, g.VENDOR_NAME, 'NOT GIVEN') AS VENDOR_CODE, COALESCE(g.VENDOR_NAME, g.VENDOR_CODE, 'NOT GIVEN') AS VENDOR_NM,
       COALESCE(g.CITY, 'NOT GIVEN') AS CITY, g.CONTACT_NO, g.GST_NO, g.BILL_NO, g.PO_NO,
       g.BOX, g.QTY, g.VALUE, g.GRT_BOX, g.GRT_QTY, g.GRT_VALUE,
       g.GRT_REASON, {REASON_SQL} AS REASON_GRP, g.PROOF_VIDEO, g.PROOF_PIC,
       COALESCE(g.APPROVED_BY, 'NOT GIVEN') AS APPROVED_BY, g.REMARKS, COALESCE(g.HO_TO_CLA, 'NOT GIVEN') AS HO_TO_CLA,
       g.HANDOVER_DT, g.DISPATCH_DT, g.BILTY_NO, g.STATUS_REMARK,
       {age} AS AGE, {ge_age} AS GE_AGE, 1 AS LINES, g.ROW_NUM AS XL_ROW,
       TO_CHAR(g.FILE_MODIFIED, 'YYYY-MM-DD HH24:MI') AS FILE_SAVED, TO_CHAR(g.LOADED_AT, 'YYYY-MM-DD HH24:MI') AS LAST_REFRESHED,
       td.D AS TD
FROM {SRC} g CROSS JOIN td
WHERE {where}
) gt0) gt"""


GR, GE, PR, VD, IN, GT, HO, DS, AG = ("GRT", "GATE ENTRY", "PRODUCT", "VENDOR", "INWARD (BILL / PO)", "GRT DETAILS",
                                      "APPROVAL / HANDOVER", "DISPATCH", "AGEING")
# ("d", column, label, band) text / date; ("m", id, column, label, band, sql) number - in the Excel sheet's column order
ITEMS = [
    ("d", "GRT_NO", "GRT NO", GR), ("d", "DC", "DC", GR),
    ("d", "GE_NO", "G.E NO", GE), ("d", "GE_DT", "G.E DATE", GE),
    ("d", "DIV", "DIV", PR), ("d", "SUB_DIV", "SUB DIV", PR), ("d", "MAJ_CAT", "MAJ CAT", PR),
    ("d", "VENDOR_CODE", "VND CD", VD), ("d", "VENDOR_NM", "VND NAME", VD), ("d", "CITY", "CITY", VD),
    ("d", "CONTACT_NO", "CONTACT NO.", VD), ("d", "GST_NO", "GST NO.", VD),
    ("d", "BILL_NO", "BILL NO.", IN), ("d", "PO_NO", "PO NO", IN),
    ("m", "m_box", "BOX", "BOX", IN, "SUM(BOX)"), ("m", "m_qty", "QTY", "QTY", IN, "SUM(QTY)"),
    ("m", "m_val", "VALUE", "VALUE", IN, "SUM(VALUE)"),
    ("m", "m_lines", "LINES", "GRT LINES", GT, "SUM(LINES)"),
    ("m", "m_gbox", "GRT_BOX", "GRT BOX", GT, "SUM(GRT_BOX)"), ("m", "m_gqty", "GRT_QTY", "GRT QTY", GT, "SUM(GRT_QTY)"),
    ("m", "m_gval", "GRT_VALUE", "GRT VALUE", GT, "SUM(GRT_VALUE)"),
    ("d", "GRT_REASON", "GRT REASON", GT), ("d", "REASON_GRP", "REASON GROUP", GT),
    ("d", "PROOF_VIDEO", "PROOF VIDEO OF DEFECTS", GT), ("d", "PROOF_PIC", "PROOF OF PIC", GT),
    ("d", "APPROVED_BY", "APPROVED BY", HO), ("d", "REMARKS", "REMARKS", HO), ("d", "HO_TO_CLA", "H/O TO CLA", HO),
    ("d", "HANDOVER_DT", "HANDOVER DT", HO),
    ("d", "DISPATCH_DT", "DISPATCH DATE", DS), ("d", "BILTY_NO", "BILTY NO./PROCESS", DS), ("d", "STATUS_REMARK", "STATUS", DS),
    ("m", "m_age", "AGE", "{AGE}", AG, "ROUND(AVG(AGE), 0)"),
    ("m", "m_geage", "GE_AGE", "{GE_AGE}", AG, "ROUND(AVG(GE_AGE), 0)"),
    ("d", "AGE_BKT", "AGE BUCKET", AG),
]
# columns a tab leaves out (always blank there)
OMIT = {"vgrt-pending": {"DISPATCH_DT", "BILTY_NO"}, "vgrt-done": set()}
OUTLINE = ["_d_GE_NO", "_d_CONTACT_NO", "_d_GST_NO", "_d_BILL_NO", "m_box", "m_qty", "m_val", "_d_PROOF_VIDEO", "_d_PROOF_PIC",
           "_d_REMARKS"]
YELLOW = {"_d_GRT_NO", "_d_VENDOR_NM", "_d_MAJ_CAT", "m_gqty", "m_gval", "_d_GRT_REASON", "_d_HANDOVER_DT", "_d_DISPATCH_DT", "m_age"}
LEVELS = collections.OrderedDict([
    ("DC", ("DC", "DC", None)), ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("MAJ_CAT", ("MAJ CAT", "MAJ_CAT", None)),
    ("VENDOR", ("VENDOR", "VENDOR_CODE", "VENDOR_NM")), ("CITY", ("CITY", "CITY", None)),
    ("REASON", ("REASON GROUP", "REASON_GRP", None)), ("APPROVER", ("APPROVED BY", "APPROVED_BY", None)),
    ("HO_TO_CLA", ("H/O TO CLA", "HO_TO_CLA", None)), ("AGE_BKT", ("AGE BUCKET", "AGE_BKT", None)),
    ("GRT", ("GRT NO", "GRT_NO", None))])

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|GRT_REASON|APPROVED_BY|REMARKS)$")


def _items(code):
    return [x for x in ITEMS if x[1] not in OMIT[code]]


def _make(code, tab, where, age_lab, age_sql, ge_lab, ge_sql):
    src = _src(where, age_sql, ge_sql)
    items = _items(code)
    dims = [(x[1], x[2]) for x in items if x[0] == "d"]
    meas = [{"id": x[1], "col": x[2], "label": x[3].replace("{AGE}", age_lab).replace("{GE_AGE}", ge_lab), "kind": "measure",
             "fmt": "q", "qty": False, "sql": x[5], "band": x[4], "shown": True} for x in items if x[0] == "m"]
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in meas:
            groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in meas} | {c for c, _l in dims} | {v[1] for v in LEVELS.values()}
                      | {v[2] for v in LEVELS.values() if v[2]} | {"LAST_REFRESHED", "FILE_SAVED", "TD", "XL_ROW"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), COUNT(*), MAX(TD), MAX(FILE_SAVED) FROM {src}")
        ref, n, td, saved = rows[0] if rows else (None, 0, None, None)
        ref, td = str(ref or ""), str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        note = (f"VENDOR GRT - {tab}: the DC vendor GRT registers (CLA team Excel, Kolkata DC and Shed-C DC), one row per GRT "
                f"line. Newest file saved {saved or '-'} IST, copied to Snowflake {ref or '-'} IST (copier runs 10:00 and 18:30 IST). "
                f"{age_lab} in days (IST).")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/vgrt-report/{code}", name=f"VENDOR GRT - {tab}", read=_read, connect=_connect,
        meta=meta, source=lambda ready: src, source_label="PULSE.V_DC_VENDOR_GRT (Kolkata / Shed-C DC vendor GRT Excel, copied 10:00 / 18:30 IST)",
        levels=LEVELS,
        presets={"store": ["DC", "DIV", "SUB_DIV", "GRT"], "product": ["DC", "VENDOR", "GRT"]},
        cfg_table=f"{SCH}.VGRT_RPT_CFG_" + code[5:].upper(),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        tile_sql={"T_N": "SUM(LINES)", "T_V": "COUNT(DISTINCT VENDOR_CODE)", "T_Q": "SUM(GRT_QTY)",
                  "T_VAL": "SUM(GRT_VALUE)", "T_A": "ROUND(AVG(AGE), 0)"},
        grain=["GRT_NO", "DC", "XL_ROW"], first_dims=dims,   # XL_ROW: a GRT NO can be on two lines (two gate entries / POs) unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in LEVELS},
        search=["GRT", "VENDOR", "MAJ_CAT"], rank_sql="SUM(GRT_VALUE)",
        sort_re=r"^m_(age|geage|gval|gqty)$", file_stem="VENDOR_GRT_" + code[5:].upper())
    engine_config = ex.config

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
        return {"order": order, "groups": groups, "frozen": {"_d_GRT_NO": 1},
                "outline": {k: 1 for k in OUTLINE if k in order}}

    def formats():
        out = {}
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            f = {"head": dict(HEAD_Y if cid in YELLOW else HEAD), "cell": dict(CELL)}
            if x[0] == "d" and LEFT.search(x[1]):
                f["cell"]["al"] = "l"
            if x[0] == "m":
                f["num"] = {"dec": 0, "sep": "in"}
            out[cid] = f
        return out

    def config(refresh=False):
        """Until an admin saves a layout, the bands, order and folds above are the layout (nothing is written)."""
        v = engine_config(refresh)
        dflt = layout()
        if not v.get("updated_by"):
            v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
        if not (v.get("layout") or {}).get("outline"):
            v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    ex.config = config
    return ex


EXPLORERS = {r[0]: _make(*r) for r in RPTS}


def routers():
    return [e.router for e in EXPLORERS.values()]


# ---- library: PO COMT > VENDOR GRT (the folder exists, empty, 22-Dec-2026) - three links, like PO COMT > PRESENTATION
CODE = "vgrt-detailed-report"
REPORTS = [
    (CODE, "VENDOR GRT DETAILED REPORT", "/mis/vgrt-report", "report_detail", 10,
     "Kolkata DC and Shed-C DC vendor GRT registers (CLA team Excel) as Excel grids, one tab per sheet: DISPATCH PENDING and DISPATCH DONE - gate "
     "entry, product, vendor, bill / PO, GRT box / qty / value, reason, approval, handover to CLA, dispatch, days pending / dispatch "
     "TAT, with filters, sorting and Excel download. Data: the Excel file, copied to Snowflake at 10:00 and 18:30 IST.",
     ["GRT", "DC", "Excel"]),
    ("vgrt-summary-report", "VENDOR GRT SUMMARY REPORT", "/mis/vgrt-summary", "report_one", 7,
     "Vendor GRT summary: DIV > SUB DIV pending vs dispatched (lines, box, qty, value), pending ageing (days since handover to CLA) "
     "and vendor wise pending GRT. Excel. Data: Kolkata DC and Shed-C DC vendor GRT Excel, copied at 10:00 and 18:30 IST.",
     ["GRT", "DC", "Excel", "Summary"]),
    ("vgrt-dashboard", "VENDOR GRT DASHBOARD", "/mis/vgrt-dashboard", "report_one", 5,
     "Vendor GRT dashboard: total / dispatch pending / dispatch done GRT cards, status by DIV, pending ageing, dispatch TAT, monthly "
     "handover vs dispatch trend, GRT reasons, top vendors pending - filters DC / DIV / CITY / REASON. Data: Kolkata DC and Shed-C DC vendor GRT Excel, "
     "copied at 10:00 and 18:30 IST.", ["GRT", "DC", "Dashboard"]),
]


def seed(cur):
    # a local run on the live database (PULSE_SKIP_DEPLOY_FOLDERS=1, see pulse/seed.py) must not file the cards before the server
    # has the pages - they appear when the deployed server starts
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":   # strip: cmd "set X=1 && ..." stores "1 "
        return
    cur.execute("select id from nav.folder where tree = 'custom:pocomt' and section = 'reports' and parent_id is null"
                " and lower(name) = 'vendor grt' and not is_archived order by created_at limit 1")
    f = cur.fetchone()
    if not f:
        return
    for code, name, url, matrix, sort, desc, tags in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s, %s, %s, 'department', 'SOURCING', 'Data Platform', 'link', %s, %s, %s)"
                    " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                    # 22-Dec-2026: the cards were filed before deploy for REPORT_BUILDER only (local test on the shared library);
                    # the deployed server opens them to everyone
                    " matrix = excluded.matrix, audience_roles = '{}' returning id", (code, name, desc, url, tags, matrix))
        rid = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, %s)", (f["id"], rid, sort))
