"""ST-MJ GAP dashboard (19-Nov-2026, user: "in dfs we have developed st-mj gap ... now show in v2 pulse st-mj gap ...
design with same layout" as MRST-LINE-ITEM-WISE-DASHBOARD-REPORT.xlsx).

Of every budgeted store x maj-cat (CM_BGT_DISP_Q of the as-at month > 0), how many sit in each problem bucket:
  STR L-7D / L-30D          < 15 days / > 90 days
  GP-PSF ACH L-7D / L-30D   > 130% / < 70%     (ST-MJ GP PSF vs its floor's)
  Sale ACH Qty / Val        > 150% / < 70%     (MTD run-rate vs Plan Store Live budget)
  H/V TD-L7D / L7D-L30D     H, HH, V, VV, NA
Thresholds are strict, a blank value is in no bucket (it still counts in TTL-MJ), as DFS (/sf-stmj-gap).

THE NUMBERS ARE DFS'S OWN: mis_stmj_gap.sql is the very query DFS's gap build runs on its ST-MJ engine (taken from
Snowflake query history 19-Nov-2026), with the as-at day / month put in. One build per as-at day lands in
V2RETAIL.PULSE.STMJ_GAP_ROWS (~1.4 lakh rows, ~2 min); STMJ_GAP_META logs each build. Every view and click after that
is one GROUP BY on that table. The first open of a day builds it (as DFS does); the last KEEP_DAYS days are kept.
Verified 18-Nov-2026: 1,37,847 rows, 478 stores, STR L-7D 18,680 / 49,654 - equal to DFS.

API /api/v1/mis/stmj-gap/{params, build, summary, rows, export}.
"""
import io
import logging
import os
import threading
import time
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel

from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import make_reader
from .mis_var_explorer import IST, NOW_IST

log = logging.getLogger("pulse.stmj_gap")
VIEW, EXPORT, ADMIN = "mis.view", "mis.export", "mis.admin"
SCH = "V2RETAIL.PULSE"
T_ROWS, T_META = f"{SCH}.STMJ_GAP_ROWS", f"{SCH}.STMJ_GAP_META"
KEEP_DAYS = 10
STALE_MIN = 30          # a BUILDING row older than this stopped answering (app restarted mid-build)
ROW_LIMIT = 5000
with open(os.path.join(os.path.dirname(__file__), "mis_stmj_gap.sql"), encoding="utf-8") as _f:
    BUILD_SQL = _f.read()
_read, _connect = make_reader("mis-stmj-gap")
router = APIRouter(prefix="/api/v1/mis/stmj-gap-build", tags=["mis"])   # the explorer has /api/v1/mis/stmj-gap
_lock = threading.Lock()
_running = {"as_of": None}

DDL = [f"CREATE TABLE IF NOT EXISTS {T_ROWS} (AS_OF DATE, ST_CD VARCHAR, ST_NM VARCHAR, ZONE VARCHAR, REG VARCHAR, SEG VARCHAR,"
       " DIV VARCHAR, SUB_DIV VARCHAR, MAJ_CAT VARCHAR, BGT_DISP_Q NUMBER(18,4), STR_L7D FLOAT, STR_L30D FLOAT, PSF_L7D FLOAT,"
       " PSF_L30D FLOAT, ACH_Q FLOAT, ACH_V FLOAT, HV_TD_L7D VARCHAR, HV_L7D_L30D VARCHAR) CLUSTER BY (AS_OF)",
       f"CREATE TABLE IF NOT EXISTS {T_META} (AS_OF DATE, STATUS VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ,"
       " ROWS_N NUMBER, SECONDS NUMBER, ERROR VARCHAR, BY_WHO VARCHAR, QUERY_ID VARCHAR)"]

# ── the blocks (template order) ──
# key, template title, short label, column, buckets [(id, label, SQL condition)], kind
_HV = [("H", "H"), ("HH", "HH"), ("V", "V"), ("VV", "VV"), ("NA", "NA")]
BLOCKS = [
    ("STR7", "STR ( L-7D)", "STR L-7D", "STR_L7D", [("lo", "< 15-D", "STR_L7D < 15"), ("hi", "> 90-D", "STR_L7D > 90")], "pair"),
    ("STR30", "STR ( L-30D)", "STR L-30D", "STR_L30D", [("lo", "< 15-D", "STR_L30D < 15"), ("hi", "> 90-D", "STR_L30D > 90")], "pair"),
    ("PSF7", "SALES-PSF-ACH% ( L-7D)", "GP-PSF ACH L-7D", "PSF_L7D", [("hi", ">130%", "PSF_L7D > 130"), ("lo", "<70%", "PSF_L7D < 70")], "pair"),
    ("PSF30", "SALES-PSF-ACH% ( L-30D)", "GP-PSF ACH L-30D", "PSF_L30D", [("hi", ">130%", "PSF_L30D > 130"), ("lo", "<70%", "PSF_L30D < 70")], "pair"),
    ("ACHQ", "SALES ACH % (QTY)", "Sale ACH Qty", "ACH_Q", [("hi", ">150%", "ACH_Q > 150"), ("lo", "<70%", "ACH_Q < 70")], "pair"),
    ("ACHV", "SALES ACH % (VAL)", "Sale ACH Val", "ACH_V", [("hi", ">150%", "ACH_V > 150"), ("lo", "<70%", "ACH_V < 70")], "pair"),
    ("HV7", "SALE-PSF (H/V) TD-L7D", "H/V TD-L7D", "HV_TD_L7D", [(k, l, f"HV_TD_L7D = '{k}'") for k, l in _HV], "hv"),
    ("HV30", "SALE-PSF (H/V) L7D-L30D", "H/V L7D-L30D", "HV_L7D_L30D", [(k, l, f"HV_L7D_L30D = '{k}'") for k, l in _HV], "hv"),
]
BLOCK = {b[0]: b for b in BLOCKS}
# the template's 6 blocks: one Sale ACH and one H/V
DEFAULT_BLOCKS = ["STR7", "STR30", "PSF7", "PSF30", "ACHQ", "HV7"]
VIEWS = {"store": ["ST_CD", "ST_NM", "ZONE", "REG"], "category": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"],
         "division": ["SEG", "DIV"], "region": ["ZONE", "REG"], "zone": ["ZONE"]}
KEY_LABEL = {"ST_CD": "ST CD", "ST_NM": "ST NM", "ZONE": "ZONE", "REG": "REG", "SEG": "SEG", "DIV": "DIV",
             "SUB_DIV": "SUB-DIV", "MAJ_CAT": "MAJ-CAT"}
FILTERS = {"zone": "ZONE", "reg": "REG", "seg": "SEG", "div": "DIV"}
ROW_COLS = ["ST_CD", "ST_NM", "ZONE", "REG", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "BGT_DISP_Q", "STR_L7D", "STR_L30D",
            "PSF_L7D", "PSF_L30D", "ACH_Q", "ACH_V", "HV_TD_L7D", "HV_L7D_L30D"]
ROW_LABEL = ["ST CD", "ST NM", "ZONE", "REG", "SEG", "DIV", "SUB-DIV", "MAJ-CAT", "CM_BGT_DISP_Q", "AVG_STR_7D", "AVG_STR_30D",
             "7D-S-PSF-ACH", "30D-S-PSF-ACH", "MTD SALE ACH QTY%", "MTD SALE ACH VAL%", "H/V TD-L7D", "H/V L7D-L30D"]


def _sel():
    """COUNT columns: B_<block>_<bucket> for every bucket of every block."""
    out = ["COUNT(*) AS TTL"]
    for k, _t, _l, col, bks, _kind in BLOCKS:
        out.append(f'COUNT_IF({col} IS NULL) AS "N_{k}"')
        out += [f'COUNT_IF({cond}) AS "B_{k}_{bid}"' for bid, _bl, cond in bks]
    return ", ".join(out)


def _date(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except Exception:  # noqa: BLE001
        raise HTTPException(422, "Give the as-at date as YYYY-MM-DD.")


def _where(as_of, f):
    w, p = ["AS_OF = %s"], [as_of.isoformat()]
    for q, col in FILTERS.items():
        vals = [v for v in str(f.get(q) or "").split("|") if v != ""]
        if vals:
            w.append(f"NVL({col}, '') IN ({', '.join(['%s'] * len(vals))})")
            p += vals
    return " AND ".join(w), p


# ── build ──
def _latest_day(cur):
    cur.execute("SELECT MAX(DT) FROM V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK WHERE KPI IN ('0001','0006')"
                " AND DT >= DATEADD(day, -60, CURRENT_DATE())")
    return cur.fetchone()[0]


def _build(as_of: date, who: str):
    t0 = time.time()
    conn = _connect(compute=True)
    try:
        cur = conn.cursor()
        sql = BUILD_SQL.format(as_of=as_of.isoformat(), mstart=as_of.replace(day=1).isoformat(),
                               mid=f"{as_of.year}{as_of.month:02d}")
        cur.execute("BEGIN")
        cur.execute(f"DELETE FROM {T_ROWS} WHERE AS_OF = %s", (as_of.isoformat(),))
        cur.execute(sql)
        n = cur.rowcount
        qid = cur.sfqid
        cur.execute("COMMIT")
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_N = %s, SECONDS = %s, QUERY_ID = %s"
                    " WHERE AS_OF = %s AND STATUS = 'BUILDING'", (n, int(time.time() - t0), qid, as_of.isoformat()))
        # keep the newest KEEP_DAYS built days
        # 20-Nov-2026 (user: "only month required - MTD"): a month-end day is kept for good (a past month's MTD)
        cur.execute(f"DELETE FROM {T_ROWS} WHERE AS_OF <> LAST_DAY(AS_OF) AND AS_OF NOT IN (SELECT AS_OF FROM {T_META}"
                    f" WHERE STATUS = 'OK' GROUP BY AS_OF ORDER BY AS_OF DESC LIMIT {KEEP_DAYS})")
        log.info("ST-MJ gap built %s: %s rows in %ss by %s", as_of, n, int(time.time() - t0), who)
    except Exception as e:  # noqa: BLE001
        log.exception("ST-MJ gap build failed %s", as_of)
        try:
            cur = conn.cursor()
            cur.execute("ROLLBACK")
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', FINISHED_AT = {NOW_IST}, SECONDS = %s, ERROR = %s"
                        " WHERE AS_OF = %s AND STATUS = 'BUILDING'", (int(time.time() - t0), str(e)[:2000], as_of.isoformat()))
        except Exception:  # noqa: BLE001
            pass
    finally:
        _running["as_of"] = None
        _MC["val"] = None
        conn.close()


def _status(cur):
    """The newest META row per day, with stale BUILDING rows marked FAILED."""
    cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', ERROR = 'stopped answering (app restarted mid-build?)'"
                f" WHERE STATUS = 'BUILDING' AND DATEDIFF(minute, STARTED_AT, {NOW_IST}) > {STALE_MIN}")
    cur.execute(f"SELECT AS_OF, STATUS, TO_VARCHAR(STARTED_AT, 'YYYY-MM-DD HH24:MI:SS'), TO_VARCHAR(FINISHED_AT, 'YYYY-MM-DD HH24:MI:SS'),"
                f" ROWS_N, SECONDS, ERROR, DATEDIFF(second, STARTED_AT, {NOW_IST}) FROM {T_META}"
                " QUALIFY ROW_NUMBER() OVER (PARTITION BY AS_OF ORDER BY STARTED_AT DESC) = 1 ORDER BY AS_OF DESC LIMIT 40")
    return [{"as_of": r[0].isoformat(), "status": r[1], "started": r[2], "finished": r[3], "rows": r[4], "seconds": r[5],
             "error": r[6], "running_s": r[7]} for r in cur.fetchall()]


def _ensure(cur):
    for s in DDL:
        cur.execute(s)


@router.get("/params")
def params(ctx: Ctx = Depends(require(VIEW))):
    conn = _connect()
    try:
        cur = conn.cursor()
        _ensure(cur)
        latest = _latest_day(cur)
        days = _status(cur)
    finally:
        conn.close()
    return {"latest": latest.isoformat() if latest else None, "days": days,
            "blocks": [{"key": k, "title": t, "label": l, "kind": kind, "buckets": [{"id": b[0], "label": b[1]} for b in bks]}
                       for k, t, l, _c, bks, kind in BLOCKS],
            "defaultBlocks": DEFAULT_BLOCKS, "views": {k: [{"k": c, "label": KEY_LABEL[c]} for c in v] for k, v in VIEWS.items()},
            "canExport": ctx.can(EXPORT), "canRebuild": ctx.can(ADMIN)}


class BuildIn(BaseModel):
    as_of: str
    force: bool = False


def _start(as_of: date, who: str, force: bool = False) -> dict:
    """Start building `as_of` in the background unless it is built (and not forced) or another build is running."""
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            _ensure(cur)
            latest = _latest_day(cur)
            if latest and as_of > latest:
                raise HTTPException(422, f"Stock is loaded up to {latest.isoformat()} - pick that day or an earlier one.")
            st = _status(cur)
            busy = [d for d in st if d["status"] == "BUILDING"]
            if busy:
                return {"building": busy[0]["as_of"], "started": busy[0]["started"]}
            mine = [d for d in st if d["as_of"] == as_of.isoformat()]
            if mine and mine[0]["status"] == "OK" and not force:
                return {"built": as_of.isoformat()}
            cur.execute(f"INSERT INTO {T_META} (AS_OF, STATUS, STARTED_AT, BY_WHO) SELECT %s, 'BUILDING', {NOW_IST}, %s",
                        (as_of.isoformat(), who))
        finally:
            conn.close()
        _running["as_of"] = as_of.isoformat()
        threading.Thread(target=_build, args=(as_of, who), name="stmj-gap-build", daemon=True).start()
    return {"building": as_of.isoformat(), "started": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")}


@router.post("/build")
def build(body: BuildIn, ctx: Ctx = Depends(require(VIEW))):
    as_of = _date(body.as_of)
    if body.force and not ctx.can(ADMIN):
        raise HTTPException(403, "Only an MIS admin can rebuild a day that is already built.")
    return _start(as_of, str(ctx.emp_code), body.force)


def _summary(as_of, view, f):
    keys = VIEWS.get(view)
    if not keys:
        raise HTTPException(422, "Unknown view.")
    w, p = _where(as_of, f)
    names, rows = _read(f"SELECT {', '.join(keys)}, {_sel()} FROM {T_ROWS} WHERE {w} GROUP BY {', '.join(keys)}"
                        f" ORDER BY TTL DESC, {', '.join(keys)}", p)
    return names, rows


@router.get("/summary")
def summary(as_of: str, view: str = "store", zone: str = "", reg: str = "", seg: str = "", div: str = "",
            ctx: Ctx = Depends(require(VIEW))):
    d = _date(as_of)
    f = {"zone": zone, "reg": reg, "seg": seg, "div": div}
    names, rows = _summary(d, view, f)
    w, p = _where(d, {})
    _n, opts = _read(f"SELECT ARRAY_AGG(DISTINCT NVL(ZONE,'')), ARRAY_AGG(DISTINCT NVL(REG,'')), ARRAY_AGG(DISTINCT NVL(SEG,'')),"
                     f" ARRAY_AGG(DISTINCT NVL(DIV,'')), COUNT(DISTINCT ST_CD) FROM {T_ROWS} WHERE {w}", p)
    import json
    o = opts[0] if opts else [None] * 5
    lst = lambda v: sorted(json.loads(v) if isinstance(v, str) else (v or []))  # noqa: E731
    return {"as_of": d.isoformat(), "view": view, "columns": names, "rows": [list(r) for r in rows],
            "options": {"zone": lst(o[0]), "reg": lst(o[1]), "seg": lst(o[2]), "div": lst(o[3])}, "stores": o[4]}


@router.get("/rows")
def rows(as_of: str, view: str, key: str = "", block: str = "", bucket: str = "", zone: str = "", reg: str = "",
         seg: str = "", div: str = "", ctx: Ctx = Depends(require(VIEW))):
    """The store x maj-cat rows behind one number. key = the row's key values joined by '|' (empty = the TTL row)."""
    import json
    d = _date(as_of)
    keys = VIEWS.get(view)
    if not keys:
        raise HTTPException(422, "Unknown view.")
    w, p = _where(d, {"zone": zone, "reg": reg, "seg": seg, "div": div})
    if key:
        vals = json.loads(key)
        for k, v in zip(keys, vals):
            w += f" AND NVL({k}, '') = %s"
            p.append("" if v is None else str(v))
    if block:
        b = BLOCK.get(block)
        if not b:
            raise HTTPException(422, "Unknown block.")
        cond = {x[0]: x[2] for x in b[4]}.get(bucket)
        if bucket == "nv":
            cond = f"{b[3]} IS NULL"
        if bucket and not cond:
            raise HTTPException(422, "Unknown bucket.")
        if cond:
            w += f" AND {cond}"
    names, data = _read(f"SELECT {', '.join(ROW_COLS)}, COUNT(*) OVER () FROM {T_ROWS} WHERE {w}"
                        f" ORDER BY ST_CD, SEG, DIV, SUB_DIV, MAJ_CAT LIMIT {ROW_LIMIT}", p)
    return {"columns": ROW_LABEL, "rows": [list(r[:-1]) for r in data], "total": data[0][-1] if data else 0, "limit": ROW_LIMIT}


# ── Excel in the MRST-LINE-ITEM-WISE-DASHBOARD template layout ──
def _sheet(wb, fm, name, view, keys, cols, data, blocks, as_of):
    """One sheet laid out as the template: rows 4-10 header, 11 TTL, 12 SUBTTL, 13 filter row, data from 14."""
    from xlsxwriter.utility import xl_col_to_name as cn
    ws = wb.add_worksheet(name)
    nk = len(keys)
    ws.set_column(0, 0, 7.5)
    ws.set_column(1, max(nk - 1, 1), 16 if view == "store" else 11)
    if nk == 1:
        ws.set_column(1, 1, 3)
    kc = max(nk, 2)                       # first block column (after the key columns; the template has 2 + the DRAG column)
    ws.set_column(kc, kc, 0.8, fm["drag"])
    c0 = kc + 1
    ws.write(0, 1, f"STORE-LINE-ITEM-SALES-STOCK-REPLENISHMENT-DASHBOARD-{as_of}", fm["title"])
    ws.merge_range(5, 0, 6, kc - 1, "PART-A", fm["parta"])
    for i, k in enumerate(keys):
        ws.merge_range(7, i, 9, i, KEY_LABEL[k].replace(" ", "\n"), fm["keyh"])
    if nk == 1:
        ws.merge_range(7, 1, 9, 1, "", fm["keyh"])
    ci = {c: i for i, c in enumerate(cols)}
    layout, col = [], c0
    for bk in blocks:
        k, title, _l, src, bks, kind = BLOCK[bk]
        nb = len(bks)
        npct = nb if kind == "pair" else nb - 1      # NA has no %
        width = 1 + nb + npct
        layout.append((bk, col, nb, npct))
        ws.set_column(col, col + width - 1, 6.5)
        ws.write(3, col, ">0", fm["crit"])
        ws.write(4, col, "CM_BGT_DISP_Q", fm["src"])
        for j, b in enumerate(bks):
            ws.write(3, col + 1 + j, b[1].replace("-D", "").replace(" ", "") if kind == "pair" else b[0], fm["crit"])
            ws.write(4, col + 1 + j, src, fm["src"])
        for j in range(npct):
            ws.write(4, col + 1 + nb + j, "DRAG", fm["src"])
        ws.merge_range(7, col, 7, col + width - 1, title, fm["hdr"])
        ws.merge_range(8, col, 8, col + nb, "ST-MJ-CNT", fm["hdr"])
        if npct > 1:
            ws.merge_range(8, col + 1 + nb, 8, col + width - 1, "ST-MJ-CNT%", fm["hdr"])
        else:
            ws.write(8, col + 1 + nb, "ST-MJ-CNT%", fm["hdr"])
        ws.write(9, col, "TTL-MJ", fm["hdr"])
        for j, b in enumerate(bks):
            ws.write(9, col + 1 + j, b[1], fm["hdr"])
        for j in range(npct):
            ws.write(9, col + 1 + nb + j, bks[j][1], fm["hdr"])
        col += width
    last = col - 1
    # row 7: family headings, as the template (STR blocks / sale ACH / H/V)
    fam = [("ST-MJ-0001-STR(GAP)", ("STR7", "STR30")), ("ST-MJ-SALES-PSF-ACH%(GAP)", ("PSF7", "PSF30")),
           ("ST-MJ-SALE-ACH%(GAP)", ("ACHQ", "ACHV")), ("H/V-GAP", ("HV7", "HV30"))]
    for label, ks in fam:
        cs = [(c, nb, npct) for bk, c, nb, npct in layout if bk in ks]
        if cs:
            a, b = cs[0][0], cs[-1][0] + cs[-1][1] + cs[-1][2]
            (ws.merge_range(6, a, 6, b, label, fm["hdr"]) if b > a else ws.write(6, a, label, fm["hdr"]))
    if last >= c0:
        ws.merge_range(5, c0, 5, last, "", fm["hdr"])
    # TTL / SUBTTL / filter row
    n = len(data)
    end = 13 + max(n, 1)
    for r, lab, fn in ((10, "TTL", "SUM({c}14:{c}1048576)"), (11, "SUBTTL", "SUBTOTAL(109,{c}14:{c}1048576)")):
        for i in range(kc):
            ws.write(r, i, lab, fm["tot_k"])
        for bk, c, nb, npct in layout:
            for j in range(1 + nb):
                L = cn(c + j)
                ws.write_formula(r, c + j, "=" + fn.format(c=L) + "/10^3", fm["tot_n"])
            for j in range(npct):
                ws.write_formula(r, c + 1 + nb + j, f"=IFERROR({cn(c + 1 + j)}{r + 1}/{cn(c)}{r + 1},0)", fm["tot_p"])
    for i in range(last + 1):
        if i != kc:
            ws.write_blank(12, i, None, fm["cell"])
    # data from row 14 (index 13)
    for r, row in enumerate(data):
        R = 13 + r
        for i, k in enumerate(keys):
            ws.write(R, i, row[ci[k]], fm["cell"])
        if nk == 1:
            ws.write_blank(R, 1, None, fm["cell"])
        for bk, c, nb, npct in layout:
            bks = BLOCK[bk][4]
            ws.write_number(R, c, row[ci["TTL"]], fm["num"])
            for j, b in enumerate(bks):
                ws.write_number(R, c + 1 + j, row[ci[f"B_{bk}_{b[0]}"]], fm["num"])
            for j in range(npct):
                t = row[ci["TTL"]]
                v = row[ci[f"B_{bk}_{bks[j][0]}"]] / t if t else 0
                ws.write_formula(R, c + 1 + nb + j, f"=IFERROR({cn(c + 1 + j)}{R + 1}/{cn(c)}{R + 1},0)", fm["pct"], v)
    ws.autofilter(12, 0, end - 1, last)
    ws.freeze_panes(13, kc + 1)
    ws.set_row(6, 11.25)
    ws.set_row(8, 11.25)
    ws.set_zoom(90)


@router.get("/export")
def export(as_of: str, view: str = "store", blocks: str = "", zone: str = "", reg: str = "", seg: str = "", div: str = "",
           ctx: Ctx = Depends(require(EXPORT))):
    import xlsxwriter
    d = _date(as_of)
    bl = [b for b in blocks.split(",") if b in BLOCK] or DEFAULT_BLOCKS
    f = {"zone": zone, "reg": reg, "seg": seg, "div": div}
    buf = io.BytesIO()
    # 08-Dec-2026 security: strings_to_formulas off - a data value starting with "=" is written as text (formulas use write_formula)
    wb = xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_formulas": False})
    base = {"font_name": "Calibri", "font_size": 8}
    bd = {"border": 1}
    blue, green = "#DDEBF7", "#E2EFDA"
    fm = {
        "title": wb.add_format({"font_name": "Calibri", "font_size": 12, "bold": True}),
        "crit": wb.add_format(base), "src": wb.add_format({**base, "align": "center"}),
        "drag": wb.add_format({**base, "bg_color": "#FFFF00"}),
        "parta": wb.add_format({**base, **bd, "bold": True, "bg_color": blue, "align": "center", "valign": "vcenter"}),
        "keyh": wb.add_format({**base, **bd, "bold": True, "bg_color": blue, "align": "center", "valign": "vcenter", "text_wrap": True}),
        "hdr": wb.add_format({**base, **bd, "bg_color": blue, "align": "center", "valign": "vcenter", "text_wrap": True}),
        "tot_k": wb.add_format({**base, **bd, "bg_color": green, "align": "left", "valign": "vcenter"}),
        "tot_n": wb.add_format({**base, **bd, "bg_color": green, "align": "center",
                                "num_format": '_(* ###0.00_);_(* \\(###0.00\\);_(* "-"??_);_(@_)'}),
        "tot_p": wb.add_format({**base, **bd, "bg_color": green, "align": "center", "num_format": "0%"}),
        "cell": wb.add_format({**base, **bd}), "num": wb.add_format({**base, **bd, "align": "center"}),
        "pct": wb.add_format({**base, **bd, "align": "center", "num_format": "0%"}),
    }
    order = [view] + [v for v in ("store", "category", "division", "region", "zone") if v != view]
    for v in order:
        names, data = _summary(d, v, f)
        _sheet(wb, fm, v.upper(), v, VIEWS[v], names, data, bl, d.isoformat())
    # every counted row
    w, p = _where(d, f)
    _n, data = _read(f"SELECT {', '.join(ROW_COLS)} FROM {T_ROWS} WHERE {w} ORDER BY ST_CD, SEG, DIV, SUB_DIV, MAJ_CAT", p)
    ws = wb.add_worksheet("ROWS")
    h = fm["keyh"]
    for i, lab in enumerate(ROW_LABEL):
        ws.write(0, i, lab, h)
    for r, row in enumerate(data, 1):
        ws.write_row(r, 0, [x if x is not None else "" for x in row], fm["cell"])
    ws.autofilter(0, 0, max(len(data), 1), len(ROW_LABEL) - 1)
    ws.freeze_panes(1, 2)
    ws.set_column(0, 0, 7)
    ws.set_column(1, 1, 22)
    ws.set_column(2, len(ROW_LABEL) - 1, 10)
    wb.close()
    name = f"MRST-LINE-ITEM-WISE-DASHBOARD-REPORT-{d.isoformat()}.xlsx"
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ══ THE EXPLORER (19-Nov-2026, user: "I want it like this" - the standard MIS explorer: Presets, Tree / Detail, Filters,
# Fit / Shrink / Rows / Width / Format / Columns, Time / Store / Product hierarchy, Save preset, Filter rows / Group by,
# Drill path, Lakh / Cr) on the shared engine, over PULSE.STMJ_GAP_ROWS (store x maj-cat x as-at day). Each template
# block is a column family: TTL-MJ (budgeted store x maj-cats), the bucket counts and the bucket % - all add up / are
# worked out on any group's own rows, so Zone › Region › Store, Segment › Division › Maj-cat or any day all hold.
# The Excel layout (PART-A family / block headings) is the admin layout seeded in PULSE.STMJ_GAP_X_CFG.
import collections as _co  # noqa: E402

from .mis_dfs_rpt_explorers import STORE_JOIN, TIME_COLS, TIME_LEVELS, TIME_SQL, V_CAL  # noqa: E402
from .mis_explorer_engine import Explorer  # noqa: E402

_MC = {"val": None, "at": 0.0}
CFG_T = f"{SCH}.STMJ_GAP_X_CFG"
RAW = [("BGT_DISP_Q", "CM_BGT_DISP_Q", "q"), ("STR_L7D", "AVG_STR_7D", "x"), ("STR_L30D", "AVG_STR_30D", "x"),
       ("PSF_L7D", "7D-S-PSF-ACH %", "p"), ("PSF_L30D", "30D-S-PSF-ACH %", "p"), ("ACH_Q", "MTD SALE ACH QTY %", "p"),
       ("ACH_V", "MTD SALE ACH VAL %", "p")]


def gap_col_ids(k):
    """[(id, label, fmt, sql)] of one template block: TTL-MJ, each bucket's count, each bucket's % (H/V: no NA %)."""
    _k, title, label, col, bks, kind = BLOCK[k]
    out = [(f"G_{k}__T", f"{label} · TTL-MJ", "q", "SUM(1)")]
    for bid, bl, cond in bks:
        out.append((f"G_{k}__{bid.upper()}", f"{label} · {bl}", "q", f"SUM(IFF({cond}, 1, 0))"))
    np_ = len(bks) if kind == "pair" else len(bks) - 1
    for bid, bl, cond in bks[:np_]:
        out.append((f"G_{k}__{bid.upper()}_P", f"{label} · {bl} %", "p", f"SUM(IFF({cond}, 1, 0)) * 100 / NULLIF(SUM(1), 0)"))
    return out


def _x_catalogue(cols):
    groups = []
    for k, title, label, col, bks, kind in BLOCKS:
        groups.append({"group": title, "cols": [{"id": i, "label": l, "fmt": f, "sql": q} for i, l, f, q in gap_col_ids(k)]})
    groups.append({"group": "No value (blank - in no bucket)", "cols": [
        {"id": f"G_{k}__NV", "label": f"{label} · no value", "fmt": "q", "sql": f"SUM(IFF({col} IS NULL, 1, 0))"}
        for k, _t, label, col, _b, _kind in BLOCKS if k in ("STR7", "STR30", "PSF7", "PSF30", "ACHQ", "ACHV")]})
    # DFS's own values on one store x maj-cat; a group shows their average over its rows that have one
    groups.append({"group": "Values (DFS ST-MJ)", "cols": [
        {"id": f"V__{c}", "label": lab, "fmt": f, "sql": "SUM(BGT_DISP_Q)" if c == "BGT_DISP_Q" else f"SUM({c}) / NULLIF(COUNT({c}), 0)"}
        for c, lab, f in RAW]})
    groups.append({"group": "Counts", "cols": [
        {"id": "X__STORES", "label": "Stores", "fmt": "q", "sql": "COUNT(DISTINCT ST_CD)"},
        {"id": "X__DAYS", "label": "Days", "fmt": "q", "sql": "COUNT(DISTINCT AS_OF)"}]})
    return {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": list(cols)}


def _x_meta(refresh=False):
    if not refresh and _MC["val"] is not None and time.time() - _MC["at"] < 60:
        return _MC["val"]
    _n, rows = _read(f"SELECT TO_VARCHAR(AS_OF), STATUS, TO_VARCHAR(STARTED_AT), TO_VARCHAR(FINISHED_AT), ROWS_N, SECONDS, ERROR, BY_WHO,"
                     f" DATE_PART(epoch_second, FINISHED_AT) FROM {T_META} ORDER BY STARTED_AT DESC LIMIT 300", [])
    hist = [{"build_id": int(r[8] or 0), "as_of": r[0], "status": r[1], "started_at": r[2], "finished_at": r[3], "rows": r[4],
             "seconds": r[5], "error": r[6], "requested_by": r[7]} for r in rows]
    oks = [h for h in hist if h["status"] == "OK"]
    ready = dict(max(oks, key=lambda h: str(h["as_of"])), build_id=max(h["build_id"] for h in oks)) if oks else None
    # a newer stock day than the newest built one: build it now in the background (DFS: the first open builds the day)
    try:
        if not any(h["status"] == "BUILDING" for h in hist):
            conn = _connect()
            try:
                latest = _latest_day(conn.cursor())
            finally:
                conn.close()
            if latest and (ready is None or latest.isoformat() > str(ready["as_of"])):
                _start(latest, "auto (new stock day)")
    except Exception:  # noqa: BLE001 - never stop the page for this
        log.exception("ST-MJ gap: auto build not started")
    cat = None
    if ready:
        _n, crow = _read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                         " AND TABLE_NAME = 'STMJ_GAP_ROWS' ORDER BY ORDINAL_POSITION", [])
        cat = _x_catalogue([x[0] for x in crow] + ["AS_OF_DT", "ST_OP_DT"] + TIME_COLS)
    val = {"ready": ready, "latest": hist[0] if hist else None, "history": hist, "cat": cat, "notices": [
        "DFS's ST-MJ Gap: of each row's budgeted store x maj-cats (CM_BGT_DISP_Q of the month > 0), how many sit in each problem "
        "bucket - DFS's own query, built once per stock day. Thresholds as the Excel, strict: STR < 15 / > 90 days; GP-PSF ACH "
        "> 130% / < 70% (ST-MJ GP PSF vs its floor's); Sale ACH > 150% / < 70% (MTD run-rate vs Plan Store Live budget). A blank "
        "value is in no bucket but counts in TTL-MJ. H/V: HH / H heroes, V / VV villains, NA when no label applies or the store "
        "holds no 0001 stock. Every % is worked out on the row's own TTL-MJ.",
        "Source: DFS › ST-MJ Gap Dashboard (sf-stmj-gap) on the ST-MJ engine; V2Pulse table PULSE.STMJ_GAP_ROWS."]}
    _MC.update(val=val, at=time.time())
    return val


def _x_rebuild(ctx):
    conn = _connect()
    try:
        latest = _latest_day(conn.cursor())
    finally:
        conn.close()
    r = _start(latest, f"{getattr(ctx, 'emp_code', '')} (Rebuild)", force=True)
    _MC["val"] = None
    return {"queued": True, "message": f"Rebuild of {r.get('building') or latest} started - about 2 minutes."}


X_LEVELS = _co.OrderedDict([(k, (lab, col, lc)) for k, lab, col, lc in TIME_LEVELS] + [
    ("ZONE", ("Zone", "ZONE", None)), ("REG", ("Region", "REG", None)), ("ST", ("Store", "ST_CD", "ST_NM")),
    ("ST_STATS", ("Store status (old / new / INC)", "ST_STATS", None)), ("CLUSTER", ("Cluster", "CLUSTER", None)),
    ("SEG", ("Segment", "SEG", None)), ("DIV", ("Division", "DIV", None)), ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None))])
X_DEFAULT = [i for k in DEFAULT_BLOCKS for i, _l, _f, _q in gap_col_ids(k)]

EXPLORER = Explorer(
    key="stmjgap", prefix="/api/v1/mis/stmj-gap", name="ST-MJ Gap Dashboard", read=_read, connect=_connect, meta=_x_meta,
    source=lambda ready: (f"(SELECT t.*, {TIME_SQL} FROM (SELECT g.*, g.AS_OF AS AS_OF_DT, NULL::DATE AS ST_OP_DT FROM {T_ROWS} g) t"
                          f" LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.AS_OF_DT{STORE_JOIN})"),
    source_label="DFS › ST-MJ Gap Dashboard (sf-stmj-gap)", levels=X_LEVELS,
    presets={"store": ["ZONE", "REG", "ST"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]}, cfg_table=CFG_T,
    default_cols=X_DEFAULT,
    tile_sql={"T_TTL": "SUM(1)", "T_STR7_HI": "SUM(IFF(STR_L7D > 90, 1, 0))", "T_PSF7_LO": "SUM(IFF(PSF_L7D < 70, 1, 0))",
              "T_ACHQ_LO": "SUM(IFF(ACH_Q < 70, 1, 0))", "T_STORES": "COUNT(DISTINCT ST_CD)"},
    grain=["DAY_LBL", "ST_CD", "MAJ_CAT"],
    first_dims=[("ST_CD", "ST CD"), ("ST_NM", "ST NM"), ("ZONE", "ZONE"), ("REG", "REG"), ("SEG", "SEG"), ("DIV", "DIV"),
                ("SUB_DIV", "SUB-DIV"), ("MAJ_CAT", "MAJ-CAT"), ("DAY_LBL", "DATE")],
    search=["ZONE", "REG", "ST", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "DAY", "MON", "WK"], rank_sql="SUM(1)", sort_re=r"^G_STR7__T$",
    file_stem="ST_MJ_GAP", rebuild=_x_rebuild, unique_grain=True, rollup=True, detail_levels=[],
    level_extras={"ST": [("ZONE", "ZONE"), ("REG", "REG")]})


# ══ DAILY, BY ITSELF (20-Nov-2026, user: "daily update automatically or not?"): run by the worker with the ST-MJ Explorer's
# job (stmj_explorer_build, every 10 min 05:00-15:00 IST). Builds the newest stock day as soon as it is loaded, and builds
# it AGAIN when DFS reloads its STR / GP-PSF window tables (BRONZE.MIS_DT_ST_MJ_TR_WIN / MIS_DT_ST_FLR_TR_WIN) after our
# build - so the numbers always equal DFS's, and nobody waits for a first-open build.
def tick() -> dict:
    conn = _connect()
    try:
        cur = conn.cursor()
        _ensure(cur)
        st = _status(cur)
        if any(d["status"] == "BUILDING" for d in st):
            return {"building": True}
        latest = _latest_day(cur)
        if latest is None:
            return {"no_stock_day": True}
        ok = [d for d in st if d["status"] == "OK" and d["as_of"] == latest.isoformat()]
        if not ok:
            failed = [d for d in st if d["as_of"] == latest.isoformat() and d["status"] == "FAILED"]
            if failed and (failed[0]["running_s"] or 0) < 3600:
                return {"failed_recently": latest.isoformat()}
            return _start(latest, "schedule (new stock day)")
        cur.execute("SELECT CONVERT_TIMEZONE('Asia/Kolkata', MAX(LAST_ALTERED))::TIMESTAMP_NTZ FROM V2RETAIL.INFORMATION_SCHEMA.TABLES"
                    " WHERE TABLE_SCHEMA = 'BRONZE' AND TABLE_NAME IN ('MIS_DT_ST_MJ_TR_WIN', 'MIS_DT_ST_FLR_TR_WIN')")
        win = cur.fetchone()[0]
    finally:
        conn.close()
    fin = ok[0]["finished"]
    if win is not None and fin and win.strftime("%Y-%m-%d %H:%M:%S") > fin:
        return _start(latest, "schedule (DFS windows reloaded)", force=True)
    return {"up_to_date": latest.isoformat()}
