r"""GAP versions of library report folders (22-Dec-2026, V64150): "same to same" copies of a folder's dashboard (Gap · One liner)
and detailed reports (Gap · Detailed) that show only the gap rows. Each SET below is one folder:

  grc-putaway  SCM > RDC-OPS > REPORTS > INBOUND > GRC vs Putaway ("the gap condition is all pending putaway above 1 day")
               Gap = crate scanned at GRC, putaway still pending more than 1 day later (AGEING_DAYS > 1).
               Dashboard copy leaves out "Date wise - GRC crate count" (all crates, done ones too) and "PO GRC - HU vs Without HU"
               (GRC counts, not pending crates). SQL: V_WM_GRC_VS_PUTAWAY_GAP.sql
  ge-grc       SCM > RDC-OPS > REPORTS > INBOUND > RDC-FLOOR PENDING-RPT ("gate entry done GRC pending above 2 days")
               Gap = gate entry done, GRC still pending more than 2 days later (PENDING_DAYS > 2). All dashboard pages kept.
               SQL: V_WM_GE_GRC_PENDING_GAP.sql
  rdc-grc      SCM > RDC-OPS > REPORTS > INBOUND > RDC-GRC-RPT ("the gap condition is FLOOR PENDING > 2 DAYS")
               Gap = GRC document whose crates are still not put away more than 2 days after GRC (V_WM_PUTAWAY_PENDING_CRATES
               AGEING_DAYS > 2); the document's GRC lines as in the source. All dashboard pages kept + RDC GRC - Day wise GAP.
               SQL: V_WM_RDC_GRC_GAP.sql (repeats the live V_WM_RDC_GRC_DETAIL definition over its GOLD sources, no grant needed)
  rdc-grc-po   same folder, RDC GRC - Document / PO wise only ("PO qty VS ACT QTY MISMATCH"): rows of POs whose SAP ordered qty
               differs from their net GRC qty over all GRC documents, + PO QTY / ACT QTY / DIFF QTY / STATUS (SHORT / EXCESS).
               SQL: V_WM_RDC_GRC_PO_QTY_GAP.sql (built from GOLD.DT_RDC_GRC_DAILY, the DETAIL view's own source, so no grant
               needed). One-liner: a new dashboard (not a copy) on the PO-level view V_WM_RDC_GRC_PO_QTY_GAP_PO. The detailed
               report's default view hides the columns in `hide`.

Per set: the Snowflake gap views (the source views filtered to the gap), a BI dataset copy on the gap view, a copy of the dashboard
on it, and one gap master per detailed report (the source master's columns on its gap view). In the folder: the dashboard link
(matrix gap_one) and the masters (gap_detail); the library also puts them by name (GAP -> Gap side, DASHBOARD -> One liner).

Steps (env.bat's DB is the LIVE one):
  --stage    views + dataset, dashboard and masters as DRAFT, in the folder's Gap side for admins only (others see nothing)
  --publish  dataset / masters live, dashboard published, the folder entries for everyone
    call env.bat
    venv\Scripts\python.exe snowflake\gap-reports\gap_reports.py <set> --stage | --publish
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(__file__)
PREVIEW = ["PORTAL_ADMIN", "PLATFORM"]   # while staged, only admins see the library entries

SETS = {
    "grc-putaway": dict(
        folder="9751d99c-8a81-4985-b587-fc290f660c30",
        sql="V_WM_GRC_VS_PUTAWAY_GAP.sql",
        gap="Gap = crate scanned at GRC, putaway still pending more than 1 day later (ageing > 1 day).",
        src_dash="2d5dcb88-68b7-4289-9d78-394909d54944", drop_pages={"gall", "hu"},
        src_ds="wm_grc_vs_putaway", ds="wm_grc_vs_putaway_gap", ds_view="V_WM_GRC_VS_PUTAWAY_LINES_GAP",
        ds_suffix=" - GAP (pending > 1 day)",
        dash_code="WM_GRC_VS_PUTAWAY_GAP_DASHBOARD", dash_name="GRC vs Putaway Pending GAP Dashboard",
        tags=["warehouse", "putaway", "grc", "gap"],
        # (source master, gap master, gap view, title)
        details=[("wm-grc-vs-putaway-date", "wm-grc-vs-putaway-date-gap", "V_WM_GRC_VS_PUTAWAY_DATE_GAP", "GRC vs Putaway - Date wise GAP"),
                 ("wm-grc-vs-putaway-po", "wm-grc-vs-putaway-po-gap", "V_WM_GRC_VS_PUTAWAY_PO_GAP", "GRC vs Putaway - PO wise GAP"),
                 ("wm-putaway-pending-crates", "wm-putaway-pending-crates-gap", "V_WM_PUTAWAY_PENDING_CRATES_GAP",
                  "Putaway Pending Crates GAP")]),
    "ge-grc": dict(
        folder="f3c99717-7dd4-4e18-ae37-7e6acad38480",
        sql="V_WM_GE_GRC_PENDING_GAP.sql",
        gap="Gap = gate entry done, GRC still pending more than 2 days later (pending days > 2).",
        src_dash="782199d1-5394-4231-9555-218ea24660e5", drop_pages=set(),
        src_ds="wm_ge_grc_pending", ds="wm_ge_grc_pending_gap", ds_view="V_WM_GE_GRC_PENDING_DETAIL_GAP",
        ds_suffix=" - GAP (GRC pending > 2 days)",
        dash_code="WM_GE_GRC_PENDING_GAP_DASHBOARD", dash_name="GATE ENTRY GRC PENDING GAP Dashboard",
        tags=["warehouse", "gate entry", "grc", "gap"],
        details=[("wm-ge-grc-pending-date", "wm-ge-grc-pending-date-gap", "V_WM_GE_GRC_PENDING_DATE_GAP", "GE GRC PENDING - Day wise GAP"),
                 ("wm-ge-grc-pending-ge", "wm-ge-grc-pending-ge-gap", "V_WM_GE_GRC_PENDING_GE_GAP",
                  "GE GRC PENDING - Gate entry / PO wise GAP"),
                 ("wm-ge-grc-pending-detail", "wm-ge-grc-pending-detail-gap", "V_WM_GE_GRC_PENDING_DETAIL_GAP",
                  "GE GRC PENDING - Article details GAP")]),
    # 23-Dec-2026 (V64150: "gap reports of RDC GRC DAY WISE Dashboard / RDC GRC - Day wise, the gap condition is FLOOR PENDING > 2
    # DAYS, only this gap, exact one-liner and detailed like the given two reports"): all 6 dashboard pages kept
    "rdc-grc": dict(
        folder="6cff05fc-b4b0-4104-abb6-2e70394f4861",
        sql="V_WM_RDC_GRC_GAP.sql",
        gap="Gap = GRC document with crates still on the floor (not put away) more than 2 days after GRC (floor pending > 2 days).",
        src_dash="b3e9d62b-787a-4eeb-8d18-a187e085bbe7", drop_pages=set(),
        src_ds="wm_rdc_grc", ds="wm_rdc_grc_gap", ds_view="V_WM_RDC_GRC_DETAIL_GAP",
        ds_suffix=" - GAP (floor pending > 2 days)",
        dash_code="WM_RDC_GRC_GAP_DASHBOARD", dash_name="RDC GRC DAY WISE GAP Dashboard (FLOOR PENDING > 2 DAYS)",
        tags=["warehouse", "rdc", "grc", "floor pending", "gap"],
        # 23-Dec-2026 (V64150, resumed: "same for RDC GRC DAY WISE Dashboard / RDC GRC - Day wise"): the dashboard + Day wise only
        details=[("wm-rdc-grc-date", "wm-rdc-grc-date-gap", "V_WM_RDC_GRC_DATE_GAP", "RDC GRC - Day wise GAP (FLOOR PENDING > 2 DAYS)")]),
    # 23-Dec-2026 (V64150: "RDC GRC - Document / PO wise ... i need a gap report from this report, the condition is PO qty VS ACT QTY
    # MISMATCH"): the Document / PO wise report only (no dashboard), + PO QTY / ACT QTY / DIFF QTY / STATUS after NET QTY
    # 23-Dec-2026 (V64150: "these columns are my default view ... and create a one-liner dashboard of this gap report"): `hide` =
    # the columns off the default view (still in the column picker); the dashboard is a new one (dash_def) on a new PO-level
    # dataset (ds_def, view V_WM_RDC_GRC_PO_QTY_GAP_PO); src_dash / src_ds only lend owner, category and audience.
    "rdc-grc-po": dict(
        folder="6cff05fc-b4b0-4104-abb6-2e70394f4861",
        sql="V_WM_RDC_GRC_PO_QTY_GAP.sql",
        gap="Gap = PO qty (SAP) vs ACT qty (the PO's net GRC qty over all its GRC documents) mismatch: SHORT or EXCESS.",
        src_dash="b3e9d62b-787a-4eeb-8d18-a187e085bbe7", drop_pages=set(),
        src_ds="wm_rdc_grc", ds="wm_rdc_grc_po_qty_gap", ds_view="V_WM_RDC_GRC_PO_QTY_GAP_PO",
        ds_name="RDC GRC - PO qty vs ACT qty GAP (one row per PO)",
        dash_code="WM_RDC_GRC_PO_QTY_GAP_DASHBOARD", dash_name="RDC GRC PO qty vs ACT qty GAP Dashboard",
        tags=["warehouse", "rdc", "grc", "po qty", "gap"],
        details=[("wm-rdc-grc-doc", "wm-rdc-grc-doc-po-qty-gap", "V_WM_RDC_GRC_PO_QTY_GAP", "RDC GRC - Document / PO wise GAP (PO qty vs ACT qty)",
                  ("NET_QTY", [("PO_QTY", "number", "PO qty"), ("ACT_QTY", "number", "ACT qty (PO total)"),
                               ("DIFF_QTY", "number", "Diff qty (ACT - PO)"), ("STATUS", "text", "Status (SHORT / EXCESS)")]))],
        hide={"wm-rdc-grc-doc-po-qty-gap": ["GRC_TIME", "GRC_USER", "MAT_DOC_YEAR", "PO_DATE", "PURCH_GROUP", "VENDOR_CITY",
                                            "VEHICLE_NO", "GE_TO_GRC_DAYS", "HAS_REVERSAL", "ARTICLES", "NET_VALUE"]}),
}


def _dim(key, label, col, typ="text", group="PO", grain=None):
    d = {"key": key, "label": label, "col": col, "type": typ, "group": group}
    if grain:
        d["grain"] = grain
    return d


def _mes(key, label, col=None, agg="sum", fmt="num", **kw):
    m = {"key": key, "label": label, "col": col, "agg": agg, "format": fmt, **kw}
    if agg not in ("ratio", "growth"):
        m["time_agg"] = "sum"
    return m


def _vis(id_, type_, title, x, y, w, h, dims=(), measures=(), **kw):
    return {"id": id_, "type": type_, "title": title, "dims": list(dims), "measures": list(measures), "x": x, "y": y, "w": w, "h": h, **kw}


SETS["rdc-grc-po"]["ds_def"] = dict(
    dimensions=[_dim("rdc_code", "RDC", "RDC_CODE"), _dim("rdc", "RDC name", "RDC"), _dim("po", "PO no", "PO_NO"),
                _dim("po_type", "PO type", "PO_TYPE"), _dim("grc_type", "GRC type", "GRC_TYPE"),
                _dim("vendor", "Vendor code", "VENDOR_CODE"), _dim("vendor_name", "Vendor name", "VENDOR_NAME"),
                _dim("status", "Status (SHORT / EXCESS)", "STATUS", group="Gap"),
                _dim("band", "Received % of PO qty", "RECEIVED_BAND", group="Gap"),
                _dim("cal_date", "LAST GRC DATE", "LAST_GRC_DATE", "date", "Time"),
                _dim("grc_month", "Last GRC month", "LAST_GRC_DATE", "date", "Period", "month"),
                _dim("first_grc", "First GRC date", "FIRST_GRC_DATE", "date", "Time"),
                _dim("po_date", "PO date", "PO_DATE", "date", "PO")],
    measures=[_mes("pos", "Gap POs", "PO_NO", "count_distinct"), _mes("short_pos", "SHORT POs", "SHORT_PO"),
              _mes("excess_pos", "EXCESS POs", "EXCESS_PO"), _mes("vendors", "Vendors", "VENDOR_CODE", "count_distinct"),
              _mes("docs", "GRC documents", "GRC_DOCS"), _mes("po_qty", "PO qty", "PO_QTY"), _mes("act_qty", "ACT qty", "ACT_QTY"),
              _mes("diff_qty", "Diff qty (ACT - PO)", "DIFF_QTY"), _mes("short_qty", "SHORT qty", "SHORT_QTY"),
              _mes("excess_qty", "EXCESS qty", "EXCESS_QTY"),
              _mes("recv_pct", "ACT qty % of PO qty", agg="ratio", fmt="pct", num="act_qty", den="po_qty")])
_TBL = ["pos", "short_pos", "excess_pos", "po_qty", "act_qty", "diff_qty", "short_qty", "excess_qty", "recv_pct"]
SETS["rdc-grc-po"]["dash_def"] = {"pages": [{
    "id": "p1", "name": "Summary",
    "slicers": [{"dim": d} for d in ("cal_date", "rdc_code", "status", "band", "grc_type", "po_type", "vendor_name", "po")],
    "visuals": [
        _vis("k1", "kpi", "Gap POs", 0, 0, 2, 3, measures=["pos"]),
        _vis("k2", "kpi", "SHORT POs", 2, 0, 2, 3, measures=["short_pos"]),
        _vis("k3", "kpi", "EXCESS POs", 4, 0, 2, 3, measures=["excess_pos"]),
        _vis("k4", "kpi", "PO qty", 6, 0, 2, 3, measures=["po_qty"]),
        _vis("k5", "kpi", "ACT qty", 8, 0, 2, 3, measures=["act_qty"]),
        _vis("lastref", "table", "Last refreshed", 10, 0, 2, 3, measures=["refreshed_at"], totals=False),
        _vis("k6", "kpi", "SHORT qty", 0, 3, 2, 3, measures=["short_qty"]),
        _vis("k7", "kpi", "EXCESS qty", 2, 3, 2, 3, measures=["excess_qty"]),
        _vis("k8", "kpi", "Diff qty (ACT - PO)", 4, 3, 2, 3, measures=["diff_qty"]),
        _vis("k9", "kpi", "ACT qty % of PO qty", 6, 3, 2, 3, measures=["recv_pct"]),
        _vis("k10", "kpi", "GRC documents", 8, 3, 2, 3, measures=["docs"]),
        _vis("k11", "kpi", "Vendors", 10, 3, 2, 3, measures=["vendors"]),
        _vis("c1", "donut", "Gap POs by status", 0, 6, 4, 4, dims=["status"], measures=["pos"], limit=10),
        _vis("c2", "column", "Gap POs by received % of PO qty", 4, 6, 4, 4, dims=["band"], measures=["pos"],
             sort={"by": "band", "dir": "asc"}, limit=10),
        _vis("c3", "donut", "Gap POs by RDC", 8, 6, 4, 4, dims=["rdc_code"], measures=["pos"], limit=10),
        _vis("c4", "column", "Gap POs by last GRC month", 0, 10, 12, 4, dims=["grc_month"], measures=["short_pos", "excess_pos"],
             sort={"by": "grc_month", "dir": "asc"}, limit=24),
        _vis("t1", "table", "RDC x status", 0, 14, 12, 4, dims=["rdc_code", "status"], measures=_TBL,
             sort={"by": "pos", "dir": "desc"}, limit=50),
        _vis("t2", "table", "Received % band", 0, 18, 12, 4, dims=["band", "status"], measures=_TBL,
             sort={"by": "band", "dir": "asc"}, limit=20),
        _vis("t3", "table", "Vendor wise (top 50 by SHORT qty)", 0, 22, 12, 7, dims=["vendor", "vendor_name"], measures=_TBL,
             sort={"by": "short_qty", "dir": "desc"}, limit=50),
        _vis("t4", "table", "PO wise (top 200 by SHORT qty)", 0, 29, 12, 8,
             dims=["rdc_code", "po", "po_type", "vendor_name", "status", "band"],
             measures=["docs", "po_qty", "act_qty", "diff_qty", "recv_pct"], sort={"by": "diff_qty", "dir": "asc"}, limit=200)]}]}


def _extra_cols(cur, code, after, cols):
    """Add columns to a copied master after column `after` (once; a later edit in the library stays)."""
    cur.execute("select columns from mst.master where code = %s", (code,))
    have = cur.fetchone()["columns"]
    if any(c.get("name") == cols[0][0] for c in have):
        return
    new = [{"key": False, "name": n, "type": t, "label": l, "hidden": False, "filterable": True, "searchable": t == "text"}
           for n, t, l in cols]
    i = next((k + 1 for k, c in enumerate(have) if c.get("name") == after), len(have))
    cur.execute("update mst.master set columns = %s, updated_at = now() where code = %s", (json.dumps(have[:i] + new + have[i:]), code))


def views(S):
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "gap-reports"})
    cur = con.cursor()
    for stmt in [s.strip() for s in open(os.path.join(HERE, S["sql"]), encoding="utf-8").read().split(";")]:
        body = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            cur.execute(body)
            print("snowflake:", body.splitlines()[0])
    for view, title in ([(S["ds_view"], S["dash_name"])] if S.get("ds_view") else []) + [(d[2], d[3]) for d in S["details"]]:
        cur.execute(f"select count(*) from V2RETAIL.PULSE.{view}")
        print(f"rows ({title}):", cur.fetchone()[0])
    con.close()


def stage(cur, S):
    dash = _stage_dash(cur, S) if S.get("src_dash") else None
    for d in S["details"]:   # a draft's title follows details; once live, a rename in the library stays
        src, code, view, title = d[:4]
        cur.execute("insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns,"
                    " default_sort, scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)"
                    " select %s, %s, %s || ' ' || coalesce(description, ''), layer, owner_dept, steward_name, %s, columns,"
                    " default_sort, scope_column, sensitivity, refresh_note, 'draft', audience_roles, tags || '{gap}', cache_seconds"
                    " from mst.master where code = %s"
                    " on conflict (code) do update set name = excluded.name where mst.master.status = 'draft'",
                    (code, title, S["gap"], "V2RETAIL.PULSE." + view, src))
        if len(d) > 4:
            _extra_cols(cur, code, *d[4])
    for code, names in (S.get("hide") or {}).items():   # the default view: these columns start off (column picker adds them)
        cur.execute("select columns from mst.master where code = %s", (code,))
        cols = cur.fetchone()["columns"]
        for c in cols:
            c["hidden"] = c.get("name") in names
        cur.execute("update mst.master set columns = %s, updated_at = now() where code = %s", (json.dumps(cols), code))
    return dash


def _ds_def(cur, S):
    """A new dataset (ds_def): its own fields and measures + the source dataset's 'Last refreshed' measure."""
    cur.execute("select measures from bi.dataset where code = %s", (S["src_ds"],))
    ref = next((dict(m, col="LAST_REFRESHED") for m in cur.fetchone()["measures"] if m.get("key") == "refreshed_at"), None)
    if not ref:
        raise SystemExit("source dataset has no refreshed_at measure")
    return dict(S["ds_def"], measures=S["ds_def"]["measures"] + [ref])


def _stage_dash(cur, S):
    if S.get("ds_def"):
        dd = _ds_def(cur, S)
        try:   # the same checks as the report designer
            from pulse.modules import bi
            bi.validate_definition(S["dash_def"], dd)
        except ImportError:
            pass
        cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                    " refresh_note, status, audience_roles, cache_seconds)"
                    " select %s, %s, %s, %s, %s, %s, null, scope_column, refresh_note, 'draft', audience_roles, cache_seconds"
                    " from bi.dataset where code = %s"
                    " on conflict (code) do update set dimensions = excluded.dimensions, measures = excluded.measures,"
                    " updated_at = now() where bi.dataset.status = 'draft'",
                    (S["ds"], S["ds_name"], S["gap"], "V2RETAIL.PULSE." + S["ds_view"], json.dumps(dd["dimensions"]),
                     json.dumps(dd["measures"]), S["src_ds"]))
    else:
        cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                    " refresh_note, status, audience_roles, cache_seconds)"
                    " select %s, name || %s, %s || ' ' || coalesce(description, ''), %s, dimensions, measures, snapshot_dim,"
                    " scope_column, refresh_note, 'draft', audience_roles, cache_seconds from bi.dataset where code = %s"
                    " on conflict (code) do nothing",
                    (S["ds"], S["ds_suffix"], S["gap"], "V2RETAIL.PULSE." + S["ds_view"], S["src_ds"]))
    cur.execute("select id, status from bi.report where name = %s and dataset_code = %s", (S["dash_name"], S["ds"]))
    row = cur.fetchone()
    if row:
        dash = row["id"]
        if S.get("dash_def") and row["status"] == "draft":   # a re-stage refreshes a draft's layout; a published one stays
            cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(S["dash_def"]), dash))
    else:
        cur.execute("select * from bi.report where id = %s", (S["src_dash"],))
        src = cur.fetchone()
        d = dict(S["dash_def"]) if S.get("dash_def") else dict(src["definition"])
        d["pages"] = [p for p in d["pages"] if p.get("id") not in S["drop_pages"]]
        cur.execute("insert into bi.report (visibility, owner_id, name, description, category, dataset_code, definition, status,"
                    " audience_roles, copied_from) values (%s,%s,%s,%s,%s,%s,%s,'draft',%s,%s) returning id",
                    (src["visibility"], src["owner_id"], S["dash_name"], S["gap"] + " " + (src["description"] or ""),
                     src["category"], S["ds"], json.dumps(d), src["audience_roles"], src["id"]))
        dash = cur.fetchone()["id"]
    return dash


def _item(cur, folder, col, ref, matrix):
    cur.execute(f"select 1 from nav.item where folder_id = %s and {col} = %s", (folder, ref))
    if not cur.fetchone():
        cur.execute("select coalesce(max(sort_order), 0) + 10 s from nav.item where folder_id = %s", (folder,))
        kind = "report" if col == "report_id" else "master"
        cur.execute(f"insert into nav.item (folder_id, kind, {col}, matrix, sort_order) values (%s,%s,%s,%s,%s)",
                    (folder, kind, ref, matrix, cur.fetchone()["s"]))


def library(cur, S, dash, live):
    """The folder's Gap side. Staged (live=False): the dashboard link's audience is admins only (PREVIEW roles; reports.tree.all
    sees every item) and the masters are drafts (only masters.manage sees them), so other users see nothing. Published: audience
    cleared, masters live."""
    aud = [] if live else PREVIEW
    if dash:   # a set without a dashboard (rdc-grc-po) has only its detailed reports
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, kind, url, status, audience_roles, tags,"
                    " matrix) values (%s,%s,%s,'department','WAREHOUSE','link',%s,'live',%s,%s,'gap_one')"
                    " on conflict (code) do update set audience_roles = excluded.audience_roles, updated_at = now() returning id",
                    (S["dash_code"], S["dash_name"], S["gap"], f"/reports/dynamic/{dash}", aud, S["tags"]))
        _item(cur, S["folder"], "report_id", cur.fetchone()["id"], "gap_one")
    for d in S["details"]:
        cur.execute("select id from mst.master where code = %s", (d[1],))
        _item(cur, S["folder"], "master_id", cur.fetchone()["id"], "gap_detail")
    if live:
        if dash:
            cur.execute("update bi.dataset set status = 'live', updated_at = now() where code = %s", (S["ds"],))
            cur.execute("update bi.report set status = 'published', updated_at = now() where id = %s", (dash,))
        cur.execute("update mst.master set status = 'live', updated_at = now() where code = any(%s)", ([d[1] for d in S["details"]],))
    print("library (%s): %s | %s" % ("live" if live else "admins only", S.get("dash_name", "-"), " | ".join(d[3] for d in S["details"])))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("set", choices=sorted(SETS))
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stage", action="store_true")
    g.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    S = SETS[a.set]
    import psycopg
    from psycopg.rows import dict_row
    if a.stage:
        views(S)
    with psycopg.connect(os.environ["PULSE_DATABASE_URL"], row_factory=dict_row) as con, con.cursor() as cur:
        dash = stage(cur, S)
        library(cur, S, dash, live=a.publish)
    if dash:
        print("dashboard: /reports/dynamic/%s" % dash)
    for d in S["details"]:
        print("%s: /masters/view/%s" % (d[3], d[1]))
