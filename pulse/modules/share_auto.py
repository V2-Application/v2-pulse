"""Share files -> V2Pulse masters, automatically (15-Dec-2026).

The Project and Project Planning share files are copied to Snowflake (BRONZE.DEPT_DASHBOARD_RAW). Their reports were built
once, on 12-Nov-2026, so every file added later got its folder in the Project library but no report. Snowflake now builds a
view for every new share sheet each hour (snowflake/admin-hierarchy/10_share_auto_views.sql, registry
V2RETAIL.PULSE.SHARE_AUTO_SHEET). This job files each of those views as a master in the Project tree, under the same folder
path as on the share (Project Planning files under 06-PLANNING), creating missing folders.

No duplicates: a view that already has a master is skipped, and so is a sheet whose title already sits in its folder.
Masters added here are ordinary masters afterwards: admins can rename, move or retire them, and this job leaves them alone.
"""
import json
import logging
import re
import uuid

from .. import db
from ..data import gateway
from . import masters
from . import masters_catalog as cat
from .reports import _create_folder

log = logging.getLogger("pulse")

TREE = "custom:project"
SECTION = "reports"
ROOTS = {"PROJECT": [], "PROJECT PLANNING": ["06-PLANNING"]}
CODE_PREFIX = {"PROJECT": "prja", "PROJECT PLANNING": "plna"}
OWNER_DEPT = "IT_ADMIN"   # Project people sit here (sync/hr.py); others see a sheet only via the Project folder it is filed in
NO_FOLDER = "SHARE FILES"          # a file kept directly in the share root
MAX_PER_RUN = 500
REFRESH_NOTE = "From the Project share (copied 10:00 / 18:30 IST); new sheets appear within the hour."
REGISTRY_SQL = ("select sheet_id, dept, rel_file, file_name, sheet_name, view_name, data_rows"
                " from V2RETAIL.PULSE.SHARE_AUTO_SHEET where result = 'created' order by dept, rel_file, sheet_name")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def file_stem(file_name: str) -> str:
    return re.sub(r"\.[^.]+$", "", str(file_name or "")).strip()


def master_code(dept: str, file_name: str, sheet: str, sheet_id: str) -> str:
    """Unique and stable: 10 characters of the sheet id keep same-named files in different folders apart (max 59 chars)."""
    parts = [CODE_PREFIX[dept], slug(file_stem(file_name))[:26].strip("-"), slug(sheet)[:16].strip("-"), sheet_id[:10].lower()]
    return "-".join(p for p in parts if p)


def title(file_name: str, sheet: str) -> str:
    """Same form as the reports built on 12-Nov ("PROJECT TRACKER - Sheet1"), so the folder duplicate check matches them."""
    return ("%s - %s" % (file_stem(file_name), str(sheet or "").strip()))[:120]


def folder_path(dept: str, rel_file: str) -> list[str]:
    """Share folders of the file (the file name itself dropped), under the department's root in the Project tree."""
    parts = [p.strip() for p in str(rel_file or "").split("\\") if p.strip()]
    return ROOTS[dept] + (parts[:-1] or [NO_FOLDER])


def columns_for(meta_cols: list[dict]) -> list[dict]:
    """Master columns from information_schema rows (same shape as masters.profile builds)."""
    out = []
    for r in meta_cols:
        typ = masters.TYPE_MAP.get((r["data_type"] or "").upper(), "text")
        out.append({"name": r["column_name"], "label": cat.label(r["column_name"]), "type": typ, "key": False,
                    "searchable": typ == "text", "filterable": True, "hidden": False})
    return out


def _registry() -> list[dict]:
    rows, _ = (masters.EXECUTOR or gateway._execute)(REGISTRY_SQL, {}, 100000, "share-auto")
    return rows


def _folder(cur, path: list[str]) -> dict:
    parent = None
    for name in path:
        cur.execute("select * from nav.folder where section = %s and tree = %s and parent_id is not distinct from %s"
                    " and lower(name) = lower(%s) and not is_archived", (SECTION, TREE, parent["id"] if parent else None, name))
        parent = cur.fetchone() or _create_folder(cur, TREE, parent, name, None, SECTION)
    return parent


def _title_in_folder(cur, folder_id, name: str) -> bool:
    cur.execute("select 1 from nav.item i left join mst.master m on m.id = i.master_id left join rpt.report r on r.id = i.report_id"
                " where i.folder_id = %s and lower(trim(coalesce(i.title, m.name, r.name, ''))) = lower(trim(%s))",
                (folder_id, name))
    return cur.fetchone() is not None


def add_one(cur, row: dict, cols: list[dict]) -> str:
    """File one registry row; returns what happened: 'added' or 'in_folder' (already there, nothing done)."""
    name = title(row["file_name"], row["sheet_name"])
    folder = _folder(cur, folder_path(row["dept"], row["rel_file"]))
    if _title_in_folder(cur, folder["id"], name):
        return "in_folder"
    desc = ('%s share file "%s", sheet "%s" (%s). Added automatically.'
            % (row["dept"].title(), row["file_name"], row["sheet_name"], row["rel_file"]))[:1000]
    cur.execute("insert into mst.master (code, name, description, layer, owner_dept, source_object, columns, default_sort, refresh_note, tags,"
                " cache_seconds, row_count, profiled_at) values (%s,%s,%s,'department',%s,%s,%s,'ROW_NO',%s,%s,900,%s,now())"
                " on conflict (code) do nothing returning id",
                (master_code(row["dept"], row["file_name"], row["sheet_name"], row["sheet_id"]), name, desc, OWNER_DEPT, row["view_name"],
                 json.dumps(cols), REFRESH_NOTE, [row["dept"], "manual", "excel", "share-auto"], row.get("data_rows")))
    made = cur.fetchone()
    if not made:   # the code is taken by another master: leave both alone, but say so
        log.warning("share_auto: master code taken, %s not filed", row["view_name"])
        return "in_folder"
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (folder["id"],))
    cur.execute("insert into nav.item (id, folder_id, kind, master_id, sort_order) values (%s,%s,'master',%s,%s)",
                (uuid.uuid4(), folder["id"], made["id"], cur.fetchone()["n"]))
    return "added"


def pending(rows: list[dict], have: set, tree_ok: bool) -> list[dict]:
    """Registry rows whose view has no master yet (one master per view, whatever its code or folder)."""
    if not tree_ok:
        return []
    return [r for r in rows if r.get("view_name") and r["view_name"] not in have and r.get("dept") in ROOTS]


def _have(views: list[str]) -> tuple[set, bool]:
    with db.tx() as cur:
        cur.execute("select source_object from mst.master where source_object = any(%s)", (views,))
        have = {r["source_object"] for r in cur.fetchall()}
        cur.execute("select 1 from nav.folder where tree = %s and section = %s limit 1", (TREE, SECTION))
        return have, cur.fetchone() is not None


def tick() -> dict:
    """Worker job share_auto_sync: file new share views as masters, each sheet in its own transaction."""
    rows = _registry()
    todo = pending(rows, *_have([r["view_name"] for r in rows if r.get("view_name")]))
    out = {"added": 0, "in_folder": 0, "failed": 0, "left": 0}
    if not todo:
        return out
    meta, _ = masters._bulk_meta([{"source_object": r["view_name"]} for r in todo], masters.EXECUTOR)
    if meta is None:   # Snowflake column lookup failed: add nothing (no column-less masters); next hour tries again
        return dict(out, failed=len(todo), error="column lookup failed")
    # The cap counts added masters only: sheets already in their folder are cheap checks and must not crowd out new ones.
    for i, r in enumerate(todo):
        if out["added"] >= MAX_PER_RUN:
            out["left"] = len(todo) - i
            break
        cols = columns_for(meta.get(tuple(r["view_name"].split(".")[1:]), []))
        if not cols:   # view not visible to the column lookup yet: never file a master without columns
            out["failed"] += 1
            log.warning("share_auto: no columns for %s", r["view_name"])
            continue
        try:
            with db.tx() as cur:
                out[add_one(cur, r, cols)] += 1
        except Exception:  # noqa: BLE001 - one bad sheet never stops the others; it is tried again next hour
            out["failed"] += 1
            log.exception("share_auto: %s", r.get("view_name"))
    return out
