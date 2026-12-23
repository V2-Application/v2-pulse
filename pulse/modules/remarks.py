"""Report remarks (21-Dec-2026): a Remarks panel on every report page (front end static/assets/pulse-remarks.js).

Any signed-in user can add a remark to the page they are on, optionally with one attachment. Everyone who can open the page
sees all its remarks with the author's name, employee code and time. Anyone who can open the page can mark a remark Done or
reopen it (who and when are kept and shown). The author, or a report manager, can delete a remark (soft delete; the Snowflake
copy keeps it with DELETED_AT set).

Storage: Postgres rpt.report_remark (migration 0044) so pages read remarks without waking a Snowflake warehouse; attachments
under settings().remark_dir. The worker job remarks_sync (every 5 min) copies new and changed rows to Snowflake
settings().remark_sf_table (DDL snowflake/report_remarks/report_remarks.sql) and does nothing when nothing changed.

A page is identified by its path (page_key), e.g. /reports/view/rxl-report. On /reports/view/<code> and /masters/view/<code>
the caller must be able to open that report or master; other pages only need a signed-in user.
"""
import os
import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .. import audit, db
from ..config import settings
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/remarks")
VIEW = require("home.view")   # every signed-in user (EMPLOYEE base permission)

MAX_BODY = 2000
MAX_FILE = 10 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".xlsx", ".xls", ".xlsb", ".csv", ".docx", ".doc",
               ".pptx", ".ppt", ".txt"}
KEY_RE = re.compile(r"^/[A-Za-z0-9/_.\-~%:]{1,299}$")
IST = timezone(timedelta(hours=5, minutes=30))
SYNC_BATCH = 200

try:   # multipart uploads need python-multipart (requirements.txt)
    import python_multipart  # noqa: F401
    _UPLOADS = True
except ImportError:
    _UPLOADS = False


def page_key(raw: str) -> str:
    """Normalise a page path: no query or fragment, no trailing slash, lower case."""
    p = (raw or "").split("?", 1)[0].split("#", 1)[0].strip()
    p = re.sub(r"/{2,}", "/", p).rstrip("/").lower() or "/"
    if not KEY_RE.match(p) or ".." in p:
        raise HTTPException(422, "Unknown page.")
    return p


def _report_code(key: str) -> tuple[str | None, str | None]:
    m = re.match(r"^/(reports|masters)/view/([^/]+)$", key)
    return (m.group(1), m.group(2)) if m else (None, None)


def _check_page(cur, key: str, ctx: Ctx) -> str | None:
    """404 unless the caller can open the page; returns the report / master code when the page has one."""
    kind, code = _report_code(key)
    if kind == "reports":
        from .reports import _report
        _report(cur, code, ctx)
    elif kind == "masters":
        from .masters import _master
        _master(cur, code, ctx)
    return code


def _shape(r: dict, ctx: Ctx) -> dict:
    own = r["emp_code"] == ctx.emp_code
    return {
        "id": str(r["id"]), "body": r["body"], "emp_code": r["emp_code"], "emp_name": r["emp_name"],
        "created_at": r["created_at"].isoformat(), "status": r["status"],
        "marked_by": r["marked_by"], "marked_by_name": r["marked_by_name"],
        "marked_at": r["marked_at"].isoformat() if r["marked_at"] else None,
        "file_name": r["file_name"], "file_size": r["file_size"],
        "can_delete": own or ctx.can("reports.manage"),
    }


def _load(cur, rid: str, ctx: Ctx) -> dict:
    try:
        uuid.UUID(rid)
    except ValueError:
        raise HTTPException(404, "Remark not found.")
    cur.execute("select * from rpt.report_remark where id = %s and deleted_at is null", (rid,))
    r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Remark not found.")
    _check_page(cur, r["page_key"], ctx)
    return r


@router.get("")
def list_remarks(page: str = Query(..., max_length=400), ctx: Ctx = Depends(VIEW)):
    key = page_key(page)
    with db.tx() as cur:
        _check_page(cur, key, ctx)
        cur.execute("select * from rpt.report_remark where page_key = %s and deleted_at is null"
                    " order by created_at desc limit 500", (key,))
        rows = cur.fetchall()
    return {"page": key, "open": sum(1 for r in rows if r["status"] == "OPEN"), "total": len(rows),
            "remarks": [_shape(r, ctx) for r in rows], "me": ctx.emp_code,
            "max_body": MAX_BODY, "max_file_mb": MAX_FILE // (1024 * 1024), "uploads": _UPLOADS,
            "file_types": sorted(ALLOWED_EXT)}


async def add_remark(request: Request, page: str = Form(..., max_length=400), body: str = Form(..., max_length=MAX_BODY * 2),
                     title: str = Form("", max_length=300), file: UploadFile | None = File(None),
                     ctx: Ctx = Depends(VIEW)):
    key = page_key(page)
    text = (body or "").replace("\r\n", "\n").strip()
    if not text:
        raise HTTPException(422, "Type a remark.")
    if len(text) > MAX_BODY:
        raise HTTPException(422, "A remark can be at most %d characters." % MAX_BODY)
    with db.tx() as cur:
        code = _check_page(cur, key, ctx)
    fmeta = None
    if file is not None and (file.filename or ""):
        fmeta = await _save_file(file)
    rid = uuid.uuid4()
    with db.tx() as cur:
        cur.execute(
            "insert into rpt.report_remark (id, page_key, page_title, report_code, body, emp_code, emp_name,"
            " file_name, file_path, file_size, file_type) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning *",
            (rid, key, " ".join((title or "").split())[:300], code, text, ctx.emp_code or "", (ctx.display_name or "")[:120],
             *(fmeta or (None, None, None, None))))
        r = cur.fetchone()
    audit.action_now(ctx, "remark.add", "page", key, {"id": str(rid), "len": len(text), "file": fmeta[0] if fmeta else None},
                     req=request)
    return {"ok": True, "remark": _shape(r, ctx)}


async def _save_file(file: UploadFile) -> tuple[str, str, int, str]:
    name = os.path.basename((file.filename or "").replace("\\", "/"))[:200] or "file"
    ext = os.path.splitext(name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, "This file type cannot be attached. Allowed: " + ", ".join(sorted(ALLOWED_EXT)))
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "The attachment is larger than %d MB." % (MAX_FILE // (1024 * 1024)))
    if not data:
        raise HTTPException(422, "The attachment is empty.")
    sub = datetime.now(IST).strftime("%Y%m")
    folder = os.path.join(settings().remark_dir, sub)
    os.makedirs(folder, exist_ok=True)
    rel = os.path.join(sub, uuid.uuid4().hex + ext)
    with open(os.path.join(settings().remark_dir, rel), "wb") as fh:
        fh.write(data)
    return name, rel, len(data), (file.content_type or "")[:100]


if _UPLOADS:
    router.post("")(add_remark)


class MarkIn(BaseModel):
    status: str = Field(pattern="^(OPEN|DONE)$")


@router.post("/{rid}/mark")
def mark(rid: str, body: MarkIn, request: Request, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        _load(cur, rid, ctx)
        # marked_* = who last changed the status (marked Done, or reopened)
        cur.execute("update rpt.report_remark set status = %s, marked_by = %s, marked_by_name = %s, marked_at = now(),"
                    " changed_at = now() where id = %s returning *",
                    (body.status, ctx.emp_code, (ctx.display_name or "")[:120], rid))
        r = cur.fetchone()
    audit.action_now(ctx, "remark.mark", "page", r["page_key"], {"id": rid, "status": body.status}, req=request)
    return {"ok": True, "remark": _shape(r, ctx)}


@router.delete("/{rid}")
def delete(rid: str, request: Request, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        r = _load(cur, rid, ctx)
        if r["emp_code"] != ctx.emp_code and not ctx.can("reports.manage"):
            raise HTTPException(403, "Only the person who wrote a remark can delete it.")
        cur.execute("update rpt.report_remark set deleted_at = now(), deleted_by = %s, changed_at = now() where id = %s",
                    (ctx.emp_code, rid))
    audit.action_now(ctx, "remark.delete", "page", r["page_key"], {"id": rid}, req=request)
    return {"ok": True}


@router.get("/{rid}/file")
def download(rid: str, request: Request, ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        r = _load(cur, rid, ctx)
    if not r["file_path"]:
        raise HTTPException(404, "This remark has no attachment.")
    base = os.path.realpath(settings().remark_dir)
    p = os.path.realpath(os.path.join(base, r["file_path"]))
    if not p.startswith(base + os.sep) or not os.path.isfile(p):
        raise HTTPException(404, "The attachment file is missing.")
    audit.action_now(ctx, "remark.file", "page", r["page_key"], {"id": rid}, req=request)
    return FileResponse(p, filename=r["file_name"] or "attachment", media_type="application/octet-stream",
                        content_disposition_type="attachment")


# ---- Snowflake copy (worker job remarks_sync) ----

COLS = ("REMARK_ID", "PAGE_KEY", "PAGE_TITLE", "REPORT_CODE", "REMARK", "EMP_CODE", "EMP_NAME", "CREATED_AT", "STATUS",
        "MARKED_BY", "MARKED_BY_NAME", "MARKED_AT", "ATTACHMENT_NAME", "ATTACHMENT_SIZE", "DELETED_AT", "DELETED_BY")
TS_COLS = {"CREATED_AT", "MARKED_AT", "DELETED_AT"}


def _ist(ts):
    return ts.astimezone(IST).replace(tzinfo=None).isoformat(sep=" ", timespec="seconds") if ts else None


def sync() -> dict:
    """Copy new and changed remarks to Snowflake (MERGE on REMARK_ID). No Snowflake call when nothing changed."""
    with db.tx() as cur:
        cur.execute("select * from rpt.report_remark where synced_at is null or synced_at < changed_at"
                    " order by changed_at limit %s", (SYNC_BATCH,))
        rows = cur.fetchall()
    if not rows:
        return {"copied": 0}
    from ..data import gateway
    binds, sels = {}, []
    for i, r in enumerate(rows):
        vals = (str(r["id"]), r["page_key"], r["page_title"], r["report_code"], r["body"], r["emp_code"], r["emp_name"],
                _ist(r["created_at"]), r["status"], r["marked_by"], r["marked_by_name"], _ist(r["marked_at"]),
                r["file_name"], r["file_size"], _ist(r["deleted_at"]), r["deleted_by"])
        parts = []
        for c, v in zip(COLS, vals):
            b = "%s_%d" % (c.lower(), i)
            binds[b] = v
            parts.append(("%%(%s)s::timestamp_ntz %s" if c in TS_COLS else "%%(%s)s %s") % (b, c))
        sels.append("select " + ", ".join(parts))
    t = settings().remark_sf_table
    upd = ", ".join("%s = s.%s" % (c, c) for c in COLS if c not in ("REMARK_ID", "CREATED_AT"))
    sql = ("merge into %s t using (%s) s on t.REMARK_ID = s.REMARK_ID"
           " when matched then update set %s, SYNCED_AT = convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz"
           " when not matched then insert (%s, SYNCED_AT) values (%s, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz)"
           % (t, " union all ".join(sels), upd, ", ".join(COLS), ", ".join("s." + c for c in COLS)))
    gateway._execute(sql, binds, 1, "remarks-sync")
    with db.tx() as cur:
        for r in rows:   # only rows not changed again while copying
            cur.execute("update rpt.report_remark set synced_at = %s where id = %s and changed_at = %s",
                        (r["changed_at"], r["id"], r["changed_at"]))
    return {"copied": len(rows)}
