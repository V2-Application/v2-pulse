"""Vendor Performance Report: the B&M dashboard over PO delivery performance (V2RETAIL.MIS_REPORTS.V_PO_DELIVERY_PERFORMANCE).

Every external-vendor PO line since 1-Apr-2024 (merchandise ZMNB/ZMNT, fabric and trims ZFAB/ZACC/ZSFB/ZSUB, services ZSER) with its
delivery date (EKET, earliest schedule line), its goods receipts (EKBE) and its status, rated per vendor. It answers which vendors
deliver on time and in full, how late the late ones are, what is overdue now and how often delivery dates are moved.

The lines come from SILVER.VND_PERF_PO_LINE, built daily by SILVER.SP_VND_PERF_BUILD() with the same logic and columns as the
MIS_REPORTS view, plus two key fixes the view still needs (EBELP joined unpadded; EKET.EINDT parsed by shape - without them the view
shows almost every PO raised before Jun-2026 as CLOSED NOT RECEIVED) and the original delivery date from the SAP change log
(SILVER.V_PO_DEL_DATE_CHANGE_LOG, from 30-Sep-2025).

  Due line         rated once its delivery date has passed, or it is fully received or closed.
  OTIF             fully received by the delivery date (the view's ON TIME); share of due PO value.
  On-time delivery the last receipt came by the delivery date, quantity aside (received / closed lines with a receipt).
  vs original date the same against the delivery date before any change (same as current where the line never moved).
  Fill rate        received qty (capped at the PO qty per line) / PO qty on due lines.
  Vendor grade     over the last 12 months of delivery dates: score = (on-time delivery % + fill rate %) / 2;
                   A 90+, B 75-90, C 60-75, D under 60; vendors with under 20 due lines are not rated.

-> PULSE.V_BI_VND_PERF. snowflake_sql() prints the view. seed() files the dashboard link in the Sourcing (B&M) tree beside the
PO-PENDING REPORT."""
import json
import uuid

from .bi_catalog import D, M, V

PULSE = "V2RETAIL.PULSE"
TREE = "dept:SOURCING"
EXCEL_REPORT = "88e10faf-cda2-4068-b025-615162a508a1"   # the PO-PENDING REPORT: file the link beside it
LINK_CODE = "dash-vendor-performance"
CATEGORY = "Sourcing reports"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "MERCH", "SOURCING", "FINANCE"]
VIEW = "V_BI_VND_PERF"
_T, _R, _V, _P, _PO = "Time", "Performance", "Vendor", "Merchandise", "PO"

_DELAY_BAND = """case when ON_TIME_STATUS = 'NOT DUE' then '0 · Not due yet'
            when ON_TIME_STATUS = 'CLOSED' then '8 · Closed without full receipt'
            when DELAY_DAYS is null then '9 · No delivery date'
            when DELAY_DAYS <= 0 then '1 · On or before the date'
            when DELAY_DAYS <= 7 then '2 · 1-7 days late'
            when DELAY_DAYS <= 15 then '3 · 8-15 days late'
            when DELAY_DAYS <= 30 then '4 · 16-30 days late'
            else '5 · Over 30 days late' end"""
_STATUS_RULE = """case ON_TIME_STATUS
            when 'ON TIME' then 'Fully received, last receipt on or before the delivery date.'
            when 'LATE' then 'Fully received, but the last receipt came after the delivery date.'
            when 'CLOSED' then 'Line closed (delivery complete) before the full quantity was received.'
            when 'OVERDUE' then 'Still open and the delivery date has passed.'
            else 'Still open and the delivery date has not come yet (not rated).' end"""

SQL = """select l.*, to_varchar(l.PO_NUMBER) PO,
       case when l.PO_TYPE in ('ZMNB', 'ZMNT') then '1 · Merchandise' when l.PO_TYPE = 'ZSER' then '3 · Services'
            else '2 · Fabric & trims' end PO_CLASS,
       case when l.SITE = 'DH24' then 'DH24 FRK RDC' when l.SITE = 'DW01' then 'DW01 KOL DC'
            when l.SITE like 'D%' then 'Other DC' else 'Direct to store' end SITE_GROUP,
       coalesce(l.VENDOR_NAME, l.VENDOR) VENDOR_LABEL, coalesce(nullif(trim(l.VENDOR_CITY), ''), 'Blank') CITY,
       coalesce(l.PUR_GROUP, 'Blank') PGR, coalesce(l.SEG, 'Blank') SEGMENT, coalesce(l.DIVISION, 'Blank') DIV_NAME,
       coalesce(l.SUB_DIV, 'Blank') SUB_DIVISION, coalesce(l.MAJ_CAT, 'Blank') MAJOR_CATEGORY,
       """ + _DELAY_BAND + """ DELAY_BAND, """ + _STATUS_RULE + """ STATUS_RULE,
       case when l.DATE_CHANGES > 0 then '1 · Date moved' when l.PO_DOC_DATE >= '2025-09-30' then '2 · Never moved'
            else '9 · Not tracked (PO before 30-Sep-25)' end DATE_MOVED,
       iff(l.DATE_CHANGES > 0, datediff(day, l.ORIG_DELIVERY_DATE, l.PO_DELIVERY_DATE), null) DAYS_MOVED,
       iff(l.DATE_CHANGES > 0, l.DATE_CHANGES, null) CHANGES_N, iff(l.DATE_CHANGES > 0, 1, 0) MOVED_F,
       iff(l.DUE_F = 1, l.PO_VAL, 0) DUE_V, iff(l.OTIF_F = 1, l.PO_VAL, 0) OTIF_V,
       iff(l.OTD_F is not null, l.PO_VAL, 0) OTD_BASE_V, iff(l.OTD_F = 1, l.PO_VAL, 0) OTD_V, iff(l.OTD_ORIG_F = 1, l.PO_VAL, 0) OTD_ORIG_V,
       -- received qty capped at the PO qty: service entries (ZSER) book in other units, and over-delivery is not extra fill
       iff(l.DUE_F = 1, l.PO_QTY, 0) DUE_PO_Q, iff(l.DUE_F = 1, least(greatest(l.GRC_QTY, 0), l.PO_QTY), 0) DUE_GRC_Q,
       iff(l.ON_TIME_STATUS = 'LATE', 1, 0) LATE_F, iff(l.ON_TIME_STATUS = 'OVERDUE', 1, 0) OVERDUE_F,
       iff(l.ON_TIME_STATUS = 'OVERDUE', l.PEND_PO_VAL, 0) OVERDUE_V, iff(l.ON_TIME_STATUS = 'OVERDUE', l.PEND_PO_QTY, 0) OVERDUE_Q,
       iff(l.ON_TIME_STATUS = 'OVERDUE', l.PO_NUMBER, null) OVERDUE_PO,
       iff(l.DLV_COMPLETE and l.GRC_QTY < l.PO_QTY, round(l.PO_VAL * (1 - greatest(l.GRC_QTY, 0) / nullif(l.PO_QTY, 0)), 2), 0) SHORT_CLOSED_V,
       iff(l.ON_TIME_STATUS in ('LATE', 'OVERDUE') and l.DELAY_DAYS > 0, l.DELAY_DAYS, null) LATE_DAYS,
       iff(l.DUE_F = 1, 1, 0) DUE_LINE_F, 1 LINE_F
from V2RETAIL.SILVER.VND_PERF_PO_LINE l"""

DIMS = [
    D("del_fy", "Delivery fiscal year", "PO_DELIVERY_DATE", "date", _T, "fy"),
    D("del_fq", "Delivery fiscal quarter", "PO_DELIVERY_DATE", "date", _T, "fq"),
    D("del_month", "Delivery month", "PO_DELIVERY_DATE", "date", _T, "month"),
    D("del_week", "Delivery week", "PO_DELIVERY_DATE", "date", _T, "week"),
    D("po_fy", "PO fiscal year", "PO_DOC_DATE", "date", _T, "fy"), D("po_month", "PO month", "PO_DOC_DATE", "date", _T, "month"),
    D("status", "On-time status", "ON_TIME_STATUS", group=_R), D("status_rule", "What the status means", "STATUS_RULE", group=_R),
    D("delivery_status", "Delivery status", "DELIVERY_STATUS", group=_R), D("delay_band", "Days late", "DELAY_BAND", group=_R),
    D("date_moved", "Delivery date moved?", "DATE_MOVED", group=_R),
    D("grade", "Vendor grade (last 12 months)", "VENDOR_GRADE", group=_V),
    D("vendor", "Vendor", "VENDOR_LABEL", group=_V), D("vendor_code", "Vendor code", "VENDOR", group=_V),
    D("city", "Vendor city", "CITY", group=_V), D("pgr", "Purchase group", "PGR", group=_V),
    D("segment", "Segment", "SEGMENT", group=_P), D("division", "Division", "DIV_NAME", group=_P),
    D("sub_division", "Sub-division", "SUB_DIVISION", group=_P), D("major_category", "Major category", "MAJOR_CATEGORY", group=_P),
    D("article", "Generic article", "GEN_ARTICLE", group=_P), D("article_desc", "Article description", "ARTICLE_DESC", group=_P),
    D("po_class", "PO class", "PO_CLASS", group=_PO), D("po_type", "PO type", "PO_TYPE", group=_PO),
    D("site_group", "Plant group", "SITE_GROUP", group=_PO), D("site", "Plant", "SITE", group=_PO),
    D("po", "PO number", "PO", group=_PO), D("po_line", "PO line", "PO_LINE", group=_PO),
    D("po_date", "PO date", "PO_DOC_DATE", "date", _PO), D("del_date", "Delivery date", "PO_DELIVERY_DATE", "date", _PO),
    D("orig_date", "Original delivery date", "ORIG_DELIVERY_DATE", "date", _PO),
    D("last_grc", "Last GRC date", "LAST_GRC_DATE", "date", _PO),
]
MEASURES = [
    M("vendors", "Vendors", "VENDOR", agg="count_distinct"), M("pos", "POs", "PO_NUMBER", agg="count_distinct"),
    M("lines", "PO lines", "LINE_F"), M("due_lines", "Due lines", "DUE_LINE_F"),
    M("po_qty", "PO qty", "PO_QTY"), M("po_val", "PO value", "PO_VAL", fmt="inr"),
    M("grc_qty", "Received (GRC) qty", "GRC_QTY"), M("grc_val", "Received (GRC) value", "GRC_VAL", fmt="inr"),
    M("due_val", "Due PO value", "DUE_V", fmt="inr"), M("otif_val", "On-time in-full value", "OTIF_V", fmt="inr"),
    M("otd_base", "Received value (rated for timing)", "OTD_BASE_V", fmt="inr"), M("otd_val", "Value received on time", "OTD_V", fmt="inr"),
    M("otd_orig_val", "Value received by the original date", "OTD_ORIG_V", fmt="inr"),
    M("due_po_qty", "Due PO qty", "DUE_PO_Q"), M("due_grc_qty", "Received qty on due lines", "DUE_GRC_Q"),
    M("otif", "OTIF % (on time, in full)", agg="ratio", num="otif_val", den="due_val", fmt="pct"),
    M("otd", "On-time delivery %", agg="ratio", num="otd_val", den="otd_base", fmt="pct"),
    M("otd_orig", "On-time vs original date %", agg="ratio", num="otd_orig_val", den="otd_base", fmt="pct"),
    M("fill", "Fill rate % (qty)", agg="ratio", num="due_grc_qty", den="due_po_qty", fmt="pct"),
    M("late_lines", "Late lines", "LATE_F"), M("overdue_lines", "Overdue lines", "OVERDUE_F"),
    M("overdue_pos", "Overdue POs", "OVERDUE_PO", agg="count_distinct"),
    M("overdue_val", "Overdue pending value", "OVERDUE_V", fmt="inr"), M("overdue_qty", "Overdue pending qty", "OVERDUE_Q"),
    M("pend_val", "Pending value", "PEND_PO_VAL", fmt="inr"), M("pend_qty", "Pending qty", "PEND_PO_QTY"),
    M("short_val", "Short-closed value", "SHORT_CLOSED_V", fmt="inr"),
    M("short_share", "Short-closed share of due value", agg="ratio", num="short_val", den="due_val", fmt="pct"),
    M("avg_late", "Avg days late (late / overdue lines)", "LATE_DAYS", agg="avg"),
    M("max_late", "Max days late", "LATE_DAYS", agg="max"),
    M("avg_lead", "Avg lead time (PO to first GRC, days)", "LEAD_TIME_DAYS", agg="avg"),
    M("moved_lines", "Lines with delivery date moved", "MOVED_F"),
    M("moved_share", "Share of lines with date moved", agg="ratio", num="moved_lines", den="lines", fmt="pct"),
    M("avg_moved", "Avg days the date moved", "DAYS_MOVED", agg="avg"), M("avg_changes", "Avg changes per moved line", "CHANGES_N", agg="avg"),
    M("score", "Vendor score (12 months, 0-100)", "VENDOR_SCORE", agg="max"),
]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=1000):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


def _ch(id_, type_, title, x, y, w, h, dim, measure, dir_="desc", limit=15, by=None):
    return V(id_, type_, title, x, y, w, h, dims=[dim], measures=[measure], sort={"by": by or measure, "dir": dir_}, limit=limit)


def _mx(id_, title, x, y, w, h, rows, cols, measure, limit=1000):
    return V(id_, "matrix", title, x, y, w, h, dims=[rows, cols], measures=[measure], sort={"by": rows, "dir": "asc"}, limit=limit)


def _trend(id_, title, x, y, w, h, measures):
    return V(id_, "line", title, x, y, w, h, dims=["del_month"], measures=measures, sort={"by": "del_month", "dir": "asc"}, limit=60)


_SCORE = ["po_val", "due_val", "otif", "otd", "otd_orig", "fill", "late_lines", "avg_late", "overdue_val", "short_share", "avg_lead"]
_F_TIME = [{"dim": "del_fy"}, {"dim": "del_month"}]
_F_SCOPE = [{"dim": "po_class"}, {"dim": "site_group"}]
_F_MERCH = [{"dim": "division"}, {"dim": "major_category"}]

PAGES = [
    {"id": "p1", "name": "Summary", "slicers": _F_TIME + _F_SCOPE + _F_MERCH + [{"dim": "grade"}],
     "visuals": [
         _k("k1", "OTIF % (on time, in full)", "otif", 0, 0), _k("k2", "On-time delivery %", "otd", 3, 0),
         _k("k3", "On-time vs original date %", "otd_orig", 6, 0), _k("k4", "Fill rate % (qty)", "fill", 9, 0),
         _k("k5", "Due PO value", "due_val", 0, 2), _k("k6", "Overdue pending value", "overdue_val", 3, 2),
         _k("k7", "Avg days late (late / overdue lines)", "avg_late", 6, 2), _k("k8", "Vendors", "vendors", 9, 2),
         _trend("c1", "Monthly trend by delivery month: on-time delivery, vs original date, fill rate", 0, 4, 8, 8,
                ["otd", "otd_orig", "fill"]),
         _ch("c2", "donut", "PO value by on-time status (click to filter)", 8, 4, 4, 8, "status", "po_val", "asc", 6, by="status"),
         _tbl("lg", "What each on-time status means", 0, 12, 12, 4, ["status", "status_rule"], ["lines", "po_val"], "status", "asc", 10),
         _mx("m1", "Vendor grade × delivery fiscal quarter (due PO value)", 0, 16, 6, 7, "grade", "del_fq", "due_val"),
         _ch("c3", "column", "Due value by days late", 6, 16, 6, 7, "delay_band", "due_val", "asc", 10, by="delay_band"),
         _tbl("t1", "Divisions at a glance", 0, 23, 12, 8, ["division"], _SCORE, "due_val"),
     ]},
    {"id": "p2", "name": "Vendor scorecard", "slicers": _F_TIME + _F_SCOPE + _F_MERCH + [{"dim": "grade"}, {"dim": "city"}],
     "visuals": [
         _ch("c1", "column", "Vendors by grade, last 12 months (click to filter)", 0, 0, 4, 7, "grade", "vendors", "asc", 6, by="grade"),
         _ch("c2", "bar", "Biggest overdue pending value", 4, 0, 4, 7, "vendor", "overdue_val", limit=15),
         _ch("c3", "bar", "Most late lines", 8, 0, 4, 7, "vendor", "late_lines", limit=15),
         _tbl("t1", "Vendor scorecard, biggest due value first (sort any column)", 0, 7, 12, 14,
              ["vendor", "vendor_code", "city", "grade"], ["score", "pos"] + _SCORE + ["moved_share"], "due_val", limit=3000),
     ]},
    {"id": "p3", "name": "Delays & overdue", "slicers": _F_SCOPE + _F_MERCH + [{"dim": "vendor"}, {"dim": "site"}, {"dim": "grade"}],
     "visuals": [
         _k("k1", "Overdue POs", "overdue_pos", 0, 0), _k("k2", "Overdue pending value", "overdue_val", 3, 0),
         _k("k3", "Overdue pending qty", "overdue_qty", 6, 0), _k("k4", "Max days late", "max_late", 9, 0),
         _ch("c1", "column", "Overdue pending value by days late (click to filter)", 0, 2, 6, 7, "delay_band", "overdue_val", "asc", 10,
             by="delay_band"),
         _ch("c2", "bar", "Vendors with the most overdue value (click to filter)", 6, 2, 6, 7, "vendor", "overdue_val", limit=15),
         _tbl("t1", "Overdue PO lines to chase, most overdue value first", 0, 9, 12, 14,
              ["vendor", "vendor_code", "po", "po_line", "site", "major_category", "article", "po_date", "del_date", "orig_date",
               "delay_band", "delivery_status"],
              ["po_qty", "grc_qty", "overdue_qty", "overdue_val", "max_late"], "overdue_val", limit=5000),
     ]},
    {"id": "p4", "name": "Date changes", "slicers": _F_TIME + _F_SCOPE + _F_MERCH + [{"dim": "vendor"}],
     "visuals": [
         _k("k1", "On-time delivery %", "otd", 0, 0), _k("k2", "On-time vs original date %", "otd_orig", 3, 0),
         _k("k3", "Share of lines with date moved", "moved_share", 6, 0), _k("k4", "Avg days the date moved", "avg_moved", 9, 0),
         _trend("c1", "On time against the current vs the original delivery date (delivery month)", 0, 2, 8, 8, ["otd", "otd_orig"]),
         _ch("c2", "donut", "Delivery date moved? (lines)", 8, 2, 4, 8, "date_moved", "lines", "asc", 5, by="date_moved"),
         _tbl("t1", "Vendors whose dates move most: on-time looks better than it is", 0, 10, 12, 12,
              ["vendor", "vendor_code", "grade"],
              ["due_val", "otd", "otd_orig", "moved_lines", "moved_share", "avg_moved", "avg_changes"], "moved_lines", limit=2000),
     ]},
    {"id": "p5", "name": "Category & plant", "slicers": _F_TIME + _F_SCOPE + [{"dim": "segment"}, {"dim": "division"}, {"dim": "grade"}],
     "visuals": [
         _mx("m1", "Major category × on-time status (PO value)", 0, 0, 12, 10, "major_category", "status", "po_val"),
         _tbl("t1", "Division > sub-division > major category", 0, 10, 12, 12, ["division", "sub_division", "major_category"],
              _SCORE, "due_val", limit=1000),
         _tbl("t2", "Plants", 0, 22, 6, 7, ["site_group", "site"], ["vendors", "due_val", "otif", "otd", "fill", "overdue_val"], "due_val"),
         _tbl("t3", "Purchase groups", 6, 22, 6, 7, ["pgr"], ["vendors", "due_val", "otif", "otd", "fill", "overdue_val"], "due_val"),
     ]},
    {"id": "p6", "name": "PO line detail", "slicers": _F_TIME + [{"dim": "vendor"}, {"dim": "status"}, {"dim": "delay_band"},
                                                                {"dim": "date_moved"}, {"dim": "site"}, {"dim": "major_category"}],
     "visuals": [
         _tbl("t1", "PO lines (pick a vendor or status above; export from the table menu)", 0, 0, 12, 22,
              ["vendor", "vendor_code", "po", "po_line", "po_type", "site", "major_category", "article", "article_desc", "po_date",
               "orig_date", "del_date", "last_grc", "delivery_status", "status", "delay_band", "date_moved"],
              ["po_qty", "grc_qty", "pend_qty", "po_val", "pend_val", "max_late"], "po_val", limit=5000),
     ]},
]

DATASETS = [dict(code="vendor_perf", name="Vendor performance", view=VIEW, sql=SQL, snapshot_dim=None, scope=None, cache=1800,
                 audience=AUDIENCE, dimensions=DIMS, measures=MEASURES,
                 description="External-vendor PO lines since Apr-2024 with delivery date, goods receipts and on-time status: "
                             "OTIF, on-time delivery (current and original date), fill rate, delays and overdue per vendor.",
                 refresh="Daily from SAP EKKO/EKPO/EKET/EKBE (SILVER.VND_PERF_PO_LINE, 09:30 IST); date changes from CDPOS.")]
REPORTS = [dict(name="Vendor Performance Report", category=CATEGORY, dataset="vendor_perf", audience=AUDIENCE, report_code=LINK_CODE,
                description="How vendors deliver, from the PO delivery-performance view. A line is rated once its delivery date has "
                            "passed or it is received / closed. OTIF = fully received by the delivery date. On-time delivery = last "
                            "receipt by the delivery date, quantity aside; 'vs original date' uses the date before any change "
                            "(change log from 30-Sep-2025). Fill rate = received qty / PO qty. Grade (last 12 months): (on-time "
                            "delivery % + fill rate %) / 2 - A 90+, B 75-90, C 60-75, D under 60.",
                definition={"version": 1, "filters": [], "pages": PAGES})]


def snowflake_sql():
    return "\n".join(["-- V2Pulse: dataset view behind 'Vendor Performance Report'. Generated from pulse/modules/vendor_perf.py.",
                      "use role ACCOUNTADMIN;", "use warehouse COMPUTE_WH;", "",
                      "create or replace view %s.%s\n  comment = 'V2Pulse dataset vendor_perf: PO-line delivery performance per vendor'\nas %s;"
                      % (PULSE, VIEW, SQL), "grant select on view %s.%s to role PULSE_SVC_ROLE;" % (PULSE, VIEW), ""])


def seed(cur, rid):
    """The dashboard link, filed beside the PO-PENDING REPORT in the Sourcing (B&M) tree. The dataset and definition follow this
    module on every deploy (hero_catalog.seed only inserts missing rows)."""
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("update bi.dataset set name = %s, description = %s, dimensions = %s, measures = %s, refresh_note = %s,"
                " audience_roles = %s, updated_at = now() where code = %s",
                (d["name"], d["description"], json.dumps(d["dimensions"]), json.dumps(d["measures"]), d["refresh"], d["audience"], d["code"]))
    cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s, updated_at = now() where id = %s",
                (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s) on conflict (code) do update set url = excluded.url,"
                " name = excluded.name, description = excluded.description, tags = excluded.tags",
                (LINK_CODE, r["name"], r["description"], TREE.split(":", 1)[1], "/reports/dynamic/%s" % rid(r),
                 ["B&M", "vendor", "performance", "OTIF", "dashboard"]))
    cur.execute("select id from rpt.report where code = %s", (LINK_CODE,))
    did = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports'"
                " and i.report_id = %s", (TREE, did))
    if cur.fetchone():
        return   # filed once; admins own the tree after that
    cur.execute("select distinct on (i.folder_id) i.folder_id, i.sort_order + 1 sort_order from nav.item i join nav.folder f on f.id = i.folder_id"
                " join rpt.report p on p.id = i.report_id where f.tree = %s and f.section = 'reports' and not f.is_archived"
                " and p.url like %s order by i.folder_id, i.sort_order desc", (TREE, "%" + EXCEL_REPORT + "%"))
    targets = cur.fetchall()
    if not targets:   # the PO-PENDING REPORT is not filed: fall back to the folder holding the Sourcing reports
        cur.execute("select i.folder_id, max(i.sort_order) + 10 sort_order from nav.item i join nav.folder f on f.id = i.folder_id"
                    " join rpt.report p on p.id = i.report_id where f.tree = %s and f.section = 'reports' and not f.is_archived"
                    " and p.code like 'srm-%%' group by i.folder_id order by count(*) desc limit 1", (TREE,))
        targets = cur.fetchall()
    for t in targets:
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                    (uuid.uuid4(), t["folder_id"], did, t["sort_order"]))
