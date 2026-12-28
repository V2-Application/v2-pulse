"""RETAIL NAVIGATION SHEET in Retail Operations > RETAIL NAVIGATION: every data sheet of RETAIL_NAVIGATION SHEET-FINAL-OCT-2026.xlsx as a report.

One table report per sheet, with the sheet's own column names (the 12 department sheets are one report with a SHEET filter), driven by
navsheet_spec.py; filter dropdowns are filled from the real values in navsheet_choices.json (written by load_navsheet.py from the loaded
tables). Three dashboards: the function catalog, the yes/no KRA plan and the project tracker. Source tables: GOLD.RPT_NAVSHEET_* ->
PULSE.V_BI_NAVSHEET_*. Not store data, so no store scope; access is limited to management / HO roles (HR too for the named-person plan).

This replaces the first version of this folder (three merged tables and two dashboards): the seed removes those reports."""
import json
import os
import uuid

from . import navsheet_spec as S
from .bi_catalog import D, M, V

TREE_CODE = "RETAIL_OPS"
FOLDER = "RETAIL NAVIGATION"
CATEGORY = "Retail Operations reports"
PULSE = S.PULSE

try:
    with open(os.path.join(os.path.dirname(__file__), "navsheet_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001 - without the file the dropdowns become text filters
    CHOICES = {}


def _like(col, name):
    return "(%%(%s)s is null or %s ilike '%%%%' || %%(%s)s || '%%%%')" % (name, col, name)


def _table_report(t):
    sel = ['SHEET_NAME "SHEET"'] if t["sheet_col"] else []
    sel += ['%s "%s"' % (sn, c[0]) for sn, c in zip(t["snakes"], t["columns"])]
    sel.append('LAST_REFRESHED "LAST REFRESHED"')
    by_display = dict(zip([c[0] for c in t["columns"]], t["snakes"]))
    by_display["SHEET"] = "SHEET_NAME"
    where, params = [], {}
    for n, (display, kind) in enumerate(t["filters"], 1):
        col = by_display[display]
        if kind == "date":
            a, b = "d%d_from" % n, "d%d_to" % n
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": display + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": display + " to", "required": False, "max_len": 10}
            continue
        name = "f%d" % n
        choices = CHOICES.get("%s|%s" % (t["key"], display)) if kind == "select" else None
        if choices:   # a dropdown of the values that are actually in the data
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (name, col, name))
            params[name] = {"type": "str", "label": display, "required": False, "max_len": 120, "choices": choices}
        else:         # free text, matched as 'contains'
            where.append(_like(col, name))
            params[name] = {"type": "str", "label": display + " (contains)", "required": False, "max_len": 80}
    sql = "select %s\nfrom %s.%s\n%s\norder by ROW_NO" % (",\n       ".join(sel), PULSE, t["view"],
                                                          ("where " + "\n  and ".join(where)) if where else "")
    return dict(code=t["code"], name=t["title"], description=t["desc"], view=t["view"], sql=sql, params=params, scope=None,
                audience=t["audience"])


# replaced by one report per territory (cmdtcode.py), 28-Dec-2026 (user): not filed any more; its table stays in the function catalog dashboard
RETIRED = ["navsheet-tcode"]
TABLES = [_table_report(t) for t in S.TABLES if t["code"] not in RETIRED]


# ---------------------------------------------------------------- datasets and dashboards
def _sn(key, display):
    t = S.BY_KEY[key]
    return t["snakes"][[c[0] for c in t["columns"]].index(display)]


_G = "Catalog"
DATASETS = [
    dict(code="navsheet_catalog", name="Retail navigation - function catalog",
         description="Every function on the navigation function sheets (ABP, Masters, T-Code, Maker/Checker, Reports, Gap reports and the "
                     "department sheets): by sheet, department, sub-department, owner, frequency and report status.",
         view="V_BI_NAVSHEET_CATALOG", sql="select * from %s.V_BI_NAVSHEET_CATALOG" % PULSE, snapshot_dim=None, scope=None, cache=1800,
         audience=S.HO, refresh="Snapshot of %s; reload to refresh." % S.SOURCE_FILE,
         dimensions=[
             D("sheet", "Sheet", "SHEET", group=_G), D("dept", "Department", "DEPT", group=_G), D("attribute", "Attribute / commandment", "ATTRIBUTE", group=_G),
             D("sub_dept", "Sub-department", "SUB_DEPT", group=_G), D("micro_function", "Micro function", "MICRO_FUNCTION", group=_G),
             D("owner", "Owner", "OWNER", group="Ownership"), D("co_owner", "Co-owner", "CO_OWNER", group="Ownership"),
             D("super_owner", "Super owner", "SUPER_OWNER", group="Ownership"), D("frq", "Frequency", "FRQ", group="Status"),
             D("report_status", "Report status", "REPORT_STATUS", group="Status"), D("release_date", "Release date", "RELEASE_DATE", "date", "Time")],
         measures=[
             M("functions", "Functions", "SHEET", agg="count", time_agg="sum"),
             M("sheets", "Sheets", "SHEET", agg="count_distinct", time_agg="sum"),
             M("sub_depts", "Sub-departments", "SUB_DEPT", agg="count_distinct", time_agg="sum"),
             M("owners", "Owners", "OWNER", agg="count_distinct", time_agg="sum")]),
    dict(code="navsheet_plan", name="Retail navigation - yes/no KRA plan",
         description="The yes/no KRA budget plan: planned executions and reviews by person, designation, month and KRA subject.",
         view="V_BI_NAVSHEET_YES_NO", sql="select * from %s.V_BI_NAVSHEET_YES_NO" % PULSE, snapshot_dim=None, scope=None, cache=1800,
         audience=S.PEOPLE, refresh="Snapshot of %s; reload to refresh." % S.SOURCE_FILE,
         dimensions=[
             D("month_name", "Month", "MONTH", group="Time"), D("weekday", "Day", "DAY", group="Time"), D("plan_date", "Date", "DATE", "date", "Time"),
             D("department", "Department", "DEPARTMENT", group="Person"), D("sub_department", "Sub-department", "SUB_DEPARTMENT", group="Person"),
             D("designation", "Designation", "DESIGNATION", group="Person"), D("name", "Name", "NAME", group="Person"),
             D("freq", "Frequency", "FREQ", group="Plan"), D("type", "Type", "TYPE", group="Plan"),
             D("kra_subject", "KRA BGT plan subject", "KRA_BGT_PLAN_SUBJECT", group="Plan")],
         measures=[
             M("plans", "Planned items", "SHEET_NAME", agg="count", time_agg="sum"),
             M("people", "People", "NAME", agg="count_distinct", time_agg="sum"),
             M("subjects", "KRA subjects", "KRA_BGT_PLAN_SUBJECT", agg="count_distinct", time_agg="sum"),
             M("days", "Plan days", "DATE", agg="count_distinct", time_agg="sum")]),
    dict(code="navsheet_project", name="Retail navigation - project tracker",
         description="The transformation project tracker: projects by type, priority, status, project manager, business owner and month.",
         view="V_BI_NAVSHEET_PROJECT", sql="select * from %s.V_BI_NAVSHEET_PROJECT" % PULSE, snapshot_dim=None, scope=None, cache=1800,
         audience=S.HO, refresh="Snapshot of %s; reload to refresh." % S.SOURCE_FILE,
         dimensions=[
             D("kind", "Type SAP / non-SAP", _sn("PROJECT", "TYPE SAP/NON-SAP"), group="Project"),
             D("priority", "Priority", _sn("PROJECT", "PRIO RITY"), group="Project"), D("level", "Priority level", _sn("PROJECT", "PRIORITY LEVEL"), group="Project"),
             D("proj_kind", "Project / task / SOP", _sn("PROJECT", "PROJ/ TASK/SOP"), group="Project"),
             D("project", "Project name", _sn("PROJECT", "PROJECT NAME"), group="Project"),
             D("curr_status", "Current status", _sn("PROJECT", "PROJ CURR. STATUS"), group="Status"),
             D("proj_status", "Project status", _sn("PROJECT", "PROJ STATUS"), group="Status"),
             D("assigned_by", "Assigned by", _sn("PROJECT", "ASSIGNED BY - NAME"), group="People"),
             D("business_owner", "Business owner", _sn("PROJECT", "BUSINESS OWNER"), group="People"),
             D("manager", "Project manager", _sn("PROJECT", "PROJ MANAGER"), group="People"),
             D("dev_lead", "Development lead", _sn("PROJECT", "DEVELOPMENT - FUNC-1"), group="People"),
             D("mth", "Month", _sn("PROJECT", "MTH"), group="Time"),
             D("assigned_date", "Assigned date", _sn("PROJECT", "ASSIGNED BY - DATE"), "date", "Time")],
         measures=[
             M("projects", "Projects", "SHEET_NAME", agg="count", time_agg="sum"),
             M("managers", "Project managers", _sn("PROJECT", "PROJ MANAGER"), agg="count_distinct", time_agg="sum"),
             M("owners", "Business owners", _sn("PROJECT", "BUSINESS OWNER"), agg="count_distinct", time_agg="sum")]),
]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [
    dict(name="Retail navigation — function catalog dashboard", category=CATEGORY, dataset="navsheet_catalog", audience=S.HO,
         report_code="navsheet-catalog-dashboard",
         description="The navigation function sheets at a glance: how many functions, sub-departments and owners there are, by sheet, "
                     "department, owner and frequency.",
         definition={"version": 1, "filters": [], "pages": [
             {"id": "p1", "name": "Overview", "slicers": [{"dim": "sheet"}, {"dim": "dept"}, {"dim": "frq"}, {"dim": "owner"}],
              "visuals": _kpis(("Functions", "functions"), ("Sheets", "sheets"), ("Sub-departments", "sub_depts"), ("Owners", "owners")) + [
                  V("c1", "column", "Functions by sheet", 0, 2, 7, 6, dims=["sheet"], measures=["functions"], sort={"by": "functions", "dir": "desc"}, limit=30),
                  V("b1", "bar", "Functions by frequency", 7, 2, 5, 6, dims=["frq"], measures=["functions"], sort={"by": "functions", "dir": "desc"}, limit=10),
                  V("t1", "table", "By sheet", 0, 8, 12, 7, dims=["sheet"], measures=["functions", "sub_depts", "owners"],
                    sort={"by": "functions", "dir": "desc"}, limit=50)]},
             {"id": "p2", "name": "Owners", "slicers": [{"dim": "sheet"}, {"dim": "dept"}, {"dim": "frq"}],
              "visuals": [
                  V("b1", "bar", "Top 15 owners by functions", 0, 0, 5, 9, dims=["owner"], measures=["functions"], sort={"by": "functions", "dir": "desc"}, limit=15),
                  V("t1", "table", "Owners", 5, 0, 7, 9, dims=["owner", "co_owner", "super_owner"], measures=["functions", "sub_depts"],
                    sort={"by": "functions", "dir": "desc"}, limit=500)]},
             {"id": "p3", "name": "Catalog", "slicers": [{"dim": "sheet"}, {"dim": "dept"}, {"dim": "frq"}, {"dim": "owner"}],
              "visuals": [
                  V("t1", "table", "Functions", 0, 0, 12, 16, dims=["sheet", "dept", "attribute", "sub_dept", "micro_function", "owner", "frq"],
                    measures=["functions"], sort={"by": "functions", "dir": "desc"}, limit=2500)]}]}),
    dict(name="Retail navigation — yes/no KRA plan dashboard", category=CATEGORY, dataset="navsheet_plan", audience=S.PEOPLE,
         report_code="navsheet-plan-dashboard",
         description="The yes/no KRA budget plan: planned executions and reviews by month, designation, person and KRA subject.",
         definition={"version": 1, "filters": [], "pages": [
             {"id": "p1", "name": "Overview", "slicers": [{"dim": "month_name"}, {"dim": "designation"}, {"dim": "name"}, {"dim": "type"}],
              "visuals": _kpis(("Planned items", "plans"), ("People", "people"), ("KRA subjects", "subjects"), ("Plan days", "days")) + [
                  V("c1", "column", "Planned items by month", 0, 2, 6, 6, dims=["month_name"], measures=["plans"], sort={"by": "plans", "dir": "desc"}, limit=12),
                  V("b1", "bar", "Planned items by designation", 6, 2, 6, 6, dims=["designation"], measures=["plans"], sort={"by": "plans", "dir": "desc"}, limit=15),
                  V("t1", "table", "By person", 0, 8, 12, 7, dims=["name", "designation", "type"], measures=["plans", "subjects", "days"],
                    sort={"by": "plans", "dir": "desc"}, limit=100)]},
             {"id": "p2", "name": "KRA subjects", "slicers": [{"dim": "month_name"}, {"dim": "designation"}, {"dim": "name"}, {"dim": "type"}],
              "visuals": [
                  V("t1", "table", "Planned items by KRA subject", 0, 0, 12, 14, dims=["kra_subject", "type"], measures=["plans", "people", "days"],
                    sort={"by": "plans", "dir": "desc"}, limit=500)]}]}),
    dict(name="Retail navigation — project tracker dashboard", category=CATEGORY, dataset="navsheet_project", audience=S.HO,
         report_code="navsheet-project-dashboard",
         description="The transformation project tracker: projects by status, priority, type, project manager and business owner.",
         definition={"version": 1, "filters": [], "pages": [
             {"id": "p1", "name": "Overview", "slicers": [{"dim": "kind"}, {"dim": "priority"}, {"dim": "curr_status"}, {"dim": "manager"}],
              "visuals": _kpis(("Projects", "projects"), ("Project managers", "managers"), ("Business owners", "owners")) + [
                  V("c1", "column", "Projects by status", 0, 2, 6, 6, dims=["curr_status"], measures=["projects"], sort={"by": "projects", "dir": "desc"}, limit=12),
                  V("b1", "bar", "Projects by project manager", 6, 2, 6, 6, dims=["manager"], measures=["projects"], sort={"by": "projects", "dir": "desc"}, limit=15),
                  V("t1", "table", "By type and priority", 0, 8, 12, 7, dims=["kind", "priority"], measures=["projects"],
                    sort={"by": "projects", "dir": "desc"}, limit=100)]},
             {"id": "p2", "name": "Projects", "slicers": [{"dim": "kind"}, {"dim": "priority"}, {"dim": "curr_status"}, {"dim": "manager"}, {"dim": "business_owner"}],
              "visuals": [
                  V("t1", "table", "Projects", 0, 0, 12, 16, dims=["project", "kind", "priority", "level", "curr_status", "manager", "business_owner", "assigned_by", "mth"],
                    measures=["projects"], sort={"by": "projects", "dir": "desc"}, limit=500)]}]}),
]

# the first version of this folder, replaced by the reports above
_OLD_TABLES = ["retailnav-catalog", "retailnav-kra-plan", "retailnav-owner"]
_OLD_REPORTS = _OLD_TABLES + ["retailnav-catalog-dashboard", "retailnav-kra-dashboard"]
_OLD_DATASETS = ["retailnav_catalog", "retailnav_kra"]


# An "HL" cell opens a V2Pulse report folder. A hidden helper column "_link" (not shown in the grid) carries each row's target; the viewer
# turns the HL cell into a link when the row has one. key -> (SQL condition on the view, folder name). Add a line here as each commandment gets
# its own report folder.
LINKS = {
    "NAVIGATION": [("COMMANDMENTS = 'ABP (ANNUAL BUSINESS PLAN)'", "ABP"),
                   ("COMMANDMENTS = 'MASTERS'", "MASTERS")],
    # ABP function wise: the plans that have report folders open their own folder; every other row opens ABP
    "ABP": [("MICRO_FUNCTION = 'ANNUAL MANPOWER COST'", "ANNUAL MANPOWER COST"),
            ("MICRO_FUNCTION = 'ANNUAL RENT PLAN'", "ANNUAL RENT PLAN"),
            ("MICRO_FUNCTION = 'ANNUAL SALES PLAN'", "ANNUAL SALES PLAN"),
            ("MICRO_FUNCTION = 'ANNUAL POWER & FUEL PLAN'", "ANNUAL POWER AND FUEL PLAN"),
            ("MICRO_FUNCTION = 'ANNUAL TRAVEL PLAN'", "ANNUAL TRAVEL PLAN"),
            ("1 = 1", "ABP")],
}


LINK_FOLDERS = {r[1] for rules in LINKS.values() for r in rules}   # folders the HL links point at: looked up wherever they are filed


def _with_link(sql, rules, tree):
    """rules = [(condition, folder_id)]: a hidden "_link" column that holds the first matching rule's folder address."""
    # no % in the URL (the query layer uses % for parameters), so the colon in the tree code is left as it is
    whens = " ".join("when %s then '/reports?tree=%s&folder=%s'" % (cond, tree, fid) for cond, fid in rules)
    return sql.replace("\nfrom ", ",\n       case %s end \"_link\"\nfrom " % whens, 1)


def _retire_old(cur):
    cur.execute("update rpt.report set status = 'deprecated' where code = any(%s) and status <> 'deprecated'", (RETIRED,))   # hidden in the library
    cur.execute("delete from nav.item i using rpt.report r where r.id = i.report_id and r.code = any(%s)", (RETIRED,))
    cur.execute("select id from rpt.report where code = any(%s)", (_OLD_REPORTS,))
    ids = [r["id"] for r in cur.fetchall()]
    if ids:
        cur.execute("delete from nav.item where report_id = any(%s)", (ids,))
        cur.execute("delete from rpt.report where id = any(%s)", (ids,))
    cur.execute("delete from bi.report where dataset_code = any(%s) and visibility = 'library'", (_OLD_DATASETS,))
    cur.execute("delete from bi.dataset d where d.code = any(%s) and not exists (select 1 from bi.report r where r.dataset_code = d.code)",
                (_OLD_DATASETS,))
    cur.execute("delete from data.query_def q where q.code = any(%s) and not exists (select 1 from rpt.report r where r.query_code = q.code)",
                (_OLD_TABLES,))


def _find_anywhere(cur, tree, name):
    """The folder called `name` wherever it is filed (a nested one is preferred over a top-level one)."""
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and lower(name) = lower(%s) and not is_archived"
                " order by (parent_id is null), created_at limit 1", (tree, name))
    return cur.fetchone()


def _folder(cur, tree, name, desc):
    f = _find_anywhere(cur, tree, name) if name in LINK_FOLDERS else None
    if not f:
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                    " and not is_archived", (tree, name))
        f = cur.fetchone()
    if f:
        return f["id"]
    fid = uuid.uuid4()
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports' and parent_id is null",
                (tree,))
    cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s)",
                (fid, tree, name, desc, "/%s/" % fid, cur.fetchone()["n"]))
    return fid


def seed(cur, rid):
    """Table reports, dashboard links and the Retail Operations > RETAIL NAVIGATION folder (replacing the first version)."""
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    _retire_old(cur)
    key_of = {t["code"]: t["key"] for t in S.TABLES}
    folders = {}
    for t in TABLES:
        sql = t["sql"]
        rules = LINKS.get(key_of[t["code"]])
        if rules:   # a target folder is created here if it does not exist yet, so every link always has an id
            for _cond, name in rules:
                if name not in folders:
                    folders[name] = _folder(cur, tree, name, "")
            sql = _with_link(sql, [(cond, folders[name]) for cond, name in rules], tree)
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',1800,100000) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column",
                    (t["code"], t["name"], sql, json.dumps(t["params"]), t["scope"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description",
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Retail navigation", "live"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["Retail navigation", "dashboard"]))
    fid = _folder(cur, tree, FOLDER, "The retail navigation sheet: every sheet as a report, with filters, and dashboards.")
    for n, code in enumerate([t["code"] for t in TABLES] + [r["report_code"] for r in REPORTS]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (fid, rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), fid, rpt, 10 * (n + 1)))
