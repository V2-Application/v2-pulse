"""HR Head Cockpit (/hr/cockpit): one page of RAG KPIs for the HR head, with drill-through and actions (owner + due
date) on any row. Same design as the B&M Head Cockpit (bm_cockpit.py).

Four blocks: Manpower (budget seats filled, employees over budget, stores short of SM / ASM), Attendance (attendance %,
absent 7+ days, miss punch), Exits (attrition, exits within 90 days of joining, F&F pending over 45 days) and Cost & care
(store manpower cost to sale, salary CTC vs last month, mediclaim staff without card). A tile drills company -> location
type (STORE / DC / HUB / HO / CENTRAL) -> location -> employee or seat (where the KPI has items).

Numbers: Snowflake V2RETAIL.PULSE.HR_CKPT_FACT, built by PULSE.SP_HR_CKPT_BUILD (task PULSE.TSK_HR_CKPT_DAILY,
07:35 / 10:35 / 13:35 IST, 20 min after the HRMS -> PULSE.HR_* refresh) from the same PULSE.HR_* tables as the HR Reports
folder. Thresholds are rows of PULSE.HR_CKPT_KPI: change them there, the next build applies them.
Actions: Postgres ops.hr_action / ops.hr_action_log (migration 0026)."""
import re
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/hrck", tags=["hrck"])
VIEW = require("hr.cockpit.view")
ACT = require("hr.cockpit.act")
FACT = "V2RETAIL.PULSE.HR_CKPT_FACT"
KPI = "V2RETAIL.PULSE.HR_CKPT_KPI"
RUN = "V2RETAIL.PULSE.HR_CKPT_RUN"
CACHE_SECONDS = 900

# KPI codes are rows of PULSE.HR_CKPT_KPI; any code of this shape is accepted, so a KPI can be swapped in Snowflake
# (and the page's K map) without a restart. Unknown codes simply return no rows.
KPI_RE = re.compile(r"^[A-Z0-9_]{2,24}$")
LEVELS = ("CO", "DIV", "MJ", "ITEM")
CODE_RE = re.compile(r"^[A-Za-z0-9 _&().,+/'-]{1,80}$")
COLS = ("KPI", "LVL", "CODE", "NAME", "DIV", "MJ", "ACT", "TGT", "VAL", "RAG", "N", "NR", "NA", "NG", "X1", "X2", "X3", "X4", "X5", "X6",
        "T1", "T2", "T3", "DATA_DT")

TREE = "dept:HR"               # the HR department's Reports tree
FOLDER = "HR Cockpit"
REPORT_CODE = "hr-cockpit"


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
    res = _run("hrck:latest", f"select max(AS_OF) from {FACT}", {}, ["latest"], ctx, max_rows=1)
    v = res["rows"][0][0] if res["rows"] else None
    if not v:
        raise HTTPException(404, "The HR cockpit has not been built yet.")
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def _sel():
    return ", ".join(COLS)


# ---- cockpit: config + company and division rows of every KPI ---------------------------------------------------------

@router.get("/cockpit")
def cockpit(as_of: date | None = Query(None), ctx: Ctx = Depends(VIEW)):
    d = as_of or _latest(ctx)
    cfg = _run("hrck:kpi", f"select KPI, BLOCK, SORT, TITLE, UNIT, G_LO, G_HI, A_LO, A_HI, RULE_TEXT, DEF, SRC from {KPI} order by BLOCK, SORT",
               {}, ["kpi"], ctx, max_rows=100)
    rows = _run("hrck:top", f"select {_sel()}, BUILT_AT from {FACT} where AS_OF = %(d)s::date and LVL in ('CO', 'DIV')",
                {"d": d.isoformat()}, ["top", d.isoformat()], ctx)
    # trend: company value on the previous build day and a week before
    hist = _run("hrck:hist", f"""select 'prev' SLOT, AS_OF, KPI, VAL, RAG from {FACT} where LVL = 'CO'
                  and AS_OF = (select max(AS_OF) from {FACT} where AS_OF < %(d)s::date)
                union all select 'wk', AS_OF, KPI, VAL, RAG from {FACT} where LVL = 'CO'
                  and AS_OF = (select max(AS_OF) from {FACT} where AS_OF <= dateadd(day, -7, %(d)s::date))""",
                {"d": d.isoformat()}, ["hist", d.isoformat()], ctx, max_rows=100)
    runs = _run("hrck:runs", f"select SECTION, STATUS, ERROR, BUILT_AT from {RUN} where AS_OF = %(d)s::date order by BUILT_AT",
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
                     "actions": _action_counts(), "can_act": ctx.can("hr.cockpit.act")}}


# ---- drill: division / category / item rows of one KPI ----------------------------------------------------------------

@router.get("/cockpit/drill")
def drill(kpi: str, lvl: str = "DIV", div: str | None = None, mj: str | None = None, as_of: date | None = Query(None),
          ctx: Ctx = Depends(VIEW)):
    if not KPI_RE.match(kpi) or lvl not in LEVELS or (div and not CODE_RE.match(div)) or (mj and not CODE_RE.match(mj)):
        raise HTTPException(422, "Unknown drill.")
    d = as_of or _latest(ctx)
    res = _run("hrck:drill", f"""select {_sel()} from {FACT} where AS_OF = %(d)s::date and KPI = %(k)s and LVL = %(l)s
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
                    " from ops.hr_action")
        c = dict(cur.fetchone())
        cur.execute("select kpi, count(*) n, count(*) filter (where due_date < current_date) od from ops.hr_action"
                    " where status = 'open' group by kpi")
        c["by_kpi"] = {r["kpi"]: {"open": r["n"], "overdue": r["od"]} for r in cur.fetchall()}
    return c


def _open_actions(kpi: str, lvl: str, codes: list) -> dict:
    if not codes:
        return {}
    with db.tx() as cur:
        cur.execute("select id, code, coalesce(mj, '') mj, owner_code, owner_name, due_date, note, status from ops.hr_action"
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
    if status not in ("open", "overdue", "done", "dropped", "all") or (kpi and not KPI_RE.match(kpi)):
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
    sql = ("select * from ops.hr_action" + (" where " + " and ".join(where) if where else "")
           + " order by (status = 'open') desc, due_date, id desc limit 1000")
    with db.tx() as cur:
        cur.execute(sql, args)
        return {"data": [_act_dict(r) for r in cur.fetchall()]}


@router.get("/actions/{aid}/log")
def action_log(aid: int, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        cur.execute("select event, detail, by_code, by_name, at from ops.hr_action_log where action_id = %s order by at desc", (aid,))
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
    if not KPI_RE.match(body.kpi) or body.lvl not in LEVELS:
        raise HTTPException(422, "Unknown KPI or level.")
    if body.due_date < date.today() - timedelta(days=1):
        raise HTTPException(422, "The due date is in the past.")
    with db.tx() as cur:
        o = _owner(cur, body.owner_code)
        cur.execute("insert into ops.hr_action (kpi, lvl, code, name, div, mj, rag, val, as_of, owner_code, owner_name, due_date,"
                    " note, created_by, created_by_name) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *",
                    (body.kpi, body.lvl, body.code.strip(), body.name.strip(), body.div, body.mj, body.rag, body.val, body.as_of,
                     o["emp_code"], o["display_name"], body.due_date, body.note.strip(), ctx.emp_code, ctx.display_name))
        r = cur.fetchone()
        cur.execute("insert into ops.hr_action_log (action_id, event, detail, by_code, by_name) values (%s,'created',%s,%s,%s)",
                    (r["id"], _json({"owner": o["emp_code"], "due": body.due_date.isoformat(), "note": body.note.strip()}),
                     ctx.emp_code, ctx.display_name))
        audit.action(cur, ctx, "hr.action.create", "hr_action", r["id"],
                     {"kpi": body.kpi, "lvl": body.lvl, "code": body.code, "owner": o["emp_code"], "due": body.due_date.isoformat()},
                     req=request)
    return {"data": _act_dict(r)}


@router.put("/actions/{aid}")
def update_action(aid: int, body: ActionUpd, request: Request, ctx: Ctx = Depends(ACT)):
    with db.tx() as cur:
        cur.execute("select * from ops.hr_action where id = %s for update", (aid,))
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
        cur.execute("update ops.hr_action set " + ", ".join(sets) + ", updated_at = now() where id = %s returning *", args + [aid])
        r = cur.fetchone()
        for ev, det in events:
            cur.execute("insert into ops.hr_action_log (action_id, event, detail, by_code, by_name) values (%s,%s,%s,%s,%s)",
                        (aid, ev, _json(det), ctx.emp_code, ctx.display_name))
        audit.action(cur, ctx, "hr.action.update", "hr_action", aid, {"events": [e for e, _ in events]}, req=request)
    return {"data": _act_dict(r)}


def _json(d):
    import json
    return json.dumps(d, default=str)
