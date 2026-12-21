"""HO WAREHOUSE photos (18-Dec-2026, Udit Malik): the PHOTO column of B&M > HO WAREHOUSE reports (dataset
bm_ho_wh_inventory, view PULSE.V_HO_WH_INVENTORY) shows the article's swatch / body photo from the HO sampling shares.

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
    p = find_photo(kind, article)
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
    return FileResponse(p, media_type=TYPES[os.path.splitext(p)[1].lower()], headers=headers)
