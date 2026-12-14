"""B&M Head Cockpit (/bm/cockpit): one page of RAG KPIs for the Buying & Merchandising head, with drill-through and
actions (owner + due date) on any row.

Four blocks: Sale & margin (sale vs budget, GM %, sell-through), Inventory (cover, stock > 180 days, C-article share),
Buying (OTB used, PR vs GRC pace, re-ordered POs, MSA + store stock vs PR with the month's sale) and Supply (PO pending in Red, POs in a T&A gap,
vendor on-time delivery). Scope APP + GM. A tile drills company -> division -> major category -> item (PO, vendor or
article, where the KPI has items).

Numbers: Snowflake V2RETAIL.PULSE.BM_CKPT_FACT, built by PULSE.SP_BM_CKPT_BUILD (task PULSE.TSK_BM_CKPT_DAILY,
07:20 / 11:20 / 15:20 IST). Thresholds are rows of PULSE.BM_CKPT_KPI: change them there, the next build applies them.
Actions: Postgres ops.bm_action / ops.bm_action_log (migration 0024)."""
import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/bm", tags=["bm"])
VIEW = require("bm.cockpit.view")
ACT = require("bm.cockpit.act")
FACT = "V2RETAIL.PULSE.BM_CKPT_FACT"
KPI = "V2RETAIL.PULSE.BM_CKPT_KPI"
RUN = "V2RETAIL.PULSE.BM_CKPT_RUN"
CACHE_SECONDS = 900

KPIS = ("SALE_ACH", "GM_PCT", "SELL_THRU", "COVER_DAYS", "AGED_180", "C_ART", "OTB_UTIL", "PR_GRC_PACE", "DUP_PO",
        "PO_RED", "TNA_GAP", "VND_OTD", "STK_VS_PR")
LEVELS = ("CO", "DIV", "MJ", "ITEM")
CODE_RE = re.compile(r"^[A-Za-z0-9 _&().,+/'-]{1,80}$")
COLS = ("KPI", "LVL", "CODE", "NAME", "DIV", "MJ", "ACT", "TGT", "VAL", "RAG", "N", "NR", "NA", "NG", "X1", "X2", "X3", "X4", "X5", "X6",
        "T1", "T2", "T3", "DATA_DT")

TREE = "dept:SOURCING"          # the B&M department's Reports tree
FOLDER = "B&M Cockpit"
REPORT_CODE = "bm-cockpit"
ROLE_CODE = "BM_COCKPIT"        # grantable role for people outside the default roles (e.g. the B&M head)


def _run(code, sql, binds, key, ctx, max_rows=5000):
    try:
        return gateway.run_sql(code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=max_rows,
                               bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e


def _rows(res):
    cols = [str(c).upper() for c in res["columns"]]
    out = []
    for r in res["rows"]:
        x = dict(zip(cols, r))
        out.append({k.lower(): (str(v)[:10] if k == "DATA_DT" and v else v) for k, v in x.items()})
    return out


def _latest(ctx) -> date:
    res = _run("bm:latest", f"select max(AS_OF) from {FACT}", {}, ["latest"], ctx, max_rows=1)
    v = res["rows"][0][0] if res["rows"] else None
    if not v:
        raise HTTPException(404, "The B&M cockpit has not been built yet.")
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def _sel():
    return ", ".join(COLS)


# ---- cockpit: config + company and division rows of every KPI ---------------------------------------------------------

@router.get("/cockpit")
def cockpit(as_of: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    d = as_of or _latest(ctx)
    cfg = _run("bm:kpi", f"select KPI, BLOCK, SORT, TITLE, UNIT, G_LO, G_HI, A_LO, A_HI, RULE_TEXT, DEF, SRC from {KPI} order by BLOCK, SORT",
               {}, ["kpi"], ctx, max_rows=100)
    rows = _run("bm:top", f"select {_sel()}, BUILT_AT from {FACT} where AS_OF = %(d)s::date and LVL in ('CO', 'DIV')",
                {"d": d.isoformat()}, ["top", d.isoformat()], ctx)
    # trend: company value on the previous build day and a week before
    hist = _run("bm:hist", f"""select 'prev' SLOT, AS_OF, KPI, VAL, RAG from {FACT} where LVL = 'CO'
                  and AS_OF = (select max(AS_OF) from {FACT} where AS_OF < %(d)s::date)
                union all select 'wk', AS_OF, KPI, VAL, RAG from {FACT} where LVL = 'CO'
                  and AS_OF = (select max(AS_OF) from {FACT} where AS_OF <= dateadd(day, -7, %(d)s::date))""",
                {"d": d.isoformat()}, ["hist", d.isoformat()], ctx, max_rows=100)
    runs = _run("bm:runs", f"select SECTION, STATUS, ERROR, BUILT_AT from {RUN} where AS_OF = %(d)s::date order by BUILT_AT",
                {"d": d.isoformat()}, ["runs", d.isoformat()], ctx, max_rows=100)
    kpis = {}
    for x in _rows(cfg):
        kpis[x["kpi"]] = {**x, "co": None, "divs": [], "prev": None, "wk": None}
    built = None
    for x in _rows(rows):
        k = kpis.get(x["kpi"])
        if not k:
            continue
        built = max(built or "", str(x.pop("built_at") or ""))
        if x["lvl"] == "CO":
            k["co"] = x
        else:
            k["divs"].append(x)
    for h in _rows(hist):
        k = kpis.get(h["kpi"])
        if k:
            k[h["slot"]] = {"as_of": str(h["as_of"])[:10], "val": h["val"], "rag": h["rag"]}
    for k in kpis.values():
        k["divs"].sort(key=lambda r: -(r["tgt"] or 0))
    return {"data": {"as_of": d.isoformat(), "built_at": built, "kpis": list(kpis.values()), "runs": _rows(runs),
                     "actions": _action_counts(), "can_act": ctx.can("bm.cockpit.act")}}


# ---- drill: division / category / item rows of one KPI ----------------------------------------------------------------

@router.get("/cockpit/drill")
def drill(kpi: str, lvl: str = "DIV", div: str | None = None, mj: str | None = None, as_of: date | None = Query(None),
          ctx: Ctx = Depends(VIEW)):
    if kpi not in KPIS or lvl not in LEVELS or (div and not CODE_RE.match(div)) or (mj and not CODE_RE.match(mj)):
        raise HTTPException(422, "Unknown drill.")
    d = as_of or _latest(ctx)
    res = _run("bm:drill", f"""select {_sel()} from {FACT} where AS_OF = %(d)s::date and KPI = %(k)s and LVL = %(l)s
                 and (%(dv)s is null or DIV = %(dv)s) and (%(mj)s is null or MJ = %(mj)s)
                 order by case RAG when 'R' then 0 when 'A' then 1 when 'G' then 2 else 3 end, ACT desc nulls last""",
               {"d": d.isoformat(), "k": kpi, "l": lvl, "dv": div, "mj": mj},
               ["drill", d.isoformat(), kpi, lvl, div or "", mj or ""], ctx, max_rows=3000)
    rows = _rows(res)
    acts = _open_actions(kpi, lvl, [r["code"] for r in rows])
    for r in rows:
        r["action"] = acts.get((r["code"], r["mj"] or "")) or acts.get((r["code"], ""))
    return {"data": {"as_of": d.isoformat(), "kpi": kpi, "lvl": lvl, "div": div, "mj": mj, "rows": rows,
                     "truncated": res.get("truncated", False)}}


# ---- actions ----------------------------------------------------------------------------------------------------------

def _act_dict(r) -> dict:
    out = dict(r)
    for k in ("due_date", "as_of"):
        out[k] = out[k].isoformat() if out.get(k) else None
    for k in ("created_at", "updated_at", "closed_at"):
        out[k] = out[k].isoformat() if out.get(k) else None
    out["val"] = float(out["val"]) if out.get("val") is not None else None
    out["overdue"] = out["status"] == "open" and r["due_date"] < date.today()
    return out


def _action_counts() -> dict:
    with db.tx() as cur:
        cur.execute("select count(*) filter (where status = 'open') open,"
                    " count(*) filter (where status = 'open' and due_date < current_date) overdue,"
                    " count(*) filter (where status = 'open' and due_date between current_date and current_date + 7) due_week,"
                    " count(*) filter (where status = 'done' and closed_at > now() - interval '7 days') done_week"
                    " from ops.bm_action")
        c = dict(cur.fetchone())
        cur.execute("select kpi, count(*) n, count(*) filter (where due_date < current_date) od from ops.bm_action"
                    " where status = 'open' group by kpi")
        c["by_kpi"] = {r["kpi"]: {"open": r["n"], "overdue": r["od"]} for r in cur.fetchall()}
    return c


def _open_actions(kpi: str, lvl: str, codes: list) -> dict:
    if not codes:
        return {}
    with db.tx() as cur:
        cur.execute("select id, code, coalesce(mj, '') mj, owner_code, owner_name, due_date, note, status from ops.bm_action"
                    " where kpi = %s and lvl = %s and status = 'open' and code = any(%s) order by created_at",
                    (kpi, lvl, list({str(c) for c in codes})))
        out = {}
        for r in cur.fetchall():
            out[(r["code"], r["mj"] if lvl == "ITEM" else "")] = {
                "id": r["id"], "owner_code": r["owner_code"], "owner_name": r["owner_name"],
                "due_date": r["due_date"].isoformat(), "note": r["note"], "overdue": r["due_date"] < date.today()}
    return out


@router.get("/owners")
def owners(q: str = Query(min_length=2, max_length=40), ctx: Ctx = Depends(ACT)):
    like = "%" + q.strip().replace("%", "").replace("_", "\\_") + "%"
    with db.tx() as cur:
        cur.execute("select emp_code, display_name, designation, hr_department, location_name from iam.users"
                    " where status = 'active' and (emp_code ilike %s or display_name ilike %s)"
                    " order by (emp_code ilike %s) desc, display_name limit 20", (like, like, q.strip()))
        return {"data": [dict(r) for r in cur.fetchall()]}


@router.get("/actions")
def actions(status: str = "open", kpi: str | None = None, mine: bool = False, ctx: Ctx = Depends(VIEW)):
    if status not in ("open", "overdue", "done", "dropped", "all") or (kpi and kpi not in KPIS):
        raise HTTPException(422, "Unknown filter.")
    where, args = [], []
    if status == "overdue":
        where.append("status = 'open' and due_date < current_date")
    elif status != "all":
        where.append("status = %s")
        args.append(status)
    if kpi:
        where.append("kpi = %s")
        args.append(kpi)
    if mine:
        where.append("(owner_code = %s or created_by = %s)")
        args += [ctx.emp_code, ctx.emp_code]
    sql = ("select * from ops.bm_action" + (" where " + " and ".join(where) if where else "")
           + " order by (status = 'open') desc, due_date, id desc limit 1000")
    with db.tx() as cur:
        cur.execute(sql, args)
        return {"data": [_act_dict(r) for r in cur.fetchall()]}


@router.get("/actions/{aid}/log")
def action_log(aid: int, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        cur.execute("select event, detail, by_code, by_name, at from ops.bm_action_log where action_id = %s order by at desc", (aid,))
        return {"data": [{**dict(r), "at": r["at"].isoformat()} for r in cur.fetchall()]}


class ActionIn(BaseModel):
    kpi: str
    lvl: str
    code: str = Field(min_length=1, max_length=80)
    name: str = Field(default="", max_length=200)
    div: str | None = Field(default=None, max_length=40)
    mj: str | None = Field(default=None, max_length=80)
    rag: str | None = Field(default=None, pattern="^[RAGN]$")
    val: float | None = None
    as_of: date | None = None
    owner_code: str = Field(min_length=2, max_length=20)
    due_date: date
    note: str = Field(default="", max_length=1000)


class ActionUpd(BaseModel):
    status: str | None = Field(default=None, pattern="^(open|done|dropped)$")
    owner_code: str | None = Field(default=None, min_length=2, max_length=20)
    due_date: date | None = None
    note: str | None = Field(default=None, max_length=1000)


def _owner(cur, code: str) -> dict:
    cur.execute("select emp_code, display_name from iam.users where emp_code = %s and status = 'active'", (code.strip().upper(),))
    r = cur.fetchone()
    if not r:
        cur.execute("select emp_code, display_name from iam.users where upper(emp_code) = upper(%s) and status = 'active'", (code.strip(),))
        r = cur.fetchone()
    if not r:
        raise HTTPException(422, "No active employee with that code.")
    return r


@router.post("/actions")
def create_action(body: ActionIn, request: Request, ctx: Ctx = Depends(ACT)):
    if body.kpi not in KPIS or body.lvl not in LEVELS:
        raise HTTPException(422, "Unknown KPI or level.")
    if body.due_date < date.today() - timedelta(days=1):
        raise HTTPException(422, "The due date is in the past.")
    with db.tx() as cur:
        o = _owner(cur, body.owner_code)
        cur.execute("insert into ops.bm_action (kpi, lvl, code, name, div, mj, rag, val, as_of, owner_code, owner_name, due_date,"
                    " note, created_by, created_by_name) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *",
                    (body.kpi, body.lvl, body.code.strip(), body.name.strip(), body.div, body.mj, body.rag, body.val, body.as_of,
                     o["emp_code"], o["display_name"], body.due_date, body.note.strip(), ctx.emp_code, ctx.display_name))
        r = cur.fetchone()
        cur.execute("insert into ops.bm_action_log (action_id, event, detail, by_code, by_name) values (%s,'created',%s,%s,%s)",
                    (r["id"], _json({"owner": o["emp_code"], "due": body.due_date.isoformat(), "note": body.note.strip()}),
                     ctx.emp_code, ctx.display_name))
        audit.action(cur, ctx, "bm.action.create", "bm_action", r["id"],
                     {"kpi": body.kpi, "lvl": body.lvl, "code": body.code, "owner": o["emp_code"], "due": body.due_date.isoformat()},
                     req=request)
    return {"data": _act_dict(r)}


@router.put("/actions/{aid}")
def update_action(aid: int, body: ActionUpd, request: Request, ctx: Ctx = Depends(ACT)):
    with db.tx() as cur:
        cur.execute("select * from ops.bm_action where id = %s for update", (aid,))
        a = cur.fetchone()
        if not a:
            raise HTTPException(404, "No such action.")
        sets, args, events = [], [], []
        if body.owner_code and body.owner_code.strip().upper() != a["owner_code"].upper():
            o = _owner(cur, body.owner_code)
            sets += ["owner_code = %s", "owner_name = %s"]
            args += [o["emp_code"], o["display_name"]]
            events.append(("reassigned", {"from": a["owner_code"], "to": o["emp_code"]}))
        if body.due_date and body.due_date != a["due_date"]:
            sets.append("due_date = %s")
            args.append(body.due_date)
            events.append(("due_changed", {"from": a["due_date"].isoformat(), "to": body.due_date.isoformat()}))
        if body.status and body.status != a["status"]:
            sets.append("status = %s")
            args.append(body.status)
            if body.status == "open":
                sets += ["closed_at = null", "close_note = ''"]
                events.append(("reopened", {}))
            else:
                sets.append("closed_at = now()")
                if body.note is not None:
                    sets.append("close_note = %s")
                    args.append(body.note.strip())
                events.append((body.status, {"note": (body.note or "").strip()}))
        elif body.note is not None and body.note.strip() != a["note"]:
            sets.append("note = %s")
            args.append(body.note.strip())
            events.append(("noted", {"note": body.note.strip()}))
        if not sets:
            return {"data": _act_dict(a)}
        cur.execute("update ops.bm_action set " + ", ".join(sets) + ", updated_at = now() where id = %s returning *", args + [aid])
        r = cur.fetchone()
        for ev, det in events:
            cur.execute("insert into ops.bm_action_log (action_id, event, detail, by_code, by_name) values (%s,%s,%s,%s,%s)",
                        (aid, ev, _json(det), ctx.emp_code, ctx.display_name))
        audit.action(cur, ctx, "bm.action.update", "bm_action", aid, {"events": [e for e, _ in events]}, req=request)
    return {"data": _act_dict(r)}


def _json(d):
    import json
    return json.dumps(d, default=str)


# ---- folder, link and grantable role ----------------------------------------------------------------------------------

def seed(cur, rid=None):
    """The grantable role BM_COCKPIT (view + act) and the cockpit's report row. 14-Dec-2026 (user: "remove cockpit, i want
    only B&M"): the 'B&M Cockpit' folder is no longer in the B&M (SOURCING) Reports tree - it and the link in it are
    archived here, and nothing re-creates them. The page /bm/cockpit itself still works for people with bm.cockpit.view.
    The folder was renamed 'B&M' on the live site (it now holds B&M DASHBOARD as its one liner), so the cockpit link is
    taken out of whichever folder of the tree holds it; only an empty folder still called 'B&M Cockpit' is archived."""
    cur.execute("delete from nav.item i using nav.folder f where f.id = i.folder_id and f.section = 'reports' and f.tree = %s"
                " and i.kind = 'report' and i.report_id in (select id from rpt.report where code = %s)", (TREE, REPORT_CODE))
    cur.execute("select id from nav.folder where section = 'reports' and tree = %s and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived", (TREE, FOLDER))
    for f in cur.fetchall():
        cur.execute("select 1 from nav.item where folder_id = %s union all"
                    " select 1 from nav.folder where parent_id = %s and not is_archived limit 1", (f["id"], f["id"]))
        if not cur.fetchone():   # only archive it when nothing else was put in it
            cur.execute("update nav.folder set is_archived = true, updated_at = now() where id = %s", (f["id"],))
    _seed_role(cur)


def _seed_role(cur):
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department','SOURCING','Data Platform','link','/bm/cockpit',%s)"
                " on conflict (code) do update set url = excluded.url",
                (REPORT_CODE, "B&M Head Cockpit", "Twelve RAG KPIs for buying & merchandising (sale, inventory, OTB, PR vs GRC,"
                 " PO pending, T&A, vendor delivery). Click a tile for divisions, categories and the POs / vendors / articles"
                 " behind it; assign an owner and a due date on any row. Built 07:20 / 11:20 / 15:20 IST.",
                 ["B&M", "cockpit", "RAG"]))
    cur.execute("insert into iam.role (code, name, description, permissions, is_system) values (%s,%s,%s,%s,false)"
                " on conflict (code) do nothing",
                (ROLE_CODE, "B&M Cockpit", "Open the B&M Head Cockpit and assign actions on it",
                 ["bm.cockpit.view", "bm.cockpit.act"]))
