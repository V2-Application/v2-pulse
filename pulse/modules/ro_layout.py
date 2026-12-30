"""Retail Operations tab (/reports?tree=dept:RETAIL_OPS): the folder layout of RETAIL 15 COMMANDANT NAVIGATION REPORT
(T2 15 COMMANDENT FINAL REPORT.xlsx, 15-Dec-2026), in the B&M way: the main dashboard on top, every report in a folder of related
reports, anything that fits no folder in OTHER.

Runs at the end of every start (seed.run), after every pack has filed its reports.
- ONCE per database (recorded in nav.import, source_text MARKER): every item of the tree goes into its LAYOUT folder by report code
  (first matching folder wins, so each report is listed once), an item that matches nothing into OTHER, and the folders not in LAYOUT
  are deleted once empty. A database that already has the layout's top folders is adopted as it is.
- Every start after that (16-Dec-2026, user: "are you again change folder structure auto"): nothing is moved. Only the folders a
  start-up seed re-creates outside the layout (a pack looks its old folder up by name and makes it again; production's older code
  re-makes the old subject folders) are cleared: items already in the tree are dropped, a new report goes to its LAYOUT folder or
  OTHER, the copy is deleted. Folders and items made or moved by users in the library are never touched.

LAYOUT: (folder, patterns, sub-folders). A pattern is a report code (SQL LIKE), 'url:<link>' for a link item, '!<code>' to exclude.
A new Retail Ops report goes into OTHER until its code is added to a folder here."""
import json
import logging
import uuid

TREE = "dept:RETAIL_OPS"
OTHER = "OTHER"

F = lambda name, pats=(), kids=(): (name, list(pats), list(kids))   # noqa: E731

LAYOUT = [
    F("RETAIL OPS DASHBOARD", ["url:/retail-ops-dashboard", "RETAIL_HEAD_DASHBOARD", "url:/retail-ops-nav"], [
        # 17-Dec-2026: the dashboard cards that had no report, as reports (rocards.py: HO territory / zone / cluster wise + store wise)
        F("CARD REPORTS", kids=[F(n, ["rocard-%s-%%" % c]) for c, n in (
            ("cart", "TOTAL SALE · C-ART"), ("stock0017", "0017 STOCK"), ("stock0006", "0006 STOCK"), ("v01", "V01 > 1 DAY'S"),
            ("prd0005", "0005 HU MADE VS DISPATCHED"), ("v02", "V02 STOCK"), ("v01prod", "V01 TO 0001 TRANSFER"), ("grtbgt", "GRT BGT VS ACT"),
            ("score", "SCORE CARD"), ("mgrsc", "CM - ZM SCORECARD STATUS"))]),
    ]),
    F("HO", kids=[
        F("COMMANDANT NAVIGATION REPORT", ["cmdnav-%"]),   # T1 / T2 navigation sheets (cmdnav.py), 28-Dec-2026
        F("ABP (ANNUAL BUSINESS PLAN)", kids=[
            F("ANNUAL SALES PLAN", ["annplan-%"]),
            F("ANNUAL RENT PLAN", ["rentplan-%"]),
            F("ANNUAL MANPOWER COST", ["mancost-%"]),
            F("ANNUAL POWER AND FUEL PLAN", ["powerfuel-%"]),
            F("ANNUAL TRAVEL PLAN", ["travelplan-%"]),
        ]),
        F("RETAIL PLANNING"),
        F("MASTERS", kids=[
            F("ARTICLE MASTER", ["artmst-%"]),
            F("PLANNOGRAM MASTER", ["plng-%"]),
            F("ESIC MASTER", ["esic-%"]),
            F("FESTIVAL MASTER", ["lysp-%"]),
            F("SEAT MASTER", ["seat-%"]),
            F("SIS RATE MASTER", ["sis-%"]),
            F("UAN MASTER", ["uan-%"]),
            # 21-Dec-2026 STAFF DRESS (rocards / sdressx "rocard-sdress", filed by the pack itself: HO territory / zone / cluster wise + store
            # wise, the store sheet also linked in STORE > ST-HR-OPS); 23-Dec-2026 (user): moved from HO into MASTERS
            F("STAFF DRESS", ["rocard-sdress-%"]),
        ]),
        F("T-CODE", ["cmdtcode-%"]),
        F("MAKER/CHECKER", ["navsheet-makerchecker"]),
        F("PROJECT TRACKER", ["rprj-%", "navsheet-project", "navsheet-project-dashboard"]),
        F("ISSUE TRACKER", ["riss-%"], [
            F("MERCHANDISE ISSUES", ["miss-ho"]),   # Karma All Issues of B&M SUPPORT (miss.py), 23-Dec-2026
            F("BARCODE ISSUE", ["bci-%"]),   # retail app Barcode Issue: NBC / WBC / BILLING (bci.py); 23-Dec-2026 (user): from REPORT FORMAT
        ]),
        F("TASK TRACKER", ["rtsk-%"]),
        F("RESOLUTION TRACKER"),
        F("SOP", ["karma-sop-summary", "karma-sop-dashboard"], [
            F("SOP CHECKLIST", ["karma-sop-detail", "sopchk-%", "!sopchk-gap-%"]),
        ]),
        F("YES/NO", ["yn-all-%", "navsheet-yesno", "navsheet-yesno-old", "navsheet-plan-dashboard"], [
            F("SM YES NO", ["karma-sm-%", "yn-sm-%"]),
            F("ASM YES NO", ["karma-asm-%", "yn-asm-%"]),
            F("FM YES NO", ["karma-fm-%", "yn-fm-%"]),
            F("LOBM YES NO", ["karma-lobm-%", "yn-lobm-%"]),
            F("EMP WISE YN", ["eyn-%", "!eyn-gap-%"]),
        ]),
        F("REPORT FORMAT", ["navsheet-reports"], [
            F("L-ART TAGGING", ["lart-%", "!lart-gap-%"]),
            F("VV ARTICLE", ["vvx-%", "!vvx-gap-%"]),
            F("VV MAJ CAT", ["vvm-%", "!vvm-gap-%"]),
            F("PRODUCTIVITY REPORT", ["prodx-%"]),
            F("RXL", ["rxlgap-%", "rxlgm-%", "rxlpsf-%", "rxlgdg-%"]),   # RXL exception reports (rxlr.py), 22-Dec-2026
            F("DISCOUNT TABLE", ["dti-%"]),   # retail app Karma DISCOUNT TABLE IMPLEMENTATION group-wise report (dti.py), 24-Dec-2026
        ]),
        F("GAP REPORTS", ["gapstatus-%", "navsheet-gaprpt"], [
            F("SOP CHECKLIST", ["sopchk-gap-%"]),
            F("YES NO", ["yn-gap-%"]),
            F("GND TRACKER", ["gnd-gap-%"]),
            F("L-ART TAGGING", ["lart-gap-%"]),
            F("VV ARTICLE", ["vvx-gap-%"]),
            F("VV MAJ CAT", ["vvm-gap-%"]),
            F("EMP WISE YN", ["eyn-gap-%"]),
            F("HR DASHBOARD", ["hrd-gap-%"]),
        ]),
        F("RETAIL HIERARCHY-STRUCTURE", ["navsheet-departments"]),
        F("REVIEW SCORE CARD"),
        F("CM VISIT", ["rocard-cmv-%"]),   # CM VISIT STORE (rocards "cmv", Karma CM VISIT CHECKLIST DAY 1 / 2): HO wise + store wise, 24-Dec-2026
        F("STORE REVIVAL"),
        F("DE GROWTH STORES", ["gdg-%"]),   # GROWTH & DE-GROWTH (gdg.py), 21-Dec-2026
        F("STORE VISIT"), F("EBIDTA", ["ebidta-%"]),   # EBIDTA (ebidta.py), 30-Dec-2026; 28-Dec-2026: in the T1 / T2 commandant sheets, empty for now (cmdnav.NEW_FOLDERS)
    ]),
    F("STORE", kids=[
        F("ST-NAVIGATION", ["navsheet-store-nav"]),
        F("ST-FLR-OPS (0001)"),
        F("ST-DC-OPS (0002)"),
        F("ST CASH-OPS"),
        F("ST-SECURITY-OPS"),
        F("ST-ADMIN-OPS"),
        F("ST-HR-OPS", ["hrd-%", "!hrd-gap-%"]),
        F("ST-INVENTORY-OPS"),
        F("ST-VISIT PLAN"),   # 28-Dec-2026, empty for now
        F("ISSUE TRACKER", ["miss-store"]),   # MERCHANDISE ISSUES store wise (miss.py), 23-Dec-2026
    ]),
    F("FUNCTION", kids=[
        F("INVENTORY"), F("ADMIN"),
        F("AUDIT", kids=[F("CCTV REPORTS"), F("CCTV GAP REPORTS")]),
        F("FINANCE", ["ro-fbcj-entry-gap%"]), F("SCM"), F("IT"), F("MRKT"), F("B&M"), F("REFURBISHMENT TRACKER"), F("HUB-OPS"),
        F("BAY WISE VIDEO REVIEW"), F("C ART REPORT REVIEW"), F("ALLOCATION REPORT REVIEW"), F("GRT"), F("BOOK FOLD"), F("DPN"),
        F("GND TRACKER", ["gnd-%", "!gnd-gap-%"]),
    ]),
    F("NAVIGATION", kids=[
        *[F("ZONE-%d NAVIGATION REPORT" % z) for z in range(1, 13)],   # 28-Dec-2026: + 1-6 (T1)
        F("ZONE NAVIGATION REPORT"), F("CLUSTER NAVIGATION REPORT"),   # 28-Dec-2026 (T2), empty for now
        F("ALL RETAIL OPS NAVIGATION", ["navsheet-navigation", "navsheet-abp", "navsheet-masters"]),
    ]),
    F("DASHBOARD", kids=[
        F("ZM OPS DASHBOARD", ["navsheet-zm-ops"]),
        F("T2 OPS DASHBOARD", ["navsheet-rm-ops"]),
        F("CM OPS DASHBOARD", ["navsheet-cm-ops"]),
        F("STORE DASHBOARD NAVIGATION", ["navsheet-store-dash"]),
        F("OPS Dashboard RPT", ["opsd-%"]),
    ]),
    F(OTHER),
]


def _like(pat, s):
    """SQL LIKE with % only (the codes here use no _ wildcard meaning)."""
    if s is None:
        return False
    parts = pat.lower().split("%")
    s = s.lower()
    if len(parts) == 1:
        return s == parts[0]
    if not s.startswith(parts[0]) or not s.endswith(parts[-1]) or len(s) < len(parts[0]) + len(parts[-1]):
        return False
    pos, end = len(parts[0]), len(s) - len(parts[-1])
    for p in parts[1:-1]:
        i = s.find(p, pos, end)
        if i < 0:
            return False
        pos = i + len(p)
    return True


def _matches(pats, code, url):
    """Index of the first include pattern that matches (its position orders the items in the folder), or None."""
    for p in pats:
        if p.startswith("!") and _like(p[1:], code):
            return None
    for n, p in enumerate(pats):
        if p.startswith("!"):
            continue
        if p.startswith("url:"):
            if url and url == p[4:]:
                return n
        elif _like(p, code):
            return n
    return None


def _ensure(cur, parent, name, order):
    """The live folder `name` under parent (None = top), created when missing; sort order set."""
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and not is_archived and lower(name) = lower(%s)"
                " and parent_id is not distinct from %s order by created_at limit 1", (TREE, name, parent and parent["id"]))
    f = cur.fetchone()
    if f:
        cur.execute("update nav.folder set sort_order = %s where id = %s and sort_order <> %s", (order, f["id"], order))
        return f
    fid = uuid.uuid4()
    path = "%s%s/" % (parent["path"] if parent else "/", fid)
    cur.execute("insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order) values (%s,%s,'reports',%s,%s,'',%s,%s)"
                " returning id, path", (fid, TREE, parent and parent["id"], name, path, order))
    return cur.fetchone()


def _build(cur, nodes, parent, out):
    """Create / find every LAYOUT folder; out gets (folder, patterns) in matching order (depth first, as listed)."""
    for n, (name, pats, kids) in enumerate(nodes):
        f = _ensure(cur, parent, name, (n + 1) * 10 if parent or n else 0)
        out.append((f, pats))
        _build(cur, kids, f, out)


MARKER = "ro_layout: 15 COMMANDANT layout v1"   # nav.import.source_text of the one time the layout was applied
TOPS = [name for name, _, _ in LAYOUT]


def seed(cur, rid=None):
    """Apply LAYOUT once (recorded in nav.import), then only tidy up after the start-up seeds. Users' own changes are kept."""
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = 'RETAIL_OPS'")
    if not cur.fetchone():
        return
    cur.execute("select pg_advisory_xact_lock(7140210)")
    cur.execute("select applied_at from nav.import where tree = %s and source_text = %s order by applied_at limit 1", (TREE, MARKER))
    m = cur.fetchone()
    if m:
        _tidy(cur, m["applied_at"])
        _link_rp(cur)
        _link_store(cur)
        return
    # A database where the layout is already in place (the 15-Dec start-up version applied it at every start) is adopted as it is.
    cur.execute("select count(*) n from nav.folder where tree = %s and section = 'reports' and parent_id is null and not is_archived"
                " and upper(name) = any(%s)", (TREE, [t.upper() for t in TOPS]))
    adopted = cur.fetchone()["n"] == len(TOPS)
    summary = {"adopted": True} if adopted else _apply(cur)
    cur.execute("insert into nav.import (tree, mode, source_text, summary) values (%s, 'replace', %s, %s::jsonb)",
                (TREE, MARKER, json.dumps(summary)))
    if adopted:
        _tidy(cur, None)   # any folder a seed re-made outside the layout before this start
    _link_rp(cur)
    _link_store(cur)


# 23-Dec-2026 (user): folders moved to another place of the tree, as they are (their reports, sub-folders and ids kept). Run at the start
# of seed.run, before the packs file their reports, so a pack finds its folder at the new place and never makes a second one.
# (folder path, new parent path)
MOVES = [
    (["HO", "REPORT FORMAT", "BARCODE ISSUE"], ["HO", "ISSUE TRACKER"]),
    (["HO", "STAFF DRESS"], ["HO", "MASTERS"]),
]


def move_folders(cur):
    """MOVES, idempotent: nothing at the old place = done. When the new place already has a folder of that name (a start-up with the
    new code made it first), the old folder's items not already there go into it, then the old folder is deleted once empty."""
    for src_path, dst_parent in MOVES:
        src, dst = _at(cur, src_path), _at(cur, dst_parent)
        if not src or not dst:
            continue
        cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and not is_archived and parent_id = %s"
                    " and lower(name) = lower(%s) order by created_at limit 1", (TREE, dst["id"], src_path[-1]))
        there = cur.fetchone()
        if not there:
            new = "%s%s/" % (dst["path"], src["id"])
            cur.execute("update nav.folder set parent_id = %s, sort_order = (select coalesce(max(sort_order), 0) + 10 from nav.folder"
                        " where parent_id = %s) where id = %s", (dst["id"], dst["id"], src["id"]))
            cur.execute("update nav.folder set path = %s || substr(path, %s) where tree = %s and path like %s || '%%'",
                        (new, len(src["path"]) + 1, TREE, src["path"]))
            logging.getLogger("pulse").info("Retail Ops: moved folder %s under %s", " > ".join(src_path), " > ".join(dst_parent))
            continue
        cur.execute("update nav.item i set folder_id = %s where i.folder_id = %s and not exists (select 1 from nav.item j where"
                    " j.folder_id = %s and j.kind = i.kind and j.report_id is not distinct from i.report_id and j.url is not distinct from i.url)",
                    (there["id"], src["id"], there["id"]))
        cur.execute("delete from nav.item where folder_id = %s", (src["id"],))
        cur.execute("delete from nav.folder f where f.id = %s and not exists (select 1 from nav.folder g where g.parent_id = f.id)", (src["id"],))


RP_TREE = "custom:retailplanning"   # the Retail Planning department (rp_dept.py)
RP_PLACE = ["HO", "RETAIL PLANNING"]


def _at(cur, names):
    f = None
    for n in names:
        cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and not is_archived and lower(name) = lower(%s)"
                    " and parent_id is not distinct from %s order by created_at limit 1", (TREE, n, f and f["id"]))
        f = cur.fetchone()
        if not f:
            return None
    return f


def _link_rp(cur):
    """HO > RETAIL PLANNING lists the Retail Planning department's reports (user, 15-Dec-2026), under the same folder path as there
    (e.g. PLANNING > ST FLR FIX DETAILS). Retail Planning itself is only read. Kept in step at every start: a report added there shows
    up here, one taken out there goes here. Items and folders a user made here (updated_by set) are left alone."""
    rp = _at(cur, RP_PLACE)
    if not rp:
        return
    cur.execute("select id, parent_id, name, sort_order from nav.folder where tree = %s and section = 'reports' and not is_archived", (RP_TREE,))
    src = {str(f["id"]): f for f in cur.fetchall()}

    def names(fid):
        out = []
        while fid and str(fid) in src:
            out.insert(0, src[str(fid)])
            fid = src[str(fid)]["parent_id"]
        return out if (not fid) else None   # None: under an archived folder

    cur.execute("select i.folder_id, i.kind, i.report_id, i.portal_id, i.url, i.title, i.sort_order from nav.item i"
                " join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports' and not f.is_archived"
                " order by i.sort_order, i.created_at", (RP_TREE,))
    want = set()
    for it in cur.fetchall():
        chain = names(it["folder_id"])
        if not chain:
            continue
        dst = rp
        for f in chain:   # the same folder path under HO > RETAIL PLANNING
            cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and not is_archived and lower(name) = lower(%s)"
                        " and parent_id = %s order by created_at limit 1", (TREE, f["name"], dst["id"]))
            g = cur.fetchone()
            if not g:
                gid = uuid.uuid4()
                cur.execute("insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order) values"
                            " (%s,%s,'reports',%s,%s,'',%s,%s) returning id, path", (gid, TREE, dst["id"], f["name"], "%s%s/" % (dst["path"], gid), f["sort_order"]))
                g = cur.fetchone()
            dst = g
        key = (str(dst["id"]), it["kind"], it["report_id"], it["portal_id"], it["url"])
        want.add(key)
        cur.execute("select 1 from nav.item where folder_id = %s and kind = %s and report_id is not distinct from %s"
                    " and portal_id is not distinct from %s and url is not distinct from %s", (dst["id"],) + key[1:])
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, portal_id, url, title, sort_order) values (%s,%s,%s,%s,%s,%s,%s)",
                        (dst["id"], it["kind"], it["report_id"], it["portal_id"], it["url"], it["title"], it["sort_order"]))
    # what is no longer in Retail Planning: the linked items (not a user's) and then the empty linked folders
    cur.execute("select i.id, i.folder_id, i.kind, i.report_id, i.portal_id, i.url from nav.item i join nav.folder f on f.id = i.folder_id"
                " where f.path like %s || '%%' and not f.is_archived and i.updated_by is null", (rp["path"],))
    for it in cur.fetchall():
        if (str(it["folder_id"]), it["kind"], it["report_id"], it["portal_id"], it["url"]) not in want:
            cur.execute("delete from nav.item where id = %s", (it["id"],))
    cur.execute("delete from nav.folder f where f.path like %s || '%%' and f.id <> %s and f.updated_by is null and not f.is_archived"
                " and not exists (select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.path like f.path || '%%')"
                " and not exists (select 1 from nav.folder g where g.path like f.path || '%%' and g.updated_by is not null)",
                (rp["path"], rp["id"]))


# 18-Dec-2026 (user, "reports for the STORE folders from the HO folders, store level"): each STORE sub-folder also lists the store-wise
# reports that belong to that store function - a second link, the report stays in its HO / FUNCTION / DASHBOARD folder too.
# Cash and security come from the Audit department's catalog (no Territory / Zone filter there: not a Retail Ops pack).
STORE_LINKS = {
    "ST-FLR-OPS (0001)": ["sopchk-store", "sopchk-st-opening", "sopchk-st-closing", "sopchk-sm-floor", "sopchk-asm-floor",
                          "yn-sm-store", "yn-asm-store", "yn-fm-store", "yn-lobm-store", "gnd-store", "gnd-ssn", "lart-store",
                          "vvx-st", "vvm-st", "stfx-st", "stfx-flr", "rocard-cart-store"],
    "ST-DC-OPS (0002)": ["opsd-dc", "prodx-main", "rocard-v01-store", "rocard-v01prod-store", "rocard-prd0005-store", "rocard-grtbgt-store"],
    "ST CASH-OPS": ["opsd-finance", "audx-cse-site", "audx-cse-cashier", "bankshort-store-wise"],
    "ST-SECURITY-OPS": ["cctvx-store", "cctvx-stloc", "cctvx-gap-cgrade", "cctvx-yellow"],
    "ST-ADMIN-OPS": ["opsd-admin", "iadm-st", "riss-store", "opsd-d-closing", "rocard-score-store"],
    "ST-INVENTORY-OPS": ["rocard-stock0017-store", "rocard-stock0006-store", "rocard-v02-store"],
    "ST-HR-OPS": ["eyn-st", "eyn-emp", "rocard-sdress-store"],
}
STORE_TOP = "STORE"


def _link_store(cur):
    """STORE_LINKS kept in step at every start: a missing link is added (a report not in the catalog is skipped), a link this list made
    and no longer names is dropped. Items a user added or moved (updated_by set) and the LAYOUT's own items are left alone."""
    want = set()
    for name, codes in STORE_LINKS.items():
        f = _at(cur, [STORE_TOP, name])
        if not f:
            continue
        cur.execute("select id, code from rpt.report where code = any(%s)", (codes,))
        ids = {r["code"]: r["id"] for r in cur.fetchall()}
        for n, code in enumerate(codes):
            if code not in ids:
                continue
            want.add((str(f["id"]), str(ids[code])))
            cur.execute("select 1 from nav.item where folder_id = %s and kind = 'report' and report_id = %s", (f["id"], ids[code]))
            if not cur.fetchone():
                cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], ids[code], 200 + n))
    every = [c for cs in STORE_LINKS.values() for c in cs]
    cur.execute("select i.id, i.folder_id, i.report_id from nav.item i join nav.folder f on f.id = i.folder_id join nav.folder p on p.id = f.parent_id"
                " join rpt.report r on r.id = i.report_id where f.tree = %s and p.parent_id is null and lower(p.name) = lower(%s)"
                " and i.updated_by is null and r.code = any(%s)", (TREE, STORE_TOP, every))
    for it in cur.fetchall():
        if (str(it["folder_id"]), str(it["report_id"])) not in want:
            cur.execute("delete from nav.item where id = %s", (it["id"],))


def _places(cur):
    """The live folder at each LAYOUT place (None where a user renamed, moved or deleted it): [(folder, patterns)], matching order."""
    out = []

    def walk(nodes, parent):
        for name, pats, kids in nodes:
            f = None
            if parent is not False:
                cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and not is_archived"
                            " and lower(name) = lower(%s) and parent_id is not distinct from %s order by created_at limit 1",
                            (TREE, name, parent and parent["id"]))
                f = cur.fetchone()
            out.append((f, pats))
            walk(kids, f if f else False)
    walk(LAYOUT, None)
    return out


def _tidy(cur, since):
    """After the layout: a folder a start-up seed made (updated_by is null) after the layout was applied, at a place that is not a
    LAYOUT place, is a re-created copy (a pack looks its old folder up by name and makes it again). Its items that are already in
    the tree are dropped, a new one goes to its LAYOUT folder (OTHER when none matches), then the copy is deleted. Nothing a user
    made or moved is touched, and nothing else is moved."""
    # a second copy of a report that a seed filed (updated_by is null), in any folder: the older placement stays (LAYOUT lists each once)
    # (a pack files into the first folder of its name it finds, e.g. GND into GAP REPORTS > GND TRACKER as well)
    rp = _at(cur, RP_PLACE)   # the folders under HO > RETAIL PLANNING are _link_rp's: not copies, their items not duplicates
    rpp = rp["path"] if rp else "\x01"
    sp = _at(cur, [STORE_TOP])   # 18-Dec-2026: the STORE folders' links (_link_store) are second links on purpose, never duplicates
    spp = sp["path"] if sp else "\x01"
    cur.execute("delete from nav.item i using nav.folder f where f.id = i.folder_id and f.tree = %s and f.section = 'reports'"
                " and not f.is_archived and i.updated_by is null and not (f.path like %s || '%%') and not (f.path like %s || '%%')"
                " and exists (select 1 from nav.item j join nav.folder g on g.id = j.folder_id where g.tree = %s and g.section = 'reports'"
                " and not g.is_archived and j.id <> i.id and j.kind = i.kind and j.report_id is not distinct from i.report_id"
                " and j.portal_id is not distinct from i.portal_id and j.url is not distinct from i.url and not (g.path like %s || '%%')"
                " and (j.created_at, j.id::text) < (i.created_at, i.id::text))", (TREE, rpp, spp, TREE, spp))
    dups = cur.rowcount
    places = _places(cur)
    keep = [str(f["id"]) for f, _ in places if f]
    cur.execute("select id, parent_id, path from nav.folder where tree = %s and section = 'reports' and not is_archived"
                " and updated_by is null and (%s::timestamptz is null or created_at > %s) and not (id::text = any(%s))"
                " and not (path like %s || '%%')",
                (TREE, since, since, keep, rpp))
    copies = cur.fetchall()
    ids = {str(c["id"]) for c in copies}
    roots = [c for c in copies if str(c["parent_id"]) not in ids]
    # never a folder that holds a user's folder or a LAYOUT folder
    roots = [c for c in roots if not _holds_kept(cur, c, keep)]
    if not roots:
        if dups:
            logging.getLogger("pulse").info("Retail Ops tidy: %d duplicate items dropped", dups)
        return
    other = places[-1][0]   # LAYOUT ends with OTHER
    dropped = moved = 0
    for c in roots:
        cur.execute("select i.id, i.kind, i.report_id, i.portal_id, i.url, r.code from nav.item i join nav.folder f on f.id = i.folder_id"
                    " left join rpt.report r on r.id = i.report_id where f.path like %s || '%%' order by i.created_at, i.id", (c["path"],))
        for it in cur.fetchall():
            cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports'"
                        " and not f.is_archived and not (f.path like %s || '%%') and i.kind = %s and i.report_id is not distinct from %s"
                        " and i.portal_id is not distinct from %s and i.url is not distinct from %s limit 1",
                        (TREE, c["path"], it["kind"], it["report_id"], it["portal_id"], it["url"]))
            if cur.fetchone():
                cur.execute("delete from nav.item where id = %s", (it["id"],))
                dropped += 1
                continue
            dst, rank = other, 900
            for f, pats in places:
                n = _matches(pats, it["code"], it["url"] if it["kind"] == "link" else None)
                if n is not None and f:
                    dst, rank = f, n
                    break
            if dst:
                cur.execute("update nav.item set folder_id = %s, sort_order = (select coalesce(max(sort_order), 0) + 10 from nav.item"
                            " where folder_id = %s) where id = %s", (dst["id"], dst["id"], it["id"]))
                moved += 1
        cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.path like %s || '%%'", (c["path"],))
        if not cur.fetchone():
            cur.execute("delete from nav.folder where id = %s", (c["id"],))
    logging.getLogger("pulse").info("Retail Ops tidy: %d re-created folders, %d copies dropped, %d new items filed", len(roots), dropped, moved)


def _holds_kept(cur, c, keep):
    cur.execute("select 1 from nav.folder where path like %s || '%%' and id <> %s and not is_archived"
                " and (updated_by is not null or id::text = any(%s)) limit 1", (c["path"], c["id"], keep))
    return cur.fetchone() is not None


def _apply(cur):
    """The full layout: every item to its folder, folders not in LAYOUT deleted once empty. Run once per database."""
    targets = []
    _build(cur, LAYOUT, None, targets)
    keep = {str(f["id"]) for f, _ in targets}
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived", (TREE, OTHER))
    other = cur.fetchone()
    # every item of the tree (live folders), oldest placement first: the first copy of a report is the one kept
    cur.execute("select i.id, i.folder_id, i.kind, i.report_id, i.portal_id, i.url, i.sort_order, r.code"
                " from nav.item i join nav.folder f on f.id = i.folder_id left join rpt.report r on r.id = i.report_id"
                " where f.tree = %s and f.section = 'reports' and not f.is_archived"
                " order by (i.folder_id::text = any(%s)) desc, i.created_at, i.id", (TREE, list(keep)))
    seen, moved, dropped = set(), 0, 0
    for it in cur.fetchall():
        key = (it["kind"], it["report_id"], it["portal_id"], it["url"])
        if key in seen:   # a second copy of something already placed
            cur.execute("delete from nav.item where id = %s", (it["id"],))
            dropped += 1
            continue
        seen.add(key)
        dst, rank = other["id"], 900
        for f, pats in targets:
            n = _matches(pats, it["code"], it["url"] if it["kind"] == "link" else None)
            if n is not None:
                dst, rank = f["id"], n
                break
        order = (rank + 1) * 1000 + (it["sort_order"] or 0) % 1000
        if str(it["folder_id"]) != str(dst) or it["sort_order"] != order:
            moved += str(it["folder_id"]) != str(dst)
            cur.execute("update nav.item set folder_id = %s, sort_order = %s where id = %s", (dst, order, it["id"]))
    # folders not in LAYOUT are empty now: delete them (children first through the cascade; LAYOUT folders are never under one)
    cur.execute("select id, name from nav.folder f where tree = %s and section = 'reports' and not is_archived and not (id::text = any(%s))"
                " and not exists (select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.path like f.path || '%%')"
                " and not exists (select 1 from nav.folder g where g.path like f.path || '%%' and g.id::text = any(%s))",
                (TREE, list(keep), list(keep)))
    gone = cur.fetchall()
    for f in gone:
        cur.execute("delete from nav.folder where id = %s", (f["id"],))
    logging.getLogger("pulse").info("Retail Ops layout applied: %d items moved, %d duplicates removed, %d folders removed",
                                    moved, dropped, len(gone))
    return {"moved": moved, "duplicates_removed": dropped, "folders_removed": len(gone)}
