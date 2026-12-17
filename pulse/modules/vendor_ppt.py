"""Vendor PPT (B&M > PPT TO PO), 16-Dec-2026 piyush: the buying portal's PPT -> PO routing table (buying.v2retail.net/ppt-routing)
for vendor (PRES-) and app (APP-) presentations, as a link-only MIS page /mis/vendor-ppt (pulse/mis_ui/pages/vendor-ppt.js).

Rows: master bm-vendor-ppt = Snowflake PULSE.V_MST_VENDOR_PPT (snowflake/ppt-routing-14/05_v_mst_vendor_ppt.sql), refreshed daily with
the 07:00 IST SRM snapshot; steps on the portal's 14-step routing. Photos: GET /api/v1/vendor-ppt/photo, the PPT's photos from the SRM
PPT feed (the same feed the PPT TO PO DETAILS sheet uses), for anyone who can open the master.

seed(cur) also, once, from the 14-step change of 16-Dec-2026:
  * renames the B&M > PPT TO PO link "VENDOR PPT TO PRESENTATION" (/mis/ppt-to-po?tab=details) to "Vendor PPT" and points it here;
  * points the datasets srm_ppt_routing_pending and bm_mens_td_po_wip at their 14-step views (PULSE.*_14; the old views are owned by
    ACCOUNTADMIN and stay as they were).
"""
import json
import threading
import time

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..web import require
from .masters import _master
from .ppt_cost import _srm

router = APIRouter(prefix="/api/v1/vendor-ppt", tags=["bm"])
VIEW = require("masters.view")
MASTER = "bm-vendor-ppt"
SOURCE = "V2RETAIL.PULSE.V_MST_VENDOR_PPT"
FOLDER = "62e8587f-d5c9-4048-9bbd-376182b017f3"      # B&M > PPT TO PO
PAGE_URL = "https://v2pulse.v2retail.com/mis/vendor-ppt"
LINK_TITLE = "VENDOR PPT - ROUTING WISE REPORT PPT TO PO"   # 17-Dec-2026 (user), was "Vendor PPT"
DETAIL_URL = "https://v2pulse.v2retail.com/mis/ppt-to-po?tab=all"   # 17-Dec-2026 (user): PPT TO PO REPORT, ALL tab, Report > Detailed
DETAIL_TITLE = "PPT TO PO DETAILED REPORT"
DATASETS_14 = {   # dataset code -> (old source, 14-step source)
    "srm_ppt_routing_pending": ("V2RETAIL.PULSE.V_BI_SRM_PPT_PENDING", "V2RETAIL.PULSE.V_BI_SRM_PPT_PENDING_14"),
    "bm_mens_td_po_wip": ("V2RETAIL.PULSE.V_BI_BM_MENS_TD_PO_WIP", "V2RETAIL.PULSE.V_BI_BM_MENS_TD_PO_WIP_14"),
}
COLS = [("ROW_NO", "number", False), ("STATUS", "text", True), ("PPT_REC_DATE", "date", True), ("PPT_REC_TIME", "text", False),
        ("PPT_NUMBER", "text", False), ("SUBMISSION_TYPE", "text", True), ("SOURCE", "text", True), ("VENDOR_NAME", "text", True),
        ("VENDOR_CODE", "text", True), ("DIVISION", "text", True), ("SUB_DIVISION", "text", True), ("MAJ_CAT", "text", True),
        ("LAST_DONE", "text", True), ("CURRENT_STATUS", "text", True), ("STEP_NO", "number", True), ("LOT_AGEING_DAYS", "number", False),
        ("PROCESS_AGEING_DAYS", "number", False), ("PROGRESS", "text", True), ("LAST_UPDATE", "text", False), ("PO_NUMBER", "text", False),
        ("PO_DATE", "date", False), ("PRESENTATION_ID", "text", False), ("LAST_REFRESHED", "text", False)]

_ok: dict = {}
_ok_lock = threading.Lock()


def _check(ctx: Ctx):
    now = time.time()
    with _ok_lock:
        if _ok.get(ctx.user_id, 0) > now:
            return
    with db.tx() as cur:
        _master(cur, MASTER, ctx)            # 404 unless the caller can open the master
    with _ok_lock:
        _ok[ctx.user_id] = now + 300


@router.get("/photo")
def photo(ppt: str, vendor: str, date: str = "", ctx: Ctx = Depends(VIEW)):
    """Photos of one PPT: [{url, design_number}] (first ones first). Looked up in the SRM PPT feed by vendor and received date."""
    _check(ctx)
    ppt, vendor, date = ppt.strip()[:40], vendor.strip()[:120], date.strip()[:10]
    if not ppt or not vendor:
        raise HTTPException(422, "Give the PPT number and the vendor.")
    params = {"vendor": vendor}
    if len(date) == 10:
        params["date"] = date
    for p in (params, {"vendor": vendor, "days": "90"}):     # on its date first, else the vendor's last 90 days
        for x in _srm(p, 3600).get("ppts") or []:
            if str(x.get("ppt_no") or "").upper() == ppt.upper():
                return {"data": [{"url": f.get("url"), "design_number": f.get("design_number")} for f in (x.get("photos") or [])
                                 if f.get("url")][:12]}
    return {"data": []}


def seed(cur):
    cols = [{"name": c, "label": c, "type": t, "key": c == "ROW_NO",
             "searchable": c in ("PPT_NUMBER", "VENDOR_NAME", "VENDOR_CODE", "MAJ_CAT"), "filterable": f, "hidden": False} for c, t, f in COLS]
    cur.execute("select audience_roles from mst.master where code = 'bm-ppt-to-po'")
    a = cur.fetchone()
    audience = (a or {}).get("audience_roles") or []
    cur.execute(
        "insert into mst.master (code, name, description, layer, owner_dept, source_object, columns, default_sort, sensitivity,"
        " refresh_note, status, audience_roles, tags, cache_seconds) values (%s,%s,%s,'department','SOURCING',%s,%s,'ROW_NO','internal',"
        "%s,'live',%s,%s,1800) on conflict (code) do update set name = excluded.name, description = excluded.description,"
        " source_object = excluded.source_object, columns = excluded.columns, refresh_note = excluded.refresh_note,"
        " updated_at = now() where mst.master.columns is distinct from excluded.columns or mst.master.source_object is distinct from"
        " excluded.source_object or mst.master.description is distinct from excluded.description",
        (MASTER, "Vendor PPT (data for MIS page)",
         "The buying portal PPT -> PO routing table (buying.v2retail.net/ppt-routing) for vendor (PRES-) and app (APP-) presentations:"
         " PENDING / DONE / ON HOLD / REJECTED, last done and current step on the 14-step routing, progress, lot and process ageing,"
         " PO. MIS page /mis/vendor-ppt.", SOURCE, json.dumps(cols),
         "Daily with the 07:00 IST SRM snapshot (BRONZE.SRM_PPT_ROUTING_PENDING + BRONZE.SRM_PRESENTATIONS).", audience,
         ["B&M", "PPT TO PO", "SRM"]))
    # the PPT TO PO folder link: "VENDOR PPT TO PRESENTATION" (the DETAILS sheet tab) -> "Vendor PPT" (this page), once
    cur.execute("update nav.item set title = %s, url = %s where folder_id = %s and kind = 'link'"
                " and url like %s and title = 'VENDOR PPT TO PRESENTATION'",
                (LINK_TITLE, PAGE_URL, FOLDER, "%/mis/ppt-to-po?tab=details%"))
    cur.execute("select 1 from nav.item where kind = 'link' and url like %s", ("%/mis/vendor-ppt%",))
    if not cur.fetchone():
        cur.execute("select id from nav.folder where id = %s and not is_archived", (FOLDER,))
        if cur.fetchone():
            cur.execute("select coalesce(max(sort_order), 0) + 10 as s from nav.item where folder_id = %s", (FOLDER,))
            cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,%s)",
                        (FOLDER, PAGE_URL, LINK_TITLE, cur.fetchone()["s"]))
    # 17-Dec-2026 (user): "Vendor PPT" -> LINK_TITLE (only from the old name, so a later rename in the library stays), and a
    # PPT TO PO DETAILED REPORT link (the PPT TO PO page on its ALL tab) next to it, once; no GAP / ONE LINER in either name = Report > Detailed
    cur.execute("update nav.item set title = %s where folder_id = %s and kind = 'link' and url like %s and title = 'Vendor PPT'",
                (LINK_TITLE, FOLDER, "%/mis/vendor-ppt%"))
    cur.execute("select 1 from nav.item where kind = 'link' and url like %s", ("%/mis/ppt-to-po?tab=all%",))
    if not cur.fetchone():
        cur.execute("select id from nav.folder where id = %s and not is_archived", (FOLDER,))
        if cur.fetchone():
            cur.execute("select coalesce(max(sort_order), 0) + 10 as s from nav.item where folder_id = %s", (FOLDER,))
            cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,%s)",
                        (FOLDER, DETAIL_URL, DETAIL_TITLE, cur.fetchone()["s"]))
    # 17-Dec-2026 (user): "the PPT TO PO report is the PPT TO PO detailed report, delete the first one": the folder's own
    # "PPT TO PO REPORT" link to /mis/ppt-to-po goes, once the DETAILED REPORT link (?tab=all) is there; the page itself stays
    cur.execute("select 1 from nav.item where folder_id = %s and kind = 'link' and url like %s", (FOLDER, "%/mis/ppt-to-po?tab=all%"))
    if cur.fetchone():
        cur.execute("delete from nav.item where folder_id = %s and kind = 'link' and upper(trim(title)) = 'PPT TO PO REPORT'"
                    " and url like %s and url not like %s", (FOLDER, "%/mis/ppt-to-po%", "%tab=all%"))
    # 14-step routing: datasets whose old view is owned by ACCOUNTADMIN read the new *_14 view (only from the old one)
    for code, (old, new) in DATASETS_14.items():
        cur.execute("update bi.dataset set source_object = %s, updated_at = now() where code = %s and upper(source_object) = %s",
                    (new, code, old))
