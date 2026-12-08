"""PPT TO PO REPORT - tab DETAILS (07-Dec-2026 piyush): a shared sheet users fill in by hand.

Format of Desktop\\PRESENTATION  CMP COST FORMAT.xlsx ("VENDOR PPT TO PRESENTATION"): REC DT, VENDOR NAME, DIV, SUB DIV,
MAJ CAT, CUT. COST, ST. COST, IR. COST, FIN. COST, TOT. CUT TO PACK COST (= the four costs, worked out on the page),
PASS DT, PPT NO, PHOTO (link), REMARKS. Rows live in Postgres ops.ppt_cost_row (migration 0030); every viewer sees the
same rows. Who may read and edit: anyone who can open the PPT TO PO report's master (bm-ppt-to-po). Each change saves one
row's changed cells only (data || patch), so two people editing different cells of a row do not overwrite each other.
Every write is audited (bm.ppt_cost.*). Front end: pulse/mis_ui/pages/ppt-to-po.js (tab DETAILS).
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..iam.context import Ctx
from ..web import require
from .masters import _master

router = APIRouter(prefix="/api/v1/ppt-cost", tags=["bm"])
VIEW = require("masters.view")
MASTER = "bm-ppt-to-po"
FIELDS = ("REC_DT", "VENDOR_NAME", "DIV", "SUB_DIV", "MAJ_CAT", "CUT_COST", "ST_COST", "IR_COST", "FIN_COST",
          "PASS_DT", "PPT_NO", "PHOTO", "REMARKS")
MAX_LEN = {"PHOTO": 1000, "REMARKS": 1000}
MAX_ROWS = 5000
COLS = "id, sort_key, data, created_by_name, updated_by_name, created_at, updated_at"


class RowIn(BaseModel):
    sort_key: float | None = None
    data: dict = Field(default_factory=dict)


class PatchIn(BaseModel):
    data: dict


class MoveIn(BaseModel):
    sort_key: float


def _check(cur, ctx: Ctx):
    _master(cur, MASTER, ctx)          # 404 unless the caller can open the PPT TO PO report's master


def _clean(d: dict) -> dict:
    out = {}
    for k, v in (d or {}).items():
        if k not in FIELDS:
            raise HTTPException(422, "Unknown column %s." % str(k)[:40])
        v = "" if v is None else str(v).strip()
        out[k] = v[:MAX_LEN.get(k, 200)]
    return out


def _row(r) -> dict:
    return {"id": r["id"], "sort_key": r["sort_key"], "data": r["data"] or {}, "created_by": r["created_by_name"],
            "updated_by": r["updated_by_name"], "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None}


def _who(ctx: Ctx):
    return (ctx.emp_code or "")[:20], (ctx.display_name or "")[:120]


@router.get("/rows")
def rows(ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        _check(cur, ctx)
        cur.execute(f"select {COLS} from ops.ppt_cost_row where deleted_at is null order by sort_key, id")
        return {"data": [_row(r) for r in cur.fetchall()], "fields": list(FIELDS)}


@router.post("/rows")
def add(body: RowIn, request: Request, ctx: Ctx = Depends(VIEW)):
    from psycopg.types.json import Jsonb
    data, (emp, name) = _clean(body.data), _who(ctx)
    with db.tx() as cur:
        _check(cur, ctx)
        cur.execute("select count(*) n, coalesce(max(sort_key), 0) mx from ops.ppt_cost_row where deleted_at is null")
        st = cur.fetchone()
        if st["n"] >= MAX_ROWS:
            raise HTTPException(422, "The sheet is full (%d rows)." % MAX_ROWS)
        key = body.sort_key if body.sort_key is not None else st["mx"] + 1024
        cur.execute("insert into ops.ppt_cost_row (sort_key, data, created_by, created_by_name, updated_by, updated_by_name)"
                    f" values (%s, %s, %s, %s, %s, %s) returning {COLS}", (key, Jsonb(data), emp, name, emp, name))
        r = cur.fetchone()
    audit.action_now(ctx, "bm.ppt_cost.add", "ppt_cost_row", str(r["id"]), {"cells": len(data)}, req=request)
    return {"data": _row(r)}


@router.patch("/rows/{rid}")
def edit(rid: int, body: PatchIn, request: Request, ctx: Ctx = Depends(VIEW)):
    from psycopg.types.json import Jsonb
    data, (emp, name) = _clean(body.data), _who(ctx)
    if not data:
        raise HTTPException(422, "Nothing to save.")
    with db.tx() as cur:
        _check(cur, ctx)
        cur.execute("update ops.ppt_cost_row set data = data || %s, updated_by = %s, updated_by_name = %s, updated_at = now()"
                    f" where id = %s and deleted_at is null returning {COLS}", (Jsonb(data), emp, name, rid))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "This row was deleted by someone else. Reload the page.")
    audit.action_now(ctx, "bm.ppt_cost.edit", "ppt_cost_row", str(rid), {"cols": sorted(data)}, req=request)
    return {"data": _row(r)}


@router.patch("/rows/{rid}/move")
def move(rid: int, body: MoveIn, request: Request, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        _check(cur, ctx)
        cur.execute(f"update ops.ppt_cost_row set sort_key = %s where id = %s and deleted_at is null returning {COLS}",
                    (body.sort_key, rid))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "This row was deleted by someone else. Reload the page.")
    audit.action_now(ctx, "bm.ppt_cost.move", "ppt_cost_row", str(rid), {"sort_key": body.sort_key}, req=request)
    return {"data": _row(r)}


@router.delete("/rows/{rid}")
def remove(rid: int, request: Request, ctx: Ctx = Depends(VIEW)):
    emp, name = _who(ctx)
    with db.tx() as cur:
        _check(cur, ctx)
        cur.execute("update ops.ppt_cost_row set deleted_at = now(), updated_by = %s, updated_by_name = %s"
                    " where id = %s and deleted_at is null returning id", (emp, name, rid))
        r = cur.fetchone()
    audit.action_now(ctx, "bm.ppt_cost.delete", "ppt_cost_row", str(rid), None, req=request)
    return {"ok": bool(r)}
