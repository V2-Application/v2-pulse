"""CMD Deck (/cmd/deck): the CMD's one-page deck in its own department "CMD Office" (tree dept:CMD_OFFICE).

The particulars and their columns follow the CMD's sheet (Desktop "CMD Deck.xlsx"): 1 Stock, 2 Fund closing, 3 Employee short /
excess, 4 Sales (stores), 5 Sales (category), 6 Cashier short, 7 Expenditure, 8 Projects, 9 Task tracker, 10 Purchase,
11 Issue tracker (store), 12 Issue tracker (vendor), 13-16 Yes / No (HO, store, RDC, hub), 17 10 Commandments.

Numbers: Snowflake V2RETAIL.PULSE.CMD_DECK_FACT, built daily by PULSE.SP_CMD_DECK_BUILD (task PULSE.TSK_CMD_DECK_DAILY,
snowflake/cmd-deck). Most figures are read from the same tables as the CEO Cockpit (CEO_CKPT_CELL / CEO_CKPT_DRILL), the Retail
Head Dashboard and the CEO Command Centre (CXO snapshot); people and tracker figures from Karma and the
HR seat master. LVL 0 rows are the headline of a particular, LVL 1 rows the list behind it (GRP: STORE, DIV, DEPT, ...).

10 Commandments has no Snowflake source: it is read here from the Pulse library itself (each department's folders named
"... COMMANDMENT ..." and the reports filed under them). Figures are company level: the page is private to the people named in iam/private.py."""
import re
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..iam.private import report_ok
from ..audit import action_now
from ..web import current

router = APIRouter(prefix="/api/v1/cmd", tags=["cmd"])


def VIEW(request: Request, ctx: Ctx = Depends(current)) -> Ctx:
    """Only the people named in iam/private.py, whatever their roles (16-Dec-2026, V60755)."""
    if not report_ok(REPORT_CODE, ctx):
        action_now(ctx, "access.denied", "report", REPORT_CODE, {"path": request.url.path, "method": request.method},
                   outcome="denied", req=request)
        raise HTTPException(403, "You do not have access to this.")
    return ctx


FACT = "V2RETAIL.PULSE.CMD_DECK_FACT"
RUN = "V2RETAIL.PULSE.CMD_DECK_RUN"
CACHE_SECONDS = 900

DEPT_CODE, DEPT_NAME = "CMD_OFFICE", "CMD Office"
TREE = "dept:" + DEPT_CODE
FOLDER = "CMD Dashboard"
REPORT_CODE = "cmd-deck"

SECS = {"STOCK", "FUND", "EMP", "SALES_ST", "SALES_CAT", "CASH_SH", "EXP", "PROJECT", "TASK", "PUR", "ISSUE_ST", "ISSUE_VDR", "YN"}
CODE_RE = re.compile(r"^[A-Z0-9_]{1,12}$")
PERIODS = {"TD", "MTD", "YTD"}
VCOLS = ", ".join("V%d" % i for i in range(1, 11))


def _run(code, sql, binds, key, ctx, max_rows=5000):
    try:
        return gateway.run_sql(code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=max_rows,
                               bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e


def _dicts(res):
    cols = [str(c).lower() for c in res["columns"]]
    out = []
    for r in res["rows"]:
        d = dict(zip(cols, r))
        for k in ("as_of", "built_at"):
            if d.get(k) is not None:
                d[k] = str(d[k])[:19]
        out.append(d)
    return out


def _latest(ctx) -> date:
    res = _run("cmd:latest", f"select max(AS_OF) from {FACT}", {}, ["latest"], ctx, max_rows=1)
    v = res["rows"][0][0] if res["rows"] else None
    if not v:
        raise HTTPException(404, "The CMD deck has not been built yet.")
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


@router.get("/deck")
def deck(as_of: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    """Every headline figure of the deck for a day (default: the latest build), the build log and the 10 Commandments."""
    d = as_of or _latest(ctx)
    res = _run("cmd:deck", f"select SEC, KPI, P, CODE, NAME, {VCOLS}, TXT, BUILT_AT from {FACT}"
               " where AS_OF = %(d)s::date and LVL = 0", {"d": d.isoformat()}, ["deck", d.isoformat()], ctx, max_rows=500)
    runs = _run("cmd:runs", f"select SEC, STATUS, ERROR, BUILT_AT from {RUN} where AS_OF = %(d)s::date order by BUILT_AT",
                {"d": d.isoformat()}, ["runs", d.isoformat()], ctx, max_rows=100)
    days = _run("cmd:days", f"select distinct AS_OF from {FACT} order by AS_OF desc limit 45", {}, ["days"], ctx, max_rows=45)
    rows = _dicts(res)
    built = max((r.get("built_at") or "" for r in rows), default="") or None
    return {"data": {"as_of": d.isoformat(), "built_at": built, "rows": rows, "runs": _dicts(runs),
                     "days": [str(r[0])[:10] for r in days["rows"]], "commandments": _commandments()}}


@router.get("/deck/drill")
def drill(sec: str, kpi: str, p: str = "TD", grp: str | None = None, parent: str | None = Query(None, max_length=200),
          as_of: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    """The list behind a headline: LVL 1 rows of one particular / item / period, optionally one group (STORE, DEPT, ...) and
    one parent (the sub-divisions of a division, the projects of a department)."""
    if sec not in SECS or not CODE_RE.match(kpi) or p not in PERIODS or (grp and not CODE_RE.match(grp)):
        raise HTTPException(422, "Unknown drill.")
    d = as_of or _latest(ctx)
    res = _run("cmd:drill", f"select GRP, CODE, NAME, PARENT, {VCOLS}, TXT from {FACT}"
               " where AS_OF = %(d)s::date and LVL = 1 and SEC = %(s)s and KPI = %(k)s and P = %(p)s"
               " and (%(g)s is null or GRP = %(g)s) and (%(pa)s is null or PARENT = %(pa)s) order by V1 desc nulls last",
               {"d": d.isoformat(), "s": sec, "k": kpi, "p": p, "g": grp, "pa": parent},
               ["drill", d.isoformat(), sec, kpi, p, grp or "", parent or ""], ctx, max_rows=5000)
    return {"data": {"as_of": d.isoformat(), "sec": sec, "kpi": kpi, "p": p, "grp": grp, "parent": parent,
                     "rows": _dicts(res), "truncated": res.get("truncated", False)}}


# ---- Sales (stores) and Sales (category): any period against any compare period ----------------------------------------
# PULSE.CMD_SALES_DAY (day x store x major category x article season, SAP billing lines = MIS store sale and GP), store master
# PULSE.V_CMD_STORE. Compare: LYSP (last year on the MIS dates, PULSE.V_MIS_LYSP_MAP) or two dates of the user's own.
FIRST_DAY = date(2025, 4, 1)      # the sales history starts here
LYSP_FROM = date(2026, 4, 1)      # LYSP needs last year's sale, so the period must start here or later
SALES_LEGS = """
  mp as (select STORE_CODE st, CAL_DATE d, LYS_DATE ld from V2RETAIL.PULSE.V_MIS_LYSP_MAP
         where %(cf)s is null and CAL_DATE between least(%(f)s::date, %(ssf)s::date) and %(t)s::date),
  legs as (select ST_CD st, DIV dv, SUB_DIV sd, MAJ_CAT mc, SSN ssn, SALE_V s, GM_V g, 0 ls, 0 lg from V2RETAIL.PULSE.CMD_SALES_DAY
           where D between %(f)s::date and %(t)s::date
           union all
           select x.ST_CD, x.DIV, x.SUB_DIV, x.MAJ_CAT, x.SSN, 0, 0, x.SALE_V, x.GM_V
           from mp join V2RETAIL.PULSE.CMD_SALES_DAY x on x.ST_CD = mp.st and x.D = mp.ld where mp.d >= %(f)s::date
           union all
           select ST_CD, DIV, SUB_DIV, MAJ_CAT, SSN, 0, 0, SALE_V, GM_V from V2RETAIL.PULSE.CMD_SALES_DAY
           where %(cf)s is not null and D between %(cf)s::date and %(ct)s::date),
  cut as (select st, max(ld) ld from mp where d = %(ssf)s::date group by 1),
  tot as (select st, sum(s) s, sum(ls) ls from legs group by 1),
  sto as (select tot.st, coalesce(v.STORE_NAME, tot.st) nm, coalesce(v.ZONE, 'UNMAPPED') z, coalesce(v.STATE, 'UNMAPPED') state,
            coalesce(v.AREA_SQFT, 0) area, iff(coalesce(%(cf)s::date, '2025-04-01'::date) >= '2026-04-01'::date, v.AREA_SQFT, v.LY_AREA_SQFT) larea,
            iff(v.OPENING_DATE <= coalesce(%(cssf)s::date, cut.ld, dateadd(year, -1, %(ssf)s::date)) and tot.ls > 0
                and coalesce(v.CLOSED, 0) = 0, 1, 0) o
          from tot left join V2RETAIL.PULSE.V_CMD_STORE v on v.ST_CD = tot.st left join cut on cut.st = tot.st
          where tot.s <> 0 or tot.ls <> 0)"""
STORE_SQL = "with " + SALES_LEGS + """,
  b as (select STORE_CODE st, sum(BUDGET_DAY_V) bgt from V2RETAIL.GOLD.MIS_STORE_DAY where SALES_DATE between %(f)s::date and %(t)s::date group by 1)
  select sto.st, sto.nm, sto.z, sto.state, sto.area, coalesce(sto.larea, 0) larea, sto.o, coalesce(b.bgt, 0) bgt from sto
  left join b on b.st = sto.st order by 1"""
STORE_SSN_SQL = "with " + SALES_LEGS + """
  select st, ssn, sum(s) s, sum(g) g, sum(ls) ls, sum(lg) lg from legs where st in (select st from sto) group by 1, 2 order by 1, 2"""
CAT_SQL = "with " + SALES_LEGS + """
  select l.dv, l.sd, l.mc, l.ssn, sto.o, sum(l.s) s, sum(l.g) g, sum(l.ls) ls, sum(l.lg) lg from legs l join sto on sto.st = l.st
  group by 1, 2, 3, 4, 5 having sum(abs(l.s)) + sum(abs(l.ls)) <> 0 order by 6 desc"""


def _month_start_if_day(f: date, t: date) -> date:
    """MIS old-store rule: the store was open on the compare date of the period start; for a single day, of its month start."""
    return f.replace(day=1) if f == t else f


def _sales_binds(p, as_of, frm, to, cfrom, cto, ctx):
    d = as_of or _latest(ctx)
    if p == "CUS":
        if not frm or not to:
            raise HTTPException(422, "Pick both period dates.")
        f, t = frm, to
    elif p in PERIODS:
        t = d
        f = {"TD": d, "MTD": d.replace(day=1), "YTD": date(d.year if d.month >= 4 else d.year - 1, 4, 1)}[p]
    else:
        raise HTTPException(422, "Unknown period.")
    if (cfrom is None) != (cto is None):
        raise HTTPException(422, "Pick both compare dates.")
    last = _latest(ctx)
    for a, b, what in [(f, t, "The period")] + ([(cfrom, cto, "The compare period")] if cfrom else []):
        if a > b or a < FIRST_DAY or b > last or (b - a).days > 400:
            raise HTTPException(422, "%s must be between %s and %s, start on or before its end and be 400 days at most."
                                % (what, FIRST_DAY.strftime("%d %b %Y"), last.strftime("%d %b %Y")))
    if not cfrom and f < LYSP_FROM:
        raise HTTPException(422, "LYSP needs a period from %s; for earlier dates pick your own compare dates." % LYSP_FROM.strftime("%d %b %Y"))
    iso = lambda x: x.isoformat() if x else None  # noqa: E731
    return d, {"f": iso(f), "t": iso(t), "cf": iso(cfrom), "ct": iso(cto), "ssf": iso(_month_start_if_day(f, t)),
               "cssf": iso(_month_start_if_day(cfrom, cto)) if cfrom else None}


@router.get("/sales")
def sales(view: str = Query(..., pattern="^(ST|CAT)$"), p: str = "MTD", as_of: date | None = Query(None),
          frm: date | None = Query(None, alias="from"), to: date | None = Query(None), cfrom: date | None = Query(None),
          cto: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    """Sale and GP of a period against a compare period. view=ST: stores (zone, state, area, old / new, budget) + store x season
    rows; view=CAT: division x sub-division x major category x season rows, with the floor area and stock of the built day."""
    d, b = _sales_binds(p, as_of, frm, to, cfrom, cto, ctx)
    key = [b[k] or "" for k in ("f", "t", "cf", "ct", "ssf", "cssf")]
    rng = _dicts(_run("cmd:sales-ly", "select min(LYS_DATE)::varchar a, max(LYS_DATE)::varchar b, count(distinct LYS_DATE) n"
                      " from V2RETAIL.PULSE.V_MIS_LYSP_MAP where CAL_DATE between %(f)s::date and %(t)s::date",
                      {"f": b["f"], "t": b["t"]}, ["ly", b["f"], b["t"]], ctx, max_rows=1)) if not cfrom else []
    n = (date.fromisoformat(b["t"]) - date.fromisoformat(b["f"])).days + 1
    out = {"as_of": d.isoformat(), "view": view, "from": b["f"], "to": b["t"], "days": n,
           "lysp": not cfrom, "cfrom": b["cf"] or (rng[0]["a"] if rng else None), "cto": b["ct"] or (rng[0]["b"] if rng else None),
           "cdays": (cto - cfrom).days + 1 if cfrom else n}
    if view == "ST":
        out["stores"] = _dicts(_run("cmd:sales-st", STORE_SQL, b, ["st"] + key, ctx))
        res = _run("cmd:sales-stssn", STORE_SSN_SQL, b, ["stssn"] + key, ctx, max_rows=20000)
    else:
        res = _run("cmd:sales-cat", CAT_SQL, b, ["cat"] + key, ctx, max_rows=20000)
        out["space"] = _dicts(_run("cmd:sales-space", f"select GRP, CODE, PARENT, V7, V8, V9 from {FACT} where AS_OF = %(d)s::date"
                                   " and SEC = 'SALES_CAT' and KPI = 'CAT' and P = 'MTD'", {"d": d.isoformat()},
                                   ["space", d.isoformat()], ctx, max_rows=500))
    if len(res["rows"]) >= 20000:
        raise HTTPException(413, "Too many rows for this period. Pick a shorter one.")
    out["rows"] = _dicts(res)
    return {"data": out}


# ---- 10 Commandments: from the Pulse library (no Snowflake source) ---------------------------------------------------

def _commandments() -> dict:
    """Per department tree: its '... COMMANDMENT ...' folders, the reports filed under them (all levels), and whether a score card
    is among them. Started = the department has a commandments folder; complete = it holds reports; score card = a folder or
    report named '... SCORE CARD ...' / '... SCORECARD ...' in that tree."""
    sql = """
      with t as (select tree from nav.folder where section = 'reports' and not is_archived and tree like 'dept:%%' group by tree),
      cf as (select f.tree, f.id, f.path from nav.folder f where f.section = 'reports' and not f.is_archived
               and upper(f.name) like '%%COMMANDMENT%%'
               and not exists (select 1 from nav.folder p where p.section = 'reports' and not p.is_archived and p.tree = f.tree
                               and upper(p.name) like '%%COMMANDMENT%%' and f.path like p.path || '_%%')),
      sub as (select cf.tree, cf.id root, s.id from cf join nav.folder s on s.tree = cf.tree and s.section = 'reports'
                and not s.is_archived and s.path like cf.path || '%%'),
      it as (select sub.tree, count(distinct i.id) n,
                    count(distinct i.id) filter (where upper(coalesce(i.title, r.name, '')) ~ 'SCORE ?CARD') sc
             from sub join nav.item i on i.folder_id = sub.id left join rpt.report r on r.id = i.report_id group by sub.tree),
      fsc as (select tree, count(*) n from nav.folder where section = 'reports' and not is_archived
                and upper(name) ~ 'SCORE ?CARD' group by tree)
      select t.tree, coalesce(o.name, initcap(replace(substr(t.tree, 6), '_', ' '))) as name,
             (select count(*) from cf where cf.tree = t.tree) as folders, coalesce(it.n, 0) as reports,
             coalesce(it.sc, 0) + coalesce(fsc.n, 0) as scorecards
      from t left join iam.org_node o on o.node_type = 'dept' and 'dept:' || o.code = t.tree
      left join it on it.tree = t.tree left join fsc on fsc.tree = t.tree
      where t.tree <> %s
      order by 2"""
    try:
        with db.tx() as cur:
            rows = db.rows(cur, sql, (TREE,))
    except Exception as e:  # noqa: BLE001 - the deck still loads without this block
        return {"error": str(e)[:200], "depts": []}
    depts = [{"tree": r["tree"], "name": r["name"], "folders": r["folders"], "reports": r["reports"], "scorecards": r["scorecards"],
              "started": r["folders"] > 0, "complete": r["reports"] > 0, "scorecard": r["scorecards"] > 0} for r in rows]
    return {"depts": depts}


# ---- department, folder and link ------------------------------------------------------------------------------------

def seed(cur, rid=None):
    """The CMD Office department (an org node, so it gets its own Reports tree), a 'CMD Dashboard' folder in that tree and a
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
                    (fid, TREE, FOLDER, "The CMD's daily deck: stock, funds, manpower, sales, cashier short, expenditure, projects,"
                     " tasks, purchase, issues, Yes / No and the 10 Commandments.", "/%s/" % fid))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link','/cmd/deck',%s)"
                " on conflict (code) do update set url = excluded.url",
                (REPORT_CODE, "CMD Deck", "The CMD Deck sheet as a page: 17 particulars in a folder sidebar, each with its"
                 " drill-down (store, division, department, RDC, bank ...). Built daily from Snowflake.", DEPT_CODE, ["CMD", "deck"]))
    cur.execute("select id from rpt.report where code = %s", (REPORT_CODE,))
    rep = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports'"
                " and i.report_id = %s", (TREE, rep))
    if not cur.fetchone():
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,10)",
                    (uuid.uuid4(), fid, rep))
