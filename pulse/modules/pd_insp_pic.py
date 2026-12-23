"""INSP. PIC. gap reports (B&M > PRODUCT DEVELOPMENT), 18-Dec-2026 piyush: the two formats of Desktop "GAP REPORTS.xlsx" as
link-only MIS pages (pulse/mis_ui/pages/insp-pic.js):
  * /mis/insp-pic-gap        DIV WISE SUB DIV MAJ CAT WISE INSP. PIC. GAP REPORT (TOT PIC, ABOVE 2 DAYS AGEING; pictures pending
                             approval more than 2 days after submission by DIV / SUB DIV / MAJ CAT / MVGR 1);
  * /mis/insp-pic-app-delay  INSP. PIC. APP DELAY GAP REPORT (TOT PIC, TOT APP PENDING, DES. HEAD / PD MGR / CAT HEAD pending; the
                             same grid with pictures waiting more than 2 days at each approval level).

Rows: master pd-insp-pic = Snowflake PULSE.V_MST_PD_INSP_PIC (snowflake/pd-insp-pic/v_mst_pd_insp_pic.sql), one row per PLM
inspiration picture. The PLM app (plm.v2retail.net) copies them to BRONZE.PLM_INSPIRATIONS / PLM_INSPIRATION_APPROVAL_STEPS at
07:00 and 12:00 IST (craftpack-studio scripts/sync-plm-to-snowflake.ts).

seed(cur): the master, and the two links in the PRODUCT DEVELOPMENT folder once (GAP + ONE LINER in both titles = the library
grid's Gap > One liner column; first filed without ONE LINER, renamed from those titles once).

23-Dec-2026 piyush (user): "make these as V2 Pulse dashboard type report, not the MIS type". Both are now V2Pulse dashboards
(/reports/dynamic/<id>: tiles, charts, slicers, drill tables) on dataset pd_insp_pic over the same view, so the numbers are the
MIS pages' numbers. seed() swaps each MIS link in the library for its dashboard in the same folder and place (once), and no longer
files the MIS links. The MIS pages still open by URL.
"""
import json
import uuid

from .bi_catalog import D, M, V

MASTER = "pd-insp-pic"
SOURCE = "V2RETAIL.PULSE.V_MST_PD_INSP_PIC"
FOLDER = "b8cc0b1a-f789-466d-9121-75b8d0ba3565"      # B&M (dept:SOURCING) > PRODUCT DEVELOPMENT
BASE = "https://v2pulse.v2retail.com/mis/"
LINKS = [("insp-pic-gap", "DIV WISE SUB DIV MAJ CAT WISE INSP. PIC. GAP REPORT - ONE LINER"),
         ("insp-pic-app-delay", "INSP. PIC. APP DELAY GAP REPORT - ONE LINER")]
# 18-Dec-2026 (user): "move them to one liner" - the first titles, renamed once to the ones above (ONE LINER in the name =
# the library grid's Gap > One liner column); a later rename in the library stays
OLD_TITLES = {"insp-pic-gap": "DIV WISE SUB DIV MAJ CAT WISE INSP. PIC. GAP REPORT", "insp-pic-app-delay": "INSP. PIC. APP DELAY GAP REPORT"}
COLS = [("ROW_NO", "number", False), ("INSP_NO", "text", False), ("INSP_NAME", "text", False), ("DIVISION", "text", True),
        ("SUB_DIVISION", "text", True), ("MAJ_CAT", "text", True), ("MVGR_1", "text", True), ("MVGR_2", "text", True),
        ("INSP_TYPE", "text", True), ("INSP_PURPOSE", "text", True), ("STATUS", "text", True), ("PENDING_LEVEL", "number", True),
        ("PENDING_WITH", "text", True), ("DESIGNER", "text", True), ("LAST_APPROVED_BY", "text", True), ("SUBMITTED_DATE", "date", True),
        ("SUBMITTED_AT", "text", False), ("WAITING_SINCE", "text", False), ("AGEING_DAYS", "number", False),
        ("LEVEL_AGE_DAYS", "number", False), ("PENDING", "number", False), ("OVER_2D", "number", False),
        ("PEND_DES_HEAD", "number", False), ("PEND_PD_MGR", "number", False), ("PEND_CAT_HEAD", "number", False),
        ("PEND_BM_HEAD", "number", False), ("DELAY_DES_HEAD", "number", False), ("DELAY_PD_MGR", "number", False),
        ("DELAY_CAT_HEAD", "number", False), ("DELAY_BM_HEAD", "number", False), ("PHOTO", "text", False), ("LAST_SYNC", "text", False)]


def seed(cur):
    cols = [{"name": c, "label": c, "type": t, "key": c == "ROW_NO",
             "searchable": c in ("INSP_NO", "INSP_NAME", "MAJ_CAT", "MVGR_1", "DESIGNER"), "filterable": f, "hidden": False}
            for c, t, f in COLS]
    cur.execute("select audience_roles from mst.master where code = 'pd-nominated-fab-to-po'")   # same people as the PD reports
    a = cur.fetchone()
    audience = (a or {}).get("audience_roles") or []
    cur.execute(
        "insert into mst.master (code, name, description, layer, owner_dept, source_object, columns, default_sort, sensitivity,"
        " refresh_note, status, audience_roles, tags, cache_seconds) values (%s,%s,%s,'department','SOURCING',%s,%s,'ROW_NO','internal',"
        "%s,'live',%s,%s,900) on conflict (code) do update set name = excluded.name, description = excluded.description,"
        " source_object = excluded.source_object, columns = excluded.columns, refresh_note = excluded.refresh_note,"
        " updated_at = now() where mst.master.columns is distinct from excluded.columns or mst.master.source_object is distinct from"
        " excluded.source_object or mst.master.description is distinct from excluded.description",
        (MASTER, "PLM inspiration pictures (data for the INSP. PIC. gap reports)",
         "PLM app (plm.v2retail.net) inspiration pictures, live: DIV / SUB DIV / MAJ CAT / MVGR 1, approval status, pending level"
         " (DES. HEAD / PD MGR / CAT HEAD / B&M HEAD), ageing since submission and at the current level, more-than-2-days flags."
         " MIS pages /mis/insp-pic-gap and /mis/insp-pic-app-delay.", SOURCE, json.dumps(cols),
         "PLM -> Snowflake at 07:00 and 12:00 IST (BRONZE.PLM_INSPIRATIONS); ageing worked out when read.", audience,
         ["B&M", "PRODUCT DEVELOPMENT", "PLM"]))
    seed_dash(cur)


# ---------------------------------------------------------------- dashboards (23-Dec-2026)
_DIM_IP = [D("division", "DIV", "DIVISION", group="Merchandise"), D("sub_division", "SUB DIV", "SUB_DIVISION", group="Merchandise"),
           D("maj_cat", "MAJ CAT", "MAJ_CAT", group="Merchandise"), D("mvgr_1", "MVGR 1", "MVGR_1", group="Merchandise"),
           D("mvgr_2", "MVGR 2", "MVGR_2", group="Merchandise"),
           D("insp_type", "Inspiration type", "INSP_TYPE", group="Picture"), D("insp_purpose", "Purpose", "INSP_PURPOSE", group="Picture"),
           D("insp_no", "INSP NO", "INSP_NO", group="Picture"), D("insp_name", "Inspiration", "INSP_NAME", group="Picture"),
           D("status", "Status", "STATUS", group="Approval"), D("pending_with", "Pending with", "PENDING_WITH", group="Approval"),
           D("designer", "Designer", "DESIGNER", group="Approval"), D("last_approved_by", "Last approved by", "LAST_APPROVED_BY", group="Approval"),
           D("ageing_days", "Ageing days (since submitted)", "AGEING_DAYS", "number", group="Approval"),
           D("level_age_days", "Days at current level", "LEVEL_AGE_DAYS", "number", group="Approval"),
           D("month", "Submitted month", "SUBMITTED_DATE", "date", "Time", "month"),
           D("week", "Submitted week", "SUBMITTED_DATE", "date", "Time", "week"),
           D("date", "Submitted date", "SUBMITTED_DATE", "date", "Time")]
_MEA_IP = [M("pics", "TOT PIC", "INSP_NO", agg="count_distinct", time_agg="sum"),
           M("pending", "TOT APP PENDING", "PENDING", time_agg="sum"),
           M("over_2d", "PIC >02 DAYS AGEING", "OVER_2D", time_agg="sum"),
           M("over_2d_pct", "% of pending >02 days", agg="ratio", num="over_2d", den="pending", fmt="pct"),
           M("pend_des_head", "Pending DES. HEAD", "PEND_DES_HEAD", time_agg="sum"),
           M("pend_pd_mgr", "Pending PD MGR", "PEND_PD_MGR", time_agg="sum"),
           M("pend_cat_head", "Pending CAT HEAD", "PEND_CAT_HEAD", time_agg="sum"),
           M("pend_bm_head", "Pending B&M HEAD", "PEND_BM_HEAD", time_agg="sum"),
           M("delay_des_head", "DES. HEAD >02 days", "DELAY_DES_HEAD", time_agg="sum"),
           M("delay_pd_mgr", "PD MGR >02 days", "DELAY_PD_MGR", time_agg="sum"),
           M("delay_cat_head", "CAT HEAD >02 days", "DELAY_CAT_HEAD", time_agg="sum"),
           M("delay_bm_head", "B&M HEAD >02 days", "DELAY_BM_HEAD", time_agg="sum"),
           M("avg_ageing", "Avg ageing days", "AGEING_DAYS", agg="avg", fmt="num", time_agg="last"),
           M("max_level_age", "Max days at level", "LEVEL_AGE_DAYS", agg="max", fmt="num", time_agg="last")]
# 23-Dec-2026 (user): show the actual figure (2,40,000), never 2.4K / 2.4L - format "count" is the dashboards' whole-number format
for _m in _MEA_IP:
    if _m.get("format") == "num":
        _m["format"] = "count"
DS_CODE = "pd_insp_pic"
DATASETS = [dict(code=DS_CODE, name="PLM inspiration pictures (INSP. PIC. gap)",
                 description="PLM app inspiration pictures, live: DIV / SUB DIV / MAJ CAT / MVGR, approval status and level, ageing since"
                             " submission and at the current level, more-than-2-days flags. Same view as the INSP. PIC. gap reports.",
                 view="V_MST_PD_INSP_PIC", snapshot_dim=None, scope=None, cache=900, audience=None,
                 refresh="PLM -> Snowflake at 07:00 and 12:00 IST (BRONZE.PLM_INSPIRATIONS); ageing worked out when read.",
                 dimensions=_DIM_IP, measures=_MEA_IP)]
_SL = [{"dim": "division"}, {"dim": "sub_division"}, {"dim": "maj_cat"}, {"dim": "mvgr_1"}, {"dim": "pending_with"}, {"dim": "designer"}]
_GRID = ["division", "sub_division", "maj_cat", "mvgr_1"]
GAP_DASH = dict(
    report_code="pd-insp-pic-gap-dash", slug="insp-pic-gap", id_name="pd-insp-pic-gap-dashboard",
    name="DIV WISE SUB DIV MAJ CAT WISE INSP. PIC. GAP DASHBOARD", category="Product development", dataset=DS_CODE,
    description="PLM inspiration pictures still pending approval more than 2 days after they were submitted, by DIV / SUB DIV /"
                " MAJ CAT / MVGR 1. Tiles, charts and the gap grid; click through to the pictures.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Gap", "slicers": _SL, "visuals": [
            V("k1", "kpi", "TOT PIC", 0, 0, 3, 2, measures=["pics"]),
            V("k2", "kpi", "TOT APP PENDING", 3, 0, 3, 2, measures=["pending"]),
            V("k3", "kpi", "ABOVE 2 DAYS AGEING", 6, 0, 3, 2, measures=["over_2d"]),
            V("k4", "kpi", "% of pending above 2 days", 9, 0, 3, 2, measures=["over_2d_pct"]),
            V("c1", "column", "Pictures above 2 days by DIV", 0, 2, 4, 6, dims=["division"], measures=["over_2d"], sort={"by": "over_2d", "dir": "desc"}),
            V("b1", "bar", "Top MAJ CAT above 2 days", 4, 2, 5, 6, dims=["maj_cat"], measures=["over_2d"], sort={"by": "over_2d", "dir": "desc"}, limit=15),
            V("d1", "donut", "Pending by level", 9, 2, 3, 6, dims=["pending_with"], measures=["pending"], sort={"by": "pending", "dir": "desc"}),
            V("t1", "table", "DIV / SUB DIV / MAJ CAT / MVGR 1 - NO. OF PIC >02 DAYS AGEING", 0, 8, 12, 9, dims=_GRID,
              measures=["over_2d", "pending", "pics", "avg_ageing"], sort={"by": "over_2d", "dir": "desc"}, limit=1000)]},
        {"id": "p2", "name": "Pictures", "slicers": _SL + [{"dim": "status"}], "visuals": [
            V("t1", "table", "Pictures (pending first by ageing)", 0, 0, 12, 12,
              dims=["insp_no", "insp_name", "division", "sub_division", "maj_cat", "mvgr_1", "status", "pending_with", "designer", "date", "ageing_days"],
              measures=["over_2d"], sort={"by": "ageing_days", "dir": "desc"}, limit=5000)]},
        {"id": "p3", "name": "Trend", "slicers": _SL, "visuals": [
            V("l1", "column", "Pictures submitted by day", 0, 0, 12, 6, dims=["date"], measures=["pics", "pending", "over_2d"], sort={"by": "date", "dir": "asc"}),
            V("t1", "table", "Designers", 0, 6, 12, 6, dims=["designer"], measures=["pics", "pending", "over_2d", "avg_ageing"],
              sort={"by": "over_2d", "dir": "desc"}, limit=500)]}]})
DELAY_DASH = dict(
    report_code="pd-insp-pic-app-delay-dash", slug="insp-pic-app-delay", id_name="pd-insp-pic-app-delay-dashboard",
    name="INSP. PIC. APP DELAY GAP DASHBOARD", category="Product development", dataset=DS_CODE,
    description="PLM inspiration pictures waiting more than 2 days at their current approval level: DES. HEAD -> PD MGR -> CAT HEAD."
                " Tiles, charts and the delay grid by DIV / SUB DIV / MAJ CAT / MVGR 1; click through to the pictures.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "App delay", "slicers": _SL, "visuals": [
            V("k1", "kpi", "TOT PIC", 0, 0, 3, 2, measures=["pics"]),
            V("k2", "kpi", "TOT APP PENDING", 3, 0, 3, 2, measures=["pending"]),
            V("k3", "kpi", "DES. HEAD", 6, 0, 2, 2, measures=["pend_des_head"]),
            V("k4", "kpi", "PD MGR", 8, 0, 2, 2, measures=["pend_pd_mgr"]),
            V("k5", "kpi", "CAT HEAD", 10, 0, 2, 2, measures=["pend_cat_head"]),
            V("c1", "column", "Above 2 days at each level, by DIV", 0, 2, 6, 6, dims=["division"],
              measures=["delay_des_head", "delay_pd_mgr", "delay_cat_head"], sort={"by": "delay_des_head", "dir": "desc"}),
            V("c2", "column", "Pending by level", 6, 2, 6, 6, dims=["pending_with"],
              measures=["pending"], sort={"by": "pending", "dir": "desc"}),
            V("t1", "table", "DIV / SUB DIV / MAJ CAT / MVGR 1 - NO. OF PIC >02 DAYS AGEING", 0, 8, 12, 9, dims=_GRID,
              measures=["delay_des_head", "delay_pd_mgr", "delay_cat_head", "pend_des_head", "pend_pd_mgr", "pend_cat_head", "pending"],
              sort={"by": "delay_des_head", "dir": "desc"}, limit=1000)]},
        {"id": "p2", "name": "Pictures", "slicers": _SL + [{"dim": "status"}], "visuals": [
            V("t1", "table", "Pictures (longest at their current level first)", 0, 0, 12, 12,
              dims=["insp_no", "insp_name", "division", "sub_division", "maj_cat", "mvgr_1", "pending_with", "last_approved_by", "designer", "date", "level_age_days"],
              measures=["delay_des_head", "delay_pd_mgr", "delay_cat_head"], sort={"by": "level_age_days", "dir": "desc"}, limit=5000)]},
        {"id": "p3", "name": "Approvers", "slicers": _SL, "visuals": [
            V("t1", "table", "Last approver of the pictures still pending", 0, 0, 12, 12, dims=["last_approved_by", "pending_with"],
              measures=["pending", "over_2d", "max_level_age"], sort={"by": "pending", "dir": "desc"}, limit=500)]}]})
REPORTS = [GAP_DASH, DELAY_DASH]


def seed_dash(cur):
    """The dataset and both dashboards follow this module on every deploy (insert, else update). Each MIS link in the library
    (url .../mis/<slug>) is swapped once for its dashboard, in the same folder and place; a dashboard already filed in the tree is
    left where an admin put it, and its MIS link is not filed again."""
    from .hero_catalog import rid
    d = DATASETS[0]
    cur.execute("select audience_roles from mst.master where code = %s", (MASTER,))
    a = cur.fetchone()
    audience = (a or {}).get("audience_roles") or []
    cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                " refresh_note, audience_roles, cache_seconds) values (%s,%s,%s,%s,%s,%s,null,null,%s,%s,%s) on conflict (code) do update"
                " set name = excluded.name, description = excluded.description, source_object = excluded.source_object,"
                " dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note,"
                " audience_roles = excluded.audience_roles, updated_at = now()",
                (d["code"], d["name"], d["description"], SOURCE, json.dumps(d["dimensions"]), json.dumps(d["measures"]),
                 d["refresh"], audience, d["cache"]))
    for r in REPORTS:
        cur.execute("insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)"
                    " values (%s,'library',%s,%s,%s,%s,%s,'published',%s) on conflict (id) do update set name = excluded.name,"
                    " description = excluded.description, category = excluded.category, dataset_code = excluded.dataset_code,"
                    " definition = excluded.definition, audience_roles = excluded.audience_roles, updated_at = now()",
                    (rid(r), r["name"], r["description"], r["category"], r["dataset"], json.dumps(r["definition"]), audience))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department','SOURCING','Data Platform','link',%s,%s,%s) on conflict (code) do update set"
                    " url = excluded.url, name = excluded.name, description = excluded.description, audience_roles = excluded.audience_roles",
                    (r["report_code"], r["name"], r["description"], "/reports/dynamic/%s" % rid(r), audience,
                     ["B&M", "PRODUCT DEVELOPMENT", "PLM", "dashboard"]))
        cur.execute("select id from rpt.report where code = %s", (r["report_code"],))
        did = cur.fetchone()["id"]
        mis = "%/mis/" + r["slug"]
        cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = 'dept:SOURCING'"
                    " and f.section = 'reports' and i.report_id = %s", (did,))
        if not cur.fetchone():
            # in the MIS link's place (same folder and sort order), else at the end of PRODUCT DEVELOPMENT
            cur.execute("select i.folder_id, i.sort_order from nav.item i join nav.folder f on f.id = i.folder_id where i.kind = 'link'"
                        " and (i.url like %s or i.url like %s) and not f.is_archived order by i.created_at limit 1", (mis, mis + "?%"))
            at = cur.fetchone()
            if not at:
                cur.execute("select id from nav.folder where id = %s and not is_archived", (FOLDER,))
                if not cur.fetchone():
                    continue
                cur.execute("select %s::uuid as folder_id, coalesce(max(sort_order), 0) + 10 as sort_order from nav.item where folder_id = %s",
                            (FOLDER, FOLDER))
                at = cur.fetchone()
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), at["folder_id"], did, at["sort_order"]))
        # the dashboard replaces the MIS page in the library: its link goes (the page itself still opens by URL)
        cur.execute("delete from nav.item where kind = 'link' and (url like %s or url like %s)", (mis, mis + "?%"))
