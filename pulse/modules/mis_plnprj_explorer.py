"""Planning > PROJECT/TASK TRACKER > PLANNING - PROJECT TRACKER 2026-27 as an MIS Excel grid (/mis/pln-prj-tracker), 31-Dec-2026,
V65022 / Mohit Kumar.

User: "\\\\file\\0-V2\\04-DEPARTMENT\\04-PLANNING\\00-PLANNING\\16-PROJECT TRACKER has an excel PLANNING- PROJECT TRACKER- 2026-27,
make the exact same report under Planning -> Project/task tracker folder, inside this report there should be an excel uploader, the
excel is uploaded daily and it updates the data displayed below, format should be same", "only for PROJECTS -FINAL, not for SUMMARY",
then "do this in the same format like the earlier reports in planning (like in display)": the explorer page CURRENT MRST DISPLAY GAP
and the PLANOGRAM grids use (mis_plng_bom_explorer.py) - heading bands, frozen columns, Excel filter row, admin layout save, Excel
download - plus an Upload workbook button.

  Layout   plnprj_spec.json (tools/plnprj/build_plnprj_spec.py, from the workbook): the sheet's columns in order, the headings of its
           rows 4 / 5 (ASSIGNED BY > DATE / DEPT / NAME, ASSIGN TO > RESPONSIBLE / ACCOUNTABLE, BGT DATE / ACT DATE > ST / CL / TAT,
           REMARKS > DATE / COMMENT as bands; a heading without a band spans both header rows, as Excel's merged cells), the
           heading and cell fills / font colours / bold per column, widths, the columns Excel hides (M:O, hidden here too). The
           workbook's empty yellow spacer columns are left out - the page draws a yellow divider before the column after each.
  Data     PULSE.V_PLNPRJ_PRJ (snowflake/plnprj/v_plnprj_prj.sql): the latest upload of PULSE.PLNPRJ_PRJ_H (deploy/pln_plnprj.sql), one
           row per sheet row in the sheet's order (the example row 6 first), dates as Excel shows them (d-mmm), WORK % as 0%.
  Upload   POST <api>/upload (mis.admin; check=1 says what would load, the page asks, check=0 loads): the .xlsb as saved, or an
           .xlsx - read, checked against the layout and written by dwrxlx.parse / write (as DAY-WISE RXL). The workbook has no report
           date, so an upload is dated the day it is made (IST); a second upload the same day replaces it. Earlier days stay in
           PLNPRJ_PRJ_H.
  Library  Planning (MERCH) > PROJECT/TASK TRACKER, one card (seed() below, from sopchk.seed). The folder's name has a "/", so it is
           found by its exact name, never made here.
"""
import collections
import json
import logging
import os
import re
import time

from fastapi import Depends, File, HTTPException, Request, UploadFile

from .. import audit
from ..iam.context import Ctx
from ..web import require
from . import dwrxlx
from .mis_explorer_engine import Explorer, make_reader

log = logging.getLogger(__name__)

SCH = "V2RETAIL.PULSE"
SLUG, KEY, TITLE, STEM = "pln-prj-tracker", "plnprj", "PLANNING - PROJECT TRACKER 2026-27", "PLANNING_PROJECT_TRACKER"
VIEW = f"{SCH}.V_PLNPRJ_PRJ"
CODE, TREE, FOLDER = "plnprj-prj", "dept:MERCH", "PROJECT/TASK TRACKER"
MAX_BYTES = 60 * 1024 * 1024
SPEC = json.load(open(os.path.join(os.path.dirname(__file__), "plnprj_spec.json"), encoding="utf-8"))
SHEET = SPEC["sheets"][0]
NOTE = ("PLANNING - PROJECT TRACKER 2026-27: sheet PROJECTS -FINAL of the planning team's workbook, as uploaded (Upload workbook, "
        "MIS admin) - the latest upload, one grid row per sheet row in the sheet's order. Nothing is computed or joined.")


def _cols():
    """[(column id, heading, band or "", spec column)] in the sheet's order, the empty spacer columns left out; ids as in the view."""
    out = []
    for c in SHEET["columns"][1:]:
        name = re.sub(r"\s+", " ", c["name"]).strip()
        if not name:
            continue
        cid = c["x"] + "_" + re.sub(r"[^A-Z0-9]+", "_", " ".join(c["groups"] + [name]).upper()).strip("_")
        out.append((cid, name, (c["groups"] or [""])[-1], c))
    return out


COLS = _cols()
DIVIDERS = ["_d_" + cid for cid, _n, _b, c in COLS if c.get("sep")]   # the page's yellow dividers (stmj-explorer.js dividerBefore)
_CID = {c["x"]: cid for cid, _n, _b, c in COLS}


def _lv(*keys):
    return collections.OrderedDict((k, (lab, _CID[x], None)) for k, lab, x in keys)


LEVELS = _lv(("TYPE", "TYPE SAP/NON-SAP", "B"), ("PRIO", "PRIORITY", "C"), ("PLEVEL", "PRIORITY LEVEL", "D"), ("KIND", "PROJ/TASK/SOP", "F"),
             ("MACRO", "MACRO/MICRO", "I"), ("STATUS", "PROJ STATUS", "L"), ("BY", "ASSIGNED BY", "S"), ("OWNER", "OWNER -1", "T"),
             ("PM", "PROJ MANAGER", "U"), ("BO", "BUSINESS OWNER", "V"), ("PRJ", "PROJECT", "G"))


VIEW_REV = "v2"   # bump when snowflake/plnprj/v_plnprj_prj.sql changes: cached grids go stale with it (v2 = S.NO numbered 1, 2, 3 ...)


def _build():
    dims = [(cid, name) for cid, name, _b, _c in COLS]
    st = _CID["L"]
    meas = [{"id": "m_N", "col": "ROW_NO", "label": "ROWS", "kind": "measure", "fmt": "q", "qty": False, "sql": "COUNT(*)", "band": "",
             "shown": True}]
    cache = {"at": 0.0, "val": None}

    def catalogue():
        gl = [{"group": "ROWS", "cols": [{"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]} for m in meas]}]
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": sorted({c for c, _l in dims} | {"ROW_NO"})}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = read(f"SELECT (SELECT COUNT(*) FROM {VIEW}), TO_VARCHAR(AS_OF, 'YYYY-MM-DD'), TO_VARCHAR(BUILT_AT, 'YYYY-MM-DD HH24:MI'),"
                        f" FILE_NAME, LOADED_BY FROM {SCH}.PLNPRJ_META")
        n, asof, at, fname, by = rows[0] if rows else (0, None, None, None, None)
        ready = {"run_id": asof, "as_of": asof, "status": "OK", "started_at": at, "finished_at": at, "rows": int(n or 0),
                 "requested_by": by, "build_id": f"{asof}:{at}:{int(n or 0)}:{VIEW_REV}"} if asof else None
        notes = [NOTE] + (["Latest upload: %s on %s by %s." % (fname, at, by)] if asof else [])
        val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": catalogue() if ready else None, "notices": notes}
        cache.update(at=time.time(), val=val)
        return val

    read, connect = make_reader("mis-" + SLUG)
    exp = Explorer(
        key=KEY, prefix="/api/v1/mis/" + SLUG, name=TITLE, read=read, connect=connect, meta=meta,
        source=lambda ready, keys=None: f"(SELECT * FROM {VIEW})", source_label="PULSE.V_PLNPRJ_PRJ (uploaded workbook, latest day)",
        levels=LEVELS, presets={"store": ["TYPE", "STATUS", "PRJ"], "product": ["OWNER", "STATUS", "PRJ"]},
        cfg_table=f"{SCH}.{STEM}_CFG",   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        # SUM(IFF(..)) not COUNT_IF: the Detail grid reads a tile per row (SUM(x) -> x) and sums it over the page
        tile_sql={"T_N": f"SUM(IFF(TRY_TO_NUMBER({_CID['A']}) IS NOT NULL, 1, 0))", "T_WIP": f"SUM(IFF(UPPER(TRIM({st})) = 'WIP', 1, 0))",
                  "T_DONE": f"SUM(IFF(UPPER(TRIM({st})) = 'DONE', 1, 0))", "T_HIGH": f"SUM(IFF(UPPER(TRIM({_CID['C']})) = 'HIGH', 1, 0))"},
        grain=["ROW_NO"], first_dims=dims, unique_grain=True, detail_levels=[], level_order={k: "1" for k in LEVELS},
        search=[_CID[x] for x in ("G", "T", "U", "V", "L", "B")], rank_sql="COUNT(*)", sort_re=r"^$", file_stem=STEM)   # no sort picked: by ROW_NO, the page asks ascending = sheet order
    exp.upload_url = exp.prefix + "/upload"   # meta.can.upload (mis_explorer_engine) -> the page's Upload workbook button
    engine_config = exp.config

    def layout():
        order, groups, widths, hidden = [], [], {}, {"m_N": 1}
        for cid, _name, band, c in COLS:
            k = "_d_" + cid
            order.append(k)
            if band:   # a heading with a band (Excel's row 4 over row 5); without one it spans both header rows
                if groups and groups[-1]["name"] == band and groups[-1]["cols"][-1] == order[-2]:
                    groups[-1]["cols"].append(k)
                else:
                    groups.append({"name": band, "cols": [k]})
            if c.get("cw"):
                widths[k] = c["cw"]
            if c.get("xhide"):
                hidden[k] = 1
        return {"order": order + ["m_N"], "groups": groups, "widths": widths, "hidden": hidden, "frozen": {"_d_" + _CID["G"]: 1}}

    def formats():
        out = {}
        for cid, _name, _band, c in COLS:
            head = {"al": "c", "bg": c.get("bg") or "#C9C9C9", "fc": c.get("fg") or ("#203764" if (c.get("bg") or "").upper() == "#C9C9C9"
                    else "#000000"), "b": 1, "wr": 1}
            cell = {"bg": c.get("dbg") or "#FFFFFF", "fc": c.get("dfg") or "#000000", "al": "l"}
            if c.get("db"):
                cell["b"] = 1
            out["_d_" + cid] = {"head": head, "cell": cell}
        return out

    def config(refresh=False):
        """Until an admin saves a layout, the workbook's order, bands, widths and hidden columns are the layout (nothing written)."""
        v = engine_config(refresh)
        if not v.get("updated_by"):
            v = dict(v, layout=dict(layout(), **(v.get("layout") or {})))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    exp.config = config

    @exp.router.post("/upload")
    async def upload(request: Request, check: int = 0, file: UploadFile = File(...), ctx: Ctx = Depends(require("mis.admin"))):
        """check=1: read the workbook and say what would be loaded (upload date, rows, replaces today's copy?). check=0: load it
        (the page asks for confirmation between the two)."""
        data = await file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "The file is larger than 60 MB.")
        name = file.filename or "upload.xlsb"
        from starlette.concurrency import run_in_threadpool
        out = await run_in_threadpool(_upload, data, name, ctx, bool(check))
        if not check:
            cache.update(at=0.0, val=None)
            audit.action_now(ctx, SPEC["audit"], "report", CODE, {"file": name, "as_of": out["as_of"], "rows": out["rows"]}, req=request)
        return out

    return exp


def _upload(data, name, ctx, check):
    try:
        asof, hdr, rows = dwrxlx.parse(data, name, SPEC)
    except HTTPException:
        raise
    except Exception:   # a damaged file, a password-protected one, or another file renamed .xlsx / .xlsb
        log.warning("plnprj upload: %s could not be read", name, exc_info=True)
        raise HTTPException(400, "Upload rejected - \"%s\" could not be opened as an Excel workbook (damaged, password-protected, "
                                 "or not really .xlsb / .xlsx). Save it again from Excel and retry. Nothing was loaded." % name)
    # projects = rows with an S.NO (A) or a PROJECT NAME (G), as the grid lists them (V_PLNPRJ_PRJ); the empty spacer line under the
    # headings is still stored, but not counted
    counts = {s["sheet"]: sum(1 for _r, v in rows[s["key"]] if str(v[1] or "").strip() or str(v[7] or "").strip()) for s in SPEC["sheets"]}
    if not sum(counts.values()):
        raise HTTPException(400, "Upload rejected - sheet %s has no project rows under its headings. Nothing was loaded."
                                 % ", ".join(counts))
    if check:
        exists, latest = dwrxlx.loaded(SPEC, asof)
        return {"check": True, "as_of": asof.isoformat(), "file": name, "rows": counts, "exists": exists, "latest": latest}
    latest, days = dwrxlx.write(SPEC, asof, hdr, rows, name, getattr(ctx, "emp_code", None) or str(ctx.user_id))
    return {"ok": True, "as_of": asof.isoformat(), "file": name, "rows": counts, "latest": latest, "days": days,
            "message": "Loaded %s as the tracker of %s (%s rows)." % (name, asof.strftime("%d-%b-%Y"), "{:,}".format(sum(counts.values())))}


EXP = _build()
routers = [EXP.router]


def seed(cur):
    """The report's card in Planning > PROJECT/TASK TRACKER (idempotent; the folder is the planning team's, never made here)."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s, %s, %s, 'department', 'MERCH', 'Data Platform', 'link', %s, %s, 'report_detail')"
                " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url"
                " returning id", (CODE, TITLE, "Sheet PROJECTS -FINAL of the PLANNING- PROJECT TRACKER- 2026-27 workbook as an Excel grid "
                                  "(like CURRENT MRST): same columns, headings and colours; the workbook is uploaded on the page every day "
                                  "(Upload workbook, MIS admin).", "/mis/" + SLUG, ["planning", "project tracker", "Excel"]))
    rid = cur.fetchone()["id"]
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = %s and not is_archived"
                " order by created_at limit 1", (TREE, FOLDER))
    f = cur.fetchone()
    if not f:
        return
    cur.execute("select 1 from nav.item where report_id = %s", (rid,))
    if not cur.fetchone():   # filed once; moved or removed by hand later, it is left where it is
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s,"
                    " (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = %s))", (f["id"], rid, f["id"]))
