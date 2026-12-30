"""MAKER CHECKER and T-CODE MASTER of Retail Support (30-Dec-2026, V64150): Reports > Retail Support > MAKER/CHECKER and > T_CODE.

The sheets MAKER - CHECKER - REVIEWER -Y&N and T-CODE MASTER of RETAIL_SUPPORT_FUNCTION_WISE_MOTHER_DASHBOARD_UPDATED (4).xlsx, the workbook of
HR MASTER (hrmaster.py), with the same 307 subjects in the same order.
- Maker checker: rs_makerchecker_rows.json. The sheet's columns with nothing in them (USER ID, USER ID OWNER, OWNER-EMP CD, USER TYPE) are left out.
- T-code master: every column the sheet shows is also in HR MASTER's rows, so it is read from there. The sheet's T-CODE column is hidden and empty.
- HL: the workbook links a \\\\retail report folder; here it opens the subject's report(s) in Pulse, exactly as MASTER does in HR MASTER (same links,
  same access): a report linked there shows here too.

Pages /rs-maker-checker and /rs-tcode-master, data /api/v1/rs-maker-checker and /api/v1/rs-tcode-master, table = cmdnav/grid.js."""
import json
import os

from fastapi import APIRouter, Depends

from ..iam.context import Ctx
from . import cmdnav, hrmaster

router = APIRouter(prefix="/api/v1")
VIEW = hrmaster.VIEW
TREE = hrmaster.TREE
with open(os.path.join(os.path.dirname(__file__), "rs_makerchecker_rows.json"), encoding="utf-8") as _fh:
    MC_ROWS = json.load(_fh)
MC_KEYS = ["sn", "dept", "sub", "func", "subject", "proc_no", "proc", "app", "released", "maker_cd", "maker", "co_cd", "co_owner", "super_cd", "super_owner"]

# (code, name, folder, page, description)
MC = ("rs-maker-checker", "MAKER CHECKER", "MAKER/CHECKER", "/rs-maker-checker",
      "Maker, co-owner and super owner of every Retail Support subject (maker checker sheet of the Retail Support mother dashboard), with the date the "
      "report was released; HL opens the subject's report in Pulse.")
TC = ("rs-tcode-master", "T-CODE MASTER", "T_CODE", "/rs-tcode-master",
      "Retail Support subjects by sub department and function (T-CODE MASTER sheet of the Retail Support mother dashboard); HL opens the subject's "
      "report in Pulse.")

# The columns of the pages (rsmctcode/*.js), for the Excel files: see cmdnav.XL_COLS
MC_XL = {"sn": ("", "S.NO", 7, "n"), "dept": ("", "DEPT", 10, "c"), "sub": ("", "SUB DEPARTMENT", 21, "c"), "func": ("", "MICRO FUNCTION", 27, "c"),
         "subject": ("", "SUBJECT", 60, "name"), "proc_no": ("", "PROCESS S.NO", 10, "c"), "proc": ("", "PROCESS NAME", 60, "t"),
         "app": ("", "APPLICATION NAME", 17, "c"), "links": ("", "HL", 10, "r"), "released": ("", "RELEASED", 13, "d"),
         "maker_cd": ("MAKER-1", "EMP CD", 10, "c"), "maker": ("MAKER-1", "EMP NAME", 19, "c"),
         "co_cd": ("CO-OWNER", "EMP CD", 10, "c"), "co_owner": ("CO-OWNER", "EMP NAME", 19, "c"),
         "super_cd": ("SUPER-OWNER", "EMP CD", 10, "c"), "super_owner": ("SUPER-OWNER", "EMP NAME", 19, "c")}
TC_XL = {"sn": ("", "S.NO", 7, "n"), "rpt_no": ("", "DEPT SR NO.", 9, "c"), "dept": ("", "DEPT", 17, "c"), "sub": ("", "SUB DEPARTMENT", 21, "c"),
         "func": ("", "FUNCTION", 27, "c"), "proc_no": ("", "PROCESS S.NO", 10, "c"), "subject": ("", "SUBJECT", 73, "name"), "links": ("", "HL", 10, "r")}


@router.get("/rs-maker-checker")
def maker_checker(ctx: Ctx = Depends(VIEW)):
    links = {r["subject"]: r["links"] for r in hrmaster.sheet_rows(ctx)["rows"]}   # 403 without the Retail Support tree
    return {"sheet": MC[1], "sheets": [MC[1]], "title": "RETAIL SUPPORT", "rows": [dict(zip(MC_KEYS, r), links=links.get(r[4], [])) for r in MC_ROWS]}


@router.get("/rs-tcode-master")
def tcode_master(ctx: Ctx = Depends(VIEW)):
    keep = ("sn", "rpt_no", "dept", "sub", "func", "subject", "links")
    return {"sheet": TC[1], "sheets": [TC[1]], "title": "RETAIL SUPPORT",
            "rows": [dict({k: r[k] for k in keep}, proc_no=r["rpt_no"]) for r in hrmaster.sheet_rows(ctx)["rows"]]}   # DEPT SR NO. = PROCESS S.NO in the sheet


@router.get("/rs-maker-checker/export")
def maker_checker_export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(maker_checker(ctx), rows, cols, MC_XL, "RETAIL_SUPPORT")


@router.get("/rs-tcode-master/export")
def tcode_master_export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    return cmdnav.export_file(tcode_master(ctx), rows, cols, TC_XL, "RETAIL_SUPPORT")


def seed(cur):
    """The two reports in their folders (idempotent; one filed elsewhere in the tree by a user stays there)."""
    for code, name, folder, page, desc in (MC, TC):
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department','HR','Data Platform','link',%s,%s,'report_detail') on conflict (code) do nothing",
                    (code, name, desc, page, ["RETAIL SUPPORT", "MASTER", name]))
        cur.execute("select id from rpt.report where code = %s", (code,))
        rid = cur.fetchone()["id"]
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = %s and not is_archived"
                    " order by created_at limit 1", (TREE, folder))
        f = cur.fetchone()
        if not f:
            continue
        cur.execute("select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.tree = %s and not g.is_archived and i.report_id = %s", (TREE, rid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], rid))
