"""V2Pulse web service. Run: python -m uvicorn pulse.app:app --host 0.0.0.0 --port 8881"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, db, seed
from .audit import access_log
from .auth.routes import router as auth_router
from .modules import admin, analytics, assist, bi, control_tower, dumps, home, masters, mis, portals, reports, simulation, workspace
from .modules import cxo
from .modules import rhd
from .modules import rxl
from .modules import ceo_cockpit
from .modules import cmd_deck
from .modules import bm_cockpit
from .modules import hr_cockpit
from .modules import audit_cockpit
from .modules import gap
from .modules import rbuilder
from .modules import sopchk
from .modules import krvw   # SCM > RDC-OPS > 10 COMMANDMENTS > YES/NO: NEW-KARMA REVIEW-RPT as it is, 2026-12-14
from .modules import krvwrs   # Retail Support > Y/N: Karma Review Employee Report department / sub-dept wise, 2026-12-24
from .modules import bdsd   # BD > MASTER > SD REPORT, territory / zone / region / store wise, 2026-12-22
from .modules import bdstore   # BD: the store-wise BD sheets, territory / zone / region / store wise, 2026-12-22
from .modules import bmtt   # B&M > TASK TRACKER: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR), 2026-12-16
from .modules import dwrxlx
from .modules import rocards   # Retail Ops Dashboard card reports (/ro-card/<card>), 2026-12-17
from .modules import itinfra   # IT > HO IT INFRA REPORT (/it-infra), 2026-12-18
from .modules import instfix   # INSTALLED FIXTURE VS BGT FIX GAP REPORT (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT), 2026-12-15
from .modules import gndgx
from .modules import dti   # Retail Ops > HO > REPORT FORMAT > DISCOUNT TABLE (retail app Karma DISCOUNT TABLE IMPLEMENTATION), 2026-12-24
from .modules import bci   # Retail Ops > HO > REPORT FORMAT > BARCODE ISSUE (retail app Barcode Issue module), 2026-12-22
from .modules import miss   # Retail Ops > HO / STORE > ISSUE TRACKER: MERCHANDISE ISSUES (Karma B&M SUPPORT issues), 2026-12-23
from .modules import rxlr   # Retail Ops > HO > REPORT FORMAT > RXL: four RXL exception reports, 2026-12-22
from .modules import fxgp
from .modules import igg
from .modules import gdg
from .modules import ebidta
from .modules import bgvx
from .modules import itrk
from .modules import kkra   # KRA - PLANNED VS FILLED TASKS, Central > KARMA > KRA, 31-Dec-2026
from .modules import pkit   # PAN INDIA KARMA ISSUE TRACKER, Retail Support > ISSUE TRACKER, 24-Dec-2026
from .modules import bfit   # BENCH SM & ASM FITMENT GAP REPORT, Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT, 23-Dec-2026
from .modules import hralign   # 4 RETAIL HR ALIGNMENT GAP REPORTS, Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT, 31-Dec-2026
from .modules import docgx
from .modules import retailops_nav
from .modules import cmdtcode   # Retail Ops > HO > T-CODE: T-CODE FUNCTION WISE per territory, 2026-12-28
from .modules import lnd   # L & D department (dept:LND) > LMS ASSESSMENT: LMS Assessment Answers, 2026-12-29
from .modules import rs_master_oneliner   # Retail Support > MASTER: the one-liner of every master, 2026-12-31
from .modules import hrmaster   # Retail Support > MASTER > HR MASTER: HR mother dashboard, subject wise, 2026-12-29
from .modules import rs_mctcode   # Retail Support > MAKER/CHECKER and T_CODE: MAKER CHECKER, T-CODE MASTER, 2026-12-30
from .modules import hrnav   # Retail Support > NAVIGATION: HR 10 COMMANDANT NAVIGATION REPORT, 2026-12-29
from .modules import bmnav   # B&M > NAVIGATION: B&M COMMANDANT NAVIGATION REPORT, 2026-12-30
from .modules import lpnav   # Loss & Prevention > NAVIGATION: its COMMANDANT NAVIGATION REPORT, 2026-12-31
from .modules import finnav   # Finance > NAVIGATION: FINANCE COMMANDANT NAVIGATION REPORT (F&A-NAVIGATION sheet), 2026-12-31
from .modules import deptnav   # BD / NSO / Project / Admin > NAVIGATION: their COMMANDANT NAVIGATION REPORTS, 2026-12-31
from .modules import fastk   # Planning > FA: MR-ST-MJ-FA-STK-REPORT (one liner + detailed), 2026-12-29
from .modules import costk   # Planning > CO: MR-ST-MJ-CO-STK-REPORT (one liner + detailed), 2026-12-30
from .modules import ro_fbcj   # Retail Operations > FUNCTION > FINANCE: FBCJ ENTRY GAP REPORT with root cause, 2026-12-30
from .modules import cmdnav   # Retail Ops > HO > COMMANDANT NAVIGATION REPORT (T1 / T2), 2026-12-28
from .modules import rodash   # Retail Ops Dashboard data (MRST one liner), 2026-12-04
from .modules import hierfilter   # Territory / Zone / Cluster / Store filter of the Retail Ops pages, 17-Dec-2026
from .modules import pdremark
from .modules import remarks
from .modules import ppt_cost
from .modules import weave_photo
from .modules import pdbody_edit
from .modules import hw_photo
from .modules import pdbody_photo
from .modules import pd_style_photo
from .modules import vendor_ppt
from .modules import focus_one_liner   # MDM > SEMI FINAL ARTICLE: REF ART / BM / SF / FINAL 1_LINERs, 2026-12-22
from .web import middleware, problem

STATIC = os.path.join(os.path.dirname(__file__), "static")
# Look-and-feel overrides (e.g. Microsoft-yellow folders). Outside static/ so a web-app rebuild keeps them.
THEME_CSS = os.path.join(os.path.dirname(__file__), "theme", "overrides.css")
THEME_LINK = '<link rel="stylesheet" href="/theme/overrides.css">'
THEME_JS = os.path.join(os.path.dirname(__file__), "theme", "overrides.js")
THEME_SCRIPT = '<script src="/theme/overrides.js" defer></script>'
ANALYTICS = os.path.join(os.path.dirname(__file__), "analytics")
# "Ask me a question" (Claude) panel, on the web app and on the server pages; answers from modules/assist.py.
ASSIST_JS = os.path.join(os.path.dirname(__file__), "theme", "assist.js")
ASSIST_CSS = os.path.join(os.path.dirname(__file__), "theme", "assist.css")
ASSIST_TAGS = '<link rel="stylesheet" href="/theme/assist.css"><script src="/theme/assist.js" defer></script>'


def with_assist(path: str) -> HTMLResponse:
    """A server page (Analytics, MIS, Simulation) with the Ask-me-a-question panel added."""
    with open(path, encoding="utf-8") as fh:
        html = fh.read()
    if ASSIST_TAGS not in html and os.path.isfile(ASSIST_JS):
        html = html.replace("</head>", ASSIST_TAGS + "\n</head>", 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


def _ensure_session_channel():
    """23-Nov-2026: sign-in needs iam.session.channel (db/migrations/0025_session_channel.sql). update.bat applies it before
    the start; a restart without update.bat (watchdog, manual) would otherwise break every sign-in, so pending migrations
    are applied here when that column is missing - the same step update.bat runs."""
    import logging
    try:
        with db.tx() as cur:
            cur.execute("select 1 from information_schema.columns where table_schema = 'iam' and table_name = 'session'"
                        " and column_name = 'channel'")
            if cur.fetchone():
                return
        from .migrate import migrate
        migrate(quiet=True)
    except Exception:  # noqa: BLE001 - the other API process may be applying it at the same moment
        logging.getLogger("pulse").exception("applying migration 0025 (iam.session.channel)")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_session_channel()
    with db.tx() as cur:
        seed.run(cur)
    access_log.start()
    yield
    access_log.stop()
    db.close_pool()


# 02-Dec-2026 security: the API docs / OpenAPI listing (every endpoint) are served only in dev, not in prod
from .config import settings as _settings
_DEV = _settings().is_dev
app = FastAPI(title="V2Pulse", version=__version__, lifespan=lifespan, docs_url="/api/docs" if _DEV else None, redoc_url=None,
              openapi_url="/api/openapi.json" if _DEV else None)
app.middleware("http")(middleware)
# 08-Dec-2026 speed: compress pages, scripts and report data (nothing was compressed - ~1.5 MB of scripts per page
# load went raw). Added after the V2Pulse middleware so it wraps it and compresses the final response.
from starlette.middleware.gzip import GZipMiddleware
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)

for r in (auth_router, home.router, portals.router, reports.router, masters.router, bi.router, workspace.router, control_tower.router, admin.router,
          analytics.router, dumps.router, simulation.router, assist.router):
    app.include_router(r)
mis.include(app)   # MIS engine routes (copied from DFS) behind V2Pulse sign-in + mis.* permissions
from .modules import report_presets   # noqa: E402 - 18-Dec-2026: MIS presets published into Static reports folders
app.include_router(report_presets.mis_router)
app.include_router(report_presets.router)
from .modules import mis_sf_table   # noqa: E402 - 18-Dec-2026: Snowflake tables / views added as presets (each a MIS explorer)
app.include_router(mis_sf_table.router)
from .modules import mis_fast_copy_admin   # noqa: E402 - 26-Dec-2026: MIS workspace > Fast Copy (which added tables have a DuckDB copy)
app.include_router(mis_fast_copy_admin.router)
mis_sf_table.mount(app)   # the added tables' explorers: /api/v1/mis/sf-x/<schema.name>/...
app.include_router(rxl.router)   # RXL report page API (/api/v1/rxl): sale vs budget, LYSP same day / festival / custom
app.include_router(rhd.router)   # Retail Head Dashboard API (/api/v1/retail-head): Retail Mother Dashboard
app.include_router(cxo.router)   # CXO dashboards API (/api/v1/cxo): CEO Command Centre snapshot
app.include_router(audit_cockpit.router)   # Audit Cockpit API (/api/v1/audit-cockpit): CEO-style audit exception deck
app.include_router(cmd_deck.router)   # CMD Deck API (/api/v1/cmd): CMD Office department deck
app.include_router(ceo_cockpit.router)   # CEO Cockpit API (/api/v1/ceo): CEO Office department exception deck
app.include_router(bm_cockpit.router)   # B&M Head Cockpit API (/api/v1/bm): RAG KPIs, drill-through, actions
app.include_router(hr_cockpit.router)   # HR Head Cockpit API (/api/v1/hrck): RAG KPIs, drill-through, actions
app.include_router(rodash.router)   # Retail Ops Dashboard (/api/v1/retail-ops-dashboard/mrst)
app.include_router(hierfilter.router)   # /api/v1/hier-filter: the stores of the Territory / Zone / Cluster / Store filter
app.include_router(retailops_nav.router)   # Retail Ops navigation grid (/api/v1/retail-ops-nav)
app.include_router(cmdtcode.router)   # /api/v1/commandant-tcode
app.include_router(rs_master_oneliner.router)   # /api/v1/rs-master-oneliner/<master code>
app.include_router(hrmaster.router)   # /api/v1/hr-master
app.include_router(rs_mctcode.router)   # /api/v1/rs-maker-checker, /api/v1/rs-tcode-master
app.include_router(hrnav.router)   # /api/v1/hr-navigation
app.include_router(bmnav.router)   # /api/v1/bm-navigation
app.include_router(lpnav.router)   # /api/v1/lp-navigation
app.include_router(finnav.router)   # /api/v1/fin-navigation
app.include_router(deptnav.router)   # /api/v1/dept-navigation/<bd|nso|project|admin>
app.include_router(cmdnav.router)   # /api/v1/commandant-nav: COMMANDANT NAVIGATION REPORT T1 / T2
app.include_router(sopchk.yn_router)   # Yes-No store wise workbooks (/api/v1/yes-no)
app.include_router(sopchk.itpt_router)   # IT PROJECT TRACKER (/api/v1/it-project-tracker)
app.include_router(sopchk.audx_router)   # AUDIT REPORTS (/api/v1/audit-reports)
app.include_router(sopchk.opsd_router)   # OPS DASHBOARD (/api/v1/ops-dashboard)
app.include_router(sopchk.msax_router)   # DO VS SCANNING DONE DH24 (/api/v1/do-vs-scanning)
app.include_router(sopchk.kprj_router)   # Karma Projects (/api/v1/karma-projects)
app.include_router(lnd.router)   # L & D > LMS Assessment Answers (/api/v1/lms-assessment-answers)
app.include_router(sopchk.tcode_router)   # Function wise T-code master (/api/v1/tcode-master)
app.include_router(sopchk.mkck_router)   # Maker-Checker matrix (/api/v1/maker-checker)
for _r in sopchk.karma_routers:   # Central > KARMA: Emp Report / Detailed / All Tasks / All Issues
    app.include_router(_r)
app.include_router(sopchk.lart_router)   # L-ART TAGGING REPORT (/api/v1/lart-tagging)
app.include_router(rocards.router)   # Retail Ops Dashboard card reports (/api/v1/ro-card/<card>)
app.include_router(itinfra.router)   # IT > HO IT INFRA REPORT (/api/v1/it-infra)
app.include_router(instfix.router)   # INSTALLED FIXTURE VS BGT FIX GAP REPORT (/api/v1/inst-fix-gap)
app.include_router(gndgx.router)   # GND GAP REPORT in the L-ART layout, Retail Support > GAP REPORT (/api/v1/gnd-gap-report)
app.include_router(dti.router)   # /api/v1/discount-table: DISCOUNT TABLE IMPLEMENTATION
app.include_router(bci.router)   # /api/v1/barcode-issue: BARCODE ISSUE (NBC / WBC / BILLING)
app.include_router(miss.router)   # /api/v1/merch-issues: MERCHANDISE ISSUES (B&M SUPPORT)
for _r in rxlr.routers:   # RXL GAP REPORT / GM LESS THAN 15% / PSF BELOW 500 / GROWTH - DE-GROWTH (Retail Ops > HO > REPORT FORMAT > RXL)
    app.include_router(_r)
app.include_router(fxgp.router)   # PAN-INDIA INST VS BGT FIX, Retail Planning > PLANNING > LAYOUT (/api/v1/pan-india-inst-vs-bgt-fix)
for _r in igg.routers:   # INSTALLED VS CURRENT / ALLOCATION GND GAP, store x maj-cat (/api/v1/inst-vs-curr-gnd-gap, /api/v1/inst-vs-alc-gnd-gap)
    app.include_router(_r)
app.include_router(ebidta.router)   # EBIDTA (Retail Ops > HO > EBIDTA): SAP ACDOCA P&L + finance budget (/api/v1/ebidta)
app.include_router(gdg.router)   # GROWTH & DE-GROWTH (Retail Ops > HO > DE GROWTH STORES), live from RXL (/api/v1/growth-degrowth)
from .modules import vtat
app.include_router(vtat.router)   # VEHICLE TAT - ONE LINER dashboard (/api/v1/vehicle-tat)
from .modules import lorryol
app.include_router(lorryol.router)   # LORRY RUNNING KM - ONE LINER dashboard (/api/v1/lorry-running-km)
app.include_router(bgvx.router)   # BGV TRACKER REPORT, Retail Support > DEPT STRUCTURE > 03-RETAIL HR (/api/v1/bgv-tracker-report)
app.include_router(kkra.router)   # KRA - PLANNED VS FILLED TASKS, Central > KARMA > KRA (/api/v1/karma-kra)
app.include_router(pkit.router)   # PAN INDIA KARMA ISSUE TRACKER, Retail Support > ISSUE TRACKER (/api/v1/pan-india-karma-issue-tracker)
app.include_router(itrk.router)   # RETAIL INTERVIEW TRACKER, Retail Support > DEPT STRUCTURE > 03-RETAIL HR > INTERVIEW (/api/v1/retail-interview-tracker)
app.include_router(fastk.router)   # MR-ST-MJ-FA-STK-REPORT, Planning > FA (/api/v1/fa-stk-report)
app.include_router(costk.router)   # MR-ST-MJ-CO-STK-REPORT, Planning > CO (/api/v1/co-stk-report)
app.include_router(ro_fbcj.router)   # FBCJ ENTRY GAP REPORT, Retail Operations > FUNCTION > FINANCE (/api/v1/fbcj-entry-gap)
app.include_router(bfit.router)   # BENCH SM & ASM FITMENT GAP REPORT, 03-RETAIL HR > GAP REPORT (/api/v1/bench-sm-asm-fitment)
app.include_router(docgx.router)  # DOCUMENT COLLECTION TRACKER, same folder (/api/v1/document-collection-tracker)
app.include_router(sopchk.prodx_router)   # PRODUCTIVITY REPORT (/api/v1/productivity-report)
for _r in sopchk.ro_karma_routers:   # Retail Operations > PROJECT / TASK / ISSUE TRACKER (Karma, Retail Operations only)
    app.include_router(_r)
app.include_router(sopchk.cctvx_router)   # CCTV MONITORING REPORT (/api/v1/cctv-monitoring)
app.include_router(sopchk.stfx_router)   # ST FLR FIX DETAILS (/api/v1/st-flr-fix-details)
app.include_router(sopchk.lgg_router)    # LAYOUT ACT GND VS INSTALLED GND, STORE GAP + ST-FLR GAP tabs (/api/v1/layout-gnd-gap)
app.include_router(dwrxlx.router)   # Planning: DAY-WISE RXL TD-MTD SALES SUMMARY, the uploaded workbook as is (/api/v1/day-wise-rxl-td-mtd-sales-summary)
app.include_router(sopchk.vvx_router)   # VV ARTICLE WORKING REPORT (/api/v1/vv-article-report)
app.include_router(sopchk.vvm_router)   # VV MAJ CAT WORKING REPORT (/api/v1/vv-majcat-report)
app.include_router(krvw.router)   # SCM: NEW-KARMA REVIEW-RPT as it is (/api/v1/karma-review-report)
app.include_router(krvwrs.router)   # Retail Support > Y/N: KARMA REVIEW Y/N department / sub-dept wise (/api/v1/karma-review-yn)
app.include_router(bdsd.router)   # BD > MASTER > SD REPORT, territory / zone / region / store wise (/api/v1/bd-sd-report, /api/v1/bd-sd-area-gap)
app.include_router(bdstore.router)   # BD: the store-wise BD sheets (/api/v1/bd-report/<slug>)
app.include_router(bmtt.router)   # B&M: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) (/api/v1/task-tracker-ram-sir)
app.include_router(sopchk.eyn_router)   # EMP WISE YN (/api/v1/emp-wise-yn)
app.include_router(sopchk.hrd_router)   # HR DASHBOARD ONE LINER (/api/v1/hr-dashboard)
try:   # Retail Support > HIERARCHY TRACKER - MANPOWER PLAN in the Retail Ops design (/api/v1/hr-manpower-plan), HR / EXEC / PLATFORM only
    from fastapi import Depends
    from .modules import rs_manpower
    app.include_router(rs_manpower.router, dependencies=[Depends(rs_manpower.hr_only)])
    app.include_router(hralign.router, dependencies=[Depends(rs_manpower.hr_only)])   # RETAIL HR ALIGNMENT GAP REPORTS (/api/v1/hr-align/<slug>)
    from .modules import rs_recruit   # RETAIL RECRUITMENT TRACKER, same design (/api/v1/retail-recruitment-tracker)
    app.include_router(rs_recruit.router, dependencies=[Depends(rs_recruit.hr_only)])
    app.include_router(rs_recruit.dash_router, dependencies=[Depends(rs_recruit.hr_only)])   # HR RECRUITMENT DASHBOARD, its own report (16-Dec-2026)
    from .modules import rs_offergap   # OFFER LETTER ISSUE - GAP REPORT, same design (/api/v1/offer-letter-gap-report)
    app.include_router(rs_offergap.router, dependencies=[Depends(rs_offergap.hr_only)])
    from .modules import rs_offer_reports   # OFFER LETTER TAT / ACCEPTANCE / OFFER OR NOT JOIN / SALARY gap reports, same design
    for _p in rs_offer_reports.PACKS:
        app.include_router(_p.router, dependencies=[Depends(rs_offer_reports.hr_only)])
except Exception as _rsmp_err:  # noqa: BLE001  - must not stop the portal starting
    print("Retail Support Retail-Ops-design pages not loaded: %s" % _rsmp_err, flush=True)
try:   # the other Retail Support reports, from their MIS explorers, same design (/rs/<slug>, /api/v1/rs/<slug>; rs_xpack.py)
    from .modules import rs_xpack
    rs_xpack.include(app)
except Exception as _rsx_err:  # noqa: BLE001  - must not stop the portal starting
    print("Retail Support explorer pages not loaded: %s" % _rsx_err, flush=True)
try:   # SCM > LOG-OPS > MASTER > VEHICLE PAPER DETAILS: the vehicle paper files, opening from Cloudflare R2 (/api/v1/scm-vehicle-papers, 23-Dec-2026)
    from .modules import scm_vehpaper
    app.include_router(scm_vehpaper.router)
except Exception as _svp_err:  # noqa: BLE001  - must not stop the portal starting
    print("SCM vehicle papers not loaded: %s" % _svp_err, flush=True)
try:   # SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER: ALL VEHICLE MASTER REPORT in the Excel's format (/api/v1/scm-vehicle-master, 16-Dec-2026)
    from .modules import scm_vehicle_master
    app.include_router(scm_vehicle_master.router)
except Exception as _svm_err:  # noqa: BLE001  - must not stop the portal starting
    print("SCM vehicle master report not loaded: %s" % _svm_err, flush=True)
try:   # SCM > LOG-OPS > MASTER: the other master folders' Excel reports, same format (/api/v1/scm-master/<code>, 16-Dec-2026)
    from .modules import scm_masters
    for _smr in scm_masters.routers:
        app.include_router(_smr)
except Exception as _smm_err:  # noqa: BLE001  - must not stop the portal starting
    scm_masters = None
    print("SCM master reports not loaded: %s" % _smm_err, flush=True)
app.include_router(sopchk.gnd_router)   # PAN INDIA SSN WISE GND tracker (/api/v1/gnd-tracker)
app.include_router(sopchk.router)   # SOP Checklist xlsb sheets (/api/v1/sop-checklist)
app.include_router(gap.router)   # Gap Reports API (/api/v1/gap): one tab per gap data set
app.include_router(rbuilder.router)   # Report builder saved views (/api/v1/rbuilder)
app.include_router(pdremark.router)   # PD report editable remarks (/api/v1/pd-remarks): CRTN WIP DD03 REMARK
app.include_router(remarks.router)    # Remarks panel on every report page (/api/v1/remarks), copied to Snowflake PULSE.REPORT_REMARKS
app.include_router(weave_photo.router)   # WEAVE WISE REPORT photos (Article Creation weave_wise_image) + approvals (/api/v1/weave-photos)
app.include_router(ppt_cost.router)   # PPT TO PO REPORT tab DETAILS: shared user-edited sheet (/api/v1/ppt-cost)
app.include_router(pdbody_edit.router)   # PD body edits (/api/v1/pd-body-edits): BODY FABRIC CONSUMPTION - PD (03-12-2026)
app.include_router(hw_photo.router)   # B&M > HO WAREHOUSE photos from articlecreated.v2retail.net (/api/v1/ho-warehouse/photo, 18-12-2026)
app.include_router(pdbody_photo.router)   # PD body photo upload (/api/v1/pd-body-photo): PIC column (07-12-2026)
app.include_router(pd_style_photo.router)   # PRODUCTION STYLES - APPROVED photos (/api/v1/pd-style-photo), 15-12-2026
app.include_router(vendor_ppt.router)   # Vendor PPT photos (/api/v1/vendor-ppt/photo), 16-12-2026
app.include_router(focus_one_liner.router)   # /api/v1/focus-one-liner/{ref|bm|sf|final}, 22-12-2026


@app.exception_handler(HTTPException)
async def http_problem(request: Request, exc: HTTPException):
    titles = {400: "Bad request", 401: "Not signed in", 403: "Not allowed", 404: "Not found", 409: "Conflict",
              422: "Check the input", 429: "Too many requests", 502: "Upstream failed", 503: "Not ready"}
    return problem(exc.status_code, titles.get(exc.status_code, "Error"), str(exc.detail), request)


@app.exception_handler(RequestValidationError)
async def validation_problem(request: Request, exc: RequestValidationError):
    errs = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return problem(422, "Check the input", "; ".join("%s: %s" % (e["field"], e["message"]) for e in errs[:5]), request,
                   errors=errs)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    import traceback
    traceback.print_exc()
    return problem(500, "Something went wrong", "The error was logged. Quote the trace id to the V2Pulse team.", request)


@app.get("/healthz")
def healthz():
    try:
        with db.tx() as cur:
            cur.execute("select 1")
        ok = True
    except Exception:  # noqa: BLE001
        ok = False
    return JSONResponse({"ok": ok, "db": ok, "version": __version__, "access_log_written": access_log.written},
                        status_code=200 if ok else 503)


if os.path.isdir(os.path.join(STATIC, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(STATIC, "assets")), name="assets")


@app.get("/theme/overrides.css", include_in_schema=False)
def theme_css():
    if not os.path.isfile(THEME_CSS):
        return HTMLResponse("", media_type="text/css")
    return FileResponse(THEME_CSS, media_type="text/css", headers={"Cache-Control": "no-cache"})


@app.get("/theme/overrides.js", include_in_schema=False)
def theme_js():
    return FileResponse(THEME_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/theme/channel.js", include_in_schema=False)
def channel_js():
    # 23-Nov-2026: app-window vs browser marker, loaded first by every page (web._with_channel_script)
    return FileResponse(os.path.join(os.path.dirname(__file__), "theme", "channel.js"), media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.get("/theme/assist.js", include_in_schema=False)
def assist_js():
    return FileResponse(ASSIST_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/theme/hier-filter.js", include_in_schema=False)
def hier_filter_js():
    # 17-Dec-2026: the Territory / Zone / Cluster / Store filter shared by the Retail Ops Dashboard and the Retail Operations reports
    return FileResponse(os.path.join(os.path.dirname(__file__), "theme", "hier-filter.js"), media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.get("/theme/assist.css", include_in_schema=False)
def assist_css():
    return FileResponse(ASSIST_CSS, media_type="text/css", headers={"Cache-Control": "no-cache"})


@app.get("/analytics", include_in_schema=False)
def analytics_home():
    """Analytics landing page (the sidebar tab): dashboard menu and headline figures; data from /api/v1/analytics."""
    return with_assist(os.path.join(ANALYTICS, "index.html"))


@app.get("/analytics/app.js", include_in_schema=False)
def analytics_js():
    return FileResponse(os.path.join(ANALYTICS, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


SIMULATION = os.path.join(os.path.dirname(__file__), "simulation")


@app.get("/simulation", include_in_schema=False)
def simulation_home():
    """Simulation page (sidebar tab under Libraries): what-if tools; data from /api/v1/simulation."""
    return with_assist(os.path.join(SIMULATION, "index.html"))


@app.get("/simulation/app.js", include_in_schema=False)
def simulation_js():
    return FileResponse(os.path.join(SIMULATION, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# CXO Dashboards: CEO command centre (linked from the Reports tree "CXO Dashboards"). Plain HTML served outside the web app.
CXO = os.path.join(os.path.dirname(__file__), "cxo")


@app.get("/cxo/ceo", include_in_schema=False)
def cxo_ceo():
    """CEO dashboard (CMD CEO daily layout): sales, margin, inventory, purchase, F&A, planning calendar."""
    return with_assist(os.path.join(CXO, "ceo.html"))


@app.get("/cxo/ceo.js", include_in_schema=False)
def cxo_ceo_js():
    return FileResponse(os.path.join(CXO, "ceo.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Head Dashboard (Retail section > MOTHER DASHBOARD): tabs per subject, Sales first. Plain HTML like the CXO page.
RHD = os.path.join(os.path.dirname(__file__), "rhd")


# RXL report page (Central > RXL): store sale vs budget with the LYSP basis picked by the user. Plain HTML like the CXO page.
RXL = os.path.join(os.path.dirname(__file__), "rxl")


@app.get("/rxl", include_in_schema=False)
def rxl_page():
    """RXL report: overview, rows by level, store-wise, store growth, trend; LYSP same day / festival dates / custom dates."""
    return with_assist(os.path.join(RXL, "index.html"))


@app.get("/rxl.js", include_in_schema=False)
def rxl_js():
    return FileResponse(os.path.join(RXL, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/retail-head", include_in_schema=False)
def retail_head_page():
    """Retail Head Dashboard: sales growth, value, same-store, GM growth and season growth by store / cluster / region / zone / state."""
    return with_assist(os.path.join(RHD, "index.html"))


@app.get("/retail-head.js", include_in_schema=False)
def retail_head_js():
    return FileResponse(os.path.join(RHD, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# CEO Office department: the CEO Cockpit (linked from the Reports tree 'CEO Office'). Plain HTML like the CXO page.
CEO = os.path.join(os.path.dirname(__file__), "ceo")


# Audit Cockpit: the audit exception deck in the CEO Cockpit style (Audit > AUDIT-COCKPIT). Plain HTML like the CEO page.
AUDCK = os.path.join(os.path.dirname(__file__), "audck")


@app.get("/audit/cockpit", include_in_schema=False)
def audit_cockpit_page():
    return with_assist(os.path.join(AUDCK, "index.html"))


@app.get("/audit/cockpit.js", include_in_schema=False)
def audit_cockpit_js():
    return FileResponse(os.path.join(AUDCK, "cockpit.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/ceo/cockpit", include_in_schema=False)
def ceo_cockpit_page():
    """CEO Cockpit: sale, margin, inventory, OTB, allocation, PO, GRC, floor pending, funds and expenditure exceptions."""
    return with_assist(os.path.join(CEO, "cockpit.html"))


@app.get("/ceo/cockpit.js", include_in_schema=False)
def ceo_cockpit_js():
    return FileResponse(os.path.join(CEO, "cockpit.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# CMD Office department: the CMD Deck (linked from the Reports tree 'CMD Office'). Plain HTML like the CEO page.
CMDD = os.path.join(os.path.dirname(__file__), "cmd")


@app.get("/cmd/deck", include_in_schema=False)
def cmd_deck_page():
    """CMD Deck: the 17 particulars of the CMD's sheet with a folder sidebar and drill-downs."""
    return with_assist(os.path.join(CMDD, "deck.html"))


@app.get("/cmd/deck.js", include_in_schema=False)
def cmd_deck_js():
    return FileResponse(os.path.join(CMDD, "deck.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# B&M Head Cockpit (no longer in the B&M Reports tree since 14-Dec-2026; open by URL). Plain HTML like the CEO page.
BMCK = os.path.join(os.path.dirname(__file__), "bm")


@app.get("/bm/cockpit", include_in_schema=False)
def bm_cockpit_page():
    """B&M Head Cockpit: sale, inventory, buying and supply RAG KPIs with drill-through and actions."""
    return with_assist(os.path.join(BMCK, "cockpit.html"))


@app.get("/bm/cockpit.js", include_in_schema=False)
def bm_cockpit_js():
    return FileResponse(os.path.join(BMCK, "cockpit.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# HR Head Cockpit (linked from the HR Reports tree, folder 'HR Cockpit'). Same page design as the B&M Head Cockpit.
HRCK = os.path.join(os.path.dirname(__file__), "hrck")


@app.get("/hr/cockpit", include_in_schema=False)
def hr_cockpit_page():
    """HR Head Cockpit: manpower, attendance, exits and cost RAG KPIs with drill-through and actions."""
    return with_assist(os.path.join(HRCK, "cockpit.html"))


@app.get("/hr/cockpit.js", include_in_schema=False)
def hr_cockpit_js():
    return FileResponse(os.path.join(HRCK, "cockpit.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Gap Reports (Library section): one page, a tab per gap data set; data from /api/v1/gap. Plain HTML like Simulation.
GAP = os.path.join(os.path.dirname(__file__), "gap")


@app.get("/gap", include_in_schema=False)
def gap_home():
    """Gap Reports page: MDM, gondola, fixture, ARS, sale and allocation-check gaps by division / sub-division / category."""
    return with_assist(os.path.join(GAP, "index.html"))


@app.get("/fraud", include_in_schema=False)
def fraud_home():
    """Fraud Detection library (24-Dec-2026): the Gap Reports page in fraud mode (app.js reads the path); the API serves
    the frd-* tabs only to gap.FRAUD_USERS."""
    return with_assist(os.path.join(GAP, "index.html"))


@app.get("/gap/app.js", include_in_schema=False)
def gap_js():
    return FileResponse(os.path.join(GAP, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})

# Report builder (Dynamic reports > Report grid / Analysis grid): department -> four hierarchies -> report type -> KPI
# columns. Numbers from /api/v1/bi/query, saved views from /api/v1/rbuilder. Plain HTML like Gap Reports.
RBUILDER = os.path.join(os.path.dirname(__file__), "rbuilder")


@app.get("/report-builder", include_in_schema=False)
def rbuilder_home():
    return with_assist(os.path.join(RBUILDER, "index.html"))


@app.get("/report-builder/app.js", include_in_schema=False)
def rbuilder_js():
    return FileResponse(os.path.join(RBUILDER, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Ops Dashboard (2026-12-04): a card per Retail Ops report, read live from each report's own API (user scope applies there);
# shown inside the Report library when the Retail Operations tab opens (static/assets/pulse-rodash.js, ?embed=1).
RODASH = os.path.join(os.path.dirname(__file__), "rodash")


@app.get("/retail-ops-dashboard", include_in_schema=False)
def rodash_page(embed: int = 0):
    if embed:   # inside the library: no second Ask panel
        return FileResponse(os.path.join(RODASH, "index.html"), media_type="text/html", headers={"Cache-Control": "no-cache"})
    return with_assist(os.path.join(RODASH, "index.html"))


@app.get("/retail-ops-dashboard/app.js", include_in_schema=False)
def rodash_js():
    return FileResponse(os.path.join(RODASH, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Support Dashboard (2026-12-15): the Retail Support tab's reports in the Retail Ops Dashboard design, a card per report grouped by
# subject (modules/rs_subjects.py: the 15 Audit folders); data from /api/v1/reports/tree, no API of its own.
RSDASH = os.path.join(os.path.dirname(__file__), "rsdash")


@app.get("/retail-support-dashboard", include_in_schema=False)
def rsdash_page():
    return with_assist(os.path.join(RSDASH, "index.html"))


@app.get("/retail-support-dashboard/app.js", include_in_schema=False)
def rsdash_js():
    return FileResponse(os.path.join(RSDASH, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Ops > HO > COMMANDANT NAVIGATION REPORT (cmdnav.py): the T1 / T2 navigation sheets, ?sheet=T1|T2.
@app.get("/commandant-nav", include_in_schema=False)
def cmdnav_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "cmdnav", "index.html"))


@app.get("/commandant-nav/app.js", include_in_schema=False)
def cmdnav_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "cmdnav", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# the grid both commandant pages use
@app.get("/commandant-nav/grid.js", include_in_schema=False)
def cmdnav_grid_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "cmdnav", "grid.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/commandant-nav/grid.css", include_in_schema=False)
def cmdnav_grid_css():
    return FileResponse(os.path.join(os.path.dirname(__file__), "cmdnav", "grid.css"), media_type="text/css", headers={"Cache-Control": "no-cache"})


# Retail Ops > HO > T-CODE (cmdtcode.py): the T-CODE sheet of a territory, ?sheet=T2.
@app.get("/commandant-tcode", include_in_schema=False)
def cmdtcode_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "cmdtcode", "index.html"))


@app.get("/commandant-tcode/app.js", include_in_schema=False)
def cmdtcode_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "cmdtcode", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Support > MASTER one-liners (rs_master_oneliner.py): one page for every master of the folder.
@app.get("/rs-master-oneliner/{code}", include_in_schema=False)
def rs_master_oneliner_page(code: str):
    if code not in rs_master_oneliner.CFG:
        raise HTTPException(404, "No such one-liner.")
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmol", "index.html"))


@app.get("/rs-master-oneliner-app.js", include_in_schema=False)
def rs_master_oneliner_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "rsmol", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Support > MASTER > HR MASTER (hrmaster.py): HR mother dashboard, subject wise.
@app.get("/hr-master", include_in_schema=False)
def hrmaster_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "hrmaster", "index.html"))


@app.get("/hr-master/app.js", include_in_schema=False)
def hrmaster_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "hrmaster", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Support > MAKER/CHECKER and > T_CODE (rs_mctcode.py): MAKER CHECKER and T-CODE MASTER of the Retail Support mother dashboard.
RSMCDIR = os.path.join(os.path.dirname(__file__), "rsmctcode")


@app.get("/rs-maker-checker", include_in_schema=False)
def rs_maker_checker_page():
    return with_assist(os.path.join(RSMCDIR, "makerchecker.html"))


@app.get("/rs-maker-checker/app.js", include_in_schema=False)
def rs_maker_checker_js():
    return FileResponse(os.path.join(RSMCDIR, "makerchecker.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/rs-tcode-master", include_in_schema=False)
def rs_tcode_master_page():
    return with_assist(os.path.join(RSMCDIR, "tcode.html"))


@app.get("/rs-tcode-master/app.js", include_in_schema=False)
def rs_tcode_master_js():
    return FileResponse(os.path.join(RSMCDIR, "tcode.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Support > NAVIGATION (hrnav.py): HR 10 COMMANDANT NAVIGATION REPORT.
@app.get("/hr-navigation", include_in_schema=False)
def hrnav_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "hrnav", "index.html"))


# every report / gap report of Retail Support, folder by folder: the HL of the REPORT and GAP REPORT rows (31-Dec-2026)
@app.get("/hr-navigation/reports", include_in_schema=False)
def hrnav_reports_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "hrnav", "reports.html"))


@app.get("/hr-navigation/reports.js", include_in_schema=False)
def hrnav_reports_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "hrnav", "reports.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/hr-navigation/app.js", include_in_schema=False)
def hrnav_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "hrnav", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# B&M > NAVIGATION (bmnav.py): B&M COMMANDANT NAVIGATION REPORT, layout of the Retail one (cmdnav/grid.js).
@app.get("/bm-navigation", include_in_schema=False)
def bmnav_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bmnav", "index.html"))


@app.get("/bm-navigation/app.js", include_in_schema=False)
def bmnav_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "bmnav", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Loss & Prevention > NAVIGATION (lpnav.py): its COMMANDANT NAVIGATION REPORT, layout of the B&M one (cmdnav/grid.js).
@app.get("/lp-navigation", include_in_schema=False)
def lpnav_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "lpnav", "index.html"))


@app.get("/lp-navigation/app.js", include_in_schema=False)
def lpnav_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "lpnav", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Finance > NAVIGATION (finnav.py): FINANCE COMMANDANT NAVIGATION REPORT, the F&A-NAVIGATION sheet in the layout of the L&P one (cmdnav/grid.js).
@app.get("/fin-navigation", include_in_schema=False)
def finnav_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "finnav", "index.html"))


@app.get("/fin-navigation/app.js", include_in_schema=False)
def finnav_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "finnav", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# BD / NSO / Project / Admin > NAVIGATION (deptnav.py): their COMMANDANT NAVIGATION REPORTS, layout of the B&M one (cmdnav/grid.js).
@app.get("/dept-navigation/app.js", include_in_schema=False)
def deptnav_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "deptnav", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/dept-navigation/{key}", include_in_schema=False)
def deptnav_page(key: str):
    html = deptnav.page_html(key)
    if ASSIST_TAGS not in html and os.path.isfile(ASSIST_JS):
        html = html.replace("</head>", ASSIST_TAGS + "\n</head>", 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


# Retail Operations navigation: the ALL DEPT NAVIGATION grid (subject x one-liner / detail x report / gap); data from /api/v1/retail-ops-nav.
RONAV = os.path.join(os.path.dirname(__file__), "retailops_nav")


@app.get("/retail-ops-nav", include_in_schema=False)
def retailops_nav_page():
    return with_assist(os.path.join(RONAV, "index.html"))


@app.get("/retail-ops-nav/app.js", include_in_schema=False)
def retailops_nav_js():
    return FileResponse(os.path.join(RONAV, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# SOP Checklist: the SOP-CHECKLIST-PAN-INDIA xlsb, a tab per sheet with its grouped headers; data from /api/v1/sop-checklist.
SOPCHK = os.path.join(os.path.dirname(__file__), "sopchk")


@app.get("/sop-checklist", include_in_schema=False)
def sopchk_page():
    return with_assist(os.path.join(SOPCHK, "index.html"))


# Yes-No: the STORE WISE YN workbooks, same page as the SOP Checklist (its app.js), data from /api/v1/yes-no.
YESNO = os.path.join(os.path.dirname(__file__), "yesno")


@app.get("/yes-no", include_in_schema=False)
def yesno_page():
    return with_assist(os.path.join(YESNO, "index.html"))


# GND tracker: PAN INDIA SSN WISE GND workbook, same page as the SOP Checklist (its app.js), data from /api/v1/gnd-tracker.
GNDTRK = os.path.join(os.path.dirname(__file__), "gndtrk")


@app.get("/gnd-tracker", include_in_schema=False)
def gndtrk_page():
    return with_assist(os.path.join(GNDTRK, "index.html"))


# IT PROJECT TRACKER: IT_PROJECT_TRACKER-RPT workbook layout, same page as the SOP Checklist (its app.js), data from /api/v1/it-project-tracker.
ITPT = os.path.join(os.path.dirname(__file__), "itpt")


@app.get("/it-project-tracker", include_in_schema=False)
def itpt_page():
    return with_assist(os.path.join(ITPT, "index.html"))


# AUDIT REPORTS: Audit OUT PUT DATA FORMAT workbooks layout, same page as the SOP Checklist (its app.js), data from /api/v1/audit-reports.
AUDX = os.path.join(os.path.dirname(__file__), "audx")


@app.get("/audit-reports", include_in_schema=False)
def audx_page():
    return with_assist(os.path.join(AUDX, "index.html"))


# OPS DASHBOARD: STR-DASHBOARD xlsb layout (6 dashboard sheets), same page as the SOP Checklist (its app.js), data from /api/v1/ops-dashboard.
OPSDASH = os.path.join(os.path.dirname(__file__), "opsdash")


@app.get("/ops-dashboard", include_in_schema=False)
def opsdash_page():
    return with_assist(os.path.join(OPSDASH, "index.html"))


# DO VS SCANNING: 01-MSA DO-VS-SCANNING-DONE xlsb layout (DONE + DATA, DH24), same page as the SOP Checklist (its app.js), data from /api/v1/do-vs-scanning.
MSAXDIR = os.path.join(os.path.dirname(__file__), "msax")


@app.get("/do-vs-scanning", include_in_schema=False)
def msax_page():
    return with_assist(os.path.join(MSAXDIR, "index.html"))


# Karma Projects (Central > KARMA > Project), same page as the SOP Checklist (its app.js), data from /api/v1/karma-projects.
KPRJ = os.path.join(os.path.dirname(__file__), "kprj")


@app.get("/karma-projects", include_in_schema=False)
def kprj_page():
    return with_assist(os.path.join(KPRJ, "index.html"))


# L & D > LMS ASSESSMENT > LMS Assessment Answers (lnd.py), same page as the SOP Checklist (its app.js), data from
# /api/v1/lms-assessment-answers.
@app.get("/lms-assessment-answers", include_in_schema=False)
def lms_assessment_answers_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "lmsa", "index.html"))


# Function wise T-code master (Reports > TCode), same page as the SOP Checklist (its app.js), data from /api/v1/tcode-master.
TCODEDIR = os.path.join(os.path.dirname(__file__), "tcode")


@app.get("/tcode-master", include_in_schema=False)
def tcode_page():
    return with_assist(os.path.join(TCODEDIR, "index.html"))


# Maker-Checker matrix (Reports > Maker-Checker), same page as the SOP Checklist (its app.js), data from /api/v1/maker-checker.
MKCKDIR = os.path.join(os.path.dirname(__file__), "makerchecker")


@app.get("/maker-checker", include_in_schema=False)
def mkck_page():
    return with_assist(os.path.join(MKCKDIR, "index.html"))


# Central > KARMA reports, same page as the SOP Checklist (its app.js), one folder per page.


@app.get("/karma-emp-report", include_in_schema=False)
def karma_emp_report_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "kemp", "index.html"))


@app.get("/karma-detailed", include_in_schema=False)
def karma_detailed_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "kynd", "index.html"))


@app.get("/karma-kra", include_in_schema=False)   # KARMA > KRA: planned vs filled tasks (kkra.py)
def karma_kra_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "kkra", "index.html"))


@app.get("/karma-all-tasks", include_in_schema=False)
def karma_all_tasks_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "ktsk", "index.html"))


@app.get("/karma-all-issues", include_in_schema=False)
def karma_all_issues_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "kiss", "index.html"))


# Central > KARMA > All Issues: the 4 issue trackers, same page as the SOP Checklist (its app.js), one folder per page.


@app.get("/karma-central-issue-tracker", include_in_schema=False)
def karma_central_issue_tracker_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "icen", "index.html"))


@app.get("/karma-admin-issue-tracker", include_in_schema=False)
def karma_admin_issue_tracker_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "iadm", "index.html"))


@app.get("/karma-product-issue-tracker", include_in_schema=False)
def karma_product_issue_tracker_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "iprd", "index.html"))


@app.get("/karma-barcode-issue-tracker", include_in_schema=False)
def karma_barcode_issue_tracker_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "ibar", "index.html"))


# L-ART TAGGING REPORT: same page as the SOP Checklist (its app.js), data from /api/v1/lart-tagging.
LART = os.path.join(os.path.dirname(__file__), "lart")


@app.get("/lart-tagging", include_in_schema=False)
def lart_page():
    return with_assist(os.path.join(LART, "index.html"))


# Retail Ops Dashboard card reports (17-Dec-2026): one page per card, the L-ART report page on /api/v1/ro-card/<card> (modules/rocards.py)
@app.get("/ro-card/{card}", include_in_schema=False)
def rocard_page(card: str):
    with open(os.path.join(os.path.dirname(__file__), "rocards", "index.html"), encoding="utf-8") as fh:
        html = rocards.page_html(card, fh.read())
    if ASSIST_TAGS not in html and os.path.isfile(ASSIST_JS):
        html = html.replace("</head>", ASSIST_TAGS + "\n</head>", 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


# IT > HO IT INFRA REPORT (18-Dec-2026): the Retail Ops report page with a tile strip, on /api/v1/it-infra (modules/itinfra.py)
@app.get("/it-infra", include_in_schema=False)
def itinfra_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "itinfra", "index.html"))


# INSTALLED FIXTURE VS BGT FIX GAP REPORT (15-Dec-2026): the same page on /api/v1/inst-fix-gap (modules/instfix.py)
@app.get("/inst-fix-gap", include_in_schema=False)
def instfix_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "instfix", "index.html"))


# EBIDTA: same page as the SOP Checklist (its app.js) + a period picker, data from /api/v1/ebidta (ebidta.py).
@app.get("/ebidta", include_in_schema=False)
def ebidta_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "ebidta", "index.html"))


@app.get("/ebidta/period.js", include_in_schema=False)
def ebidta_period_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "ebidta", "period.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# GROWTH & DE-GROWTH: same page as the SOP Checklist (its app.js), data from /api/v1/growth-degrowth (gdg.py, live from RXL).
@app.get("/growth-degrowth", include_in_schema=False)
def gdg_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "gdg", "index.html"))


# Retail Ops > HO > REPORT FORMAT > RXL (rxlr.py, live from RXL): one page each, the SOP Checklist page (its app.js) from pulse/rxlr/index.html.
def _rxlr_page(api, title):
    def page():
        r = with_assist(os.path.join(os.path.dirname(__file__), "rxlr", "index.html"))
        t = title.replace("&", "&amp;")
        return HTMLResponse(r.body.decode("utf-8").replace("{{API}}", api).replace("{{TITLE}}", t), headers={"Cache-Control": "no-cache"})
    return page


for _p, (_api, _title) in rxlr.PAGES.items():
    app.add_api_route(_p, _rxlr_page(_api, _title), methods=["GET"], include_in_schema=False)


# Retail Ops > HO > REPORT FORMAT > DISCOUNT TABLE (dti.py): the retail app's Karma DISCOUNT TABLE IMPLEMENTATION group-wise report.
@app.get("/discount-table-report", include_in_schema=False)
def dti_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "dti", "index.html"))


@app.get("/discount-table-report/app.js", include_in_schema=False)
def dti_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "dti", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Ops > HO > REPORT FORMAT > BARCODE ISSUE (bci.py): the retail app's Barcode Issue Reports page, a tab per issue type.
@app.get("/barcode-issue-report", include_in_schema=False)
def bci_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bci", "index.html"))


@app.get("/barcode-issue-report/app.js", include_in_schema=False)
def bci_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "bci", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# Retail Ops > HO > ISSUE TRACKER > MERCHANDISE ISSUES and STORE > ISSUE TRACKER (miss.py): Karma All Issues of B&M SUPPORT, ?view=HO|STORE.
@app.get("/merch-issues-report", include_in_schema=False)
def miss_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "miss", "index.html"))


@app.get("/merch-issues-report/app.js", include_in_schema=False)
def miss_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "miss", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# GND GAP REPORT (L-ART layout): same page as the SOP Checklist (its app.js), data from /api/v1/gnd-gap-report (gndgx.py).
@app.get("/gnd-gap-report", include_in_schema=False)
def gndgx_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "gndgx", "index.html"))


# PAN-INDIA INST VS BGT FIX (Retail Planning > PLANNING > LAYOUT): the SOP Checklist page, data from /api/v1/pan-india-inst-vs-bgt-fix (fxgp.py).
@app.get("/pan-india-inst-vs-bgt-fix", include_in_schema=False)
def fxgp_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "fxgp", "index.html"))


# INSTALLED VS CURRENT GND GAP / INSTALLED VS ALLOCATION GND GAP (igg.py): the SOP Checklist page, one HTML per report.
@app.get("/inst-vs-curr-gnd-gap", include_in_schema=False)
def igc_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "igg", "curr.html"))


@app.get("/inst-vs-alc-gnd-gap", include_in_schema=False)
def iga_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "igg", "alc.html"))


# SCM > LOG-OPS > MASTER > VEHICLE PAPER DETAILS (23-Dec-2026): a folder's files (?f=01..09), data from /api/v1/scm-vehicle-papers.
@app.get("/scm-vehicle-papers", include_in_schema=False)
def scm_vehpaper_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "vehpaper", "index.html"))


@app.get("/scm-vehicle-papers/app.js", include_in_schema=False)
def scm_vehpaper_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "vehpaper", "app.js"), media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


# RETAIL INTERVIEW TRACKER (BGV TRACKER page): a tab per sheet of RETAIL_INTERVIEW_TRACKER.xlsx, data from /api/v1/retail-interview-tracker (itrk.py).
@app.get("/retail-interview-tracker", include_in_schema=False)
def itrk_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "itrk", "index.html"))


# PAN INDIA KARMA ISSUE TRACKER (BGV TRACKER page): a tab per sheet of the PAN INDIA KARMA ISSUE TRACKER xlsb, data from
# /api/v1/pan-india-karma-issue-tracker (pkit.py).
@app.get("/pan-india-karma-issue-tracker", include_in_schema=False)
def pkit_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "pkit", "index.html"))


# BENCH SM & ASM FITMENT GAP REPORT (BGV TRACKER page): STATE SUMMARY + FITMENT tabs, data from /api/v1/bench-sm-asm-fitment (bfit.py).
@app.get("/bench-sm-asm-fitment", include_in_schema=False)
def bfit_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bfit", "index.html"))


# RETAIL HR ALIGNMENT GAP REPORTS (hralign.py): one page file for the four, title and data address filled in here.
@app.get("/hr-align/{slug}", include_in_schema=False)
def hralign_page(slug: str):
    if slug not in hralign.PACKS:
        raise HTTPException(404, "No such report.")
    page = with_assist(os.path.join(os.path.dirname(__file__), "hralign", "index.html"))
    return HTMLResponse(hralign.page_html(page.body.decode("utf-8"), slug), headers={"Cache-Control": "no-cache"})


# VEHICLE TAT - ONE LINER (28-Dec-2026): date-wise trips, cards, charts; its data from /api/v1/vehicle-tat/trips (vtat.py).
@app.get("/vehicle-tat-oneliner", include_in_schema=False)
def vtat_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "vtat", "index.html"))


@app.get("/vehicle-tat-oneliner/app.js", include_in_schema=False)
def vtat_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "vtat", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# LORRY RUNNING KM - ONE LINER (30-Dec-2026): cards, charts, vehicle and date-wise tables; its data from /api/v1/lorry-running-km/days (lorryol.py).
@app.get("/lorry-running-km-oneliner", include_in_schema=False)
def lorryol_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "lorryol", "index.html"))


@app.get("/lorry-running-km-oneliner/app.js", include_in_schema=False)
def lorryol_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "lorryol", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# MR-ST-MJ-FA-STK-REPORT (Planning > FA): the workbook's tabs + its one-liner dashboard, data from /api/v1/fa-stk-report (fastk.py).
@app.get("/fa-stk-report", include_in_schema=False)
def fastk_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "fastk", "index.html"))


# MR-ST-MJ-CO-STK-REPORT (Planning > CO): the same page for consumables, data from /api/v1/co-stk-report (costk.py).
@app.get("/co-stk-report", include_in_schema=False)
def costk_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "costk", "index.html"))


# FBCJ ENTRY GAP REPORT (Retail Operations > FUNCTION > FINANCE): the VV ARTICLE page, data from /api/v1/fbcj-entry-gap (ro_fbcj.py).
@app.get("/fbcj-entry-gap", include_in_schema=False)
def ro_fbcj_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "fbcjx", "index.html"))


# BGV TRACKER REPORT (GND GAP layout): same page as the SOP Checklist (its app.js), data from /api/v1/bgv-tracker-report (bgvx.py).
@app.get("/bgv-tracker-report", include_in_schema=False)
def bgvx_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bgvx", "index.html"))


# DOCUMENT COLLECTION TRACKER (detailed sheets only): same page, data from /api/v1/document-collection-tracker (docgx.py).
@app.get("/document-collection-tracker", include_in_schema=False)
def docgx_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "docgx", "index.html"))


# PRODUCTIVITY REPORT: same page as the SOP Checklist (its app.js), data from /api/v1/productivity-report.
PRODX = os.path.join(os.path.dirname(__file__), "prodx")


@app.get("/productivity-report", include_in_schema=False)
def prodx_page():
    return with_assist(os.path.join(PRODX, "index.html"))


# Retail Operations > PROJECT / TASK / ISSUE TRACKER: Central > KARMA pages filtered to Retail Operations, same page as the SOP Checklist (its app.js).


@app.get("/retail-ops-project-tracker", include_in_schema=False)
def rprj_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rprj", "index.html"))


@app.get("/retail-ops-task-tracker", include_in_schema=False)
def rtsk_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rtsk", "index.html"))


@app.get("/retail-ops-issue-tracker", include_in_schema=False)
def riss_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "riss", "index.html"))


# CCTV MONITORING REPORT: same page as the SOP Checklist (its app.js), data from /api/v1/cctv-monitoring.
CCTVX = os.path.join(os.path.dirname(__file__), "cctvx")


@app.get("/cctv-monitoring", include_in_schema=False)
def cctvx_page():
    return with_assist(os.path.join(CCTVX, "index.html"))


# Planning > DAY-WISE RXL TD-MTD SALES SUMMARY: same page as the SOP Checklist (its app.js) + Upload workbook, data from
# /api/v1/day-wise-rxl-td-mtd-sales-summary (dwrxlx.py).
DWRXLX = os.path.join(os.path.dirname(__file__), "dwrxlx")


@app.get("/day-wise-rxl-td-mtd-sales-summary", include_in_schema=False)
def dwrxlx_page():
    return with_assist(os.path.join(DWRXLX, "index.html"))


# SCM > RDC-OPS > 10 COMMANDMENTS > YES/NO: NEW-KARMA REVIEW-RPT as it is (krvw.py), same page as the SOP Checklist (its app.js).
@app.get("/karma-review-report", include_in_schema=False)
def krvw_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "krvw", "index.html"))


# Retail Support > Y/N: KARMA REVIEW Y/N - DEPARTMENT / SUB-DEPT WISE (krvwrs.py), same page as the SOP Checklist (its app.js).
@app.get("/karma-review-yn", include_in_schema=False)
def krvwrs_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "krvwrs", "index.html"))


# BD > MASTER > SD REPORT (bdsd.py), same page as the SOP Checklist + the dropdowns.
@app.get("/bd-sd-report", include_in_schema=False)
def bdsd_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bdsd", "index.html"))


@app.get("/bd-sd-area-gap", include_in_schema=False)
def bdsg_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bdsd", "gap.html"))


@app.get("/bd-sd-report/filters.js", include_in_schema=False)
def bdsd_filters_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "bdsd", "filters.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# BD: the store-wise BD sheets (bdstore.py), one page file for all, its title and data address filled in here.
@app.get("/bd-report/{slug}", include_in_schema=False)
def bdstore_page(slug: str):
    pack = bdstore.PACKS.get(slug)
    if not pack:
        raise HTTPException(404, "No such report.")
    page = with_assist(os.path.join(os.path.dirname(__file__), "bdsd", "store.html"))
    return HTMLResponse(page.body.decode("utf-8").replace("{{TITLE}}", bdstore.PAGES[slug][1]).replace("{{SLUG}}", slug), headers={"Cache-Control": "no-cache"})


# B&M > TASK TRACKER: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) as it is (bmtt.py), same page as the SOP Checklist.
@app.get("/task-tracker-ram-sir", include_in_schema=False)
def bmtt_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "bmtt", "index.html"))


# ST FLR FIX DETAILS: same page as the SOP Checklist (its app.js), data from /api/v1/st-flr-fix-details.
STFX = os.path.join(os.path.dirname(__file__), "stfx")


@app.get("/st-flr-fix-details", include_in_schema=False)
def stfx_page():
    return with_assist(os.path.join(STFX, "index.html"))


# LAYOUT ACT GND VS INSTALLED GND (STORE GAP / ST-FLR GAP tabs): same page as ST FLR FIX Details, data from /api/v1/layout-gnd-gap.
@app.get("/layout-gnd-gap", include_in_schema=False)
def lgg_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "lgg", "index.html"))


# VV ARTICLE WORKING REPORT: same page as the SOP Checklist (its app.js), data from /api/v1/vv-article-report.
VVX = os.path.join(os.path.dirname(__file__), "vvx")


@app.get("/vv-article-report", include_in_schema=False)
def vvx_page():
    return with_assist(os.path.join(VVX, "index.html"))


# VV MAJ CAT WORKING REPORT: same page as the SOP Checklist (its app.js), data from /api/v1/vv-majcat-report.
VVM = os.path.join(os.path.dirname(__file__), "vvm")


@app.get("/vv-majcat-report", include_in_schema=False)
def vvm_page():
    return with_assist(os.path.join(VVM, "index.html"))


# EMP WISE YN: same page as the SOP Checklist (its app.js), data from /api/v1/emp-wise-yn.
EYN = os.path.join(os.path.dirname(__file__), "eyn")


@app.get("/emp-wise-yn", include_in_schema=False)
def eyn_page():
    return with_assist(os.path.join(EYN, "index.html"))


# HR DASHBOARD ONE LINER: same page as the SOP Checklist (its app.js), data from /api/v1/hr-dashboard.
HRD = os.path.join(os.path.dirname(__file__), "hrd")


# Retail Support > HIERARCHY TRACKER - MANPOWER PLAN: was the Retail Ops design page (rsmp/index.html, still used by /rs/{slug}).
# 16-Dec-2026 (V64150: "these three reports in tree format and it will open in the folder directly on click" - decided: the
# expandable tree grid): HIERARCHY TRACKER - MANPOWER PLAN, RETAIL RECRUITMENT TRACKER and HR RECRUITMENT DASHBOARD open the MIS
# tree (/mis/hr-manpower-plan, /mis/hr-recruit) - the library entries stay, these pages redirect to the tree.
_RS_RECRUIT_TREE = {"SUMMARY": "rc-summary", "PENDING": "rc-pending", "DONE": "rc-done", "HOLD": "rc-hold", "REJECTED": "rc-rejected",
                    "DASH": "rc-dash"}


@app.get("/hr-manpower-plan", include_in_schema=False)
def rs_manpower_page(request: Request):
    from fastapi.responses import RedirectResponse
    if request.query_params.get("view") == "oneliner":   # 18-Dec-2026: its ONE LINER (rs_oneliners.py) - the page, in the one-liner layout
        return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "index.html"))
    return RedirectResponse("/mis/hr-manpower-plan", status_code=302)


# Retail Support > RETAIL RECRUITMENT TRACKER: its tab (?sheet=) opens that report of the recruitment tree.
@app.get("/retail-recruitment-tracker", include_in_schema=False)
def rs_recruit_page(request: Request):
    from fastapi.responses import RedirectResponse
    if request.query_params.get("view") == "oneliner":   # 18-Dec-2026: its ONE LINER, as the manpower plan's
        return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "recruit.html"))
    rpt = _RS_RECRUIT_TREE.get((request.query_params.get("sheet") or "SUMMARY").upper(), "rc-summary")
    return RedirectResponse("/mis/hr-recruit?rpt=" + rpt, status_code=302)


# the Retail Support report pages' shared grid look (pulse/rsmp/rs-grid.css / .js, 16-Dec-2026): only these two files are served
@app.get("/rsmp/{name}", include_in_schema=False)
def rs_grid_asset(name: str):
    types = {"rs-grid.css": "text/css", "rs-grid.js": "text/javascript", "scm-veh-kpi.js": "text/javascript",
             "scm-master-kpi.js": "text/javascript",
             "oneliner.js": "text/javascript", "oneliner.css": "text/css",   # 18-Dec-2026: Retail Support one-liner layout (?view=oneliner)
             "rs-filter.js": "text/javascript",   # 31-Dec-2026: the Filter button + the details a chart click opens (Retail Support)
             "itrk-charts.js": "text/javascript"}   # 23-Dec-2026: RETAIL INTERVIEW TRACKER one liner dashboard charts (body data-ol-charts)
    if name not in types:
        raise HTTPException(404, "Not found")
    return FileResponse(os.path.join(os.path.dirname(__file__), "rsmp", name), media_type=types[name], headers={"Cache-Control": "no-cache"})


# Retail Support > HR > HR RECRUITMENT DASHBOARD (16-Dec-2026, split from the tracker), same design: /api/v1/hr-recruitment-dashboard.
@app.get("/hr-recruitment-dashboard", include_in_schema=False)
def rs_recruit_dash_page():
    from fastapi.responses import RedirectResponse   # the tree's dashboard (16-Dec-2026)
    return RedirectResponse("/mis/hr-recruit?rpt=rc-dash", status_code=302)


# The other Retail Support reports in the Retail Ops design (rs_xpack.py): the same page, its data API and title per report.
@app.get("/rs/{slug}", include_in_schema=False)
def rs_xpack_page(slug: str):
    from .modules import rs_xpack
    p = rs_xpack.PACKS.get(slug)
    if not p:
        raise HTTPException(404, "No such Retail Support report.")
    import html as _html
    resp = with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "index.html"))
    t = _html.escape(p.tag)
    body = resp.body.decode("utf-8").replace("/api/v1/hr-manpower-plan", "/api/v1/rs/" + slug).replace("Hierarchy Tracker - Manpower Plan", t).replace("BGT vs ACT vs EXCESS per role · territory / zone / cluster / store · ", "")
    return HTMLResponse(body, headers={"Cache-Control": "no-cache"})


# SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER > ALL VEHICLE MASTER REPORT (16-Dec-2026, V64150): the Excel's format on the Retail Ops
# report page (rsmp/index.html), its data from /api/v1/scm-vehicle-master (scm_vehicle_master.py); the back link goes to the SCM tab.
@app.get("/scm-vehicle-master", include_in_schema=False)
def scm_vehicle_master_page():
    resp = with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "index.html"))
    body = (resp.body.decode("utf-8").replace("/api/v1/hr-manpower-plan", "/api/v1/scm-vehicle-master")
            .replace("Hierarchy Tracker - Manpower Plan", "All Vehicle Master Report")
            .replace("BGT vs ACT vs EXCESS per role · territory / zone / cluster / store · ", "Logistics vehicle master · VEHICLE ONLINE PAPER MASTER REPORT-2026 · V2 MASTER · ")
            .replace("custom:retailsupport|Retail Support", "dept:WAREHOUSE|SCM")
            .replace("<body ", "<body data-colpick ", 1)   # 17-Dec-2026: the "Columns" picker (show / hide columns), as every SCM master
            .replace("/reports?tree=custom:retailsupport\">Back to Retail Support", "/reports?tree=dept:WAREHOUSE\">Back to SCM")
            .replace("</head>", "<style>.tabgrp.one>b{display:none}"   # just the Excel's 2 sheet tabs
                     ".rs-tile.xwarn{background:#FFF2CC;color:#7A5200}.rs-tile.xwarn .l{color:#7A5200}.rs-tile.sm .v{font-size:15px;padding-top:4px}"
                     "</style></head>", 1)
            .replace('<script src="/rsmp/rs-grid.js"></script>',
                     '<script src="/rsmp/rs-grid.js"></script><script src="/rsmp/scm-veh-kpi.js"></script>', 1))   # KPI cards, follow the filters
    from .modules import scm_oneliner
    body = scm_oneliner.detail_switch(body, "scm-vehicle-master")   # 29-Dec-2026: Dashboard opens its one-liner dashboard
    return HTMLResponse(body, headers={"Cache-Control": "no-cache"})


# SCM > LOG-OPS > MASTER one-liner dashboards (29-Dec-2026, V64150): one page for every report of the folder (scm_oneliner.py).
@app.get("/scm-oneliner/{code}", include_in_schema=False)
def scm_oneliner_page(code: str):
    from .modules import scm_oneliner
    if code not in scm_oneliner.REPORTS:
        raise HTTPException(404, "No such one-liner.")
    resp = with_assist(os.path.join(os.path.dirname(__file__), "scmol", "index.html"))
    return HTMLResponse(scm_oneliner.page_body(resp.body.decode("utf-8"), code), headers={"Cache-Control": "no-cache"})


@app.get("/scm-oneliner-app.js", include_in_schema=False)
def scm_oneliner_js():
    return FileResponse(os.path.join(os.path.dirname(__file__), "scmol", "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# SCM > LOG-OPS > MASTER > <folder> > each master Excel's report (16-Dec-2026, V64150: "same format structure" as the vehicle master):
# the same Retail Ops report page, its data from /api/v1/scm-master/<code> (scm_masters.py).
@app.get("/scm-master/{code}", include_in_schema=False)
def scm_master_page(code: str):
    if scm_masters is not None and scm_masters.ALIASES.get(code) in scm_masters.PACKS:   # a replaced report: its successor (21-Dec-2026)
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/scm-master/" + scm_masters.ALIASES[code], status_code=302)
    if scm_masters is None or code not in scm_masters.PACKS:
        raise HTTPException(404, "Not found")
    resp = with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "index.html"))
    return HTMLResponse(scm_masters.page_body(resp.body.decode("utf-8"), code), headers={"Cache-Control": "no-cache"})


# GND GAP - DETAILED GRID -> "Installed vs Current GND Gap Report" in the NAPS BGT vs ACT design (16-Dec-2026, V64150): the library
# entry (url /mis/gnd-gap) opens the new page. Declared before the /mis catch-all; the MIS grid's API stays.
@app.get("/mis/gnd-gap", include_in_schema=False)
def rs_gnd_gap_page(request: Request):
    from fastapi.responses import RedirectResponse
    from .modules import rs_xpack
    q = request.url.query   # 18-Dec-2026: keeps ?sheet= (the library's Detailed entry opens STORE WISE, rs_oneliners.py)
    return RedirectResponse("/rs/" + rs_xpack.GND_SLUG + ("?" + q if q else ""), status_code=302)


# Retail Support > 03-RETAIL HR > Recruitment > OFFER LETTER ISSUE - GAP REPORT, same design: /api/v1/offer-letter-gap-report.
@app.get("/offer-letter-gap-report", include_in_schema=False)
def rs_offergap_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "offergap.html"))


# ... and the other recruitment gap reports in the same folder and design (rs_offer_reports.py).
@app.get("/offer-letter-tat-gap-report", include_in_schema=False)
def rs_offertat_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "offertat.html"))


@app.get("/offer-letter-acceptance", include_in_schema=False)
def rs_offeracc_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "offeracc.html"))


@app.get("/offer-not-join-gap-report", include_in_schema=False)
def rs_offernotjoin_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "offernotjoin.html"))


@app.get("/offered-salary-structure-gap", include_in_schema=False)
def rs_offersal_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "offersal.html"))


@app.get("/salary-negotiation-tracker", include_in_schema=False)
def rs_salnego_page():
    return with_assist(os.path.join(os.path.dirname(__file__), "rsmp", "salnego.html"))


@app.get("/hr-dashboard", include_in_schema=False)
def hrd_page():
    return with_assist(os.path.join(HRD, "index.html"))


@app.get("/sop-checklist/app.js", include_in_schema=False)
def sopchk_js():
    return FileResponse(os.path.join(SOPCHK, "app.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# MIS workspace (all 19 DFS MIS tabs + the Dump Scheduler): ONE page (pulse/mis_ui/index.html) for every /mis/... address;
# its own router (mis_ui/core.js) shows the tab. Plain HTML / JS served outside the web app, like Analytics.
MIS_UI = os.path.join(os.path.dirname(__file__), "mis_ui")
UI_TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml"}


def _mis_file(name):
    f = os.path.realpath(os.path.join(MIS_UI, name))
    if not f.startswith(os.path.realpath(MIS_UI) + os.sep) or not os.path.isfile(f):
        return problem(404, "Not found", "No such file.")
    return FileResponse(f, media_type=UI_TYPES.get(os.path.splitext(f)[1], "application/octet-stream"),
                        headers={"Cache-Control": "no-cache"})


# 16-Dec-2026 (Pinku: "remove mis path i wan to reports", then "/mis/asn-summary remove on mis path"): the ASN reports live in
# the report library only. Opened at their /mis address they go to their report page, which shows them in a frame (?embed=1).
MIS_TO_REPORT = {"asn-report": "asn-detailed-report", "asn-dashboard": "asn-dashboard", "asn-summary": "asn-summary-report",
                 "pp-report": "pp-sample-detailed-report", "pp-dashboard": "pp-sample-dashboard", "pp-summary": "pp-sample-summary-report",   # 16-Dec-2026: + PP SAMPLE (PO COMT > PP)
                 "sampling-oneliner": "sampling-productivity-one-liner", "sampling-report": "sampling-productivity-detail",   # 24-Dec-2026: + SAMPLING PRODUCTIVITY (PO COMT > PP)
                 "ppt-report": "ppt-detailed-report",
                 "ppt-summary": "ppt-summary-report", "ppt-dashboard": "ppt-dashboard",
                 "vgrt-report": "vgrt-detailed-report", "grt-report": "grt-detailed-report", "vgrt-summary": "vgrt-summary-report",
                 "vgrt-dashboard": "vgrt-dashboard", "vmeet-summary": "vendor-meeting-7days", "vmeet-report": "vendor-meeting-detailed"}   # 22-Dec-2026: + VENDOR GRT (PO COMT > VENDOR GRT)   # 22-Dec-2026: + PRESENTATION DETAILED REPORT (PO COMT > PRESENTATION)


@app.get("/mis", include_in_schema=False)
@app.get("/mis/{rest:path}", include_in_schema=False)
def mis_pages(request: Request, rest: str = ""):
    """Every /mis/... address is the MIS workspace page; static files under /mis/static/."""
    if rest.startswith("static/"):
        return _mis_file(rest[len("static/"):])
    code = MIS_TO_REPORT.get(rest.strip("/"))
    if code and request.query_params.get("embed") != "1":
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/reports/view/" + code, status_code=302)
    return with_assist(os.path.join(MIS_UI, "index.html"))


@app.get("/dumps", include_in_schema=False)
def dumps_page():
    """The Dump Scheduler lives in the MIS workspace now."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/mis/dumps", status_code=302)


MANAGE = os.path.join(os.path.dirname(__file__), "manage")


@app.get("/manage/trees", include_in_schema=False)
def manage_trees():
    """Library trees page: rename the Reports / Masters trees (served outside the web app, like the theme)."""
    return FileResponse(os.path.join(MANAGE, "trees.html"), media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/manage/trees.js", include_in_schema=False)
def manage_trees_js():
    return FileResponse(os.path.join(MANAGE, "trees.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# 17-Nov-2026: simple access console - give/remove roles and scope, test a user's effective permissions, bulk role grant.
# The page is static; every read/write goes through /api/v1/admin/* so the server keeps enforcing admin.users.view/manage.
@app.get("/manage/access", include_in_schema=False)
def manage_access():
    return FileResponse(os.path.join(MANAGE, "access.html"), media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/manage/access.js", include_in_schema=False)
def manage_access_js():
    return FileResponse(os.path.join(MANAGE, "access.js"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    """Every non-API route returns the single-page app; it routes on the client."""
    if path.startswith(("api/", "auth/")):
        return problem(404, "Not found", "No such endpoint.")
    f = os.path.join(STATIC, path)
    # 08-Dec-2026 security: + os.sep, so a sibling folder whose name starts with "static" cannot pass the check
    if path and os.path.isfile(f) and os.path.realpath(f).startswith(os.path.realpath(STATIC) + os.sep):
        return FileResponse(f)
    index = os.path.join(STATIC, "index.html")
    if os.path.isfile(index):
        with open(index, encoding="utf-8") as fh:
            html = fh.read()
        if THEME_LINK not in html:   # after the app's own stylesheet, so the overrides win
            html = html.replace("</head>", "  " + THEME_LINK + "\n  </head>", 1)
        if THEME_SCRIPT not in html and os.path.isfile(THEME_JS):   # sidebar labels, links to server pages
            html = html.replace("</head>", "  " + THEME_SCRIPT + "\n  </head>", 1)
        if ASSIST_TAGS not in html and os.path.isfile(ASSIST_JS):   # Ask-me-a-question panel
            html = html.replace("</head>", "  " + ASSIST_TAGS + "\n  </head>", 1)
        return HTMLResponse(html, headers={"Cache-Control": "no-cache"})
    return HTMLResponse("<h1>V2Pulse API is running</h1><p>The web app has not been built yet (npm run build in web/).</p>")


# 18-Dec-2026: dev deploys #139-#142 failed with "RecursionError ... merged_lifespan" at start-up. FastAPI wraps the start-up
# handler once per include_router (483 routers, 962 levels deep after the SCM master reports), past Python's recursion limit.
# None of the included routers has its own start-up / shutdown code, so the start-up is just V2Pulse's own lifespan above. Keep this at the very end of the file.
app.router.lifespan_context = lifespan
