"""SNOWFLAKE TABLES / VIEWS AS PRESETS (18-Dec-2026, Nikhil: "Add presets shows only already created presets - I need to
search Snowflake, table or view, e.g. V2RETAIL.SILVER.VW_MIS_DAY_WISE_RXL_SUMMARY, REPORTING.T_CR_MAJOR_CATEGORY_REPORT -
select and add"; then "layout should be same as mis workspace").

An MIS ADMIN searches V2RETAIL's tables and views and ADDS one. From then on it is offered with the presets everywhere a
preset can go - CENTRAL-REPORTS folders, Publish to Report library, tabs - as the pseudo preset (SF_API, "SF",
"V2RETAIL.SCHEMA.NAME"), and it opens as a full MIS explorer: /mis/sf-explorer?t=<schema.name> (see EXPLORER below).

Decisions (18-Dec-2026): only mis.admin searches / adds; only the V2RETAIL database; only ADDED objects get an explorer
(an MIS user cannot read any other table through these routes); people without MIS access read an added object only
while it is published in a Report library folder they can see (report_presets.grant_ok).

Register: V2RETAIL.PULSE.MIS_SF_OBJECT (made on the first add).
API: /api/v1/mis/sf-table/{search, add, list}; the explorers /api/v1/mis/sf-x/<schema.name>/...
"""
import collections
import datetime
import re
import threading
import time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit
from ..iam.context import Ctx
from ..web import require
from . import mis_alc_template as alct
from . import mis_explorer_engine as eng
from . import mis_fast_copy as fast
from . import mis_alc_co_art as coart
from . import mis_alc_co_var_art as covar
from . import mis_alc_rollup as rollup
from . import mis_dc_grid as dcgrid
from . import mis_mrdc_mj as mrdc
from . import mis_mrst_scm_tstmj as mrst
from . import mis_st_grid as stgrid
from . import mis_st_mj_grid as stmjgrid
from . import mis_ref_tables as ref_tr
from . import mis_sf_meta as meta
from .mis_var_explorer import NOW_IST

SF_API = "/api/v1/mis/sf-table"
SF_OWNER = "SF"
PAGE = "/mis/sf-explorer"
DB = "V2RETAIL"
T_REG = "V2RETAIL.PULSE.MIS_SF_OBJECT"
_read, _connect = eng.make_reader("mis-sf-table")
router = APIRouter(prefix=SF_API, tags=["mis"])
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*$")


def page_of(name: str) -> str:
    return x_page(name)


def _fqn(t: str) -> tuple:
    """'V2RETAIL.SILVER.VW_X' / 'SILVER.VW_X' (V2RETAIL implied) -> ('V2RETAIL', 'SILVER', 'VW_X'), upper case; anything
    else (another database, quoted names, odd characters) is refused."""
    parts = [p.strip().strip('"') for p in str(t or "").strip().split(".")]
    if len(parts) == 2:
        parts = [DB] + parts
    if len(parts) != 3 or not all(_ID.match(p) for p in parts):
        raise HTTPException(422, "Give a table or view as SCHEMA.NAME or V2RETAIL.SCHEMA.NAME.")
    parts = [p.upper() for p in parts]
    if parts[0] != DB:
        raise HTTPException(422, "Only the V2RETAIL database can be used.")
    return tuple(parts)


def _q(fqn: tuple) -> str:
    return ".".join('"%s"' % p for p in fqn)


# ── the register of added objects (cached 60 s) ──
_RC = {"at": 0.0, "val": None}
_RL = threading.Lock()


def registered(refresh=False) -> dict:
    """{'V2RETAIL.S.N': {name, type, added_by, added_at}} - every table / view an MIS admin added."""
    with _RL:
        if not refresh and _RC["val"] is not None and time.time() - _RC["at"] < 60:
            return _RC["val"]
        try:
            _n, rows = _read(f"SELECT NAME, OBJ_TYPE, ADDED_BY, ADDED_BY_NAME, TO_VARCHAR(ADDED_AT) FROM {T_REG}", [])
        except Exception:   # noqa: BLE001 - nothing added yet: the register is made on the first add
            rows = []
        val = {r[0]: {"name": r[0], "type": r[1] or "", "added_by": r[2], "added_by_name": r[3] or r[2], "added_at": r[4] or ""}
               for r in rows}
        _RC.update(at=time.time(), val=val)
        return val


STACKED = {m.NAME: m for m in (stgrid, stmjgrid, dcgrid, coart, covar, *rollup.REPORTS)}   # 28-Dec-2026: ST-GRID-, ST-MJ-GRID- and DC-GRID-REPORT, reports of several tables; 30-Dec: ALC-CO-ART- and ALC-CO-VAR-ART-REPORT
OWN = {n: {"type": "Report", "added_at": ""} for n in STACKED}


def as_presets() -> dict:
    """The added objects in the shape of mis_preset_library._all_presets: {(api, owner, name): {...}}."""
    out = {}
    for n, o in {**OWN, **registered()}.items():
        out[(SF_API, SF_OWNER, n)] = {"api": SF_API, "owner": SF_OWNER, "owner_name": "Snowflake " + (o["type"] or "table").lower(),
                                      "name": n, "saved_at": o["added_at"], "report": "Snowflake table / view", "page": page_of(n),
                                      "x_api": x_prefix(n)}
    return out


# ── admin: search and add ──
@router.get("/search")
def search(q: str, ctx: Ctx = Depends(require("mis.admin"))):
    """V2RETAIL tables and views whose name matches each comma-separated term: NAME, SCHEMA.NAME or a part of a name."""
    terms = [x.strip() for x in str(q or "").split(",") if x.strip()][:10]
    if not terms:
        return {"objects": []}
    where, params = [], []
    for t in terms:
        p = [x.strip().strip('"').upper() for x in t.split(".")]
        if len(p) >= 3:
            if p[-3] != DB:
                continue
            p = p[-2:]
        if len(p) == 2:
            where.append("(TABLE_SCHEMA ILIKE %s AND TABLE_NAME ILIKE %s)")
            params += [p[0] or "%", "%" + p[1] + "%"]
        else:
            where.append("TABLE_NAME ILIKE %s")
            params.append("%" + p[0] + "%")
    if not where:
        return {"objects": []}
    _n, rows = _read(f"SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE, ROW_COUNT, TO_VARCHAR(LAST_ALTERED) FROM {DB}.INFORMATION_SCHEMA.TABLES"
                     f" WHERE TABLE_SCHEMA <> 'INFORMATION_SCHEMA' AND ({' OR '.join(where)})"
                     f" ORDER BY TABLE_SCHEMA, TABLE_NAME LIMIT 200", params)
    reg = registered()
    return {"objects": [{"name": f"{DB}.{r[0]}.{r[1]}", "schema": r[0], "table": r[1],
                         "type": "View" if "VIEW" in str(r[2]).upper() else "Table", "rows": r[3], "changed": r[4] or "",
                         "added": f"{DB}.{r[0]}.{r[1]}" in reg} for r in rows]}


class AddIn(BaseModel):
    objects: list[str] = Field(default_factory=list, max_length=50)


@router.post("/add")
def add(body: AddIn, request: Request, ctx: Ctx = Depends(require("mis.admin"))):
    """Add tables / views (they must exist in V2RETAIL): then they can be filed, published and used as tabs like presets."""
    names = []
    for t in body.objects:
        fqn = _fqn(t)
        _n, rows = _read(f"SELECT TABLE_TYPE FROM {DB}.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                         [fqn[1], fqn[2]])
        if not rows:
            raise HTTPException(404, f"{'.'.join(fqn)} was not found in Snowflake.")
        names.append((".".join(fqn), "View" if "VIEW" in str(rows[0][0]).upper() else "Table"))
    reg = registered(refresh=True)
    new = [(n, t) for n, t in names if n not in reg]
    if new:
        conn = _connect(compute=False)
        try:
            cur = conn.cursor()
            cur.execute(f"CREATE TABLE IF NOT EXISTS {T_REG} (NAME VARCHAR, OBJ_TYPE VARCHAR, ADDED_BY VARCHAR,"
                        f" ADDED_BY_NAME VARCHAR, ADDED_AT TIMESTAMP_NTZ)")
            for n, t in new:
                cur.execute(f"INSERT INTO {T_REG} (NAME, OBJ_TYPE, ADDED_BY, ADDED_BY_NAME, ADDED_AT) SELECT %s, %s, %s, %s, {NOW_IST}",
                            (n, t, str(ctx.emp_code), getattr(ctx, "display_name", None) or str(ctx.emp_code)))
        finally:
            conn.close()
        audit.action_now(ctx, "mis.sf_table.add", "snowflake", ",".join(n for n, _t in new), {"objects": [n for n, _t in new]}, req=request)
    _RC["val"] = None
    from . import mis_preset_library as plib
    plib._PC["val"] = None   # the presets list includes these now
    return {"added": len(new), "objects": [{"api": SF_API, "owner": SF_OWNER, "name": n} for n, _t in names]}


@router.get("/list")
def listing(ctx: Ctx = Depends(require("mis.view"))):
    return {"objects": sorted(registered(refresh=True).values(), key=lambda o: o["name"])}


# ── EXPLORER (18-Dec-2026, Nikhil: "layout should be same as mis workspace"): every added table / view is a full MIS
# explorer on the engine (mis_explorer_engine) - Filters, Drill path, Tree / Detail, Group by, TOTAL / SUB TOTAL, Lakh / Cr,
# column filters, Columns / Format, presets. Roles are read off Snowflake's column types: text / date / code columns are
# drill levels (and the Detail's columns), number columns are value columns (SUM). Built in each server process the
# first time it is needed (one INFORMATION_SCHEMA read). API /api/v1/mis/sf-x/<schema.name, lower case>/{meta, nodes,
# rows, ...} - one dispatcher route hands each call to its explorer's own router. Page /mis/sf-explorer?t=<name>.
X_PREFIX = "/api/v1/mis/sf-x"
X_PAGE = "/mis/sf-explorer"
_COL_OK = re.compile(r"^[A-Z_][A-Z0-9_]{0,79}$")
_NUM_T = ("NUMBER", "DECIMAL", "NUMERIC", "INT", "INTEGER", "BIGINT", "SMALLINT", "FLOAT", "DOUBLE", "REAL")
# 22-Dec-2026: + NUMBER - GEN_ART_NUMBER / ARTICLE_NUMBER are codes (a drill level / filter), not values to add up; the DC
# Generic count click filters T_ST_MJ_GEN_CLR on GEN_ART_NUMBER
_CODE_RE = re.compile(r"(^|_)(CD|CODE|ID|NO|NUMBER|YR|YEAR|MONTH|MON|WK|WEEK|SR|SNO|S_NO|SEQ|RANK)$")
_RATIO_RE = re.compile(r"(^|_)(STR|PSF|PCT|PERCENT|RATIO|ACH)$")
_STR_RE = re.compile(r"^TR_(TD|L7D|L30D|MTD)__0001_AVG_STR$")
_PSF_RE = re.compile(r"^TR_(TD|L7D|L30D|MTD)__AVG_(GP|SALE)_PSF$")
# the article's PSF as a % of its store x maj-cat's: the table holds 300.34 for 300.34%, so its type is "p" (already a %) -
# as a plain number the Percentage format multiplied it by 100 again (23-Dec-2026: 30,034.0%)
_PSF_PCT_RE = re.compile(r"^TR_(TD|L7D|L30D|MTD)__AVG_(GP|SALE)_PSF_PCT$")
_TS_RE = re.compile(r"^TS_(TD|L7D|L30D|MTD)__AVG_(GP|SALE)_PSF$")
# TR window -> the sale columns of that window and its days (MTD: the 1st to the day before the snapshot)
_TR_WIN = {"TD": ("S_TD", "1"), "L7D": ("S_LAST_7DAYS", "7"), "L30D": ("S_LAST_4WEEK", "28"),
           "MTD": ("S_MTD", "DAY(DATEADD(DAY, -1, SNAPSHOT_DATE))")}
_SQFT = "Y_SQFT"       # a row's area, see _sqft_src
ST_MJ_AREA = "V2RETAIL.REPORTING.T_ST_MJ_TR"   # one row per store x maj-cat, with the area its PSF was divided by
_EX: dict = {}
_CHK: dict = {}        # name -> when its column list was last compared with Snowflake's
COL_CHECK_S = 300
_XL = threading.Lock()


def slug(name: str) -> str:
    """'V2RETAIL.REPORTING.T_X' -> 'reporting.t_x' (the explorer's API / page key)."""
    return ".".join(_fqn(name)[1:]).lower()


def x_prefix(name: str) -> str:
    return X_PREFIX + "/" + slug(name)


def x_page(name: str) -> str:
    return X_PAGE + "?t=" + slug(name)


def _cfg_table(name):
    _db, sch, tbl = _fqn(name)
    return f"V2RETAIL.PULSE.SFX_CFG_{sch}__{tbl}"[:255]


def _safe(c: str) -> str:
    """A column name the explorer can use as an id - the ST-ARTICLE build's rule: "V_PV__STORE-HUB-SIT-QTY" ->
    "V_PV__STORE_HUB_SIT_QTY", "V_PV__ST LAST GRC DATE" -> "V_PV__ST_LAST_GRC_DATE", "CM+1 PEND" -> "CM1_PEND"."""
    return re.sub(r"[^A-Z0-9_]+", "_", str(c).upper().replace("+", "")).strip("_")


def _columns(name: str) -> tuple:
    """((column, type, scale), ...) of an added object, in Snowflake's order - also its signature: a column added to
    (or dropped from) the table / view changes it, and the explorer is built again (see explorer())."""
    return _columns_at(name)[0]


def _columns_at(name: str) -> tuple:
    """(_columns(), when Snowflake said so) - asked once for all server processes (mis_sf_meta, 31-Dec-2026)."""
    key = fast.store.short(name)
    try:
        cols, age = meta.columns(key, COL_CHECK_S, _read, fast.STALE_S)
    except meta.Unshared:
        cols, age = meta.read_columns(_read, key), 0.0
    return tuple(tuple(c) for c in cols), time.time() - age


def _str_sql(c: str, have: set):
    """TOTAL / SUB TOTAL / tree of a 0001 STR column (23-Dec-2026, Nikhil: "total and sub total showing wrong in 0001 STR" - TD
    STR 1 day). The average of the rows left out every row with stock and no sale (its STR is blank or 0; 85% of the TD stock),
    so a total is worked out again: 0001 stock value / average daily cost of sale (sale - GM) of the window. One row keeps
    the table's own STR. None when the table lacks the columns."""
    m = _STR_RE.match(c)
    if not m:
        return None
    p, d = _TR_WIN[m.group(1)]
    if not {"K_0001__STOCK_V", f"{p}__SALE_V", f"{p}__GM_V", "SNAPSHOT_DATE"} <= have:
        return None
    cost = f"SUM((NVL({p}__SALE_V, 0) - NVL({p}__GM_V, 0)) / {d})"
    return f"IFF(COUNT(*) = 1, MAX({c}), IFF({cost} > 0, SUM(K_0001__STOCK_V) / NULLIF({cost}, 0), NULL))"


_SQFT_NEED = {"ST_CD", "MAJ_CAT", "K_0001__STOCK_Q", "K_0001__STOCK_V", "TR_L30D__PER_AVG_SALE_V", "TR_L30D__AVG_SALE_PSF",
              "TR_L30D__AVG_GP_PSF", "TR_L30D__0001_AVG_STR", "SNAPSHOT_DATE"}


def _psf_sql(c: str, have: set):
    """TOTAL / SUB TOTAL / tree of a GP-PSF / SALE-PSF column (23-Dec-2026, Nikhil: "correct the GP-PSF totals also"): the window's
    daily GM (sale) / the area of the 0001 stock (_SQFT), not the average of the rows. One row keeps the table's own PSF."""
    m = _PSF_RE.match(c)
    if not m:
        return None
    p, d = _TR_WIN[m.group(1)]
    v = f"{p}__GM_V" if m.group(2) == "GP" else f"{p}__SALE_V"
    if not (_SQFT_NEED | {v}) <= have:
        return None
    return f"IFF(COUNT(*) = 1, MAX({c}), IFF(SUM({_SQFT}) > 0, SUM(NVL({v}, 0) / {d}) / NULLIF(SUM({_SQFT}), 0), NULL))"


def _ts_sql(c: str, have: set, ts: bool):
    """TOTAL / SUB TOTAL / tree of a TS_ (store x maj-cat) GP-PSF / SALE-PSF column (23-Dec-2026, Nikhil: "fix the TS_ totals"). Every
    article row repeats its store x maj-cat's PSF, so the average of the rows counted a maj-cat once per article. Now each
    store x maj-cat counts by its area (see _sqft_src): PSF x area = its GM / sale, so the total is total GM / total area."""
    m = _TS_RE.match(c)
    if not m or not ts or not (_SQFT_NEED | _TS_NEED) <= have:
        return None
    w = "Y_AREA_" + m.group(1)
    return (f"IFF(COUNT(*) = 1, MAX({c}), COALESCE(SUM({c} * {w}) / NULLIF(SUM(IFF({c} IS NULL, NULL, {w})), 0),"
            f" SUM({c}) / NULLIF(COUNT({c}), 0)))")


def _pct_sql(c: str, have: set, ts: bool):
    """TOTAL / SUB TOTAL / tree of a TR_..._PSF_PCT column (23-Dec-2026, Nikhil: "fix the % totals"): the article PSF total as a % of
    the store x maj-cat PSF total - the two totals shown beside it - not the average of the rows' %."""
    m = _PSF_PCT_RE.match(c)
    if not m:
        return None
    a, b = f"TR_{m.group(1)}__AVG_{m.group(2)}_PSF", f"TS_{m.group(1)}__AVG_{m.group(2)}_PSF"
    if not {a, b} <= have:
        return None
    num, den = _psf_sql(a, have), _ts_sql(b, have, ts)
    return f"IFF(COUNT(*) = 1, MAX({c}), 100 * ({num}) / NULLIF({den}, 0))" if num and den else None


_TS_NEED = {"S_TD__SALE_V", "TS_TD__AVG_SALE_PSF"}


def _ts_ready() -> bool:
    """The area table can be read - without it the TS_ totals stay the average of the rows."""
    try:
        _read(f'SELECT ST_CD, MAJ_CAT, "L7D TTL-AREA", "L30D TTL-AREA", "MTD TTL-AREA" FROM {ST_MJ_AREA} LIMIT 0')
        return True
    except Exception:   # noqa: BLE001 - no table / no grant: the report must still open
        return False


def _sqft_src(src: str, tbl: str, ts: bool = False) -> str:
    """`src` with the area of each row. The table has no area column, but its rows with a sale give it: area = daily sale /
    sale PSF, pieces = STR x daily cost / cost price. Sq ft per piece is the same (+- 3%) on every row of a store x maj-cat, so a
    row's area = its 0001 pieces x that figure (the maj-cat's, where a store sold nothing of it).
    ts: also Y_AREA_<window> = the store x maj-cat's own area / its number of rows, the weight of the TS_ totals (_ts_sql). The
    TD area is not in ST_MJ_AREA: TD sale / TD sale PSF, or the 7-day area where nothing was sold that day."""
    ok = "TR_L30D__AVG_SALE_PSF > 0 AND TR_L30D__0001_AVG_STR > 0 AND K_0001__STOCK_Q > 0 AND K_0001__STOCK_V > 0"
    area = "TR_L30D__PER_AVG_SALE_V / NULLIF(TR_L30D__AVG_SALE_PSF, 0)"
    pcs = ("TR_L30D__0001_AVG_STR * TR_L30D__PER_AVG_SALE_V * (1 - TR_L30D__AVG_GP_PSF / NULLIF(TR_L30D__AVG_SALE_PSF, 0))"
           " * K_0001__STOCK_Q / NULLIF(K_0001__STOCK_V, 0)")
    sel = grp = join = ""
    if ts:
        sel = "".join(f", (y.{a})::FLOAT / y.Y_N AS Y_AREA_{w}" for w, a in
                      (("TD", "Y_TD"), ("L7D", "Y_L7"), ("L30D", "Y_L30"), ("MTD", "Y_MTD")))
        grp = ", COUNT(*) AS Y_N, SUM(S_TD__SALE_V) AS Y_TDS, MAX(TS_TD__AVG_SALE_PSF) AS Y_TDP"
        join = (f' LEFT JOIN (SELECT ST_CD AS A_ST, MAJ_CAT AS A_MC, MAX("L7D TTL-AREA") AS Y_L7, MAX("L30D TTL-AREA") AS Y_L30,'
                f' MAX("MTD TTL-AREA") AS Y_MTD FROM {ST_MJ_AREA} GROUP BY 1, 2) a ON a.A_ST = g.Y_ST AND a.A_MC = g.Y_MC')
    more = ", Y_N, Y_L7, Y_L30, Y_MTD, IFF(Y_TDS > 0 AND Y_TDP > 0, Y_TDS / NULLIF(Y_TDP, 0), Y_L7) AS Y_TD" if ts else ""
    return (f"(SELECT t.*, GREATEST(NVL(t.K_0001__STOCK_Q, 0), 0) * y.Y_DEN AS {_SQFT}{sel} FROM {src} t LEFT JOIN ("
            "SELECT Y_ST, Y_MC, COALESCE(Y_A / NULLIF(Y_P, 0), SUM(Y_A) OVER (PARTITION BY Y_MC) / NULLIF(SUM(Y_P) OVER (PARTITION BY Y_MC), 0)) AS Y_DEN"
            f"{more} FROM (SELECT NVL(ST_CD, '') AS Y_ST, NVL(MAJ_CAT, '') AS Y_MC, SUM(IFF({ok}, {area}, NULL)) AS Y_A, SUM(IFF({ok}, {pcs}, NULL)) AS Y_P{grp}"
            f" FROM {tbl} GROUP BY 1, 2) g{join}) y ON y.Y_ST = NVL(t.ST_CD, '') AND y.Y_MC = NVL(t.MAJ_CAT, ''))")


# CO-H/V TD, 7D,30D (24-Dec-2026, Nikhil: "show this column [of DC Generic's DC-VND-GEN-CLR] in this report after CLR, basis generic
# article, CLR"): a store row also shows the COMPANY's status of its generic x colour - DC Generic's TR H/V-STATUS, the same rule and
# snapshots (ref_tr.hv_status), beside the store's own TR_NOW__HV_STATUS. A text column: filter, sort, drill level.
CO_HV = "CO_HV_STATUS"
CO_HV_LABEL = "CO-H/V TD, 7D,30D"
_CO_NEED = {"ST_CD", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART_NUMBER", "NEW_COLOR_CODE"}


def _co_hv(have: set):
    """(select term, joins) of CO_HV for rows aliased t; None when the table lacks a key or a snapshot cannot be read."""
    if not _CO_NEED <= have or CO_HV in have or not ref_tr.hv_ok(ref_tr.DC_MJ_GEN_CLR_TR, _read):
        return None
    term, joins = ref_tr.hv_status(ref_tr.DC_MJ_GEN_CLR_TR, _read, "t", {}, ["DIV", "SUB_DIV", "MAJ_CAT", "SEG"])
    return (re.sub(ref_tr.HV_COL + "$", CO_HV, term), joins) if joins else None


def _lighten(sql: str, joined: str, src: str) -> str:
    """The query without the CO_HV join (~1 s on 1.8 crore rows) when it does not use the column. The page's row count only
    lists it among its columns: it is taken out there. The join never adds or drops a row, so the answer is the same."""
    if joined not in sql:
        return sql
    rest = sql.replace(joined, "")
    if rest.startswith("SELECT COUNT(*) AS _N FROM (") and rest.count(CO_HV) == 1 and f", {CO_HV}" in rest:
        return sql.replace(joined, src).replace(f", {CO_HV}", "", 1)
    return sql if CO_HV in rest else sql.replace(joined, src)


# ARS SESSION dropdown (30-Dec-2026, Nikhil: the dropdown of MR-ST-MJ-ALC-GAP-REPORT "in these presets, pick latest"): an added table
# that keeps several ARS runs side by side opens on the newest one instead of adding them all up. The engine's PICK, as in
# mis_alc_explorers; "follow": the page stays on the newest run as new ones arrive, until the viewer picks another.
_SESS_COLS = ("ARS_SESSION", "SESSION_ID")
_SESS_RE = re.compile(r"^(\d{8})_\d{6}")
_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SESS_KEY = "PICK_SESSION"   # not the column's name: that one is a drill level / slicer of its own


def _sess_options(rows) -> list:
    """[(session, report date or None), ...] -> the dropdown's options, newest run first. A session without a report date in its
    table gets the day before the run - the REPORT_DATE the allocation reports give the same session. Values that are not
    ARS sessions (yyyymmdd_hhmmss...) are left out."""
    out = []
    for s, d in sorted(((str(r[0] or ""), r[1]) for r in rows), key=lambda x: x[0], reverse=True):
        m = _SESS_RE.match(s)
        if not m:
            continue
        try:
            d = d or datetime.datetime.strptime(m.group(1), "%Y%m%d").date() - datetime.timedelta(days=1)
        except ValueError:
            continue
        out.append({"value": s, "label": f"{d.day:02d}-{_MON[d.month - 1]}-{d.year} · {s}" + ("" if out else " (latest)")})
    return out


META_FRESH_S, META_STALE_S = 240, 900


def _quick_meta(ex, meta_fn):
    """24-Dec-2026 (Nikhil: "takes time to load"): the meta (table date + the TR families' snapshots and columns, ~4 s of small
    queries one after another) was read again by whoever came after five minutes. Now an answer of 4 to 15 minutes is served
    at once while a thread reads the new one; an older one is read first (a new load must show), its snapshots side by side."""
    st, lock = {"at": 0.0, "val": None, "busy": False}, threading.Lock()

    def load(refresh):
        from concurrent.futures import ThreadPoolExecutor
        cat = (ex._meta_noref(refresh) or {}).get("cat")
        ts = [t for t in ref_tr.TABLES if cat and t.match(cat, ex.levels)]
        if ts:
            with ThreadPoolExecutor(max_workers=3) as tp:
                list(tp.map(lambda t: t.state(_read, refresh), ts))   # cached there; attach() then finds them ready
        val = meta_fn(False)
        st.update(at=time.time(), val=val)
        return val

    def behind():
        try:
            load(True)
        except Exception as e:   # noqa: BLE001 - the answer we have stays; the next caller tries again
            print(f"{ex.name}: meta refresh failed ({str(e)[:200]})", flush=True)
        finally:
            st["busy"] = False

    def meta(refresh=False):
        age = time.time() - st["at"]
        if refresh or st["val"] is None or age > META_STALE_S:
            with lock:
                if not refresh and st["val"] is not None and time.time() - st["at"] < META_FRESH_S:
                    return st["val"]   # another caller has just read it
                return load(refresh or st["val"] is not None)
        if age > META_FRESH_S:
            with lock:
                go, st["busy"] = not st["busy"], True
            if go:
                threading.Thread(target=behind, name="sfx-meta", daemon=True).start()
        return st["val"]
    return meta


def _build(name: str, raw: tuple | None = None):
    """The explorer of one added table / view, on its column list `raw` (read now when not given)."""
    from .mis_explorer_engine import Explorer
    _db, sch, tbl = name.split(".")
    raw = _columns(name) if raw is None else raw
    # 18-Dec-2026 (Nikhil: "added a few more columns to VW_MIS_ST_MJ_GEN_CLR - I want to select them"): a column whose name
    # has spaces / hyphens / + (DFS's "V_PV__ST LAST GRC DATE", "V_PV__STORE-HUB-SIT-QTY") was left out; now it is read
    # under a plain name through SELECT * RENAME, labelled with its own name. An object whose columns are all plain names
    # keeps the table itself as its FROM, exactly as before.
    plain = {c for c, _t, _s in raw if _COL_OK.match(c)}
    ren, label = [], {}
    for c, _t, _s in raw:
        if c in plain or '"' in c:
            continue
        s = _safe(c)
        if _COL_OK.match(s) and s not in plain:
            plain.add(s)
            ren.append((c, s))
            label[s] = c
    rmap = dict(ren)
    cols = [(rmap.get(c, c), t, scale) for c, t, scale in raw if c in rmap or _COL_OK.match(c)]
    if not cols:
        raise HTTPException(404, f"{name} has no columns V2Pulse can read.")
    dims, meas = [], []
    for c, t, scale in cols:
        num = t in _NUM_T and not (_CODE_RE.search(c) and not scale)
        (meas if num else dims).append(c)
    if not dims:   # every column a number: the first one is the drill level
        dims, meas = [meas[0]], meas[1:]
    dims = [d for d in dims if d != "COMPANY"]
    # 22-Dec-2026 (Nikhil: T_ST_MJ_GEN_CLR in the ST-ARTICLE layout - TOTAL showed TD STR 26,04,869): a ratio column
    # (STR, PSF, %, ACH, ratio) is not added up - TOTAL / SUB TOTAL / the tree show the average of its rows. Written as
    # SUM / COUNT, not AVG, so the engine can still pre-aggregate it (split_aggregates). One row: its own value.
    have = {c for c, _t, _s in cols}
    ts = any(_TS_RE.match(c) for c in meas) and (_SQFT_NEED | _TS_NEED) <= have and _ts_ready()
    meas_cols = [{"id": c, "label": label.get(c, c), "fmt": "p" if _PSF_PCT_RE.match(c) else "num",
                  "sql": _str_sql(c, have) or _psf_sql(c, have) or _ts_sql(c, have, ts) or _pct_sql(c, have, ts) or (f"SUM({c}) / NULLIF(COUNT({c}), 0)" if _RATIO_RE.search(c) else f"SUM({c})")} for c in meas]
    groups = [{"group": "Values", "cols": meas_cols}] if meas_cols else []
    cat_base = {"groups": groups, "byId": {c["id"]: c for c in meas_cols}, "cols": [c for c, _t, _s in cols]}
    src = _q(tuple(name.split(".")))
    if ren:
        src = ("(SELECT * RENAME (" + ", ".join('"%s" AS %s' % (a, b) for a, b in ren) + f") FROM {src})")
    # PIC_URL (23-Dec-2026, Nikhil: "add one column after CLR, that is the pic column as we have done in the DC report"): a table with
    # the generic article and the (new) colour code gets the article master photo's address as one more Detail column.
    # 24-Dec-2026 (Nikhil: "old colour code not required, just a normal hyperlink; photo status not required, normal filter"): the
    # product master and photo status joins ran over the whole table on every page / filter. The address is now built from the
    # row alone; the photo popup still finds the photos of the old colour codes itself (by generic x new colour).
    pic = {"GEN_ART_NUMBER", "NEW_COLOR_CODE"} <= set(cat_base["cols"]) and "PIC_URL" not in cat_base["cols"]
    if pic:
        cat_base["cols"] += ["PIC_URL"]
        src = ("(SELECT t.*, 'https://articlemaster.v2retail.net/' || TO_VARCHAR(t.GEN_ART_NUMBER) || '-'"
               " || REPLACE(NULLIF(TRIM(t.NEW_COLOR_CODE), ''), ' ', CHR(37) || '20') || '.jpg' AS PIC_URL"
               f" FROM {src} t)")
    co = _co_hv(have)
    plain_src, joined = src, None
    if co:
        cat_base["cols"] += [CO_HV]
        dims.append(CO_HV)
        label[CO_HV] = CO_HV_LABEL
        src = joined = f"(SELECT t.*, {co[0]} FROM {src} t{co[1]})"
    # 24-Dec-2026 (Nikhil: the "MR-ST NIKHIL" layout in the reports of T_ST_MJ, _RNG_SEG, _CLR, _SZ, _FAB_MVGR1 / 2, _FIT, _MRP and _WEAVE_01 / 02): the store fields as levels, the MS_ columns below
    scm = mrst.spec(name, have)
    if scm:
        cat_base["cols"] += [c for c, _l in scm]
        dims += [c for c, _l in scm]
        label.update(scm)
        src = mrst.with_store(src, scm)
    added = src if src != plain_src else None   # the FROM with every joined column: a fast copy holds them itself
    if ts or any(_psf_sql(c, have) for c in meas):
        full = _sqft_src(src, _q(tuple(name.split("."))), ts)
    else:
        full = src
    # 24-Dec-2026: the area join only where a PSF total asks for it (not for plain rows, value lists or other totals)
    area = {c["id"] for c in meas_cols if re.search(r"\bY_(SQFT|AREA_\w+)\b", c["sql"])}

    def source(ready, keys=None):
        return full if keys is None or area & set(keys) else src

    types = {c: t for c, t, _s in cols}
    sess = next((c for c in _SESS_COLS if c in dims and types.get(c) == "TEXT"), None)
    rdate = "REPORT_DATE" if types.get("REPORT_DATE") == "DATE" else None
    cache = {"at": 0.0, "val": None}
    lock = threading.Lock()

    def meta(refresh=False):
        with lock:
            if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
                return cache["val"]
            _n2, t = _read(f"SELECT TABLE_TYPE, ROW_COUNT, TO_VARCHAR(LAST_ALTERED, 'YYYY-MM-DD'), TO_VARCHAR(LAST_ALTERED)"
                           f" FROM {DB}.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s", [sch, tbl])
            t = t[0] if t else ("", None, None, None)
            as_of = t[2] or time.strftime("%Y-%m-%d")
            ready = {"run_id": None, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": t[3],
                     "rows": int(t[1] or 0), "error": None, "build_id": str(t[3] or as_of)}
            kind = "view" if "VIEW" in str(t[0]).upper() else "table"
            if sess:
                _n3, runs = _read(f"SELECT {sess}, {f'MAX({rdate})' if rdate else 'NULL'}, COUNT(*) FROM {_q((_db, sch, tbl))}"
                                  f" WHERE {sess} IS NOT NULL GROUP BY 1 ORDER BY 1 DESC")
                opts = _sess_options(runs)
                ex.pick = {"key": SESS_KEY, "col": sess, "label": "ARS session", "default": opts[0]["value"], "options": opts, "multi": True,
                           "follow": True, "level": sess, "date": rdate} if opts else None
                if kind == "view" and opts:   # a view's LAST_ALTERED does not move with its data: kept answers follow the runs
                    ready["build_id"] = "|".join(f"{r[0]}:{r[2]}" for r in sorted(runs, key=lambda r: str(r[0]), reverse=True)[:15])
            val = {"ready": ready, "latest": ready, "history": [ready], "cat": dict(cat_base),
                   "notices": [f"Snowflake {kind} {name}, read as it is. Text / date / code columns are the drill levels and "
                               f"Detail columns; number columns are the value columns (summed in TOTAL, SUB TOTAL and the tree)."]}
            cache.update(at=time.time(), val=val)
            return val

    levels = collections.OrderedDict((d, (label.get(d, d), d, None)) for d in dims)
    lv = list(levels)
    lv4 = [x for x in lv if x != sess][:4]   # the session is the dropdown's: not a step of the opening drill path
    ex = Explorer(
        key="sfx-" + slug(name), prefix=x_prefix(name), name=tbl, read=_read, connect=_connect, meta=meta,
        source=source, source_label=name, levels=levels,
        presets={"store": lv4, "product": lv4}, cfg_table=_cfg_table(name),
        default_cols=[c["id"] for c in meas_cols[:60]], tile_sql={},
        grain=list(alct.KEYS[name]) if alct.spec(name, have) else lv[:4],   # those two tables' real row key
        first_dims=([(CO_HV, CO_HV_LABEL)] if co else []) + ([("PIC_URL", "PIC URL")] if pic else []),
        search=lv[:8], rank_sql="COUNT(*)", sort_re=r"^" + re.escape(meas[0] if meas else "N_ROWS") + r"$",
        file_stem=tbl[:40], rebuild=None, pick=None, unique_grain=True)
    ex.row_source = lambda ready: src   # a row shows its own value of every column: no area needed
    ex.data_from = fast.answered_by
    ex.par_count = True   # the page and its row count run side by side
    if scm:
        mrst.attach(ex, _read, name)
    if mrdc.spec(name, cat_base["cols"]):   # 24-Dec-2026 (Nikhil: the "MR-DC-MJ" Excel layout in the reports of T_DC_MJ, _RNG_SEG, _FAB_MVGR_01, _02, _SZ, _CLR, _FIT, _WEAVE_01, _WEAVE_02 and _MERGE_VND)
        mrdc.attach(ex, _read, name)
    if alct.spec(name, cat_base["cols"]):   # 30-Dec-2026 (Nikhil: the allocation layout TEMPLATE ST-MJ.xlsx in the reports of ALC_ARS_RUN_GRID and ALC_ST_MJ_LATEST)
        alct.attach(ex, _read, name)
    ex.meta_fn = _quick_meta(ex, ex.meta_fn)
    # 24-Dec-2026: the table's copy on this server answers when it is switched on in /mis/fast-copy (mis_fast_copy)
    base = _q(tuple(name.split(".")))
    ex.fast_spec = {"src": plain_src, "full": full.replace(added, plain_src) if added else full, "base": base, "cols": set(cat_base["cols"]),
                    "area": ST_MJ_AREA if ts else None}
    ex._sfx_co = bool(co)
    if added:   # Snowflake makes the joins for the download; the copy is made again when a table they read changes
        main, more = base, []
        if co:
            main = f"(SELECT t.*, {co[0]} FROM {main} t{co[1]})"
            more += [ref_tr.DC_MJ_GEN_CLR_TR.table, ref_tr.DC_MJ_TR.table]
        if scm:   # 26-Dec-2026: the store fields of T_ST_MJ and its nine finer tables
            main = mrst.with_store(main, scm)
            more += [t for t, _c in mrst.sides(name)]   # and the tables the layout's columns are worked out from
        ex.fast_spec.update(joined=added, main=f"SELECT * FROM {main}", more=more)
    if mrdc.spec(name, cat_base["cols"]):   # 28-Dec-2026: the DC layout's columns are worked out in the copy too
        ex.fast_spec.update(more=[*(ex.fast_spec.get("more") or []), *mrdc.copy_tables(name)], plan=mrdc.PLAN_TABLES)
    if alct.spec(name, cat_base["cols"]):   # its columns worked out in the copy; kept in the order of the session picked
        ex.fast_spec.update(more=[*(ex.fast_spec.get("more") or []), *alct.copy_tables(name)], order=list(alct.KEYS[name]),
                            wait=8)   # the versions of three tables take 4 - 6 s; the page itself 9 s from Snowflake
    if co:
        ex.read = fast.reader(ex, name, lambda sql, params=None: _read(_lighten(sql, joined, plain_src), params))
    else:
        ex.read = fast.reader(ex, name, _read)
    ex.row_filters = True   # a grid row = a table row, but no known key: SUB TOTAL takes the column filters row by row
    return ex


def _col_check(name, ex):
    """Build the explorer again when the table's column list has changed."""
    try:
        raw, _CHK[name] = _columns_at(name)
        # CO_HV was left out because a snapshot could not be read then: build again once it can
        co = not getattr(ex, "_sfx_co", True) and _co_hv(ex.fast_spec["cols"]) is not None
        if not raw or (raw == getattr(ex, "_sfx_sig", raw) and not co):
            return
        with _XL:
            if _EX.get(name) is ex:
                new = _build(name, raw)
                new._sfx_sig = raw
                _EX[name] = new
                try:
                    eng.REGISTRY.remove(ex)   # the preset library walks REGISTRY: the old one must not linger
                except ValueError:
                    pass
    except Exception as e:   # noqa: BLE001 - Snowflake not answering: keep serving the explorer we have
        print(f"{name}: column check failed ({str(e)[:200]})", flush=True)


def explorer(key: str, must=True):
    """The explorer of an added object by name or slug ('reporting.t_x' / 'V2RETAIL.REPORTING.T_X'), built once."""
    try:
        name = ".".join(_fqn(key))
    except HTTPException:
        if must:
            raise
        return None
    if name in STACKED:   # no table of its own: reads its tables' columns itself
        with _XL:
            if name not in _EX:
                _EX[name] = STACKED[name].build(_read, _connect, _safe, x_prefix(name), _cfg_table(name))
            return _EX[name]
    ex = _EX.get(name)
    if ex is not None and time.time() - _CHK.get(name, 0.0) < COL_CHECK_S:
        return ex
    if ex is not None:
        # COLUMN CHANGES (18-Dec-2026, Nikhil: "added a few more columns to the view - update V2Pulse so I can select them"):
        # the column list used to be read once per server process, so a column DFS added later never showed until a
        # restart. Every COL_CHECK_S one INFORMATION_SCHEMA read compares it; a changed list builds the explorer again (the
        # admin's columns / names / formats and every preset live in Snowflake, keyed by column id - they carry over).
        # 24-Dec-2026: compared in a thread (~1 s) - this caller gets the explorer there is
        _CHK[name] = time.time()
        threading.Thread(target=_col_check, args=(name, ex), name="sfx-cols", daemon=True).start()
        return ex
    with _XL:
        ex = _EX.get(name)
        if ex:
            return ex
        if name not in registered() and name not in registered(refresh=True):
            if must:
                raise HTTPException(404, f"{name} has not been added by an MIS admin.")
            return None
        raw, at = _columns_at(name)
        ex = _EX[name] = _build(name, raw)
        ex._sfx_sig = raw
        _CHK[name] = at
        return ex


def ensure_all():
    """Every added object's explorer in this process (the preset library lists their saved presets)."""
    for n in [*registered(), *STACKED]:
        try:
            explorer(n, must=False)
        except Exception:   # noqa: BLE001 - a dropped table must not break the library
            pass


class _Dispatch:
    """ASGI: /api/v1/mis/sf-x/<slug>/<route> -> that explorer's router (its own auth / grant checks run as usual)."""

    async def __call__(self, scope, receive, send):
        from starlette.responses import JSONResponse
        parts = scope.get("path", "")[len(X_PREFIX) + 1:].split("/", 1)
        try:
            ex = explorer(parts[0])
        except HTTPException as e:
            await JSONResponse({"detail": e.detail, "title": "Not available", "status": e.status_code}, status_code=e.status_code)(scope, receive, send)
            return
        await ex.router(scope, receive, send)


def _warm_once():
    """24-Dec-2026: the Snowflake sign-ins (3 s each), column lists and metas before the first visitor needs them (it was ~12 s)."""
    from concurrent.futures import ThreadPoolExecutor
    try:
        with ThreadPoolExecutor(max_workers=3) as tp:   # three connections: page, row count and totals run side by side
            list(tp.map(lambda _i: _read("SELECT SYSTEM$WAIT(1)"), range(3)))
    except Exception as e:   # noqa: BLE001 - a warm-up never breaks the pages
        print(f"sf-table warm-up: {str(e)[:200]}", flush=True)
        return
    for n in [*registered(), *OWN]:
        try:
            ex = explorer(n, must=False)
            if ex:
                ex.meta_fn(False)
                ex.config()
                fast.prime(ex, n, _read)
        except Exception as e:   # noqa: BLE001 - a dropped table must not stop the others
            print(f"sf-table warm-up {n}: {str(e)[:200]}", flush=True)
    for n, exs in fast.reports().items():
        fast.prime(exs[0], n, _read)


def mount(app):
    """Add the dispatcher route to the app (called once from app.py)."""
    fast.watch()
    t = threading.Timer(5, _warm_once)
    t.daemon = True
    t.start()
    from starlette.routing import Route
    app.router.routes.append(Route(X_PREFIX + "/{slug}/{rest:path}", endpoint=_Dispatch()))
