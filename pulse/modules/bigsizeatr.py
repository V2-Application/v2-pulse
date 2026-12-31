"""BIG SIZE ATR REPORT (31-Dec-2026, V16530): GAP STATUS (OPEN / CLOSED) and GAP REMARKS typed on the Masters page mdm-big-size-atr.

One row per variant article in V2RETAIL.PULSE.MDM_BIG_SIZE_ATR (only articles somebody typed on); every save is also kept in MDM_BIG_SIZE_ATR_LOG.
The gaps themselves come live from the view V_MST_MDM_BIG_SIZE_ATR. Front end: static/assets/pulse-bigsizeatr.js.
Who may save: anyone who can open the master (same check as /masters/{code}/rows). Writes run as PULSE_SVC_ROLE, which holds INSERT / UPDATE on
the table and INSERT on the history only. Every save is audited (bigsize.atr)."""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from .masters import _master

router = APIRouter(prefix="/api/v1/big-size-atr")
VIEW = require("masters.view")
CODE = "mdm-big-size-atr"
SRC = "V2RETAIL.PULSE.V_MST_MDM_BIG_SIZE_ATR"
TABLE, LOG = "V2RETAIL.PULSE.MDM_BIG_SIZE_ATR", "V2RETAIL.PULSE.MDM_BIG_SIZE_ATR_LOG"
NOW_IST = "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz"
KEY_RE = re.compile(r"[0-9]{1,40}")
MAX_LEN = 500


class AtrIn(BaseModel):
    key: str = Field(min_length=1, max_length=40)
    status: Literal["OPEN", "CLOSED"]
    remarks: str = Field("", max_length=2000)


@router.put("")
def save(body: AtrIn, request: Request, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        _master(cur, CODE, ctx)              # 404 unless the caller can open the report
    key = body.key.strip()
    if not KEY_RE.fullmatch(key):
        raise HTTPException(422, "Unknown article.")
    remarks = " ".join(body.remarks.split())[:MAX_LEN]   # one line, trimmed
    name = (ctx.display_name or "")[:120]
    try:
        old = gateway._execute(f"select GAP_STATUS, GAP_REMARKS from {SRC} where VARIANT_ARTICLE = %(k)s", {"k": key}, 1, "bigsize-atr")[0]
    except Exception:  # noqa: BLE001
        raise HTTPException(502, "Could not read the article. Try again.")
    if not old:
        raise HTTPException(404, "This article is not in the gap list.")
    o = {k.lower(): v for k, v in old[0].items()}
    binds = {"k": key, "s": body.status, "r": remarks or None, "e": (ctx.emp_code or "")[:20], "n": name}
    try:
        gateway._execute(
            f"merge into {TABLE} t using (select %(k)s as K, %(s)s as S, %(r)s as R, %(e)s as E, %(n)s as N) s on t.VARIANT_ARTICLE = s.K"
            f" when matched then update set GAP_STATUS = s.S, GAP_REMARKS = s.R, UPDATED_BY = s.E, UPDATED_BY_NAME = s.N, UPDATED_AT = {NOW_IST}"
            f" when not matched then insert (VARIANT_ARTICLE, GAP_STATUS, GAP_REMARKS, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" values (s.K, s.S, s.R, s.E, s.N, {NOW_IST})", binds, 1, "bigsize-atr")
        gateway._execute(
            f"insert into {LOG} (VARIANT_ARTICLE, OLD_STATUS, NEW_STATUS, OLD_REMARKS, NEW_REMARKS, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" select %(k)s, %(os)s, %(s)s, %(o)s, %(r)s, %(e)s, %(n)s, {NOW_IST}",
            {**binds, "os": o["gap_status"], "o": o["gap_remarks"]}, 1, "bigsize-atr")
    except Exception as e:  # noqa: BLE001
        audit.action_now(ctx, "bigsize.atr", "master", CODE, {"key": key, "error": str(e)[:300]}, outcome="failed", req=request)
        raise HTTPException(502, "Could not save. Try again.")
    with db.tx() as cur:   # new cache key for the ATR report and its 1_LINER, so a reload shows the save
        cur.execute("update mst.master set updated_at = now() where code = 'mdm-big-size-atr'")
        cur.execute("update bi.dataset set updated_at = now() where code = 'mdm_big_size_atr'")
    audit.action_now(ctx, "bigsize.atr", "master", CODE, {"key": key, "status": body.status, "len": len(remarks)}, req=request)
    return {"ok": True, "key": key, "status": body.status, "remarks": remarks, "by": name}
