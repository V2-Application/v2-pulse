"""MIS PRESETS IN THE REPORT LIBRARY'S STATIC REPORTS (18-Dec-2026, Nikhil: "like CENTRAL-REPORTS, where I save the
presets read only, I need to add presets in the Static reports folders - manage from the MIS workspace").

A preset of an MIS explorer is PUBLISHED into a Static reports folder (any department, Central or custom tree) from the
MIS workspace's CENTRAL-REPORTS page. It is a nav.item of kind 'preset' (migration 0040): a reference - explorer API
prefix + the preset's owner + its name - never a copy, so it shows the preset as its owner keeps it.

Decisions (18-Dec-2026):
  * one preset at a time (no synced folders);
  * ANY MIS user (mis.view) may publish into any folder; taking one out: whoever published it, an editor of that tree,
    or an MIS admin. The usual library rights (tree editors) can also remove / move / rename it from /reports;
  * people who can see the folder but have NO MIS access still open it, VIEW ONLY: while a preset of an explorer is
    published in a folder they can see, they may call that explorer's READ endpoints only (grant_ok, used by
    web.require) - never saving presets, settings, exports or any other MIS page.

Opening: the library lists it as a link to /reports?view=preset&item=<id>; pulse-central.js shows it there, the
explorer framed with ?embed=1&ro=1&preset=@owner:name (as CENTRAL-REPORTS does).
The explorer's rename prompt follows into these items (relink); its delete prompt takes out the deleter's own (unlink).

API (MIS side, mis.view):  /api/v1/mis/preset-lib/rl-targets, rl-published, rl-publish, rl-published/{id}
API (viewer, reports.view): /api/v1/report-presets/item/{id}
"""
import threading
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..iam.context import Ctx
from ..iam.private import PRIVATE_TREES, tree_ok
from ..web import require
from . import mis_preset_library as plib
from .mis_sf_table import SF_API, X_PREFIX
from .reports import _all_tree_names, _roles_ok, can_edit_tree, can_see_tree

SECTION = "reports"
mis_router = APIRouter(prefix="/api/v1/mis/preset-lib", tags=["mis"])
router = APIRouter(prefix="/api/v1/report-presets", tags=["reports"])


def _view_url(iid) -> str:
    return "/reports?view=preset&item=%s" % iid


_READY = {"ok": False}


def _need_ready(cur, matrix=True):
    """Migrations 0040 (the preset columns of nav.item) and 0041 (its matrix column) must be applied first: say so
    plainly instead of a server error."""
    if _READY["ok"]:
        return
    need = ("preset_api", "matrix") if matrix else ("preset_api",)
    cur.execute("select count(*) n from information_schema.columns where table_schema = 'nav' and table_name = 'item'"
                " and column_name = any(%s)", (list(need),))
    if cur.fetchone()["n"] < len(need):
        raise HTTPException(503, "Publishing to the Report library needs today's database update (migrations 0040 / 0041)."
                                 " Ask the V2Pulse administrator to run update.bat, then try again.")
    if matrix:
        _READY["ok"] = True


_TABS = {"ok": False}


def _has_tabs(cur) -> bool:
    """Migration 0042 (nav.item_tab, nav.item.tab_label) applied?"""
    if not _TABS["ok"]:
        cur.execute("select 1 from information_schema.columns where table_schema = 'nav' and table_name = 'item'"
                    " and column_name = 'tab_label'")
        _TABS["ok"] = bool(cur.fetchone()) and bool(cur.execute("select to_regclass('nav.item_tab') t").fetchone()["t"])
    return _TABS["ok"]


_SUBS = {"ok": False}


def _has_subs(cur) -> bool:
    """Migration 0059 (nav.item_tab.is_sub: sub tabs) applied?"""
    if not _SUBS["ok"]:
        cur.execute("select 1 from information_schema.columns where table_schema = 'nav' and table_name = 'item_tab'"
                    " and column_name = 'is_sub'")
        _SUBS["ok"] = bool(cur.fetchone())
    return _SUBS["ok"]


def _need_tabs(cur):
    if not _has_tabs(cur):
        raise HTTPException(503, "Tabs need today's database update (migration 0042). Ask the V2Pulse administrator to run"
                                 " update.bat, then try again.")


def _tab_rows(cur, iid) -> list:
    if not _has_tabs(cur):
        return []
    sub = "is_sub" if _has_subs(cur) else "false"
    cur.execute(f"select id, label, preset_api, preset_owner, preset_name, {sub} is_sub from nav.item_tab where item_id = %s"
                " order by sort_order, created_at", (iid,))
    return cur.fetchall()


def _uuid(s):
    try:
        return uuid.UUID(str(s))
    except (ValueError, TypeError):
        raise HTTPException(404, "Not found.")


def _hidden_folders(cur, ctx) -> set:
    """Folders (and so everything under them) this user may not see: their audience roles leave the user out."""
    cur.execute("select id, audience_roles from nav.folder where section = %s and not is_archived"
                " and coalesce(cardinality(audience_roles), 0) > 0", (SECTION,))
    return {str(r["id"]) for r in cur.fetchall() if not _roles_ok(r["audience_roles"], ctx, SECTION)}


def _folder_visible(f, ctx, hidden) -> bool:
    if not can_see_tree(ctx, f["tree"], SECTION):
        return False
    return not any(p in hidden for p in str(f["path"] or "").strip("/").split("/") if p)


def _path_names(cur, f) -> list:
    ids = [p for p in str(f["path"] or "").strip("/").split("/") if p]
    if not ids:
        return [f["name"]]
    cur.execute("select id, name from nav.folder where id = any(%s::uuid[])", (ids,))
    by = {str(r["id"]): r["name"] for r in cur.fetchall()}
    return [by.get(i, "?") for i in ids]


def _publish_trees(cur, ctx) -> dict:
    """Every Static reports tree an MIS user may publish into: Central, each department and the custom trees (the private
    trees only for the people they belong to)."""
    names = _all_tree_names(cur, SECTION)
    return {t: n for t, n in names.items() if t not in PRIVATE_TREES or tree_ok(t, ctx)}


# ══ MIS side: publish / list / take out ═══════════════════════════════════════════════════════════════════════════════
class PublishIn(BaseModel):
    api: str = Field(min_length=1, max_length=200)
    owner: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    folder_id: str
    title: str | None = Field(None, max_length=120)
    # 18-Dec-2026 (Nikhil: "ask me also where to show - report or gap, one liner or detail"): the folder's matrix column
    matrix: str = Field(pattern=r"^(report_one|report_detail|gap_one|gap_detail)$")


class MatrixIn(BaseModel):
    matrix: str = Field(pattern=r"^(report_one|report_detail|gap_one|gap_detail)$")


@mis_router.get("/rl-targets")
def targets(ctx: Ctx = Depends(require(plib.VIEW))):
    """The Static reports trees and their folders a preset can be published into."""
    with db.tx() as cur:
        trees = _publish_trees(cur, ctx)
        cur.execute("select id, parent_id, name, tree, sort_order from nav.folder where section = %s and not is_archived"
                    " and tree = any(%s) order by sort_order, lower(name)", (SECTION, list(trees)))
        folders = [{"id": str(r["id"]), "parent_id": str(r["parent_id"]) if r["parent_id"] else None, "name": r["name"],
                    "tree": r["tree"]} for r in cur.fetchall()]
    order = ["central"] + sorted((t for t in trees if t != "central"), key=lambda t: (trees[t] or "").lower())
    return {"trees": [{"tree": t, "name": trees[t]} for t in order if t in trees], "folders": folders}


def _published_rows(cur, api, owner, name):
    cur.execute("select i.id, i.title, i.matrix, i.updated_by, i.created_at, f.id folder_id, f.tree, f.path, f.name folder_name"
                " from nav.item i join nav.folder f on f.id = i.folder_id"
                " where i.kind = 'preset' and i.preset_api = %s and i.preset_owner = %s and i.preset_name = %s"
                " and f.section = %s and not f.is_archived order by f.tree, f.path", (api, owner, name, SECTION))
    return cur.fetchall()


def _can_take_out(ctx, row) -> bool:
    return (str(row["updated_by"] or "") == str(ctx.user_id) or can_edit_tree(ctx, row["tree"], SECTION)
            or ctx.can("mis.admin"))


@mis_router.get("/rl-published")
def published(api: str, owner: str, name: str, ctx: Ctx = Depends(require(plib.VIEW))):
    """Where this preset is published in the Report library."""
    with db.tx() as cur:
        _need_ready(cur)
        trees = _all_tree_names(cur, SECTION)
        out = [{"id": str(r["id"]), "tree": r["tree"], "tree_name": trees.get(r["tree"], r["tree"]),
                "path": [trees.get(r["tree"], r["tree"])] + _path_names(cur, r), "title": r["title"],
                "matrix": r["matrix"], "added_at": r["created_at"].isoformat() if r["created_at"] else None,
                "mine": str(r["updated_by"] or "") == str(ctx.user_id), "can_remove": _can_take_out(ctx, r)}
               for r in _published_rows(cur, api, owner, name)]
    return {"items": out}


@mis_router.get("/rl-all")
def published_all(ctx: Ctx = Depends(require(plib.VIEW))):
    """EVERY preset published in the Report library (18-Dec-2026, Nikhil: a published preset must stay manageable from
    the MIS workspace even when it is in no CENTRAL-REPORTS folder): where, which column, who published it."""
    with db.tx() as cur:
        _need_ready(cur)
        trees = _all_tree_names(cur, SECTION)
        cur.execute("select i.id, i.title, i.matrix, i.updated_by, i.created_at, i.preset_api, i.preset_owner, i.preset_name,"
                    " f.id folder_id, f.tree, f.path, f.name folder_name, u.display_name pub_name, u.emp_code pub_emp"
                    " from nav.item i join nav.folder f on f.id = i.folder_id left join iam.users u on u.id = i.updated_by"
                    " where i.kind = 'preset' and f.section = %s and not f.is_archived order by f.tree, f.path, i.sort_order",
                    (SECTION,))
        rows = cur.fetchall()
        out = [{"id": str(r["id"]), "api": r["preset_api"], "owner": r["preset_owner"], "name": r["preset_name"],
                "title": r["title"] or r["preset_name"], "matrix": r["matrix"], "tree": r["tree"],
                "path": [trees.get(r["tree"], r["tree"])] + _path_names(cur, r),
                "published_by": r["pub_name"] or r["pub_emp"] or "", "mine": str(r["updated_by"] or "") == str(ctx.user_id),
                "added_at": r["created_at"].isoformat() if r["created_at"] else None, "can_remove": _can_take_out(ctx, r)}
               for r in rows]
    exs = plib._explorers()
    try:
        pre = plib._all_presets()
    except Exception:   # noqa: BLE001 - Snowflake not reachable: list them without the "no longer saved" check
        pre = None
    try:   # 18-Dec-2026: + the tab labels of tabbed ones (migration 0042)
        with db.tx() as cur:
            if _has_tabs(cur) and out:
                cur.execute("select item_id, label from nav.item_tab where item_id = any(%s::uuid[]) order by sort_order",
                            ([o["id"] for o in out],))
                tl = {}
                for t in cur.fetchall():
                    tl.setdefault(str(t["item_id"]), []).append(t["label"])
                for o in out:
                    o["more_tabs"] = tl.get(o["id"], [])
    except Exception:   # noqa: BLE001
        pass
    for o in out:
        p = pre.get((o["api"], o["owner"], o["name"])) if pre is not None else None
        o["report"] = (exs.get(o["api"]) or {}).get("title") or o["api"]
        o["owner_name"] = (p or {}).get("owner_name") or o["owner"]
        o["missing"] = pre is not None and p is None
    return {"items": out}


@mis_router.post("/rl-publish")
def publish(body: PublishIn, request: Request, ctx: Ctx = Depends(require(plib.VIEW))):
    """Publish one preset into a Static reports folder (a reference - the preset stays with its owner)."""
    key = (body.api, body.owner, body.name)
    plib.acc.need_publish(ctx, key)   # 30-Dec-2026: the CENTRAL-REPORTS access rules
    if key not in plib._all_presets(refresh=True):
        raise HTTPException(422, "This preset is no longer saved - its owner may have renamed or deleted it.")
    fid = _uuid(body.folder_id)
    title = " ".join((body.title or "").split())[:120] or None
    with db.tx() as cur:
        _need_ready(cur)
        cur.execute("select * from nav.folder where id = %s and section = %s and not is_archived for update", (fid, SECTION))
        f = cur.fetchone()
        if not f:
            raise HTTPException(404, "That folder no longer exists - pick another.")
        if f["tree"] not in _publish_trees(cur, ctx):
            raise HTTPException(403, "You cannot publish into this folder.")
        cur.execute("select 1 from nav.item where folder_id = %s and kind = 'preset' and preset_api = %s"
                    " and preset_owner = %s and preset_name = %s", (fid, *key))
        if cur.fetchone():
            raise HTTPException(409, "This preset is already in that folder.")
        cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (fid,))
        n = cur.fetchone()["n"]
        cur.execute("insert into nav.item (folder_id, kind, preset_api, preset_owner, preset_name, title, matrix, sort_order,"
                    " updated_by) values (%s, 'preset', %s, %s, %s, %s, %s, %s, %s) returning id",
                    (fid, *key, title, body.matrix, n, ctx.user_id))
        iid = cur.fetchone()["id"]
        audit.action(cur, ctx, "reports.item.add", "item", str(iid),
                     {"kind": "preset", "api": body.api, "owner": body.owner, "name": body.name, "folder": str(fid),
                      "tree": f["tree"], "matrix": body.matrix, "via": "mis.preset-library"}, req=request)
    _GC.clear()
    return {"id": str(iid)}


@mis_router.put("/rl-published/{iid}")
def set_matrix(iid: str, body: MatrixIn, request: Request, ctx: Ctx = Depends(require(plib.VIEW))):
    """Move a published preset to another column of its folder (Report / Gap x One liner / Detailed)."""
    with db.tx() as cur:
        _need_ready(cur)
        cur.execute("select i.*, f.tree from nav.item i join nav.folder f on f.id = i.folder_id"
                    " where i.id = %s and i.kind = 'preset' and f.section = %s", (_uuid(iid), SECTION))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "That preset is no longer in the folder.")
        if not _can_take_out(ctx, r):
            raise HTTPException(403, "Only whoever published it, an editor of that department's reports or an MIS admin can change it.")
        cur.execute("update nav.item set matrix = %s where id = %s", (body.matrix, r["id"]))
        audit.action(cur, ctx, "reports.item.matrix", "item", str(r["id"]), {"from": r["matrix"], "to": body.matrix}, req=request)
    return {"ok": True}


# ══ TABS (18-Dec-2026, Nikhil: "when publishing, ask: with this report do you want to add more presets - if yes show
# them as tabs, like PR-PO | TRF IN | PURCHASE"): one Report library entry, the published preset as the first tab and
# any MIS explorer's presets as more tabs, each with a short label ═══════════════════════════════════════════════════


class TabIn(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    api: str = Field(min_length=1, max_length=200)
    owner: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    sub: bool = False                                        # 28-Dec-2026: a sub tab of the main tab before it


class TabsIn(BaseModel):
    first_label: str | None = Field(None, max_length=40)     # the published preset's own tab ("" = its name)
    tabs: list[TabIn] = []                                   # the other tabs, in order


def _own_item(cur, iid, ctx):
    cur.execute("select i.*, f.tree from nav.item i join nav.folder f on f.id = i.folder_id"
                " where i.id = %s and i.kind = 'preset' and f.section = %s", (_uuid(iid), SECTION))
    r = cur.fetchone()
    if not r:
        raise HTTPException(404, "That preset is no longer in the Report library.")
    return r


def _page(exs, api, name):
    """The page a preset opens on - a Snowflake table / view has one per object (?t=)."""
    e = exs.get(api) or {}
    if e and not e.get("table") and e.get("page"):
        return e["page"] + "?t=" + name
    return e.get("page")


def _tab_out(t, pre, exs):
    k = (t["api"], t["owner"], t["name"])
    p = pre.get(k) if pre is not None else None
    return dict(t, report=(exs.get(t["api"]) or {}).get("title") or t["api"], page=_page(exs, t["api"], t["name"]),
                owner_name=(p or {}).get("owner_name") or t["owner"], saved_at=(p or {}).get("saved_at") or "",
                missing=pre is not None and p is None)


def _tabs_for(cur, r):
    """Every tab of a published item - the item's own preset first - with report, page and whether it is still saved."""
    first = {"id": "main", "label": (r.get("tab_label") if isinstance(r, dict) else None) or r["preset_name"],
             "api": r["preset_api"], "owner": r["preset_owner"], "name": r["preset_name"]}
    more = [{"id": str(t["id"]), "label": t["label"], "api": t["preset_api"], "owner": t["preset_owner"], "name": t["preset_name"],
             "sub": bool(t["is_sub"])}
            for t in _tab_rows(cur, r["id"])]
    exs = plib._explorers()
    try:
        pre = plib._all_presets()
    except Exception:   # noqa: BLE001 - Snowflake not reachable: the explorer says if a preset is gone
        pre = None
    return [_tab_out(t, pre, exs) for t in [first] + more]


@mis_router.get("/rl-tabs/{iid}")
def get_tabs(iid: str, ctx: Ctx = Depends(require(plib.VIEW))):
    """The tabs of a published preset (its own first)."""
    with db.tx() as cur:
        _need_ready(cur, matrix=False)
        r = _own_item(cur, iid, ctx)
        tabs = _tabs_for(cur, r)
        return {"id": str(r["id"]), "title": r["title"] or r["preset_name"], "can_edit": _can_take_out(ctx, r),
                "tabs_ready": _has_tabs(cur), "tabs": tabs}


@mis_router.put("/rl-tabs/{iid}")
def set_tabs(iid: str, body: TabsIn, request: Request, ctx: Ctx = Depends(require(plib.VIEW))):
    """Replace the extra tabs of a published preset (any MIS explorer's presets, each with a short label, in order)."""
    pre, hid = plib._all_presets(refresh=True), plib.acc.hidden(ctx)
    with db.tx() as cur:
        _need_tabs(cur)
        subs = _has_subs(cur)
        if not subs and any(t.sub for t in body.tabs):
            raise HTTPException(503, "Sub tabs in the Report library need today's database update (migration 0059). Ask the V2Pulse"
                                     " administrator to run update.bat, then try again.")
        r = _own_item(cur, iid, ctx)
        if not _can_take_out(ctx, r):
            raise HTTPException(403, "Only whoever published it, an editor of that department's reports or an MIS admin can change its tabs.")
        seen = {(r["preset_api"], r["preset_owner"], r["preset_name"])}
        rows = []
        for t in body.tabs:
            k = (t.api, t.owner, t.name)
            if k in seen:
                continue
            if k in hid and not any((x["preset_api"], x["preset_owner"], x["preset_name"]) == k for x in _tab_rows(cur, r["id"])):
                raise HTTPException(403, f"You do not have access to the preset “{t.name}”.")
            if k not in pre:
                raise HTTPException(422, f"The preset “{t.name}” is no longer saved - its owner may have renamed or deleted it.")
            seen.add(k)
            rows.append((" ".join(t.label.split())[:40] or t.name[:40], *k, t.sub))
        cur.execute("update nav.item set tab_label = %s where id = %s", ((" ".join((body.first_label or "").split()) or None), r["id"]))
        cur.execute("delete from nav.item_tab where item_id = %s", (r["id"],))
        for n, (label, api, owner, name, sub) in enumerate(rows):
            cur.execute("insert into nav.item_tab (item_id, sort_order, label, preset_api, preset_owner, preset_name, updated_by)"
                        " values (%s, %s, %s, %s, %s, %s, %s)", (r["id"], (n + 1) * 10, label, api, owner, name, ctx.user_id))
            if sub:
                cur.execute("update nav.item_tab set is_sub = true where item_id = %s and sort_order = %s", (r["id"], (n + 1) * 10))
        audit.action(cur, ctx, "reports.item.tabs", "item", str(r["id"]),
                     {"first_label": body.first_label, "tabs": [{"label": x[0], "api": x[1], "owner": x[2], "name": x[3], "sub": x[4]} for x in rows]},
                     req=request)
    _GC.clear()
    return {"ok": True, "tabs": len(rows) + 1}


@mis_router.delete("/rl-published/{iid}")
def take_out(iid: str, request: Request, ctx: Ctx = Depends(require(plib.VIEW))):
    """Take a published preset out of its Report library folder (the preset itself stays with its owner)."""
    with db.tx() as cur:
        _need_ready(cur, matrix=False)
        cur.execute("select i.*, f.tree from nav.item i join nav.folder f on f.id = i.folder_id"
                    " where i.id = %s and i.kind = 'preset' and f.section = %s", (_uuid(iid), SECTION))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "That preset is no longer in the folder.")
        if not _can_take_out(ctx, r):
            raise HTTPException(403, "Only whoever published it, an editor of that department's reports or an MIS admin can take it out.")
        cur.execute("delete from nav.item where id = %s", (r["id"],))
        audit.action(cur, ctx, "reports.item.delete", "item", str(r["id"]),
                     {"kind": "preset", "api": r["preset_api"], "owner": r["preset_owner"], "name": r["preset_name"],
                      "tree": r["tree"], "via": "mis.preset-library"}, req=request)
    _GC.clear()
    return {"ok": True}


# ══ the explorer's rename / delete prompts (called from mis_preset_library usage / relink / unlink) ════════════════════
def usage(api, emp, name, ctx) -> list:
    """Where the caller's own preset is published, in the shape of the CENTRAL-REPORTS usage list."""
    try:
        with db.tx() as cur:
            trees = _all_tree_names(cur, SECTION)
            return [{"item": "rl:" + str(r["id"]), "folder": str(r["folder_id"]),
                     "path": "Report library › " + " › ".join([trees.get(r["tree"], r["tree"])] + _path_names(cur, r)),
                     "owner": emp, "owner_name": "Report library", "mine": str(r["updated_by"] or "") == str(ctx.user_id)}
                    for r in _published_rows(cur, api, emp, name)] + _tab_usage(cur, trees, api, emp, name, ctx)
    except Exception:   # noqa: BLE001 - before migration 0040 (no preset columns): nothing is published
        return []


def _tab_rows_of_preset(cur, api, owner, name):
    if not _has_tabs(cur):
        return []
    cur.execute("select t.id, t.label, i.updated_by, i.title, i.preset_name item_name, f.id folder_id, f.tree, f.path, f.name"
                " from nav.item_tab t join nav.item i on i.id = t.item_id join nav.folder f on f.id = i.folder_id"
                " where t.preset_api = %s and t.preset_owner = %s and t.preset_name = %s and f.section = %s and not f.is_archived",
                (api, owner, name, SECTION))
    return cur.fetchall()


def _tab_usage(cur, trees, api, emp, name, ctx):
    return [{"item": "rlt:" + str(t["id"]), "folder": str(t["folder_id"]),
             "path": "Report library › " + " › ".join([trees.get(t["tree"], t["tree"])] + _path_names(cur, t))
                     + " › " + (t["title"] or t["item_name"]) + " (tab " + t["label"] + ")",
             "owner": emp, "owner_name": "Report library", "mine": str(t["updated_by"] or "") == str(ctx.user_id)}
            for t in _tab_rows_of_preset(cur, api, emp, name)]


def relink(api, emp, name, new) -> int:
    try:
        with db.tx() as cur:
            cur.execute("update nav.item set preset_name = %s where kind = 'preset' and preset_api = %s and preset_owner = %s"
                        " and preset_name = %s", (new, api, emp, name))
            n = cur.rowcount or 0
            if _has_tabs(cur):   # 18-Dec-2026: the tabs that show it follow the new name too
                cur.execute("update nav.item_tab set preset_name = %s where preset_api = %s and preset_owner = %s"
                            " and preset_name = %s", (new, api, emp, name))
                n += cur.rowcount or 0
            return n
    except Exception:   # noqa: BLE001
        return 0
    finally:
        _GC.clear()


def unlink(api, emp, name, ctx) -> list:
    """The deleted preset leaves the folders the deleter published it in; other people's stay (the viewer then says
    the preset is no longer saved), returned so the explorer's prompt can name them."""
    kept = []
    try:
        with db.tx() as cur:
            trees = _all_tree_names(cur, SECTION)
            for r in _published_rows(cur, api, emp, name):
                if str(r["updated_by"] or "") == str(ctx.user_id):
                    cur.execute("delete from nav.item where id = %s", (r["id"],))
                else:
                    kept.append({"path": "Report library › " + " › ".join([trees.get(r["tree"], r["tree"])] + _path_names(cur, r)),
                                 "owner_name": "Report library"})
            for t in _tab_rows_of_preset(cur, api, emp, name):   # 18-Dec-2026: its tabs in the deleter's published reports go
                if str(t["updated_by"] or "") == str(ctx.user_id):
                    cur.execute("delete from nav.item_tab where id = %s", (t["id"],))
                else:
                    kept.append({"path": "Report library › " + " › ".join([trees.get(t["tree"], t["tree"])] + _path_names(cur, t))
                                 + " (tab " + t["label"] + ")", "owner_name": "Report library"})
    except Exception:   # noqa: BLE001
        return []
    finally:
        _GC.clear()
    return kept


# ══ viewer: a published preset opened from the library ═══════════════════════════════════════════════════════════════
@router.get("/item/{iid}")
def item(iid: str, request: Request, ctx: Ctx = Depends(require("reports.view"))):
    """What /reports?view=preset&item=<id> shows: the preset, its report page and where it is filed. Only for people
    who can see that folder."""
    with db.tx() as cur:
        _need_ready(cur, matrix=False)
        cur.execute("select i.*, f.tree, f.path, f.name folder_name, f.id fid from nav.item i join nav.folder f on f.id = i.folder_id"
                    " where i.id = %s and i.kind = 'preset' and f.section = %s and not f.is_archived", (_uuid(iid), SECTION))
        r = cur.fetchone()
        if not r or not _folder_visible(r, ctx, _hidden_folders(cur, ctx)):
            raise HTTPException(404, "This preset is not in any folder you can see.")
        trees = _all_tree_names(cur, SECTION)
        crumbs = [trees.get(r["tree"], r["tree"])] + _path_names(cur, r)
        tabs = _tabs_for(cur, r)
        audit.action(cur, ctx, "reports.open", "item", str(r["id"]),
                     {"kind": "preset", "api": r["preset_api"], "owner": r["preset_owner"], "name": r["preset_name"]}, req=request)
    ex = plib._explorers().get(r["preset_api"]) or {}
    p = None
    try:
        p = plib._all_presets().get((r["preset_api"], r["preset_owner"], r["preset_name"]))
    except Exception:   # noqa: BLE001 - Snowflake not reachable: open it anyway, the explorer says if it is gone
        p = {}
    return {"id": str(r["id"]), "title": r["title"] or r["preset_name"], "name": r["preset_name"], "api": r["preset_api"],
            "owner": r["preset_owner"], "owner_name": (p or {}).get("owner_name") or r["preset_owner"],
            "saved_at": (p or {}).get("saved_at") or "", "report": ex.get("title") or r["preset_api"],
            "page": _page(plib._explorers(), r["preset_api"], r["preset_name"]),
            "missing": p is None, "tree": r["tree"], "folder_id": str(r["fid"]), "crumbs": crumbs,
            "tabs": tabs}   # 18-Dec-2026: every tab, its own preset first (one tab = no tab strip)


# ══ VIEW-ONLY DATA ACCESS for people without MIS access (web.require asks this before refusing mis.view) ═══════════════
# Only the read endpoints of the explorers that have a preset published in a folder the user can see.
_READ_GET = {"meta", "my-views"}
_READ_POST = {"nodes", "rollup", "rows", "totals", "col-values", "values", "search"}
_GC: dict = {}
_GL = threading.Lock()


def _granted_apis(ctx) -> set:
    k = str(ctx.user_id)
    hit = _GC.get(k)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    apis = set()
    try:
        with db.tx() as cur:
            cur.execute("select distinct i.preset_api, i.preset_name, f.tree, f.path from nav.item i join nav.folder f on f.id = i.folder_id"
                        " where i.kind = 'preset' and f.section = %s and not f.is_archived", (SECTION,))
            rows = cur.fetchall()
            hidden = _hidden_folders(cur, ctx) if rows else set()
            seen = [r for r in rows if _folder_visible(r, ctx, hidden)]
            apis = {r["preset_api"] for r in seen} | {"sf:" + r["preset_name"] for r in seen if r["preset_api"] == SF_API}
            if _has_tabs(cur):   # 18-Dec-2026: + the explorers of the tabs of the published presets they can see
                cur.execute("select distinct t.preset_api, t.preset_name, f.tree, f.path from nav.item_tab t join nav.item i on i.id = t.item_id"
                            " join nav.folder f on f.id = i.folder_id where f.section = %s and not f.is_archived", (SECTION,))
                trows = cur.fetchall()
                if trows and not hidden:
                    hidden = _hidden_folders(cur, ctx)
                tseen = [t for t in trows if _folder_visible(t, ctx, hidden)]
                apis |= {t["preset_api"] for t in tseen} | {"sf:" + t["preset_name"] for t in tseen if t["preset_api"] == SF_API}
    except Exception:   # noqa: BLE001 - before migration 0040, or the database is busy: no grant
        apis = set()
    with _GL:
        _GC[k] = (time.time(), apis)
    return apis


def grant_ok(ctx, request, perms) -> bool:
    """True when a caller without mis.view may still make this request: a view-only read of an explorer whose preset
    is published in a Static reports folder they can see (and the MIS page's own /me, which the framed page needs)."""
    if "mis.view" not in perms or not ctx.can("reports.view"):
        return False
    path, method = request.url.path.rstrip("/"), request.method
    if method not in ("GET", "POST"):
        return False
    apis = _granted_apis(ctx)
    if not apis:
        return False
    if path == "/api/v1/mis/me":
        return method == "GET"
    if path.startswith(X_PREFIX + "/"):   # 18-Dec-2026: an added Snowflake table / view published as itself - its explorer, read only
        seg, _s, suffix = path[len(X_PREFIX) + 1:].partition("/")
        if ("sf:V2RETAIL." + seg.upper()) in apis and ((method == "GET" and suffix in _READ_GET) or (method == "POST" and suffix in _READ_POST)):
            return True
    for api in apis:
        if api == SF_API or api.startswith("sf:"):
            continue
        if path.startswith(api + "/"):
            suffix = path[len(api) + 1:]
            return (method == "GET" and suffix in _READ_GET) or (method == "POST" and suffix in _READ_POST)
    return False
