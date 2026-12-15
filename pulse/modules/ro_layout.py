"""Retail Operations tab (/reports?tree=dept:RETAIL_OPS): the folder layout of RETAIL 15 COMMANDANT NAVIGATION REPORT
(T2 15 COMMANDENT FINAL REPORT.xlsx, 15-Dec-2026), in the B&M way: the main dashboard on top, every report in a folder of related
reports, anything that fits no folder in OTHER.

Runs at the end of every start (seed.run), after every pack has filed its reports. Each pack still files into its own folder; this
step then puts every item of the tree into its LAYOUT folder by report code (first matching folder wins, so each report is listed once),
moves an item that matches nothing into OTHER, and deletes the folders that are not in LAYOUT once they are empty. Idempotent.

LAYOUT: (folder, patterns, sub-folders). A pattern is a report code (SQL LIKE), 'url:<link>' for a link item, '!<code>' to exclude.
A new Retail Ops report goes into OTHER until its code is added to a folder here."""
import logging
import uuid

TREE = "dept:RETAIL_OPS"
OTHER = "OTHER"

F = lambda name, pats=(), kids=(): (name, list(pats), list(kids))   # noqa: E731

LAYOUT = [
    F("RETAIL OPS DASHBOARD", ["url:/retail-ops-dashboard", "RETAIL_HEAD_DASHBOARD", "url:/retail-ops-nav"]),
    F("HO", kids=[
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
        ]),
        F("T-CODE", ["navsheet-tcode"]),
        F("MAKER/CHECKER", ["navsheet-makerchecker"]),
        F("PROJECT TRACKER", ["rprj-%", "navsheet-project", "navsheet-project-dashboard"]),
        F("ISSUE TRACKER", ["riss-%"]),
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
        F("STORE REVIVAL"),
        F("DE GROWTH STORES"),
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
    ]),
    F("FUNCTION", kids=[
        F("INVENTORY"), F("ADMIN"),
        F("AUDIT", kids=[F("CCTV REPORTS"), F("CCTV GAP REPORTS")]),
        F("FINANCE"), F("SCM"), F("IT"), F("MRKT"), F("B&M"), F("REFURBISHMENT TRACKER"), F("HUB-OPS"),
        F("BAY WISE VIDEO REVIEW"), F("C ART REPORT REVIEW"), F("ALLOCATION REPORT REVIEW"), F("GRT"), F("BOOK FOLD"), F("DPN"),
        F("GND TRACKER", ["gnd-%", "!gnd-gap-%"]),
    ]),
    F("NAVIGATION", kids=[
        *[F("ZONE-%d NAVIGATION REPORT" % z) for z in range(7, 13)],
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


def seed(cur, rid=None):
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = 'RETAIL_OPS'")
    if not cur.fetchone():
        return
    cur.execute("select pg_advisory_xact_lock(7140210)")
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
    if moved or dropped or gone:
        logging.getLogger("pulse").info("Retail Ops layout: %d items moved, %d duplicates removed, %d folders removed",
                                        moved, dropped, len(gone))
