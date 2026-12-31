"""MIS (ported from DFS / sale-plan): saved MIS reports, sale / stock trend, day-wise trend, load monitor,
dependencies and product master, under /api/v1/mis/*. Pages are served from pulse/mis_ui.

The engine (SQL, catalogue, windows, conditions) is the DFS ml-engine code copied into pulse.mis_engine and
mounted here unchanged, so reports give the same numbers as DFS. V2Pulse adds what DFS left to the browser:
every route needs a V2Pulse sign-in and a mis.* permission, and the report owner is the signed-in employee
code (not a name the browser sends). Saved reports are shared with DFS (Snowflake BRONZE.MIS_REPORT_DEF)."""
import io
import json
import os
import re
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from .. import audit, db
from ..config import settings
from ..iam.context import Ctx
from ..mis_engine import CURRENT_ADMIN, CURRENT_USER
from ..mis_engine import export as mx
from ..mis_engine.routes import (sf_alloc_gap, sf_ars_alloc, sf_bin_report, sf_scm, sf_day_trend, sf_day_trend_report, sf_inv_dash,
                                 sf_inv_report, sf_mis_lineage, sf_mis_monitor, sf_mis_report, sf_mis_trend, sf_prod_master,
                                 sf_tna, sf_var_combined, sf_vert_inv_art)
from ..web import current, require

PREFIX = "/api/v1/mis"
VIEW, EXPORT, MANAGE, ADMIN = "mis.view", "mis.export", "mis.manage", "mis.admin"


# Engine calls that CHANGE data (loads, builds, view publishing) - mis.admin only.
ADMIN_CALLS = {("monitor", "/cache/clear"), ("lineage", "/drop-orphans"), ("var-combined", "/load"),
               ("var-combined", "/kpi-load"), ("vert-inv-art", "/build"), ("inv-report", "/publish-all"),
               ("inv-dash", "/build"), ("scm", "/custom"), ("scm", "/custom/preview")}


def _rule(section: str, method: str, sub: str) -> str:
    """The permission one engine call needs (DFS checked these only in the browser)."""
    if (section, sub) in ADMIN_CALLS or (section == "scm" and sub.startswith("/custom") and method != "GET"):
        return ADMIN
    if sub.endswith("/export") or (section, sub) == ("inv-report", "/split"):
        return EXPORT
    if section in ("report", "day-trend-report", "inv-report") and sub.startswith("/reports") and method in ("POST", "DELETE"):
        return MANAGE
    return VIEW


def _guard(section: str):
    def dep(request: Request, ctx: Ctx = Depends(current)) -> Ctx:
        sub = request.url.path[len(PREFIX) + 1 + len(section):] or "/"
        perm = _rule(section, request.method, sub)
        if not ctx.can(perm):
            audit.action_now(ctx, "access.denied", "permission", perm, {"path": request.url.path}, outcome="denied",
                             req=request)
            raise HTTPException(403, "You do not have access to this. Ask your V2Pulse administrator.")
        return ctx
    return dep


async def _bind_user(request: Request):
    """Report owner = the signed-in employee code. Async, so the value reaches the engine's worker thread."""
    ctx = request.state.ctx
    CURRENT_USER.set(ctx.emp_code if ctx else None)
    CURRENT_ADMIN.set(bool(ctx and ctx.can(ADMIN)))


# (section, engine router); mounted in app.py through ROUTERS
ENGINE = [("report", sf_mis_report.router), ("trend", sf_mis_trend.router), ("day-trend", sf_day_trend.router),
          ("day-trend-report", sf_day_trend_report.router), ("monitor", sf_mis_monitor.router),
          ("lineage", sf_mis_lineage.router), ("product-master", sf_prod_master.router),
          ("var-combined", sf_var_combined.router), ("vert-inv-art", sf_vert_inv_art.router),
          ("inv-report", sf_inv_report.router), ("bin", sf_bin_report.router), ("tna", sf_tna.router),
          ("inv-dash", sf_inv_dash.router), ("alloc", sf_ars_alloc.router), ("alloc-gap", sf_alloc_gap.router),
          ("scm", sf_scm.router)]


from .mis_row_access import only_full   # noqa: E402 - pages that cannot be limited to a person's stores / products


def include(app):
    for section, r in ENGINE:
        app.include_router(r, prefix=f"{PREFIX}/{section}", tags=["mis"],
                           dependencies=[Depends(_guard(section)), Depends(_bind_user), Depends(only_full)])
    app.include_router(router)
    from . import (mis_inv_vert_explorer, mis_plan360, mis_saved_reports, mis_st_art_explorer, mis_stmj_explorer,
                   mis_store_master, mis_var_explorer)
    app.include_router(mis_store_master.router, dependencies=[Depends(only_full)])
    app.include_router(mis_plan360.router, dependencies=[Depends(only_full)])
    app.include_router(mis_saved_reports.router)
    app.include_router(mis_var_explorer.router, dependencies=[Depends(only_full)])
    app.include_router(mis_stmj_explorer.router)
    app.include_router(mis_st_art_explorer.router)
    from . import mis_tna_rtng_explorer   # T&A Routing Explorer (10-Nov-2026)
    app.include_router(mis_tna_rtng_explorer.router)
    from . import mis_tna_grc_explorer   # T&A GRC Pending Explorer (19-Nov-2026)
    # Vendor Performance (10-Dec-2026, V60755): the SRM page /analytics/vendor-performance, B&M > VENDOR. Guarded.
    try:
        from . import mis_vendor_perf_explorer
        app.include_router(mis_vendor_perf_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Vendor performance explorer not loaded")
    app.include_router(mis_tna_grc_explorer.router)
    app.include_router(mis_tna_grc_explorer.router_pp)   # PP gap reports, own layout (18-Dec-2026)
    from . import mis_tna_grc_dsbd   # T&A GRC Pending Dashboards, the report's grouped tabs (19-Nov-2026)
    app.include_router(mis_tna_grc_dsbd.router)
    # SRM Live GRC Tracker - T&A one liner (27-Nov-2026, Pinku). Guarded: a problem here never stops the app.
    try:
        from . import mis_srm_grc_tracker
        app.include_router(mis_srm_grc_tracker.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("SRM GRC tracker explorer not loaded")
    # T&A Gap Report - function wise, Excel grid (28-Nov-2026, Pinku). Guarded: a problem here never stops the app.
    try:
        from . import mis_tna_gap_explorer
        app.include_router(mis_tna_gap_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("T&A gap explorer not loaded")
    # T&A PO Deletion - Excel grid (30-Nov-2026, Pinku). Guarded: a problem here never stops the app.
    try:
        from . import mis_tna_po_del_explorer
        app.include_router(mis_tna_po_del_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("T&A PO deletion explorer not loaded")
    # STK PLAN Explorer - MRST by ST DIV / ST FL DIV / ST FL SUBDIV / ST-SSN / ST-MAJCAT tabs (08-Dec-2026, V65022). Guarded.
    try:
        from . import mis_stk_plan_explorer
        app.include_router(mis_stk_plan_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("STK PLAN explorer not loaded")
    # CURRENT MRST DISPLAY GAP - ST DIV tab in the Excel format (09-Dec-2026, V65022). Guarded.
    try:
        from . import mis_stk_plan_div
        app.include_router(mis_stk_plan_div.router)
        app.include_router(mis_stk_plan_div.router_fl)   # 10-Dec-2026: the floor tabs (ST FL DIV, ST FL SUBDIV)
        for _r in mis_stk_plan_div.routers_copies:   # 22-Dec-2026: CURRENT MRST 1 .. 8 (own layouts)
            app.include_router(_r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("STK PLAN ST DIV tab not loaded")
    # AUDIT SCRAP SALE - SALES CONSILDATE Excel grid (02-Dec-2026, Pinku). Guarded: a problem here never stops the app.
    try:
        from . import mis_audit_scrap_explorer
        app.include_router(mis_audit_scrap_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Audit scrap sale explorer not loaded")
    # AUDIT SCRAP SALE REPORT - Summary Detailed as a Region > Area > Store tree with grouped columns (11-Dec-2026, V64150). Guarded.
    try:
        from . import mis_audit_scrap_summary_explorer
        app.include_router(mis_audit_scrap_summary_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Audit scrap sale summary explorer not loaded")
    # HR RETAIL Excel grid - HR DASHBOARD ONE LINER sheet HR RETAIL (09-Dec-2026, V64150). HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_retail_explorer
        app.include_router(mis_hr_retail_explorer.router, dependencies=[_Depends(mis_hr_retail_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR RETAIL explorer not loaded")
    # Retail Support GAP REPORT in the Excel format - SEAT / NAPS / GEO ATTENDANCE / PUNCH LOCATION (10-Dec-2026, V65022). Guarded.
    try:
        from . import mis_hr_gap_explorers
        for r in mis_hr_gap_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR GAP explorers not loaded")
    # DESIGNATION WISE SALARY GAP REPORT tree, previous month's payroll (14-Dec-2026, V64150). HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_salary_gap_explorer
        app.include_router(mis_hr_salary_gap_explorer.router, dependencies=[_Depends(mis_hr_salary_gap_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR salary gap explorer not loaded")
    # RETAIL RECRUITMENT TRACKER - SUMMARY-RPT / PENDING / DONE / HOLD / REJECTED trees (14-Dec-2026, V64150). HR / EXEC / PLATFORM only.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_recruit_explorers
        for r in mis_hr_recruit_explorers.routers():
            app.include_router(r, dependencies=[_Depends(mis_hr_recruit_explorers.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR recruitment explorers not loaded")
    # HIERARCHY TRACKER - MANPOWER PLAN tree (10-Dec-2026, V64150). HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_manpower_explorer
        app.include_router(mis_hr_manpower_explorer.router, dependencies=[_Depends(mis_hr_manpower_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR manpower plan explorer not loaded")
    # HIGH ATTRITION STORE GAP REPORT Excel grid (10-Dec-2026, Pinku). HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_attrition_explorer
        app.include_router(mis_hr_attrition_explorer.router, dependencies=[_Depends(mis_hr_attrition_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR high attrition explorer not loaded")
    # GAP-GENDER RATIO tree (10-Dec-2026, V64150). HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_gender_explorer
        app.include_router(mis_hr_gender_explorer.router, dependencies=[_Depends(mis_hr_gender_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR gender ratio explorer not loaded")
    # FBCJ ENTRY GAP REPORT Excel grid (11-Dec-2026, V64150; Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > Retail Finance). Guarded.
    try:
        from . import mis_fbcj_gap_explorer
        app.include_router(mis_fbcj_gap_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("FBCJ entry gap explorer not loaded")
    # BD ROUTING SUMMARY REPORT - DETAILED, one Excel grid per sheet (24-Dec-2026; BD > SUB DEPT > ROUTING). Guarded.
    try:
        from . import mis_bd_gap_explorers, mis_bd_routing_explorers   # + the 14 BD gap reports, one grid per sheet
        for r in mis_bd_routing_explorers.routers() + mis_bd_gap_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("BD routing explorers not loaded")
    # GND GAP REPORT Excel grid (15-Dec-2026, Pinku; Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT). Guarded.
    try:
        from . import mis_gnd_gap_explorer
        app.include_router(mis_gnd_gap_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("GND gap explorer not loaded")
    # DIV / SSN WISE SPACE VS SALE CONTRIBUTION gap trees (14-Dec-2026, V64150; Retail Support > 01-PAN INDIA SUPPORT >
    # GAP REPORT): one explorer for both reports (DIV WISE | SSN DIV WISE, SSN WISE | SSN DIV WISE). Guarded.
    try:
        from . import mis_space_sale_gap_explorer
        app.include_router(mis_space_sale_gap_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("space vs sale gap explorer not loaded")
    # SM-ASM E-CODE RELEASE GAP REPORT Excel grid (11-Dec-2026, V64150; Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT).
    # HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_smasm_gap_explorer
        app.include_router(mis_hr_smasm_gap_explorer.router, dependencies=[_Depends(mis_hr_smasm_gap_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("SM-ASM e-code release gap explorer not loaded")
    # BGV BGT VS ACT REPORT REVIEW tree (14-Dec-2026, V64150; Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT).
    # HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_bgv_gap_explorer
        app.include_router(mis_hr_bgv_gap_explorer.router, dependencies=[_Depends(mis_hr_bgv_gap_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("BGV BGT vs ACT report review explorer not loaded")
    # LOCAL STAFF BGV GAP REPORT tree (14-Dec-2026, V64150; Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT, in the place of
    # the flat master hr-local-staff-bgv-gap-report). HR / EXEC / PLATFORM only. Guarded.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_local_bgv_explorer
        app.include_router(mis_hr_local_bgv_explorer.router, dependencies=[_Depends(mis_hr_local_bgv_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Local staff BGV gap explorer not loaded")
    # INVENTORY SUMMARY tree (21-Dec-2026, V64150; Inventory > REPORTS > INVENTORY SUMMARY): store opening / purchase / sale /
    # closing per month, PLANT > SLOC > MJ_CAT > MJ_CAT DESCRIPTION > MOVEMENT. Guarded.
    try:
        from . import mis_inv_stk_summary_explorer
        app.include_router(mis_inv_stk_summary_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("inventory summary explorer not loaded")
    # ASN DETAILED REPORT (16-Dec-2026, Pinku; PO COMT > ASN): SRM ASNs, one grid per status tab. Guarded.
    try:
        from . import mis_asn_explorers
        for r in mis_asn_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("ASN detailed report explorers not loaded")
    try:   # ASN DASHBOARD (16-Dec-2026, PO COMT > ASN, One liner): KPI cards and charts, /mis/asn-dashboard
        from . import mis_asn_dashboard
        app.include_router(mis_asn_dashboard.router, dependencies=[Depends(only_full)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("ASN dashboard not loaded")
    try:   # ASN DAILY SUMMARY REPORT (16-Dec-2026, PO COMT > ASN): the SRM portal's ASN Daily Report, /mis/asn-summary
        from . import mis_asn_summary
        app.include_router(mis_asn_summary.router, dependencies=[Depends(only_full)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("ASN daily summary report not loaded")
    # PRESENTATION DETAILED REPORT (22-Dec-2026, Pinku; PO COMT > PRESENTATION): buying portal PPT -> PO Routing, one grid per tab. Guarded.
    try:
        from . import mis_ppt_explorers
        for r in mis_ppt_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Presentation detailed report explorers not loaded")
    # PLANOGRAM - NATIONAL MODEL as an Excel grid (24-Dec-2026, V65022; Planning > PLANNOGRAM & DPN), like CURRENT MRST. Guarded.
    try:
        from . import mis_plng_nat_explorer
        app.include_router(mis_plng_nat_explorer.router)
        # 28-Dec-2026 V65022: + PLANOGRAM - ST BOM / ST BOM SUMMARY / CO BOM SUMMARY as Excel grids, the same way
        from . import mis_plng_bom_explorer
        for _r in mis_plng_bom_explorer.routers:
            app.include_router(_r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Planogram national model explorer not loaded")
    try:   # PLANNING - PROJECT TRACKER 2026-27 as an Excel grid + Upload workbook (31-Dec-2026, V65022; Planning > PROJECT/TASK TRACKER)
        from . import mis_plnprj_explorer
        for _r in mis_plnprj_explorer.routers:
            app.include_router(_r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Planning project tracker explorer not loaded")
    try:   # PRESENTATION SUMMARY REPORT + DASHBOARD (22-Dec-2026, PO COMT > PRESENTATION): /mis/ppt-summary, /mis/ppt-dashboard
        from . import mis_ppt_dashboard
        app.include_router(mis_ppt_dashboard.router, dependencies=[Depends(only_full)])
        app.include_router(mis_ppt_dashboard.sum_router, dependencies=[Depends(only_full)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Presentation summary / dashboard not loaded")
    # VENDOR GRT reports (22-Dec-2026, Pinku; PO COMT > VENDOR GRT): Kolkata DC vendor GRT Excel - detailed (2 tabs), summary,
    # dashboard over PULSE.V_DC_VENDOR_GRT. Guarded.
    try:
        from . import mis_vgrt_explorers
        for r in mis_vgrt_explorers.routers():
            app.include_router(r)
        from . import mis_vgrt_dashboard
        app.include_router(mis_vgrt_dashboard.router, dependencies=[Depends(only_full)])
        app.include_router(mis_vgrt_dashboard.sum_router, dependencies=[Depends(only_full)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Vendor GRT reports not loaded")
    # NEXT 7 DAYS VENDOR MEETING (23-Dec-2026, Pinku; PO COMT > VENDOR MEETING): SRM portal appointments over
    # PULSE.V_SRM_APPOINTMENTS. Guarded.
    try:
        from . import mis_vmeet
        app.include_router(mis_vmeet.router, dependencies=[Depends(only_full)])
        from . import mis_vmeet_detail   # VENDOR MEETING DETAILED REPORT (SRM meeting reports)
        app.include_router(mis_vmeet_detail.router, dependencies=[Depends(only_full)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Vendor meeting report not loaded")
    # PP SAMPLE reports (16-Dec-2026, Pinku; PO COMT > PP): detailed (6 tabs), summary, dashboard over BRONZE.SRM_PP_ARTICLE_STATUS. Guarded.
    try:
        from . import mis_pp_explorers
        for r in mis_pp_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("PP sample detailed report explorers not loaded")
    try:
        from . import mis_pp_dashboard, mis_pp_summary
        app.include_router(mis_pp_dashboard.router, dependencies=[Depends(only_full)])
        app.include_router(mis_pp_summary.router, dependencies=[Depends(only_full)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("PP sample dashboard / summary not loaded")
    # SAMPLING PRODUCTIVITY (24-Dec-2026; PO COMT > PP): one liner + detail explorer over PULSE.V_SRM_SAMPLING_* (SRM push). Guarded.
    try:
        from . import mis_sampling, mis_sampling_explorers
        app.include_router(mis_sampling.router, dependencies=[Depends(only_full)])
        for r in mis_sampling_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Sampling productivity reports not loaded")
    # SEAT BGT VS ACT MANPOWER - GAP REPORT Excel grid, GRC PEND PO WISE look (11-Dec-2026, Pinku). HR / EXEC / PLATFORM only.
    try:
        from fastapi import Depends as _Depends
        from . import mis_hr_seat_gap_explorer
        app.include_router(mis_hr_seat_gap_explorer.router, dependencies=[_Depends(mis_hr_seat_gap_explorer.hr_only)])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("HR seat gap explorer not loaded")
    # VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (30-Dec-2026; Reports > SOURCING > T&A > VENDOR MANAGEMENT): the team's
    # Excel as an MIS grid over PULSE.V_VND_MJ_CAP_PLAN_PO. Guarded.
    try:
        from . import mis_vnd_mj_cap_explorer
        app.include_router(mis_vnd_mj_cap_explorer.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("Vendor MAJ CAT capacity vs plan vs PO explorer not loaded")
    from . import mis_day_trend_explorer   # Day Wise Trend Explorer - periods as rows (10-Nov-2026)
    app.include_router(mis_day_trend_explorer.router)
    for r in mis_inv_vert_explorer.routers():
        app.include_router(r)
    from . import mis_po_var_explorer   # PO Variant Explorer - DFS PO Variant / PO Pending (12-Nov-2026)
    app.include_router(mis_po_var_explorer.router)
    # Allocation explorers - the 30 V2Pulse allocation reports as MIS explorers (13-Nov-2026, V41797). Guarded: a problem
    # here is logged and the rest of the app still starts (API /api/v1/mis/alc-x/<report code>).
    try:
        from . import mis_alc_explorers
        for r in mis_alc_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("allocation explorers not loaded")
    # Planning explorers - the Planning department's library reports from DFS (Akash sir module) as MIS explorers
    # (17-Nov-2026). Guarded the same way (API /api/v1/mis/pln-x/<report code>).
    try:
        from . import mis_pln_explorers
        for r in mis_pln_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("planning explorers not loaded")
    # Preset Library (18-Nov-2026): a file manager of folders holding every explorer's presets (/api/v1/mis/preset-lib)
    try:
        from . import mis_preset_library
        app.include_router(mis_preset_library.router)
        from . import mis_row_access
        app.include_router(mis_row_access.router)   # which rows (stores, products) a person sees
        app.include_router(mis_preset_library.acc.router)   # 30-Dec-2026: who may do what in it (/api/v1/mis/lib-access)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("preset library not loaded")
    # ST-MJ Gap Dashboard (19-Nov-2026): DFS /sf-stmj-gap - /api/v1/mis/stmj-gap
    try:
        from . import mis_stmj_gap
        app.include_router(mis_stmj_gap.router, dependencies=[Depends(only_full)])
        app.include_router(mis_stmj_gap.EXPLORER.router)   # the explorer (/api/v1/mis/stmj-gap)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("ST-MJ gap dashboard not loaded")
    # Display Gap / Sales Gap (23-Nov-2026): RAM SIR FORMAT 06-ST-MJ as explorers - /api/v1/mis/display-gap, /sales-gap
    try:
        from . import mis_mrst_gap
        app.include_router(mis_mrst_gap.DISPLAY.router)
        app.include_router(mis_mrst_gap.SALES.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("display / sales gap not loaded")
    # DC Maj-cat / DC Generic (23-Nov-2026): DC-MAJ-CAT / DC-GEN-ART FORMAT AS PER RAM SIR as explorers - /api/v1/mis/dc-mj, /dc-gen
    try:
        from . import mis_dc_rpt
        app.include_router(mis_dc_rpt.DC_MJ.router)
        app.include_router(mis_dc_rpt.DC_GEN.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("DC maj-cat / generic not loaded")
    # CURRENT MRDC DISPLAY GAP (11-Dec-2026): DC Maj-cat with its own columns (+ BGT vs MDL / AUTO differences) - /api/v1/mis/mrdc
    try:
        from . import mis_mrdc
        app.include_router(mis_mrdc.router)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("CURRENT MRDC DISPLAY GAP not loaded")
    # MRST / MRDC GAP reports (14-Dec-2026): one report per gap of CURRENT MRST / MRDC, each a drill-down tree -
    # /api/v1/mis/mrst-gap-{fix,qty,contb}, /api/v1/mis/mrdc-gap-{gnd,qty,fill}. Guarded: a problem here never stops the app.
    try:
        from . import mis_mrst_gap_hier
        for r in mis_mrst_gap_hier.routers:
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("MRST GAP reports not loaded")
    try:
        from . import mis_mrdc_gap_hier
        for r in mis_mrdc_gap_hier.routers:
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("MRDC GAP reports not loaded")
    # DFS saved MIS reports as explorers (18-Nov-2026: DAY-WISE-RXL-SUMMARY) - /api/v1/mis/dfs-x/<slug>
    try:
        from . import mis_dfs_rpt_explorers
        for r in mis_dfs_rpt_explorers.routers():
            app.include_router(r)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("pulse.mis").exception("DFS report explorers not loaded")

    # A Snowflake refusal (no grant, missing object, bad SQL) reaches the page with Snowflake's own reason instead of
    # the generic "error was logged" - MIS pages show it in their notice boxes.
    from snowflake.connector.errors import DatabaseError
    from ..web import problem

    @app.exception_handler(DatabaseError)
    async def _snowflake_problem(request: Request, exc: DatabaseError):
        msg = str(getattr(exc, "msg", "") or exc).strip().splitlines()
        return problem(502, "Snowflake refused this", (msg[-1] if msg else "Snowflake error")[:600], request)


router = APIRouter(prefix=PREFIX, tags=["mis"])


# ── Monitor: load a gap (DFS: planning-service /sf-mis-monitor-load-gap -> ml-engine /sf-var-combined/load) ──
class LoadGap(BaseModel):
    from_date: str
    to_date: str
    stores: list[str] = []


@router.post("/monitor/load-gap")
def load_gap(body: LoadGap, request: Request, ctx: Ctx = Depends(require(ADMIN))):
    """Re-load sale and stock for a date range (max 31 days) and optional stores: CALL the two BRONZE load
    procedures, logged in BRONZE.MIS_LOAD_RUN as triggered by the monitor."""
    req = sf_var_combined.LoadReq(from_date=body.from_date, to_date=body.to_date, stores=body.stores or None,
                                  triggered_by="monitor", operator=ctx.emp_code)
    out = sf_var_combined.sf_var_combined_load(req)
    audit.action_now(ctx, "mis.monitor.load_gap", "mis", "day_wise_load", body.model_dump(), req=request)
    return out


# ── Excel output: one report as .xlsx, and the multi-report workbook (DFS: Node exceljs) ─────────────
def _run_req(d: dict) -> sf_mis_report.RunReq:
    return sf_mis_report.RunReq(**{k: v for k, v in d.items() if k in sf_mis_report.RunReq.model_fields})


def _xlsx(buf: bytes, filename: str):
    return Response(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post("/report/export-xlsx", dependencies=[Depends(only_full)])
def export_xlsx(body: dict, request: Request, ctx: Ctx = Depends(require(EXPORT))):
    req = _run_req(body)
    CURRENT_USER.set(ctx.emp_code)
    buf = io.BytesIO()
    out = mx.write_xlsx(buf, [(None, req)])
    audit.action_now(ctx, "mis.report.export", "mis_report", req.slug or "preview",
                     {"format": "xlsx", "rows": out[0]["rows"], "from": req.from_date, "to": req.to_date}, req=request)
    return _xlsx(buf.getvalue(), f"{mx.file_safe(out[0]['name'])}_{req.from_date}_to_{req.to_date}.xlsx")


class BookSheet(BaseModel):
    slug: str
    sheet: str | None = None
    filters: dict | None = None
    col_filters: list | None = None
    layout: str | None = None


class Book(BaseModel):
    name: str = "MIS workbook"
    from_date: str
    to_date: str
    sheets: list[BookSheet]


@router.post("/book", dependencies=[Depends(only_full)])
def book(body: Book, request: Request, ctx: Ctx = Depends(require(EXPORT))):
    """Several saved reports, one sheet each, in one workbook (DFS 'multi-report workbook')."""
    if not body.sheets or len(body.sheets) > 30:
        raise HTTPException(422, "Pick 1 to 30 reports.")
    CURRENT_USER.set(ctx.emp_code)
    reqs = [(s.sheet, sf_mis_report.RunReq(slug=s.slug, from_date=body.from_date, to_date=body.to_date, filters=s.filters,
                                           col_filters=s.col_filters, layout=s.layout)) for s in body.sheets]
    buf = io.BytesIO()
    try:
        out = mx.write_xlsx(buf, reqs)
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit.action_now(ctx, "mis.book.export", "mis_report", ",".join(s.slug for s in body.sheets)[:200],
                     {"sheets": out, "from": body.from_date, "to": body.to_date}, req=request)
    return _xlsx(buf.getvalue(), f"{mx.file_safe(body.name)}_{body.from_date}_to_{body.to_date}.xlsx")


# ── Report templates (DFS: planning-service templates/MIS/<slug>.xlsx) ─────────────────────────────────
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")


def _tpl_dir():
    d = settings().mis_template_dir
    os.makedirs(d, exist_ok=True)
    return d


def _slug(slug):
    if not _SLUG.match(slug or ""):
        raise HTTPException(400, "bad report URL")
    return slug


class _Plain:
    """Stands in for sf_cancel's QueryGuard where nothing can disconnect (server-side calls)."""
    @staticmethod
    def execute(cur, sql, *a, **k):
        return cur.execute(sql, *a, **k)


def _report_columns(slug):
    j = sf_mis_report._mis_run_body(sf_mis_report.RunReq(slug=slug, from_date="2026-01-01", to_date="2026-01-01",
                                                         limit=1), _Plain)
    return j.get("columns") or [], j.get("name") or slug


@router.get("/template/{slug}")
def template_get(slug: str, ctx: Ctx = Depends(require(VIEW))):
    p = os.path.join(_tpl_dir(), f"{_slug(slug)}.xlsx")
    if not os.path.isfile(p):
        raise HTTPException(404, "No template uploaded for this report yet.")
    with open(p, "rb") as fh:
        return _xlsx(fh.read(), f"{slug}-TEMPLATE.xlsx")


@router.get("/template/{slug}/info")
def template_info(slug: str, ctx: Ctx = Depends(require(VIEW))):
    folder = _tpl_dir()
    p = os.path.join(folder, f"{_slug(slug)}.xlsx")
    meta = {}
    try:
        with open(p + ".meta.json", encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        pass
    rows = mx.template_rows(folder, slug)
    return {"exists": os.path.isfile(p), "bytes": os.path.getsize(p) if os.path.isfile(p) else 0,
            "nameRow": rows["nameRow"], "dataRow": rows["dataRow"], "updatedAt": meta.get("updatedAt"),
            "updatedBy": meta.get("updatedBy"), "sourceFile": meta.get("sourceFile"),
            "mappedColumns": meta.get("mappedColumns")}


try:   # multipart uploads need python-multipart (requirements.txt); without it only the upload is missing
    import python_multipart  # noqa: F401
    _UPLOADS = True
except ImportError:
    _UPLOADS = False


async def template_upload(slug: str, request: Request, file: UploadFile = File(...), nameRow: int = Form(1),
                          dataRow: int = Form(0), ctx: Ctx = Depends(require(MANAGE))):
    import openpyxl
    _slug(slug)
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(413, "Template is larger than 25 MB.")
    if nameRow < 1 or dataRow < 0 or (dataRow and dataRow <= nameRow):
        raise HTTPException(422, "Column-name row must be 1 or more; data row must be 0 (append) or below the name row.")
    try:
        ws = openpyxl.load_workbook(io.BytesIO(data)).worksheets[0]
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Not a readable .xlsx workbook: {e}")
    from starlette.concurrency import run_in_threadpool
    CURRENT_USER.set(ctx.emp_code)
    columns, rname = await run_in_threadpool(_report_columns, slug)
    valid = {str(c).upper() for c in columns}
    names = [n for _, n in mx._row_names(ws, nameRow)]
    unknown = [n for n in names if n not in valid]
    folder = _tpl_dir()
    p = os.path.join(folder, f"{slug}.xlsx")
    archived = None
    if os.path.isfile(p):
        archived = f"{p}.{datetime.now().strftime('%Y-%m-%dT%H-%M-%S')}.bak"
        os.replace(p, archived)
    with open(p, "wb") as fh:
        fh.write(data)
    with open(p + ".meta.json", "w", encoding="utf-8") as fh:
        json.dump({"nameRow": nameRow, "dataRow": dataRow, "updatedAt": datetime.now().isoformat(timespec="seconds"),
                   "updatedBy": ctx.emp_code, "sourceFile": file.filename, "mappedColumns": len(names)}, fh, indent=2)
    audit.action_now(ctx, "mis.template.upload", "mis_report", slug, {"file": file.filename, "matched": len(names) - len(unknown)},
                     req=request)
    matched = len(names) - len(unknown)
    return {"ok": True, "nameRow": nameRow, "dataRow": dataRow, "mappedColumns": matched, "unmatched": unknown[:40],
            "headerRowGuess": mx.best_header_row(ws, valid), "archived": os.path.basename(archived) if archived else None,
            "message": f'Template saved for "{rname}": {matched} of {len(names)} heading(s) on row {nameRow} match report columns'
                       + (", rows appended after the end of the sheet." if not dataRow else f", data written from row {dataRow} down.")}


if _UPLOADS:
    router.post("/template/{slug}")(template_upload)


@router.post("/template-export", dependencies=[Depends(only_full)])
def template_export(body: dict, request: Request, ctx: Ctx = Depends(require(EXPORT))):
    req = _run_req(body)
    slug = _slug(req.slug or "")
    folder = _tpl_dir()
    tpl = os.path.join(folder, f"{slug}.xlsx")
    if not os.path.isfile(tpl):
        raise HTTPException(404, "No template uploaded for this report yet.")
    CURRENT_USER.set(ctx.emp_code)
    conn, cur, hdr, meta = mx.report_cursor(req)
    try:
        buf, n = mx.template_fill(tpl, mx.template_rows(folder, slug), hdr, cur)
    except ValueError as e:
        raise HTTPException(422, str(e))
    finally:
        conn.close()
    audit.action_now(ctx, "mis.report.export", "mis_report", slug, {"format": "template", "rows": n}, req=request)
    return _xlsx(buf, f"{slug}_{req.from_date}_to_{req.to_date}.xlsx")


# ── saved views (column layout, filters, sort) per user and page - DFS kept these in SQL Server ─────────
class ViewIn(BaseModel):
    name: str
    state: dict
    is_default: bool = False


@router.get("/views/{page}")
def views_list(page: str, ctx: Ctx = Depends(require(VIEW))):
    with db.tx() as cur:
        cur.execute("select id, name, state, is_default, updated_at from ops.mis_view where user_id = %s and page = %s"
                    " order by name", (ctx.user_id, page[:80]))
        return {"data": cur.fetchall()}


@router.post("/views/{page}")
def views_save(page: str, body: ViewIn, ctx: Ctx = Depends(require(VIEW))):
    from psycopg.types.json import Jsonb
    name = body.name.strip()[:80]
    if not name:
        raise HTTPException(422, "Give the view a name.")
    with db.tx() as cur:
        if body.is_default:
            cur.execute("update ops.mis_view set is_default = false where user_id = %s and page = %s", (ctx.user_id, page[:80]))
        cur.execute("insert into ops.mis_view (user_id, page, name, state, is_default) values (%s,%s,%s,%s,%s)"
                    " on conflict (user_id, page, name) do update set state = excluded.state, is_default = excluded.is_default,"
                    " updated_at = now() returning id", (ctx.user_id, page[:80], name, Jsonb(body.state), body.is_default))
        return {"id": cur.fetchone()["id"]}


@router.delete("/views/{page}/{vid}")
def views_delete(page: str, vid: int, ctx: Ctx = Depends(require(VIEW))):
    with db.tx() as cur:
        cur.execute("delete from ops.mis_view where id = %s and user_id = %s", (vid, ctx.user_id))
    return {"ok": True}


def _menu(ctx) -> bool:
    """30-Dec-2026: does the left menu show the reports outside CENTRAL-REPORTS (their endpoints check for themselves)?"""
    from .mis_lib_access import menu
    try:
        return menu(ctx)
    except HTTPException:
        return True


def _lib_access(ctx) -> bool:
    """30-Dec-2026: the CENTRAL-REPORTS Access page shows only to the people it belongs to."""
    from .mis_lib_access import is_panel_user
    return is_panel_user(ctx)


@router.get("/me")
def me(ctx: Ctx = Depends(require(VIEW))):
    """What the MIS pages may show for this user."""
    return {"emp_code": ctx.emp_code, "name": ctx.display_name,
            "can": {"export": ctx.can(EXPORT), "manage": ctx.can(MANAGE), "admin": ctx.can(ADMIN),
                    "dumps": ctx.can("dumps.view"), "lib_access": _lib_access(ctx), "menu": _menu(ctx)}}
