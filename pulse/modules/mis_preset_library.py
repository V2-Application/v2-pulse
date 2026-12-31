"""MIS Workspace PRESET LIBRARY (18-Nov-2026, user: "under MIS workspace require a file manager where it is the user's choice
which presets show in which folder / sub folder / n number of folders - like a file manager - and in it no other user can
change anything, just view the presets as saved").

A file manager of folders (any depth) holding presets of every MIS explorer (ST-MJ, ST-ARTICLE, Day Trend, Vertical,
ALL-GRID, PO Variant, T&A, Allocation and every Planning report).

RIGHTS (30-Dec-2026): mis_lib_access.py - rules by role or employee code can hide a folder / preset or give and take each right below;
without a rule the ownership described next applies.

OWNERSHIP (enforced here, not only on the page): whoever creates a folder owns it. Only the owner renames, moves or
deletes it, makes sub-folders in it and chooses which presets it holds. Everyone else only browses and opens. A
sub-folder can only be made inside a folder you own, so a folder and everything under it always has one owner.

A filed preset is a LINK (explorer + the preset's owner + its name), not a copy: the folder shows the preset as its owner
saved it, and keeps up when the owner updates it. Opening it loads it into the viewer's own screen
(/mis/<explorer>?preset=@<owner>:<name>), as opening a shared preset always has, so the owner's preset is never changed - except by
people given the right "Update the preset itself" (31-Dec-2026, update_preset): they are owners of the report too.
A filed preset its owner has since deleted or renamed is hidden from viewers and shown to the folder's owner as missing.

Storage: V2RETAIL.PULSE.MIS_PRESET_LIB_FOLDER / MIS_PRESET_LIB_ITEM (made on the first write). Presets themselves stay
where the explorers keep them (<explorer config table>_VIEWS), read here across every explorer the engine has made.
API: /api/v1/mis/preset-lib/{tree, presets, folders, folders/{id}, folders/{id}/items, items/{id}, items/{id}/tabs}.

TABS (28-Dec-2026, Nikhil: "like Publish to Report library - in the presets an Add button, show presets as other tabs, rename
tab"): a filed preset can show more presets as tabs, each with its own label; the filed preset is the first tab. Only the
folder's owner changes them. A tab can be a SUB TAB of the main tab before it (IS_SUB). MIS_PRESET_LIB_TAB: one row per tab, SORT_ORDER 0 = the filed preset's own label.
"""
import json
import re
import threading
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit
from ..iam.context import Ctx
from ..web import require
from . import mis_explorer_engine as eng
from . import mis_lib_access as acc
from .mis_var_explorer import NOW_IST

VIEW = "mis.view"
SCH = "V2RETAIL.PULSE"
T_FOLDER = f"{SCH}.MIS_PRESET_LIB_FOLDER"
T_ITEM = f"{SCH}.MIS_PRESET_LIB_ITEM"
T_TAB = f"{SCH}.MIS_PRESET_LIB_TAB"
MAX_DEPTH = 12
_read, _connect = eng.make_reader("mis-preset-lib")
router = APIRouter(prefix="/api/v1/mis/preset-lib", tags=["mis"])


class FolderIn(BaseModel):
    name: str
    parent_id: str | None = None


class FolderEdit(BaseModel):
    name: str | None = None
    parent_id: str | None = None
    move: bool = False             # True = parent_id is the new parent ("" / None = top level)


class ItemsIn(BaseModel):
    items: list[dict] = []         # [{api, owner, name}]


class PresetStateIn(BaseModel):
    api: str = Field(min_length=1, max_length=200)
    owner: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)
    state: dict
    was: str = Field("", max_length=30)     # saved_at of the version the person started from


class TabIn(BaseModel):
    label: str = Field("", max_length=40)
    api: str = Field(min_length=1, max_length=200)
    owner: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)
    sub: bool = False              # a sub tab of the main tab before it


class TabsIn(BaseModel):
    first_label: str | None = Field(None, max_length=40)   # the filed preset's own tab (empty = its name)
    tabs: list[TabIn] = []                                 # the other tabs, in order


def _clean_name(s, n=80):
    s = " ".join(str(s or "").split())[:n]
    if not s:
        raise HTTPException(422, "Give the folder a name.")
    return s


def _who(ctx):
    return str(ctx.emp_code), str(getattr(ctx, "display_name", None) or ctx.emp_code)


# ── the explorers and their pages ──
def _page(prefix):
    """The MIS page an explorer's API belongs to."""
    m = re.match(r"^/api/v1/mis/pln-x/([a-z0-9-]+)$", prefix)
    if m:
        return f"/mis/pln-explorer?rpt={m.group(1)}"
    m = re.match(r"^/api/v1/mis/dfs-x/([a-z0-9-]+)$", prefix)
    if m:
        return f"/mis/dfs-explorer?rpt={m.group(1)}"
    m = re.match(r"^/api/v1/mis/sf-x/([a-z0-9_.]+)$", prefix)   # 18-Dec-2026: an added Snowflake table / view
    if m:
        return f"/mis/sf-explorer?t={m.group(1)}"
    m = re.match(r"^/api/v1/mis/alc-x/([a-z0-9-]+)$", prefix)
    if m:
        return f"/mis/alc-explorer?rpt={m.group(1)}"
    m = re.match(r"^/api/v1/mis/([a-z0-9-]+)$", prefix)
    return f"/mis/{m.group(1)}" if m else None


def _explorers():
    out = {}
    try:   # 18-Dec-2026: the added Snowflake tables' explorers, so their saved presets are listed too
        from . import mis_sf_table
        mis_sf_table.ensure_all()
    except Exception:   # noqa: BLE001
        pass
    for ex in getattr(eng, "REGISTRY", []):
        prefix = getattr(ex, "prefix", None)
        page = _page(prefix or "")
        if not prefix or not page:
            continue
        tbl = str(ex.cfg_table).split(".")[-1].upper() + "_VIEWS"
        out[prefix] = {"api": prefix, "title": ex.name, "page": page, "table": tbl}
    from .mis_sf_table import SF_API, PAGE as SF_PAGE   # 18-Dec-2026: Snowflake tables / views (page per object: ?t=)
    out[SF_API] = {"api": SF_API, "title": "Snowflake table / view", "page": SF_PAGE, "table": None}
    return out


_PC = {"at": 0.0, "val": None}
_PL = threading.Lock()


def _all_presets(refresh=False):
    """Every saved preset of every explorer: {(api, owner, name): {...}} - one UNION over the existing _VIEWS tables."""
    with _PL:
        if not refresh and _PC["val"] is not None and time.time() - _PC["at"] < 60:
            return _PC["val"]
        exs = _explorers()
        _n, rows = _read("SELECT TABLE_NAME FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'PULSE'"
                         " AND ENDSWITH(TABLE_NAME, '_VIEWS')", [])
        have = {r[0] for r in rows}
        parts, params = [], []
        for e in exs.values():
            if e["table"] in have:
                parts.append(f"SELECT %s AS API, EMP_CODE, TO_VARCHAR(VIEWS) AS V FROM {SCH}.{e['table']}")
                params.append(e["api"])
        out = {}
        for i in range(0, len(parts), 60):   # a few UNIONs of 60 tables
            _n, rows = _read(" UNION ALL ".join(parts[i:i + 60]), params[i:i + 60])
            for api, emp, raw in rows:
                d = json.loads(raw) if raw else {}
                for v in d.get("views") or []:
                    nm = v.get("name")
                    if nm:
                        out[(api, str(emp), nm)] = {"api": api, "owner": str(emp), "owner_name": d.get("owner_name") or emp,
                                                    "name": nm, "saved_at": str(v.get("saved_at") or ""),
                                                    "report": exs[api]["title"], "page": exs[api]["page"]}
        try:   # 18-Dec-2026: + the Snowflake tables / views an MIS admin added (mis_sf_table) - filed like presets
            from . import mis_sf_table
            out.update(mis_sf_table.as_presets())
        except Exception:   # noqa: BLE001
            pass
        _PC.update(at=time.time(), val=out)
        return out


# ── folders and items ──
def _folders():
    try:
        _n, rows = _read(f"SELECT ID, PARENT_ID, NAME, OWNER_EMP, OWNER_NAME, TO_VARCHAR(CREATED_AT) FROM {T_FOLDER}", [])
    except Exception:   # nobody has made a folder yet: the table is made on the first one
        return []
    return [{"id": r[0], "parent_id": r[1] or None, "name": r[2], "owner": str(r[3]), "owner_name": r[4], "created_at": r[5]} for r in rows]


def _items():
    try:
        _n, rows = _read(f"SELECT ID, FOLDER_ID, API, PRESET_OWNER, PRESET_NAME, ADDED_BY, TO_VARCHAR(ADDED_AT) FROM {T_ITEM}", [])
    except Exception:
        return []
    return [{"id": r[0], "folder_id": r[1], "api": r[2], "owner": str(r[3]), "name": r[4], "added_by": r[5], "added_at": r[6]} for r in rows]


def _tabs(strict=False):
    """{item id: [tab rows, in order]}. strict: a failed read is an error, not "no tabs" (the editor saves the whole list, so
    an empty answer would wipe the tabs)."""
    try:
        _n, rows = _read(f"SELECT ITEM_ID, SORT_ORDER, LABEL, API, PRESET_OWNER, PRESET_NAME, IS_SUB FROM {T_TAB} ORDER BY ITEM_ID, SORT_ORDER", [])
    except Exception as e:   # nobody has added a tab yet: the table is made on the first one
        if strict and "does not exist" not in str(e).lower():
            raise HTTPException(503, "The tabs could not be read just now - try again in a minute.") from e
        return {}
    out = {}
    for r in rows:
        out.setdefault(r[0], []).append({"n": int(r[1]), "label": r[2] or "", "api": r[3], "owner": str(r[4]), "name": r[5], "sub": bool(r[6])})
    return out


def live_tabs(tabs):
    """The tabs whose preset is still saved. Sub tabs of a main tab that is gone move up, never under another main tab."""
    out, orphan = [], False
    for t in tabs:
        if not t.get("sub"):
            orphan = t["missing"]
        if t["missing"]:
            continue
        if t.get("sub") and orphan:
            t, orphan = dict(t, sub=False), False
        out.append(t)
    return out


def _tabs_out(it, rows, pre, exs):
    """Every tab of a filed preset, the preset itself first, each with its report, page and whether it is still saved."""
    from .report_presets import _tab_out   # the Report library's tabs have the same shape
    own = next((t["label"] for t in rows if t["n"] == 0), "")
    first = {"label": own or it["name"], "api": it["api"], "owner": it["owner"], "name": it["name"], "sub": False}
    return [_tab_out(t, pre, exs) for t in
            [first] + [{k: t[k] for k in ("label", "api", "owner", "name", "sub")} for t in rows if t["n"] > 0]]


def _write(sqls):
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE TABLE IF NOT EXISTS {T_FOLDER} (ID VARCHAR, PARENT_ID VARCHAR, NAME VARCHAR, OWNER_EMP VARCHAR,"
                    f" OWNER_NAME VARCHAR, CREATED_AT TIMESTAMP_NTZ, UPDATED_AT TIMESTAMP_NTZ)")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {T_ITEM} (ID VARCHAR, FOLDER_ID VARCHAR, API VARCHAR, PRESET_OWNER VARCHAR,"
                    f" PRESET_NAME VARCHAR, ADDED_BY VARCHAR, ADDED_AT TIMESTAMP_NTZ)")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {T_TAB} (ITEM_ID VARCHAR, SORT_ORDER NUMBER, LABEL VARCHAR, API VARCHAR,"
                    f" PRESET_OWNER VARCHAR, PRESET_NAME VARCHAR, IS_SUB BOOLEAN, UPDATED_BY VARCHAR, UPDATED_AT TIMESTAMP_NTZ)")
        for q, p in sqls:
            cur.execute(q, p)
    finally:
        conn.close()
        acc.forget()


def _folder(folders, fid):
    f = next((x for x in folders if x["id"] == fid), None)
    if not f:
        raise HTTPException(404, "There is no such folder (someone may have deleted it).")
    return f


def _need(ctx, folders, key, fid, item=None):
    """The folder, when the caller may do `key` in it (its owner, unless a rule of mis_lib_access says otherwise)."""
    f = _folder(folders, fid)
    acc.Access(ctx, folders).need(key, fid, item)
    return f


def _depth(folders, fid):
    by = {f["id"]: f for f in folders}
    d, cur = 0, by.get(fid)
    while cur and d <= MAX_DEPTH + 2:
        d, cur = d + 1, by.get(cur["parent_id"])
    return d


def _subtree(folders, fid):
    ids, todo = {fid}, [fid]
    while todo:
        k = todo.pop()
        for f in folders:
            if f["parent_id"] == k and f["id"] not in ids:
                ids.add(f["id"])
                todo.append(f["id"])
    return ids


@router.get("/tree")
def tree(ctx: Ctx = Depends(require(VIEW))):
    """Every folder and filed preset this person may see, each with what they may do there ("can"; "deny" = the rights they do not
    have in the opened report). A filed preset that no longer exists is shown only to whoever may take it out."""
    emp, _nm = _who(ctx)
    folders, items = _folders(), _items()
    a = acc.Access(ctx, folders)
    seen = a.folder_seen(items)
    try:
        pre = _all_presets()
    except Exception:   # the presets could not be read: show the folders, presets as they were filed
        pre = None
    exs = _explorers()
    tabs = _tabs()
    out = []
    for it in items:
        fid = it["folder_id"]
        if fid not in seen or not a.may("view", fid, it["id"]):
            continue
        tidy = a.may("preset.remove", fid, it["id"])
        p = pre.get((it["api"], it["owner"], it["name"])) if pre is not None else None
        missing = pre is not None and p is None
        if missing and not tidy:
            continue
        e = exs.get(it["api"]) or {}
        if e and not e.get("table"):   # 18-Dec-2026: a Snowflake table / view opens on its own page
            e = dict(e, page=e["page"] + "?t=" + it["name"])
        out.append(dict(it, report=(p or e).get("report") or it["api"], page=(p or e).get("page"),
                        owner_name=(p or {}).get("owner_name") or it["owner"], saved_at=(p or {}).get("saved_at") or "",
                        missing=missing, can=[k for k in acc.ITEM_RIGHTS if a.may(k, fid, it["id"])],
                        deny=[k for k in acc.REPORT_RIGHTS if not a.may(k, fid, it["id"])]))
        if it["id"] in tabs:   # 28-Dec-2026: more presets as tabs; one no longer saved shows only to the folder's owner
            tl = _tabs_out(it, tabs[it["id"]], pre, exs)
            out[-1]["tabs"] = tl if tidy else live_tabs(tl)
    shown = [dict(f, can=[k for k in acc.FOLDER_RIGHTS if a.may(k, f["id"])], thru=not seen[f["id"]]) for f in folders if f["id"] in seen]
    return {"folders": shown, "items": out, "me": emp, "max_depth": MAX_DEPTH, "can_top": a.may("folder.create")}


@router.get("/presets")
def presets(refresh: bool = False, ctx: Ctx = Depends(require(VIEW))):
    """Every saved preset of every explorer (to file into a folder): report, owner, name, saved at."""
    hid, opens = acc.hidden(ctx), acc.openable(ctx)
    rows = sorted((p for k, p in _all_presets(refresh).items() if k not in hid and opens(k[0], k[2])), key=lambda x: (x["report"].lower(), str(x["owner_name"]).lower(), x["name"].lower()))
    return {"presets": rows}


@router.put("/preset")
def update_preset(body: PresetStateIn, request: Request, ctx: Ctx = Depends(require(VIEW))):
    """MORE OWNERS OF ONE REPORT (31-Dec-2026): someone with the right "preset.update" saves into the preset itself, not into a copy of
    their own. Refused when it was changed since they opened it, so two owners never undo each other's work unseen."""
    e = _explorers().get(body.api)
    if not e or not e["table"]:
        raise HTTPException(404, "That report is not available.")
    acc.need_report(ctx, body.api, "save.own")
    if (body.owner, body.name) not in acc.editable(ctx, body.api):
        raise HTTPException(403, "You may not update this preset - save it as your own instead.")
    emp, nm = _who(ctx)
    changed = HTTPException(409, f"“{body.name}” was changed by someone else since you opened it. Open it again and make your change on the new version.")
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT TO_VARCHAR(VIEWS), TO_VARCHAR(UPDATED_AT) FROM {SCH}.{e['table']} WHERE EMP_CODE = %s", (body.owner,))
        row = cur.fetchone()
        d = json.loads(row[0]) if row and row[0] else {}
        v = next((x for x in d.get("views") or [] if x.get("name") == body.name), None)
        if not v:
            raise HTTPException(404, "This preset is no longer saved - its owner may have renamed or deleted it.")
        if str(v.get("saved_at") or "") != body.was:
            raise changed
        at = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())      # UTC, as the page writes it
        v.update(state=body.state, saved_at=at, by=emp, by_name=nm)
        blob = json.dumps(d)
        if len(blob) > 4_000_000:
            raise HTTPException(422, "The presets are too big to save.")
        cur.execute(f"UPDATE {SCH}.{e['table']} SET VIEWS = PARSE_JSON(%s), UPDATED_AT = {NOW_IST}"
                    f" WHERE EMP_CODE = %s AND TO_VARCHAR(UPDATED_AT) = %s", (blob, body.owner, row[1]))
        if cur.rowcount != 1:       # saved by somebody between the two statements
            raise changed
    finally:
        conn.close()
    _PC["at"] = 0.0
    audit.action_now(ctx, "mis.preset.update", "preset", f"{body.api}|{body.owner}|{body.name}", {"was": body.was, "now": at}, req=request)
    return {"ok": True, "saved_at": at}


@router.get("/preset")
def preset(api: str, owner: str, name: str, ctx: Ctx = Depends(require(VIEW))):
    """PREVIEW PANE (18-Nov-2026): what a preset shows - view, drill path, filters, columns, sort - read from its owner's
    saved presets (read only)."""
    e = _explorers().get(api)
    if not e:
        raise HTTPException(404, "That report is not available.")
    if (api, owner, name) in acc.hidden(ctx, api):
        raise HTTPException(403, "You do not have access to this preset.")
    if not e["table"]:   # 18-Dec-2026: a Snowflake table / view - no saved state to preview
        return {"name": name, "report": e["title"], "page": e["page"] + "?t=" + name, "owner": owner, "owner_name": "Snowflake",
                "saved_at": "", "view": "Table (all columns, read only)", "levels": [], "rows_level": [], "filters": {},
                "col_filters": 0, "own_columns": 0, "sort": None, "desc": True, "unit": None, "default": False}
    try:
        _n, rows = _read(f"SELECT TO_VARCHAR(VIEWS) FROM {SCH}.{e['table']} WHERE EMP_CODE = %s", [owner])
    except Exception:
        rows = []
    d = json.loads(rows[0][0]) if rows and rows[0][0] else {}
    v = next((x for x in d.get("views") or [] if x.get("name") == name), None)
    if not v:
        raise HTTPException(404, "This preset is no longer saved - its owner may have renamed or deleted it.")
    s = v.get("state") or {}
    filters = {k: (vals if isinstance(vals, list) else [vals]) for k, vals in (s.get("filters") or {}).items() if vals not in (None, [], "")}
    rows_lv = s.get("dgk") or [x for x in (s.get("gbs"), s.get("gbp"), s.get("gbt")) if x]
    return {"name": name, "report": e["title"], "page": e["page"], "owner": owner, "owner_name": d.get("owner_name") or owner,
            "saved_at": v.get("saved_at") or "", "view": "Tree" if s.get("view") == "tree" else "Detail",
            "levels": list(s.get("levels") or []), "rows_level": list(rows_lv), "filters": filters,
            "col_filters": len(s.get("cf") or {}), "own_columns": len(s.get("pcols") or []), "sort": s.get("sort"),
            "desc": s.get("desc") is not False, "unit": s.get("unit"), "default": d.get("default") == name}


@router.post("/folders")
def create_folder(body: FolderIn, ctx: Ctx = Depends(require(VIEW))):
    emp, nm = _who(ctx)
    name = _clean_name(body.name)
    folders = _folders()
    pid = body.parent_id or None
    if pid:   # a folder and everything under it has one owner, also when somebody else was given "New folder" there
        top = _need(ctx, folders, "folder.create", pid)
        emp, nm = top["owner"], top["owner_name"]
        if _depth(folders, pid) >= MAX_DEPTH:
            raise HTTPException(422, f"Folders go {MAX_DEPTH} levels deep at most.")
    else:
        acc.Access(ctx, folders).need("folder.create")
    if any(f["parent_id"] == pid and f["name"].lower() == name.lower() and f["owner"] == emp for f in folders):
        raise HTTPException(422, f"There already is a folder called “{name}” here.")
    fid = uuid.uuid4().hex
    _write([(f"INSERT INTO {T_FOLDER} (ID, PARENT_ID, NAME, OWNER_EMP, OWNER_NAME, CREATED_AT, UPDATED_AT)"
             f" SELECT %s, %s, %s, %s, %s, {NOW_IST}, {NOW_IST}", (fid, pid, name, emp, nm))])
    return {"id": fid, "name": name}


@router.put("/folders/{fid}")
def edit_folder(fid: str, body: FolderEdit, ctx: Ctx = Depends(require(VIEW))):
    folders = _folders()
    f = _folder(folders, fid)
    sql = []
    if body.name is not None:
        _need(ctx, folders, "folder.rename", fid)
        sql.append((f"UPDATE {T_FOLDER} SET NAME = %s, UPDATED_AT = {NOW_IST} WHERE ID = %s", (_clean_name(body.name), fid)))
    if body.move:
        _need(ctx, folders, "folder.move", fid)
        pid = body.parent_id or None
        if not pid:
            acc.Access(ctx, folders).need("folder.create")
        else:
            if _need(ctx, folders, "folder.create", pid)["owner"] != f["owner"]:
                raise HTTPException(422, "The two folders have different owners - a folder moves only inside its owner's folders.")
            if pid in _subtree(folders, fid):
                raise HTTPException(422, "A folder cannot go inside itself or one of its own sub-folders.")
            sub_depth = max(_depth(folders, x) for x in _subtree(folders, fid)) - _depth(folders, fid) + 1
            if _depth(folders, pid) + sub_depth > MAX_DEPTH:
                raise HTTPException(422, f"Folders go {MAX_DEPTH} levels deep at most.")
        sql.append((f"UPDATE {T_FOLDER} SET PARENT_ID = %s, UPDATED_AT = {NOW_IST} WHERE ID = %s", (pid, fid)))
    if sql:
        _write(sql)
    return {"ok": True, "id": f["id"]}


@router.delete("/folders/{fid}")
def delete_folder(fid: str, ctx: Ctx = Depends(require(VIEW))):
    """The folder, its sub-folders and the links in them (the presets themselves stay with their owners)."""
    folders = _folders()
    owner = _need(ctx, folders, "folder.delete", fid)["owner"]
    ids = sorted(_subtree(folders, fid))
    if any(f["owner"] != owner for f in folders if f["id"] in ids):
        raise HTTPException(403, "Someone else's folder is inside this one - it cannot be deleted.")
    a, inside = acc.Access(ctx, folders), [i for i in _items() if i["folder_id"] in ids]
    if not all(a.may("folder.delete", x) and a.may("view", x) for x in ids) or not all(a.may("view", i["folder_id"], i["id"]) for i in inside):
        raise HTTPException(403, "A folder or preset inside this one is closed to you - it cannot be deleted.")
    ph = ", ".join(["%s"] * len(ids))
    _write([(f"DELETE FROM {T_TAB} WHERE ITEM_ID IN (SELECT ID FROM {T_ITEM} WHERE FOLDER_ID IN ({ph}))", tuple(ids)),
            (f"DELETE FROM {T_ITEM} WHERE FOLDER_ID IN ({ph})", tuple(ids)), (f"DELETE FROM {T_FOLDER} WHERE ID IN ({ph})", tuple(ids))]
           + acc.drop_places(ids + [i["id"] for i in inside]))
    return {"ok": True, "deleted": len(ids)}


@router.post("/folders/{fid}/items")
def add_items(fid: str, body: ItemsIn, ctx: Ctx = Depends(require(VIEW))):
    emp, _nm = _who(ctx)
    _need(ctx, _folders(), "preset.add", fid)
    pre, hid, opens = _all_presets(refresh=True), acc.hidden(ctx), acc.openable(ctx)
    have = {(i["api"], i["owner"], i["name"]) for i in _items() if i["folder_id"] == fid}
    sql, n = [], 0
    for x in body.items[:500]:
        k = (str(x.get("api") or ""), str(x.get("owner") or ""), str(x.get("name") or ""))
        if k not in pre or k in have or k in hid or not opens(k[0], k[2]):
            continue
        have.add(k)
        n += 1
        sql.append((f"INSERT INTO {T_ITEM} (ID, FOLDER_ID, API, PRESET_OWNER, PRESET_NAME, ADDED_BY, ADDED_AT)"
                    f" SELECT %s, %s, %s, %s, %s, %s, {NOW_IST}", (uuid.uuid4().hex, fid, k[0], k[1], k[2], emp)))
    if sql:
        _write(sql)
    return {"added": n}


@router.delete("/items/{iid}")
def remove_item(iid: str, ctx: Ctx = Depends(require(VIEW))):
    """Takes the link out of the folder - the preset itself stays with its owner."""
    it = _item(iid)
    _need(ctx, _folders(), "preset.remove", it["folder_id"], iid)
    _write([(f"DELETE FROM {T_TAB} WHERE ITEM_ID = %s", (iid,)), (f"DELETE FROM {T_ITEM} WHERE ID = %s", (iid,))] + acc.drop_places([iid]))
    return {"ok": True}


@router.put("/items/{iid}")
def move_item(iid: str, body: FolderEdit, ctx: Ctx = Depends(require(VIEW))):
    """Moves a filed preset to another folder where the caller may add presets."""
    folders = _folders()
    it = _item(iid)
    _need(ctx, folders, "preset.move", it["folder_id"], iid)
    if not body.parent_id:
        raise HTTPException(422, "Pick the folder to move it to.")
    _need(ctx, folders, "preset.add", body.parent_id)
    _write([(f"UPDATE {T_ITEM} SET FOLDER_ID = %s WHERE ID = %s", (body.parent_id, iid))])
    return {"ok": True}


def _item(iid):
    it = next((i for i in _items() if i["id"] == iid), None)
    if not it:
        raise HTTPException(404, "That preset is no longer in the folder.")
    return it


@router.get("/items/{iid}/tabs")
def get_tabs(iid: str, ctx: Ctx = Depends(require(VIEW))):
    """The tabs of a filed preset, its own first (the tabs editor)."""
    it = _item(iid)
    folders = _folders()
    _folder(folders, it["folder_id"])
    a = acc.Access(ctx, folders)
    a.need("view", it["folder_id"], iid)
    rows = _tabs(strict=True).get(iid, [])
    try:
        pre = _all_presets()
    except Exception:   # noqa: BLE001 - listed without the "no longer saved" check
        pre = None
    return {"id": iid, "title": it["name"], "can_edit": a.may("preset.tabs", it["folder_id"], iid), "tabs_ready": True,
            "deny": [k for k in acc.REPORT_RIGHTS if not a.may(k, it["folder_id"], iid)], "tabs": _tabs_out(it, rows, pre, _explorers())}


@router.put("/items/{iid}/tabs")
def set_tabs(iid: str, body: TabsIn, ctx: Ctx = Depends(require(VIEW))):
    """Replaces a filed preset's tabs: which presets, in what order, under what labels. Only the folder's owner."""
    emp, _nm = _who(ctx)
    it = _item(iid)
    _need(ctx, _folders(), "preset.tabs", it["folder_id"], iid)
    was = {(t["api"], t["owner"], t["name"]) for t in _tabs(strict=True).get(iid, [])}
    pre, hid, opens = _all_presets(refresh=True), acc.hidden(ctx), acc.openable(ctx)
    first = (it["api"], it["owner"], it["name"])
    seen, more = {first}, []
    for t in body.tabs:
        k = (t.api, t.owner, t.name)
        if k in seen:
            continue
        if (k not in pre or k in hid or not opens(k[0], k[2])) and k not in was:   # a tab already there may have lost its preset: it stays until taken out
            raise HTTPException(422, f"The preset “{t.name}” is no longer saved - its owner may have renamed or deleted it.")
        seen.add(k)
        more.append((" ".join(t.label.split()) or t.name[:40], k, t.sub))
    own = " ".join((body.first_label or "").split())
    rows = [("" if own == it["name"] else own, first, False)] + more
    # any number of tabs (28-Dec-2026, Nikhil: "do not set limit"): 100 to a statement, so a long list still saves quickly
    ins = f"INSERT INTO {T_TAB} (ITEM_ID, SORT_ORDER, LABEL, API, PRESET_OWNER, PRESET_NAME, IS_SUB, UPDATED_BY, UPDATED_AT)"
    one = f" SELECT %s, %s, %s, %s, %s, %s, %s, %s, {NOW_IST}"
    vals = [(iid, n, lab, *k, sub, emp) for n, (lab, k, sub) in enumerate(rows)]
    parts = [vals[i:i + 100] for i in range(0, len(vals), 100)]
    _write([("BEGIN", None), (f"DELETE FROM {T_TAB} WHERE ITEM_ID = %s", (iid,))]   # all or nothing
           + [(ins + " UNION ALL".join([one] * len(p)), tuple(v for r in p for v in r)) for p in parts] + [("COMMIT", None)])
    return {"ok": True, "tabs": len(rows)}


# ══ THE EXPLORER'S DELETE / RENAME PROMPTS (24-Nov-2026, user: "presets added in CENTRAL-REPORTS - when a preset is
# deleted from the explorer, a confirmation pop-up; think accordingly") ═══════════════════════════════════════════════
# A filed preset is a link (explorer + owner + name). Deleting the preset in its explorer used to take it out of every
# CENTRAL-REPORTS folder silently (it vanished for viewers; folder owners saw it as missing), and renaming it did the same.
# Now the explorer asks /usage first and its prompt lists the folders; after a delete it calls /unlink (takes the link out
# of the deleter's own folders; other people's folders keep it as "missing" so their owner sees what went), and after a
# rename it calls /relink, so every folder follows the new name. Only the preset's OWNER moves links to their own preset.
class LinkIn(BaseModel):
    api: str
    name: str
    new_name: str | None = None


def _path(folders, fid):
    by, names, seen = {f["id"]: f for f in folders}, [], set()
    while fid and fid in by and fid not in seen:
        seen.add(fid)
        names.append(by[fid]["name"])
        fid = by[fid]["parent_id"]
    return " › ".join(reversed(names))


def _filed(api, emp, name):
    folders = _folders()
    by = {f["id"]: f for f in folders}
    return [{"item": i["id"], "folder": i["folder_id"], "path": "CENTRAL-REPORTS › " + _path(folders, i["folder_id"]),
             "owner": by[i["folder_id"]]["owner"], "owner_name": by[i["folder_id"]]["owner_name"] or by[i["folder_id"]]["owner"],
             "mine": by[i["folder_id"]]["owner"] == emp}
            for i in _items() if i["api"] == api and i["owner"] == emp and i["name"] == name and i["folder_id"] in by]


def _filed_tabs(api, emp, name):
    """Where the caller's own preset shows as a TAB of another filed preset, in the shape of _filed."""
    hit = {iid: t for iid, rows in _tabs().items() for t in rows
           if t["n"] > 0 and (t["api"], t["owner"], t["name"]) == (api, emp, name)}
    if not hit:
        return []
    folders = _folders()
    by = {f["id"]: f for f in folders}
    return [{"item": i["id"], "folder": i["folder_id"],
             "path": "CENTRAL-REPORTS › " + _path(folders, i["folder_id"]) + f" › {i['name']} (tab {hit[i['id']]['label'] or name})",
             "owner": by[i["folder_id"]]["owner"], "owner_name": by[i["folder_id"]]["owner_name"] or by[i["folder_id"]]["owner"],
             "mine": by[i["folder_id"]]["owner"] == emp}
            for i in _items() if i["id"] in hit and i["folder_id"] in by]


@router.get("/usage")
def usage(api: str, name: str, ctx: Ctx = Depends(require(VIEW))):
    """Where the caller's OWN preset `name` of explorer `api` is filed in CENTRAL-REPORTS."""
    emp, _nm = _who(ctx)
    from . import report_presets   # 18-Dec-2026: + where it is published in the Report library's Static reports
    return {"filed": _filed(api, emp, name) + _filed_tabs(api, emp, name) + report_presets.usage(api, emp, name, ctx)}


@router.post("/relink")
def relink(body: LinkIn, ctx: Ctx = Depends(require(VIEW))):
    """After the owner renamed their preset: every folder's link follows the new name."""
    emp, _nm = _who(ctx)
    new = (body.new_name or "").strip()
    if not new:
        raise HTTPException(422, "The new name is missing.")
    n = len(_filed(body.api, emp, body.name)) + len(_filed_tabs(body.api, emp, body.name))
    if n:
        _write([(f"UPDATE {t} SET PRESET_NAME = %s WHERE API = %s AND PRESET_OWNER = %s AND PRESET_NAME = %s",
                 (new, body.api, emp, body.name)) for t in (T_ITEM, T_TAB)])
        _PC["val"] = None
    from . import report_presets   # 18-Dec-2026: the Report library's published copies follow the new name too
    n += report_presets.relink(body.api, emp, body.name, new)
    _PC["val"] = None
    return {"relinked": n}


@router.post("/unlink")
def unlink(body: LinkIn, ctx: Ctx = Depends(require(VIEW))):
    """After the owner deleted their preset: its link leaves the owner's own folders; folders of other people keep it as
    "missing" (shown to that folder's owner only) so they can see what went and tidy up."""
    emp, _nm = _who(ctx)
    f = _filed(body.api, emp, body.name)
    ft = _filed_tabs(body.api, emp, body.name)
    mine = [x["item"] for x in f if x["mine"]]
    mine_t = [x["item"] for x in ft if x["mine"]]
    if mine or mine_t:
        _write([(f"DELETE FROM {t} WHERE {c} = %s", (i,)) for i in mine for t, c in ((T_TAB, "ITEM_ID"), (T_ITEM, "ID"))]
               + [(f"DELETE FROM {T_TAB} WHERE ITEM_ID = %s AND SORT_ORDER > 0 AND API = %s AND PRESET_OWNER = %s AND PRESET_NAME = %s",
                   (i, body.api, emp, body.name)) for i in mine_t])
    _PC["val"] = None
    from . import report_presets   # 18-Dec-2026: + the Report library folders the deleter published it in
    rl_before = report_presets.usage(body.api, emp, body.name, ctx)
    rl_kept = report_presets.unlink(body.api, emp, body.name, ctx)
    return {"removed": len(mine) + len(mine_t) + len(rl_before) - len(rl_kept),
            "kept_missing": [{"path": x["path"], "owner_name": x["owner_name"]} for x in f + ft if not x["mine"]] + rl_kept}
