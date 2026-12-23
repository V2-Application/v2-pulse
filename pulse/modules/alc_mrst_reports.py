"""MR-ST-MJ-ALC-GAP-REPORT in the report library: the allocation team's gap-allocation workbook (DASHBOARD, DIV-SUMMARY,
01-ST-ONE-LINER CMD, 01-ST-ONE-LINER, 02-ST-MJ, 03-CO-MJ, 04-CO-ART), one table report per sheet, with the sheet's own
columns in the workbook's order and its own headings.

The rows are SILVER.ALC_MRST_<sheet>, read through PULSE.V_RPT_ALC_MRST_<sheet>. They are rebuilt from the latest ARS
allocation session after every ARS load (Projects\\alc-gap-report\\publish.py, called by the Allocation-Gap-Daily task
at 07:30 and 13:30 IST); 35 report dates are kept. The report date is the ARS session day minus one, as in the team's
file names.

They are filed in a "MR-ST-MJ-ALC-GAP-REPORT" sub-folder of the folder that holds the 22 allocation gap formats
(alc_gap_reports._folder). Like the other packs, a deploy refreshes the query definitions and files a report once."""
import json
import uuid

SUBFOLDER = "MR-ST-MJ-ALC-GAP-REPORT"
SUB_DESC = ("The allocation team's gap-allocation workbook (MR-ST-MJ-ALC-GAP-REPORT), sheet by sheet, from the latest ARS "
            "allocation run. Pick a report date for an earlier run.")


def P(label, type_="str", choices=None, default=None, max_len=60):
    p = {"type": type_, "label": label, "required": False, "max_len": max_len}
    if choices:
        p["choices"] = choices
    if default is not None:
        p["default"] = default
    return p


_DATE = {"report_date": P("Report date (blank = latest)", "date")}
_STORE = {"store": P("Store code", max_len=10)}
_HIER = {"segment": P("Segment", choices=["APP", "GM"]), "division": P("Division"),
         "major_category": P("Major category (contains)")}


def _w_hier(seg, div, mj):
    return ('(%%(segment)s is null or "%s" = %%(segment)s) and (%%(division)s is null or upper("%s") = upper(%%(division)s))'
            ' and (%%(major_category)s is null or "%s" ilike \'%%%%\' || %%(major_category)s || \'%%%%\')' % (seg, div, mj))


_W_STORE = '(%(store)s is null or ST_CD = upper(%(store)s))'

# code, sheet, view suffix, store-scoped, params, filters, order by
SHEETS = [
    ("alc-mrst-div-summary", "DIV-SUMMARY", "DIV_SUM", False, {}, [], '"SEG", "DIV"',
     "Budget vs allocation display and MBQ, store stock, fill rate, short and excess by segment x division, one block "
     "per season (S, A, PW, SSNL, HW, MW, OC)."),
    ("alc-mrst-st-cmd", "01-ST-ONE-LINER CMD", "ST_CMD", True, _STORE, [_W_STORE], '"ST-CD"',
     "One line per store: gandola, sale, stock break-up, DC pending, display, MBQ, allocation, hold, fill rate, short, "
     "excess, low/high fill-rate MJ counts and the store gap flags (CMD version)."),
    ("alc-mrst-st-one", "01-ST-ONE-LINER", "ST_ONE", True, _STORE, [_W_STORE], '"ST-CD"',
     "One line per store: gandola, sale, stock break-up, display, MBQ, allocation, hold, fill rate, short, excess and "
     "the store gap flags."),
    ("alc-mrst-st-mj", "02-ST-MJ", "ST_MJ", True, {**_STORE, **_HIER}, [_W_STORE, _w_hier("SEG", "DIV", "MJ")],
     '"ST-CD", "SEG", "DIV", "SUB DIV", "MJ"',
     "Store x major category (SEG APP and GM): the ARS grid with budget/allocation display, MBQ, stock before and after "
     "allocation, hold, fill rate, short, excess, MSA and the gap flags. Narrow by store or major category: the full "
     "sheet is about 250k rows."),
    ("alc-mrst-co-mj", "03-CO-MJ", "CO_MJ", False, _HIER, [_w_hier("SEG", "DIV", "MAJ-CAT")],
     '"SEG", "DIV", "SUB DIV", "MAJ-CAT"',
     "Company x major category: stores rolled up, plus RDC MSA, hold, GRT stock, option counts and the major-category "
     "gap flags."),
    ("alc-mrst-co-art", "04-CO-ART", "CO_ART", False,
     {**_HIER, "vendor": P("Vendor (contains)"), "gen_art": P("Gen article", max_len=20)},
     # vendor is matched on the merge vendor and the actual vendor name (column D, which the template heads "RDC")
     [_w_hier("SEG", "DIV", "MAJ CAT"),
      """(%(vendor)s is null or "MERG V-NM" ilike '%%' || %(vendor)s || '%%' or "ACT VND-NM" ilike '%%' || %(vendor)s || '%%')""",
      '(%(gen_art)s is null or "GEN-ART"::varchar = %(gen_art)s)'],
     '"SEG", "DIV", "SUB DIV", "MAJ CAT", "GEN-ART", "CLR"',
     "Generic article x colour at the RDCs: vendor and article attributes, aging, sale, store stock, DC stock, GRT, MSA "
     "before and after allocation, hold, size counts and the DO / aging / manual-allocation flags. Narrow by major "
     "category or article: the full sheet is about 260k rows."),
]


def _report(code, sheet, view, scoped, params, filters, order, desc):
    v = "V2RETAIL.PULSE.V_RPT_ALC_MRST_" + view
    where = ["{scope}" if scoped else "1=1",
             '"REPORT DATE" = coalesce(%%(report_date)s, (select max("REPORT DATE") from %s))' % v] + filters
    sql = "select * %sfrom %s\nwhere %s\norder by %s" % ("exclude (ST_CD) " if scoped else "", v, "\n  and ".join(where),
                                                      order)
    return dict(code=code, name="%s %s" % (SUBFOLDER, sheet), sql=sql, params={**_DATE, **params},
                scope="ST_CD" if scoped else None,
                description="%s Sheet %s of the gap-allocation workbook, live from the latest ARS allocation run "
                            "(report date = run day - 1)." % (desc, sheet))


REPORTS = [_report(*s) for s in SHEETS]


def _subfolder(cur, parent_id, tree):
    cur.execute("select id from nav.folder where section = 'reports' and parent_id = %s and lower(name) = lower(%s)"
                " and not is_archived", (parent_id, SUBFOLDER))
    f = cur.fetchone()
    if f:
        return f["id"]
    cur.execute("select path from nav.folder where id = %s", (parent_id,))
    path = cur.fetchone()["path"]
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values"
                " (%s,%s,%s,%s,%s,%s,(select coalesce(max(sort_order), 0) + 10 from nav.folder where parent_id = %s))",
                (fid, tree, parent_id, SUBFOLDER, SUB_DESC, "%s%s/" % (path, fid), parent_id))
    return fid


def seed(cur, rid):
    """Refresh the query definitions, make sure each report and dashboard link exists, and file each one in the
    sub-folder once. rid(r) gives a dashboard's fixed id."""
    from . import alc_gap_reports
    for r in REPORTS:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',1800,100000) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column",
                    (r["code"], r["name"], r["sql"], json.dumps(r["params"]), r["scope"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, tags)"
                    " values (%s,%s,%s,'department','MERCH','Data Platform','table',%s,%s) on conflict (code) do update"
                    " set description = excluded.description",
                    (r["code"], r["name"], r["description"], r["code"], ["Allocation", "live"]))
    # the three dashboards (alc_mrst_catalog) as links, filed first in the sub-folder
    from . import alc_mrst_catalog as cat
    links = [("alc-mrst-dashboard", cat.OVERVIEW), ("alc-mrst-position", cat.POSITION), ("alc-mrst-gap-rows", cat.GAP_ROWS)]
    for code, d in links:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                    " values (%s,%s,%s,'department','MERCH','Data Platform','link',%s,%s) on conflict (code) do update"
                    " set url = excluded.url",
                    (code, d["name"], d["description"], "/reports/dynamic/%s" % rid(d), ["Allocation", "dashboard"]))
    # 23-Dec-2026: filed anywhere (any tree) = left where it is - see alc_gap_reports.seed (folders moved to REPLENISHMENT)
    todo = []
    for r in [{"code": c} for c, _ in links] + REPORTS:
        cur.execute("select id from rpt.report where code = %s", (r["code"],))
        rep = cur.fetchone()["id"]
        if not alc_gap_reports.filed(cur, rep):
            todo.append(rep)
    if not todo:
        return
    parent, tree = alc_gap_reports._folder(cur)
    fid = _subfolder(cur, parent, tree)
    for rep in todo:
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,"
                    " (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = %s))", (fid, rep, fid))
