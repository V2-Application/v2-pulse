"""MIS saved reports kept by V2Pulse (Postgres ops.mis_saved_report, migration 0011): a page's picks saved under a
name, shown as a gallery on the page, opened at /mis/<page>/r/<slug>, and usable by a dump schedule.

First (and so far only) page: TNA Report. DFS has no saved TNA reports, so this is not a port. The rules are those
of the MIS Reports gallery: anyone with mis.view sees shared reports and their own; mis.manage creates; the creator
or any mis.admin edits or deletes (a delete is soft). The numbers still come from the DFS engine (sf_tna) - a saved
report only stores what to ask it.

A TNA definition: {group_by, measures, stages, stage_cols, date_basis, date_rule: {kind, days}, filters: {DIM: [values]},
filter_dims, conditions: [{field, op, value}], search}. The date rule is resolved each time the report is opened or
dumped (resolve_range), so "next 30 days" moves with the calendar."""
import calendar
import json
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import db
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/mis/saved", tags=["mis"])
VIEW, MANAGE, ADMIN = "mis.view", "mis.manage", "mis.admin"
PAGES = {"tna"}
IST = ZoneInfo("Asia/Kolkata")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")
RULES = ("all", "last_days", "next_days", "this_month", "last_month", "next_month")
MAX_DEF_BYTES = 64_000


def resolve_range(rule, today: date | None = None) -> tuple[str | None, str | None]:
    """(from, to) for a saved date rule, IST. 'all' (or nothing) = the whole extract: (None, None)."""
    rule = rule or {}
    kind = rule.get("kind") or "all"
    today = today or datetime.now(IST).date()
    n = max(1, min(int(rule.get("days") or 30), 366))
    if kind == "last_days":
        return (today - timedelta(days=n - 1)).isoformat(), today.isoformat()
    if kind == "next_days":
        return today.isoformat(), (today + timedelta(days=n - 1)).isoformat()
    if kind in ("this_month", "last_month", "next_month"):
        y, m = today.year, today.month + {"this_month": 0, "last_month": -1, "next_month": 1}[kind]
        if m < 1:
            y, m = y - 1, 12
        elif m > 12:
            y, m = y + 1, 1
        return date(y, m, 1).isoformat(), date(y, m, calendar.monthrange(y, m)[1]).isoformat()
    return None, None


def _page(page: str) -> str:
    if page not in PAGES:
        raise HTTPException(404, "No saved reports for this page.")
    return page


def _str_list(v, what, cap=200):
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > cap or not all(isinstance(x, (str, int, float)) for x in v):
        raise HTTPException(422, f"'{what}' must be a list of values.")
    return [str(x) for x in v]


def _clean_tna(d: dict) -> dict:
    """Keep only what the TNA page saves, in the shapes the engine (sf_tna.TnaReq) takes."""
    rule = d.get("date_rule") or {}
    if not isinstance(rule, dict) or (rule.get("kind") or "all") not in RULES:
        raise HTTPException(422, "Date range must be one of: " + ", ".join(RULES))
    filters = d.get("filters") or {}
    if not isinstance(filters, dict):
        raise HTTPException(422, "'filters' must be {dimension: [values]}.")
    conds = d.get("conditions") or []
    if not isinstance(conds, list) or not all(isinstance(c, dict) for c in conds):
        raise HTTPException(422, "'conditions' must be a list of {field, op, value}.")
    out = {"group_by": _str_list(d.get("group_by"), "group_by"),
           "measures": _str_list(d.get("measures"), "measures"),
           "stages": _str_list(d.get("stages"), "stages"),
           "stage_cols": _str_list(d.get("stage_cols"), "stage_cols"),
           "date_basis": str(d.get("date_basis") or "")[:60] or None,
           "date_rule": {"kind": rule.get("kind") or "all", "days": max(1, min(int(rule.get("days") or 30), 366))},
           "filters": {str(k)[:80]: _str_list(v, k, 5000) for k, v in filters.items() if v},
           "filter_dims": _str_list(d.get("filter_dims"), "filter_dims"),
           "conditions": [{"field": str(c.get("field") or "")[:120], "op": str(c.get("op") or "")[:4], "value": c.get("value")}
                          for c in conds if c.get("field")],
           "search": str(d.get("search") or "")[:200] or None}
    if not out["group_by"]:
        raise HTTPException(422, "Pick at least one Group by dimension.")
    return out


CLEAN = {"tna": _clean_tna}


def _row(r) -> dict:
    return {"id": r["id"], "slug": r["slug"], "name": r["name"], "description": r["description"],
            "definition": r["definition"] or {}, "isShared": r["is_shared"], "showInSidebar": r["show_in_sidebar"],
            "createdBy": r["created_by"], "updatedBy": r["updated_by"],
            "createdAt": r["created_at"].isoformat() if r["created_at"] else None,
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None}


COLS = "id, slug, name, description, definition, is_shared, show_in_sidebar, created_by, updated_by, created_at, updated_at"


def get_definition(page: str, slug: str) -> dict | None:
    """A saved report by slug, for server-side callers (the dump runner) - no visibility check."""
    with db.tx() as cur:
        cur.execute(f"select {COLS} from ops.mis_saved_report where page = %s and slug = %s and not is_deleted", (page, slug))
        r = cur.fetchone()
    return _row(r) if r else None


def _may_change(owner: str, ctx: Ctx) -> bool:
    return str(owner or "").upper() == str(ctx.emp_code or "").upper() or ctx.can(ADMIN)


class SavedIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=61)
    description: str = Field(default="", max_length=1000)
    definition: dict
    is_shared: bool = False
    show_in_sidebar: bool = True


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60].strip("-")
    return s if len(s) >= 2 else "report"


def _prepare(page: str, body: SavedIn):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Give the report a name.")
    slug = (body.slug or "").strip().lower() or _slugify(name)
    if not SLUG_RE.match(slug):
        raise HTTPException(422, "The URL may hold only a-z, 0-9 and '-' (2 to 61 characters).")
    definition = CLEAN[page](body.definition)
    if len(json.dumps(definition)) > MAX_DEF_BYTES:
        raise HTTPException(422, "This report's filters are too large to save - narrow them.")
    return name, slug, definition


@router.get("/{page}")
def saved_list(page: str, ctx: Ctx = Depends(require(VIEW))):
    """Shared reports, plus this user's own private ones."""
    _page(page)
    with db.tx() as cur:
        cur.execute(f"select {COLS} from ops.mis_saved_report where page = %s and not is_deleted"
                    " and (is_shared or upper(created_by) = upper(%s)) order by lower(name)", (page, ctx.emp_code))
        return {"reports": [_row(r) for r in cur.fetchall()]}


@router.get("/{page}/{slug}")
def saved_get(page: str, slug: str, ctx: Ctx = Depends(require(VIEW))):
    _page(page)
    r = get_definition(page, slug)
    if not r or not (r["isShared"] or str(r["createdBy"]).upper() == str(ctx.emp_code).upper()):
        raise HTTPException(404, "There is no saved report at this address, or it is private to someone else.")
    return r


@router.post("/{page}")
def saved_create(page: str, body: SavedIn, ctx: Ctx = Depends(require(MANAGE))):
    from psycopg.errors import UniqueViolation
    from psycopg.types.json import Jsonb
    _page(page)
    name, slug, definition = _prepare(page, body)
    try:
        with db.tx() as cur:
            cur.execute("insert into ops.mis_saved_report (page, slug, name, description, definition, is_shared, show_in_sidebar,"
                        " created_by, updated_by) values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning " + COLS,
                        (page, slug, name, body.description.strip(), Jsonb(definition), body.is_shared, body.show_in_sidebar,
                         ctx.emp_code, ctx.emp_code))
            return _row(cur.fetchone())
    except UniqueViolation:
        raise HTTPException(409, f"Another report already uses the URL '{slug}' - change the name or the URL.")


@router.put("/{page}/{rid}")
def saved_update(page: str, rid: int, body: SavedIn, ctx: Ctx = Depends(require(MANAGE))):
    from psycopg.errors import UniqueViolation
    from psycopg.types.json import Jsonb
    _page(page)
    name, slug, definition = _prepare(page, body)
    try:
        with db.tx() as cur:
            cur.execute("select created_by from ops.mis_saved_report where id = %s and page = %s and not is_deleted for update",
                        (rid, page))
            r = cur.fetchone()
            if not r:
                raise HTTPException(404, "report not found")
            if not _may_change(r["created_by"], ctx):
                raise HTTPException(403, f"'{r['created_by']}' created this report; only they can change it")
            cur.execute("update ops.mis_saved_report set slug = %s, name = %s, description = %s, definition = %s, is_shared = %s,"
                        " show_in_sidebar = %s, updated_by = %s, updated_at = now() where id = %s returning " + COLS,
                        (slug, name, body.description.strip(), Jsonb(definition), body.is_shared, body.show_in_sidebar,
                         ctx.emp_code, rid))
            return _row(cur.fetchone())
    except UniqueViolation:
        raise HTTPException(409, f"Another report already uses the URL '{slug}' - change the name or the URL.")


@router.delete("/{page}/{rid}")
def saved_delete(page: str, rid: int, ctx: Ctx = Depends(require(MANAGE))):
    _page(page)
    with db.tx() as cur:
        cur.execute("select created_by from ops.mis_saved_report where id = %s and page = %s and not is_deleted for update",
                    (rid, page))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "report not found")
        if not _may_change(r["created_by"], ctx):
            raise HTTPException(403, f"'{r['created_by']}' created this report; only they can delete it")
        cur.execute("update ops.mis_saved_report set is_deleted = true, updated_by = %s, updated_at = now() where id = %s",
                    (ctx.emp_code, rid))
    return {"deleted": rid}
