"""CMD Deck (/cmd/deck): the CMD's one-page deck in its own department "CMD Office" (tree dept:CMD_OFFICE).

The particulars and their columns follow the CMD's sheet (Desktop "CMD Deck.xlsx"): 1 Stock, 2 Fund closing, 3 Employee short /
excess, 4 Sales (stores), 5 Sales (category), 6 Cashier short, 7 Expenditure, 8 Projects, 9 Task tracker, 10 Purchase,
11 Issue tracker (store), 12 Issue tracker (vendor), 13-16 Yes / No (HO, store, RDC, hub), 17 10 Commandments.

Numbers: Snowflake V2RETAIL.PULSE.CMD_DECK_FACT, built daily by PULSE.SP_CMD_DECK_BUILD (task PULSE.TSK_CMD_DECK_DAILY,
snowflake/cmd-deck). Most figures are read from the same tables as the CEO Cockpit (CEO_CKPT_CELL / CEO_CKPT_DRILL), the Retail
Head Dashboard (RHD_SALES_STORE_SNAP) and the CEO Command Centre (CXO snapshot); people and tracker figures from Karma and the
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
