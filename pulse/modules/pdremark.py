"""PD report remarks (30-11-2026, V65022): an editable REMARK on PRODUCT DEVELOPMENT Masters pages.

CRTN WIP REPORT - DD03 (master crtn-wip-dd03): one remark per MASTER PRODUCTION ORDER, typed in the grid (front end:
static/assets/pulse-pdremark.js). Stored in Snowflake V2RETAIL.PULSE.CRTN_WIP_REMARK (+ every save in CRTN_WIP_REMARK_LOG)
and joined into the page's view PULSE.V_RPT_DD03_CRTN_WIP_RMK, so REMARK is a normal column (filter, sort, Excel).
Who may save: anyone who can open the master (same visibility check as /masters/{code}/rows). Writes run as PULSE_SVC_ROLE,
which holds INSERT / UPDATE on these two tables only. Each save bumps mst.master.updated_at, which is part of the master's
query-cache key, so the next page load reads the new remark. Every save is audited (pd.remark).
"""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from .masters import _master

router = APIRouter(prefix="/api/v1/pd-remarks")
VIEW = require("masters.view")
NOW_IST = "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz"
KEY_RE = re.compile(r"^[A-Za-z0-9_./-]{1,40}$")
MAX_LEN = 500

# master code -> remark table, history table, key column (the column the front end reads the key from)
REPORTS = {
    "crtn-wip-dd03": {"table": "V2RETAIL.PULSE.CRTN_WIP_REMARK", "log": "V2RETAIL.PULSE.CRTN_WIP_REMARK_LOG",
                      "key": "MASTER_PRODUCTION_ORDER"},
}


class RemarkIn(BaseModel):
    key: str = Field(min_length=1, max_length=40)
    remark: str = Field("", max_length=2000)


def _cfg(code: str) -> dict:
    cfg = REPORTS.get(code)
    if not cfg:
        raise HTTPException(404, "This report has no editable remark.")
    return cfg


@router.get("/{code}")
def info(code: str, ctx: Ctx = Depends(VIEW)):
    """What the front end needs: is the remark editable here, which column holds the key."""
    cfg = _cfg(code)
    with db.tx() as cur:
        _master(cur, code, ctx)
    return {"code": code, "key": cfg["key"], "max_len": MAX_LEN, "can_edit": True}


@router.put("/{code}")
def save(code: str, body: RemarkIn, request: Request, ctx: Ctx = Depends(VIEW)):
    cfg = _cfg(code)
    with db.tx() as cur:
        m = _master(cur, code, ctx)          # 404 unless the caller can open this master
    key = body.key.strip()
    if not KEY_RE.match(key):
        raise HTTPException(422, "Unknown row.")
    remark = " ".join(body.remark.split())[:MAX_LEN]   # one line, trimmed
    name = (ctx.display_name or "")[:120]
    emp = (ctx.emp_code or "")[:20]
    binds = {"k": key, "r": remark or None, "e": emp, "n": name}
    try:
        old = gateway._execute(f"select REMARK from {cfg['table']} where MASTER_PRODUCTION_ORDER = %(k)s", {"k": key}, 1,
                               "pd-remark")[0]
        gateway._execute(
            f"merge into {cfg['table']} t using (select %(k)s as K, %(r)s as R, %(e)s as E, %(n)s as N) s"
            f" on t.MASTER_PRODUCTION_ORDER = s.K"
            f" when matched then update set REMARK = s.R, UPDATED_BY = s.E, UPDATED_BY_NAME = s.N, UPDATED_AT = {NOW_IST}"
            f" when not matched then insert (MASTER_PRODUCTION_ORDER, REMARK, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" values (s.K, s.R, s.E, s.N, {NOW_IST})", binds, 1, "pd-remark")
        gateway._execute(
            f"insert into {cfg['log']} (MASTER_PRODUCTION_ORDER, OLD_REMARK, NEW_REMARK, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" select %(k)s, %(o)s, %(r)s, %(e)s, %(n)s, {NOW_IST}",
            {**binds, "o": (old[0].get("remark") if old else None)}, 1, "pd-remark")
    except Exception as e:  # noqa: BLE001
        audit.action_now(ctx, "pd.remark", "master", code, {"key": key, "error": str(e)[:300]}, outcome="failed", req=request)
        raise HTTPException(502, "Could not save the remark. Try again.")
    with db.tx() as cur:   # new cache key for the master's pages, so a reload shows the saved remark
        cur.execute("update mst.master set updated_at = now() where id = %s", (m["id"],))
    audit.action_now(ctx, "pd.remark", "master", code, {"key": key, "len": len(remark)}, req=request)
    return {"ok": True, "key": key, "remark": remark, "by": name}
