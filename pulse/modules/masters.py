"""Masters library: a catalog of master-data sets, each read from one curated Snowflake view in
V2RETAIL.PULSE and browsed with server-side search, column filters, sorting and paging (masters can
have hundreds of thousands of rows, so nothing is paged in memory). Row scope is applied server-side
for scoped masters. Opening, exporting and every catalog change are logged.

Folder trees for masters (Central + one per department) are served by the shared folder engine in
reports.py under /api/v1/masters/trees, /tree, /folders, ...
"""
import csv
import glob
import io
import os
import json
import re
import threading
import traceback
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from .. import audit, db
from ..config import settings
from ..data import gateway
from ..iam.context import Ctx
from ..web import envelope, require
from . import focus_menu
from . import masters_catalog as cat
from .reports import _create_folder, _roles_ok, can_see_tree

router = APIRouter(prefix="/api/v1")
VIEW = require("masters.view")

COL = re.compile(r"^[A-Z_][A-Z0-9_]*$")
OPS = {"eq", "ne", "contains", "starts", "in", "empty", "notempty", "gt", "gte", "lt", "lte"}
BLANKS = "(Blanks)"           # 08-Dec-2026: filter pickers list empty cells as this value; an 'in' filter with it matches null / ''
PAGE_SIZES = (25, 50, 100, 250, 500)
EXPORT_MAX_ROWS = 200_000
MASTER_RATE_PER_HOUR = 600   # browsing pages through a master is many small queries; cache hits are free
EXECUTOR = None              # tests inject a fake Snowflake here


# ---------------------------------------------------------------- access
def _visible(m: dict, ctx: Ctx) -> bool:
    if m["status"] == "deprecated" and not ctx.can("masters.manage"):
        return False
    if m["status"] == "draft" and not ctx.can("masters.manage"):
        return False
    if not _roles_ok(m["audience_roles"], ctx, "masters") and not ctx.can("masters.manage"):
        return False
    # Department masters: own department(s), or anyone allowed to see every department's masters.
    if m["layer"] == "department" and m["owner_dept"] and not ctx.can("masters.manage"):
        return can_see_tree(ctx, "dept:" + m["owner_dept"], "masters") or _filed_where_visible(m, ctx)
    return True


def _filed_where_visible(m, ctx) -> bool:
    """A department master filed into a tree the user can see (e.g. Central) is visible to them."""
    trees = m.get("_trees")
    if trees is None:
        with db.tx() as cur:
            cur.execute("select distinct f.tree from nav.item i join nav.folder f on f.id = i.folder_id"
                        " where i.master_id = %s and not f.is_archived", (m["id"],))
            trees = [r["tree"] for r in cur.fetchall()]
    return any(can_see_tree(ctx, t, "masters") for t in trees)


def _master(cur, code: str, ctx: Ctx) -> dict:
    cur.execute("select * from mst.master where code = %s", (code,))
    m = cur.fetchone()
    if not m or not _visible(m, ctx):
        raise HTTPException(404, "Master not found.")
    return m


def _shape(m: dict, ctx: Ctx, full: bool = False) -> dict:
    out = {k: m[k] for k in ("code", "name", "description", "layer", "owner_dept", "steward_name", "sensitivity",
                             "status", "tags", "row_count", "refresh_note")}
    out["id"] = str(m["id"])
    out["profiled_at"] = m["profiled_at"].isoformat() if m["profiled_at"] else None
    out["updated_at"] = m["updated_at"].isoformat() if m["updated_at"] else None
    out["scoped"] = bool(m["scope_column"])
    out["column_count"] = len([c for c in m["columns"] if not c.get("hidden")])
    if full:
        out.update({"columns": m["columns"], "default_sort": m["default_sort"], "scope_column": m["scope_column"],
                    "source_object": m["source_object"], "audience_roles": m["audience_roles"],
                    "cache_seconds": m["cache_seconds"], "profile_error": m["profile_error"],
                    "can_export": ctx.can("masters.export"), "can_manage": ctx.can("masters.manage")})
    return out


# ---------------------------------------------------------------- catalog
@router.get("/masters/catalog")
def catalog(q: str = "", layer: str = "", owner_dept: str = "", ctx: Ctx = Depends(VIEW)):
    q = q.strip().lower()
    with db.tx() as cur:
        cur.execute("select m.*, coalesce((select array_agg(distinct f.tree) from nav.item i join nav.folder f"
                    " on f.id = i.folder_id where i.master_id = m.id and not f.is_archived), '{}') _trees"
                    " from mst.master m order by m.layer, m.owner_dept nulls first, m.name")
        rows = cur.fetchall()
    out = []
    for m in rows:
        if not _visible(m, ctx):
            continue
        if layer and m["layer"] != layer or owner_dept and m["owner_dept"] != owner_dept:
            continue
        hay = " ".join([m["code"], m["name"], m["description"], " ".join(m["tags"])]).lower()
        if q and q not in hay:
            continue
        out.append(_shape(m, ctx))
    return envelope(out)


@router.get("/masters/{code}")
def detail(code: str, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        m = _master(cur, code, ctx)
        cur.execute("select f.tree, f.id, f.path from nav.item i join nav.folder f on f.id = i.folder_id"
                    " where i.master_id = %s and not f.is_archived", (m["id"],))
        places = []
        for p in cur.fetchall():
            if not can_see_tree(ctx, p["tree"], "masters"):
                continue
            ids = [x for x in p["path"].strip("/").split("/") if x]
            cur.execute("select id, name from nav.folder where id = any(%s::uuid[])", (ids,))
            nm = {str(x["id"]): x["name"] for x in cur.fetchall()}
            places.append({"tree": p["tree"], "folder_id": str(p["id"]), "path_names": [nm.get(i, "?") for i in ids]})
    out = _shape(m, ctx, full=True)
    out["columns"] = out["columns"] + focus_menu.extra_cols(m["code"])   # not in admin_list: they are never saved
    out["placements"] = places
    out["scope_label"] = ctx.scope_label if m["scope_column"] else None
    return {"data": out}


# 08-Dec-2026 security: CSV formula injection - a text cell starting with = + - @ (or tab / CR) that is not a plain number
# gets a leading apostrophe, so Excel shows it as text instead of running it. Numbers (also "-5" as text) are unchanged.
def csv_safe(v):
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        if v[:1] in ("+", "-") and all(ch in "0123456789.,% +-" for ch in v[1:]):
            return v   # a signed number / percentage such as -1,234.5 or +12%, or a "-" / "--" placeholder
        return "'" + v
    return v


# ---------------------------------------------------------------- query building
def _cols(m) -> list[dict]:
    cols = [c for c in m["columns"] if COL.match(c.get("name", ""))]
    return cols + focus_menu.extra_cols(m["code"]) if m.get("code") in focus_menu.CODES else cols


def _qi(name: str) -> str:
    if not COL.match(name):
        raise HTTPException(422, "Unknown column.")
    return '"%s"' % name


def parse_filters(raw: str, m: dict) -> list[dict]:
    if not raw:
        return []
    try:
        fl = json.loads(raw)
        if not (isinstance(fl, list) and len(fl) <= 20):   # 08-Dec-2026 security: was an assert (dropped under python -O)
            raise ValueError("filters")
    except ValueError:
        raise HTTPException(422, "Filters must be a JSON list of at most 20 conditions.")
    names = {c["name"]: c for c in _cols(m)}
    out = []
    for f in fl:
        if not isinstance(f, dict) or f.get("col") not in names or f.get("op") not in OPS:
            raise HTTPException(422, "Unknown filter column or operator.")
        v = f.get("value")
        if f["op"] in ("empty", "notempty"):
            v = None
        elif f["op"] == "in":
            if not isinstance(v, list) or not v or len(v) > 200:
                raise HTTPException(422, "An 'in' filter needs 1 to 200 values.")
            v = [str(x)[:200] for x in v]
        else:
            if v is None or str(v) == "":
                raise HTTPException(422, "Filter on %s needs a value." % names[f["col"]]["label"])
            v = str(v)[:200]
        out.append({"col": f["col"], "op": f["op"], "value": v, "type": names[f["col"]].get("type", "text")})
    return out


def build_where(m: dict, ctx: Ctx, q: str, filters: list[dict], prefix: str = "__f") -> tuple[str, dict]:
    """prefix: name of the filter binds (__f0, __f1, ...); give another one when two WHEREs go into one statement."""
    parts, binds = [], {}
    pred, sbind = gateway.scope_sql(m["scope_column"], ctx.scope)
    if m["scope_column"]:
        parts.append(pred.replace("upper(%s)" % m["scope_column"], "upper(%s)" % _qi(m["scope_column"])))
        binds.update(sbind)
    q = (q or "").strip()
    if q:
        search = [c for c in _cols(m) if c.get("searchable")]
        if search:
            binds["__q"] = "%" + q.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            parts.append("(" + " or ".join("lower(to_varchar(%s)) like %%(__q)s escape '\\\\'" % _qi(c["name"])
                                           for c in search) + ")")
    for i, f in enumerate(filters):
        col, k = _qi(f["col"]), "%s%d" % (prefix, i)
        num = f["type"] == "number"
        if f["op"] == "empty":
            parts.append("(%s is null or to_varchar(%s) = '')" % (col, col))
        elif f["op"] == "notempty":
            parts.append("(%s is not null and to_varchar(%s) <> '')" % (col, col))
        elif f["op"] == "in":
            vals = [v for v in f["value"] if v != BLANKS]
            keys = []
            for j, v in enumerate(vals):
                binds["%s_%d" % (k, j)] = v
                keys.append("%%(%s_%d)s" % (k, j))
            ors = ["to_varchar(%s) in (%s)" % (col, ", ".join(keys))] if keys else []
            if len(vals) < len(f["value"]):
                ors.append("%s is null or to_varchar(%s) = ''" % (col, col))
            parts.append("(" + " or ".join(ors) + ")")
        elif f["op"] in ("contains", "starts"):
            v = f["value"].lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            binds[k] = ("%" if f["op"] == "contains" else "") + v + "%"
            parts.append("lower(to_varchar(%s)) like %%(%s)s escape '\\\\'" % (col, k))
        else:
            sym = {"eq": "=", "ne": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}[f["op"]]
            if num:
                try:
                    binds[k] = float(f["value"])
                except ValueError:
                    raise HTTPException(422, "Filter value must be a number.")
                parts.append("%s %s %%(%s)s" % (col, sym, k))
            elif f["type"] in ("date", "datetime") and f["op"] in ("gt", "gte", "lt", "lte"):
                binds[k] = f["value"]
                parts.append("%s %s try_to_timestamp(%%(%s)s)" % (col, sym, k))
            else:
                binds[k] = f["value"] if f["op"] not in ("eq", "ne") else f["value"].lower()
                parts.append("lower(to_varchar(%s)) %s %%(%s)s" % (col, sym, k) if f["op"] in ("eq", "ne")
                             else "to_varchar(%s) %s %%(%s)s" % (col, sym, k))
    return (" and ".join(parts) or "1=1"), binds


def _order(m, sort: str, dir_: str) -> str:
    names = {c["name"] for c in _cols(m)}
    keys = [c["name"] for c in _cols(m) if c.get("key")]
    col = sort if sort in names else (m["default_sort"] if m["default_sort"] in names else (keys[0] if keys else None))
    if not col:
        return ""
    d = "desc" if dir_ == "desc" else "asc"
    tie = [k for k in keys if k != col]
    return " order by %s %s nulls last%s" % (_qi(col), d, "".join(", %s" % _qi(k) for k in tie))


def _select_list(m) -> str:
    return ", ".join(_qi(c["name"]) for c in _cols(m))


# GROUPED MASTERS (10-Dec-2026, user, Retail Support > GAP REPORT: "the same table in the ZONE and TERRITORY option - just
# group it and give the summary"): a master whose rows are ITS OWN source view grouped by a few text columns - every other
# NUMBER column of the master summed, STORES = rows in the group, REFRESHED_AT = the newest. No Snowflake object: the FROM
# is a subquery over the store view, so the page is the normal masters grid (filters, sort, columns, paging, Excel) on
# grouped rows. code -> the group columns (blank / null group values show as "-"). The profile job leaves these alone.
GROUPED = {
    "hr-mngmt-gap-zone": ["ZONE", "ZM_NM"], "hr-mngmt-gap-territory": ["TERRITORY", "TERRITORY_NM"],
    "hr-non-mngmt-gap-zone": ["ZONE", "ZM_NM"], "hr-non-mngmt-gap-territory": ["TERRITORY", "TERRITORY_NM"],
}


def _src(m) -> str:
    """What a master's queries read FROM: its view, or for a GROUPED master the view grouped by its group columns."""
    if m.get("code") in focus_menu.CODES:   # 22-Dec-2026: the four FOCUSED MENU reports + their source group
        return focus_menu.src(m["code"], m["source_object"])
    keys = GROUPED.get(m.get("code"))
    if not keys:
        return m["source_object"]
    names = {c["name"]: c for c in _cols(m)}
    nums = [n for n, c in names.items() if c.get("type") == "number" and n not in keys and n != "STORES"]
    parts = ["coalesce(nullif(trim(to_varchar(%s)), ''), '-') as %s" % (_qi(k), _qi(k)) for k in keys]
    if "STORES" in names:
        parts.append('count(*) as "STORES"')
    parts += ["sum(%s) as %s" % (_qi(n), _qi(n)) for n in nums]
    if "REFRESHED_AT" in names:
        parts.append('max("REFRESHED_AT") as "REFRESHED_AT"')
    return "(select %s from %s group by %s)" % (", ".join(parts), m["source_object"], ", ".join(_qi(k) for k in keys))


def _key(m, ctx, *rest):
    return [m["source_object"] + ("#" + m["code"] if m.get("code") in GROUPED else
                                 "#" + m["code"] + focus_menu.VERSION if m.get("code") in focus_menu.CODES else ""),
            m["updated_at"].isoformat() if m["updated_at"] else "", "ALL" if ctx.scope.all
            else sorted(ctx.scope.sites) if m["scope_column"] else "-", *rest]


# ---------------------------------------------------------------- data
@router.get("/masters/{code}/rows")
def rows(code: str, request: Request, q: str = "", filters: str = "", sort: str = "", dir: str = "asc", page: int = 1,
         size: int = 100, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        m = _master(cur, code, ctx)
    size = size if size in PAGE_SIZES else 100
    page = max(1, min(page, 100_000))
    fl = parse_filters(filters, m)
    where, binds = build_where(m, ctx, q, fl)
    sql = ('select %s, count(*) over () as "__TOTAL" from %s where %s%s limit %d offset %d'
           % (_select_list(m), _src(m), where, _order(m, sort, dir), size, (page - 1) * size))
    try:
        res = gateway.run_sql("master:" + code, sql, binds, _key(m, ctx, q.strip().lower(), fl, sort, dir, page, size),
                              ctx.user_id, cache_seconds=m["cache_seconds"], max_rows=size, bucket="mst",
                              limit=MASTER_RATE_PER_HOUR, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    cols = [c.lower() for c in res["columns"]]
    # count(*) over () rides on every row; a page past the end has no rows and reports 0.
    total = res["rows"][0][cols.index("__total")] if res["rows"] and "__total" in cols else 0
    names = [c["name"] for c in _cols(m)]
    out = []
    for r in res["rows"]:
        d = dict(zip(cols, r))
        out.append({n: d.get(n.lower()) for n in names})
    if page == 1 and not q and not fl:
        audit.action_now(ctx, "master.open", "master", code, {"rows": total}, req=request)
    return envelope(out, as_of=res["as_of"], cache_hit=res["cache_hit"], total=int(total or 0), page=page, size=size,
                    pages=max(1, -(-int(total or 0) // size)), scope=ctx.scope_label if m["scope_column"] else None)


@router.get("/masters/{code}/values")
def values(code: str, column: str, q: str = "", filters: str = "", search: str = "", ctx: Ctx = Depends(VIEW)):
    """Up to 100 most common values of one column (within the caller's scope), for filter pickers.
    03-Dec-2026: optional `filters` (same JSON as /rows) -> counts follow the page's other filters
    (used by the dropdown add-on pulse-salesgap.js); without it nothing changes (same SQL, same cache key).
    16-Dec-2026: optional `search` = the page's search box, so the Masters column picker lists only the values left
    under the page's search + the OTHER columns' filters (Excel-style)."""
    with db.tx() as cur:
        m = _master(cur, code, ctx)
    col = next((c for c in _cols(m) if c["name"] == column and c.get("filterable", True)), None)
    if not col:
        raise HTTPException(422, "Unknown column.")
    fl = parse_filters(filters, m)
    search = (search or "").strip()
    where, binds = build_where(m, ctx, search, fl)
    if search:
        fl = fl + [{"col": "__search", "op": "eq", "value": search.lower()}]   # only in the cache key below
    if q.strip():
        binds["__vq"] = "%" + q.strip().lower().replace("%", "\\%").replace("_", "\\_") + "%"
        where += " and lower(to_varchar(%s)) like %%(__vq)s escape '\\\\'" % _qi(column)
    # 08-Dec-2026: empty cells (null or '') come back as one BLANKS value, always kept inside the 100
    # (Excel-style "(Blanks)" in the picker); a value search (q) still skips them as before.
    sql = ("select iff(%s is null or to_varchar(%s) = '', %%(__blk)s, to_varchar(%s)) as \"VALUE\", count(*) as \"N\""
           ' from %s where %s group by 1 order by iff("VALUE" = %%(__blk)s, 0, 1), 2 desc, 1 limit 100'
           % (_qi(column), _qi(column), _qi(column), _src(m), where))
    binds["__blk"] = BLANKS
    try:
        res = gateway.run_sql("master:%s:values" % code, sql, binds,
                              _key(m, ctx, "values2", column, q.strip().lower(), *([fl] if fl else [])),
                              ctx.user_id, cache_seconds=max(m["cache_seconds"], 1800), max_rows=100,
                              bucket="mstv" if fl else "mst",   # filtered counts never use up the page's own row budget
                              limit=MASTER_RATE_PER_HOUR * 2 if fl else MASTER_RATE_PER_HOUR, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    cols = [c.lower() for c in res["columns"]]
    return {"data": [{"value": dict(zip(cols, r)).get("value"), "count": dict(zip(cols, r)).get("n")} for r in res["rows"]]}


@router.get("/masters/{code}/emptycols")
def empty_cols(code: str, q: str = "", filters: str = "", ctx: Ctx = Depends(VIEW)):
    """09-Dec-2026 (user, Planning > PLANNOGRAM & DPN: "when I filter MAJ CAT, the columns that contain 0 or blank should
    hide"): the columns that are 0 / blank on EVERY row matching the page's search + filters (not only the page on screen) -
    numbers 0 or null, text and dates null, '' or '0' (DFS's ST BOM grid rule). Read by pulse-hidezero.js."""
    with db.tx() as cur:
        m = _master(cur, code, ctx)
    cols = [c for c in _cols(m) if not c.get("hidden")]
    fl = parse_filters(filters, m)
    where, binds = build_where(m, ctx, q, fl)
    nz = ", ".join('count_if(%s) as "%s"' % (
        ("coalesce(%s, 0) <> 0" % _qi(c["name"])) if c.get("type") == "number"
        else ("coalesce(trim(to_varchar(%s)), '') not in ('', '0')" % _qi(c["name"])), c["name"]) for c in cols)
    sql = 'select count(*) as "__N", %s from %s where %s' % (nz, _src(m), where)
    try:
        res = gateway.run_sql("master:%s:empty" % code, sql, binds, _key(m, ctx, "emptycols", q.strip().lower(), fl),
                              ctx.user_id, cache_seconds=max(m["cache_seconds"], 900), max_rows=1, bucket="mstv",
                              limit=MASTER_RATE_PER_HOUR * 2, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    names = [c.lower() for c in res["columns"]]
    row = dict(zip(names, res["rows"][0])) if res["rows"] else {}
    n = int(row.get("__n") or 0)
    return {"rows": n, "empty": [c["name"] for c in cols if n and not int(row.get(c["name"].lower()) or 0)]}


@router.get("/masters/{code}/summary")
def summary(code: str, by: str, q: str = "", filters: str = "", ctx: Ctx = Depends(VIEW)):
    """10-Dec-2026 (user, Retail Support > GAP REPORT > MANAGEMENT GAP REPORT: "add ZONE, TERRITORY and STORE - 3 buttons
    for 3 summary views of the whole data"): the master's rows (same search + filters + scope as /rows) grouped by `by` -
    1 to 3 of its text columns, comma-separated (e.g. TERRITORY,TERRITORY_NM) - with every NUMBER column summed and a row
    count. Every group, no paging (capped at 5,000). Read by pulse-mgapsum.js. No data change."""
    with db.tx() as cur:
        m = _master(cur, code, ctx)
    known = {c["name"]: c for c in _cols(m) if not c.get("hidden")}
    keys = [k.strip() for k in (by or "").split(",") if k.strip()]
    if not (1 <= len(keys) <= 3) or any(k not in known or known[k].get("type") == "number" for k in keys):
        raise HTTPException(422, "by must be 1 to 3 text columns of this master.")
    nums = [c["name"] for c in known.values() if c.get("type") == "number"]
    fl = parse_filters(filters, m)
    where, binds = build_where(m, ctx, q, fl)
    gk = ", ".join(_qi(k) for k in keys)
    agg = ", ".join(['count(*) as "__ROWS"'] + ['sum(%s) as %s' % (_qi(n), _qi(n)) for n in nums])
    sql = "select %s, %s from %s where %s group by %s order by %s limit 5000" % (gk, agg, _src(m), where, gk, gk)
    try:
        res = gateway.run_sql("master:%s:summary" % code, sql, binds, _key(m, ctx, "summary", keys, q.strip().lower(), fl),
                              ctx.user_id, cache_seconds=max(m["cache_seconds"], 300), max_rows=5000, bucket="mstv",
                              limit=MASTER_RATE_PER_HOUR * 2, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    cols = [c.lower() for c in res["columns"]]
    names = keys + ["__ROWS"] + nums
    out = [{n: dict(zip(cols, r)).get(n.lower()) for n in names} for r in res["rows"]]
    return envelope(out, as_of=res["as_of"], cache_hit=res["cache_hit"], by=keys, numbers=nums)


# 14-Dec-2026 (user, WAREHOUSE > LORRY RUNNING KM DC TO HUB / HUB TO STORE: "if user chooses any filter data the card
# will show data accordingly"): the 4 KPI cards of the lorry masters over the SAME search + filters + scope as /rows.
# "d" = the newest RUN_DATE left after the filters, "m" = 1st of that month to that day - the measures the unfiltered
# cards read from the bi datasets (scm_lorry_running_km*), same keys, productivity as a fraction. Read by the Masters
# page only while the table has a search or filter. No data change.
# 16-Dec-2026 (user, screenshots of DATE on 13/14/15-Dec: "month to date" 29.3K -> 15.5K -> 23.8K): with a DATE filter the
# "m" part ran over the filtered rows, i.e. that one day only. "m" now keeps every filter EXCEPT the RUN_DATE ones, so it is
# the 1st of the month to "d" for the same lorries / search / other filters; "d" (the day cards) is unchanged.
# 16-Dec-2026 (V64150: "if user select the date range ... show the act km [of that range], not month till date; by default
# till date"): + "r" = every filter incl. the RUN_DATE range, over all its days, with its first / last day (r_from / r_to);
# "ranged" says a RUN_DATE filter is on. The page's Act km card reads "r" then, else "m".
# 16-Dec-2026 (V64150: avg km per vehicle as two cards TD / MTD that do NOT follow the date range, only the vehicle
# filters; + a card of the vehicles whose Act km is zero - over the selected dates, by default month to date):
# "td" / "tm" = the newest day / its month to date over every filter except RUN_DATE; "zero_r" / "zero_m" = vehicles
# whose Act km sums to 0 over the filtered rows / that month to date.
# 21-Dec-2026 (V64150: "i donot need two cards i need one card which will show the mtd as default and change with the date
# selection"): the page shows one Avg km per vehicle card - "tm" (MTD) by default, "r" (the selected dates) with a DATE filter.
LORRY_KPI = {"scm-lorry-running-km", "scm-lorry-running-km-dc-hub", "scm-lorry-running-km-hub-store"}
_LORRY_MEAS = [("lorries", 'count(distinct f."LORRY_NO")'), ("lorry_days", 'sum(f."LORRY_CNT")'),
               ("running_days", 'sum(f."RUNNING_CNT")'), ("hold_days", 'sum(f."HOLD_CNT")'),
               ("bgt_km", 'sum(f."BGT_KM")'), ("act_km", 'sum(f."ACT_KM")'),
               ("productivity", 'sum(f."ACT_KM") / nullif(sum(f."BGT_KM"), 0)'),
               ("b_zero", 'sum(f."B_ZERO")'), ("b_lt25", 'sum(f."B_LT25")'), ("b_25_49", 'sum(f."B_25_49")'),
               ("b_50_74", 'sum(f."B_50_74")'), ("b_75_94", 'sum(f."B_75_94")'), ("b_ge95", 'sum(f."B_GE95")'),
               # 23-Dec-2026 (V64150: the DASHBOARD sheet of 01-LORRY RUNNING KM REPORT -DEC-2026.xlsx on DC TO HUB):
               # its TOTAL HOLD VEHICLE = lorries whose Act km on the day is under 50 (COUNTIF "<50")
               ("lt50", 'count(distinct case when coalesce(f."ACT_KM", 0) < 50 then f."LORRY_NO" end)'),
               # 31-Dec-2026 (V64150: "18 will be shown in the hold card and in description mention hold and GPS problem"): the Total hold
               # card shows lorry_days - running_days = hold_days + GPS problem (doubtful / pending / invalid km); not lt50, which can take in
               # a running lorry under 50 km. hold_veh = vehicles with a hold day
               ("hold_veh", 'count(distinct case when f."HOLD_CNT" > 0 then f."LORRY_NO" end)')]


@router.get("/masters/{code}/lorrykpi")
def lorry_kpi(code: str, q: str = "", filters: str = "", ctx: Ctx = Depends(VIEW)):
    if code not in LORRY_KPI:
        raise HTTPException(404, "No KPI cards for this master.")
    with db.tx() as cur:
        m = _master(cur, code, ctx)
    fl = parse_filters(filters, m)
    where, binds = build_where(m, ctx, q, fl)
    where_m, binds_m = build_where(m, ctx, q, [f for f in fl if f["col"] != "RUN_DATE"], prefix="__mf")
    binds.update(binds_m)
    meas = ", ".join('%s as "%s"' % (e, k.upper()) for k, e in _LORRY_MEAS)
    # a vehicle count in the LORRIES slot, the other measures null (same columns as the rows above it)
    cnt = "count(*)" + ", null" * (len(_LORRY_MEAS) - 1)
    zero = 'select "LORRY_NO" from %s group by 1 having coalesce(sum("ACT_KM"), 0) = 0'
    sql = ('with f as (select * from %s where %s), g as (select * from %s where %s), d as (select max("RUN_DATE") as dd from f), '
           't as (select max("RUN_DATE") as td from g), '
           'gm as (select g.* from g join t on g."RUN_DATE" between date_trunc(\'month\', t.td) and t.td) '
           "select 'd' as \"K\", max(d.dd) as \"DAY\", min(d.dd) as \"DAY0\", %s from f join d on f.\"RUN_DATE\" = d.dd "
           "union all select 'm', max(d.dd), min(d.dd), %s from g f join d on f.\"RUN_DATE\" between date_trunc('month', d.dd) and d.dd "
           "union all select 'r', max(f.\"RUN_DATE\"), min(f.\"RUN_DATE\"), %s from f "
           "union all select 'td', max(t.td), min(t.td), %s from g f join t on f.\"RUN_DATE\" = t.td "
           "union all select 'tm', max(f.\"RUN_DATE\"), min(f.\"RUN_DATE\"), %s from gm f "
           "union all select 'zr', null, null, %s from (%s) "
           "union all select 'zm', null, null, %s from (%s)"
           % (_src(m), where, _src(m), where_m, meas, meas, meas, meas, meas, cnt, zero % "f", cnt, zero % "gm"))
    try:
        res = gateway.run_sql("master:%s:lorrykpi" % code, sql, binds, _key(m, ctx, "lorrykpi7", q.strip().lower(), fl),
                              ctx.user_id, cache_seconds=max(m["cache_seconds"], 300), max_rows=7, bucket="mstv",
                              limit=MASTER_RATE_PER_HOUR * 2, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    cols = [c.lower() for c in res["columns"]]
    got = {str(dict(zip(cols, r)).get("k")): dict(zip(cols, r)) for r in res["rows"]}
    day = None if (got.get("d") or {}).get("day") is None else str(got["d"]["day"])[:10]
    keys = [k for k, _ in _LORRY_MEAS]

    def part(r):
        r = r or {}
        return {"columns": [{"key": k} for k in keys],
                "rows": [[None if r.get(k) is None else float(r[k]) for k in keys]]}
    rr = got.get("r") or {}
    iso = lambda v: None if v is None else str(v)[:10]   # noqa: E731
    return {"data": {"day": day, "d": part(got.get("d")), "m": part(got.get("m")),
                     "ranged": any(f["col"] == "RUN_DATE" for f in fl), "r": part(rr),
                     "r_from": iso(rr.get("day0")), "r_to": iso(rr.get("day")),
                     # vehicle cards, the date range left out: TD = the newest day, MTD = its 1st to it
                     "td": part(got.get("td")), "tm": part(got.get("tm")), "t_day": iso((got.get("td") or {}).get("day")),
                     # vehicles whose Act km adds up to 0: over the selected dates (zr) / month to date (zm)
                     "zero_r": (got.get("zr") or {}).get("lorries"), "zero_m": (got.get("zm") or {}).get("lorries")}}


def _scales(m, ctx) -> dict:
    """Decimal places of each NUMBER column of the master's view (PROD_Q NUMBER(18,3) -> 3), so the Excel
    export shows 1.000 where the report does. Metadata only (no warehouse), cached for a day."""
    parts = m["source_object"].split(".")
    if len(parts) != 3:
        return {}
    sql = ("select column_name, numeric_scale from %s.information_schema.columns"
           " where table_schema = %%(s)s and table_name = %%(t)s and numeric_scale is not null" % _qi(parts[0].upper()))
    try:
        res = gateway.run_sql("master:%s:scales" % m["code"], sql, {"s": parts[1].upper(), "t": parts[2].upper()},
                              [m["source_object"], "scales"], ctx.user_id, cache_seconds=86400, max_rows=2000,
                              bucket="mst", limit=MASTER_RATE_PER_HOUR, executor=EXECUTOR)
    except gateway.GatewayError:
        return {}   # no scales -> numbers export as they are
    return {str(r[0]).upper(): int(r[1]) for r in res["rows"]}


def _xlsx(m, cols, rows, idx, scales) -> bytes:
    """The layout the departments keep their daily Excels in (e.g. WIP_REPORT_DD03_<date>.xlsx):
    row 1 title + date, row 3 blue wrapped headers, row 4 a live row count (SUBTOTAL, follows the filter),
    row 5 the filter buttons, data from row 6 centred with thin borders, panes frozen under the header."""
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook(write_only=True)
    ws = wb.create_sheet("DATA")
    thin = Side(style="thin", color="808080")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)   # headers wrap
    middle = Alignment(horizontal="center", vertical="center")                   # data rows stay one line
    n, last = len(cols), len(rows) + 5
    letter = get_column_letter

    for i, c in enumerate(cols):
        j = idx.get(c["name"].lower())
        longest = max((len(str(r[j]).strip()) for r in rows[:500] if j is not None and r[j] is not None), default=0)
        ws.column_dimensions[letter(i + 1)].width = min(max(longest + 2, max(len(w) for w in c["label"].split()) + 2, 7), 40)
    ws.freeze_panes = "A6"
    ws.auto_filter.ref = "A5:%s%d" % (letter(n), last)

    def cell(v, **style):
        x = WriteOnlyCell(ws, value=v)
        for k, s in style.items():
            setattr(x, k, s)
        return x

    title = "%s_%s" % (m["name"].upper(), datetime.now(timezone.utc).astimezone().strftime("%d.%m.%Y"))
    ws.append([cell(title, font=Font(bold=True, size=12))])
    ws.append([])
    ws.append([cell(c["label"], font=Font(bold=True), fill=PatternFill("solid", fgColor="BDD7EE"),
                    alignment=centre, border=border) for c in cols])
    count_col = 2 if n > 1 else 1
    pink = PatternFill("solid", fgColor="FCE4D6")
    ws.append([cell("=SUBTOTAL(3,%s6:%s%d)" % (letter(i + 1), letter(i + 1), max(last, 6)) if i + 1 == count_col
                    else None, fill=pink, alignment=centre, border=border) for i in range(n)])
    ws.append([cell(None, border=border) for _ in range(n)])

    fmts = []
    for c in cols:
        s = scales.get(c["name"].upper())
        fmts.append("0" if s == 0 else "0." + "0" * s if s else
                    "DD-MM-YYYY" if c.get("type") == "date" else "DD-MM-YYYY HH:MM" if c.get("type") == "datetime"
                    else None)
    for r in rows:
        out = []
        for c, f in zip(cols, fmts):
            j = idx.get(c["name"].lower())
            v = r[j] if j is not None else None
            if f and f.startswith("DD") and isinstance(v, str) and v:
                try:
                    v = datetime.fromisoformat(v.replace("Z", "+00:00")).replace(tzinfo=None)
                except ValueError:
                    pass
            x = cell(v.strip() if isinstance(v, str) else v, alignment=middle, border=border)
            if x.data_type == "f":   # 08-Dec-2026 security: a cell value starting with "=" is written as text, never as a formula
                x.data_type = "s"
            if f:
                x.number_format = f
            out.append(x)
        ws.append(out)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _prebuilt_xlsx(code):
    """26-11-2026: the DataCenter SF-Daily-Exports task can build a master's full Excel off the app
    (files_root/out/<master code>/<prefix> LATEST.xlsx, every row, sheets split at Excel's limit). When it exists,
    an unfiltered Export streams that file instead of querying Snowflake and building the workbook here."""
    try:
        root = os.path.realpath(settings().files_root)
        hits = glob.glob(os.path.join(root, "out", glob.escape(code), "* LATEST.xlsx"))
        hits = [h for h in hits if os.path.realpath(h).startswith(root + os.sep) and os.path.isfile(h)]
        return max(hits, key=os.path.getmtime) if hits else None
    except OSError:
        return None


@router.get("/masters/{code}/export")
def export(code: str, request: Request, q: str = "", filters: str = "", sort: str = "", dir: str = "asc",
           columns: str = "", format: str = "xlsx", ctx: Ctx = Depends(require("masters.export"))):
    with db.tx() as cur:
        m = _master(cur, code, ctx)
    fl = parse_filters(filters, m)
    # 08-Dec-2026 security: the prebuilt file holds EVERY row, so it is only served when the master is not store-scoped or the
    # caller sees all stores; a store-scoped caller gets the live, scope-filtered export below.
    if format != "csv" and not q.strip() and not fl and (not m["scope_column"] or ctx.scope.all):
        pre = _prebuilt_xlsx(code)
        if pre:
            audit.action_now(ctx, "master.export", "master", code, {"prebuilt": os.path.basename(pre), "bytes": os.path.getsize(pre), "format": "xlsx"}, req=request)
            return FileResponse(pre, filename="%s-%s.xlsx" % (code, datetime.fromtimestamp(os.path.getmtime(pre)).strftime("%Y%m%d")),
                                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    where, binds = build_where(m, ctx, q, fl)
    wanted = [c for c in columns.split(",") if c] if columns else [c["name"] for c in _cols(m) if not c.get("hidden")]
    cols = [c for c in _cols(m) if c["name"] in wanted] or _cols(m)
    sql = "select %s from %s where %s%s limit %d" % (", ".join(_qi(c["name"]) for c in cols), _src(m), where,
                                                      _order(m, sort, dir), EXPORT_MAX_ROWS)
    try:
        res = gateway.run_sql("master:%s:export" % code, sql, binds, _key(m, ctx, "export", q, fl, sort, dir, wanted),
                              ctx.user_id, cache_seconds=0, max_rows=EXPORT_MAX_ROWS, bucket="mst",
                              limit=MASTER_RATE_PER_HOUR, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    audit.action_now(ctx, "master.export", "master", code,
                     {"rows": len(res["rows"]), "q": q, "filters": fl, "columns": [c["name"] for c in cols],
                      "truncated": len(res["rows"]) >= EXPORT_MAX_ROWS, "format": format}, req=request)
    idx = {c.lower(): i for i, c in enumerate(res["columns"])}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    if format != "csv":   # 16-11-2026: the Export button downloads Excel in the department layout; ?format=csv = old CSV
        body = _xlsx(m, cols, res["rows"], idx, _scales(m, ctx))
        return StreamingResponse(iter([body]),
                                 media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                 headers={"Content-Disposition": 'attachment; filename="%s-%s.xlsx"' % (code, stamp)})

    def gen():
        buf = io.StringIO()
        buf.write("﻿")   # so Excel opens UTF-8 (Hindi labels) correctly
        w = csv.writer(buf)
        w.writerow([c["label"] for c in cols])
        for r in res["rows"]:
            w.writerow([csv_safe(r[idx[c["name"].lower()]]) if c["name"].lower() in idx else "" for c in cols])
            if buf.tell() > 65536:
                yield buf.getvalue()
                buf.seek(0)
                buf.truncate()
        yield buf.getvalue()
    return StreamingResponse(gen(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="%s-%s.csv"' % (code, stamp)})


# ---------------------------------------------------------------- admin: catalog
class ColumnIn(BaseModel):
    name: str = Field(pattern=r"^[A-Z_][A-Z0-9_]*$")
    label: str = Field(min_length=1, max_length=80)
    type: str = Field("text", pattern=r"^(text|number|date|datetime|bool)$")
    key: bool = False
    searchable: bool = False
    filterable: bool = True
    hidden: bool = False


class MasterIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{1,60}$")
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    layer: str = Field("department", pattern=r"^(central|department)$")
    owner_dept: str | None = None
    steward_name: str | None = None
    source_object: str = Field(pattern=r"^V2RETAIL\.PULSE\.[A-Z0-9_]+$")
    columns: list[ColumnIn] = []
    default_sort: str | None = None
    scope_column: str | None = None
    sensitivity: str = Field("internal", pattern=r"^(internal|restricted|confidential)$")
    refresh_note: str = ""
    status: str = Field("live", pattern=r"^(draft|live|deprecated)$")
    audience_roles: list[str] = []
    tags: list[str] = []
    cache_seconds: int = Field(900, ge=0, le=86400)


FIELDS = [f for f in MasterIn.model_fields]


def _validate(b: MasterIn):
    names = [c.name for c in b.columns]
    if len(set(names)) != len(names):
        raise HTTPException(422, "Column names must be unique.")
    for f in ("default_sort", "scope_column"):
        v = getattr(b, f)
        if v and v not in names:
            raise HTTPException(422, "%s must be one of the columns." % f.replace("_", " ").capitalize())


def _row(b: MasterIn):
    d = b.model_dump()
    d["columns"] = json.dumps(d["columns"])
    return d


@router.get("/admin/masters")
def admin_list(ctx: Ctx = Depends(require("masters.manage"))):
    with db.tx() as cur:
        cur.execute("select m.*, (select count(*) from nav.item i where i.master_id = m.id) placements from mst.master m"
                    " order by m.layer, m.owner_dept nulls first, m.name")
        rows = cur.fetchall()
    return {"data": [{**_shape(m, ctx, full=True), "placements_count": m["placements"]} for m in rows]}


@router.post("/admin/masters")
def admin_create(body: MasterIn, request: Request, ctx: Ctx = Depends(require("masters.manage"))):
    _validate(body)
    with db.tx() as cur:
        cur.execute("select 1 from mst.master where code = %s", (body.code,))
        if cur.fetchone():
            raise HTTPException(409, "Master code %s already exists." % body.code)
        d = _row(body)
        cur.execute("insert into mst.master (%s, updated_by) values (%s, %%s)" % (", ".join(FIELDS), ", ".join(["%s"] * len(FIELDS))),
                    [d[f] for f in FIELDS] + [ctx.user_id])
        audit.action(cur, ctx, "master.create", "master", body.code, body.model_dump(), req=request)
    return {"ok": True}


@router.put("/admin/masters/{code}")
def admin_update(code: str, body: MasterIn, request: Request, ctx: Ctx = Depends(require("masters.manage"))):
    _validate(body)
    if body.code != code:
        raise HTTPException(422, "The code cannot change.")
    with db.tx() as cur:
        cur.execute("select * from mst.master where code = %s for update", (code,))
        before = cur.fetchone()
        if not before:
            raise HTTPException(404, "Master not found.")
        d = _row(body)
        cur.execute("update mst.master set %s, updated_at = now(), updated_by = %%s where code = %%s"
                    % ", ".join("%s = %%s" % f for f in FIELDS), [d[f] for f in FIELDS] + [ctx.user_id, code])
        new = body.model_dump()
        audit.action(cur, ctx, "master.update", "master", code,
                     {"changes": {k: {"from": before[k], "to": v} for k, v in new.items() if before.get(k) != v}}, req=request)
    return {"ok": True}


TYPE_MAP = {"TEXT": "text", "VARCHAR": "text", "NUMBER": "number", "FLOAT": "number", "DATE": "date",
            "TIMESTAMP_NTZ": "datetime", "TIMESTAMP_LTZ": "datetime", "TIMESTAMP_TZ": "datetime", "BOOLEAN": "bool"}


def _bulk_meta(ms: list, executor=None):
    """One columns query + one tables query for every V2RETAIL schema the masters use (2026-11-24: replaces
    ~2,800 per-master column lookups each morning). Returns ({(schema, table): [col rows]}, {(schema, table): row_count
    for base tables}), or (None, None) if the bulk read fails, so the caller falls back to per-master reads."""
    schemas = sorted({p[1].upper() for p in (m["source_object"].split(".") for m in ms)
                      if len(p) == 3 and p[0].upper() == "V2RETAIL" and re.fullmatch(r"[A-Za-z0-9_]+", p[1])})
    if not schemas:
        return {}, {}
    run = executor or gateway._execute
    inlist = ", ".join("'%s'" % s for s in schemas)
    try:
        crows, _ = run("select table_schema, table_name, column_name, data_type from V2RETAIL.information_schema.columns"
                       " where table_schema in (%s) order by table_schema, table_name, ordinal_position" % inlist,
                       {}, 2000000, "master-profile-bulk")
        trows, _ = run("select table_schema, table_name, table_type, row_count from V2RETAIL.information_schema.tables"
                       " where table_schema in (%s)" % inlist, {}, 200000, "master-profile-bulk")
    except Exception:  # noqa: BLE001
        return None, None
    cols = {}
    for r in crows:
        cols.setdefault((r["table_schema"], r["table_name"]), []).append(r)
    counts = {(r["table_schema"], r["table_name"]): r["row_count"] for r in trows
              if r["table_type"] == "BASE TABLE" and r["row_count"] is not None}
    return cols, counts


def profile(cur, m: dict, executor=None, meta=None) -> dict:
    """Read the view's columns and row count from Snowflake; keep admin labels/flags for known columns.
    meta = (columns map, row-count map) from _bulk_meta lets profile_all skip the per-master queries."""
    if m.get("code") in GROUPED:   # columns are set by hand (grouped rows), not read from the view
        return {"ok": True, "skipped": "grouped master"}
    obj = m["source_object"].split(".")
    sql_cols = ("select column_name, data_type from V2RETAIL.information_schema.columns"
                " where table_schema = %(s)s and table_name = %(t)s order by ordinal_position")
    run = executor or gateway._execute
    bulk = meta is not None and meta[0] is not None and len(obj) == 3 and obj[0].upper() == "V2RETAIL"
    try:
        if bulk:
            found = meta[0].get((obj[1].upper(), obj[2].upper()), [])
        else:
            found, _ = run(sql_cols, {"s": obj[1], "t": obj[2]}, 2000, "master-profile")
        if not found:
            raise RuntimeError("View %s does not exist or not authorized." % m["source_object"])
        key = (obj[1].upper(), obj[2].upper()) if len(obj) == 3 else None
        if bulk and key in meta[1]:
            counted = [{"n": meta[1][key]}]
        else:
            counted, _ = run("select count(*) as n from %s" % m["source_object"], {}, 1, "master-profile")
    except Exception as e:  # noqa: BLE001
        cur.execute("update mst.master set profile_error = %s, profiled_at = now() where id = %s", (str(e)[:500], m["id"]))
        return {"ok": False, "error": gateway._friendly(e)}
    known = {c["name"]: c for c in m["columns"]}
    cols = []
    for r in found:
        name, typ = r["column_name"], TYPE_MAP.get((r["data_type"] or "").upper(), "text")
        c = known.get(name) or {"name": name, "label": cat.label(name), "key": False, "searchable": typ == "text",
                                "filterable": True, "hidden": False}
        cols.append({**c, "type": typ})
    n = list(counted[0].values())[0] if counted else None
    cur.execute("update mst.master set columns = %s, row_count = %s, profiled_at = now(), profile_error = null where id = %s",
                (json.dumps(cols), n, m["id"]))
    return {"ok": True, "columns": len(cols), "row_count": n,
            "added": [c["name"] for c in cols if c["name"] not in known],
            "removed": [k for k in known if k not in {c["name"] for c in cols}]}


@router.post("/admin/masters/{code}/profile")
def admin_profile(code: str, request: Request, ctx: Ctx = Depends(require("masters.manage"))):
    with db.tx() as cur:
        cur.execute("select * from mst.master where code = %s for update", (code,))
        m = cur.fetchone()
        if not m:
            raise HTTPException(404, "Master not found.")
        res = profile(cur, m, EXECUTOR)
        audit.action(cur, ctx, "master.profile", "master", code, res, req=request)
    return {"data": res}


def profile_all() -> dict:
    """Worker job: refresh row counts and columns of every live master."""
    done, failed = 0, []
    with db.tx() as cur:
        cur.execute("select * from mst.master where status <> 'deprecated' order by code")
        ms = cur.fetchall()
    meta = _bulk_meta(ms, EXECUTOR)
    for m in ms:
        with db.tx() as cur:
            r = profile(cur, m, EXECUTOR, meta)
        if r["ok"]:
            done += 1
        else:
            failed.append(m["code"])
    return {"profiled": done, "failed": failed}


_profile_run: dict = {"t": None, "last": None}


def profile_tick() -> dict:
    """Worker job: start profile_all() in a background thread and return at once. 30-Dec-2026: with ~6,800 masters it takes
    1-2 hours, and in the worker's main loop it held up every other job (Fast Copy, the dumps, remarks) from 07:45 on.
    `last` in the job's history is how the run before ended, since this worker started."""
    t = _profile_run["t"]
    if t is not None and t.is_alive():
        return {"running": True}
    last = _profile_run["last"]

    def run():
        try:
            out = profile_all()
            _profile_run["last"] = {"profiled": out["profiled"], "failed": len(out["failed"])}
            print("%s masters_profile %s" % (datetime.now().isoformat(timespec="seconds"), json.dumps(out)), flush=True)
        except Exception as e:  # noqa: BLE001
            _profile_run["last"] = {"error": "%s: %s" % (type(e).__name__, str(e)[:300])}
            traceback.print_exc()

    t = threading.Thread(target=run, name="masters-profile", daemon=True)
    _profile_run["t"] = t
    t.start()
    return {"started": True, "last": last}


# ---------------------------------------------------------------- seed
def seed(cur):
    """Add catalog masters that do not exist yet and, the first time, file them into their folders.
    Existing masters belong to the admins and are left alone."""
    for spec in cat.MASTERS:
        cur.execute("insert into mst.master (code, name, description, layer, owner_dept, source_object, columns, default_sort,"
                    " scope_column, sensitivity, refresh_note, tags, cache_seconds) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
                    " on conflict (code) do nothing returning id",
                    (spec["code"], spec["name"], spec["description"], spec["layer"], spec["owner_dept"], cat.source_object(spec),
                     json.dumps(cat.catalog_columns(spec)), spec.get("sort"), spec.get("scope"),
                     spec.get("sensitivity", "internal"), spec.get("refresh", ""), spec.get("tags", []),
                     spec.get("cache", 900)))
        row = cur.fetchone()
        if not row:
            continue
        for tree, path in spec["placements"]:
            if tree != "central":
                cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (tree[5:],))
                if not cur.fetchone():
                    continue
            parent = None
            for name in path:
                cur.execute("select * from nav.folder where section = 'masters' and tree = %s and parent_id is not distinct"
                            " from %s and lower(name) = lower(%s) and not is_archived",
                            (tree, parent["id"] if parent else None, name))
                f = cur.fetchone()
                parent = f or _create_folder(cur, tree, parent, name, None, "masters", description=cat.FOLDER_DESC.get(name, ""))
            cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (parent["id"],))
            cur.execute("insert into nav.item (id, folder_id, kind, master_id, sort_order) values (%s,%s,'master',%s,%s)",
                        (uuid.uuid4(), parent["id"], row["id"], cur.fetchone()["n"]))


# ---------------------------------------------------------------- shared column views (05-Dec-2026, V64150)
# "Create view" on a Masters page: saves the columns that are open now under a name, for EVERYONE who can open
# the page. Stored in the existing ops.mis_view table (page = 'masters:<code>', state = {columns, by}).
# Anyone who can see the page lists / applies all views; a view can be replaced or deleted by its creator
# (or masters.manage).
class MasterViewIn(BaseModel):
    name: str
    columns: list[str]


def _mv_page(code: str) -> str:
    return ("masters:" + code)[:80]


@router.get("/masters/{code}/views")
def master_views(code: str, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        _master(cur, code, ctx)
        cur.execute("select id, user_id, name, state, updated_at from ops.mis_view where page = %s order by lower(name)",
                    (_mv_page(code),))
        rows = cur.fetchall()
    return {"data": [{"id": r["id"], "name": r["name"], "columns": (r["state"] or {}).get("columns", []),
                      "by": (r["state"] or {}).get("by", ""), "updated_at": r["updated_at"],
                      "mine": str(r["user_id"]) == str(ctx.user_id)} for r in rows]}


@router.post("/masters/{code}/views")
def master_view_save(code: str, body: MasterViewIn, request: Request, ctx: Ctx = Depends(VIEW)):
    from psycopg.types.json import Jsonb
    name = body.name.strip()[:80]
    if not name:
        raise HTTPException(422, "Give the view a name.")
    with db.tx() as cur:
        m = _master(cur, code, ctx)
        known = {c["name"] for c in (m["columns"] or [])}
        cols = [c for c in body.columns if c in known]
        if not cols:
            raise HTTPException(422, "No columns to save.")
        cur.execute("select id, user_id from ops.mis_view where page = %s and lower(name) = lower(%s)", (_mv_page(code), name))
        other = [r for r in cur.fetchall() if str(r["user_id"]) != str(ctx.user_id)]
        if other and not ctx.can("masters.manage"):
            raise HTTPException(409, "Another user already saved a view with this name - pick another name.")
        state = {"columns": cols, "by": ctx.display_name or ctx.emp_code}
        cur.execute("insert into ops.mis_view (user_id, page, name, state, is_default) values (%s,%s,%s,%s,false)"
                    " on conflict (user_id, page, name) do update set state = excluded.state, updated_at = now() returning id",
                    (ctx.user_id, _mv_page(code), name, Jsonb(state)))
        vid = cur.fetchone()["id"]
    audit.action_now(ctx, "masters.view.save", "master", code, {"view": name, "columns": len(cols)}, req=request)
    return {"data": {"id": vid}}


@router.delete("/masters/{code}/views/{vid}")
def master_view_delete(code: str, vid: int, request: Request, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        _master(cur, code, ctx)
        if ctx.can("masters.manage"):
            cur.execute("delete from ops.mis_view where id = %s and page = %s", (vid, _mv_page(code)))
        else:
            cur.execute("delete from ops.mis_view where id = %s and page = %s and user_id = %s", (vid, _mv_page(code), ctx.user_id))
        n = cur.rowcount
    if not n:
        raise HTTPException(404, "View not found (or not yours).")
    audit.action_now(ctx, "masters.view.delete", "master", code, {"view_id": vid}, req=request)
    return {"data": {"ok": True}}
