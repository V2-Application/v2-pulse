"""MIS WORKSPACE > FAST COPY (26-Dec-2026, Nikhil: "develop under MIS workspace so that I can control from there"): the page
/mis/fast-copy - which added tables have a DuckDB copy (mis_fast_copy), how each copy is doing, the limits, who changed what.
MIS admins only; every change is written to the audit log (object_type fast_copy).
28-Dec-2026 (Nikhil: "remove button is also required, see what's missing, user will manage"): Remove = off and the copy deleted; bulk
actions; /reports = every saved preset of the tables, whether the copy answers it and, if not, why.

API: /api/v1/mis/fast-copy  GET | GET /reports | PUT /settings | PUT /tables/{name} | POST /tables/{name}/{refresh, delete-copy, remove} | POST /bulk
"""
import datetime
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..iam.context import Ctx
from ..web import require
from . import mis_explorer_engine as eng
from . import mis_fast_copy as fast
from . import mis_fast_copy_store as store
from . import mis_sf_table as sft

router = APIRouter(prefix="/api/v1/mis/fast-copy", tags=["mis"])
ADMIN = require("mis.admin")
MINUTES = (5, 10, 15, 30, 60)
PLAN_MINUTES = (30, 60, 120, 240)     # how old the PR/PO and plan columns may be
log = logging.getLogger("pulse.fastcopy")


def _objects(refresh=False) -> dict:
    """{'V2RETAIL.S.N': {type ...}} of all that can be on the page: the added tables, the reports of several, the Planning reports' tables."""
    return {**sft.registered(refresh), **sft.OWN, **{n: {"type": "Table", "report": " / ".join(e.name for e in exs), "page": _page_of(exs[0])}
                                                    for n, exs in fast.reports().items()}}


def _page_of(ex):
    return "/mis/pln-explorer?rpt=" + ex.prefix.rsplit("/", 1)[-1]


def _ex(name):
    """The explorer of a table as far as this process has it."""
    return fast.reports()[name][0] if name in fast.reports() else sft._EX.get(name)


def _source(name, info):
    """What this server's reports read for a table that is ON: "DuckDB", "Snowflake", or None = not known yet."""
    if not fast._current(name):
        return "Snowflake"
    ex = _ex(name)
    live = fast._live_sig(sft._read, name, fast._others(ex.fast_spec)) if ex else None
    if live is None:
        return None
    return "DuckDB" if live == fast._current(name)["info"]["sig"] else "Snowflake"


def _every(schedule) -> int | None:
    m = re.match(r"^every:(\d+)m$", str(schedule or ""))
    return int(m.group(1)) if m else None


@router.get("")
def overview(ctx: Ctx = Depends(ADMIN)):
    with db.tx() as cur:
        cur.execute("select * from ops.fast_copy_setting where id = 1")
        s = cur.fetchone()
        cur.execute("select * from ops.fast_copy_table")
        rows = {r["name"]: r for r in cur.fetchall()}
        cur.execute("select schedule, enabled from ops.job where code = %s", (store.JOB,))
        job = cur.fetchone() or {"schedule": "", "enabled": False}
        cur.execute("select ts, actor_emp_code, action, object_id, details from audit.event where object_type = 'fast_copy'"
                    " order by ts desc limit 50")
        history = [{"at": r["ts"], "by": (r["details"] or {}).get("by_name") or r["actor_emp_code"], "action": r["action"],
                    "table": r["object_id"], "details": r["details"]} for r in cur.fetchall()]
    every = _every(job["schedule"])
    seen = s["worker_at"]
    late = seen is None or datetime.datetime.now(datetime.timezone.utc) - seen > datetime.timedelta(minutes=max(30, 3 * (every or 10)))
    reg = {store.short(n): o for n, o in _objects().items()}
    live = store.config()
    out = []
    for n in sorted(set(reg) | set(rows)):
        r, o = rows.get(n) or {}, reg.get(n) or {}
        info = dict(r.get("info") or {})
        info.pop("sig", None)
        info["plan"] = bool(info.get("plan")) if info else None
        on = bool(r.get("enabled"))
        out.append({"name": n, "type": o.get("type") or "Table", "added": n in reg, "enabled": on, "state": r.get("state") or "new",
                    "note": r.get("note"), "pct": r.get("pct"), "state_at": r.get("state_at"), "error": r.get("error"), "error_at": r.get("error_at"),
                    "info": info if r.get("info") else None, "data_of": fast._ist(info.get("build_id")) if r.get("info") else None,
                    "refresh_requested": r.get("refresh_requested_at") is not None, "deleting": r.get("delete_requested_at") is not None,
                    "source": _source("V2RETAIL." + n, info) if live.on and n in live.tables else "Snowflake",
                    "page": o.get("page") or sft.page_of("V2RETAIL." + n), "report": o.get("report")})
    out = [t for t in out if t["added"] or t["enabled"] or t["info"] or t["deleting"]]   # taken out of the workspace and its copy removed: gone
    return {"tables": out, "history": history, "minutes": MINUTES, "plan_minutes": PLAN_MINUTES,
            "settings": {"enabled": s["enabled"], "memory_gb": s["memory_gb"], "threads": s["threads"], "every_min": every, "plan_age_min": s.get("plan_age_min"),
                         "folder": s["folder"], "free_gb": s["free_gb"], "updated_by": s["updated_by"], "updated_at": s["updated_at"]},
            "worker": {"seen_at": seen, "late": late, "job_on": job["enabled"]}}


def _name(name: str) -> str:
    return store.short(".".join(sft._fqn(name)))


def _by(ctx) -> str:
    return getattr(ctx, "display_name", None) or str(ctx.emp_code)


def _log(cur, ctx, request, what, obj, **details):
    audit.action(cur, ctx, "mis.fast_copy." + what, "fast_copy", obj, {**details, "by_name": _by(ctx)}, req=request)


def _wake(cur, ctx):
    """The worker checks now instead of at its next round."""
    cur.execute("insert into ops.job_request (job_code, requested_by) select %s, %s where not exists"
                " (select 1 from ops.job_request where job_code = %s and claimed_at is null)", (store.JOB, ctx.user_id, store.JOB))


class TableIn(BaseModel):
    enabled: bool


def _can_copy(n: str):
    full = "V2RETAIL." + n
    obj = _objects().get(full) or _objects(refresh=True).get(full)
    if not obj:
        raise HTTPException(404, f"{n} has not been added to the MIS workspace.")
    if obj["type"] not in ("Table", "Report"):   # Report = of tables only, each with its own version
        raise HTTPException(422, f"{n} is a view. Snowflake does not tell when a view's data changes, so its copy could show old figures.")


def _remove(cur, n: str) -> bool:
    """Off, and the copy deleted by the worker. False when there was nothing to remove."""
    cur.execute("update ops.fast_copy_table set enabled = false, refresh_requested_at = null, delete_requested_at = now(), updated_at = now()"
                " where name = %s and (enabled or info is not null) returning name", (n,))
    return cur.fetchone() is not None


@router.put("/tables/{name}")
def set_table(name: str, body: TableIn, request: Request, ctx: Ctx = Depends(ADMIN)):
    n = _name(name)
    if body.enabled:
        _can_copy(n)
    with db.tx() as cur:
        cur.execute("insert into ops.fast_copy_table as t (name, enabled, updated_by) values (%s, %s, %s) on conflict (name) do update"
                    " set enabled = excluded.enabled, updated_by = excluded.updated_by, updated_at = now(), refresh_requested_at = null,"
                    " delete_requested_at = case when excluded.enabled then null else t.delete_requested_at end",
                    (n, body.enabled, str(ctx.emp_code)))
        _log(cur, ctx, request, "on" if body.enabled else "off", n)
        if body.enabled:
            _wake(cur, ctx)
    store.forget()
    return {"ok": True}


@router.post("/tables/{name}/refresh")
def refresh(name: str, request: Request, ctx: Ctx = Depends(ADMIN)):
    n = _name(name)
    with db.tx() as cur:
        cur.execute("update ops.fast_copy_table t set refresh_requested_at = now() from ops.fast_copy_setting s"
                    " where t.name = %s and t.enabled and s.enabled returning t.name", (n,))
        if not cur.fetchone():
            raise HTTPException(409, f"Fast copy is off for {n}. Switch it on first.")
        _log(cur, ctx, request, "refresh", n)
        _wake(cur, ctx)
    return {"ok": True}


@router.post("/tables/{name}/delete-copy")
def delete_copy(name: str, request: Request, ctx: Ctx = Depends(ADMIN)):
    n = _name(name)
    with db.tx() as cur:
        cur.execute("update ops.fast_copy_table set delete_requested_at = now() where name = %s and not enabled returning name", (n,))
        if not cur.fetchone():
            raise HTTPException(409, f"Switch fast copy off for {n} before deleting its copy.")
        _log(cur, ctx, request, "delete", n)
        _wake(cur, ctx)
    return {"ok": True}


@router.post("/tables/{name}/remove")
def remove(name: str, request: Request, ctx: Ctx = Depends(ADMIN)):
    n = _name(name)
    with db.tx() as cur:
        if not _remove(cur, n):
            raise HTTPException(409, f"{n} has no copy to remove.")
        _log(cur, ctx, request, "remove", n)
        _wake(cur, ctx)
    store.forget()
    return {"ok": True}


class BulkIn(BaseModel):
    names: list[str] = Field(min_length=1, max_length=200)
    action: Literal["on", "off", "refresh", "remove"]


@router.post("/bulk")
def bulk(body: BulkIn, request: Request, ctx: Ctx = Depends(ADMIN)):
    """One action on many tables, all or none. Tables it does not apply to (already on, nothing to remove ...) are left as they are."""
    names, done = list(dict.fromkeys(_name(n) for n in body.names)), []
    if body.action == "on":
        for n in names:
            _can_copy(n)
    with db.tx() as cur:
        for n in names:
            if body.action == "remove":
                hit = _remove(cur, n)
            elif body.action == "refresh":
                cur.execute("update ops.fast_copy_table t set refresh_requested_at = now() from ops.fast_copy_setting s"
                            " where t.name = %s and t.enabled and s.enabled returning t.name", (n,))
                hit = cur.fetchone() is not None
            elif body.action == "off":
                cur.execute("update ops.fast_copy_table set enabled = false, refresh_requested_at = null, updated_by = %s, updated_at = now()"
                            " where name = %s and enabled returning name", (str(ctx.emp_code), n))
                hit = cur.fetchone() is not None
            else:
                cur.execute("insert into ops.fast_copy_table as t (name, enabled, updated_by) values (%s, true, %s) on conflict (name) do update"
                            " set enabled = true, updated_by = excluded.updated_by, updated_at = now(), refresh_requested_at = null,"
                            " delete_requested_at = null where not t.enabled returning name", (n, str(ctx.emp_code)))
                hit = cur.fetchone() is not None
            if hit:
                _log(cur, ctx, request, body.action, n)
                done.append(n)
        if done and body.action != "off":
            _wake(cur, ctx)
    store.forget()
    return {"ok": True, "done": done}


# ── which presets the copies answer ──
_REP = {"at": 0.0, "val": None}       # {table: [{"name", "owner", "sql": [(sql, params)]}]} - the reasons are worked out for each answer
_REP_L = threading.Lock()
REP_S = 600


def _queries(ex, state):
    """The page and TOTAL queries of a preset as the explorer writes them; nothing is run."""
    m = ex._ready()
    calcs = state.get("calcs") or []
    req = eng.RowsReq(cols=[c for c in state.get("pcols") or [] if not str(c).startswith("_d_")], calcs=calcs,
                      col_filters=[dict(f, col=k[3:] if k.startswith("_d_") else k) for k, f in (state.get("cf") or {}).items() if isinstance(f, dict)])
    _d, _k, inner, ow, order, params = ex._rows_sql(req, m)
    sel, keys = ex._measure_sql(m["cat"], req.cols)
    return [(f"SELECT * FROM ({inner}){ow} ORDER BY {order} LIMIT 200", params), (f"SELECT {', '.join(sel)} FROM {ex.src_for(m, keys)}", [])]


def _presets_of(full):
    exs = fast.reports().get(full) or [sft.explorer(full, must=False)]
    return [p for ex in exs if ex for p in _presets(ex, full)]


def _presets(ex, full):
    ex.config()
    views = [("Default columns", None, {})]
    try:
        _n, rows = sft._read(f"SELECT EMP_CODE, TO_VARCHAR(VIEWS) FROM {ex.cfg_table}_VIEWS", [])
    except Exception:   # noqa: BLE001 - nobody has saved a preset of this table: there is no such table yet
        rows = []
    for emp, raw in rows:
        d = json.loads(raw) if raw else {}
        views += [(v["name"], str(d.get("owner_name") or emp), v.get("state") or {}) for v in d.get("views") or [] if v.get("name")]
    out = []
    for name, owner, state in views:
        try:
            out.append({"name": name, "owner": owner, "ex": ex, "sql": _queries(ex, state)})
        except Exception as e:   # noqa: BLE001 - one odd preset must not hide the others
            log.warning("fast copy: preset %s of %s not read: %s", name, full, str(e)[:200])
            out.append({"name": name, "owner": owner, "sql": None})
    return out


def _reason(full, p):
    """None = the copy answers; else a key of fast.WHY ("unknown" = not known yet)."""
    if p["sql"] is None:
        return "unknown"
    ex = p["ex"]
    for sql, params in p["sql"]:
        try:
            fast.check(ex, full, sft._read, sql, params)
        except fast.Miss as e:
            if str(e) == "old" and fast._live_sig(sft._read, full, fast._others(ex.fast_spec)) is None:
                return "unknown"   # its version is being read
            return str(e)
        except Exception as e:   # noqa: BLE001
            log.warning("fast copy: %s not checked: %s", full, str(e)[:200])
            return "unknown"
    return None


@router.get("/reports")
def reports(refresh: bool = False, ctx: Ctx = Depends(ADMIN)):
    """{table: [{name, owner, reason}]} of every added table; the saved presets are read again after ten minutes."""
    with _REP_L:
        if refresh or _REP["val"] is None or time.time() - _REP["at"] > REP_S:
            full = [n for n, o in _objects().items() if o.get("type") in ("Table", "Report")]

            def one(n):
                try:
                    return _presets_of(n)
                except Exception as e:   # noqa: BLE001 - a dropped table
                    log.warning("fast copy: presets of %s not read: %s", n, str(e)[:200])
                    return []
            with ThreadPoolExecutor(4) as tp:
                _REP.update(val=dict(zip(full, tp.map(one, full))), at=time.time())
        val = _REP["val"]
    return {"why": {**fast.WHY, "unknown": "not checked yet"},
            "tables": {store.short(n): [{"name": p["name"], "owner": p["owner"], "reason": _reason(n, p)} for p in ps] for n, ps in val.items()}}


class SettingsIn(BaseModel):
    enabled: bool
    memory_gb: int = Field(ge=1, le=16)
    threads: int = Field(ge=1, le=16)
    every_min: int
    plan_age_min: int | None = None     # how old the PR/PO and plan columns may be; None = read from Snowflake


@router.put("/settings")
def set_settings(body: SettingsIn, request: Request, ctx: Ctx = Depends(ADMIN)):
    if body.every_min not in MINUTES:
        raise HTTPException(422, "Check every " + ", ".join(map(str, MINUTES)) + " minutes.")
    if body.plan_age_min is not None and (body.plan_age_min not in PLAN_MINUTES or body.plan_age_min < 2 * body.every_min):
        raise HTTPException(422, "The age allowed for PR/PO and plan columns must be " + ", ".join(map(str, PLAN_MINUTES))
                            + " minutes, and at least twice the time between checks.")
    with db.tx() as cur:
        cur.execute("select * from ops.fast_copy_setting where id = 1 for update")
        row = cur.fetchone()
        old = {k: row.get(k) for k in ("enabled", "memory_gb", "threads", "plan_age_min")}
        cur.execute("select schedule from ops.job where code = %s", (store.JOB,))
        old["every_min"] = _every((cur.fetchone() or {}).get("schedule"))
        new = body.model_dump()
        diff = {k: [old[k], v] for k, v in new.items() if old[k] != v}
        if not diff:
            return {"ok": True}
        cur.execute("update ops.fast_copy_setting set enabled = %s, memory_gb = %s, threads = %s, updated_by = %s, updated_at = now() where id = 1",
                    (body.enabled, body.memory_gb, body.threads, str(ctx.emp_code)))
        if "plan_age_min" in diff:
            cur.execute("update ops.fast_copy_setting set plan_age_min = %s where id = 1", (body.plan_age_min,))
        if "every_min" in diff:
            cur.execute("update ops.job set schedule = %s, next_run_at = now() where code = %s", (f"every:{body.every_min}m", store.JOB))
        _log(cur, ctx, request, "settings", "settings", changed=diff)
        if body.enabled and {"enabled", "plan_age_min"} & set(diff):
            _wake(cur, ctx)
    store.forget()
    return {"ok": True}
