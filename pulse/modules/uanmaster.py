"""Retail Operations > RETAIL NAVIGATION > MASTERS > UAN MASTER: the UAN employee master (UAN MASTER.xlsx, 10,264 rows) as one report, plus a
data-check dashboard.

Source: V2RETAIL.PULSE.V_BI_UAN_EMP_MASTER (built by the other builder: 56 of the file's 138 columns - work details, PF / ESI coverage and numbers,
UAN, and the file's 10 CORRECT / INCORRECT check flags; no bank, Aadhaar, PAN, address or salary columns). ROW_SEQ = the Excel row number.
The report still holds names and statutory numbers (PF, ESI, UAN), so like the ESIC master it is limited to HR, EXEC and PLATFORM.
The dashboard reads V_BI_MST_UAN: counts and 0/1 flags only, no names, codes or numbers."""
import json
import logging
import os
import uuid

from .bi_catalog import D, M, V

TREE_CODE = "RETAIL_OPS"
PATH = ["RETAIL NAVIGATION", "MASTERS", "UAN MASTER"]
CATEGORY = "Retail navigation"
AUDIENCE = ["HR", "EXEC", "PLATFORM"]

try:
    with open(os.path.join(os.path.dirname(__file__), "uan_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001
    CHOICES = {}
_CHECK = ["CORRECT", "INCORRECT"]
CHOICES.update({c: _CHECK for c in ("EMAIL_ID_CHECK", "MOBILE_CHECK", "DOJ_CHECK", "BANK_NAME_CHECK", "BANK_AC_CHECK", "IFSC_CHECK", "PAN_CHECK",
                                    "AADHAAR_CHECK", "UAN_CHECK", "ESIC_CHECK")})

FILTERS = [("EMPLOYEE CODE", "EMPLOYEE_CODE", "contains"), ("NAME OF EMPLOYEE", "NAME_OF_EMPLOYEE", "contains"), ("ST CD", "ST_CD", "contains"),
           ("POSTED LOCATION", "POSTED_LOCATION", "contains"), ("STATES", "STATES", "contains"), ("DEPARTMENT", "DEPARTMENT", "select"),
           ("DESIGNATION", "DESIGNATION", "select"), ("ROLE NAME", "ROLE_NAME", "select"), ("COMPANY", "COMPANY", "select"),
           ("PF APPLICABLE", "P_F_APPLICABLE", "select"), ("ESI APPLICABLE", "E_S_I_APPLICABLE", "select"), ("UAN", "UNIVERSAL_A_C_NUMBER", "contains"),
           ("REPORTING HEAD NAME", "REPORTING_HEAD_NAME", "contains"),
           ("EMAIL CHECK", "EMAIL_ID_CHECK", "select"), ("MOBILE CHECK", "MOBILE_CHECK", "select"), ("PAN CHECK", "PAN_CHECK", "select"),
           ("AADHAAR CHECK", "AADHAAR_CHECK", "select"), ("UAN CHECK", "UAN_CHECK", "select"), ("ESIC CHECK", "ESIC_CHECK", "select"),
           ("BANK A/C CHECK", "BANK_AC_CHECK", "select"), ("IFSC CHECK", "IFSC_CHECK", "select"),
           ("D O J", "D_O_J", "date"), ("D O L", "D_O_L", "date")]


def _report():
    where, params = [], {}
    for i, (label, col, kind) in enumerate(FILTERS, 1):
        if kind == "date":
            a, b = "d%d_from" % i, "d%d_to" % i
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": label + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": label + " to", "required": False, "max_len": 10}
            continue
        pn = "f%d" % i
        choices = CHOICES.get(col) if kind == "select" else None
        if choices and len(choices) > 1:
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append("(%%(%s)s is null or %s ilike '%%%%' || %%(%s)s || '%%%%')" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom V2RETAIL.PULSE.V_BI_UAN_EMP_MASTER\nwhere %s\norder by ROW_SEQ"
           % "\n  and ".join(where))
    return dict(code="uan-master", name="UAN master — employee master",
                description=("The UAN employee master (10,264 rows, 56 columns, in the file's row order): work details, PF / ESI coverage, UAN and the "
                             "file's 10 data checks. Names and statutory numbers: HR, EXEC and PLATFORM roles only."),
                sql=sql, params=params, scope=None, audience=AUDIENCE, max_rows=20000)


TABLES = [_report()]

# ---------------------------------------------------------------- dashboard (counts only)
_E, _C = "Employee", "Checks"
_BAD = [("email_bad", "Email incorrect", "EMAIL_BAD"), ("mobile_bad", "Mobile incorrect", "MOBILE_BAD"), ("doj_bad", "DOJ incorrect", "DOJ_BAD"),
        ("bank_name_bad", "Bank name incorrect", "BANK_NAME_BAD"), ("bank_ac_bad", "Bank A/C incorrect", "BANK_AC_BAD"),
        ("ifsc_bad", "IFSC incorrect", "IFSC_BAD"), ("pan_bad", "PAN incorrect", "PAN_BAD"), ("aadhaar_bad", "Aadhaar incorrect", "AADHAAR_BAD"),
        ("uan_bad", "UAN incorrect", "UAN_BAD"), ("esic_bad", "ESIC incorrect", "ESIC_BAD")]
DATASETS = [dict(
    code="mst_uan", name="UAN master", description="UAN employee master: headcount, PF / ESI coverage and the 10 data checks (counts only, no personal data).",
    view="V_BI_MST_UAN", snapshot_dim=None, scope=None, cache=3600, audience=AUDIENCE, refresh="Master data: changes when the UAN master file is reloaded.",
    dimensions=[D("dept", "Department", "DEPARTMENT", group=_E), D("desg", "Designation", "DESIGNATION", group=_E), D("role", "Role", "ROLE_NAME", group=_E),
                D("company", "Company", "COMPANY", group=_E), D("store", "Store code", "ST_CD", group=_E), D("location", "Posted location", "POSTED_LOCATION", group=_E),
                D("doj_month", "Joining month", "DOJ_MONTH", "date", "Time", "month")],
    measures=[M("emps", "Employees", "EMPS", time_agg="sum"), M("pf", "PF applicable", "PF_APPLICABLE", time_agg="sum"),
              M("esi", "ESI applicable", "ESI_APPLICABLE", time_agg="sum"), M("any_bad", "Employees with an incorrect field", "ANY_BAD", time_agg="sum"),
              M("bad_share", "Share with an incorrect field", agg="ratio", num="any_bad", den="emps", fmt="pct"),
              M("pf_share", "PF coverage", agg="ratio", num="pf", den="emps", fmt="pct"), M("esi_share", "ESI coverage", agg="ratio", num="esi", den="emps", fmt="pct")]
             + [M(k, l, c, time_agg="sum") for k, l, c in _BAD])]

_ALLBAD = [k for k, _, _ in _BAD]
_SL = [{"dim": "dept"}, {"dim": "role"}, {"dim": "company"}]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="UAN master — dashboard", category=CATEGORY, dataset="mst_uan", audience=AUDIENCE, report_code="uan-dashboard",
    description="UAN master in numbers: headcount, PF / ESI coverage and incorrect fields by check, department, designation and store (counts only).",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _SL,
         "visuals": _kpis(("Employees", "emps"), ("PF coverage", "pf_share"), ("ESI coverage", "esi_share"), ("Employees with an incorrect field", "any_bad")) + [
             V("b1", "bar", "Top 15 departments by incorrect fields", 0, 2, 12, 6, dims=["dept"], measures=["any_bad"], sort={"by": "any_bad", "dir": "desc"},
               limit=15),
             V("t1", "table", "Departments", 0, 8, 12, 8, dims=["dept"], measures=["emps", "pf", "esi", "any_bad", "bad_share"],
               sort={"by": "emps", "dir": "desc"}, limit=100)]},
        {"id": "p2", "name": "Data checks", "slicers": _SL,
         "visuals": [V("t1", "table", "Checks by department", 0, 0, 12, 10, dims=["dept"], measures=["emps", "any_bad"] + _ALLBAD,
                       sort={"by": "any_bad", "dir": "desc"}, limit=100),
                     V("t2", "table", "Checks by store", 0, 10, 12, 10, dims=["store", "location"], measures=["emps", "any_bad"] + _ALLBAD,
                       sort={"by": "any_bad", "dir": "desc"}, limit=500)]},
        {"id": "p3", "name": "PF / ESI coverage", "slicers": _SL,
         "visuals": [V("c1", "column", "PF / ESI applicable by role", 0, 0, 12, 6, dims=["role"], measures=["emps", "pf", "esi"], sort={"by": "emps", "dir": "desc"}),
                     V("t1", "table", "Designations", 0, 6, 12, 10, dims=["desg"], measures=["emps", "pf", "pf_share", "esi", "esi_share"],
                       sort={"by": "emps", "dir": "desc"}, limit=300)]},
        {"id": "p4", "name": "Joining month", "slicers": _SL,
         "visuals": [V("l1", "line", "Joiners by month", 0, 0, 12, 6, dims=["doj_month"], measures=["emps"], sort={"by": "doj_month", "dir": "asc"}),
                     V("t1", "table", "By joining month", 0, 6, 12, 8, dims=["doj_month"], measures=["emps", "pf", "esi", "any_bad"],
                       sort={"by": "doj_month", "dir": "desc"}, limit=240)]}]})]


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


def seed(cur, rid):
    cur.execute("savepoint uanmaster_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint uanmaster_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint uanmaster_seed")
        logging.getLogger("pulse").warning("uanmaster seed skipped: %s", e)


def _seed(cur, rid):
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    t = TABLES[0]
    cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                " values (%s,%s,%s,%s,%s,'reports.view',1800,%s) on conflict (code) do update set name = excluded.name,"
                " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column, max_rows = excluded.max_rows",
                (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"], t["max_rows"]))
    # audience is enforced on every start (not only on first insert), so it cannot drift wider
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                " description = excluded.description, audience_roles = excluded.audience_roles",
                (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["UAN master", "personal data"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url,"
                    " name = excluded.name, description = excluded.description, audience_roles = excluded.audience_roles",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["UAN master", "dashboard"]))
    f = None
    for name in PATH:
        f = _child(cur, tree, name, f) or _create(cur, tree, name, f, "UAN employee master with data checks (HR / EXEC / PLATFORM only)." if name == PATH[-1] else "")
    for n, code in enumerate([r["report_code"] for r in REPORTS] + [t["code"]]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)", (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
