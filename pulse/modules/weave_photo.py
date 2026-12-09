"""WEAVE WISE REPORT photos and their approvals (08-Dec-2026 piyush). Page: pulse/mis_ui/pages/pd-weave-wise.js.

Photos: uploaded in Article Creation per WEAVE01-MVGR2-MAJ CAT folder; the app keeps one row per photo in its Supabase table
public.weave_wise_image (folder_name, r2_key, file_name, uploaded_by, created_at) and the file in Cloudflare R2 under
weave-wise-mc/<MAJ CAT>/<FOLDER NAME>/..., public at settings().ac_weave_photo_base. Read live here through the Supabase REST
API with PULSE_AC_SUPABASE_KEY (env.bat; RLS keeps the table closed to the public key), kept 30 seconds, so a new upload shows
on the next page refresh. No key = no photos, no error.
08-Dec-2026: read from the public read-only feed settings().ac_weave_photo_feed (Article Creation Edge Function
weave-wise-images, {"photos": [...]} with the same fields, no key) when it is set; the key route stays as the fallback.

Approvals: given on the report, stored in Pulse Postgres (migration 0034): ops.weave_photo_approval = the ticks now (one row per
photo and level), ops.weave_photo_approval_log = every tick / untick. Levels in order L1 (APP 1ST LEVEL), L2 (APP 2ND LEVEL),
FINAL (APP FINAL CAT HEAD LEVEL); REJECT at any time. A level can be ticked only when the one before it is ticked, and unticked
only when the one after it is not. Status: REJECT if rejected, else the highest level ticked, else PENDING.
Who may see and tick: whoever can open the report's master (pd-weave-wise). Every change is audited (pd.weave_photo.*).
"""
import json
import pathlib
import threading
import time
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..config import settings
from ..iam.context import Ctx
from ..web import require
from .masters import _master

router = APIRouter(prefix="/api/v1/weave-photos", tags=["bm"])
VIEW = require("masters.view")
MASTER = "pd-weave-wise"
LEVELS = ("L1", "L2", "FINAL")
ALL_LEVELS = LEVELS + ("REJECT",)
CACHE_S = 30
# 09-Dec-2026 (user): approvals are read-only in V2Pulse. They will be given in the source app and fetched here; until then
# the ticks already saved (ops.weave_photo_approval) are shown as they are and POST /{id}/approval is refused.
LOCKED = True
LOCKED_MSG = "WEAVE WISE approvals are read-only in V2Pulse: they are given in the source app."
_cache = {"at": 0.0, "rows": None}
_lock = threading.Lock()


class TickIn(BaseModel):
    level: str = Field(pattern="^(L1|L2|FINAL|REJECT)$")
    checked: bool
    remark: str = Field("", max_length=500)


_OPT_FILE = pathlib.Path(__file__).with_name("pd_weave_opt.json")


def _options() -> dict:
    """09-Dec-2026: TOT. OP of the report's stats table = options per DIV, summed from pd_weave_opt.json (sheet NAT, column
    FINAL, of Deepak's OPT WORKING - PD workbook). Read on every call (small file), so a replaced file shows without a restart."""
    try:
        doc = json.loads(_OPT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"period": None, "by_div": {}}
    by = {}
    for m in doc.get("majcats") or []:
        d = str(m.get("div") or "").strip().upper()
        if d:
            by[d] = by.get(d, 0) + int(m.get("opt") or 0)
    return {"period": doc.get("period"), "by_div": by}


def _check(ctx: Ctx):
    with db.tx() as cur:
        _master(cur, MASTER, ctx)          # 404 unless the caller can open the WEAVE WISE REPORT master


def _uploads(fresh: bool = False) -> list[dict] | None:
    """Rows of Article Creation public.weave_wise_image, newest first (None = neither the feed nor a key configured)."""
    s = settings()
    if not s.ac_weave_photo_feed and not s.ac_supabase_key:
        return None
    with _lock:
        if not fresh and _cache["rows"] is not None and time.time() - _cache["at"] < CACHE_S:
            return _cache["rows"]
    url = s.ac_supabase_url.rstrip("/") + "/rest/v1/weave_wise_image"
    params = {"select": "id,major_category,weave,mvgr,folder_name,r2_key,file_name,mime_type,size_bytes,uploaded_by,created_at",
              "order": "created_at.desc", "limit": "20000"}
    try:
        if s.ac_weave_photo_feed:
            r = httpx.get(s.ac_weave_photo_feed, timeout=15.0)
            r.raise_for_status()
            rows = (r.json() or {}).get("photos") or []
        else:
            r = httpx.get(url, params=params, timeout=15.0,
                          headers={"apikey": s.ac_supabase_key, "Authorization": "Bearer " + s.ac_supabase_key})
            r.raise_for_status()
            rows = r.json()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, "Could not read the photos from Article Creation (%s)." % type(e).__name__)
    with _lock:
        _cache.update(at=time.time(), rows=rows)
    return rows


def _ticks(ids: list[int]) -> dict:
    out = {}
    if not ids:
        return out
    with db.tx() as cur:
        cur.execute("select image_id, level, checked_by_name, checked_at, remark from ops.weave_photo_approval"
                    " where image_id = any(%s)", (ids,))
        for r in cur.fetchall():
            out.setdefault(r["image_id"], {})[r["level"]] = {
                "by": r["checked_by_name"], "at": r["checked_at"].isoformat() if r["checked_at"] else None, "remark": r["remark"]}
    return out


def _status(t: dict) -> str:
    if "REJECT" in t:
        return "REJECT"
    for lv in reversed(LEVELS):
        if lv in t:
            return lv
    return "PENDING"


def _divisions() -> dict:
    """MAJ CAT -> {division, sub_division} from the SRM masters (08-Dec-2026: DIV / SUB DIV of the report); {} if SRM is down."""
    from .ppt_cost import _srm, majcats
    out = {}
    try:
        out = {str(m.get("major_category") or "").upper(): m for m in (_srm({"action": "masters"}, 600).get("major_categories") or [])}
    except Exception:  # noqa: BLE001
        pass
    out.update({str(m.get("major_category") or "").upper(): m for m in majcats() if m.get("division")})   # B&M master first
    return out


def _shape(u: dict, t: dict, div: dict | None = None) -> dict:
    base = settings().ac_weave_photo_base.rstrip("/")
    d = (div or {}).get(str(u.get("major_category") or "").upper()) or {}
    return {"id": u["id"], "folder": u.get("folder_name"), "weave": u.get("weave"), "mvgr": u.get("mvgr"),
            "maj_cat": u.get("major_category"), "url": base + "/" + quote(u.get("r2_key") or "", safe="/"),
            "file": u.get("file_name"), "uploaded_by": u.get("uploaded_by"), "uploaded_at": u.get("created_at"),
            "division": d.get("division"), "sub_division": d.get("sub_division"), "approvals": t, "status": _status(t)}


@router.get("")
def photos(ctx: Ctx = Depends(VIEW)):
    _check(ctx)
    rows = _uploads()
    if rows is None:
        return {"data": {"configured": False, "photos": [], "options": _options(), "locked": LOCKED}}
    ticks, div = _ticks([int(u["id"]) for u in rows]), _divisions()
    return {"data": {"configured": True, "photos": [_shape(u, ticks.get(int(u["id"]), {}), div) for u in rows], "options": _options(),
                     "locked": LOCKED}}


@router.post("/{image_id}/approval")
def tick(image_id: int, body: TickIn, request: Request, ctx: Ctx = Depends(VIEW)):
    if LOCKED:
        raise HTTPException(403, LOCKED_MSG)
    _check(ctx)
    rows = _uploads(fresh=True)
    if rows is None:
        raise HTTPException(503, "Photos are not connected yet (PULSE_AC_SUPABASE_KEY).")
    up = next((u for u in rows if int(u["id"]) == image_id), None)
    if not up:
        raise HTTPException(404, "This photo is no longer in Article Creation. Reload the page.")
    emp, name = (ctx.emp_code or "")[:20], (ctx.display_name or "")[:120]
    remark = " ".join((body.remark or "").split())[:500]
    with db.tx() as cur:
        cur.execute("select level from ops.weave_photo_approval where image_id = %s for update", (image_id,))
        have = {r["level"] for r in cur.fetchall()}
        if body.level in LEVELS:
            i = LEVELS.index(body.level)
            if body.checked and i > 0 and LEVELS[i - 1] not in have:
                raise HTTPException(422, "Tick %s first." % {"L1": "APP 1ST LEVEL", "L2": "APP 2ND LEVEL"}[LEVELS[i - 1]])
            if not body.checked and i < len(LEVELS) - 1 and LEVELS[i + 1] in have:
                raise HTTPException(422, "Untick the next level first.")
        if body.checked:
            cur.execute("insert into ops.weave_photo_approval (image_id, folder_name, level, checked_by, checked_by_name, remark)"
                        " values (%s, %s, %s, %s, %s, %s) on conflict (image_id, level) do update set checked_by = excluded.checked_by,"
                        " checked_by_name = excluded.checked_by_name, checked_at = now(), remark = excluded.remark",
                        (image_id, up.get("folder_name"), body.level, emp, name, remark or None))
        else:
            cur.execute("delete from ops.weave_photo_approval where image_id = %s and level = %s", (image_id, body.level))
        cur.execute("insert into ops.weave_photo_approval_log (image_id, folder_name, level, checked, by_emp, by_name, remark)"
                    " values (%s, %s, %s, %s, %s, %s, %s)", (image_id, up.get("folder_name"), body.level, body.checked, emp, name,
                                                         remark or None))
    audit.action_now(ctx, "pd.weave_photo." + ("tick" if body.checked else "untick"), "weave_photo", str(image_id),
                     {"level": body.level, "folder": up.get("folder_name")}, req=request)
    t = _ticks([image_id]).get(image_id, {})
    return {"data": _shape(up, t)}
