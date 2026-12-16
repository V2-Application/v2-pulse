"""B&M > TASK TRACKER: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) as it is (/task-tracker-ram-sir), 16-Dec-2026.

User: "TASK TRACKER- CURRENT STATUS REPORT-2026-12-15-ASSINGED BY RAM SIR, this report i want to made under B&M -> TASK TRACKER";
data live from the Karma app (user's choice, 16-Dec-2026) instead of the uploaded workbook. A new pack of its own - no existing
pack, page or folder logic is changed.

  Layout   bmtt_spec.json: the workbook's four sheets SUMMARY, DETAIL SHEET, DONE and EMP WISE SUMMARY with its headings, header
           fills and hidden columns; + TASK GAP (DEPT / EMP), the single gap report over ALL Karma tasks (user, 16-Dec-2026:
           overaging, pending, ageing > 7D, no completion in 7D, by dept and employee), filed as Gap one liner.
  Data     PULSE.BMTT_SUMMARY / BMTT_DETAIL / BMTT_DONE / BMTT_EMP (+ dated _H copies, BMTT_META), built by PULSE.SP_BMTT_BUILD from
           KARMA.TASKS_REPORT (tasks assigned by V00001), task PULSE.TASK_BMTT_DAILY at 07:15 IST. deploy/bmtt_build.sql has the
           workbook's formulas written out.
  Page     the shared Excel-style page (pulse/sopchk/app.js, sopchk.Pack): filters, sort, search, hidden columns, date picker,
           CSV and .xlsx export."""
import os

from . import sopchk

TREE = "dept:SOURCING"          # B&M department tree
FOLDER = ("TASK TRACKER",)      # top-level folder of that tree (not created here)

BMTT = sopchk.Pack("bmtt", "/api/v1/task-tracker-ram-sir", "/task-tracker-ram-sir", "bmtt_spec.json", {}, [],
                   "Task Tracker (Ram sir)", tree="SOURCING")
router = BMTT.router


def seed(cur):
    """Link reports in B&M > TASK TRACKER: DETAIL SHEET (Detailed; SUMMARY / DONE / EMP WISE are tabs of the same page, spec
    "link": false, and their old links are removed) and TASK GAP (Gap one liner).
    Idempotent; the folder must exist already (it is not created). Skipped on a local run against the live database
    (PULSE_SKIP_DEPLOY_FOLDERS=1, as seed.py), so the library gets the links only when the server has the page."""
    if os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") == "1":
        return
    f = None
    for part in FOLDER:
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                    " and lower(name) = lower(%s) and not is_archived order by created_at limit 1", (TREE, f["id"] if f else None, part))
        f = cur.fetchone()
        if not f:
            return
    for n, s in enumerate(BMTT.spec["sheets"]):
        code = "bmtt-%s" % s["key"].lower()
        if s.get("link") is False:   # user, 16-Dec-2026: only DETAIL SHEET (the other Ram sir sheets are its tabs) + the GAP report
            cur.execute("delete from nav.item where report_id in (select id from rpt.report where code = %s)", (code,))
            cur.execute("delete from rpt.report where code = %s", (code,))
            continue
        matrix = s.get("matrix") or "report_" + ("one" if s["kind"] == "one" else "detail")   # GAP: "gap_one"
        desc = "%s sheet of TASK TRACKER- CURRENT STATUS REPORT-ASSINGED BY RAM SIR, same columns, headings and colours as the Excel; %s." % (
            s["sheet"], BMTT.spec["source"])
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update"
                    " set name = excluded.name, description = excluded.description, url = excluded.url, matrix = excluded.matrix returning id",
                    (code, s["title"], desc, BMTT.owner, "%s?sheet=%s" % (BMTT.page, s["key"]), [BMTT.tag, "Excel"], matrix))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], rpt, 100 + n))
