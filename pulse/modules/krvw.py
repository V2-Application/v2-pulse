"""SCM > RDC-OPS > 10 COMMANDMENTS > YES/NO: NEW-KARMA REVIEW-RPT as it is (/karma-review-report), 14-Dec-2026.

User (Rohit Singh, V55619): "make this report as it is" in that folder, "same format and colour combination", data "daily sync with
snowflake at 8 am ist"; "only build yes-no report, don't change any report". So this is a new pack of its own - no existing pack,
page or folder logic is changed.

  Layout   krvw_spec.json (tools/krvw/build_krvw_spec.py, from the workbook): the three sheets HO-DEPT-SUMMARY, Employee Report and
           Detailed Report with the workbook's headings, grouped headers, header fills and hidden columns.
  Data     PULSE.KRVW_SUMMARY / KRVW_EMP / KRVW_DETAIL (+ dated _H copies, KRVW_META), built by PULSE.SP_KRVW_BUILD from
           PULSE.V_BI_KARMA_REVIEW (the workbook's employee list) and PULSE.KYND_DETAIL, task PULSE.TASK_KRVW_DAILY at 07:15 IST.
           deploy/krvw_build.sql.
  Page     the shared Excel-style page (pulse/sopchk/app.js, sopchk.Pack): filters, sort, search, hidden columns, date picker,
           CSV and .xlsx export.

The folder's name holds a "/" ("YES/NO"), which sopchk.Pack.seed reads as a path separator, so this pack places its links itself
(seed below), walking the folder names one by one."""
from . import sopchk

FOLDER = ("RDC-OPS", "10 COMMANDMENTS", "YES/NO")   # under the SCM (WAREHOUSE) report tree

KRVW = sopchk.Pack("krvw", "/api/v1/karma-review-report", "/karma-review-report", "krvw_spec.json", {}, [], "Karma Review",
                   tree="WAREHOUSE")
router = KRVW.router


def seed(cur):
    """One link report per sheet in SCM > RDC-OPS > 10 COMMANDMENTS > YES/NO, matrix One liner / Detailed (idempotent).
    The folder must exist already (it is not created)."""
    tree, f = "dept:" + KRVW.tree, None
    for part in FOLDER:
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                    " and lower(name) = lower(%s) and not is_archived order by created_at limit 1", (tree, f["id"] if f else None, part))
        f = cur.fetchone()
        if not f:
            return
    for n, s in enumerate(KRVW.spec["sheets"]):
        code = "krvw-%s" % s["key"].lower()
        matrix = "report_" + ("one" if s["kind"] == "one" else "detail")
        desc = "%s sheet of NEW-KARMA REVIEW-RPT, same columns, headings and colours as the Excel; %s." % (s["sheet"], KRVW.spec["source"])
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update"
                    " set name = excluded.name, description = excluded.description, url = excluded.url, matrix = excluded.matrix returning id",
                    (code, s["title"], desc, KRVW.owner, "%s?sheet=%s" % (KRVW.page, s["key"]), [KRVW.tag, "Excel"], matrix))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], rpt, 100 + n))

