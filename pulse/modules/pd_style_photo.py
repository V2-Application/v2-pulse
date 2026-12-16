"""PRODUCTION STYLES - APPROVED photos (15-Dec-2026 piyush). Page: pulse/mis_ui/pages/pd-prod-styles.js (B&M > PRODUCT DEVELOPMENT >
DETAILED, master pd-prod-styles).

The style photos come from the PO COMMITEE share (\\\\File\\0-v2\\04-DEPARTMENT\\02-PO COMMITEE\\13-PRESENTATION\\02-P-PHOTOS, file
name = style no). The server cannot reach that share, so snowflake/pd-prod-styles/load_prod_styles.py resizes them and stores them in
V2RETAIL.PULSE.PD_PROD_STYLE_PHOTO (THUMB_URI max 220 px, BIG_URI max 1100 px, data: URIs). This serves them as JPEG files:
  GET /api/v1/pd-style-photo/{style}/{seq}?s=t   thumb  (all thumbs are read in one query and kept 6 hours, ~20 MB)
  GET /api/v1/pd-style-photo/{style}/{seq}?s=b   big    (one query per photo, the last 120 kept)
Who may see them: whoever can open the master pd-prod-styles (checked once per user every 5 minutes).
"""
import base64
import collections
import re
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from .masters import _master

router = APIRouter(prefix="/api/v1/pd-style-photo", tags=["bm"])
VIEW = require("masters.view")
MASTER = "pd-prod-styles"
TABLE = "V2RETAIL.PULSE.PD_PROD_STYLE_PHOTO"
TAG = "pd-style-photo"
STYLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/-]{0,59}$")
URI_RE = re.compile(r"^data:image/jpeg;base64,([A-Za-z0-9+/=]+)$")
THUMB_TTL = 6 * 3600
OK_TTL = 300
BIG_KEEP = 120
CACHE_HDR = {"Cache-Control": "private, max-age=86400"}

_lock = threading.Lock()
_thumbs = {"at": 0.0, "by": None}            # (STYLE upper, seq) -> jpeg bytes
_big: "collections.OrderedDict[tuple, bytes]" = collections.OrderedDict()
_ok: dict[str, float] = {}                   # user id -> allowed until


def _check(ctx: Ctx):
    now = time.time()
    if _ok.get(ctx.user_id, 0) > now:
        return
    with db.tx() as cur:
        _master(cur, MASTER, ctx)            # 404 unless the caller can open the master
    _ok[ctx.user_id] = now + OK_TTL


def _jpeg(uri) -> bytes | None:
    m = URI_RE.match(uri or "")
    return base64.b64decode(m.group(1)) if m else None


def _rows(sql, binds, n):
    return gateway._execute(sql, binds, n, TAG)[0]


def _thumb_map() -> dict:
    with _lock:
        if _thumbs["by"] is not None and time.time() - _thumbs["at"] < THUMB_TTL:
            return _thumbs["by"]
        by = {}
        for r in _rows(f"select STYLE_NO, SEQ, THUMB_URI from {TABLE}", {}, 20000):
            b = _jpeg(r.get("thumb_uri"))
            if b:
                by[(str(r.get("style_no")).upper(), int(r.get("seq") or 1))] = b
        _thumbs.update(at=time.time(), by=by)
        return by


def _big_one(style: str, seq: int) -> bytes | None:
    key = (style.upper(), seq)
    with _lock:
        if key in _big:
            _big.move_to_end(key)
            return _big[key]
    rows = _rows(f"select BIG_URI from {TABLE} where upper(STYLE_NO) = %(s)s and SEQ = %(n)s", {"s": key[0], "n": seq}, 1)
    b = _jpeg(rows[0].get("big_uri")) if rows else None
    if b:
        with _lock:
            _big[key] = b
            while len(_big) > BIG_KEEP:
                _big.popitem(last=False)
    return b


@router.get("/{style}/{seq}")
def photo(style: str, seq: int, s: str = "t", ctx: Ctx = Depends(VIEW)):
    _check(ctx)
    if not STYLE_RE.match(style) or not 1 <= seq <= 9 or s not in ("t", "b"):
        raise HTTPException(404, "No photo.")
    try:
        b = _thumb_map().get((style.upper(), seq)) if s == "t" else _big_one(style, seq)
    except Exception:  # noqa: BLE001
        raise HTTPException(502, "Could not read the photo. Try again.")
    if not b:
        raise HTTPException(404, "No photo.")
    return Response(content=b, media_type="image/jpeg", headers=CACHE_HDR)


# ---------------------------------------------------------------- start-up seed (no console script; hero_catalog.seed)
# The master the page reads (V_MST_PD_PROD_STYLES, snowflake/pd-prod-styles/) and the link in B&M > PRODUCT DEVELOPMENT, where the
# folder page files it under Report > Detailed by its name. Idempotent: the master is upserted, the link added once (a link that is
# already there, moved or renamed by an admin, is left alone). Audience = the WEAVE WISE REPORT master's.
SOURCE = "V2RETAIL.PULSE.V_MST_PD_PROD_STYLES"
PAGE_URL = "https://v2pulse.v2retail.com/mis/pd-prod-styles"
LINK_TITLE = "PRODUCTION STYLES - APPROVED"
PD_FOLDER = "b8cc0b1a-f789-466d-9121-75b8d0ba3565"   # B&M > PRODUCT DEVELOPMENT
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "MERCH", "SOURCING", "FINANCE"]
COLS = [("ROW_NO", "number", False), ("SHEET", "text", True), ("RECD_DT", "date", False), ("APP_DT", "date", False),
        ("STYLE_NO", "text", True), ("DIV", "text", True), ("SUB_DIV", "text", True), ("MAJ_CAT", "text", True),
        ("FG_ARTICLE", "text", True), ("FG_DESCRIPTION", "text", False), ("STATUS", "text", True), ("PHOTOS", "number", False),
        ("PHOTO_PATH", "text", False), ("PHOTO_NOTE", "text", False), ("LAST_REFRESHED", "datetime", False)]


def seed(cur):
    import json
    cols = [{"name": c, "label": c, "type": t, "key": c == "ROW_NO", "searchable": t == "text" and c in ("STYLE_NO", "FG_ARTICLE", "MAJ_CAT", "FG_DESCRIPTION"),
             "filterable": f, "hidden": False} for c, t, f in COLS]
    cur.execute(
        "insert into mst.master (code, name, description, layer, owner_dept, source_object, columns, default_sort, sensitivity,"
        " refresh_note, status, audience_roles, tags, cache_seconds) values (%s,%s,%s,'department','SOURCING',%s,%s,'ROW_NO','internal',"
        "%s,'live',%s,%s,3600) on conflict (code) do update set name = excluded.name, description = excluded.description,"
        " source_object = excluded.source_object, columns = excluded.columns, refresh_note = excluded.refresh_note,"
        " updated_at = now() where mst.master.columns is distinct from excluded.columns or mst.master.source_object is distinct from"
        " excluded.source_object or mst.master.description is distinct from excluded.description",
        (MASTER, "PRODUCTION STYLES - APPROVED (data for MIS page)",
         "Rows of PRODUCTION STYLES- APPROVED.xlsx for the MIS page /mis/pd-prod-styles: Sheet2 (APPROVED: APP DT, style, DIV, SUB DIV,"
         " MAJ CAT, FG ARTICLE) and Sheet1 (RECEIVED: RECD DT ...), FG DESCRIPTION from SAP, number of photos on the PO COMMITEE share.",
         SOURCE, json.dumps(cols), "Loaded from the Excel and the photo share by snowflake/pd-prod-styles/load_prod_styles.py (run again"
         " when they change).", AUDIENCE, ["B&M", "PD", "PRODUCTION STYLES"]))
    cur.execute("select id from nav.folder where id = %s and not is_archived", (PD_FOLDER,))
    f = cur.fetchone()
    if not f:
        cur.execute("select id from nav.folder where tree = 'dept:SOURCING' and section = 'reports' and parent_id is null"
                    " and name = 'PRODUCT DEVELOPMENT' and not is_archived order by sort_order limit 1")
        f = cur.fetchone()
    if not f:
        return
    cur.execute("select 1 from nav.item where kind = 'link' and url like %s", ("%/mis/pd-prod-styles%",))
    if cur.fetchone():
        return
    cur.execute("select coalesce(max(sort_order), 0) + 10 as s from nav.item where folder_id = %s", (f["id"],))
    cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,%s)",
                (f["id"], PAGE_URL, LINK_TITLE, cur.fetchone()["s"]))
