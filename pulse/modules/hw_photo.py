"""HO WAREHOUSE photos (18-Dec-2026, Udit Malik): the PHOTO column of B&M > HO WAREHOUSE reports (dataset
bm_ho_wh_inventory, view PULSE.V_HO_WH_INVENTORY) shows the article's swatch / body photo.

21-Dec-2026 (user): the photos come from https://articlecreated.v2retail.net/<folder>/<article>.jpg, the folder by
ARTICLE SERIES: V2-PULSE-FABRIC_ARTICLE / V2-PULSE-ACCESSORIES_ARTICLE / V2-PULSE-BODY_ARTICLE. The server downloads
the photo (kept REMOTE_HOURS in THUMB_DIR) and sends it, so the page keeps its 96 px previews and its image policy
(web.py, img-src) needs no new site. When the article is not there, the HO sampling share below is tried as before.

The browser cannot open \\\\file\\... from a web page, so the server reads the file and sends it:
    GET /api/v1/ho-warehouse/photo/{kind}/{article}    kind = fab | acc | body, article = digits only
It tries <article>.jpg / .jpeg / .png, then the same for the generic article (first 10 digits) - the shares hold both
(FABRIC SWATCH WITH PHOTO: 2111062540001.jpg and 2111002579.jpg). 404 when none is there.
?w=96 sends a small JPEG preview instead (made once with Pillow, kept in PULSE_HO_WH_THUMB_DIR or the temp folder).
Front end: static/assets/pulse-hwphoto.js. The folders can be moved with PULSE_HO_WH_PHOTO_FAB / _ACC / _BODY.
The account the V2Pulse service runs as needs read access to the shares.
"""
import hashlib
import os
import re
import tempfile
import time

import httpx

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from PIL import Image, ImageOps

from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/ho-warehouse")
VIEW = require("reports.view")

ROOTS = {
    "fab": os.environ.get("PULSE_HO_WH_PHOTO_FAB")
    or r"\\file\0-V2\04-DEPARTMENT\19-PRODUCTION\11-MY-FOLDER\11-ARUN\HO SAMPLING\FABRIC SWATCH WITH PHOTO",
    "acc": os.environ.get("PULSE_HO_WH_PHOTO_ACC")
    or r"\\file\0-V2\04-DEPARTMENT\19-PRODUCTION\11-MY-FOLDER\11-ARUN\HO SAMPLING\ACC SWATCHES WITH PHOTO",
    "body": os.environ.get("PULSE_HO_WH_PHOTO_BODY")
    or r"\\file\0-V2\04-DEPARTMENT\29 -PRODUCT DEVELOPMENT\13-PROJECT-TRACKER\06- BODY CREATION\BODY MASTER PICS",
}
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
ART_RE = re.compile(r"^\d{10,18}$")   # digits only: nothing else ever reaches the path
PREVIEW_SIZES = {96, 480}             # ?w= values allowed (pulse-hwphoto.js: 96 = thumbnail, 480 = hover preview)
THUMB_DIR = os.environ.get("PULSE_HO_WH_THUMB_DIR") or os.path.join(tempfile.gettempdir(), "pulse-hwphoto")
REMOTE_BASE = (os.environ.get("PULSE_HO_WH_PHOTO_URL") or "https://articlecreated.v2retail.net").rstrip("/")
REMOTE_DIRS = {"fab": "V2-PULSE-FABRIC_ARTICLE", "acc": "V2-PULSE-ACCESSORIES_ARTICLE", "body": "V2-PULSE-BODY_ARTICLE"}
REMOTE_HOURS = 6          # a downloaded photo is used this long before it is fetched again
MISS_SECONDS = 600        # an article not on the site is not asked for again this long (32 rows have none)
_miss: dict[str, float] = {}
# one client for all lookups: the connection to the site is kept open, so a page of rows costs ~0.1 s a photo, not a
# new TLS handshake (~1 s) each
_client = httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent": "v2pulse-hwphoto"},
                       limits=httpx.Limits(max_connections=8, max_keepalive_connections=8))


def fetch_remote(kind: str, article: str):
    """The photo from articlecreated.v2retail.net as a local file (downloaded once per REMOTE_HOURS), or None."""
    folder = REMOTE_DIRS.get(kind)
    if not folder or not ART_RE.match(article):
        return None
    for name in dict.fromkeys([article, article[:10]]):
        url = "%s/%s/%s.jpg" % (REMOTE_BASE, folder, name)
        out = os.path.join(THUMB_DIR, "remote", hashlib.sha1(url.encode()).hexdigest() + ".jpg")
        if os.path.isfile(out) and os.path.getmtime(out) > time.time() - REMOTE_HOURS * 3600:
            return out
        if _miss.get(url, 0) > time.time():
            continue
        try:
            r = _client.get(url)
        except httpx.HTTPError:
            r = None
        if r is not None and r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
            os.makedirs(os.path.dirname(out), exist_ok=True)
            tmp = out + ".%d.tmp" % os.getpid()
            with open(tmp, "wb") as f:
                f.write(r.content)
            os.replace(tmp, out)
            return out
        if os.path.isfile(out):              # site down or photo gone: the last copy is better than nothing
            return out
        _miss[url] = time.time() + MISS_SECONDS
    return None


def find_photo(kind: str, article: str):
    """The photo file of an article in its share, or None."""
    root = ROOTS.get(kind)
    if not root or not ART_RE.match(article):
        return None
    for name in dict.fromkeys([article, article[:10]]):
        for ext in TYPES:
            p = os.path.join(root, name + ext)
            if os.path.isfile(p):
                return p
    return None


def preview(src: str, w: int) -> str:
    """A small JPEG of the photo (longest side w px), made once and kept in THUMB_DIR until the photo changes.
    18-Dec-2026: some swatch photos are 5 MB; a page of 44 px thumbnails over VPN must not download them whole."""
    st = os.stat(src)
    key = hashlib.sha1(("%s|%s|%s|%d" % (src, st.st_mtime_ns, st.st_size, w)).encode()).hexdigest()
    out = os.path.join(THUMB_DIR, key + ".jpg")
    if not os.path.isfile(out):
        os.makedirs(THUMB_DIR, exist_ok=True)
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((w, w))
            tmp = out + ".%d.tmp" % os.getpid()
            im.convert("RGB").save(tmp, "JPEG", quality=80, optimize=True)
        os.replace(tmp, out)
    return out


@router.get("/photo/{kind}/{article}")
def photo(kind: str, article: str, w: int | None = Query(None), ctx: Ctx = Depends(VIEW)):
    """The photo; with ?w= (one of PREVIEW_SIZES) a small JPEG preview of it instead."""
    if kind not in ROOTS or not ART_RE.match(article):
        raise HTTPException(404, "No such photo.")
    p = fetch_remote(kind, article) or find_photo(kind, article)
    if not p:
        raise HTTPException(404, "No photo for this article.")
    headers = {"Cache-Control": "private, max-age=3600"}
    if w is not None:
        if w not in PREVIEW_SIZES:
            raise HTTPException(422, "Preview size must be one of %s." % sorted(PREVIEW_SIZES))
        try:
            return FileResponse(preview(p, w), media_type="image/jpeg", headers=headers)
        except (OSError, Image.DecompressionBombError):   # unreadable image: send it as it is
            pass
    return FileResponse(p, media_type=TYPES.get(os.path.splitext(p)[1].lower(), "image/jpeg"), headers=headers)
