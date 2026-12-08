"""DO vs Scanning - picking dashboard, in SCM > DO VS SCANNING (tree dept:WAREHOUSE), next to the Excel-style DONE DH24 page.

  Summary         DOs, DO qty, scanned, not scanned, moved to V11, partial; DOs by pick status; day-wise trend
  Picker wise     per picker (card no + name): DOs, DO qty, scan, not scan, V11, partial, ACH %
  Section & floor per section / floor of the pick bin: the same measures
  DO wise         one row per DO with its pick status (export from the table menu)
  DIV wise ACH %  the DATA sheet pivot (DIV x DO start date ACH %) for any date range

Pick status per DO: FULLY PICKED = every line scanned; FULLY PICKED - V11 (DO CLOSED) = the short qty was all moved to V11 when SAP
closed the DO (LTAP V04 -> V11, source bin = the DO number); OPEN - WAITING FOR V11 = short and still pending in SAP's latest
snapshot; PARTIAL = DO closed but short qty not in V11. A DO's picker is the card with
the most scanned pcs on it. Data = PULSE.V_BI_MSA_DO_PICK over PULSE.MSA_DO_PICK, rebuilt with every DO vs scanning refresh
(SP_REFRESH_MSA_DO_SCAN -> SP_MSAX_DH24_REFRESH, 08:30 / 13:30 / 17:30 IST; built by build_msax_sql.py)."""
import json
import logging
import uuid

from .bi_catalog import D, M, V

TREE = "dept:WAREHOUSE"
FOLDER = "DO VS SCANNING"
CATEGORY = "SCM"
LINK_CODE = "msa-do-pick-dashboard"
VIEW = "V_BI_MSA_DO_PICK_V11_SEG"   # 07-Dec-2026: _T + SEGMENT (Scripts/sf/msa_segment.py)
# was: VIEW = "V_BI_MSA_DO_PICK_V11_T"   # 26-Nov-2026: our copy with START/END time columns (live dataset source)
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "WH_OPS"]   # WH_OPS: DC heads (e.g. V39943), 2026-11-20

_T, _P, _L = "Time", "Picking", "Location"
DIMS = [
    D("date", "DO start date", "DO_START_DATE", "date", _T), D("month", "Month", "DO_START_DATE", "date", _T, "month"),
    D("end_date", "DO end date", "DO_END_DATE", "date", _T), D("dc", "DC", "DC", group=_P),
    D("picker", "Picker", "PICKER", group=_P), D("card", "Card no", "CARD_NO", group=_P), D("name", "Picker name", "NAME", group=_P),
    D("status", "Pick status", "PICK_STATUS", group=_P), D("do_no", "DO no", "DO_NO", group=_P), D("store", "Store", "STORE", group=_P),
    D("division", "Division", "DIVISION", group=_P),
    D("segment", "SEGMENT", "SEGMENT", group=_P),   # 07-Dec-2026 (user): segment; column of PULSE.V_BI_MSA_DO_PICK_V11_SEG
    D("hu_type", "MSA HU type", "MSA_HU_TYPE", group=_P),
    D("section", "Section", "SECTION", group=_L), D("floor", "Floor", "FLOOR", group=_L), D("section_floor", "Section + floor", "SECTION_FLOOR", group=_L),
    D("bin", "Bin", "BIN", group=_L), D("article", "Article", "ART", group=_L), D("mc", "MC", "MC_DESC", group=_L),
]
MEASURES = [
    M("dos", "DOs", "DO_NO", agg="count_distinct", time_agg="sum"), M("lines", "Lines", "DO_NO", agg="count", time_agg="sum"),
    M("do_qty", "DO qty", "NET_DO_QTY", time_agg="sum"), M("scan", "Scanned qty", "SCAN_QTY", time_agg="sum"),
    M("not_scan", "Not scanned qty", "NOT_SCAN_QTY", time_agg="sum"), M("v11", "Moved to V11 qty", "V11_QTY", time_agg="sum"),
    M("partial", "Partial qty (DO closed, not in V11)", "PARTIAL_QTY", time_agg="sum"),
    M("open_qty", "Open qty (waiting for V11)", "OPEN_QTY", time_agg="sum"),
    M("done", "Done qty (scanned + V11)", "DONE_QTY", time_agg="sum"),
    M("done_pct", "Done % (scanned + V11)", agg="ratio", num="done", den="do_qty", fmt="pct"),
    M("ach", "Scan ACH %", agg="ratio", num="scan", den="do_qty", fmt="pct"),
    M("not_scan_pct", "Not scanned %", agg="ratio", num="not_scan", den="do_qty", fmt="pct"),
    M("full_dos", "Fully picked DOs", "FULL_DO", agg="count_distinct", time_agg="sum"),
    M("v11_dos", "Fully picked - V11 DOs", "V11_DO", agg="count_distinct", time_agg="sum"),
    M("partial_dos", "Partial DOs (closed, not in V11)", "PARTIAL_DO", agg="count_distinct", time_agg="sum"),
    M("open_dos", "Open DOs (waiting for V11)", "OPEN_DO", agg="count_distinct", time_agg="sum"),
    M("pickers", "Pickers", "CARD_NO", agg="count_distinct", time_agg="sum"),
    M("full_do_qty", "Fully picked - DO qty", "FULL_DO_QTY", time_agg="sum"),
    M("v11_do_qty", "Fully picked - V11 - DO qty", "V11_DO_QTY", time_agg="sum"),
    M("open_do_qty", "Open (waiting for V11) - DO qty", "OPEN_DO_QTY", time_agg="sum"),
    M("partial_do_qty", "Partial (closed, not in V11) - DO qty", "PARTIAL_DO_QTY", time_agg="sum"),
    # 26-Nov-2026 (user): END DATE / START TIME / END TIME in the Day wise table; columns of PULSE.V_BI_MSA_DO_PICK_V11_T (text, min/max)
    M("end_date_dt", "END DATE", "END_DATE_TXT", agg="max"), M("start_time", "START TIME", "START_TIME_TXT", agg="min"),
    M("end_time", "END TIME", "END_TIME_DAY_TXT", agg="max"),
    # 30-Nov-2026 (user): START / END TIME in the DO wise table; DO_END_TIME_TXT = last scan time of each DO (END_TIME_DAY_TXT is per day)
    M("do_end_time", "END TIME (DO)", "DO_END_TIME_TXT", agg="max"),
]
_TIMES = ["end_date_dt", "start_time", "end_time"]
_QTY = ["dos", "do_qty", "scan", "not_scan", "v11", "open_qty", "partial", "done", "ach", "done_pct", "full_dos", "v11_dos", "open_dos", "partial_dos"]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=1000):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


_F = [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "dc"}, {"dim": "status"}, {"dim": "division"}, {"dim": "segment"}]
PAGES = [
    {"id": "p1", "name": "Summary", "slicers": _F + [{"dim": "floor"}, {"dim": "picker"}],
     "visuals": [
         _k("k1", "DOs", "dos", 0, 0), _k("k2", "DO qty", "do_qty", 3, 0), _k("k3", "Scanned qty", "scan", 6, 0), _k("k4", "Scan ACH %", "ach", 9, 0),
         _k("k5", "Not scanned qty (V11 + open + partial)", "not_scan", 0, 2), _k("k6", "Done qty (scanned + V11)", "done", 3, 2),
         _k("k7", "Done % (scanned + V11)", "done_pct", 6, 2), _k("k8", "Pickers", "pickers", 9, 2),
         _k("k9", "Fully picked qty", "full_do_qty", 0, 4), _k("k10", "Fully picked - V11 qty (moved to V11)", "v11", 3, 4),
         _k("k11", "Open qty (waiting for V11)", "open_qty", 6, 4), _k("k12", "Partial qty (DO closed, not in V11)", "partial", 9, 4),
         V("c1", "donut", "DO qty by pick status (click to filter)", 0, 6, 4, 7, dims=["status"], measures=["do_qty"], sort={"by": "do_qty", "dir": "desc"}, limit=5),
         V("c2", "column", "Day wise: DO qty, scanned, not scanned", 4, 6, 8, 7, dims=["date"], measures=["do_qty", "scan", "not_scan"],
           sort={"by": "date", "dir": "asc"}, limit=62),
         # 27-Nov-2026 (user): Floor in every table (+ floor slicer on Summary and DO wise)
         _tbl("t1", "Day wise", 0, 13, 12, 8, ["date", "floor"], _TIMES + _QTY, "date", "desc", 1000),
         _tbl("t2", "Pick status: DOs and qty", 0, 21, 12, 5, ["status", "floor"], ["dos", "do_qty", "scan", "not_scan", "v11", "open_qty", "partial", "done"], "do_qty", limit=200),
         # 07-Dec-2026 (user): Segment wise
         _tbl("seg1", "Segment wise", 0, 26, 12, 5, ["segment"], ["dos", "do_qty", "scan", "not_scan", "v11", "open_qty", "partial", "done"], "scan", limit=20)]},
    {"id": "p2", "name": "Picker wise", "slicers": _F + [{"dim": "picker"}, {"dim": "section"}, {"dim": "floor"}],
     "visuals": [
         _k("k1", "Pickers", "pickers", 0, 0), _k("k2", "DOs", "dos", 3, 0), _k("k3", "Scanned qty", "scan", 6, 0), _k("k4", "Not scanned qty", "not_scan", 9, 0),
         V("b1", "bar", "Top 20 pickers by scanned qty", 0, 2, 6, 8, dims=["picker"], measures=["scan"], sort={"by": "scan", "dir": "desc"}, limit=20),
         V("b2", "bar", "Top 20 pickers by not scanned qty", 6, 2, 6, 8, dims=["picker"], measures=["not_scan"], sort={"by": "not_scan", "dir": "desc"}, limit=20),
         _tbl("t1", "Picker wise: DOs, DO qty, scan, not scan, V11, partial", 0, 10, 12, 12, ["card", "name", "floor"], _QTY + ["lines"], "scan", limit=5000),
         _tbl("t2", "Picker x DO", 0, 22, 12, 12, ["picker", "date", "do_no", "store", "status", "floor"], ["lines", "do_qty", "scan", "not_scan", "v11", "open_qty", "partial", "done", "ach"],
              "do_qty", limit=5000)]},
    {"id": "p3", "name": "Section & floor", "slicers": _F + [{"dim": "section"}, {"dim": "floor"}, {"dim": "picker"}],
     "visuals": [
         V("c1", "column", "Floor wise: DO qty, scanned, not scanned", 0, 0, 6, 7, dims=["floor"], measures=["do_qty", "scan", "not_scan"],
           sort={"by": "floor", "dir": "asc"}, limit=20),
         V("c2", "column", "Section wise: not scanned qty", 6, 0, 6, 7, dims=["section"], measures=["not_scan"], sort={"by": "not_scan", "dir": "desc"}, limit=40),
         _tbl("t1", "Floor wise", 0, 7, 12, 6, ["floor"], _QTY, "floor", "asc", 50),
         _tbl("t2", "Section + floor wise", 0, 13, 12, 10, ["section", "floor"], _QTY, "do_qty", limit=500),
         V("m1", "matrix", "Section x floor (not scanned qty)", 0, 23, 12, 8, dims=["section", "floor"], measures=["not_scan"], sort={"by": "section", "dir": "asc"}, limit=1000)]},
    {"id": "p5", "name": "DIV wise ACH %", "slicers": _F + [{"dim": "section"}, {"dim": "floor"}],
     "visuals": [
         _tbl("t1", "DIV wise: NET DO qty, scan, difference, ACH %", 0, 0, 12, 7, ["division", "floor"],
              ["do_qty", "scan", "not_scan", "ach", "v11", "open_qty", "partial", "done_pct"], "do_qty", limit=500),
         V("m1", "matrix", "ACH % by DIV x DO start date", 0, 7, 12, 9, dims=["division", "date"], measures=["ach"],
           sort={"by": "division", "dir": "asc"}, limit=5000),
         V("m2", "matrix", "Difference (not scanned qty) by DIV x DO start date", 0, 16, 12, 9, dims=["division", "date"], measures=["not_scan"],
           sort={"by": "division", "dir": "asc"}, limit=5000)]},
    {"id": "p4", "name": "DO wise", "slicers": _F + [{"dim": "floor"}, {"dim": "picker"}, {"dim": "store"}, {"dim": "do_no"}],
     "visuals": [
         _tbl("t1", "DO wise (export from the table menu)", 0, 0, 12, 22, ["date", "do_no", "dc", "store", "picker", "status", "floor"],
              ["start_time", "end_date_dt", "do_end_time", "lines", "do_qty", "scan", "not_scan", "v11", "open_qty", "partial", "done", "ach"], "not_scan", limit=5000)]},
]

DATASETS = [dict(code="msa_do_pick", name="DO vs scanning - picking", view=VIEW, snapshot_dim=None, scope=None, cache=900, audience=AUDIENCE,
                 dimensions=DIMS, measures=MEASURES,
                 description="DO vs scanning DONE lines (DH24 / DW01): DO qty from SAP pick lines (LTAP), scanned qty from picker scans "
                             "(ZWM_HU_BIN), not scanned = DO qty - scanned, of which moved to V11 when SAP closed the DO, and the rest partial.",
                 refresh="With every DO vs scanning refresh: 08:30, 13:30 and 17:30 IST (SAP via Snowflake).")]
REPORTS = [dict(name="DO vs Scanning - picking dashboard", category=CATEGORY, dataset="msa_do_pick", audience=AUDIENCE, report_code=LINK_CODE,
                description="Picker wise, section / floor wise and DO wise scanned vs not scanned qty for a date range (DO start date). "
                            "Pick status: FULLY PICKED = every line scanned; FULLY PICKED - V11 = the short qty was moved to V11 and the DO "
                            "closed; OPEN - WAITING FOR V11 = short and SAP still shows the DO pending (SAP moves the short qty to V11 when it closes the DO: "
                            "DH24 usually the next day, DW01 in batches); PARTIAL = DO closed but the short qty is not in V11. Not scanned = V11 + open + partial; V11 qty counts as done: Done = scanned + V11 = DO qty - open - partial.",
                definition={"version": 1, "filters": [], "pages": PAGES})]


def seed(cur, rid):
    """A failure is logged and rolled back to a savepoint, so it can never stop V2Pulse from starting."""
    cur.execute("savepoint msadash_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint msadash_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint msadash_seed")
        logging.getLogger("pulse").warning("msadash seed skipped: %s", e)


def _seed(cur, rid):
    """Keep the dataset and dashboard in step with this module (hero_catalog.seed only inserts missing rows) and file the link in
    SCM > DO VS SCANNING once."""
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("update bi.dataset set name = %s, description = %s, dimensions = %s, measures = %s, refresh_note = %s,"
                " audience_roles = %s, updated_at = now() where code = %s",
                (d["name"], d["description"], json.dumps(d["dimensions"]), json.dumps(d["measures"]), d["refresh"], d["audience"], d["code"]))
    cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s, updated_at = now() where id = %s",
                (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,'report_one') on conflict (code) do update set url = excluded.url,"
                " name = excluded.name, description = excluded.description, tags = excluded.tags",
                (LINK_CODE, r["name"], r["description"], TREE.split(":", 1)[1], "/reports/dynamic/%s" % rid(r), ["SCM", "DO vs Scanning", "dashboard"]))
    cur.execute("select id from rpt.report where code = %s", (LINK_CODE,))
    did = cur.fetchone()["id"]
    cur.execute("select i.id from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports' and i.report_id = %s",
                (TREE, did))
    if cur.fetchone():
        return   # filed once; admins own the tree after that
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and lower(name) = lower(%s) and not is_archived"
                " order by created_at limit 1", (TREE, FOLDER))
    f = cur.fetchone()
    if f:   # the folder comes from the DONE DH24 page (sopchk pack MSAX); sort 5 = listed first
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,5)", (uuid.uuid4(), f["id"], did))
