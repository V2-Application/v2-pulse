r"""GAP versions of library report folders (22-Dec-2026, V64150): "same to same" copies of a folder's dashboard (Gap · One liner)
and detailed reports (Gap · Detailed) that show only the gap rows. Each SET below is one folder:

  grc-putaway  SCM > RDC-OPS > REPORTS > INBOUND > GRC vs Putaway ("the gap condition is all pending putaway above 1 day")
               Gap = crate scanned at GRC, putaway still pending more than 1 day later (AGEING_DAYS > 1).
               Dashboard copy leaves out "Date wise - GRC crate count" (all crates, done ones too) and "PO GRC - HU vs Without HU"
               (GRC counts, not pending crates). SQL: V_WM_GRC_VS_PUTAWAY_GAP.sql
  ge-grc       SCM > RDC-OPS > REPORTS > INBOUND > RDC-FLOOR PENDING-RPT ("gate entry done GRC pending above 2 days")
               Gap = gate entry done, GRC still pending more than 2 days later (PENDING_DAYS > 2). All dashboard pages kept.
               SQL: V_WM_GE_GRC_PENDING_GAP.sql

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
}


def views(S):
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "gap-reports"})
    cur = con.cursor()
    for stmt in [s.strip() for s in open(os.path.join(HERE, S["sql"]), encoding="utf-8").read().split(";")]:
        body = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            cur.execute(body)
            print("snowflake:", body.splitlines()[0])
    for view, title in [(S["ds_view"], S["dash_name"])] + [(d[2], d[3]) for d in S["details"]]:
        cur.execute(f"select count(*) from V2RETAIL.PULSE.{view}")
        print(f"rows ({title}):", cur.fetchone()[0])
    con.close()


def stage(cur, S):
    cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                " refresh_note, status, audience_roles, cache_seconds)"
                " select %s, name || %s, %s || ' ' || coalesce(description, ''), %s, dimensions, measures, snapshot_dim,"
                " scope_column, refresh_note, 'draft', audience_roles, cache_seconds from bi.dataset where code = %s"
                " on conflict (code) do nothing",
                (S["ds"], S["ds_suffix"], S["gap"], "V2RETAIL.PULSE." + S["ds_view"], S["src_ds"]))
    cur.execute("select id from bi.report where name = %s and dataset_code = %s", (S["dash_name"], S["ds"]))
    row = cur.fetchone()
    if row:
        dash = row["id"]
    else:
        cur.execute("select * from bi.report where id = %s", (S["src_dash"],))
        src = cur.fetchone()
        d = dict(src["definition"])
        d["pages"] = [p for p in d["pages"] if p.get("id") not in S["drop_pages"]]
        cur.execute("insert into bi.report (visibility, owner_id, name, description, category, dataset_code, definition, status,"
                    " audience_roles, copied_from) values (%s,%s,%s,%s,%s,%s,%s,'draft',%s,%s) returning id",
                    (src["visibility"], src["owner_id"], S["dash_name"], S["gap"] + " " + (src["description"] or ""),
                     src["category"], S["ds"], json.dumps(d), src["audience_roles"], src["id"]))
        dash = cur.fetchone()["id"]
    for src, code, view, title in S["details"]:   # a draft's title follows details; once live, a rename in the library stays
        cur.execute("insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns,"
                    " default_sort, scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)"
                    " select %s, %s, %s || ' ' || coalesce(description, ''), layer, owner_dept, steward_name, %s, columns,"
                    " default_sort, scope_column, sensitivity, refresh_note, 'draft', audience_roles, tags || '{gap}', cache_seconds"
                    " from mst.master where code = %s"
                    " on conflict (code) do update set name = excluded.name where mst.master.status = 'draft'",
                    (code, title, S["gap"], "V2RETAIL.PULSE." + view, src))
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
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, kind, url, status, audience_roles, tags,"
                " matrix) values (%s,%s,%s,'department','WAREHOUSE','link',%s,'live',%s,%s,'gap_one')"
                " on conflict (code) do update set audience_roles = excluded.audience_roles, updated_at = now() returning id",
                (S["dash_code"], S["dash_name"], S["gap"], f"/reports/dynamic/{dash}", aud, S["tags"]))
    _item(cur, S["folder"], "report_id", cur.fetchone()["id"], "gap_one")
    for _s, code, _v, _t in S["details"]:
        cur.execute("select id from mst.master where code = %s", (code,))
        _item(cur, S["folder"], "master_id", cur.fetchone()["id"], "gap_detail")
    if live:
        cur.execute("update bi.dataset set status = 'live', updated_at = now() where code = %s", (S["ds"],))
        cur.execute("update bi.report set status = 'published', updated_at = now() where id = %s", (dash,))
        cur.execute("update mst.master set status = 'live', updated_at = now() where code = any(%s)", ([d[1] for d in S["details"]],))
    print("library (%s): %s | %s" % ("live" if live else "admins only", S["dash_name"], " | ".join(d[3] for d in S["details"])))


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
    print("dashboard: /reports/dynamic/%s" % dash)
    for _s, code, _v, title in S["details"]:
        print("%s: /masters/view/%s" % (title, code))
