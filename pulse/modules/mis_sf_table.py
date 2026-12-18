"""SNOWFLAKE TABLES / VIEWS AS PRESETS (18-Dec-2026, Nikhil: "Add presets shows only already created presets - I need to
search Snowflake, table or view, e.g. V2RETAIL.SILVER.VW_MIS_DAY_WISE_RXL_SUMMARY, REPORTING.T_CR_MAJOR_CATEGORY_REPORT -
select and add").

An MIS ADMIN searches V2RETAIL's tables and views and ADDS one. From then on it is offered with the presets everywhere a
preset can go - CENTRAL-REPORTS folders, Publish to Report library, tabs - as the pseudo preset (SF_API, "SF",
"V2RETAIL.SCHEMA.NAME"). It opens on /mis/sf-table?t=<name>: a READ-ONLY data grid (every column, paging, sort, column
filters, search); Excel download only for users with mis.export.

Decisions (18-Dec-2026): only mis.admin searches / adds; only the V2RETAIL database; only ADDED objects can be read here
(an MIS user cannot read any other table through these routes); people without MIS access read an added object only
while it is published in a Report library folder they can see (report_presets.grant_ok).

Register: V2RETAIL.PULSE.MIS_SF_OBJECT (made on the first add).
API: /api/v1/mis/sf-table/{search, add, list, columns, rows, export} - rows / columns / export take ?t=<name>.
"""
import io
import re
import threading
import time
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .. import audit
from ..iam.context import Ctx
from ..web import require
from . import mis_explorer_engine as eng
from .mis_var_explorer import NOW_IST

SF_API = "/api/v1/mis/sf-table"
SF_OWNER = "SF"
PAGE = "/mis/sf-table"
DB = "V2RETAIL"
T_REG = "V2RETAIL.PULSE.MIS_SF_OBJECT"
MAX_PAGE = 500
MAX_EXPORT = 200_000
_read, _connect = eng.make_reader("mis-sf-table")
router = APIRouter(prefix=SF_API, tags=["mis"])
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*$")


def page_of(name: str) -> str:
    return PAGE + "?t=" + name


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


def as_presets() -> dict:
    """The added objects in the shape of mis_preset_library._all_presets: {(api, owner, name): {...}}."""
    out = {}
    for n, o in registered().items():
        out[(SF_API, SF_OWNER, n)] = {"api": SF_API, "owner": SF_OWNER, "owner_name": "Snowflake " + (o["type"] or "table").lower(),
                                      "name": n, "saved_at": o["added_at"], "report": "Snowflake table / view", "page": page_of(n)}
    return out


def _need_registered(t: str) -> str:
    name = ".".join(_fqn(t))
    if name not in registered() and name not in registered(refresh=True):
        raise HTTPException(404, f"{name} has not been added by an MIS admin.")
    return name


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


# ── the read-only grid ──
_CC: dict = {}


def _columns(name: str) -> list:
    hit = _CC.get(name)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    _db, sch, tbl = name.split(".")
    _n, rows = _read(f"SELECT COLUMN_NAME, DATA_TYPE FROM {DB}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s"
                     f" ORDER BY ORDINAL_POSITION", [sch, tbl])
    cols = [{"name": r[0], "type": r[1], "num": str(r[1]).upper() in ("NUMBER", "FLOAT", "DECIMAL", "INTEGER", "DOUBLE", "REAL")}
            for r in rows]
    _CC[name] = (time.time(), cols)
    return cols


@router.get("/columns")
def columns(t: str, ctx: Ctx = Depends(require("mis.view"))):
    name = _need_registered(t)
    o = registered().get(name) or {}
    return {"name": name, "type": o.get("type"), "columns": _columns(name), "can_export": ctx.can("mis.export")}


class RowsIn(BaseModel):
    page: int = Field(1, ge=1)
    size: int = Field(100, ge=10, le=MAX_PAGE)
    sort: str | None = None
    desc: bool = False
    q: str | None = Field(None, max_length=100)
    filters: dict[str, str] = Field(default_factory=dict)


def _where(cols, body):
    by = {c["name"]: c for c in cols}
    where, params = [], []
    for k, v in (body.filters or {}).items():
        v = str(v or "").strip()
        if k in by and v:
            where.append(f'TO_VARCHAR("{k}") ILIKE %s')
            params.append("%" + v + "%")
    if body.q and body.q.strip():
        txt = [c["name"] for c in cols][:60]
        where.append("(" + " OR ".join(f'TO_VARCHAR("{c}") ILIKE %s' for c in txt) + ")")
        params += ["%" + body.q.strip() + "%"] * len(txt)
    return (" WHERE " + " AND ".join(where)) if where else "", params


def _order(cols, body):
    if body.sort and body.sort in {c["name"] for c in cols}:
        return f' ORDER BY "{body.sort}" {"DESC" if body.desc else "ASC"} NULLS LAST'
    return ""


def _cell(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray)):
        return v.hex()
    return v


@router.post("/rows")
def rows(t: str, body: RowsIn, ctx: Ctx = Depends(require("mis.view"))):
    """One page of the table / view, read only (filters: contains, case ignored)."""
    name = _need_registered(t)
    cols = _columns(name)
    w, p = _where(cols, body)
    src = _q(tuple(name.split(".")))
    _n, cnt = _read(f"SELECT COUNT(*) FROM {src}{w}", p)
    _n, data = _read(f"SELECT * FROM {src}{w}{_order(cols, body)} LIMIT {int(body.size)} OFFSET {(int(body.page) - 1) * int(body.size)}", p)
    return {"name": name, "total": int(cnt[0][0]) if cnt else 0, "page": body.page, "size": body.size,
            "columns": [c["name"] for c in cols], "rows": [[_cell(v) for v in r] for r in data]}


@router.post("/export")
def export(t: str, body: RowsIn, request: Request, ctx: Ctx = Depends(require("mis.export"))):
    """Excel of the table / view as filtered and sorted (up to 200,000 rows) - MIS export rights only."""
    import xlsxwriter
    name = _need_registered(t)
    cols = _columns(name)
    w, p = _where(cols, body)
    _n, data = _read(f"SELECT * FROM {_q(tuple(name.split('.')))}{w}{_order(cols, body)} LIMIT {MAX_EXPORT}", p)
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True, "constant_memory": True, "strings_to_formulas": False})
    ws = wb.add_worksheet(name.split(".")[-1][:31])
    hd = wb.add_format({"bold": True, "bg_color": "#E8EEF9", "border": 1})
    for j, c in enumerate(cols):
        ws.write(0, j, c["name"], hd)
    for i, r in enumerate(data, 1):
        for j, v in enumerate(r):
            v = _cell(v)
            if v is not None:
                ws.write(i, j, v)
    ws.freeze_panes(1, 0)
    wb.close()
    buf.seek(0)
    audit.action_now(ctx, "mis.sf_table.export", "snowflake", name, {"rows": len(data)}, req=request)
    fn = name.split(".")[-1] + "_" + date.today().strftime("%Y%m%d") + ".xlsx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{fn}"'})
