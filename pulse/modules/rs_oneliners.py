"""Retail Support one-liners (18-Dec-2026, V64150: "prepare one liner reports of all detailed reports and gap reports / gap reports
will show in one liner gap section / and detailed reports will show in oneliner section ... only in retail support department").

Every Retail Support gap report and HR detailed report gets a '<NAME> - ONE LINER' entry, filed next to it, in the folder's One liner
column (gap_one for a gap report, report_one for a detailed one). It opens the same page on its compact tab: the SUMMARY (KPI tiles,
TOTAL and one row per territory > zone), or for the manpower plan its TERRITORY WISE tab. The existing entry stays in the Detailed
column and now opens the detail tab (STORE WISE / DETAIL / the candidate list).

DIV / SSN WISE SPACE VS SALE CONTRIBUTION (18-Dec-2026, V64150: "one liner of these two reports"): no territory / zone in their
data, so their SUMMARY is all stores, one row per DIV / SSN (rs_xpack summary_by), over the DIV WISE / SSN WISE store tab.
Not given one: HR RECRUITMENT DASHBOARD (a single dashboard tab, already a one-liner).

Runs on every start (rs_subjects.seed); idempotent. A detail entry's url is changed only while it still has the url it had.
"""
from . import rs_xpack

SUFFIX = " - ONE LINER"
AUD = ["HR", "EXEC", "PLATFORM"]
NAMES = {"gnd-gap": rs_xpack.GND_TITLE.upper()}   # its entry is still called GND GAP - DETAILED GRID; the page is the new design


def _detail_key(slug):
    p = rs_xpack.PACKS.get(slug)
    if p is None:
        return "STORE"
    return getattr(p, "ol_detail", None) or p.sheet_defs[-1]["key"]


def _has_summary(slug):
    p = rs_xpack.PACKS.get(slug)
    return p is not None and (p.sum_tz is not None or bool(getattr(p, "sum_by", None)))


def _ol(page, summary, detail):
    """A one-liner's address: the page in the one-liner layout (rsmp/oneliner.js, 18-Dec-2026: the AUDIT SCRAP SALE one liner's look),
    its summary tab (cards, filters) and the tab under it."""
    return "%s?sheet=%s&detail=%s&view=oneliner" % (page, summary, detail)


# rpt.report code -> (one-liner url, matrix, {current url: detail url})
def _reports():
    out = {}
    for code, (page, _olds) in rs_xpack.REPORTS.items():
        slug = page.rsplit("/", 1)[1]
        if _has_summary(slug):
            out[code] = (_ol(page, "SUMMARY", _detail_key(slug)), "gap_one", {page: "%s?sheet=%s" % (page, _detail_key(slug))})
    g = "/rs/" + rs_xpack.GND_SLUG
    out["gnd-gap"] = (_ol(g, "SUMMARY", _detail_key(rs_xpack.GND_SLUG)), "gap_one", {"/mis/gnd-gap": "/mis/gnd-gap?sheet=%s" % _detail_key(rs_xpack.GND_SLUG)})
    for code, page, key in (("hr-offer-letter-gap", "/offer-letter-gap-report", "GAP"),
                            ("hr-offer-letter-tat", "/offer-letter-tat-gap-report", "TAT"),
                            ("hr-offer-acceptance", "/offer-letter-acceptance", "ACC"),
                            ("hr-offer-not-join", "/offer-not-join-gap-report", "TRACKER"),
                            ("hr-offered-salary-gap", "/offered-salary-structure-gap", "SAL"),
                            ("hr-salary-negotiation", "/salary-negotiation-tracker", "SNT")):
        out[code] = (_ol(page, "SUMMARY", key), "gap_one", {page: "%s?sheet=%s" % (page, key)})
    for code, page in (("docgx-summary", "/document-collection-tracker"), ("bgvx-summary", "/bgv-tracker-report")):
        out[code] = (_ol(page, "SUMMARY", "GAP"), "gap_one", {page + "?sheet=SUMMARY": page + "?sheet=GAP"})
    # HR folder (Detailed reports)
    out["hr-retail-store-tree"] = (_ol("/hr-dashboard", "ZONE", "DASH"), "report_one", {})   # the HR Dashboard One Liner page: ZONE summary, DASH stores
    out["hr-recruit-tracker"] = (_ol("/retail-recruitment-tracker", "SUMMARY", "PENDING"), "report_one",
                                 {"/retail-recruitment-tracker?sheet=SUMMARY": "/retail-recruitment-tracker?sheet=PENDING"})
    out["hr-manpower-plan-tree"] = (_ol("/hr-manpower-plan", "ZONE", "STORE"), "report_one", {"/hr-manpower-plan": "/hr-manpower-plan?sheet=STORE"})
    return out


def _file(cur, src_report=None, src_master=None, rid=None):
    """File report rid wherever the source entry sits in the Retail Support library (same folder, same place)."""
    cur.execute("select i.folder_id, i.sort_order from nav.item i join nav.folder f on f.id = i.folder_id"
                " where f.tree = %s and f.section = 'reports' and not f.is_archived and"
                + (" i.report_id = %s" if src_report else " i.master_id = %s"),
                (rs_xpack.TREE, src_report or src_master))
    for r in cur.fetchall():
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (r["folder_id"], rid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)",
                        (r["folder_id"], rid, r["sort_order"]))


def _upsert(cur, code, name, url, matrix, owner, aud):
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, matrix, audience_roles, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s,%s) on conflict (code) do update"
                " set url = excluded.url, matrix = excluded.matrix returning id",
                (code, name, "One liner of %s: its summary (KPI tiles, total and territory / zone)." % name[:-len(SUFFIX)],
                 owner, url, matrix, aud, ["Retail Support", "one liner"]))
    return cur.fetchone()["id"]


def seed(cur, rid=None):
    for code, (one, matrix, detail) in _reports().items():
        cur.execute("select id, name, url, owner_dept, audience_roles from rpt.report where code = %s", (code,))
        src = cur.fetchone()
        if not src:
            continue
        name = NAMES.get(code, src["name"]) + SUFFIX
        new = _upsert(cur, code + "-one-liner", name, one, matrix, src["owner_dept"] or "HR", src["audience_roles"] or [])
        _file(cur, src_report=src["id"], rid=new)
        if src["url"] in detail:
            cur.execute("update rpt.report set url = %s where id = %s", (detail[src["url"]], src["id"]))
    # the gap masters (SEAT / NAPS / GEO / PUNCH / LOCAL STAFF BGV / MANAGEMENT / NON MANAGEMENT): their entry opens the detail tab
    # (overrides.js TREE), the one-liner is a link report to the SUMMARY tab
    for mcode, page in rs_xpack.MASTERS.items():
        slug = page.rsplit("/", 1)[1]
        if not _has_summary(slug):
            continue
        cur.execute("select id, name from mst.master where code = %s", (mcode,))
        m = cur.fetchone()
        if not m:
            continue
        new = _upsert(cur, mcode + "-one-liner", m["name"] + SUFFIX, _ol(page, "SUMMARY", _detail_key(slug)), "gap_one", "HR", AUD)
        _file(cur, src_master=m["id"], rid=new)   # the master itself stays Detailed (overrides.js byName: GAP, no ONE LINER)
