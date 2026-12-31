"""Retail Support > MASTER (31-Dec-2026, V64150: "i need a copy of each master inside this folder / also prepare the one-liner also"): the
one-liner of every master linked on KRA - ALL DEPARTMENTS (MASTER RPT, rs_kra_tracker_map.json).

Page /rs-master-oneliner/<master code> (pulse/rsmol), the house one-liner look (rsmp/oneliner.css): KPI cards, a chart per grouping, the one-liner
table (one row per value, with a total) and a link to the detailed master. Everything is counted in Snowflake over the master's own source, in
one statement, so cards, charts and table always follow the same filters. No row of the master itself is shown: mobile, bank, PAN and salary
columns stay in the detailed report.

Who may open one: whoever may open the master or its Retail Support copy, code rs-<code> (deploy/add_rs_master_folder_copies.sql, which also files
the copies and the one-liners). RDC-HUB-STORE MASTER already has its one-liner: scm_oneliner.py.
"""
import json
import re
import zlib

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import hrmaster, masters

router = APIRouter(prefix="/api/v1/rs-master-oneliner")
VIEW = require("reports.view")
PAGE = "/rs-master-oneliner/"
P = "V2RETAIL.PULSE."
AREA3 = [("TTL_MOU_AREA", "MOU AREA (SQ FT)"), ("MOU_TOTAL_RENT", "MOU RENT")]


def _m(store, dims, *sums, **more):
    """store = the column counted as STORES (or what `unit` says); dims = groupings, also the filters; sums = (column, heading), a third
    value "avg" for a rate. need: leave out the rows without a store code (blank, title and total lines of the uploaded Excel).
    latest = the column of the month / upload to show, its newest value up to today only: several months cannot be added up."""
    return dict({"store": store, "dims": dims.split(), "sums": sums, "need": True, "unit": "STORES", "name": None, "src": None, "latest": None, "scope": None}, **more)


# mst.master code -> what its one-liner shows
MST = {
    "admin-ac-master-pan-india-store": _m("SITE_CODE", "ZONE BRAND STATUS", ("TTL_MACHINE", "AC MACHINES"), ("TTL_TON", "TTL TON"), name="ST_NAME"),
    "admin-air-curtain-master": _m("ST_CODE", "F_ADMIN BRAND_NAME", ("PHY_QTY", "AIR CURTAINS"), name="ST_NAME"),
    "admin-cctv-master": _m("ST_CD", "REGION AREA", ("AS_PER_LAYOUT_CCTV_CAMER_BGT", "CAMERA BGT"), ("LAYOUT_VS_INSTALLATION_DIFF", "DIFF"), name="ST_NM"),
    "admin-dg-master": _m("ST_CD", "BRAND GENSET_KVA", ("TTL_COUNT_OF_DG", "DG SETS"), name="ST_NM"),
    "admin-electricity-load-master": _m("ST_CD", "ZONE STATE", ("BGT_LOAD", "BGT LOAD"), ("SANCTIONED_LOAD", "SANCTIONED LOAD"),
                                        ("ACT_LOAD_APPROX", "ACT LOAD"), name="ST_NM"),
    "admin-light-master": _m("SITE_CODE", "STATE CLUSTER R_ADMINS", ("TTL_LIGHT", "TTL LIGHTS"), name="ST_NAME"),
    "admin-servo-master": _m("ST_NM", "STATE AVAILABLE_STATUS", ("STK_QTY", "STK QTY"), ("PHY_QTY", "PHY QTY"), ("DIFF_QTY", "DIFF QTY")),
    "admin-ups-master": _m("SITE_CODE", "ZONE CLUSTER", ("TTL_UPS", "TTL UPS"), name="ST_NAME"),
    "bd-broker-master-contact-details-contact-details": _m("NAME", "STATE WORKING_STATE ASSIGN_TO_RM BLACKLISTED_ACTIVE", unit="BROKERS"),
    "bd-gst-master-sheet1": _m("ST_CD", "STATE BD_RM REGISTRATION_TYPE STATUS_IN_RC", name="ST_NM"),
    "bd-landlord-master-mou-sent": _m("SITE_NAME", "STATE RM_NAME CONSULTANT", unit="SITES"),
    "bd-lease-agreement-master-done": _m("ST_CD", "STATE RM_NAME OP_STATUS STATUS", ("MOU_AREA", "MOU AREA"), ("MEASUREMENT_AREA", "MEASURED AREA"),
                                         ("TTL_COST", "TTL COST"), name="STORE"),
    "bd-master-sheet-site-wise-ldd": _m("SITE_NAME", "STATE RM_NAME MOU_DONE LDD_LEGAL_DECISION", unit="SITES"),
    "bd-measurement-master-opened-str": _m("ST_CD", "STATE NAME MEASUREMENT_STATUS SUPPLEMENTARY_STATUS", ("MOU_AREA", "MOU AREA"),
                                           ("AFTER_MEASUREMENT_AREA", "MEASURED AREA"), ("DIFF_AREA", "DIFF AREA"), name="ST_NAME"),
    "bd-pan-india-rent-master-rent-master": _m("ST_CD", "TYPE AGREEMENT_STATUS PERIOD_TYPE BILL_CYCLE", ("RENT_SQFT_MOU", "AVG RENT / SQ FT", "avg")),
    "bd-pan-india-target-location-master-str-wise": _m("ST_CD", "STATE_NM CITY_TIER DISTRICT", ("TTL_RETAIL_AREA_SQ_FT", "RETAIL AREA"),
                                                       ("RENT_PSF", "AVG RENT PSF", "avg"), ("PSF", "AVG PSF", "avg"), name="ST_NM"),
    "bd-rent-hold-master-done": _m("ST_CD", "STATE RM_NAME REASON CURRENT_STATUS", name="STORE"),
    "bd-supplementary-master-new-working": _m("ST_CD", "RM_ANME ST_OP_STATUS MEASURMENT_STATUS SUPPLEMENTARY", ("MOU_AREA_SQFT", "MOU AREA"),
                                              ("FINAL_AREA", "FINAL AREA"), ("DIFF", "DIFF AREA"), name="SITE_LOCATOIN"),
    "bdu-agreement-master-mou-done": _m("SITE_CODE", "STATE BD_RM STORE_OPENING_STATUS SITE_TYPE", *AREA3, name="SITE_NAME"),
    "bdu-agreement-master-opened-store": _m("SITE_CODE", "STATE BD_RM STORE_OPENING_STATUS SITE_TYPE", *AREA3, name="SITE_NAME"),
    "bdu-electricity-connection-master-done": _m("ST_CD", "STATE RM_NAME CONNECTION_STATUS TRANSFORMER_STATUS", name="STORE_NAME"),
    "bdu-landlord-master-details": _m("ST_CD", "STATE RM_NAME", name="SITE_NAME"),
    "bdu-mou-master-report-opened-str": _m("SITE_CODE", "STATE RM_ANME STORE_OPENING_STATUS SITE_TYPE", ("MOU_DETAIL_MOU_AREA", "MOU AREA (SQ FT)"),
                                           ("MOU_DETAIL_MOU_TOTAL_RENT", "MOU RENT"), name="SITE_NAME"),
    "fi-cash-journal": _m("SITE_CODE", "COMPANY_CODE SITE_TYPE SITE_STATUS CASH_GL_STATUS", ("RECEIPTS_RS", "RECEIPTS (RS)"), ("PAYMENTS_RS", "PAYMENTS (RS)"),
                          ("LAST_CLOSING_BALANCE_RS", "CLOSING BAL (RS)"), ("POSTED_DAYS_NOT_CLOSED_LAST_30", "DAYS NOT CLOSED (30D)"), name="SITE_NAME"),
    "fi-cost-center": _m("SITE_CODE", "COMPANY_CODE CATEGORY_TEXT SITE_TYPE VALIDITY_STATUS", need=False, unit="SITES", name="SITE_NAME"),
    "hr-employee-master": _m("LOC_CD", "STATUS STATE DEPARTMENT COMPANY", need=False, unit="LOCATIONS", name="LOCATION"),
    "hr-seatmst-store-detail": _m("LOC", "DEPT SUB_DEPT_1 DESIGNATION SEAT_STATUS", ("BGT_FLAG", "BGT"), ("ACT_FLAG", "ACT"), ("VACANT_FLAG", "VACANT"),
                                  ("EXCESS_FLAG", "EXCESS"), name="LOC_NAME"),
    "hr-store-location": _m("LOC_CD", "STATE LOC_TYPE STORE_AGE_STATUS", unit="LOCATIONS", name="LOCATION"),
    "hub-mst-store-tagging": _m("STORE_CODE", "HUB_NAME STATE STORE_STATUS", ("DIST_HUB_TO_STORE", "AVG KM FROM HUB", "avg"), name="STORE_NAME"),
    "hub-mst-vehicle-journey": _m("STORE_CODE", "HUB_NAME STATUS VEHICLE_OWNER ROUTE_NUMBER", name="STORE_NAME"),
    "lp-bgt_vs_act_sis_master": _m("ST_CD", "ZONE REGION COUNTER_TYPE COUNTER_NAME", ("NO_OF_COUNTER", "COUNTERS"), ("BGT_RENT", "BGT RENT"), name="ST_NM"),
    "lp-part_timer_bgt_master": _m("ST_CD", "ZONE REGION DESIGNATION", ("BGT_AMOUNT", "BGT AMOUNT"), name="STORE_NAME"),
    "lp-petro_card_master": _m("ST_CD", "ZONE REGION AREA REMARKS", name="ST_NM"),
    "lp-scrap_rate_master": _m("ST_CD", "ZONE STATE TYPE", ("RATE_PER_KG", "AVG RATE / KG", "avg"), ("FINAL", "AVG FINAL RATE", "avg"), name="ST_NM"),
    "lp-sensormatic_working_or_not_working_master": _m("ST_CODE", "ZONE REGION COMPANY_NAME", ("QTY", "QTY"), name="ST_NAME"),
    "lp-stock_take_schdule_master": _m("ST_CD", "REGION", ("AGEING_DAYS", "AVG AGEING DAYS", "avg"), name="ST_NM"),
    "mkt-aop-fy27-master": _m("ACT", "TENURE TENURE_DAYS", ("AOP_QTY", "AOP QTY"), ("BGT_COST_PC", "AVG COST / PC", "avg"), unit="ACTIVITIES"),
    "mkt-rpt-340a7beb-fa23-47c4-8c68-4aac0e34c9b3": _m("ACTIVITY", "HEAD QTY_BASIS TIMING", ("MASTER_QTY", "MASTER QTY"), ("UNIT_RATE", "AVG UNIT RATE", "avg"), unit="ACTIVITIES"),
    "mkt-rpt-f5783b8d-0a4d-4d2b-ae5c-670099048cdb": _m("ST_CD", "STATE RDC_NM HUB_NM STATUS", name="ST_NM"),
    "planogram2-st-bom": _m("ST_CD", "SEG DIV RDC BOOKFOLD_ST_STATUS", ("BGT_FIX", "BGT FIX"), ("DISP_STK_QTY", "DISP STK QTY"), ("BOM_SHELF", "SHELF"),
                            ("BOM_BRACKET", "BRACKET"), name="ST_NM", latest="MONTH_ID"),
    "storage-location": _m("STORE_CODE", "STORAGE_LOC_CODE STORAGE_LOC_NAME DIVISION"),
    "store-div-fixture": _m("STORE_CODE", "DIVISION FLOOR", ("FIXTURES", "FIXTURES")),
}
# rpt.report code -> the same, over the view its page reads
RPT = {
    "alc-disp-master": _m("ST_CD", "ZONE REG SEG DIV SUB_DIV", ("DISP_Q", "DISP QTY"), ("DISP_V", "DISP VALUE"), ("FIXTURE", "FIXTURES"), name="ST_NM",
                          src=P + "V_RPT_ALC_DISP_MASTER", latest="MONTH_DT"),
    "alc-store-master": _m("ST_CD", "ZONE REG STATE RDC_NM HUB_NM STATUS", ("AREA", "AREA (SQ FT)"), ("APF", "AVG APF", "avg"), name="ST_NM",
                           src=P + "V_RPT_ALC_STORE_MASTER", latest="MONTH_DT"),
    "pln-m-st-floor": _m("ST_CD", "ZONE REG FL", ("INSTALLED_FIX", "INSTALLED FIX"), ("FL_AREA", "FLOOR AREA"), src=P + "V_PLN_M_ST_FLOOR"),
    "pln-m-sp-floor-div": _m("ST_CD", "ZONE REG FL DIV", src=P + "V_PLN_M_SP_FLOOR_DIV"),
    "pln-m-st-month-disp": _m("ST_CD", "ZONE REG MAJCAT", ("BGT_DISP_FIX", "BGT DISP FIX"), ("DISP_QTY", "DISP QTY"), ("DISP_VALUE", "DISP VALUE"),
                              src=P + "V_PLN_M_ST_MONTH_DISP", latest="MONTH_DATE"),
    "uan-master": _m("ST_CD", "COMPANY DEPARTMENT P_F_APPLICABLE UAN_CHECK", need=False, unit="LOCATIONS", name="POSTED_LOCATION", src=P + "V_BI_UAN_EMP_MASTER"),
    "esic-master": _m("ST_CD", "COMPANY DEPARTMENT STATES SEX", need=False, unit="LOCATIONS", name="POSTED_LOCATION", src=P + "V_BI_ESIC_EMP_MASTER"),
    "bankshort-store-master": _m("ST_CD", "ZONE REGION", name="ST_NAME", src=P + "V_BI_BANKSHORT_STORE_MASTER", scope="ST_CD"),
}
SCM = {"scm-rdc-hub-st-master": "/scm-oneliner/scm-rdc-hub-st-master"}   # has its one-liner already
CFG = {**MST, **RPT}
NOT_A_STORE = ("TTL", "TOTAL", "GRAND TOTAL", "SUB TOTAL")
HEADING = re.compile(r"[^A-Z0-9]+")


def url(code):
    return SCM.get(code) or PAGE + code


def _q(c):
    return masters._qi(c)


def _text(c):
    return "coalesce(nullif(upper(trim(to_varchar(%s))), ''), '')" % _q(c)


def _num(c):
    return "try_to_double(replace(to_varchar(%s), ',', ''))" % _q(c)


def _open(code, ctx):
    """The master (its Retail Support copy first) for a caller who may open it, else 404."""
    c = CFG.get(code)
    if not c:
        raise HTTPException(404, "No such one-liner.")
    with db.tx() as cur:
        if code in RPT:
            to = hrmaster._targets(cur, ctx, {code})
            t = to.get("rs-" + code) or to.get(code)
            if t:
                return {"code": code, "name": t["name"], "detail": t["url"], "scope_column": c["scope"], "cache_seconds": 1800, "source_object": c["src"],
                        "columns": [], "updated_at": None}
        else:
            for x in ("rs-" + code, code):
                try:
                    m = masters._master(cur, x, ctx)
                    return dict(m, detail="/masters/view/" + x)
                except HTTPException:
                    pass
    raise HTTPException(404, "Master not found.")


def _filters(raw, c):
    try:
        f = json.loads(raw or "{}")
        ok = isinstance(f, dict) and all(k in c["dims"] + [c["store"]] and isinstance(v, list) and 0 < len(v) <= 200 for k, v in f.items())
    except ValueError:
        ok = False
    if not ok:
        raise HTTPException(422, "Unknown filter.")
    return {k: sorted({str(x)[:200] for x in v}) for k, v in f.items()}


def _where(m, c, ctx, flt):
    parts, binds = [], {}
    if m["scope_column"]:
        pred, binds = gateway.scope_sql(m["scope_column"], ctx.scope)
        parts.append(pred.replace("upper(%s)" % m["scope_column"], "upper(%s)" % _q(m["scope_column"])))
        binds = dict(binds)
    if c["need"]:   # the uploaded Excels carry blank, heading and total lines
        s = _text(c["store"])
        parts.append("%s <> '' and %s not in (%s) and regexp_replace(%s, '[^A-Z0-9]+', '') not in ('%s', 'STCD', 'STCODE', 'STORECODE', 'SITECODE')"
                     % (s, s, ", ".join("'%s'" % x for x in NOT_A_STORE), s, HEADING.sub("", c["store"])))
    if any(x["name"] == "IS_TOTAL_ROW" for x in m["columns"]):
        parts.append('coalesce(to_varchar("IS_TOTAL_ROW"), \'false\') <> \'true\'')
    if c["latest"]:
        k, src = _q(c["latest"]), m["source_object"]
        old = " where %s" % (("%s <= to_number(to_char(current_date(), 'YYYYMM'))" if c["latest"] == "MONTH_ID" else "try_to_date(to_varchar(%s)) <= current_date()") % k)
        parts.append("%s = (select max(%s) from %s%s)" % (k, k, src, old))
    for i, (k, vs) in enumerate(sorted(flt.items())):
        keys = []
        for j, v in enumerate(vs):
            binds["f%d_%d" % (i, j)] = v
            keys.append("%%(f%d_%d)s" % (i, j))
        parts.append("%s in (%s)" % (_text(k), ", ".join(keys)))
    return " and ".join(parts) or "1=1", binds


def _sql(m, c, where):
    ds = c["dims"]
    inner = ["%s D%d" % (_text(d), i) for i, d in enumerate(ds)] + ["%s ST" % _text(c["store"])]
    inner.append("%s NM" % ("to_varchar(%s)" % _q(c["name"]) if c["name"] else "null"))
    inner += ["%s V%d" % (_num(s[0]), i) for i, s in enumerate(c["sums"])]
    inner.append("%s LATEST" % ("to_varchar(%s)" % _q(c["latest"]) if c["latest"] else "null"))
    keys = ["D%d" % i for i in range(len(ds))] + ["ST"]
    # GRP: 0 = the total, 1.. = a grouping, the last = store by store
    grp = "case " + " ".join("when grouping(%s) = 0 then %d" % (k, i + 1) for i, k in enumerate(keys)) + " else 0 end"
    val = "coalesce(" + ", ".join(keys) + ")"
    vals = ["%s(V%d) V%d" % ("avg" if len(s) > 2 else "sum", i, i) for i, s in enumerate(c["sums"])]
    return ("select %s GRP, %s VAL, max(NM) NM, count(distinct nullif(ST, '')) STORES, count(*) N, max(LATEST) LATEST%s from (select %s from %s where %s)"
            " group by grouping sets ((), %s) order by 1, 4 desc, 5 desc, 2"
            % (grp, val, "".join(", " + v for v in vals), ", ".join(inner), m["source_object"], where, ", ".join("(%s)" % k for k in keys)))


@router.get("/{code}")
def one_liner(code: str, f: str = "", ctx: Ctx = Depends(VIEW)):
    m = _open(code, ctx)
    c = CFG[code]
    flt = _filters(f, c)
    where, binds = _where(m, c, ctx, flt)
    try:
        res = gateway.run_sql("rs-master-ol:" + code, _sql(m, c, where), binds, masters._key(m, ctx, "rs-ol1:%08x" % zlib.crc32(repr(c).encode()), flt), ctx.user_id,
                              cache_seconds=max(m["cache_seconds"] or 0, 300), max_rows=20000, bucket="mstv", limit=masters.MASTER_RATE_PER_HOUR * 2,
                              executor=masters.EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    lab = {x["name"]: x.get("label") or x["name"] for x in m["columns"]}
    head = [x.upper() for x in res["columns"]]
    groups = [{"col": d, "label": str(lab.get(d, d)).replace("_", " ").upper(), "rows": []} for d in c["dims"] + [c["store"]]]
    groups[-1]["store"] = True
    total, latest = None, None
    for r in res["rows"]:
        r = dict(zip(head, r))
        row = [r["VAL"] or "", r["NM"] if int(r["GRP"]) == len(groups) else None, r["STORES"], r["N"]] + [r["V%d" % i] for i in range(len(c["sums"]))]
        if int(r["GRP"]) == 0:
            total, latest = row, r["LATEST"]
        else:
            groups[int(r["GRP"]) - 1]["rows"].append(row)
    with db.tx() as cur:   # its department folder under MASTER (deploy/add_rs_master_dept_folders.sql), for the path at the top
        cur.execute("select f.id::text id, f.name from nav.item i join rpt.report r on r.id = i.report_id join nav.folder f on f.id = i.folder_id"
                    " where r.code = %s and f.parent_id is not null and not f.is_archived limit 1", ("rs-%s-one-liner" % code,))
        d = cur.fetchone()
    return {"folder": [d["id"], d["name"]] if d else None, "name": m["name"], "detail": m["detail"], "unit": c["unit"], "sums": [[s[1], len(s) > 2] for s in c["sums"]], "groups": groups, "total": total,
            "latest": latest if c["latest"] else None, "as_of": res["as_of"], "scope": ctx.scope_label if m["scope_column"] else None}
