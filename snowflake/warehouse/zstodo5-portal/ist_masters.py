"""Masters tab (view only) for the Inter Store Transfer (/ist) and 0005 HU Transfer (/ist0005) pages: the master and
contribution tables each plan reads, with freshness, row counts and a searchable viewer (store / major category / text).
Nothing here writes anywhere."""
from __future__ import annotations

import datetime as dt
import io
import threading
import time

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

import data
import ist0005

engine = ist0005.engine          # 0005 engine (grid tables live in engine.GRIDS)
B = "V2RETAIL.BRONZE."
P = "V2RETAIL.PULSE."
MONTH = engine.DEFAULTS["month"]  # budget contribution month shown (same as the daily plans)
VIEW_MAX = 500
XLSX_MAX = 200000


def _grid_sql(code):
    """Budget contribution grid of the 0005 engine -> ST_CD, MAJ_CAT, VALUE, CONT (fill tables as share of qty)."""
    g = engine.GRIDS[code]
    parts = [f'SELECT ST_CD, MAJ_CAT_CD MAJ_CAT, "{c}"::VARCHAR VALUE, "{MONTH}" CONT, \'{t}\' SOURCE FROM {B}{t} '
             f'WHERE "{MONTH}" IS NOT NULL' for t, c in g["tables"]]
    if g.get("fill"):
        main = " UNION ".join(f'SELECT ST_CD, MAJ_CAT_CD FROM {B}{t} WHERE "{MONTH}" IS NOT NULL' for t, _ in g["tables"])
        parts += [f'SELECT ST_CD, MAJ_CAT_CD, "{c}"::VARCHAR, "{MONTH}" / NULLIF(SUM("{MONTH}") OVER (PARTITION BY ST_CD, '
                  f'MAJ_CAT_CD), 0), \'{t} (qty share, fill)\' FROM {B}{t} WHERE "{MONTH}" IS NOT NULL '
                  f'AND (ST_CD, MAJ_CAT_CD) NOT IN ({main})' for t, c in g["fill"]]
    return " UNION ALL ".join(parts), [B + t for t, _ in g["tables"] + g.get("fill", [])]


def _masters():
    m = [
        dict(key="mbq", pages=("ist", "ist0005"), name="MBQ - budget display qty",
             used="Store x major category MBQ (pieces). Sending store keeps MBQ + 30-day sale; receiving store is filled up to MBQ.",
             tables=[B + "BUDGET_SALE_BGT_A_DISP_RAM_SIR"],
             sql=f"SELECT ST_CD, MJ MAJ_CAT, FINAL_AUTO_DISP_Q MBQ FROM {B}BUDGET_SALE_BGT_A_DISP_RAM_SIR"),
        dict(key="input", pages=("ist", "ist0005"), name="Store x category input (stock, MBQ, pipeline, 30-day sale)",
             used="What the plans read per store x major category: stock by SLoc (regular IST counts 0001+0002 only; 0005 HU "
                  "transfer uses STOCK = 0001+0002+0006+0017), pipeline (in transit, "
                  "RDC / hub pending, PTL), 30-day plan sale, operating flag. Refreshed daily ~14:00 IST.",
             tables=[P + "IST_BGT_INPUT"],
             sql=f"""SELECT AS_OF_DT, ST_CD, ST_NM, ZONE_CODE ZONE, REGION_CODE REGION, OPERATING_F OPERATING, SEG, DIV,
                    SUB_DIV, MAJ_CAT, MBQ_BGT MBQ, STOCK_Q STOCK, STOCK_Q_0001, STOCK_Q_0002, STOCK_Q_0006, STOCK_Q_0017,
                    PIPE_Q PIPELINE, PIPE_INTRANSIT, PIPE_RDC_PRD, PIPE_HUB_PRD, PIPE_PTL, PLAN_SALE_30D SALE_30D_PLAN,
                    SALE_Q_L30D SALE_L30D FROM {P}IST_BGT_INPUT"""),
        dict(key="stores", pages=("ist", "ist0005"), name="Store location and status",
             used="Store coordinates (distance between stores: regular IST any distance, 0005 HU transfer <= 150 km) and "
                  "operating flag (only operating stores receive). "
                  "Corrections from the coordinate fix list are already applied.",
             tables=[P + "IST_BGT_INPUT", P + "IST_STORE_COORD_FIX"],
             sql=f"""SELECT b.ST_CD, MAX(b.ST_NM) ST_NM, MAX(b.ZONE_CODE) ZONE, MAX(b.REGION_CODE) REGION,
                    MAX(b.LAT) LAT, MAX(b.LON) LON, MAX(b.OPERATING_F) OPERATING, MAX(f.ACTION) COORD_FIX, MAX(f.NOTE) FIX_NOTE,
                    NULL MAJ_CAT FROM {P}IST_BGT_INPUT b LEFT JOIN {P}IST_STORE_COORD_FIX f ON f.ST_CD = b.ST_CD GROUP BY b.ST_CD"""),
        dict(key="hub", pages=("ist",), name="Store -> hub (receiving store's hub)",
             used="Hub shown against the receiving store on the transfer list (SAP ZWMHUB01, daily extract).",
             tables=[B + "ZWMHUB01"],
             sql=f"SELECT PLANT ST_CD, STORE_NAME ST_NM, HUB, HUB_NAME, RDC, EXTRACT_DATE, NULL MAJ_CAT FROM {B}ZWMHUB01"),
        dict(key="coordfix", pages=("ist", "ist0005"), name="Store coordinate fixes",
             used="Wrong / missing store coordinates corrected by hand (FIX) or stores left out (EXCLUDE).",
             tables=[P + "IST_STORE_COORD_FIX"],
             sql=f"SELECT ST_CD, LAT, LON, ACTION, NOTE, NULL MAJ_CAT FROM {P}IST_STORE_COORD_FIX"),
        dict(key="ars", pages=("ist",), name="Grid contribution - ARS master (snapshot)",
             used="Grid plan on /ist: share of each grid value (segment, fit, yarn, weave, colour, fab, vendor ...) per store "
                  "x category. CLR / FAB / M_VND_CD exist only at company level (ST_CD CO) and apply to every store.",
             tables=["V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP"],
             sql="SELECT ARS_TABLE GRID, ST_CD, ST_NM, SUB_DIV, MAJ_CAT, VALUE, CONT, SNAP_AT FROM V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP"),
    ]
    for code, g in engine.GRIDS.items():
        if "parts" in g:
            continue
        sql, tables = _grid_sql(code)
        pages = ("ist", "ist0005") if code == "SZ" else ("ist0005",)
        used = (f"Size contribution {MONTH[:7]} (grid plan size check on /ist and /ist0005)." if code == "SZ" else
                f"0005 grid '{g['label']}' ({MONTH[:7]}): article value from DIM_PRODUCT.{g['attr']}, "
                f"about {g['match']:.0%} of pieces match.")
        m.append(dict(key="g_" + code.lower(), pages=pages, name=f"Budget contribution - {g['label']}", used=used,
                      tables=tables, sql=f"SELECT ST_CD, MAJ_CAT, VALUE, CONT, SOURCE FROM ({sql})"))
    m += [
        dict(key="rdc", pages=("ist0005",), name="RDC location",
             used="HUs not needed by a store go to the nearest active RDC (straight-line distance).",
             tables=[P + "IST_RDC_LOCATION"],
             sql=f"SELECT RDC_CD, RDC_NAME, LAT, LON, ACTIVE, NOTE, NULL ST_CD, NULL MAJ_CAT FROM {P}IST_RDC_LOCATION"),
        dict(key="rdcmap", pages=("ist0005",), name="Store -> RDC map",
             used="RDC for stores without coordinates.",
             tables=[P + "IST_STORE_RDC_MAP"],
             sql=f"SELECT ST_CD, RDC_CD, NULL MAJ_CAT FROM {P}IST_STORE_RDC_MAP"),
    ]
    return m


MASTERS = _masters()
_CAT = {"at": 0.0, "v": None}
_LOCK = threading.Lock()


def _get(key, page):
    m = next((x for x in MASTERS if x["key"] == key and page in x["pages"]), None)
    if not m:
        raise KeyError(f"Unknown master {key}")
    return m


def catalogue(page: str, force=False) -> list[dict]:
    """Masters of a page with row count and last refresh (cached 6 hours, refreshed by ist.start_warm())."""
    with _LOCK:
        if force or not _CAT["v"] or time.time() - _CAT["at"] > 6 * 3600:   # also refreshed by ist.start_warm()
            names = sorted({t for m in MASTERS for t in m["tables"]})
            conn = data.connect()
            try:
                cur = conn.cursor()
                cur.execute("SELECT TABLE_SCHEMA || '.' || TABLE_NAME, ROW_COUNT, LAST_ALTERED FROM V2RETAIL.INFORMATION_SCHEMA.TABLES"
                            " WHERE TABLE_SCHEMA || '.' || TABLE_NAME IN (" + ", ".join(["%s"] * len(names)) + ")",
                            [n.replace("V2RETAIL.", "") for n in names])
                _CAT["v"] = {f"V2RETAIL.{t}": (n, la) for t, n, la in cur.fetchall()}
                _CAT["at"] = time.time()
            finally:
                conn.close()
        info = _CAT["v"]
    out = []
    for m in MASTERS:
        if page not in m["pages"]:
            continue
        stamps = [info.get(t, (None, None))[1] for t in m["tables"]]
        last = max((s for s in stamps if s), default=None)
        out.append({"key": m["key"], "name": m["name"], "used": m["used"],
                    "tables": [t.replace("V2RETAIL.", "") for t in m["tables"]],
                    "rows": None if m["key"] == "stores" else sum(info.get(t, (0, None))[0] or 0 for t in m["tables"]),
                    "refreshed": f"{last.astimezone(data.IST):%d-%m-%Y %H:%M}" if last else None,
                    "age_days": (dt.datetime.now(data.IST) - last.astimezone(data.IST)).days if last else None})
    return out


def _query(m, args, limit):
    where, params = [], []
    if args.get("store"):
        st = [s.strip().upper() for s in args["store"].split(",") if s.strip()]
        where.append("(ST_CD IS NULL OR UPPER(ST_CD) IN (" + ", ".join(["%s"] * len(st)) + "))")   # masters without a store column ignore it
        params += st
    if args.get("cat"):
        where.append("(MAJ_CAT IS NULL OR UPPER(MAJ_CAT) ILIKE %s)")
        params.append(f"%{args['cat'].strip().upper()}%")
    if args.get("q"):
        where.append("UPPER(TO_VARCHAR(OBJECT_CONSTRUCT_KEEP_NULL(x.*))) ILIKE %s")
        params.append(f"%{args['q'].strip().upper()}%")
    sql = (f"SELECT * FROM ({m['sql']}) x" + (" WHERE " + " AND ".join(where) if where else "")
           + " ORDER BY 1, 2 LIMIT " + str(limit + 1))
    conn = data.connect()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
    finally:
        conn.close()
    drop = [i for i, c in enumerate(cols) if c in ("MAJ_CAT", "ST_CD") and rows and all(r[i] is None for r in rows)]
    keep = [i for i in range(len(cols)) if i not in drop]
    fmt = lambda v: (f"{v:%d-%m-%Y}" if isinstance(v, (dt.date, dt.datetime)) else
                     float(v) if v is not None and not isinstance(v, (str, bool, int, float)) else v)
    return [cols[i] for i in keep], [[fmt(r[i]) for i in keep] for r in rows[:limit]], len(rows) > limit


def view(page: str, key: str, args) -> dict:
    m = _get(key, page)
    cols, rows, more = _query(m, args, VIEW_MAX)
    return {"key": key, "name": m["name"], "cols": cols, "rows": rows, "more": more, "max": VIEW_MAX}


def export_xlsx(page: str, key: str, args) -> tuple[bytes, str]:
    m = _get(key, page)
    cols, rows, more = _query(m, args, XLSX_MAX)
    wb = Workbook()
    ws = wb.active
    ws.title = "MASTER"
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A5F")
    for r in rows:
        ws.append(r)
    ws.freeze_panes = "A2"
    n = wb.create_sheet("NOTES")
    for line in [["Master", m["name"]], ["Used for", m["used"]], ["Source", ", ".join(m["tables"])],
                 ["Contribution month", MONTH[:7]], ["Filters", "; ".join(f"{k}={v}" for k, v in args.items() if v and k in ("store", "cat", "q")) or "none"],
                 ["Rows", len(rows)], ["Note", f"First {XLSX_MAX:,} rows only - filter to narrow" if more else "All matching rows"],
                 ["Downloaded", f"{dt.datetime.now():%d-%m-%Y %H:%M}"], ["View only", "Masters are maintained at source; nothing is changed from the portal"]]:
        n.append(line)
    n.column_dimensions["A"].width = 20
    n.column_dimensions["B"].width = 110
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), f"MASTER_{key.upper()}_{dt.datetime.now():%Y%m%d_%H%M}.xlsx"
