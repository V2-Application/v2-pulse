"""PD gap reports from the PLM app (B&M > PRODUCT DEVELOPMENT), 22-Dec-2026 piyush: sheets 3-19 of Desktop "GAP REPORTS (1).xlsx"
(tech pack preparation / approval delay, fabric identification, final sample approval, sample approval with deviations / rejection,
sample rejection, design / fabric changed after sample approval, fabric options, trims & accessories, sample quality failure,
approved sample vs tech pack mismatch, handover to production, sample submission, PD TNA not updated, approved sample not available
for bulk reference) as 17 link-only MIS pages (pulse/mis_ui/pages/pd-plm-gap.js). Sheets 1-2 are pd_insp_pic.py.

Rows: master pd-plm-gap = Snowflake PULSE.V_MST_PD_PLM_GAP (snowflake/pd-plm-gap/v_mst_pd_plm_gap.sql), one row per PLM techpack
article whose work has started, with a 1/0 flag per report, read from the full PLM mirror V2RETAIL.PLM (07:00 and 12:00 IST).
Built as shells: on 22-Dec-2026 PLM had no data for these steps, so every report shows 0 until PLM is used.

seed(cur): the master (same audience as the PD reports), and the 17 links in the PRODUCT DEVELOPMENT folder once
(GAP + ONE LINER in the title = the library grid's Gap > One liner column, as the INSP. PIC. reports).
"""
import json

MASTER = "pd-plm-gap"
SOURCE = "V2RETAIL.PULSE.V_MST_PD_PLM_GAP"
FOLDER = "b8cc0b1a-f789-466d-9121-75b8d0ba3565"      # B&M (dept:SOURCING) > PRODUCT DEVELOPMENT
BASE = "https://v2pulse.v2retail.com/mis/"
LINKS = [("pd-tp-plan", "TECH PACK PREPARATION - PLAN VS ACTUAL DELAY GAP REPORT - ONE LINER"),
         ("pd-tp-app-delay", "TECHPACK APP. DELAY GAP REPORT - ONE LINER"),
         ("pd-fab-ident", "FABRIC IDENTIFICATION - PLAN VS ACTUAL DELAY GAP REPORT - ONE LINER"),
         ("pd-final-samp", "FINAL SAMPLE APPROVAL PENDING GAP REPORT - ONE LINER"),
         ("pd-samp-dev", "SAMPLE APPROVAL WITH DEVIATIONS GAP REPORT - ONE LINER"),
         ("pd-samp-app-rej", "SAMPLE APPROVAL REJECTION GAP REPORT - ONE LINER"),
         ("pd-samp-rej", "SAMPLE REJECTION GAP REPORT - ONE LINER"),
         ("pd-des-chg", "DESIGN CHANGED AFTER SAMPLE APPROVAL GAP REPORT - ONE LINER"),
         ("pd-fab-opt", "FABRIC OPTIONS SUBMISSION DELAY GAP REPORT - ONE LINER"),
         ("pd-trim-ident", "TRIM & ACCESSORIES IDENTIFICATION DELAY GAP REPORT - ONE LINER"),
         ("pd-samp-qc", "SAMPLE QUALITY FAILURE GAP REPORT - ONE LINER"),
         ("pd-tp-mismatch", "APPROVED SAMPLE AND TECH PACK MISMATCH GAP REPORT - ONE LINER"),
         ("pd-fab-chg", "FABRIC CHANGED AFTER SAMPLE APPROVAL GAP REPORT - ONE LINER"),
         ("pd-handover-delay", "APPROVED SAMPLE HANDOVER TO PRODUCTION DELAY GAP REPORT - ONE LINER"),
         ("pd-samp-sub", "SAMPLE SUBMISSION - PLAN VS ACTUAL DELAY GAP REPORT - ONE LINER"),
         ("pd-tna-not-upd", "PRODUCT DEVELOPMENT TNA NOT UPDATED GAP REPORT - ONE LINER"),
         ("pd-no-bulk-ref", "FINAL APPROVED SAMPLE NOT AVAILABLE FOR BULK REFERENCE GAP REPORT - ONE LINER")]
COLS = [("ROW_NO", "number", False),
        ("ARTICLE_NO", "text", False),
        ("DIVISION", "text", True),
        ("SUB_DIVISION", "text", True),
        ("MAJ_CAT", "text", True),
        ("MVGR_1", "text", True),
        ("MVGR_2", "text", True),
        ("WEAVE_01", "text", True),
        ("VEND_CODE", "text", True),
        ("VEND_NAME", "text", True),
        ("STAGE", "text", True),
        ("DEV_STAGE", "text", True),
        ("DESIGNER", "text", True),
        ("STAGE_CHANGED_AT", "text", False),
        ("TP_PLAN_DATE", "date", False),
        ("TP_ACT_DATE", "date", False),
        ("TP_PLAN", "number", False),
        ("TP_PREP_DELAY", "number", False),
        ("TP_PEND", "number", False),
        ("TP_PEND_DES_HEAD", "number", False),
        ("TP_PEND_PD_MGR", "number", False),
        ("TP_PEND_CAT_HEAD", "number", False),
        ("TP_DELAY_DES_HEAD", "number", False),
        ("TP_DELAY_PD_MGR", "number", False),
        ("TP_DELAY_CAT_HEAD", "number", False),
        ("FAB_ID_PLAN", "number", False),
        ("FAB_ID_DELAY", "number", False),
        ("FS_TOT", "number", False),
        ("FS_PEND", "number", False),
        ("FS_DELAY_DES_HEAD", "number", False),
        ("FS_DELAY_PD_MGR", "number", False),
        ("FS_DELAY_CAT_HEAD", "number", False),
        ("APP_DEV", "number", False),
        ("APP_DEV_RMK", "text", False),
        ("APP_REJ", "number", False),
        ("APP_REJ_BY", "text", False),
        ("APP_REJ_RMK", "text", False),
        ("SAMP_REJ", "number", False),
        ("SAMP_REJ_RMK", "text", False),
        ("DES_CHG", "number", False),
        ("DES_CHG_RMK", "text", False),
        ("DES_CHG_BY", "text", False),
        ("FAB_OPT_DELAY", "number", False),
        ("TRIM_DELAY", "number", False),
        ("SAMP_QC_FAIL", "number", False),
        ("SAMP_QC_RMK", "text", False),
        ("TP_MISMATCH", "number", False),
        ("TP_MISMATCH_RMK", "text", False),
        ("FAB_CHG", "number", False),
        ("FAB_CHG_RMK", "text", False),
        ("HANDOVER_DELAY", "number", False),
        ("SS_PLAN_DATE", "date", False),
        ("SS_ACT_DATE", "date", False),
        ("SS_PLAN", "number", False),
        ("SS_DELAY", "number", False),
        ("TNA_NOT_UPD", "number", False),
        ("NO_BULK_REF", "number", False),
        ("LAST_SYNC", "text", False)]


def seed(cur):
    cols = [{"name": c, "label": c, "type": t, "key": c == "ROW_NO",
             "searchable": c in ("ARTICLE_NO", "MAJ_CAT", "MVGR_1", "VEND_NAME", "DESIGNER"), "filterable": f, "hidden": False}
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
        (MASTER, "PLM techpack articles (data for the PD gap reports)",
         "PLM app (plm.v2retail.net) techpack articles with work started: DIV / SUB DIV / MAJ CAT / MVGR 1, WEAVE01 / MVGR2 / vendor,"
         " stage, and a 1/0 flag per B&M > PRODUCT DEVELOPMENT gap report (tech pack, fabric identification, sample approval,"
         " rejection, deviation, changes, handover, TNA). 17 MIS pages /mis/pd-*.", SOURCE, json.dumps(cols),
         "PLM -> Snowflake at 07:00 and 12:00 IST (full mirror V2RETAIL.PLM); ageing worked out when read.", audience,
         ["B&M", "PRODUCT DEVELOPMENT", "PLM"]))
    cur.execute("select id from nav.folder where id = %s and not is_archived", (FOLDER,))
    if not cur.fetchone():
        return
    for slug, title in LINKS:   # once: a later rename or move in the library stays
        cur.execute("select 1 from nav.item where kind = 'link' and url like %s", ("%/mis/" + slug,))
        if cur.fetchone():
            continue
        cur.execute("select coalesce(max(sort_order), 0) + 10 as s from nav.item where folder_id = %s", (FOLDER,))
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,%s)",
                    (FOLDER, BASE + slug, title, cur.fetchone()["s"]))
