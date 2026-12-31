"""KIDS VAR ATR REPORT (31-Dec-2026, V16530): STATUS (OPEN / CLOSED) and REMARKS typed on the Masters page mdm-kids-var-atr.

One row per variant article in V2RETAIL.PULSE.MDM_KIDS_VAR_GAP_ATR (filled daily by task T_MDM_KIDS_VAR_GAP); every save is also kept in
MDM_KIDS_VAR_GAP_ATR_LOG. A gap with STATUS CLOSED leaves KIDS VAR GAP REPORT. Front end: static/assets/pulse-kidsatr.js.
Who may save: anyone who can open the master (same check as /masters/{code}/rows). Writes run as PULSE_SVC_ROLE, which holds UPDATE on the
list and INSERT on the history only. Every save is audited (kids.atr)."""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from .masters import _master

router = APIRouter(prefix="/api/v1/kids-var-atr")
VIEW = require("masters.view")
CODE = "mdm-kids-var-atr"
TABLE, LOG = "V2RETAIL.PULSE.MDM_KIDS_VAR_GAP_ATR", "V2RETAIL.PULSE.MDM_KIDS_VAR_GAP_ATR_LOG"
NOW_IST = "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz"
KEY_RE = re.compile(r"^[0-9]{1,40}$")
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
    if not KEY_RE.match(key):
        raise HTTPException(422, "Unknown article.")
    remarks = " ".join(body.remarks.split())[:MAX_LEN]   # one line, trimmed
    name = (ctx.display_name or "")[:120]
    try:
        old = gateway._execute(f"select SYS_STATUS, SYS_REASON, USER_STATUS, USER_REMARKS from {TABLE} where VARIANT_ARTICLE = %(k)s", {"k": key}, 1, "kids-atr")[0]
    except Exception:  # noqa: BLE001
        raise HTTPException(502, "Could not read the article. Try again.")
    if not old:
        raise HTTPException(404, "This article is not in the gap list.")
    o = {k.lower(): v for k, v in old[0].items()}
    if o["sys_status"] == "CLOSED" and body.status == "OPEN" and o["user_status"] != "CLOSED":
        raise HTTPException(409, "The size is already corrected in SAP: this gap cannot be opened again.")
    binds = {"k": key, "s": body.status, "r": remarks or None, "e": (ctx.emp_code or "")[:20], "n": name}
    try:
        gateway._execute(f"update {TABLE} set USER_STATUS = %(s)s, USER_REMARKS = %(r)s, UPDATED_BY = %(e)s, UPDATED_BY_NAME = %(n)s,"
                         f" UPDATED_AT = {NOW_IST} where VARIANT_ARTICLE = %(k)s", binds, 1, "kids-atr")
        gateway._execute(f"insert into {LOG} (VARIANT_ARTICLE, OLD_STATUS, NEW_STATUS, OLD_REMARKS, NEW_REMARKS, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
                         f" select %(k)s, %(os)s, %(s)s, %(o)s, %(r)s, %(e)s, %(n)s, {NOW_IST}",
                         {**binds, "os": o["user_status"] or "OPEN", "o": o["user_remarks"]}, 1, "kids-atr")
    except Exception as e:  # noqa: BLE001
        audit.action_now(ctx, "kids.atr", "master", CODE, {"key": key, "error": str(e)[:300]}, outcome="failed", req=request)
        raise HTTPException(502, "Could not save. Try again.")
    with db.tx() as cur:   # new cache key for the ATR and the gap report, so a reload shows the save
        cur.execute("update mst.master set updated_at = now() where code in ('mdm-kids-var-atr', 'mdm-kids-var-gap')")
        cur.execute("update bi.dataset set updated_at = now() where code in ('mdm_kids_var_atr', 'mdm_kids_var_gap')")   # and their 1_LINERs
    audit.action_now(ctx, "kids.atr", "master", CODE, {"key": key, "status": body.status, "len": len(remarks)}, req=request)
    status = "CLOSED" if body.status == "CLOSED" or o["sys_status"] == "CLOSED" else "OPEN"
    return {"ok": True, "key": key, "status": status, "remarks": remarks or o["sys_reason"] or "", "by": name}
