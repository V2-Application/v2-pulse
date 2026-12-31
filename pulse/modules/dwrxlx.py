"""Planning > SALE PLAN > DAY-WISE RXL TD-MTD SALES SUMMARY (/day-wise-rxl-td-mtd-sales-summary): the planning team's workbook
DAY-WISE-RXL-TD-MTD-SALES-SUMMARY-<YYYY-MM-DD>-NEW.xlsb shown AS IS, one tab per sheet (13-Dec-2026, user: "show as is format layout",
"take it as separate or independent ... as is excel copy paste here with excel data do not join with any other table", "keep excel data
as is do not join from any table").

  Layout   dwrxlx_spec.json (tools/dwrxl/build_dwrxl_spec.py, from the workbook): per sheet its header rows (merged headings, fills),
           column number formats (decimals, %), the columns Excel hides (shown again with "Show hidden columns"), the summary rows on
           top (CO-LEVEL / MTD-OLD-ST / MTD-NEW-ST, TOT, GRD-TOT ...) and the first data row.
  Data     the values Excel last computed, uploaded on the page (Upload workbook, mis.admin, two steps: check, then confirm) into
           PULSE.DWRXLX_<KEY>_H (AS_OF = the report date in A1 of 01-DAY-WISE-TD-MTD-RXL, ROW_NO = the Excel row, C001 = TOTAL on
           the summary rows, C002.. = columns A..), header texts (dates in headings change daily) in DWRXLX_META_H.HDR. The views
           PULSE.DWRXLX_<KEY> / DWRXLX_META show the latest date; the date picker reads the dated copies. Nothing is computed or
           joined: what the file holds is what the page shows (errors such as #REF! included). deploy/pln_dwrxlx.sql.
  Page     the shared Excel-style page (pulse/sopchk/app.js, sopchk.Pack): filters, sort, search, hidden columns, freeze, CSV and
           .xlsx export. 01-DAY-WISE-TD-MTD-RXL opens filtered to the report date, as the workbook is saved."""
import datetime as dt
import io
import json
import re
import time

from fastapi import Depends, File, HTTPException, Request, UploadFile

from .. import audit
from ..iam.context import Ctx
from ..web import require
from . import sopchk

ADMIN = require("mis.admin")
MAX_BYTES = 60 * 1024 * 1024
CHUNK = 400
MAIN = "DAY"
ERRORS = {0x00: "#NULL!", 0x07: "#DIV/0!", 0x0F: "#VALUE!", 0x17: "#REF!", 0x1D: "#NAME?", 0x24: "#NUM!", 0x2A: "#N/A",
          0x2B: "#GETTING_DATA"}
EPOCH = dt.datetime(1899, 12, 30)


# ---- reading the workbook (the cached values, never the formulas)
def _grid(data, name, only=None, gap=None):
    """{sheet name: {excel row: {excel col: value}}}; .xlsb through pyxlsb, .xlsx through openpyxl. only = the sheets to read (others
    skipped); gap = stop a sheet after that many rows with no value (31-Dec-2026, PLANNING PROJECT TRACKER: formatting runs to row
    1,048,386 and a hidden sheet to column XDX)."""
    out = {}
    if name.lower().endswith(".xlsb"):
        from pyxlsb import open_workbook
        with open_workbook(io.BytesIO(data)) as wb:
            for sn in wb.sheets:
                if only and sn not in only:
                    continue
                g, last = out.setdefault(sn, {}), 0
                with wb.get_sheet(sn) as sh:
                    for row in sh.rows(sparse=True):
                        if not row:
                            continue
                        cells = {c.c + 1: c.v for c in row if c.v not in (None, "")}
                        if cells:
                            g[row[0].r + 1] = cells
                            last = row[0].r + 1
                        elif gap and row[0].r + 1 - last > gap:
                            break
    elif name.lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        for ws in wb.worksheets:
            if only and ws.title not in only:
                continue
            g, last = out.setdefault(ws.title, {}), 0
            for r, row in enumerate(ws.iter_rows(values_only=True), start=1):
                cells = {c: v for c, v in enumerate(row, start=1) if v not in (None, "")}
                if cells:
                    g[r] = cells
                    last = r
                elif gap and r - last > gap:
                    break
        wb.close()
    else:
        raise HTTPException(400, "Upload the workbook as .xlsb or .xlsx.")
    return out


def _err(v):
    """pyxlsb gives an error cell as '0x17'."""
    if isinstance(v, str) and re.fullmatch(r"0x[0-9a-f]{1,2}", v):
        return ERRORS.get(int(v, 16), "#ERR")
    return None


def _as_date(v):
    if isinstance(v, dt.datetime):
        return v
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 1 < v < 2958466:
        return EPOCH + dt.timedelta(days=float(v))
    return None


def _num(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    s = format(v, ".15g")
    return "0" if s in ("-0", "0") else s


def _cell(v, fmt):
    """A data cell as stored (text): numbers in full, dates (date columns) as YYYY-MM-DD, errors as Excel shows them."""
    if v is None or v == "":
        return None
    e = _err(v)
    if e:
        return e
    if isinstance(v, (dt.date, dt.datetime)):
        return _as_date(v).strftime("%Y-%m-%d") if fmt == "date" or not isinstance(v, dt.datetime) or not v.time() \
            else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, (int, float)):
        if fmt == "date" and not isinstance(v, bool):
            d = _as_date(v)
            return d.strftime("%Y-%m-%d") if d else _num(v)
        return _num(v)
    return str(v)


def _fmt_date(d, nf):
    """A heading date shown with its Excel number format (d-mmm-yy, dd-mm-yyyy, ddd ...); DD-Mon-YYYY when not a date format."""
    nf = re.sub(r'"[^"]*"|\[[^\]]*\]|\\', "", (nf or "").split(";")[0]).lower()
    if not re.search(r"[dmy]", nf) or re.search(r"[0#%]", nf):
        return d.strftime("%d-%b-%Y")
    out = ""
    for tok in re.findall(r"dddd|ddd|dd|d|mmmm|mmm|mm|m|yyyy|yy|[^dmy]+", nf):
        out += {"dddd": d.strftime("%A"), "ddd": d.strftime("%a"), "dd": "%02d" % d.day, "d": str(d.day), "mmmm": d.strftime("%B"),
                "mmm": d.strftime("%b"), "mm": "%02d" % d.month, "m": str(d.month), "yyyy": str(d.year), "yy": d.strftime("%y")}.get(tok, tok)
    return out


def _head(v, nf):
    """A heading cell's text: dates with their format, whole numbers without .0, errors as Excel shows them."""
    if v is None or v == "":
        return ""
    e = _err(v)
    if e:
        return e
    if nf or isinstance(v, (dt.date, dt.datetime)):
        d = _as_date(v)
        if d:
            return _fmt_date(d, nf)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (int, float)):
        return _num(v)
    return str(v).strip()


def _norm(t):
    """Heading text compared with the template: case, spaces and digits (dates in names) ignored."""
    return re.sub(r"\d", "9", re.sub(r"\s+", " ", str(t or "")).strip().upper())


def parse(data, name, spec):
    """(report date, {sheet key: [[group..., name] per column]}, {sheet key: [(ROW_NO, [C001..])]}) of an uploaded workbook, checked
    against the template layout: every sheet present, every column heading where the template has it (dates may differ)."""
    grid = _grid(data, name, {s["sheet"] for s in spec["sheets"]}, spec.get("stop_gap"))
    miss = [s["sheet"] for s in spec["sheets"] if s["sheet"] not in grid]
    if miss:
        raise HTTPException(400, "Upload rejected - this is not the %s workbook: sheet(s) %s missing. "
                                 "Nothing was loaded." % (spec.get("book", "DAY-WISE-RXL-TD-MTD-SALES-SUMMARY"), ", ".join(miss)))
    if spec.get("report_cell"):
        rs, rr, rc = spec["report_cell"]
        asof = _as_date(grid[rs].get(rr, {}).get(rc))
        if not asof:
            raise HTTPException(400, "Upload rejected - cell A1 of %s holds no report date. Nothing was loaded." % rs)
    else:   # a workbook with no report date in it (PLANNING PROJECT TRACKER): the day it is uploaded (IST), a 2nd upload replaces it
        asof = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    hdr, rows, bad = {}, {}, []
    for s in spec["sheets"]:
        g, cols = grid[s["sheet"]], s["columns"]
        heads = [None]
        for c in cols[1:]:
            hf = c.get("hf") or []
            texts = []
            for i, cell in enumerate(c.get("h") or []):
                texts.append(_head(g.get(cell[0], {}).get(cell[1]), hf[i] if i < len(hf) else None) if cell else "")
            if not texts:
                texts = [""]
            got = texts[-1]
            if _norm(got) != _norm(c["name"]) and not (hf and hf[-1]) and len(bad) < 15:
                bad.append('%s!%s: "%s" (template "%s")' % (s["sheet"], c["x"], got.replace("\n", " "), c["name"].replace("\n", " ")))
            heads.append([texts[:-1], got])
        hdr[s["key"]] = heads
        out, n = [], s["ncols"]
        for r in s["top_rows"]:
            cells = g.get(r, {})
            if any(cells.get(k) not in (None, "") for k in range(1, n + 1)):
                out.append((r, ["TOTAL"] + [_cell(cells.get(k), cols[k]["fmt"]) for k in range(1, n + 1)]))
        for r in sorted(x for x in g if x >= s["data_from"]):
            cells = g[r]
            vals = [_cell(cells.get(k), cols[k]["fmt"]) for k in range(1, n + 1)]
            if any(v is not None for v in vals):
                out.append((r, [None] + vals))
        rows[s["key"]] = out
    if bad:
        raise HTTPException(400, "Upload rejected - the column headings differ from the report's layout, so values would sit under the "
                                 "wrong columns. Nothing was loaded. " + "; ".join(bad))
    return asof.date(), hdr, rows


def write(spec, asof, hdr, rows, file_name, user):
    """Replace the report of that date in Snowflake (one transaction): every sheet's dated rows and the META row with the headings."""
    from ..data.snowflake import connect
    conn = connect(profile="pulse", tag={"module": "dwrxlx"})
    try:
        cur = conn.cursor()
        cur.execute("begin")
        try:
            for s in spec["sheets"]:
                t = "%s%s_H" % (sopchk.DB, s["table"])
                cols = [c["col"] for c in s["columns"]]
                cur.execute("delete from %s where AS_OF = %%s" % t, (asof.isoformat(),))
                sql = "insert into %s (AS_OF, ROW_NO, %s) values (%s)" % (t, ", ".join(cols), ", ".join(["%s"] * (len(cols) + 2)))
                data = [[asof.isoformat(), r] + v for r, v in rows[s["key"]]]
                for i in range(0, len(data), CHUNK):
                    cur.executemany(sql, data[i:i + CHUNK])
            mt = sopchk.DB + spec["meta_table"] + "_H"
            cur.execute("delete from %s where AS_OF = %%s" % mt, (asof.isoformat(),))
            cur.execute("insert into %s (AS_OF, MTD_FROM, MTD_DAYS, BUILT_AT, FILE_NAME, LOADED_BY, HDR) "
                        "values (%%s, %%s, %%s, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz, %%s, %%s, %%s)" % mt,
                        (asof.isoformat(), asof.replace(day=1).isoformat(), asof.day, file_name[:200], user,
                         json.dumps(hdr, ensure_ascii=False, separators=(",", ":"))))
            cur.execute("commit")
        except Exception:
            cur.execute("rollback")
            raise
        cur.execute("select to_varchar(max(AS_OF), 'YYYY-MM-DD'), count(*) from %s" % mt)
        latest, days = cur.fetchone()
        return latest, days
    finally:
        conn.close()


def loaded(spec, asof):
    """Is a report of that date already loaded (it would be replaced), and the latest date loaded."""
    from ..data.snowflake import connect
    conn = connect(profile="pulse", tag={"module": "dwrxlx"})
    try:
        cur = conn.cursor()
        cur.execute("select count_if(AS_OF = %%s), to_varchar(max(AS_OF), 'YYYY-MM-DD') from %s%s_H" % (sopchk.DB, spec["meta_table"]),
                    (asof.isoformat(),))
        n, latest = cur.fetchone()
        return bool(n), latest
    finally:
        conn.close()


class DwrxlPack(sopchk.Pack):
    """sopchk.Pack + the headings of each uploaded file, the report date filter, and the upload."""
    _ver = 0.0   # time of the last upload in this process: keys the gateway cache so the new file shows at once

    def _run(self, key, sql, binds, parts, max_rows, uid):
        return super()._run(key, sql, binds, list(parts) + [DwrxlPack._ver], max_rows, uid)

    def _meta(self, uid, d=None):
        try:
            return super()._meta(uid, d)
        except HTTPException as e:
            if d or e.status_code != 503:
                raise
            return {"title": "%s — no workbook uploaded yet" % self.tag}, "not loaded yet"

    def _hdr(self, d, uid):
        """(report date YYYY-MM-DD, {sheet key: headings}) of the latest upload or of date d."""
        sql = "select to_varchar(AS_OF, 'YYYY-MM-DD') D, HDR from %s%s%s" % (sopchk.DB, self.spec["meta_table"],
                                                                         "_H where AS_OF = %(asof)s" if d else "")
        names, raw = self._run("hdr", sql, {"asof": d} if d else {}, ["hdr", d or ""], 1, uid)
        if not raw:
            return "", {}
        mk = ("hdr", self.code, raw[0][0], DwrxlPack._ver)
        hit = sopchk.Pack._MEM.get(mk)
        if not hit:
            hit = sopchk.Pack._MEM[mk] = (time.time(), json.loads(raw[0][1] or "{}"))
        return raw[0][0], hit[1]

    def _columns(self, s, d, uid):
        """The sheet's columns with the headings of the uploaded file (the dates in them change every day)."""
        heads = self._hdr(d, uid)[1].get(s["key"])
        if not heads or len(heads) != len(s["columns"]):
            return s["columns"]
        out = []
        for c, h in zip(s["columns"], heads):
            if h:
                c = dict(c, groups=list(h[0]), name=h[1])
                if c.get("gbg") and len(c["gbg"]) != len(c["groups"]):
                    c.pop("gbg")
            out.append(c)
        return out

    def _extra(self, ctx, d):
        asof = self._hdr(d, ctx.user_id)[0]
        mk = self.spec.get("main", MAIN)
        main = self.by_key[mk]
        return {"upload": ctx.can("mis.admin"), "start": mk, "accept": ".xlsb,.xlsx",
                "f0": {mk: {str(main["dcol"]): [asof]}} if asof and "dcol" in main else {}}

    def _routes(self):
        super()._routes()

        @self.router.post("/upload")
        async def upload(request: Request, check: int = 0, file: UploadFile = File(...), ctx: Ctx = Depends(ADMIN)):
            """check=1: read the workbook and say what would be loaded (report date, rows per sheet, replaces a loaded date?).
            check=0: load it (the page asks for confirmation between the two)."""
            data = await file.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise HTTPException(413, "The file is larger than 60 MB.")
            name = file.filename or "upload.xlsb"
            from starlette.concurrency import run_in_threadpool
            out = await run_in_threadpool(self._upload, data, name, ctx, bool(check))
            if not check:
                DwrxlPack._ver = time.time()
                sopchk.Pack._MEM.clear()
                audit.action_now(ctx, self.spec.get("audit", "planning.dwrxl.upload"), "report", self.code,
                                 {"file": name, "as_of": out["as_of"], "rows": out["rows"]}, req=request)
            return out

    def _upload(self, data, name, ctx, check):
        asof, hdr, rows = parse(data, name, self.spec)
        counts = {s["sheet"]: len(rows[s["key"]]) for s in self.spec["sheets"]}
        if check:
            exists, latest = loaded(self.spec, asof)
            return {"check": True, "as_of": asof.isoformat(), "file": name, "rows": counts, "exists": exists, "latest": latest}
        latest, days = write(self.spec, asof, hdr, rows, name, getattr(ctx, "emp_code", None) or str(ctx.user_id))
        return {"ok": True, "as_of": asof.isoformat(), "file": name, "rows": counts, "latest": latest, "days": days,
                "message": "Loaded %s for report date %s (%s rows)." % (name, asof.strftime("%d-%b-%Y"), "{:,}".format(sum(counts.values())))}


try:
    DWRXLX = DwrxlPack("dwrxlx", "/api/v1/day-wise-rxl-td-mtd-sales-summary", "/day-wise-rxl-td-mtd-sales-summary", "dwrxlx_spec.json",
                       {"": "/SALE PLAN/DAY-WISE RXL TD-MTD SALES SUMMARY"}, [], "DAY-WISE RXL TD-MTD SALES SUMMARY",
                       tree="MERCH", new_folders=True, exclusive=True)
    router = DWRXLX.router
except FileNotFoundError:
    from fastapi import APIRouter
    DWRXLX, router = None, APIRouter()


def seed(cur):
    if DWRXLX:
        DWRXLX.seed(cur)
