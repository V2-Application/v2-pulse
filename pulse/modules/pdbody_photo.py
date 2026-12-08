"""PD body photo upload (07-12-2026, V64150): BODY FABRIC CONSUMPTION - PD (dynamic report 40330b25, dataset pd_body_fab_cons).

User: "only image upload option for pic column, nothing else; the uploaded images open in MAJ_CAT".
An editor (pdbody_edit.can_edit = V2S192 + V2Pulse admins) uploads a picture for a body from the PIC column.
It is stored in PULSE.PD_BODY_PHOTO_UPLOAD and the view PULSE.V_PD_BODY_FAB_CONS_SRC shows it instead of the loaded
photo (PULSE.PD_BODY_PHOTO, not changed); SQL: Desktop\\REPORTS\\reports\\pd_body_full\\01_pd_body_photo_upload.sql.
After a save the body is re-stored at once (existing PULSE.SP_PD_BODY_FAB_CONS_ONE) and the dataset's cache key moves,
so the PIC column and the MAJ_CAT photo grid (pulse-pdmajpics.js) show the new photo. Logged in PD_BODY_EDIT_LOG
(FIELD = 'PHOTO') and audited (pd.body.photo). pdbody_edit.py (V65022) is not changed.
Front end: static/assets/pulse-pdpicup.js.
"""
import base64
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import pdbody_edit as pe

router = APIRouter(prefix="/api/v1/pd-body-photo")
VIEW = require("reports.view")
DATASET = pe.DATASET
UPLOAD = "V2RETAIL.PULSE.PD_BODY_PHOTO_UPLOAD"
TAG = "pd-body-photo"
IMG_RE = re.compile(r"^data:image/jpeg;base64,([A-Za-z0-9+/=]+)$")
THUMB_MAX = 80_000      # chars of data: URI (loaded thumbs ~2 KB)
BIG_MAX = 900_000       # loaded big photos ~80 KB avg, max ~260 KB
_ready = {"at": 0.0, "ok": False}


def _rows(sql, binds, n=1):
    return gateway._execute(sql, binds, n, TAG)[0]


def _ready_now() -> bool:
    """True once the SQL has been run (upload table exists). Re-checked every 5 min."""
    if time.time() - _ready["at"] < 300:
        return _ready["ok"]
    try:
        _rows(f"select 1 from {UPLOAD} limit 0", {})
        ok = True
    except Exception:  # noqa: BLE001
        ok = False
    _ready.update(at=time.time(), ok=ok)
    return ok


def _img(uri, limit, label):
    m = IMG_RE.match(uri or "")
    if not m or len(uri) > limit:
        raise HTTPException(422, f"{label}: send a JPEG picture (it is resized in the browser).")
    try:
        base64.b64decode(m.group(1), validate=True)
    except Exception:  # noqa: BLE001
        raise HTTPException(422, f"{label}: the picture could not be read.")
    return uri


@router.get("/meta")
def meta(ctx: Ctx = Depends(VIEW)):
    pe._visible(ctx)
    return {"can_upload": pe.can_edit(ctx), "ready": _ready_now()}


class PhotoIn(BaseModel):
    thumb: str = Field(max_length=THUMB_MAX)
    big: str = Field(max_length=BIG_MAX)


@router.put("/{body}")
def upload(body: str, inp: PhotoIn, request: Request, ctx: Ctx = Depends(VIEW)):
    if not pe.can_edit(ctx):
        audit.action_now(ctx, "pd.body.photo", "dataset", DATASET, {"body": body}, outcome="denied", req=request)
        raise HTTPException(403, "Only the PD team can upload photos. Ask your V2Pulse administrator.")
    pe._visible(ctx)
    if not _ready_now():
        raise HTTPException(503, "Photo upload is being set up. Try again later.")
    if not pe.BODY_RE.match(body):
        raise HTTPException(422, "Unknown body article.")
    b = {"b": body, "t": _img(inp.thumb, THUMB_MAX, "Small photo"), "g": _img(inp.big, BIG_MAX, "Photo"),
         "e": (ctx.emp_code or "")[:20], "n": (ctx.display_name or "")[:120]}
    try:
        found = _rows(f"select MAJOR_CATEGORY AS MC, HAS_PHOTO AS HP from {pe.TABLE} where BODY_ARTICLE = %(b)s", b)
        if not found:
            raise HTTPException(404, "This body is not in the report.")
        gateway._execute(
            f"merge into {UPLOAD} t using (select %(b)s as B) s on t.BODY_ARTICLE = s.B"
            f" when matched then update set THUMB_URI = %(t)s, BIG_URI = %(g)s, UPDATED_BY = %(e)s, UPDATED_BY_NAME = %(n)s, UPDATED_AT = {pe.NOW_IST}"
            f" when not matched then insert (BODY_ARTICLE, THUMB_URI, BIG_URI, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" values (s.B, %(t)s, %(g)s, %(e)s, %(n)s, {pe.NOW_IST})", b, 1, TAG)
        gateway._execute(
            f"insert into {pe.ELOG} (BODY_ARTICLE, FIELD, OLD_VALUE, NEW_VALUE, ACTION, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" select %(b)s, 'PHOTO', %(o)s, 'UPLOAD', 'PHOTO', %(e)s, %(n)s, {pe.NOW_IST}",
            {**b, "o": "HAD PHOTO" if found[0].get("hp") == "Y" else "NO PHOTO"}, 1, TAG)
        gateway._execute(f"call {pe.SP}(%(b)s)", b, 1, TAG)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        audit.action_now(ctx, "pd.body.photo", "dataset", DATASET, {"body": body, "error": str(e)[:300]}, outcome="failed", req=request)
        raise HTTPException(502, "Could not save the photo. Try again.")
    with db.tx() as cur:   # new cache key -> the report and the MAJ_CAT photo grid read the new photo
        cur.execute("update bi.dataset set updated_at = now() where code = %s", (DATASET,))
    try:
        with db.tx() as cur:
            cur.execute("update mart.dataset set checked_at = null where code = %s", (DATASET,))
    except Exception:  # noqa: BLE001
        pass
    mc = found[0].get("mc")
    audit.action_now(ctx, "pd.body.photo", "dataset", DATASET, {"body": body, "mc": mc}, req=request)
    return {"ok": True, "body": body, "mc": mc}
