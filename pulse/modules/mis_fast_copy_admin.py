"""MIS WORKSPACE > FAST COPY (26-Dec-2026, Nikhil: "develop under MIS workspace so that I can control from there"): the page
/mis/fast-copy - which added tables have a DuckDB copy (mis_fast_copy), how each copy is doing, the limits, who changed what.
MIS admins only; every change is written to the audit log (object_type fast_copy).

API: /api/v1/mis/fast-copy  GET | PUT /settings | PUT /tables/{name} | POST /tables/{name}/{refresh, delete-copy}
"""
import datetime
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..iam.context import Ctx
from ..web import require
from . import mis_fast_copy as fast
from . import mis_fast_copy_store as store
from . import mis_sf_table as sft

router = APIRouter(prefix="/api/v1/mis/fast-copy", tags=["mis"])
ADMIN = require("mis.admin")
MINUTES = (5, 10, 15, 30, 60)


def _source(name, info):
    """What this server's reports read for a table that is ON: "DuckDB", "Snowflake", or None = not known yet."""
    if not fast._current(name):
        return "Snowflake"
    ex = sft._EX.get(name)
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
    reg = {store.short(n): o for n, o in sft.registered().items()}
    live = store.config()
    out = []
    for n in sorted(set(reg) | set(rows)):
        r, o = rows.get(n) or {}, reg.get(n) or {}
        info = dict(r.get("info") or {})
        info.pop("sig", None)
        on = bool(r.get("enabled"))
        out.append({"name": n, "type": o.get("type") or "Table", "added": n in reg, "enabled": on, "state": r.get("state") or "new",
                    "note": r.get("note"), "pct": r.get("pct"), "state_at": r.get("state_at"), "error": r.get("error"), "error_at": r.get("error_at"),
                    "info": info or None, "data_of": fast._ist(info.get("build_id")) if info else None,
                    "refresh_requested": r.get("refresh_requested_at") is not None, "deleting": r.get("delete_requested_at") is not None,
                    "source": _source("V2RETAIL." + n, info) if live.on and n in live.tables else "Snowflake",
                    "page": sft.page_of("V2RETAIL." + n)})
    return {"tables": out, "history": history, "minutes": MINUTES,
            "settings": {"enabled": s["enabled"], "memory_gb": s["memory_gb"], "threads": s["threads"], "every_min": every,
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


@router.put("/tables/{name}")
def set_table(name: str, body: TableIn, request: Request, ctx: Ctx = Depends(ADMIN)):
    n = _name(name)
    if body.enabled:
        full = "V2RETAIL." + n
        obj = sft.registered().get(full) or sft.registered(refresh=True).get(full)
        if not obj:
            raise HTTPException(404, f"{n} has not been added to the MIS workspace.")
        if obj["type"] != "Table":
            raise HTTPException(422, f"{n} is a view. Snowflake does not tell when a view's data changes, so its copy could show old figures.")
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


class SettingsIn(BaseModel):
    enabled: bool
    memory_gb: int = Field(ge=1, le=16)
    threads: int = Field(ge=1, le=16)
    every_min: int


@router.put("/settings")
def set_settings(body: SettingsIn, request: Request, ctx: Ctx = Depends(ADMIN)):
    if body.every_min not in MINUTES:
        raise HTTPException(422, "Check every " + ", ".join(map(str, MINUTES)) + " minutes.")
    with db.tx() as cur:
        cur.execute("select enabled, memory_gb, threads from ops.fast_copy_setting where id = 1 for update")
        old = dict(cur.fetchone())
        cur.execute("select schedule from ops.job where code = %s", (store.JOB,))
        old["every_min"] = _every((cur.fetchone() or {}).get("schedule"))
        new = body.model_dump()
        diff = {k: [old[k], v] for k, v in new.items() if old[k] != v}
        if not diff:
            return {"ok": True}
        cur.execute("update ops.fast_copy_setting set enabled = %s, memory_gb = %s, threads = %s, updated_by = %s, updated_at = now() where id = 1",
                    (body.enabled, body.memory_gb, body.threads, str(ctx.emp_code)))
        if "every_min" in diff:
            cur.execute("update ops.job set schedule = %s, next_run_at = now() where code = %s", (f"every:{body.every_min}m", store.JOB))
        _log(cur, ctx, request, "settings", "settings", changed=diff)
        if body.enabled and "enabled" in diff:
            _wake(cur, ctx)
    store.forget()
    return {"ok": True}
