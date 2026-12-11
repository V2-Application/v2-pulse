"""CEO Cockpit (/ceo/cockpit): the CEO's exception deck, in its own department "CEO Office" (tree dept:CEO_OFFICE).

The parameters follow the CEO's sheet (Desktop "Ceo dash board.xlsx"): Sale (stores, categories, PSF), Margin (stores,
sub-divisions, GP PSF), Inventory (company, stores, fill rate, RDC, hubs, in-transit up / down), OTB, Allocation, PO
value, GRC value, Floor pending, Funds and Expenditure. Each cell is a count of exceptions plus its value, for TD / L-7D
/ MTD / YTD; a click lists the stores / sub-divisions / RDCs behind it.

Numbers: Snowflake V2RETAIL.PULSE.CEO_CKPT_CELL / CEO_CKPT_DRILL, built daily by PULSE.SP_CEO_CKPT_BUILD (task
PULSE.TSK_CEO_CKPT_DAILY). Position rows (stock, fill rate, RDC, hubs, creditors) are snapshots: their L-7D / MTD / YTD
columns show the snapshot of 7 days before, the month opening and the year opening, read from the same table's history.
The fund outlook (month / current week) is not in any system, so Finance enters it here (Postgres ops.ceo_fund_outlook,
migration 0021). Figures are company level: the gate is the permission (ceo.cockpit.view), not store scope."""
import re
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/ceo", tags=["ceo"])
VIEW = require("ceo.cockpit.view")
FUNDS_EDIT = require("ceo.funds.edit")
NOTE_EDIT = require("ceo.cockpit.note")
CELL = "V2RETAIL.PULSE.CEO_CKPT_CELL"
DRILL = "V2RETAIL.PULSE.CEO_CKPT_DRILL"
RUN = "V2RETAIL.PULSE.CEO_CKPT_RUN"
FRESH = "V2RETAIL.PULSE.CEO_CKPT_FRESH"
OWNER = "V2RETAIL.PULSE.V_CEO_STORE_OWNER"       # store CM / ZM (Phase 3, snowflake/ceo-cockpit/15_store_owner.sql)
MSD = "V2RETAIL.GOLD.MIS_STORE_DAY"
CACHE_SECONDS = 900

DEPT_CODE, DEPT_NAME = "CEO_OFFICE", "CEO Office"
TREE = "dept:" + DEPT_CODE
FOLDER = "CEO Cockpit"
REPORT_CODE = "ceo-cockpit"

# rows that are a position on a date (not a flow over a period): L-7D / MTD / YTD come from the snapshot history
POSITION_ROWS = ("INV_SSN", "INV_CO", "INV_STSL", "INV_STPD", "INV_FR", "INV_RDC", "INV_HUB", "INV_ITUP", "INV_ITDN", "FUND_OD")
ENTITIES = {"LOYST", "CARTST", "CARTDIV", "STORE", "STATE", "SUBDIV", "DIV", "SSNDIV", "SSNSTK", "STSTK", "STPND", "STFR", "RDC", "HUB", "ITUP", "ITDN", "OTBDIV", "ALCDIV", "PODIV", "GRCDIV",
            "FUNDOD", "EXP", "FLOORGE", "FLOORPA", "GRCPRMC",
            # 2026-12-10 change set (PULSE.SP_CEO_CKPT_EXT): PO menu, B&M grades, stock per sq ft, Finance, new stores
            "POPNDDIV", "PPTDIV", "ASNDIV", "GRADEDIV", "STPSF", "BANK", "CASHST", "PAIDV", "DUEV", "NSOST", "NSOHD"}
PERIODS = ("TD", "L7D", "MTD", "YTD")
GROUPS = ("ALL", "OLD", "NEW", "UPC")            # store status from the store master (OLD / NEW / UPC); ALL = every store
STORE_ENTS = {"LOYST", "CARTST", "STORE", "STSTK", "STPND", "STFR", "EXP", "CASHST", "STPSF"}   # one row per store: a status filter keeps that status's stores
GROUP_ENTS = {"CARTDIV", "STATE", "SUBDIV", "DIV", "SSNDIV", "SSNSTK"}                   # rows built once per status (and once for ALL)
FLAG_RE = re.compile(r"^[A-Z0-9_]{2,20}:[A-Z0-9_]{1,16}$")
EXC_DAYS = 120                                   # days in exception are counted back at most this far


def _fy_start(d: date) -> date:
    return date(d.year if d.month >= 4 else d.year - 1, 4, 1)


def _upper_cols(res):
    return [str(c).upper() for c in res["columns"]]


def _run(code, sql, binds, key, ctx, max_rows=5000):
    try:
        return gateway.run_sql(code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=max_rows,
                               bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e


def _latest(ctx) -> date:
    res = _run("ceo:latest", f"select max(AS_OF) from {CELL}", {}, ["latest"], ctx, max_rows=1)
    v = res["rows"][0][0] if res["rows"] else None
    if not v:
        raise HTTPException(404, "The CEO cockpit has not been built yet.")
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


@router.get("/cockpit")
def cockpit(as_of: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    d = as_of or _latest(ctx)
    pos = {"L7D": d - timedelta(days=7), "MTD": d.replace(day=1) - timedelta(days=1), "YTD": _fy_start(d) - timedelta(days=1)}
    res = _run("ceo:cells", f"select AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, BUILT_AT, coalesce(ST_GRP, 'ALL') ST_GRP, NOTE from {CELL}"
               " where AS_OF in (%(d)s::date, %(d7)s::date, %(dm)s::date, %(dy)s::date)",
               {"d": d.isoformat(), "d7": pos["L7D"].isoformat(), "dm": pos["MTD"].isoformat(), "dy": pos["YTD"].isoformat()},
               ["cells", d.isoformat()], ctx)
    cols = _upper_cols(res)
    cells, built = [], None
    back = {v.isoformat(): k for k, v in pos.items()}
    for r in res["rows"]:
        x = dict(zip(cols, r))
        a = str(x["AS_OF"])[:10]
        if a == d.isoformat():
            if x["ROW_CODE"] in POSITION_ROWS and x["PERIOD"] != "TD":
                continue
            built = max(built or "", str(x["BUILT_AT"] or ""))
            per = x["PERIOD"]
        elif x["ROW_CODE"] in POSITION_ROWS and x["PERIOD"] == "TD" and a in back:
            per = back[a]           # the snapshot on that earlier date fills the position row's comparison column
        else:
            continue
        cells.append({"row": x["ROW_CODE"], "cell": x["CELL_CODE"], "period": per, "n": x["N"], "val": x["VAL"],
                      "qty": x["QTY"], "bgt": x["BGT"], "pct": x["PCT"], "grp": x["ST_GRP"], "note": x.get("NOTE")})
    runs = _run("ceo:runs", f"select SECTION, STATUS, ERROR, BUILT_AT from {RUN} where AS_OF = %(d)s::date order by BUILT_AT",
                {"d": d.isoformat()}, ["runs", d.isoformat()], ctx, max_rows=100)
    rc = _upper_cols(runs)
    fr = _run("ceo:fresh", f"select ROW_CODE, SRC, SRC_REFRESHED_AT, DATA_DATE from {FRESH} where AS_OF = %(d)s::date",
              {"d": d.isoformat()}, ["fresh", d.isoformat()], ctx, max_rows=100)
    fc = _upper_cols(fr)
    fresh = {}
    for r in fr["rows"]:
        x = dict(zip(fc, r))
        fresh[x["ROW_CODE"]] = {"src": x["SRC"], "refreshed_at": str(x["SRC_REFRESHED_AT"] or "") or None,
                                "data_date": str(x["DATA_DATE"])[:10] if x["DATA_DATE"] else None}
    # bank lines (a handful) come with the page: the limits entered here turn their balances into used / unused limit
    bk = _run("ceo:banks", f"select ENT_CODE, ENT_NAME, GRP1, M1, M2, M3, M6, M7, FLAGS from {DRILL} where AS_OF = %(d)s::date and ENT_TYPE = 'BANK'"
              " order by M1", {"d": d.isoformat()}, ["banks", d.isoformat()], ctx, max_rows=50)
    bc = [c.lower() for c in _upper_cols(bk)]
    return {"data": {"as_of": d.isoformat(), "built_at": built, "position_dates": {k: v.isoformat() for k, v in pos.items()},
                     "fy_start": _fy_start(d).isoformat(), "cells": cells,
                     "runs": [dict(zip(rc, r)) for r in runs["rows"]], "fresh": fresh, "funds": _funds(d),
                     "banks": [dict(zip(bc, r)) for r in bk["rows"]], "settings": _settings(),
                     "can_edit_funds": ctx.can("ceo.funds.edit"), "can_note": ctx.can("ceo.cockpit.note")}}


@router.get("/cockpit/drill")
def drill(ent: str, period: str = "TD", flag: str | None = None, grp: str = "ALL", as_of: date | None = Query(None),
          ctx: Ctx = Depends(VIEW)):
    if ent not in ENTITIES or period not in PERIODS or grp not in GROUPS or (flag and not FLAG_RE.match(flag)):
        raise HTTPException(422, "Unknown drill.")
    # store rows carry their own status; sub-division / division rows exist once per status; company rows ignore it
    g = grp if ent in GROUP_ENTS or (ent in STORE_ENTS and grp != "ALL") else None
    d = as_of or _latest(ctx)
    # Phase 3 (2026-12-07): store lines carry their CM / ZM; with a flag (an exception list), each line also carries the first
    # day of its current run in that exception: the build day after the last day it was NOT flagged (history of this table,
    # at most EXC_DAYS back; a line flagged on every day of that window shows the window's first day).
    own = ent in STORE_ENTS
    cond = (" ENT_TYPE = %(e)s and PERIOD = %(p)s and (%(f)s is null or ',' || FLAGS || ',' like '%%,' || %(f)s || ',%%')"
            " and (%(g)s is null or coalesce(ST_GRP, 'ALL') = %(g)s)")
    sql = (f"with t as (select ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, FLAGS, ST_GRP from {DRILL}"
           f" where AS_OF = %(d)s::date and {cond})")
    if flag:
        sql += (f", b as (select distinct AS_OF from {DRILL} where ENT_TYPE = %(e)s and PERIOD = %(p)s"
                f"            and AS_OF between dateadd(day, -{EXC_DAYS}, %(d)s::date) and %(d)s::date),"
                f" f as (select distinct AS_OF, ENT_CODE from {DRILL} where AS_OF between dateadd(day, -{EXC_DAYS}, %(d)s::date) and %(d)s::date and {cond}),"
                " clr as (select t.ENT_CODE, max(b.AS_OF) c from t cross join b left join f on f.ENT_CODE = t.ENT_CODE and f.AS_OF = b.AS_OF"
                "         where f.ENT_CODE is null group by 1),"
                " sn as (select t.ENT_CODE, min(b.AS_OF) s from t left join clr on clr.ENT_CODE = t.ENT_CODE"
                "        join b on b.AS_OF > coalesce(clr.c, '1900-01-01'::date) group by 1)")
    sql += (" select t.*, " + ("sn.s EXC_SINCE, (select min(AS_OF) from b) EXC_FIRST" if flag else "null EXC_SINCE, null EXC_FIRST")
            + (", o.CM_NAME OWNER_CM, o.ZM_NAME OWNER_ZM" if own else ", null OWNER_CM, null OWNER_ZM") + " from t"
            + (" left join sn on sn.ENT_CODE = t.ENT_CODE" if flag else "")
            + (f" left join {OWNER} o on o.STORE_CODE = t.ENT_CODE" if own else "") + " order by t.M1 desc nulls last")
    res = _run("ceo:drill", sql, {"d": d.isoformat(), "e": ent, "p": period, "f": flag, "g": g},
               ["drill2", d.isoformat(), ent, period, flag or "", g or ""], ctx)
    cols = [c.lower() for c in _upper_cols(res)]
    rows = [dict(zip(cols, r)) for r in res["rows"]]
    for r in rows:
        if r.get("exc_since"):
            r["exc_since"] = str(r["exc_since"])[:10]
            r["exc_days"] = (d - date.fromisoformat(r["exc_since"])).days + 1
            r["exc_capped"] = str(r.pop("exc_first", "") or "")[:10] == r["exc_since"]   # flagged on every day the history holds
        else:
            r.pop("exc_first", None)
    return {"data": {"as_of": d.isoformat(), "ent": ent, "period": period, "flag": flag, "exc_window": EXC_DAYS,
                     "grp": grp, "rows": rows, "truncated": res.get("truncated", False)}}


# ---- store page (Phase 3): every cockpit line of one store, its owners, 30 days of sale against last year, its notes ----

@router.get("/cockpit/store")
def store_page(code: str, as_of: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    code = code.strip().upper()
    if not STORE_RE.match(code):
        raise HTTPException(422, "Unknown store code.")
    d = as_of or _latest(ctx)
    ents = sorted(STORE_ENTS)
    res = _run("ceo:store", f"select ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, FLAGS, ST_GRP"
               f" from {DRILL} where AS_OF = %(d)s::date and ENT_CODE = %(c)s and ENT_TYPE in ({', '.join(repr(e) for e in ents)})",
               {"d": d.isoformat(), "c": code}, ["store", d.isoformat(), code], ctx, max_rows=200)
    cols = [c.lower() for c in _upper_cols(res)]
    lines = [dict(zip(cols, r)) for r in res["rows"]]
    hd = _run("ceo:storehd", STORE_SQL + f"""
      select a.st, a.nm, a.zone, a.region, a.state, a.area, coalesce(sg.grp, 'OTHER'), o.CM_NAME, o.ZM_NAME, o.CLUSTER_CODE,
             (select min(OPENING_DATE) from V2RETAIL.GOLD.MIS_STORE_ATTR x where upper(trim(x.STORE_CODE)) = a.st)
      from a left join sg on sg.st = a.st left join {OWNER} o on o.STORE_CODE = a.st where a.st = %(c)s""",
              {"c": code}, ["storehd", code], ctx, max_rows=1)
    hcols = ["code", "name", "zone", "region", "state", "area", "grp", "cm", "zm", "cluster", "opened"]
    head = dict(zip(hcols, hd["rows"][0])) if hd["rows"] else {"code": code}
    if head.get("opened"):
        head["opened"] = str(head["opened"])[:10]
    days = _run("ceo:storedays", f"select SALES_DATE, sum(SALE_V), sum(LY_SALE_V), sum(BUDGET_DAY_V), sum(GM_V) from {MSD}"
                " where upper(trim(STORE_CODE)) = %(c)s and SALES_DATE between dateadd(day, -29, %(d)s::date) and %(d)s::date group by 1 order by 1",
                {"c": code, "d": d.isoformat()}, ["storedays", d.isoformat(), code], ctx, max_rows=40)
    return {"data": {"as_of": d.isoformat(), "head": head, "lines": lines,
                     "days": [{"d": str(r[0])[:10], "sale": r[1], "ly": r[2], "bgt": r[3], "gm": r[4]} for r in days["rows"]],
                     "notes": _notes_history("STORE", code)}}


# ---- action notes (Phase 3): Postgres ops.ceo_note (migration 0029) ------------------------------------------------------

NOTE_SCOPES = ("STORE", "DIV", "RULE", "ENT")
NOTE_CODE_RE = re.compile(r"^[A-Z0-9_:()./ -]{1,60}$")


def _note_row(r) -> dict:
    return {"id": r["id"], "scope": r["scope"], "code": r["code"], "kind": r["kind"], "note": r["note"],
            "action_date": r["action_date"].isoformat() if r["action_date"] else None,
            "as_of": r["as_of"].isoformat() if r["as_of"] else None, "by": r["entered_by"], "by_name": r["entered_name"],
            "at": r["entered_at"].isoformat()}


def _notes_history(scope: str, code: str) -> list:
    with db.tx() as cur:
        cur.execute("select * from ops.ceo_note where scope = %s and code = %s order by entered_at desc limit 50", (scope, code))
        return [_note_row(r) for r in cur.fetchall()]


@router.get("/notes")
def notes_latest(ctx: Ctx = Depends(VIEW)):
    """The latest note of every line (the page shows it beside the line), keyed 'SCOPE|code', with how many notes it has."""
    with db.tx() as cur:
        cur.execute("select distinct on (scope, code) *, count(*) over (partition by scope, code) n from ops.ceo_note"
                    " order by scope, code, entered_at desc")
        out = {}
        for r in cur.fetchall():
            x = _note_row(r)
            x["count"] = r["n"]
            out[r["scope"] + "|" + r["code"]] = x
    return {"data": out}


@router.get("/notes/history")
def notes_history(scope: str, code: str, ctx: Ctx = Depends(VIEW)):
    if scope not in NOTE_SCOPES or not NOTE_CODE_RE.match(code):
        raise HTTPException(422, "Unknown line.")
    return {"data": _notes_history(scope, code)}


class NoteIn(BaseModel):
    scope: str = Field(pattern="^(STORE|DIV|RULE|ENT)$")
    code: str = Field(min_length=1, max_length=60)
    kind: str = Field(pattern="^(ack|action|note|resolved)$")
    note: str = Field(default="", max_length=1000)
    action_date: date | None = None
    as_of: date | None = None


@router.post("/notes")
def post_note(body: NoteIn, request: Request, ctx: Ctx = Depends(NOTE_EDIT)):
    code = body.code.strip().upper()
    if not NOTE_CODE_RE.match(code):
        raise HTTPException(422, "Unknown line.")
    if body.kind in ("action", "note") and not body.note.strip():
        raise HTTPException(422, "Write what was done or is planned.")
    with db.tx() as cur:
        cur.execute("insert into ops.ceo_note (scope, code, kind, note, action_date, as_of, entered_by, entered_name)"
                    " values (%s,%s,%s,%s,%s,%s,%s,%s) returning *",
                    (body.scope, code, body.kind, body.note.strip(), body.action_date, body.as_of, ctx.emp_code,
                     getattr(ctx, "display_name", "") or ""))
        r = cur.fetchone()
        audit.action(cur, ctx, "ceo.note.add", "ceo_note", r["id"], {"scope": body.scope, "code": code, "kind": body.kind}, req=request)
    return {"data": _note_row(r)}


# ---- date comparison (store-wise sale, any two date ranges) ----------------------------------------------------------

DAY_SRC = "V2RETAIL.PULSE.V_CEO_STORE_DAY_SALE"   # MIS merchandise sale + scrap + loyalty cards (2026-11-16)
SALE_FROM = date(2025, 4, 1)            # store-day sale history starts 1-Apr-2025
STORE_RE = re.compile(r"^[A-Z0-9]{2,8}$")
STORE_SQL = """
  with sg as (select upper(trim(st_cd)) st, max(trim(st_typ)) typ,
                     case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                     when 'CLOSED' then 'CLOSED' else 'OTHER' end grp from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
  a as (select upper(trim(store_code)) st, max(store_name) nm, max(zone_code) zone, max(region_code) region, max(state) state,
               max(area_sqft) area from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1)"""


@router.get("/stores")
def stores(ctx: Ctx = Depends(VIEW)):
    """Store picker for the comparison: every store with store-day sale, with name, zone, region, state and status."""
    res = _run("ceo:stores", STORE_SQL + f"""
      select a.st, a.nm, a.zone, a.region, a.state, coalesce(sg.grp, 'OTHER') grp from a left join sg on sg.st = a.st
      where a.st in (select distinct upper(trim(store_code)) from {DAY_SRC} where sales_date >= %(f)s::date) order by a.st""",
               {"f": SALE_FROM.isoformat()}, ["stores"], ctx, max_rows=2000)
    return {"data": [dict(zip(["code", "name", "zone", "region", "state", "grp"], r)) for r in res["rows"]]}


@router.get("/compare")
def compare(f1: date, t1: date, f2: date, t2: date, grp: str = "ALL", zone: str | None = None, stores: str | None = None,
            ctx: Ctx = Depends(VIEW)):
    """Sale, GM, pcs and trading days per store for 'this period' (f1..t1) against 'compare with' (f2..t2)."""
    if f1 > t1 or f2 > t2 or min(f1, f2) < SALE_FROM or (t1 - f1).days > 400 or (t2 - f2).days > 400:
        raise HTTPException(422, "Pick each range with its start on or before its end, up to 400 days, from 1 Apr 2025.")
    if grp not in GROUPS or (zone and not STORE_RE.match(zone)):
        raise HTTPException(422, "Unknown store filter.")
    codes = [c.strip().upper() for c in (stores or "").split(",") if c.strip()]
    if len(codes) > 600 or any(not STORE_RE.match(c) for c in codes):
        raise HTTPException(422, "Unknown store code.")
    res = _run("ceo:compare", STORE_SQL + f"""
      , d as (select upper(trim(store_code)) st, sales_date dt, sale_v, gm_v, sale_q from {DAY_SRC}
              where sales_date between %(f1)s::date and %(t1)s::date or sales_date between %(f2)s::date and %(t2)s::date)
      select d.st, max(a.nm), max(a.zone), max(a.region), max(a.state), coalesce(max(sg.grp), 'OTHER'), max(a.area),
             sum(iff(dt between %(f1)s::date and %(t1)s::date, sale_v, 0)), sum(iff(dt between %(f2)s::date and %(t2)s::date, sale_v, 0)),
             sum(iff(dt between %(f1)s::date and %(t1)s::date, gm_v, 0)), sum(iff(dt between %(f2)s::date and %(t2)s::date, gm_v, 0)),
             sum(iff(dt between %(f1)s::date and %(t1)s::date, sale_q, 0)), sum(iff(dt between %(f2)s::date and %(t2)s::date, sale_q, 0)),
             count(distinct iff(dt between %(f1)s::date and %(t1)s::date and sale_v > 0, dt, null)),
             count(distinct iff(dt between %(f2)s::date and %(t2)s::date and sale_v > 0, dt, null))
      from d left join a on a.st = d.st left join sg on sg.st = d.st
      where (%(g)s = 'ALL' or sg.grp = %(g)s) and (%(z)s is null or a.zone = %(z)s)
        and (%(n)s = 0 or array_contains(d.st::variant, split(%(c)s, ',')))
      group by d.st order by 8 desc""",
               {"f1": f1.isoformat(), "t1": t1.isoformat(), "f2": f2.isoformat(), "t2": t2.isoformat(), "g": grp, "z": zone,
                "n": len(codes), "c": ",".join(codes)},
               ["compare", f1.isoformat(), t1.isoformat(), f2.isoformat(), t2.isoformat(), grp, zone or "", ",".join(sorted(codes))],
               ctx, max_rows=2000)
    cols = ["code", "name", "zone", "region", "state", "grp", "area", "ty_sale", "ly_sale", "ty_gm", "ly_gm", "ty_qty", "ly_qty",
            "ty_days", "ly_days"]
    return {"data": {"f1": f1.isoformat(), "t1": t1.isoformat(), "f2": f2.isoformat(), "t2": t2.isoformat(), "grp": grp,
                     "rows": [dict(zip(cols, r)) for r in res["rows"]]}}


# ---- fund outlook (entered by Finance) -------------------------------------------------------------------------------

def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _funds(d: date) -> dict:
    """Latest entry for the month and for the week the as-of day falls in (the cockpit's 'today' is the day after)."""
    today = d + timedelta(days=1)
    out = {}
    with db.tx() as cur:
        for kind, start in (("month", today.replace(day=1)), ("week", _week_start(today))):
            cur.execute("select kind, period_start, amount_cr, note, entered_by, entered_at from ops.ceo_fund_outlook"
                        " where kind = %s and period_start = %s order by entered_at desc limit 1", (kind, start))
            r = cur.fetchone()
            out[kind] = {"period_start": start.isoformat(), "amount_cr": float(r["amount_cr"]) if r else None,
                         "note": r["note"] if r else None, "entered_by": r["entered_by"] if r else None,
                         "entered_at": r["entered_at"].isoformat() if r else None}
    return out


class FundIn(BaseModel):
    kind: str = Field(pattern="^(month|week)$")
    period_start: date
    amount_cr: float = Field(ge=-100000, le=100000)    # surplus (+) or shortfall (-) in Rs crore
    note: str = Field(default="", max_length=500)


@router.put("/funds")
def put_funds(body: FundIn, request: Request, ctx: Ctx = Depends(FUNDS_EDIT)):
    start = body.period_start.replace(day=1) if body.kind == "month" else _week_start(body.period_start)
    with db.tx() as cur:
        cur.execute("insert into ops.ceo_fund_outlook (kind, period_start, amount_cr, note, entered_by)"
                    " values (%s,%s,%s,%s,%s) returning id", (body.kind, start, body.amount_cr, body.note.strip(), ctx.emp_code))
        rid = cur.fetchone()["id"]
        audit.action(cur, ctx, "ceo.funds.set", "ceo_fund_outlook", rid,
                     {"kind": body.kind, "period_start": start.isoformat(), "amount_cr": body.amount_cr}, req=request)
    return {"data": {"id": rid, "kind": body.kind, "period_start": start.isoformat()}}


# ---- figures entered on the page (2026-12-10): bank WC limits, new-store budget per sq ft, GST rate (ops.ceo_setting, 0035) ----

SETTING_RE = re.compile(r"^(WC_LIMIT_[A-Z0-9]{3,8}|NSO_BGT_[A-Z]{2,10}|NSO_GST_RATE)$")


def _settings() -> dict:
    with db.tx() as cur:
        cur.execute("select key, val, note, updated_by, updated_at from ops.ceo_setting")
        return {r["key"]: {"val": float(r["val"]) if r["val"] is not None else None, "note": r["note"], "by": r["updated_by"],
                           "at": r["updated_at"].isoformat()} for r in cur.fetchall()}


class SettingIn(BaseModel):
    key: str = Field(max_length=24)
    val: float | None = Field(default=None, ge=0, le=1e12)   # Rs (limits), Rs per sq ft (budgets) or a rate; null clears it
    note: str = Field(default="", max_length=300)


@router.put("/settings")
def put_setting(body: SettingIn, request: Request, ctx: Ctx = Depends(FUNDS_EDIT)):
    if not SETTING_RE.match(body.key):
        raise HTTPException(422, "Unknown setting.")
    if body.key == "NSO_GST_RATE" and body.val is not None and body.val > 1:
        raise HTTPException(422, "Enter the GST rate as a fraction, e.g. 0.18.")
    with db.tx() as cur:
        cur.execute("insert into ops.ceo_setting (key, val, note, updated_by) values (%s,%s,%s,%s)"
                    " on conflict (key) do update set val = excluded.val, note = excluded.note, updated_by = excluded.updated_by,"
                    " updated_at = now()", (body.key, body.val, body.note.strip(), ctx.emp_code))
        audit.action(cur, ctx, "ceo.setting.set", "ceo_setting", body.key, {"key": body.key, "val": body.val}, req=request)
    return {"data": {"key": body.key, "val": body.val}}


# ---- department, folder and link -------------------------------------------------------------------------------------

def seed(cur, rid=None):
    """The CEO Office department (an org node, so it gets its own Reports tree), a 'CEO Cockpit' folder in that tree and a
    link to the page. Idempotent; an item an admin moved elsewhere in the tree is left where it is."""
    cur.execute("select id, path from iam.org_node where node_type = 'dept_root' limit 1")
    root = cur.fetchone()
    if not root:
        return
    cur.execute("select id from iam.org_node where node_type = 'dept' and code = %s", (DEPT_CODE,))
    if not cur.fetchone():
        did = uuid.uuid4()
        cur.execute("insert into iam.org_node (id, node_type, code, name, parent_id, path, source)"
                    " values (%s,'dept',%s,%s,%s,%s,'manual')", (did, DEPT_CODE, DEPT_NAME, root["id"], "%s%s/" % (root["path"], did)))
    cur.execute("select id from nav.folder where section = 'reports' and tree = %s and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived", (TREE, FOLDER))
    f = cur.fetchone()
    if f:
        fid = f["id"]
    else:
        fid = uuid.uuid4()
        cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,%s,%s,10)",
                    (fid, TREE, FOLDER, "The CEO's daily exception deck: sale, margin, inventory, purchase, funds, expenditure.",
                     "/%s/" % fid))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link','/ceo/cockpit',%s)"
                " on conflict (code) do update set url = excluded.url",
                (REPORT_CODE, "CEO Cockpit", "Exceptions by store, sub-division, RDC and hub for TD / L-7D / MTD / YTD; click a"
                 " count to see the list behind it. Built daily from Snowflake.", DEPT_CODE, ["CEO", "cockpit"]))
    cur.execute("select id from rpt.report where code = %s", (REPORT_CODE,))
    rep = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports'"
                " and i.report_id = %s", (TREE, rep))
    if not cur.fetchone():
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,10)",
                    (uuid.uuid4(), fid, rep))
