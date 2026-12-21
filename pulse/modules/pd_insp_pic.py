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
"""
import json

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
    cur.execute("select id from nav.folder where id = %s and not is_archived", (FOLDER,))
    if not cur.fetchone():
        return
    for slug, title in LINKS:   # once: a later rename or move in the library stays
        cur.execute("update nav.item set title = %s where kind = 'link' and url like %s and title = %s",
                    (title, "%/mis/" + slug + "%", OLD_TITLES[slug]))
        cur.execute("select 1 from nav.item where kind = 'link' and url like %s", ("%/mis/" + slug + "%",))
        if cur.fetchone():
            continue
        cur.execute("select coalesce(max(sort_order), 0) + 10 as s from nav.item where folder_id = %s", (FOLDER,))
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,%s)",
                    (FOLDER, BASE + slug, title, cur.fetchone()["s"]))
