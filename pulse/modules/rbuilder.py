"""Report builder (/report-builder): saved custom grids over the dynamic-report datasets (Postgres ops.rbuilder_view,
migration 0018).

The page itself (pulse/rbuilder/app.js) does the building: department -> data set -> time / product / plant /
parameter hierarchy -> report type (Report or Gap, One liner or Detailed) -> KPI columns, and asks the BI engine
(/api/v1/bi/query) for the numbers, so store scope, the cache and Pulse Mart apply as on every dynamic report. A saved
view stores only those picks. Rules: anyone with reports.view sees their own views and shared views over data sets
they may open; reports.personal saves; reports.design shares; the creator (or reports.design) edits or deletes.
"""
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..iam.context import Ctx
from ..web import require
from .bi import _dataset_visible

router = APIRouter(prefix="/api/v1/rbuilder", tags=["reports"])
VIEW = require("reports.view")
SAVE = require("reports.personal", "reports.design")
MAX_DEF_BYTES = 64_000
COLS = "id, name, dept, dataset, grid, definition, is_shared, created_by, updated_by, created_at, updated_at"


def _row(r, ctx: Ctx) -> dict:
    return {"id": r["id"], "name": r["name"], "dept": r["dept"], "dataset": r["dataset"], "grid": r["grid"],
            "definition": r["definition"] or {}, "isShared": r["is_shared"], "createdBy": r["created_by"],
            "mine": str(r["created_by"]).upper() == str(ctx.emp_code or "").upper(),
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None}


class ViewIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    dept: str = Field(default="", max_length=40)
    dataset: str = Field(min_length=1, max_length=80)
    grid: str = Field(default="report", pattern="^(report|analysis)$")
    definition: dict
    is_shared: bool = False


def _check(cur, body: ViewIn, ctx: Ctx) -> str:
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Give the view a name.")
    if len(json.dumps(body.definition)) > MAX_DEF_BYTES:
        raise HTTPException(422, "This view's filters are too large to save - narrow them.")
    if body.is_shared and not ctx.can("reports.design"):
        raise HTTPException(403, "Only report designers can share a view with everyone.")
    cur.execute("select * from bi.dataset where code = %s", (body.dataset,))
    d = cur.fetchone()
    if not d or not _dataset_visible(d, ctx):
        raise HTTPException(404, "Data set not found.")
    return name


@router.get("/views")
def views(ctx: Ctx = Depends(VIEW)):
    """This user's views and shared views over data sets they may open."""
    with db.tx() as cur:
        cur.execute(f"select {COLS} from ops.rbuilder_view where not is_deleted"
                    " and (is_shared or upper(created_by) = upper(%s)) order by lower(name)", (ctx.emp_code,))
        rows = cur.fetchall()
        cur.execute("select * from bi.dataset")
        visible = {d["code"] for d in cur.fetchall() if _dataset_visible(d, ctx)}
    return {"data": [_row(r, ctx) for r in rows if r["dataset"] in visible],
            "can_save": ctx.can("reports.personal") or ctx.can("reports.design"), "can_share": ctx.can("reports.design")}


@router.post("/views")
def create_view(body: ViewIn, request: Request, ctx: Ctx = Depends(SAVE)):
    from psycopg.types.json import Jsonb
    with db.tx() as cur:
        name = _check(cur, body, ctx)
        cur.execute("insert into ops.rbuilder_view (name, dept, dataset, grid, definition, is_shared, created_by, updated_by)"
                    " values (%s,%s,%s,%s,%s,%s,%s,%s) returning " + COLS,
                    (name, body.dept, body.dataset, body.grid, Jsonb(body.definition), body.is_shared, ctx.emp_code, ctx.emp_code))
        r = cur.fetchone()
        audit.action(cur, ctx, "rbuilder.view.create", "rbuilder_view", r["id"],
                     {"name": name, "dataset": body.dataset, "shared": body.is_shared}, req=request)
    return {"data": _row(r, ctx)}


@router.put("/views/{vid}")
def update_view(vid: int, body: ViewIn, request: Request, ctx: Ctx = Depends(SAVE)):
    from psycopg.types.json import Jsonb
    with db.tx() as cur:
        name = _check(cur, body, ctx)
        cur.execute("select created_by from ops.rbuilder_view where id = %s and not is_deleted for update", (vid,))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "View not found.")
        if str(r["created_by"]).upper() != str(ctx.emp_code or "").upper() and not ctx.can("reports.design"):
            raise HTTPException(403, "'%s' created this view; only they can change it." % r["created_by"])
        cur.execute("update ops.rbuilder_view set name = %s, dept = %s, dataset = %s, grid = %s, definition = %s, is_shared = %s,"
                    " updated_by = %s, updated_at = now() where id = %s returning " + COLS,
                    (name, body.dept, body.dataset, body.grid, Jsonb(body.definition), body.is_shared, ctx.emp_code, vid))
        r = cur.fetchone()
        audit.action(cur, ctx, "rbuilder.view.update", "rbuilder_view", vid,
                     {"name": name, "dataset": body.dataset, "shared": body.is_shared}, req=request)
    return {"data": _row(r, ctx)}


@router.delete("/views/{vid}")
def delete_view(vid: int, request: Request, ctx: Ctx = Depends(SAVE)):
    with db.tx() as cur:
        cur.execute("select created_by, name from ops.rbuilder_view where id = %s and not is_deleted for update", (vid,))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "View not found.")
        if str(r["created_by"]).upper() != str(ctx.emp_code or "").upper() and not ctx.can("reports.design"):
            raise HTTPException(403, "'%s' created this view; only they can delete it." % r["created_by"])
        cur.execute("update ops.rbuilder_view set is_deleted = true, updated_by = %s, updated_at = now() where id = %s",
                    (ctx.emp_code, vid))
        audit.action(cur, ctx, "rbuilder.view.delete", "rbuilder_view", vid, {"name": r["name"]}, req=request)
    return {"data": {"id": vid, "deleted": True}}
