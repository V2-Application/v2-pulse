"""COMMANDANT NAVIGATION REPORT (28-Dec-2026): Retail Operations > HO > COMMANDANT NAVIGATION REPORT, two reports with one layout -
T1 and T2 - from the RETAIL_NAVIGATION SHEET-FINAL-DEC-2026 workbooks of the two territories.

Page /commandant-nav?sheet=T1|T2, data /api/v1/commandant-nav. The rows (commandment, owner, co-owner, super owner) are the workbooks'
navigation sheet, in cmdnav_sheets.json: change an owner there. The links are not the workbooks' (sheets and \\\\retail folders): HL opens
the commandment's folder in the library, the four REPORT / GAP REPORT cells list the reports Pulse has for it, read from the live library
tree on every call - a report filed later shows up with no change here. Gate: reports.view + the Retail Operations tree; a report the
caller may not see in the library is not listed."""
import io
import json
import os
import re
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import db
from ..config import settings
from ..iam.context import Ctx
from ..web import require
from . import reports as lib
from . import ro_layout as L

router = APIRouter(prefix="/api/v1/commandant-nav")
VIEW = require("reports.view")
TREE = L.TREE
PAGE = "/commandant-nav"
PLACE = ["HO", "COMMANDANT NAVIGATION REPORT"]
CELLS = ["report_one", "report_detail", "gap_one", "gap_detail"]

with open(os.path.join(os.path.dirname(__file__), "cmdnav_sheets.json"), encoding="utf-8") as _fh:
    SHEETS = json.load(_fh)

# a commandment whose folder has another name in the library
FOLDER_NAME = {"ST VISIT": "STORE VISIT"}
# reports of a commandment that are filed under another folder (report codes, ro_layout patterns)
EXTRA = {
    ("HO", "SOP"): ["sopchk-gap-%"],
    ("HO", "YES/NO"): ["yn-gap-%", "eyn-gap-%"],
    ("HO", "REPORT FORMAT"): ["lart-gap-%", "vvx-gap-%", "vvm-gap-%"],
    ("HO", "REVIEW SCORE CARD"): ["rocard-score-%", "rocard-mgrsc-%"],
    ("HO", "DE GROWTH STORES"): ["rxlgdg-%"],
    ("HO", "STORE VISIT"): ["rocard-cmv-%", "opsd-d-visit%"],
    ("STORE", "ST-HR-OPS"): ["hrd-gap-%"],
    ("FUNCTION", "ADMIN"): ["opsd-admin", "iadm-st"],
    ("FUNCTION", "FINANCE"): ["opsd-finance"],
    ("FUNCTION", "C ART REPORT REVIEW"): ["rocard-cart-%"],
    ("FUNCTION", "GRT"): ["rocard-grtbgt-%"],
}
# the library's own rule for a report without a fixed column (theme/overrides.js GAP_RE / ONE_RE)
_GAP = re.compile(r"(^|[^A-Z])GAPS?([^A-Z]|$)", re.I)
_ONE = re.compile(r"ONE[\s_-]*LINER|1[\s_-]*LINER|DASHBOARD|DSHBRD", re.I)


def column(matrix, title):
    if matrix in CELLS:
        return matrix
    return ("gap_" if _GAP.search(title or "") else "report_") + ("one" if _ONE.search(title or "") else "detail")


def _patterns(sub, name):
    """The report code patterns of a commandment: its LAYOUT folder and sub-folders, one list per folder, then EXTRA."""
    out = []

    def walk(node):
        out.append(node[1])
        for k in node[2]:
            walk(k)
    for top in L.LAYOUT:
        if top[0] == sub:
            for k in top[2]:
                if k[0] == name:
                    walk(k)
    return [p for p in out + [EXTRA.get((sub, name), [])] if p]


def build(sheet, folders, items, urls):
    """Rows of one sheet. folders / items: the library tree as the caller sees it (reports._load_tree); urls: link of each report code."""
    top = {f["name"].strip().upper(): f for f in reversed(folders) if not f["parent_id"]}
    path = {str(f["id"]): f["path"] for f in folders}
    rows = []
    for n, (sub, name, owner, co, sup) in enumerate(SHEETS[sheet]["rows"], 1):
        fname = FOLDER_NAME.get(name, name)
        parent = top.get(sub)
        f = next((x for x in folders if parent and x["parent_id"] == parent["id"] and x["name"].strip().upper() == fname), None)
        pats = _patterns(sub, fname)
        cells, seen = {c: [] for c in CELLS}, set()
        for i in items:
            code = (i.get("report") or {}).get("code")
            if code and code.startswith("cmdtcode-") and code != "cmdtcode-%s" % sheet.lower():
                continue   # the other territory's sheet
            here = f is not None and path[i["folder_id"]].startswith(f["path"])
            if not here and not (code and any(L._matches(p, code, None) is not None for p in pats)):
                continue
            url = urls.get(code) if code else i.get("url") or (i.get("portal") or {}).get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            cells[column((i.get("report") or {}).get("matrix") or i.get("matrix"), i["title"])].append({"name": i["title"], "url": url})
        rows.append({"sn": n, "dept": "RETAIL", "sub": sub, "name": name, "owner": owner, "co_owner": co, "super_owner": sup,
                     "folder": "/reports?tree=%s&folder=%s" % (TREE, f["id"]) if f else None, **cells})
    return rows


@router.get("")
def sheet_rows(sheet: str = "T1", ctx: Ctx = Depends(VIEW)):
    if sheet not in SHEETS:
        raise HTTPException(404, "No such sheet.")
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see the Retail Operations reports.")
    with db.tx() as cur:
        folders, items = lib._load_tree(cur, TREE, ctx)
        codes = [i["report"]["code"] for i in items if i.get("report")]
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", (codes,))
        urls = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    return {"sheet": sheet, "sheets": list(SHEETS), "title": SHEETS[sheet]["title"], "rows": build(sheet, folders, items, urls)}


# The columns of the page (cmdnav/app.js), for the Excel file: key -> (group heading, heading, width, kind as in cmdnav/grid.js)
XL_COLS = {"sn": ("", "S.NO.", 7, "n"), "dept": ("", "DEPT.", 9, "c"), "sub": ("", "SUB-DEPT", 13, "c"), "name": ("", "COMMANDMENTS", 38, "name"),
           "folder": ("", "HL", 7, "f"), "report_one": ("REPORT", "ONE LINER", 12, "r"), "report_detail": ("REPORT", "DETAIL", 12, "r"),
           "gap_one": ("GAP REPORT", "ONE LINER", 12, "r"), "gap_detail": ("GAP REPORT", "DETAIL", 12, "r"), "owner": ("", "OWNER", 26, "t"),
           "co_owner": ("", "CO-OWNER", 26, "t"), "super_owner": ("", "SUPER OWNER", 22, "t")}


def workbook(sheet, title, rows, cols, spec):
    """spec: the page's columns (XL_COLS). The rows and columns shown on the page. A cell with one report links to it; with several, to its lines in the LINKS sheet."""
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.hyperlink import Hyperlink
    base = settings().canonical_url.rstrip("/")
    side = Side(style="thin", color="C9D1DC")
    box, fill, bold = Border(side, side, side, side), PatternFill("solid", fgColor="E8EDF3"), Font(bold=True)
    link, mid = Font(color="2453D3", underline="single"), Alignment(horizontal="center", vertical="center")
    wb = openpyxl.Workbook()
    ws, ls = wb.active, wb.create_sheet("LINKS")
    ws.title = sheet

    def put(w, r, c, v, url=None, font=None, center=False):
        x = w.cell(r, c, v)
        if isinstance(v, str):
            x.data_type = "s"   # a name that starts with = stays text
        x.border = box
        if url and url.startswith("#"):
            x.hyperlink = Hyperlink(ref=x.coordinate, location=url[1:])
        elif url:
            x.hyperlink = base + url if url.startswith("/") else url
        if url or font:
            x.font = link if url else font
        if center:
            x.alignment = mid
        return x

    ws.cell(1, 1, "%s - %s" % (sheet, title)).font = Font(bold=True, size=14)
    for n, k in enumerate(cols, 1):
        group, head, width, _ = spec[k]
        put(ws, 2, n, group or None, font=bold, center=True).fill = fill
        put(ws, 3, n, head, font=bold, center=True).fill = fill
        ws.column_dimensions[get_column_letter(n)].width = width
    for g in dict.fromkeys(c[0] for c in spec.values() if c[0]):
        at = [n for n, k in enumerate(cols, 1) if spec[k][0] == g]
        if len(at) == 2:
            ws.merge_cells(start_row=2, end_row=2, start_column=at[0], end_column=at[1])
    main = next(k for k, c in spec.items() if c[3] == "name")
    for n, (h, width) in enumerate([(spec[main][1], 45), ("COLUMN", 26), ("REPORT", 70)], 1):
        put(ls, 1, n, h, font=bold).fill = fill
        ls.column_dimensions[get_column_letter(n)].width = width
    line = 2
    for y, r in enumerate(rows, 4):
        for n, k in enumerate(cols, 1):
            v, kind = r[k], spec[k][3]
            if kind == "f":
                put(ws, y, n, "HL" if v else "-", v, center=True)
            elif kind == "r":
                put(ws, y, n, "HL (%d)" % len(v) if len(v) > 1 else "HL" if v else "-",
                    "#LINKS!A%d" % line if len(v) > 1 else v[0]["url"] if v else None, center=True)
                for x in v:
                    put(ls, line, 1, r[main])
                    put(ls, line, 2, " - ".join(x for x in spec[k][:2] if x))
                    put(ls, line, 3, x["name"], x["url"])
                    line += 1
            else:
                if kind == "d" and re.fullmatch(r"\d{4}-\d\d-\d\d", v or ""):
                    v = date.fromisoformat(v)
                x = put(ws, y, n, v, font=bold if kind == "name" else None, center=kind in ("n", "c", "d"))
                if kind == "d":
                    x.number_format = "dd-mm-yyyy"
    ws.freeze_panes = ws.cell(4, cols.index(main) + 2 if main in cols else 1)
    ws.auto_filter.ref = "A3:%s%d" % (get_column_letter(len(cols)), 3 + len(rows))
    ls.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_file(data, rows, cols, spec, file):
    """The Excel answer. data: what the page's API gives, rows: S.NO.s in the order shown, cols: the columns shown; empty = all."""
    by = {str(r["sn"]): r for r in data["rows"]}
    want = [by[x] for x in dict.fromkeys(rows.split(",")) if x in by] if rows else data["rows"]
    keys = [k for k in spec if not cols or k in cols.split(",")]
    if not want or not keys:
        raise HTTPException(400, "Nothing to export.")
    return Response(workbook(data["sheet"], data["title"], want, keys, spec), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="%s_%s.xlsx"' % (data["sheet"], file)})


@router.get("/export")
def export(sheet: str = "T1", rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return export_file(sheet_rows(sheet, ctx), rows, cols, XL_COLS, "COMMANDANT_NAVIGATION_REPORT")


# The commandments of the two sheets that had no folder in the library: added empty (user, 28-Dec-2026). (parent, name, right after)
NEW_FOLDERS = [("HO", "STORE VISIT", None), ("HO", "EBIDTA", None), ("STORE", "ST-VISIT PLAN", "ST-INVENTORY-OPS")] + [
    ("NAVIGATION", "ZONE-%d NAVIGATION REPORT" % z, "ZONE-%d NAVIGATION REPORT" % (z - 1) if z > 1 else "") for z in range(1, 7)] + [
    ("NAVIGATION", "ZONE NAVIGATION REPORT", "ZONE-12 NAVIGATION REPORT"), ("NAVIGATION", "CLUSTER NAVIGATION REPORT", "ZONE NAVIGATION REPORT")]
MARKER = "cmdnav: folders of the T1 / T2 commandant sheets v1"   # nav.import.source_text: made once, so one a user removes stays removed


def add_folders(cur, user=None):
    """NEW_FOLDERS, once per database. Returns the names made. after: None = last, '' = first."""
    cur.execute("select pg_advisory_xact_lock(7140210)")   # ro_layout's lock
    cur.execute("select 1 from nav.import where tree = %s and source_text = %s", (TREE, MARKER))
    if cur.fetchone():
        return []
    made = []
    for parent, name, after in NEW_FOLDERS:
        p = L._at(cur, [parent])
        if not p:
            return made   # the layout is not in this database yet: ro_layout makes the folders with it
        if L._at(cur, [parent, name]):
            continue
        cur.execute("select id, name from nav.folder where parent_id = %s and not is_archived order by sort_order, lower(name)", (p["id"],))
        sibs = cur.fetchall()
        fid = uuid.uuid4()
        cur.execute("insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order, updated_by)"
                    " values (%s,%s,'reports',%s,%s,'',%s,0,%s)", (fid, TREE, p["id"], name, "%s%s/" % (p["path"], fid), user))
        ids = [s["id"] for s in sibs]
        at = 0 if after == "" else next((n + 1 for n, s in enumerate(sibs) if s["name"] == after), len(ids))
        ids.insert(at, fid)
        for n, x in enumerate(ids):
            cur.execute("update nav.folder set sort_order = %s where id = %s and sort_order <> %s", ((n + 1) * 10, x, (n + 1) * 10))
        made.append("%s > %s" % (parent, name))
    cur.execute("insert into nav.import (tree, mode, source_text, summary) values (%s, 'merge', %s, %s::jsonb)",
                (TREE, MARKER, json.dumps({"folders": made})))
    return made


def seed(cur):
    """The folders above and the two reports in HO > COMMANDANT NAVIGATION REPORT (idempotent)."""
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = 'RETAIL_OPS'")
    if not cur.fetchone():
        return
    add_folders(cur)
    f = L._at(cur, PLACE)
    for n, (sheet, s) in enumerate(SHEETS.items(), 1):
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department','RETAIL_OPS','Data Platform','link',%s,%s,'report_one') on conflict (code) do update"
                    " set name = excluded.name, description = excluded.description, url = excluded.url returning id",
                    ("cmdnav-%s" % sheet.lower(), "%s - COMMANDANT NAVIGATION REPORT" % sheet,
                     "%s: every commandment of %s with its owner, co-owner and super owner, and links to its folder, one liner, detail and "
                     "gap reports in Pulse." % (s["title"], sheet), "%s?sheet=%s" % (PAGE, sheet), ["NAVIGATION", "COMMANDANT", sheet]))
        rid = cur.fetchone()["id"]
        if not f:
            continue   # a new database: ro_layout makes the folder and files the reports by code
        cur.execute("delete from nav.item i using nav.folder g where g.id = i.folder_id and g.tree = %s and i.report_id = %s"
                    " and i.folder_id <> %s and i.updated_by is null", (TREE, rid, f["id"]))
        cur.execute("select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.tree = %s and not g.is_archived and i.report_id = %s", (TREE, rid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], rid, n * 10))
