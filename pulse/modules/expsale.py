"""Audit > CASH SHORT EXCESS: the EXP & SALE TD & MTD workbook, one report per sheet (00-STATE-GRP-GL 356, 01-CO-GRP-GL 24, 02-CO-SUB-GL 87,
03-SITE-GRP-GL 3,013, 04-SITE-SUB-GL 4,389, DETAIL 166,258, DETAIL-RENT 899, WORKING 801, exp-bgt 25,621), every column in the sheet's row order
(TOTAL / SUB TOTAL rows included, marked in ROW KIND), with filters, plus a dashboard on the site x group-GL sheet (data rows only).

Source: V2RETAIL.PULSE.V_BI_EXPSALE_<SHEET> (built by the other builder) and V_BI_EXPSALE_DASH (03-SITE-GRP-GL without the total rows). Values are as
in the workbook (lakhs). Site sheets apply store scope. The Audit department is created by the Audit packs (auditstk / auditprd); this pack only files
into it and does nothing if it does not exist yet."""
import json
import logging
import os
import uuid

from .bi_catalog import D, M, V

TREE_CODE = "AUDIT"
PATH = ["REPORT FORMATS", "CASH SHORT EXCESS"]   # Audit > REPORT FORMATS > (was REPORTS until 14-Dec-2026)
CATEGORY = "Audit reports"
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]

try:
    with open(os.path.join(os.path.dirname(__file__), "expsale_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001
    CHOICES = {}

_GL = [("ROW_KIND", "select"), ("GROUP_GL", "select"), ("GL_OWNER_1", "select")]
# key, sheet, store column (None = no store scope), filters [(column, kind)]
SHEETS = [
    ("STATE_GRP_GL", "00-STATE-GRP-GL", None, [("ROW_KIND", "select"), ("STATE", "select"), ("GROUP_GL", "select")]),
    ("CO_GRP_GL", "01-CO-GRP-GL", None, _GL),
    ("CO_SUB_GL", "02-CO-SUB-GL", None, _GL + [("GL_CODE", "contains"), ("GL_NAME", "contains")]),
    ("SITE_GRP_GL", "03-SITE-GRP-GL", "SITE_CD", [("ROW_KIND", "select"), ("STATE", "select"), ("SITE_CD", "contains"), ("SITE_NM", "contains"),
                                                  ("GROUP_GL", "select"), ("GL_OWNER_1", "select")]),
    ("SITE_SUB_GL", "04-SITE-SUB-GL", "SITE_CD", [("ROW_KIND", "select"), ("STATE", "select"), ("SITE_CD", "contains"), ("SITE_NM", "contains"),
                                                  ("GROUP_GL", "select"), ("GL_OWNER_1", "select"), ("GL_CODE", "contains"), ("GL_NAME", "contains")]),
    ("DETAIL", "DETAIL", "LOC_CD", [("ROW_KIND", "select"), ("LOC_STATE", "select"), ("REGION", "select"), ("LOC_CD", "contains"), ("LOC_NM", "contains"),
                                    ("STR_TYPE", "select"), ("EXP_TYPE", "select"), ("SAP_GRP_GL_NM", "select"), ("MANUAL_GRP_GL_NM", "select"),
                                    ("GL_CD", "contains"), ("DOCUMENT_TYPE", "select"), ("DOCUMENT_NUMBER", "contains"), ("VENDOR_NAME", "contains"),
                                    ("POSTING_DATE", "date")]),
    ("DETAIL_RENT", "DETAIL-RENT", "STORE_CODE", [("ROW_KIND", "select"), ("STATE", "select"), ("STORE_CODE", "contains"), ("STORE_NAME", "contains"),
                                                  ("RENT_TYPE", "select"), ("CATEGORY", "select"), ("LANDLORD_NAME", "contains"), ("INV_DATE", "date")]),
    ("WORKING", "WORKING", None, [("GROUP_GL", "select"), ("KRA_1ST", "select"), ("LEVEL_2ND", "select"), ("GL", "contains"), ("GL_NAME", "contains")]),
    ("EXP_BGT", "exp-bgt", "PLANT", [("PLANT", "contains"), ("GL_ACCOUNT", "contains")]),
]


def _report(n, key, sheet, store, filters):
    where, params = (["{scope}"] if store else []), {}
    for i, (col, kind) in enumerate(filters, 1):
        label = col.replace("_", " ")
        if kind == "date":
            a, b = "d%d_from" % i, "d%d_to" % i
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": label + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": label + " to", "required": False, "max_len": 10}
            continue
        pn = "f%d" % i
        choices = CHOICES.get("%s|%s" % (key, col)) if kind == "select" else None
        if choices:
            where.append("(%%(%s)s is null or upper(trim(%s::varchar)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append("(%%(%s)s is null or %s::varchar ilike '%%%%' || %%(%s)s || '%%%%')" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom %s.V_BI_EXPSALE_%s\nwhere %s\norder by ROW_SEQ"
           % (PULSE, key, "\n  and ".join(where) or "1=1"))
    return dict(code="expsale-" + key.lower().replace("_", "-"), name="Exp & sale TD/MTD — %s" % sheet,
                description=("The '%s' sheet of the EXP & SALE TD & MTD workbook: every column in the sheet's row order (TOTAL / SUB TOTAL rows marked "
                             "in ROW KIND). Values as in the workbook." % sheet),
                sql=sql, params=params, scope=store, audience=AUDIENCE, max_rows=100000)


TABLES = [_report(n, *s) for n, s in enumerate(SHEETS, 1)]

# ---------------------------------------------------------------- dashboard (03-SITE-GRP-GL, data rows only)
_S, _G = "Site", "GL"
DATASETS = [dict(
    code="expsale_site_gl", name="Exp & sale TD/MTD - site x group GL",
    description="Expense budget vs actual booking (TD and MTD) by site and group GL, from the 03-SITE-GRP-GL sheet without its total rows. Values in lakhs.",
    view="V_BI_EXPSALE_DASH", snapshot_dim=None, scope="SITE_CD", cache=1800, audience=AUDIENCE,
    refresh="Rebuilt when the EXP & SALE workbook is reloaded.",
    dimensions=[D("date", "Report date", "REPORT_DATE", "date", "Time", "day"), D("state", "State", "STATE", group=_S),
                D("site", "Site code", "SITE_CD", group=_S), D("site_name", "Site", "SITE_NM", group=_S),
                D("group_gl", "Group GL", "GROUP_GL", group=_G), D("owner", "GL owner", "GL_OWNER", group=_G)],
    measures=[M("mtd_bgt", "MTD budget", "MTD_EXP_BGT"), M("mtd_act", "MTD actual booked", "MTD_ACT_EXP_BOOK"),
              M("mtd_prov", "MTD provision booked", "MTD_PROV_EXP_BOOK"), M("mtd_prov_rev", "MTD provision reversed", "MTD_PROV_EXP_REV"),
              M("mtd_park", "MTD parked", "MTD_PARK_BOOK_V"), M("mtd_diff", "MTD budget vs actual", "MTD_BGT_VS_ACT_DIFF"),
              M("mtd_ach", "MTD actual vs budget", agg="ratio", num="mtd_act", den="mtd_bgt", fmt="pct"),
              M("td_bgt", "TD budget", "TD_EXP_BGT"), M("td_act", "TD actual booked", "TD_ACT_EXP_BOOK"),
              M("td_diff", "TD budget vs actual", "TD_BGT_VS_ACT_DIFF"),
              M("sites", "Sites", "SITE_CD", agg="count_distinct")])]

_MTD = ["mtd_bgt", "mtd_act", "mtd_ach", "mtd_diff", "mtd_prov", "mtd_park"]
_TD = ["td_bgt", "td_act", "td_diff"]
_SL = [{"dim": "state"}, {"dim": "group_gl"}, {"dim": "owner"}]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="Cash short excess — Exp & sale dashboard", category=CATEGORY, dataset="expsale_site_gl", audience=AUDIENCE, report_code="expsale-dashboard",
    description="Expense budget against actual booking, TD and MTD, by group GL, GL owner, state and site (lakhs).",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _SL,
         "visuals": _kpis(("MTD budget", "mtd_bgt"), ("MTD actual", "mtd_act"), ("MTD actual vs budget", "mtd_ach"), ("MTD budget vs actual", "mtd_diff")) + [
             V("c1", "column", "MTD budget vs actual by group GL", 0, 2, 12, 6, dims=["group_gl"], measures=["mtd_bgt", "mtd_act"],
               sort={"by": "mtd_act", "dir": "desc"}, limit=25),
             V("t1", "table", "Group GLs", 0, 8, 12, 8, dims=["group_gl"], measures=_MTD + _TD, sort={"by": "mtd_act", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "GL owners", "slicers": _SL,
         "visuals": [V("b1", "bar", "MTD actual by GL owner", 0, 0, 12, 6, dims=["owner"], measures=["mtd_bgt", "mtd_act"], sort={"by": "mtd_act", "dir": "desc"}),
                     V("t1", "table", "GL owner and group GL", 0, 6, 12, 8, dims=["owner", "group_gl"], measures=_MTD, sort={"by": "mtd_act", "dir": "desc"},
                       limit=200)]},
        {"id": "p3", "name": "States", "slicers": _SL,
         "visuals": [V("b1", "bar", "MTD actual by state", 0, 0, 12, 6, dims=["state"], measures=["mtd_bgt", "mtd_act"], sort={"by": "mtd_act", "dir": "desc"},
                       limit=40),
                     V("t1", "table", "States", 0, 6, 12, 8, dims=["state"], measures=_MTD + _TD + ["sites"], sort={"by": "mtd_act", "dir": "desc"}, limit=60)]},
        {"id": "p4", "name": "Sites", "slicers": _SL,
         "visuals": [V("b1", "bar", "Top 20 sites over budget (MTD)", 0, 0, 12, 6, dims=["site_name"], measures=["mtd_diff"],
                       sort={"by": "mtd_diff", "dir": "asc"}, limit=20),
                     V("t1", "table", "All sites", 0, 6, 12, 12, dims=["site", "site_name", "state"], measures=_MTD + _TD,
                       sort={"by": "mtd_act", "dir": "desc"}, limit=600)]}]})]


def _child(cur, tree, name, parent):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                " and lower(name) = lower(%s) and not is_archived", (tree, parent["id"] if parent else None, name))
    return cur.fetchone()


def _create(cur, tree, name, parent, desc):
    fid = uuid.uuid4()
    path = (parent["path"] if parent else "/") + str(fid) + "/"
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports'"
                " and parent_id is not distinct from %s", (tree, parent["id"] if parent else None))
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s,%s)"
                " returning id, path", (fid, tree, parent["id"] if parent else None, name, desc, path, cur.fetchone()["n"]))
    return cur.fetchone()


def folder_path(cur, tree, names, desc):
    f = None
    for name in names:
        f = _child(cur, tree, name, f) or _create(cur, tree, name, f, desc if name == names[-1] else "")
    return f


def seed(cur, rid):
    cur.execute("savepoint expsale_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint expsale_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint expsale_seed")
        logging.getLogger("pulse").warning("expsale seed skipped: %s", e)


def _seed(cur, rid):
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    for t in TABLES:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',1800,%s) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column, max_rows = excluded.max_rows",
                    (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"], t["max_rows"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description",
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Exp & sale", "live"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["Exp & sale", "dashboard"]))
    f = folder_path(cur, tree, PATH, "Cash short / excess: the EXP & SALE TD & MTD workbook (state, company, site, GL detail, rent, budget), with a dashboard.")
    # the dashboard first, then the sheets in workbook order
    for n, code in enumerate([r["report_code"] for r in REPORTS] + [t["code"] for t in TABLES]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
