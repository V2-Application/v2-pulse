"""Keep library folders that people archived or moved from coming back at every start (15-Dec-2026).

User report: "In retail operations folder. Folders are not getting archived. They are reappearing". About twenty start-up seeds
(ro_subjects, retailops_nav, karma_*, gapstatus, annualplan ...) look their folder up BY NAME at a fixed place and, when it is not
there (because someone archived it or moved it into another folder), create a fresh copy. ro_subjects alone re-creates all 39
Retail Operations subject folders at the top. Every deploy restarts the service, so archived / moved folders reappeared.

This runs LAST at start-up (seed.run) and undoes exactly those copies. Only folders a seed made are looked at (updated_by is
null: folders made, moved or renamed in the library carry the user). Such a folder F is a re-created copy when, BEFORE F was made,
  1. someone moved a folder with the same name AWAY from F's place (audit log reports.folder.move, from_parent = F's parent) and
     that folder is still live -> F's reports and sub-folders are merged into it (no duplicates), F is deleted; or
  2. a folder with the same name at F's place was ARCHIVED by a person (updated_by set: the library's archive records who did it; seeds such as sopchk
     that retire / merge folders archive them without a user, and those are not counted) -> F's reports go back into that archived folder and its sub-folders
     under it (archived too), F is deleted.
Folders that were there before the move / archive, or that someone moved back, are never touched. Nothing a user filed is lost,
nothing piles up from restart to restart.
Each seed's own reports therefore end up in the folder where people put that folder, and archived folders stay archived."""
import logging

log = logging.getLogger("pulse")

# Trees whose folders a start-up step lays out from code: that step decides every folder there and deletes the ones not in its
# layout, so a namesake archived earlier must not undo it. dept:RETAIL_OPS = ro_layout.py (15 COMMANDANT layout, PR #108;
# 15-Dec-2026 its RETAIL OPS DASHBOARD folder was folded into an archived namesake by this step - fixed here).
CODE_LAYOUT_TREES = ("dept:RETAIL_OPS",)


def _candidates(cur):
    """Live folders a seed made (updated_by is null), deepest first: a copy inside a copy is folded before its parent."""
    # only those with some evidence (an archived namesake at their place, or a library move away from their place), so a start
    # does not run two lookups for each of the thousands of seeded folders
    cur.execute("""
        select f.id, f.tree, f.section, f.parent_id, f.name, f.path, f.created_at from nav.folder f
         where not f.is_archived and f.updated_by is null and not (f.tree = any(%s))
           and (exists (select 1 from nav.folder a where a.is_archived and a.updated_by is not null and a.tree = f.tree and a.section = f.section
                         and a.parent_id is not distinct from f.parent_id and lower(a.name) = lower(f.name) and a.updated_at < f.created_at)
                or exists (select 1 from audit.event e where e.action = f.section || '.folder.move' and e.outcome = 'ok'
                            and coalesce(e.details->>'from_parent', '') = coalesce(f.parent_id::text, '') and e.ts < f.created_at))
         order by length(f.path) desc""", (list(CODE_LAYOUT_TREES),))
    return cur.fetchall()


def _moved_away(cur, f):
    """The live folder with f's name that someone MOVED away from f's place (library audit log), before f was made."""
    cur.execute("""
        select m.id, m.path from nav.folder m
          join audit.event e on e.object_type = 'folder' and e.object_id = m.id::text and e.action = %s and e.outcome = 'ok'
         where not m.is_archived and m.id <> %s and m.tree = %s and m.section = %s and lower(m.name) = lower(%s)
           and m.path not like %s and (m.parent_id is distinct from %s)
           and coalesce(e.details->>'from_parent', '') = coalesce(%s::text, '') and e.ts < %s
         order by e.ts desc limit 1""",
                (f["section"] + ".folder.move", f["id"], f["tree"], f["section"], f["name"], f["path"] + "%",
                 f["parent_id"], f["parent_id"], f["created_at"]))
    return cur.fetchone()


def _archived_sibling(cur, f):
    """An archived folder with f's name at f's place, archived before f was made."""
    cur.execute("""
        select id, path from nav.folder
         where is_archived and updated_by is not null and tree = %s and section = %s and parent_id is not distinct from %s
           and lower(name) = lower(%s)
           and updated_at < %s
         order by updated_at desc limit 1""", (f["tree"], f["section"], f["parent_id"], f["name"], f["created_at"]))
    return cur.fetchone()


def _repath(cur, f, dst, archived):
    new = "%s%s/" % (dst["path"], f["id"])
    cur.execute("update nav.folder set parent_id = %s, updated_at = now() where id = %s", (dst["id"], f["id"]))
    cur.execute("update nav.folder set path = %s || substr(path, length(%s) + 1)" + (", is_archived = true" if archived else "") +
                " where path like %s", (new, f["path"], f["path"] + "%"))


def _fold(cur, src, dst, archived):
    """src's items and sub-folders into dst (items already in dst are not doubled), then src is deleted."""
    cur.execute("""
        update nav.item i set folder_id = %s
         where folder_id = %s and not exists (select 1 from nav.item j where j.folder_id = %s
               and j.kind = i.kind and j.report_id is not distinct from i.report_id and j.portal_id is not distinct from i.portal_id
               and j.master_id is not distinct from i.master_id and j.url is not distinct from i.url)""", (dst["id"], src["id"], dst["id"]))
    moved = cur.rowcount
    cur.execute("select id, name, path from nav.folder where parent_id = %s", (src["id"],))
    for k in cur.fetchall():
        cur.execute("select id, path from nav.folder where parent_id = %s and lower(name) = lower(%s) and is_archived = %s"
                    " order by updated_at desc limit 1", (dst["id"], k["name"], archived))
        same = cur.fetchone()
        if same:
            moved += _fold(cur, k, same, archived)
        else:
            _repath(cur, k, dst, archived)
    cur.execute("delete from nav.folder where id = %s", (src["id"],))
    return moved


def run(cur):
    done = []
    for f in _candidates(cur):
        cur.execute("select 1 from nav.folder where id = %s and not is_archived", (f["id"],))
        if not cur.fetchone():   # already folded together with a parent copy
            continue
        moved = _moved_away(cur, f)
        if moved:
            n = _fold(cur, f, moved, False)
            done.append("%s %s -> moved folder (%d items)" % (f["tree"], f["name"], n))
            continue
        arch = _archived_sibling(cur, f)
        if arch:
            n = _fold(cur, f, arch, True)
            done.append("%s %s -> stays archived (%d items)" % (f["tree"], f["name"], n))
    if done:
        log.info("seed_tidy: %d re-created folder(s) folded back: %s", len(done), "; ".join(done))
    return done
