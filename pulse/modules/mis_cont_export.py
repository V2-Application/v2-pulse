"""CONTRIBUTION REPORT export, as DFS does it (16-Dec-2026, V65022 / Mohit Kumar, user: "add export in both like you did in DFS").

DFS (sale-plan planning-service routes/akash/contReport.js /export, /export-options, /export-zip) downloads a level's latest
batch as .xlsx in the workbook's own layout: rows 1-3 the header rows (band / period / label, merged as the workbook, bold on
#E0E7FF with a thin border), then the rows at their Excel columns, each cell as DFS stores it - a number as a number in the
column's Excel number format (% as a fraction under 0%, dates as Excel days under dd-mmm-yy), text as text; top 3 rows and the
pin columns frozen. REF blocks the load left out are dropped and the rest close up, as DFS. A menu: All (one .zip, one .xlsx per
APP division and one per other segment), or one segment / APP division; a file holds at most 10 lakh rows (more = part files,
cut between stores). The screen's slicers, column filters and sort apply, as DFS's search / filters / sort do.

Here: the same, read from DFS's own table (AKS_BRONZE.CONT_REPORT_NAT / _ST) for the batch the report shows. The Store level's
All is ~12 lakh rows (~3 minutes), so a download is a JOB: POST <explorer prefix>/cont-export-start builds it in a thread
(state in a folder under the temp dir, so either API worker answers), GET /cont-export-job/<id> its progress (rows written),
GET /cont-export-file/<id> the file (a normal browser download, then the folder is removed). POST /cont-export-options = the
menu (rows per SEG x DIV). Routes on the two explorers pln-cont-nat-fit, pln-cont-st-fit. Undo: remove this file and its two
cont_export(...) calls in mis_pln_explorers.py, and P.contExport in stmj-explorer.js."""

import json
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from fastapi import Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import RowsReq
from .mis_row_access import only_full as _only_full
from .mis_var_explorer import IST

EXPORT = "mis.export"
PART_ROWS = 1_000_000                       # a file holds at most this many data rows (DFS PART_ROWS)
SPLIT_SEG = "APP"                           # the segment offered / zipped division by division (DFS SPLIT_SEG)
T_BATCH = "V2RETAIL.AKS_BRONZE.CONT_REPORT_BATCH"
NUM_RE = re.compile(r"^\s*-?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?\s*$", re.I)
JOBS = os.path.join(tempfile.gettempdir(), "pulse-cont-export")
MAX_RUNNING = 3                             # exports building at once on this server (each runs for up to a few minutes)
KEEP_S = 2 * 3600                           # a job's folder is removed after this (or once its file is downloaded)
_JOB_RE = re.compile(r"^[0-9a-f]{32}$")


from fastapi import Depends as _DepF   # noqa: E402
_Full = _DepF(_only_full)   # 30-Dec-2026: own SQL, cannot be limited to a person's stores / products


class ContExpReq(BaseModel):
    filters: dict = {}
    col_filters: list[dict] = []
    calcs: list[dict] = []
    sort: str | None = None
    desc: bool = False
    seg: str = ""
    div: str = ""
    zip: bool = False                       # All: one .xlsx per APP division / other segment, in one .zip


def _col_name(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _idx(col):
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return n - 1


_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def _x(v):
    return _BAD_XML.sub("", str(v)).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _fsafe(x):
    return re.sub(r"[^A-Za-z0-9_-]", "", str(x))


class _XlsxSheet:
    """A one-sheet .xlsx written as plain XML into the zip as the rows arrive (DFS utils/fastXlsxWriter, compactCells: a cell
    object per value is far too slow for ~30 crore cells; cells carry no address - an empty one is <c/> - so a file is ~1/4
    the size): bold header rows on #E0E7FF with a thin border, centred and wrapped; data cells Calibri 11 with the column's
    Excel number format; frozen header rows and pin columns; column widths; merges."""

    def __init__(self, path, name, widths, fmts, merges, freeze_rows=3, freeze_cols=0, hidden=()):
        self.path, self.name, self.widths, self.fmts, self.merges = path, name, widths, fmts, merges
        self.hidden = set(hidden)   # Excel columns (0-based) hidden in the sheet, as DFS's SIZE export (hidden: true)
        self.fr, self.fc = freeze_rows, freeze_cols

    def _styles(self):
        nf = "".join(f'<numFmt numFmtId="{164 + i}" formatCode="{_x(f)}"/>' for i, f in enumerate(self.fmts))
        xf = "".join(f'<xf numFmtId="{164 + i}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                     for i in range(len(self.fmts)))
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                + (f'<numFmts count="{len(self.fmts)}">{nf}</numFmts>' if self.fmts else "")
                + '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
                '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
                '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
                '<fill><patternFill patternType="solid"><fgColor rgb="FFE0E7FF"/><bgColor indexed="64"/></patternFill></fill></fills>'
                '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>'
                '<border><left style="thin"><color indexed="64"/></left><right style="thin"><color indexed="64"/></right>'
                '<top style="thin"><color indexed="64"/></top><bottom style="thin"><color indexed="64"/></bottom><diagonal/></border></borders>'
                '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                f'<cellXfs count="{3 + len(self.fmts)}"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
                '<alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
                '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' + xf + '</cellXfs>'
                '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')

    def write(self, head_rows, idxs, style, as_num, cur, progress=None):
        width = len(self.widths)
        letters = [_col_name(i) for i in range(width)]
        slot = [-1] * width                                   # Excel column -> the query's column (-1 = a gap column)
        for j, i in enumerate(idxs):
            slot[i] = j
        last = max(idxs)
        slot = slot[:last + 1]
        sty = [f' s="{s}"' if s else "" for s in style]
        pre_n = [f"<c{s}><v>" for s in sty]
        pre_t = [f'<c{s} t="inlineStr"><is><t>' for s in sty]
        pre_tp = [f'<c{s} t="inlineStr"><is><t xml:space="preserve">' for s in sty]
        fr, fc = self.fr, self.fc
        pane = "bottomRight" if fr and fc else ("bottomLeft" if fr else "topRight")
        view = ('<sheetViews><sheetView workbookViewId="0">'
                + (f'<pane{f" xSplit={chr(34)}{fc}{chr(34)}" if fc else ""}{f" ySplit={chr(34)}{fr}{chr(34)}" if fr else ""}'
                   f' topLeftCell="{_col_name(fc)}{fr + 1}" activePane="{pane}" state="frozen"/><selection pane="{pane}"/>' if fr or fc else "")
                + '</sheetView></sheetViews>')
        cols = "<cols>" + "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"{" hidden=" + chr(34) + "1" + chr(34) if i in self.hidden else ""}/>' for i, w in enumerate(self.widths)) + "</cols>"
        n = 0
        rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        with zipfile.ZipFile(self.path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr("[Content_Types].xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       '<Default Extension="xml" ContentType="application/xml"/>'
                       '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                       '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                       '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
            z.writestr("_rels/.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            z.writestr("xl/workbook.xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                       f'xmlns:r="{rel}"><sheets><sheet name="{_x(self.name)}" sheetId="1" r:id="rId1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       f'<Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>'
                       f'<Relationship Id="rId2" Type="{rel}/styles" Target="styles.xml"/></Relationships>')
            z.writestr("xl/styles.xml", self._styles())
            with z.open("xl/worksheets/sheet1.xml", "w", force_zip64=True) as f:
                buf = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">', view, cols, "<sheetData>"]
                for r, hr in enumerate(head_rows, 1):
                    buf.append(f'<row r="{r}">' + "".join(
                        (f'<c r="{letters[i]}{r}" s="1" t="inlineStr"><is><t>{_x(v)}</t></is></c>' if v else f'<c r="{letters[i]}{r}" s="1"/>')
                        for i, v in enumerate(hr)) + "</row>")
                f.write("".join(buf).encode("utf-8"))
                match = NUM_RE.match
                bad = _BAD_XML.search
                while True:
                    chunk = cur.fetchmany(20000)
                    if not chunk:
                        break
                    out = []
                    for row in chunk:
                        cells = []
                        ap = cells.append
                        for j in slot:
                            v = row[j] if j >= 0 else None
                            if v is None or v == "":
                                ap("<c/>")
                            elif as_num[j] and match(v):
                                ap(pre_n[j] + v.strip() + "</v></c>")
                            else:
                                if "&" in v or "<" in v or ">" in v or bad(v):
                                    v = _x(v)
                                ap((pre_tp[j] if v[:1] == " " or v[-1:] == " " else pre_t[j]) + v + "</t></is></c>")
                        out.append("<row>" + "".join(cells) + "</row>")
                    f.write("".join(out).encode("utf-8"))
                    n += len(chunk)
                    if progress:
                        progress(len(chunk))
                tail = "</sheetData>"
                if self.merges:
                    tail += (f'<mergeCells count="{len(self.merges)}">' + "".join(
                        f'<mergeCell ref="{letters[c0]}{r0 + 1}:{letters[c1]}{r1 + 1}"/>' for r0, c0, r1, c1 in self.merges) + "</mergeCells>")
                f.write((tail + "</worksheet>").encode("utf-8"))
        return n


# ── jobs: one folder per download under JOBS, its state in status.json (either API worker reads it) ──
def _jpath(job, *rest):
    if not _JOB_RE.match(str(job or "")):
        raise HTTPException(404, "No such export.")
    return os.path.join(JOBS, job, *rest)


def _status(job):
    for k in range(5):
        try:
            with open(_jpath(job, "status.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            time.sleep(0.05)
    return None


def _save(job, st, must=False):
    """status.json, replaced whole. On Windows the replace fails while a status call has the file open: try again a few times;
    a progress update may be skipped (the next one comes in a moment), the final state (must) may not."""
    p = _jpath(job, "status.json")
    tmp = f"{p}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f)
    for k in range(40 if must else 5):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.05 * (k + 1) if must else 0.02)
    try:
        os.remove(tmp)
    except OSError:
        pass
    if must:
        raise PermissionError(f"could not save the export's state ({p})")


def _sweep():
    """Old job folders out; the number still building."""
    running = 0
    try:
        names = os.listdir(JOBS)
    except OSError:
        return 0
    for nm in names:
        d = os.path.join(JOBS, nm)
        try:
            age = time.time() - os.path.getmtime(d)
        except OSError:
            continue
        st = _status(nm) if _JOB_RE.match(nm) else None
        if age > KEEP_S or st is None and age > 600:
            shutil.rmtree(d, ignore_errors=True)
        elif st and st.get("state") == "running" and time.time() - st.get("touched", 0) < 300:
            running += 1
    return running


def cont_export(ex, L, level, lv, hier="FIT", sheet=None, table=None):
    """Adds the export routes to explorer `ex` (L = the DFS layout json, lv = {DFS key: view column} of the drill path; table =
    DFS's row table, CONT_REPORT_<level> unless given - SIZE has its own, CONT_REPORT_SZ_<level>)."""
    table = table or f"V2RETAIL.AKS_BRONZE.CONT_REPORT_{level}"
    sheet = sheet or f"{level}-{hier}"
    seg_col = next(k for k in lv if lv[k] == "SEG")
    div_col = next(k for k in lv if lv[k] == "DIV")
    store_col = next((k for k in lv if lv[k] == "ST_CD"), None)
    back = {v: k for k, v in lv.items()}            # view column -> DFS key (a drill column's sort)
    keys_all = {c["key"] for c in L["columns"]}
    for c in L["columns"]:
        c.setdefault("idx", _idx(c["col"]))

    def batch():
        _n, rows = ex.read(f"SELECT BATCH_ID, TO_VARCHAR(HEAD), ACTIVE_BLOCKS FROM {T_BATCH} WHERE REPORT_LEVEL = %s AND STATUS = 'LOADED'"
                           " AND COALESCE(HIERARCHY, 'FIT') = %s ORDER BY BATCH_ID DESC LIMIT 1", [level, hier])
        if not rows:
            raise HTTPException(404, f"Nothing loaded yet in DFS for the {sheet} report.")
        bid, head, blocks = rows[0]
        head = json.loads(head) if head else None
        bl = None
        if blocks:
            a = [int(x) for x in str(blocks).split(",") if x.strip().isdigit() and 0 <= int(x) < 9]
            bl = {i + 1 for i in a} if a and len(a) < 9 else None
        return int(bid), head, bl

    def view_cols(blocks):
        """DFS viewOf: only the loaded REF blocks' columns, renumbered left to right."""
        cols = [dict(c) for c in L["columns"]]
        return cols if not blocks else [dict(c, idx=i) for i, c in enumerate(x for x in cols if not x["block"] or x["block"] in blocks)]

    def periods(head):
        """DFS headersFor: a REF block's period name = the load's HEAD at the block's first column (else the layout's)."""
        out, start = {}, 0
        cols = L["columns"]
        for i, c in enumerate(cols):
            if i == 0 or not c["sub"] or c["block"] != cols[i - 1]["block"] or c["idx"] != cols[i - 1]["idx"] + 1:
                start = i
            if c["sub"]:
                h = head[start] if head and start < len(head) and isinstance(head[start], list) and len(head[start]) > 1 else None
                out[c["key"]] = (h[1] if h and h[1] else c["sub"])
        return out

    def header_block(cols, sub_of):
        """DFS headerBlock: 3 header rows at the columns' positions and their merges."""
        width = cols[-1]["idx"] + 1
        rows = [[""] * width for _ in range(3)]
        merges = []

        def run_end(i, same):
            e = i
            while e + 1 < len(cols) and cols[e + 1]["idx"] == cols[e]["idx"] + 1 and same(cols[e + 1], cols[i]):
                e += 1
            return e
        for i, c in enumerate(cols):
            if c["band"] and (i == 0 or cols[i - 1]["band"] != c["band"] or cols[i - 1]["idx"] != c["idx"] - 1):
                e = run_end(i, lambda a, b: a["band"] == b["band"])
                rows[0][c["idx"]] = c["band"]
                if e > i:
                    merges.append((0, c["idx"], 0, cols[e]["idx"]))
            if c["sub"]:
                if i == 0 or cols[i - 1]["block"] != c["block"]:
                    e = run_end(i, lambda a, b: a["block"] == b["block"])
                    rows[1][c["idx"]] = sub_of.get(c["key"]) or c["sub"]
                    if e > i:
                        merges.append((1, c["idx"], 1, cols[e]["idx"]))
                rows[2][c["idx"]] = c["label"]
            elif c.get("labelRow") == 0:
                rows[0][c["idx"]] = c["label"]
                merges.append((0, c["idx"], 2, c["idx"]))
            elif c["label"]:
                rows[1][c["idx"]] = c["label"]
                merges.append((1, c["idx"], 2, c["idx"]))
        return rows, merges, width

    def where_for(req, bid, seg, div):
        """The batch, the screen's slicers / column filters (the explorer's own rows query, by SRC_ROW), the seg / div choice."""
        conds, params = [f"t.BATCH_ID = {int(bid)}"], []
        if req.filters or req.col_filters:
            m = ex._ready()
            _dims, _keys, inner, ow, _order, p = ex._rows_sql(RowsReq(filters=req.filters, col_filters=req.col_filters, calcs=req.calcs), m)
            conds.append(f"t.SRC_ROW IN (SELECT SRC_ROW FROM ({inner}){ow})")
            params += p
        for col, val in ((seg_col, seg), (div_col, div)):
            if val == "(blank)":
                conds.append(f"COALESCE(TRIM(t.{col}), '') = ''")
            elif val:
                conds.append(f"UPPER(TRIM(t.{col})) = UPPER(%s)")
                params.append(val)
        return " WHERE " + " AND ".join(conds), params

    def order_for(req):
        """DFS: the sorted column (number first, then text), then the row; no sort = DFS's own row order."""
        s = str(req.sort or "")
        k = s[3:] if s.startswith("G__") else back.get(s)
        if not k or k not in keys_all:
            return "t.SRC_ROW", False
        if k == store_col and not req.desc:
            return "t.SRC_ROW", False   # by store = DFS's own order (stores come in code order)
        d = "DESC" if req.desc else "ASC"
        return f"TRY_TO_DOUBLE(t.{k}) {d} NULLS LAST, t.{k} {d} NULLS LAST, t.SRC_ROW", True

    def parts_for(where, params, sorted_):
        """DFS exportParts: files of at most PART_ROWS; in DFS's order cut between two stores, sorted cut by position."""
        _n, r = ex.read(f"SELECT COUNT(*) FROM {table} t{where}", params)
        total = int(r[0][0] or 0)
        parts = max(1, -(-total // PART_ROWS))
        if parts == 1:
            return [("", total)]
        target = -(-total // parts)
        if sorted_ or not store_col:
            return [(f" LIMIT {target} OFFSET {k * target}", min(target, total - k * target)) for k in range(parts)]
        _n, sts = ex.read(f"SELECT MIN(t.SRC_ROW), MAX(t.SRC_ROW), COUNT(*) FROM {table} t{where} GROUP BY t.{store_col} ORDER BY 1", params)
        cuts = []
        for s, e, n in sts:
            if not cuts or (cuts[-1][2] >= target and len(cuts) < parts) or cuts[-1][2] + n > PART_ROWS:
                cuts.append([s, e, 0])
            cuts[-1][1] = e
            cuts[-1][2] += n
        return [(f" AND t.SRC_ROW BETWEEN {s} AND {e}", n) for s, e, n in cuts]

    def select_sql(cols, where, order, rng):
        sel = ", ".join(f"t.{c['key']}" for c in cols)
        return (f"SELECT {sel} FROM {table} t{where} ORDER BY {order}{rng}" if rng.startswith(" LIMIT")
                else f"SELECT {sel} FROM {table} t{where}{rng} ORDER BY {order}")

    def write_xlsx(path, cols, sub_of, sql, params, progress):
        """One report file (DFS writeReportXlsx): header rows, then the rows at their columns, as DFS stores them."""
        rows, merges, width = header_block(cols, sub_of)
        by_idx = {c["idx"]: c for c in cols}
        fmts = []
        for c in cols:
            if c["fmt"] and c["fmt"] not in fmts:
                fmts.append(c["fmt"])
        style = [(3 + fmts.index(c["fmt"])) if c["fmt"] else 0 for c in cols]   # cellXfs: 0 plain, 1 header, 2 spare, 3.. formats
        pins = [c["idx"] for c in cols if c["key"] in (L.get("pinCols") or [])]
        widths = [min(24, max(8, len(by_idx[i]["label"] or "") + 2)) if i in by_idx else 3 for i in range(width)]
        conn = ex.connect(compute=True)
        try:
            cur = conn.cursor()
            cur.execute(sql, params)
            return _XlsxSheet(path, sheet[:31], widths, fmts, merges, freeze_cols=(max(pins) + 1) if pins else 0,
                              hidden=[c["idx"] for c in cols if c.get("hidden")]).write(
                rows, [c["idx"] for c in cols], style, [bool(c["fmt"] or c["num"]) for c in cols], cur, progress)
        finally:
            conn.close()

    def groups_of(req, bid):
        where, params = where_for(req, bid, "", "")
        _n, rows = ex.read(f"SELECT UPPER(TRIM(t.{seg_col})), UPPER(TRIM(t.{div_col})), COUNT(*) FROM {table} t{where}"
                           " GROUP BY 1, 2 ORDER BY 1, 2", params)
        return [{"seg": s or "", "div": d or "", "rows": int(n)} for s, d, n in rows]

    def run_job(job, req, st):
        """The download's files (DFS /export, /export-zip) into the job folder; progress in status.json as rows are written."""
        d = _jpath(job)
        t0 = time.time()
        lock = threading.Lock()
        try:
            bid, head, blocks = batch()
            stamp = datetime.now(IST).strftime("%Y%m%d")
            stem = f"Contribution_Report_{sheet}"
            order, sorted_ = order_for(req)
            cols = view_cols(blocks)
            sub_of = periods(head)
            # the files: All = one per APP division and one per other segment; else the one choice (its parts)
            if req.zip:
                groups = []
                for g in groups_of(req, bid):
                    if g["seg"] == SPLIT_SEG:
                        groups.append((f"{SPLIT_SEG}_{_fsafe(g['div'] or 'BLANK')}", g["seg"], g["div"] or "(blank)"))
                    elif not any(x[1] == (g["seg"] or "(blank)") and x[2] == "" for x in groups):
                        groups.append((_fsafe(g["seg"] or "BLANK"), g["seg"] or "(blank)", ""))
            else:
                groups = [("_".join(_fsafe(x) for x in (req.seg, req.div) if x) or "ALL", req.seg, req.div)]
            jobs = []
            for name, seg, div in groups:
                where, params = where_for(req, bid, seg, div)
                parts = parts_for(where, params, sorted_)
                for k, (rng, n) in enumerate(parts, 1):
                    if n:
                        fn = f"{stem}_{name}_batch{bid}_{stamp}" + (f"_part{k}of{len(parts)}" if len(parts) > 1 else "") + ".xlsx"
                        jobs.append((n, fn, select_sql(cols, where, order, rng), params))
            if not jobs:
                raise HTTPException(404, "No rows for this choice.")
            st.update(rows_total=sum(j[0] for j in jobs), files=len(jobs), batch=bid, touched=time.time())
            _save(job, st)

            def prog(n):
                with lock:
                    st["rows_done"] = st.get("rows_done", 0) + n
                    st["touched"] = time.time()
                    _save(job, st)
            def one(j):
                write_xlsx(os.path.join(d, j[1]), cols, sub_of, j[2], j[3], prog)
                with lock:
                    st["files_done"] = st.get("files_done", 0) + 1
                    _save(job, st)
            # 2 files at a time, biggest first (DFS ZIP_PARALLEL): one's Snowflake read and compression run while the other formats
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(one, sorted(jobs, key=lambda j: -j[0])))
            if len(jobs) == 1 and not req.zip:
                st["name"] = jobs[0][1]
            else:   # All (or a choice over PART_ROWS in parts): one .zip; .xlsx are already compressed
                st["name"] = f"{stem}_{groups[0][0] if not req.zip else 'ALL'}_batch{bid}_{stamp}.zip"
                with zipfile.ZipFile(os.path.join(d, st["name"]), "w", zipfile.ZIP_STORED) as z:
                    for _n, fn, _s, _p in sorted(jobs, key=lambda j: j[1]):
                        z.write(os.path.join(d, fn), fn)
                        os.remove(os.path.join(d, fn))
            st.update(state="done", size=os.path.getsize(os.path.join(d, st["name"])), secs=round(time.time() - t0, 1), touched=time.time())
            _save(job, st, must=True)
            print(f"[cont-export] {sheet} {st['label']}: {st['rows_total']} rows, {len(jobs)} file(s), {st['size'] >> 20} MB"
                  f" in {st['secs']}s ({st['owner']})", flush=True)
        except Exception as e:  # noqa: BLE001 - the page shows it
            st.update(state="error", error=getattr(e, "detail", None) or f"{type(e).__name__}: {e}", touched=time.time())
            _save(job, st, must=True)
            print(f"[cont-export] {sheet} {st.get('label')} FAILED: {e!r}", flush=True)

    @ex.router.post("/cont-export-options", dependencies=[_Full])
    def options(req: ContExpReq, ctx: Ctx = Depends(require(EXPORT))):
        """What the Export menu offers (DFS /export-options): rows per SEG x DIV of the latest batch, filters applied."""
        bid, _h, _b = batch()
        return {"batchId": bid, "sheet": sheet, "partRows": PART_ROWS, "splitSeg": SPLIT_SEG, "groups": groups_of(req, bid)}

    @ex.router.post("/cont-export-start", dependencies=[_Full])
    def start(req: ContExpReq, ctx: Ctx = Depends(require(EXPORT))):
        """Starts building a download (All .zip, or one segment / APP division); poll cont-export-job, then get cont-export-file."""
        os.makedirs(JOBS, exist_ok=True)
        if _sweep() >= MAX_RUNNING:
            raise HTTPException(429, "Other exports are being built on the server right now - try again in a few minutes.")
        job = uuid.uuid4().hex
        os.makedirs(_jpath(job))
        label = "All" if req.zip else " · ".join(x for x in (req.seg, req.div) if x) or "All"
        st = {"state": "running", "owner": ctx.emp_code, "sheet": sheet, "label": label, "rows_done": 0, "rows_total": None,
              "files": None, "files_done": 0, "started": time.time(), "touched": time.time()}
        _save(job, st, must=True)
        threading.Thread(target=run_job, args=(job, req, st), daemon=True, name=f"cont-export-{job[:8]}").start()
        return {"job": job}

    def mine(job, ctx):
        st = _status(job)
        if not st or st.get("owner") != ctx.emp_code:
            raise HTTPException(404, "This export is no longer on the server - start it again.")
        if st.get("state") == "running" and time.time() - st.get("touched", 0) > 300:
            st.update(state="error", error="The server stopped building this export - start it again.")
        return st

    @ex.router.get("/cont-export-job/{job}")
    def job_status(job: str, ctx: Ctx = Depends(require(EXPORT))):
        st = mine(job, ctx)
        return {k: st.get(k) for k in ("state", "label", "sheet", "rows_done", "rows_total", "files", "files_done", "name", "size",
                                       "secs", "error", "started")} | {"now": time.time()}

    @ex.router.get("/cont-export-file/{job}")
    def job_file(job: str, ctx: Ctx = Depends(require(EXPORT))):
        st = mine(job, ctx)
        if st.get("state") != "done":
            raise HTTPException(409, "This export is not ready yet.")
        p = _jpath(job, st["name"])
        if not os.path.isfile(p):
            raise HTTPException(404, "This export is no longer on the server - start it again.")
        zipped = st["name"].endswith(".zip")
        return FileResponse(p, filename=st["name"], background=BackgroundTask(shutil.rmtree, _jpath(job), True),
                            media_type="application/zip" if zipped else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
