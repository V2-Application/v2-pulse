"""Idempotent start-up seed: roles, rules, departments, portals, datasets, report queries, jobs."""
import json
import os
import uuid

from .config import settings
from .modules import bi, hero_catalog, masters, portals
from .sync.hr import DEPARTMENTS, seed_static

SRC = None  # filled from settings at call time

JOBS = [  # code, name, schedule
    ("hr_sync", "HR directory and org tree from HRMS", "every:60m"),
    ("refresh:store_directory", "Store directory snapshot", "daily:07:40"),
    # One minute after the Report Portal's own refreshes (03:00, 07:30, 14:00, 20:00 IST), while
    # COMPUTE_WH is still awake: the Control Tower then costs no extra warehouse wake-ups.
    ("ct_refresh", "Control Tower snapshot (Report Portal collector)", "daily:03:01,07:31,14:01,20:01"),
    ("portal_health", "Portal up/down checks", "every:10m"),
    ("masters_profile", "Masters: row counts and columns from Snowflake", "daily:07:45"),
    ("bi_prewarm", "Dynamic reports: pre-run library reports so they open from cache (08:00-22:00 IST)", "every:25m"),
    ("audit_partitions", "Create next months' log partitions, drop expired ones", "daily:01:10"),
    ("housekeeping", "Expire caches, sign-in states and old sessions", "daily:01:20"),
    ("db_backup", "Nightly database backup (pg_dump, 14 days kept)", "daily:02:00"),
    ("dump_dispatch", "Dump Scheduler: start due and requested dumps (runs them in the background)", "every:1m"),
    ("var_explorer_build", "Variant Explorer: rebuild the summary when a new day is loaded (05:00-15:00 IST)", "every:10m"),
    ("stmj_explorer_build", "ST-MJ Explorer: rebuild the ST-MJ table when a new day is loaded (05:00-15:00 IST)", "every:10m"),
    ("st_art_explorer_build", "ST-ARTICLE Explorer: rebuild the ST-ARTICLE table when a new day is loaded (05:00-15:00 IST)", "every:10m"),
    ("dt_trend_explorer_build", "Day Wise Trend Explorer: rebuild the store x article x day table when a new day is loaded (05:00-15:00 IST)", "every:10m"),
    ("dtrxl_build", "MIS Day Wise RXL Summary (DT): store DFS's view VW_DT_DAY_WISE_RXL_SUMMARY when a new sale day is loaded (05:00-15:00 IST)", "every:20m"),
    # Change checks need no warehouse; only datasets whose source changed are copied (see data/mart.py)
    ("mart_sync", "Pulse Mart: copy changed dashboard data from Snowflake into Postgres", "every:5m"),
    # 20-Nov-2026: the V2Pulse health dashboard's 30-day summary (Postgres only, no Snowflake)
    ("health_refresh", "V2Pulse health dashboard: refresh its 30-day summary of the query log", "every:15m"),
    # 15-Dec-2026: new Project / Project Planning share sheets -> masters in the Project tree (pulse/modules/share_auto.py);
    # 18-Dec-2026: Loss Prevention was added and taken out again the same day (raw cells hold passwords / Aadhaar)
    # 23-Dec-2026: GREEN / YELLOW / RED of the photo links in DC Generic and T_ST_MJ_GEN_CLR (pulse/modules/mis_article_photo.py)
    ("pic_status_refresh", "Article photos: which generic x colour has a photo (PIC URL colours and filter)", "daily:22:30"),
    # 26-Dec-2026: the tables, and the minutes between two checks, are set on /mis/fast-copy (pulse/modules/mis_fast_copy.py)
    ("mis_fast_copy", "MIS fast copy: copy the tables switched on in MIS workspace > Fast Copy after each load", "every:10m"),
    ("share_auto_sync", "Project share: file new share sheets as reports in their library folders", "every:60m"),
]


def contracts(sch: str):
    return [{
        "code": "store_directory", "name": "Store directory", "owner_dept": "PLATFORM",
        "description": "Every store with its zone, region and cluster and the named area heads.",
        "source_object": sch + ".V_STORE_HIERARCHY (Retail Hub STORE_HIERARCHY)",
        "source_sql": ("select store_code, store_name, state, zone_code, region_code, cluster_code, cluster_head_ecode,"  # nosec B608 - only fixed column names / constant SQL fragments are joined; values are bound parameters
                       " cluster_head_name, region_head_ecode, zone_head_ecode, synced_at from %s.V_STORE_HIERARCHY" % sch),
        "freshness_column": "synced_at", "target_table": "snap.store_directory", "cadence_minutes": 1440,
        "min_rows": 300, "max_swing_pct": 20,
    }]


def query_defs(sch: str):
    return [{
        "code": "org.store_hierarchy", "name": "Store hierarchy (live)",
        "sql_template": ("select store_code, store_name, state, zone_code, region_code, cluster_code, cluster_head_ecode,"  # nosec B608 - only fixed column names / constant SQL fragments are joined; values are bound parameters
                         " cluster_head_name, synced_at from %s.V_STORE_HIERARCHY where {scope}"
                         " and (%%(zone)s is null or zone_code = %%(zone)s) order by store_code" % sch),
        "params": {"zone": {"type": "str", "required": False, "max_len": 20}},
        "scope_column": "store_code", "permission": "reports.view", "cache_seconds": 1800, "max_rows": 5000,
    }]


def run(cur):
    s = settings()
    # Two web workers and the worker service all seed at start-up; serialise them.
    cur.execute("select pg_advisory_xact_lock(7140001)")
    kept_order = _user_order(cur)
    seed_static(cur)
    company = _ensure_skeleton(cur)
    # 23-Dec-2026: Retail Operations folders moved to a new place (ro_layout.MOVES), before any pack files its reports. Own savepoint.
    cur.execute("savepoint ro_moves")
    try:
        from .modules import ro_layout
        ro_layout.move_folders(cur)
        cur.execute("release savepoint ro_moves")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint ro_moves")
        import logging
        logging.getLogger("pulse").exception("Retail Ops folder moves skipped")
    portals.seed(cur)
    for c in contracts(s.sf_source_schema):
        cols = list(c)
        cur.execute("insert into data.contract (%s) values (%s) on conflict (code) do update set %s, updated_at = now()"  # nosec B608 - only fixed column names / constant SQL fragments are joined; values are bound parameters
                    % (", ".join(cols), ", ".join(["%s"] * len(cols)),
                       ", ".join("%s = excluded.%s" % (k, k) for k in cols if k != "code")), [c[k] for k in cols])
    for q in query_defs(s.sf_source_schema):
        cols = list(q)
        cur.execute("insert into data.query_def (%s) values (%s) on conflict (code) do update set %s"  # nosec B608 - only fixed column names / constant SQL fragments are joined; values are bound parameters
                    % (", ".join(cols), ", ".join(["%s"] * len(cols)),
                       ", ".join("%s = excluded.%s" % (k, k) for k in cols if k != "code")),
                    [json.dumps(q[k]) if k == "params" else q[k] for k in cols])
    masters.seed(cur)
    hero_catalog.seed(cur)   # before bi.seed: the hero datasets carry their own cache and audience
    bi.seed(cur)
    for code, name, sched in JOBS:
        cur.execute("insert into ops.job (code, name, schedule, next_run_at) values (%s,%s,%s,now())"
                    " on conflict (code) do update set name = excluded.name", (code, name, sched))
    # 26-Dec-2026: PULSE_FAST_COPY of env.bat, once. Own savepoint: dev runs on the same database and may be deployed before the migration
    cur.execute("savepoint fast_copy")
    try:
        from .modules import mis_fast_copy_store
        mis_fast_copy_store.import_env(cur)
        cur.execute("release savepoint fast_copy")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint fast_copy")
        import logging
        logging.getLogger("pulse").exception("Fast copy settings not taken over")
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, kind, query_code)"
                " values ('store-hierarchy', 'Store hierarchy', 'Every store you can see, with its zone, region, cluster and"
                " cluster head. Opens as a table.', 'central', 'PLATFORM', 'table', 'org.store_hierarchy')"
                " on conflict (code) do nothing returning id")
    new = cur.fetchone()
    if new:
        f = _root_folder(cur, "central", "Company-wide", "Reports certified for the whole company.")
        cur.execute("insert into nav.item (folder_id, kind, report_id) values (%s,'report',%s)", (f, new["id"]))
    # 15-Dec-2026: a local run on the live database sets PULSE_SKIP_DEPLOY_FOLDERS=1, so testing a new report never files
    # its library cards before the server has its pages
    if os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") != "1":
        _deploy_folders(cur)
    # 18-Dec-2026: Retail Support '<REPORT> - ONE LINER' entries + the Detailed entries opening their detail tab - after the deploy
    # scripts, which re-set those entries' urls (add_hr_offer_*.sql ...). Own savepoint.
    cur.execute("savepoint rs_oneliners")
    try:
        from .modules import rs_oneliners
        rs_oneliners.seed(cur)
        cur.execute("release savepoint rs_oneliners")
    except Exception:  # noqa: BLE001 - never block the start-up
        import logging
        cur.execute("rollback to savepoint rs_oneliners")
        logging.getLogger("pulse").exception("rs_oneliners not seeded")
    # 30-Dec-2026: EBIDTA (ebidta.py) links in Retail Operations > HO > EBIDTA, before the layout. Own savepoint.
    cur.execute("savepoint ebidta")
    try:
        from .modules import ebidta
        ebidta.seed(cur)
        cur.execute("release savepoint ebidta")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint ebidta")
        import logging
        logging.getLogger("pulse").exception("EBIDTA links not filed")
    # 21-Dec-2026: GROWTH & DE-GROWTH (gdg.py) links in Retail Operations > HO > DE GROWTH STORES, before the layout. Own savepoint.
    cur.execute("savepoint gdg")
    try:
        from .modules import gdg
        gdg.seed(cur)
        cur.execute("release savepoint gdg")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint gdg")
        import logging
        logging.getLogger("pulse").exception("GROWTH & DE-GROWTH links not filed")
    # 22-Dec-2026: the RXL reports (rxlr.py) in Retail Operations > HO > REPORT FORMAT > RXL, before the layout. Own savepoint.
    cur.execute("savepoint rxlr")
    try:
        from .modules import rxlr
        rxlr.seed(cur)
        cur.execute("release savepoint rxlr")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint rxlr")
        import logging
        logging.getLogger("pulse").exception("RXL reports not filed")
    # 24-Dec-2026: DISCOUNT TABLE IMPLEMENTATION (dti.py) in Retail Operations > HO > REPORT FORMAT > DISCOUNT TABLE, before the layout.
    cur.execute("savepoint dti")
    try:
        from .modules import dti
        dti.seed(cur)
        cur.execute("release savepoint dti")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint dti")
        import logging
        logging.getLogger("pulse").exception("DISCOUNT TABLE link not filed")
    # 22-Dec-2026: BARCODE ISSUE (bci.py) links in Retail Operations > HO > REPORT FORMAT > BARCODE ISSUE, before the layout. Own savepoint.
    cur.execute("savepoint bci")
    try:
        from .modules import bci
        bci.seed(cur)
        cur.execute("release savepoint bci")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint bci")
        import logging
        logging.getLogger("pulse").exception("BARCODE ISSUE links not filed")
    # 23-Dec-2026: MERCHANDISE ISSUES (miss.py) in Retail Operations > HO > ISSUE TRACKER > MERCHANDISE ISSUES and STORE > ISSUE TRACKER,
    # before the layout. Own savepoint.
    cur.execute("savepoint miss")
    try:
        from .modules import miss
        miss.seed(cur)
        cur.execute("release savepoint miss")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint miss")
        import logging
        logging.getLogger("pulse").exception("MERCHANDISE ISSUES links not filed")
    # 30-Dec-2026: Retail Support is a department (its Reports tree stays custom:retailsupport, reports.DEPT_TREES). Own savepoint.
    cur.execute("savepoint rs_dept")
    try:
        from .modules import rs_subjects
        rs_subjects.ensure_department(cur)
        cur.execute("release savepoint rs_dept")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint rs_dept")
        import logging
        logging.getLogger("pulse").exception("Retail Support department not created")
    # 29-Dec-2026: L & D department (dept:LND) and its LMS ASSESSMENT ANSWERS report (lnd.py). Own savepoint.
    cur.execute("savepoint lnd")
    try:
        from .modules import lnd
        lnd.seed(cur)
        cur.execute("release savepoint lnd")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint lnd")
        import logging
        logging.getLogger("pulse").exception("L & D department / LMS assessment links not filed")
    # 28-Dec-2026: COMMANDANT NAVIGATION REPORT T1 / T2 (cmdnav.py) in Retail Operations > HO, before the layout. Own savepoint.
    cur.execute("savepoint cmdnav")
    try:
        from .modules import cmdnav
        cmdnav.seed(cur)
        from .modules import cmdtcode   # HO > T-CODE: T-CODE FUNCTION WISE per territory
        cmdtcode.seed(cur)
        cur.execute("release savepoint cmdnav")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint cmdnav")
        import logging
        logging.getLogger("pulse").exception("COMMANDANT NAVIGATION REPORT links not filed")
    # 29-Dec-2026: HR MASTER (hrmaster.py) in Retail Support > MASTER, HR navigation (hrnav.py) in > NAVIGATION. Own savepoint.
    cur.execute("savepoint hrmaster")
    try:
        from .modules import hrmaster
        hrmaster.seed(cur)
        from .modules import hrnav
        hrnav.seed(cur)
        cur.execute("release savepoint hrmaster")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint hrmaster")
        import logging
        logging.getLogger("pulse").exception("HR MASTER / HR navigation not filed in Retail Support")
    # 30-Dec-2026: MAKER CHECKER and T-CODE MASTER (rs_mctcode.py) in Retail Support > MAKER/CHECKER and > T_CODE. Own savepoint.
    cur.execute("savepoint rs_mctcode")
    try:
        from .modules import rs_mctcode
        rs_mctcode.seed(cur)
        cur.execute("release savepoint rs_mctcode")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint rs_mctcode")
        import logging
        logging.getLogger("pulse").exception("MAKER CHECKER / T-CODE MASTER not filed in Retail Support")
    # 30-Dec-2026: B&M COMMANDANT NAVIGATION REPORT (bmnav.py) in B&M > NAVIGATION. Own savepoint.
    cur.execute("savepoint bmnav")
    try:
        from .modules import bmnav
        bmnav.seed(cur)
        cur.execute("release savepoint bmnav")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint bmnav")
        import logging
        logging.getLogger("pulse").exception("B&M navigation report not filed")
    # 31-Dec-2026: LOSS & PREVENTION COMMANDANT NAVIGATION REPORT (lpnav.py) in Loss & Prevention > NAVIGATION. Own savepoint.
    cur.execute("savepoint lpnav")
    try:
        from .modules import lpnav
        lpnav.seed(cur)
        cur.execute("release savepoint lpnav")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint lpnav")
        import logging
        logging.getLogger("pulse").exception("Loss & Prevention navigation report not filed")
    # 31-Dec-2026: FINANCE COMMANDANT NAVIGATION REPORT (finnav.py) in Finance > NAVIGATION. Own savepoint.
    cur.execute("savepoint finnav")
    try:
        from .modules import finnav
        finnav.seed(cur)
        cur.execute("release savepoint finnav")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint finnav")
        import logging
        logging.getLogger("pulse").exception("Finance navigation report not filed")
    # 31-Dec-2026: BD / NSO / PROJECT / ADMIN COMMANDANT NAVIGATION REPORTS (deptnav.py) in each library's NAVIGATION. Own savepoint.
    cur.execute("savepoint deptnav")
    try:
        from .modules import deptnav
        deptnav.seed(cur)
        cur.execute("release savepoint deptnav")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint deptnav")
        import logging
        logging.getLogger("pulse").exception("BD / NSO / Project / Admin navigation reports not filed")
    # 29-Dec-2026: MR-ST-MJ-FA-STK-REPORT (fastk.py), one liner + detailed, in Planning > FA. Own savepoint.
    cur.execute("savepoint fastk")
    try:
        from .modules import fastk
        fastk.seed(cur)
        cur.execute("release savepoint fastk")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint fastk")
        import logging
        logging.getLogger("pulse").exception("MR-ST-MJ-FA-STK-REPORT not filed in Planning > FA")
    # 30-Dec-2026: MR-ST-MJ-CO-STK-REPORT (costk.py), one liner + detailed, in Planning > CO. Own savepoint.
    cur.execute("savepoint costk")
    try:
        from .modules import costk
        costk.seed(cur)
        cur.execute("release savepoint costk")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint costk")
        import logging
        logging.getLogger("pulse").exception("MR-ST-MJ-CO-STK-REPORT not filed in Planning > CO")
    # 30-Dec-2026: FBCJ ENTRY GAP REPORT (ro_fbcj.py) in Retail Operations > FUNCTION > FINANCE, before the layout. Own savepoint.
    cur.execute("savepoint ro_fbcj")
    try:
        from .modules import ro_fbcj
        ro_fbcj.seed(cur)
        cur.execute("release savepoint ro_fbcj")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint ro_fbcj")
        import logging
        logging.getLogger("pulse").exception("FBCJ entry gap with reason not filed")
    # 15-Dec-2026: Retail Operations tab in the 15 COMMANDANT layout (ro_layout.py), after every pack has filed its reports.
    # Own savepoint: a failure is logged and leaves the tree as the packs filed it.
    cur.execute("savepoint ro_layout")
    try:
        from .modules import ro_layout
        ro_layout.seed(cur)
        cur.execute("release savepoint ro_layout")
    except Exception:  # noqa: BLE001 - never block the start-up
        cur.execute("rollback to savepoint ro_layout")
        import logging
        logging.getLogger("pulse").exception("Retail Ops layout not applied")
    # 15-Dec-2026: LAST - folders people archived or moved, that a seed above re-created by name, are folded back
    # (modules/seed_tidy.py). Own savepoint: a failure is logged and never stops the start.
    cur.execute("savepoint seed_tidy")
    try:
        from .modules import seed_tidy
        seed_tidy.run(cur)
        cur.execute("release savepoint seed_tidy")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint seed_tidy")
        import logging
        logging.getLogger("pulse").warning("seed_tidy skipped: %s", e)
    _restore_user_order(cur, kept_order)


def _user_order(cur):
    """Folders in every sibling group a person has put in order (nav.folder.user_ordered), with their place, before seeding."""
    cur.execute("""select f.id, f.parent_id, f.sort_order from nav.folder f where not f.is_archived and exists (
                     select 1 from nav.folder u where u.user_ordered and not u.is_archived and u.section = f.section
                        and u.tree = f.tree and u.parent_id is not distinct from f.parent_id)""")
    return cur.fetchall()


def _restore_user_order(cur, kept):
    """The seeds above write sort_order from code; put back the order people chose (only for folders still in the same place)."""
    for f in kept:
        cur.execute("update nav.folder set sort_order = %s where id = %s and parent_id is not distinct from %s"
                    " and sort_order is distinct from %s", (f["sort_order"], f["id"], f["parent_id"], f["sort_order"]))


# 25-Nov-2026: library folder scripts in deploy/ (Postgres takes only local connections, so they run at start-up
# instead of by hand). Each is idempotent; a failure is logged and rolled back to its savepoint - it never stops the start.
DEPLOY_FOLDER_SQL = ["add_current_mrst_display_gap.sql",
                     "add_current_mrdc_display_gap.sql",
                     "add_stk_plan_gap_hier.sql",   # 14-Dec-2026: + MRST GAP / MRDC GAP - HIERARCHY below CURRENT MRDC
                     "add_stk_plan_display_folder.sql",   # 15-Dec-2026: STK PLAN > DISPLAY > FIXTURE (GONDOLA) GAP (5) / STK QTY GAP (3)
                     "add_auto_display_live_plan.sql",   # 17-Dec-2026: + DISPLAY > AUTO DISPLAY LIVE PLAN (pln-adp-live)
                     "add_current_mrst_copies.sql",   # 22-Dec-2026: CURRENT MRST 1 .. 8 below CURRENT MRST DISPLAY GAP
                     "add_mrst_gap_limit_reports.sql",   # 23-Dec-2026: MRST - BGT VS AUTO / MODEL < 70% / > 130%
                     "display_section_folders.sql",   # 24-Dec-2026: Planning > DISPLAY in 7 heading sub-folders (after the scripts that file its cards)
                     "add_var_po_pr_po_mj_report.sql",
                     "add_gnd_gap_report.sql",   # 15-Dec-2026: + Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > GND GAP REPORT (/mis/gnd-gap)
                     "add_bm_hr_attendance_folder.sql",   # 15-Dec-2026: + B&M > HR: attendance trend / daily dashboards + LAST PUNCH VS. SEPERATION gap
                     "add_bm_ho_warehouse_folder.sql",   # 18-Dec-2026: + B&M > HO WAREHOUSE (after INVENTORY/STK), for the ZCRATE_RH01_FILE reports
                     "add_inv_stk_summary.sql",   # 21-Dec-2026: + Inventory > REPORTS > INVENTORY SUMMARY: tree /mis/inv-stk-summary + ONE LINER
                     "add_bm_ho_warehouse_reports.sql",   # 18-Dec-2026: there: ONE LINER, DASHBOARD, OUTPUT REPORT, GAP REPORT (PULSE.V_HO_WH_INVENTORY)
                     "add_hr_offer_gap_report.sql",   # 15-Dec-2026: Retail Support > 03-RETAIL HR > Recruitment > OFFER LETTER ISSUE - GAP REPORT
                     "add_hr_offer_reports.sql",   # 15-Dec-2026: + OFFER LETTER TAT / ACCEPTANCE / OFFER OR NOT JOIN gap reports there
                     "remove_retail_hr_dashboards.sql",   # 16-Dec-2026: 03-RETAIL HR > Dashboard without HR RETAIL STORE / HR RECRUITMENT DASHBOARD
                     "add_retail_support_hr_reports.sql",   # 16-Dec-2026: Retail Support > HR: RECRUITMENT TRACKER, HR RECRUITMENT DASHBOARD, MANPOWER PLAN
                     "remove_dept_structure_hr_reports.sql",   # 16-Dec-2026: those 3 out of Retail Support > DEPT STRUCTURE (they stay in HR)
                     "add_retail_support_hr_retail.sql",   # 17-Dec-2026: + Retail Support > HR: HR RETAIL STORE DASHBOARD (/mis/hr-retail), first
                     "add_hr_inactive_absc_gap.sql",   # 18-Dec-2026: + 03-RETAIL HR > GAP REPORT: HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT
                     "move_retail_planning_gap_reports.sql",   # 18-Dec-2026: INSTALLED VS CURRENT GND GAP REPORT (renamed) + DIV / SSN WISE SPACE VS SALE -> GAP REPORT > Retail Planning
                     "add_cont_report_folder.sql",   # 16-Dec-2026: Planning > GRID CONTRIBUTION > FIT (NAT-FIT, ST-FIT), FAB MAIN MVGR 2 (NAT-, ST-FAB_MAIN_MVGR_2)
                     "add_scm_logops_masters.sql",   # 16-Dec-2026: SCM > LOG-OPS > MASTER: 01-VEHICLE MASTER ... 20-VEHICLE ONLINE PAPER MASTER REPORT-2025
                     "add_scm_vehicle_master_reports.sql",   # 16-Dec-2026: 01-VEHICLE MASTER: ALL VEHICLE MASTER REPORT (Excel format + KPI cards)
                     # 18-Dec-2026: the RDC-OPS > MASTER folders BEFORE the reports filed in them (add_scm_master_reports.sql raises on a
                     # missing folder and its whole block rolls back - on a new server nothing was filed until the next start)
                     "add_scm_rdcops_masters.sql",   # 17-Dec-2026: SCM > RDC-OPS > MASTER: CENTRAL, GATE ENTRY, HR, INVENTORY, LP/ADMIN, MSA, QUALITY, RECEIVING
                     "add_scm_master_reports.sql",   # 16-Dec-2026: the other LOG-OPS > MASTER folders' Excel reports, same format (/scm-master/<code>)
                     "move_scm_rdcops_hr_reports.sql",   # 17-Dec-2026: the 7 RDC-OPS HR reports out of RDC-OPS > HR (now in RDC-OPS > MASTER > HR)
                     "remove_scm_logops_folders.sql",   # 17-Dec-2026: LOG-OPS > PLANNING, REPORT FORMATS, REVIEW SCORE CARD, DEPT STRUCTURE and MASTER > 08, 09, 11, 12, 14, 15, 16, 17, 19-TPT RATE removed
                     "add_scm_lorry_oneliner.sql",   # 30-Dec-2026: FLEET MANAGEMENT: LORRY RUNNING KM - ONE LINER (/lorry-running-km-oneliner)
                     "add_scm_logops_cla_sop.sql",   # 17-Dec-2026: SCM > LOG-OPS > SOP: LOGISTICS CLA SOP (the Word document, a file report)
                     "add_scm_vehicle_papers.sql",   # 23-Dec-2026: LOG-OPS > MASTER > VEHICLE PAPER DETAILS: 9 folders, files open from Cloudflare R2
                     # 22-Dec-2026: add_pln_lo_gnd_gap.sql (the two LAYOUT VS INSTD explorer links) no longer run: replaced by ONE
                     # report with STORE GAP / ST-FLR GAP tabs (/layout-gnd-gap, sopchk.LGG), which drops those two links
                     "add_bd_old_reports.sql",   # 24-Dec-2026: BD > OLD REPORTS: the 9 gap dashboards of BD > PLANNING (links moved)
                     "move_bd_sub_dept_to_old_reports.sql",   # 24-Dec-2026: BD > SUB DEPT folders into OLD REPORTS, + SUB DEPT > ROUTING (once)
                     "add_bd_routing_gap_reports.sql",   # 24-Dec-2026: BD > SUB DEPT > ROUTING, GAP: the routing portal's 14 gap reports
                     "add_bd_routing_detail_report.sql",   # 24-Dec-2026: BD > SUB DEPT > ROUTING: BD ROUTING SUMMARY REPORT - DETAILED
                     "add_bd_master_reports.sql",   # 28-Dec-2026: BD > SUB DEPT > MASTER: the routing portal's 6 BD masters (B16-B21)
                     "add_bd_ck_master_reports.sql",   # 30-Dec-2026: BD > SUB DEPT > MASTER: the 5 BD checklist masters of the portal's Checklist Master (after the folder above)
                     "add_alc_excel_reports.sql",   # 28-Dec-2026: Allocation > ALLOCATION > HR: REPLENISHMENT TEAM HIERARCHY / KRA; > T_CODE: FUNCTION MASTER (/scm-master/alc-*)
                     "add_vnd_mj_cap_report.sql",   # 30-Dec-2026: SOURCING > T&A > VENDOR MANAGEMENT (new): VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (/mis/vnd-mj-cap)
                     "add_adm_genset_tracker_report.sql",   # 30-Dec-2026: Admin > DG > MASTER > 1.5 DG MASTER: the portal's Genset Service Tracker, all columns
                     "remove_adm_dg_service_dashboard.sql",   # 30-Dec-2026: Admin > DG > MASTER > 1.5 DG MASTER: DG SERVICE DASHBOARD (one liner) taken out on request
                     "remove_adm_air_curtain_master.sql",      # 30-Dec-2026: Admin: AIR CURTAIN MASTER (uploaded master) taken out of the menu on request
                     "add_adm_ac_nw_gap_report.sql", "add_adm_equip_gap_reports.sql",   # 28-Dec-2026: Admin > AC > ... > 1.01-AC NOT WORKING GAP REPORT, Karma issues (old Excel links out)
                     "add_rs_kra_reports.sql"]   # 21-Dec-2026: Retail Support > Y/N: KRA planned blocks, one report per department (/scm-master/rs-kra-*)
                       # 11-Dec-2026: + CURRENT MRDC DISPLAY GAP; + B&M > PO RAISING > PR vs PO vs GRC vs OTB · MAJ-CAT (pln-var-po-pr-po-mj)   # 08-Dec-2026: Planning > STK PLAN Current MRST Display Gap + Rolling GAP rename   # 25-Nov-2026: OPT PR folder + link were made by hand in the library (add_opt_pr_folder.sql not needed)


def _deploy_folders(cur):
    import logging
    import pathlib
    import re
    base = pathlib.Path(__file__).resolve().parent.parent / "deploy"
    for name in DEPLOY_FOLDER_SQL:
        cur.execute("savepoint deploy_folder")
        try:
            m = re.search(r"(?is)\bdo \$\$.*?\bend \$\$;", (base / name).read_text(encoding="utf-8"))
            if m:
                cur.execute(m.group(0))
            cur.execute("release savepoint deploy_folder")
        except Exception:  # noqa: BLE001 - never block the start-up
            cur.execute("rollback to savepoint deploy_folder")
            logging.getLogger("pulse").exception("deploy folder script %s", name)


def _ensure_skeleton(cur):
    cur.execute("select id from iam.org_node where node_type = 'company'")
    row = cur.fetchone()
    if row:
        return row["id"]
    cid = uuid.uuid4()
    cur.execute("insert into iam.org_node (id, node_type, code, name, path, source) values (%s,'company','V2','V2 Retail',%s,'sync')",
                (cid, "/%s/" % cid))
    rid = uuid.uuid4()
    cur.execute("insert into iam.org_node (id, node_type, code, name, parent_id, path, source)"
                " values (%s,'dept_root','DEPT','Departments',%s,%s,'sync')", (rid, cid, "/%s/%s/" % (cid, rid)))
    for code, name in DEPARTMENTS:
        did = uuid.uuid4()
        cur.execute("insert into iam.org_node (id, node_type, code, name, parent_id, path, source)"
                    " values (%s,'dept',%s,%s,%s,%s,'sync')", (did, code, name, rid, "/%s/%s/%s/" % (cid, rid, did)))
    return cid


def _root_folder(cur, tree, name, desc):
    cur.execute("select id from nav.folder where section = 'reports' and tree = %s and parent_id is null"
                " and lower(name) = lower(%s) and not is_archived", (tree, name))
    row = cur.fetchone()
    if row:
        return row["id"]
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,%s,%s,10)",
                (fid, tree, name, desc, "/%s/" % fid))
    return fid
