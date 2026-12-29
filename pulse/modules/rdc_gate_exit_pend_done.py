"""RDC GATE EXIT DETAILS Dashboard - DISPATCH PENDING / DISPATCH DONE pages (21-Dec-2026, V64150: "read this excel ... 01-DC DISPATCH
IN TRANSIT DONE & PEND REPORT-DEC-2026.xlsx - I need PENDING & DONE sheet format table added to RDC GATE EXIT DETAILS Dashboard, design
the dashboard according my requirement").

The Logistics team's monthly Excel (\\file\\0-V2\\04-DEPARTMENT\\03-SCM\\00-LOGISTICS\\02-OUTBOUND\\04-REPORTS\\01-DISPATCH IN TRANSIT REPORT
\\01-DC DISPATCH REPORT\\<MON-YYYY>) keeps one row per RDC gate exit: PENDING = no gate entry at the receiver yet, DONE = received.
Its sheets' columns, in their order, become one table each on two new pages, with the dashboard's own data (SAP, live, every 2 hours):
the sheets supply the layout, not the data. Their headings are the Excel's (RDC-CD, GATE-EXIT-NO, BGT-DEL-DT, TOT-HU ...): new field
keys (x_*) on the same columns, so the other pages keep their labels. A BI query returns its group-by fields first and its figures after
them; the table's "colOrder" (29-Dec-2026, V64150: "organized sequence-wise ... same sequence as provided in the path"; read by the
Canvas chunk) puts them in the sheet's own order, figures in their place. Not in SAP, so not shown: the sheet's typed ACT-VEH-REC-DT
and REMARKS, and GRC-TM; DISP-DT is the gate exit date in the sheet (GATE-EXIT-DT).

What it changes, at start-up, idempotent:
  bi.dataset wm_rdc_gate_exit   source V_WM_RDC_GATE_EXIT_DETAIL -> V_WM_RDC_GATE_EXIT_PEND_DONE (the same rows + the sheets' extra
                                columns: snowflake/warehouse/rdc-gate-exit-report/automation/rdc_gate_exit_pend_done_view.sql); the
                                x_* fields and figures are added when missing. Only while it reads one of those two views.
  bi.report RDC GATE EXIT DETAILS Dashboard   pages "DISPATCH PENDING" / "DISPATCH DONE" after Summary; replaced as defined here on
                                each start (a later change to them is made here), the other pages are not touched.
Undo: remove the two pages (ids dpend / ddone) and set the dataset's source back to V_WM_RDC_GATE_EXIT_DETAIL.
Called from hero_catalog.seed in its own savepoint.
"""
import json
import logging

log = logging.getLogger("pulse")

DS = "wm_rdc_gate_exit"
OLD_VIEW = "V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_DETAIL"
VIEW = "V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_PEND_DONE"
DASH_ID = "be5b2479-6910-46c5-ba47-dd6ccf837f27"
DASH_NAME = "RDC GATE EXIT DETAILS Dashboard"
GROUP = "DC dispatch (Excel)"


def _d(key, col, label):
    return {"col": col, "key": key, "type": "text", "group": GROUP, "label": label}


def _m(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


# the sheets' columns, in their order (PENDING and DONE are the same sheet; DONE fills the gate entry / GRC ones)
DIMS = [_d("x_rdc_cd", "RDC_CODE", "RDC-CD"), _d("x_rdc_nm", "RDC_NAME", "RDC-NM"),
        _d("x_exit_dt", "EXIT_DATE", "GATE-EXIT-DT"), _d("x_exit_tm", "EXIT_TIME", "GATE-EXIT-TM"),
        _d("x_exit_no", "GATE_EXIT_NO", "GATE-EXIT-NO"), _d("x_bgt_del", "BGT_DEL_DATE", "BGT-DEL-DT"),
        _d("x_site_cd", "RECEIVING_SITE", "SITE-CD"), _d("x_site_nm", "RECEIVING_SITE_NAME", "SITE-NM"),
        _d("x_site_st", "SITE_STATUS", "SITE-STATUS HUB/RDC/STORE"), _d("x_inv", "INVOICE_NO", "INV-NO"),
        _d("x_gst_inv", "GST_INV_OD_NO", "GST-INV-NO"), _d("x_ewb", "EWAY_BILL_NO", "EWB-NO."),
        _d("x_ewb_exp", "EWAY_VALID_TO", "EWB EXP DT"), _d("x_seal", "SEAL_NO", "SEAL NO."), _d("x_lr", "LR_NO", "LR NO."),
        _d("x_veh", "VEHICLE_NO", "VEH NO."), _d("x_tpt", "TRANSPORTER", "TPT-NM"), _d("x_veh_size", "VEH_SIZE", "VEH SIZE"),
        _d("x_dr", "DRIVER_NAME", "DR NM"), _d("x_mob", "DRIVER_MOBILE", "MOBILE-NO"),
        _d("x_ge_no", "GATE_ENTRY_NO", "GATE-ENTRY-NO."), _d("x_ge_dt", "ENTRY_DATE", "GATE-ENTRY-DT"),
        _d("x_ge_tm", "ENTRY_TIME", "GATE-ENTRY-TM"), _d("x_grc_no", "INV_GRC_NOS", "GRC-NO"),
        _d("x_grc_dt", "INV_LAST_GRC_DATE", "GRC-DT"), _d("x_aging", "AGING_BUCKET", "OVER AGING")]
MEAS = [_m("x_ttl_st", "TTL NO OF ST", "count_distinct", "ST_KEY"), _m("x_hu", "TOT-HU", "sum", "PACKS_HU"),
        _m("x_qty", "QTY", "sum", "SAP_QTY"), _m("x_val", "VAL", "sum", "GROSS_VALUE", "inr"),
        _m("x_taxable", "TAXABLE AMT", "sum", "NET_VALUE", "inr"), _m("x_tax", "TAX AMT", "sum", "TAX_VALUE", "inr"),
        _m("x_bgt_days", "BGT-INT-DAYS", "max", "BGT_INT_DAYS"), _m("x_over_days", "INT-OVER AGING DAYS", "max", "OVER_AGING_DAYS"),
        _m("x_overaged", "Over aged exits", "count_distinct", "OVERAGED_EXIT_NO")]

SHEET = ["x_rdc_cd", "x_rdc_nm", "x_exit_dt", "x_exit_tm", "x_exit_no", "x_bgt_del", "x_site_cd", "x_site_nm", "x_site_st",
         "x_inv", "x_gst_inv", "x_ewb", "x_ewb_exp", "x_seal", "x_lr", "x_veh", "x_tpt", "x_veh_size", "x_dr", "x_mob"]
DONE_EXTRA = ["x_ge_no", "x_ge_dt", "x_ge_tm", "x_grc_no", "x_grc_dt"]
FIGS = ["x_bgt_days", "x_over_days", "x_ttl_st", "x_hu", "x_qty", "x_val", "x_taxable", "x_tax"]

# left to right as in the Excel (PENDING ends at MOBILE-NO; DONE goes on with gate entry, then GRC-DT before GRC-NO)
ORDER = ["x_rdc_cd", "x_rdc_nm", "x_exit_dt", "x_exit_tm", "x_exit_no", "x_bgt_days", "x_bgt_del", "x_over_days", "x_site_cd", "x_site_nm",
         "x_ttl_st", "x_site_st", "x_inv", "x_hu", "x_qty", "x_val", "x_taxable", "x_tax", "x_gst_inv", "x_ewb", "x_ewb_exp",
         "x_seal", "x_lr", "x_veh", "x_tpt", "x_veh_size", "x_dr", "x_mob", "x_ge_no", "x_ge_dt", "x_ge_tm", "x_grc_dt", "x_grc_no"]


def _kpi(vid, title, m, x):
    return {"id": vid, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": 2, "h": 3}


def _vis(vid, typ, title, dims, meas, x, y, w, h, limit, sort=None):
    v = {"id": vid, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def _page(pid, name, status, kpis, bucket_title, site_meas, table_title, dims, sort):
    p = pid[1:]
    slicers = [{"dim": k} for k in ("cal_date", "rdc_code", "recv", "x_site_st", "x_aging", "vehicle", "transporter")]
    visuals = [_kpi("%sk%d" % (p, i), t, m, i * 2) for i, (t, m) in enumerate(kpis)] + [
        {"id": "lastref_" + pid, "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
         "x": 10, "y": 0, "w": 2, "h": 3, "totals": False},
        _vis(p + "b1", "donut", bucket_title, ["x_aging"], ["exits"], 0, 3, 3, 6, 10),
        _vis(p + "b2", "donut", "Gate exits by RDC", ["rdc_code"], ["exits"], 3, 3, 3, 6, 10),
        _vis(p + "b3", "table", "Receiving site wise", ["x_site_cd", "x_site_nm", "x_site_st"], site_meas, 6, 3, 6, 6, 500,
             ("exits", "desc")),
        dict(_vis(p + "t1", "table", table_title, dims, FIGS, 0, 9, 12, 16, 5000, sort),
             colOrder=[k for k in ORDER if k in dims or k in FIGS])]
    return {"id": pid, "name": name, "slicers": slicers, "visuals": visuals,
            # OTHER = no receiving site: scrap sold to a vendor (SCRAP, SCRAP_DC_BORA ...), never gate-entered, not in the sheets
            "filters": [{"dim": "entry_status", "op": "in", "values": [status]},
                        {"dim": "x_site_st", "op": "not_in", "values": ["OTHER"]}]}


def pages():
    pend = _page("dpend", "DISPATCH PENDING", "PENDING",
                 [("In transit (gate exits)", "exits"), ("Over aged", "x_overaged"), ("TOT-HU", "x_hu"), ("QTY", "x_qty"),
                  ("VAL", "x_val")],
                 "In transit vs budget delivery date", ["exits", "x_overaged", "x_hu", "x_val", "x_over_days"],
                 "RDC TO DIS - IN TRANSIT PENDING (DC DISPATCH REPORT format)", SHEET, ("x_over_days", "desc"))
    done = _page("ddone", "DISPATCH DONE", "RECEIVED",
                 [("Delivered (gate exits)", "exits"), ("Delivered after budget", "x_overaged"), ("TOT-HU", "x_hu"),
                  ("QTY", "x_qty"), ("VAL", "x_val")],
                 "Delivered vs budget delivery date", ["exits", "x_overaged", "x_hu", "x_val", "avg_tat"],
                 "RDC TO DIS - IN TRANSIT DONE (DC DISPATCH REPORT format)", SHEET + DONE_EXTRA, ("x_exit_dt", "desc"))
    return [pend, done]


def _dataset(cur):
    cur.execute("select dimensions, measures, source_object from bi.dataset where code = %s for update", (DS,))
    d = cur.fetchone()
    if not d:
        return None
    src = (d["source_object"] or "").replace('"', "").strip().upper()
    if src not in (OLD_VIEW, VIEW):
        log.warning("rdc_gate_exit_pend_done: %s reads %s - not changed", DS, d["source_object"])
        return None
    dims = d["dimensions"] if isinstance(d["dimensions"], list) else json.loads(d["dimensions"] or "[]")
    meas = d["measures"] if isinstance(d["measures"], list) else json.loads(d["measures"] or "[]")
    # the x_* fields / figures are this module's: kept as defined here (added, or put back when changed)
    mine_d, mine_m = {x["key"] for x in DIMS}, {x["key"] for x in MEAS}
    new_d = [x for x in dims if x["key"] not in mine_d] + DIMS
    new_m = [x for x in meas if x["key"] not in mine_m] + MEAS
    if new_d != dims or new_m != meas or src != VIEW:
        cur.execute("update bi.dataset set source_object = %s, dimensions = %s, measures = %s, updated_at = now() where code = %s",
                    (VIEW, json.dumps(new_d), json.dumps(new_m), DS))
        log.info("rdc_gate_exit_pend_done: %s -> %s, fields / figures set", DS, VIEW)
    cur.execute("select * from bi.dataset where code = %s", (DS,))
    return cur.fetchone()


def seed(cur):
    from .bi import validate_definition
    d = _dataset(cur)
    if not d:
        return
    cur.execute("select id, definition from bi.report where id = %s or (visibility = 'library' and name = %s)"
                " order by (id = %s) desc limit 1 for update", (DASH_ID, DASH_NAME, DASH_ID))
    r = cur.fetchone()
    if not r:
        return
    defn = r["definition"] if isinstance(r["definition"], dict) else json.loads(r["definition"])
    new = pages()
    ids = {p["id"] for p in new}
    old = [p for p in defn.get("pages", []) if p.get("id") not in ids]
    at = next((i + 1 for i, p in enumerate(old) if p.get("id") == "p1"), 0)   # after Summary
    out = dict(defn, pages=old[:at] + new + old[at:])
    if out == defn:
        return
    validate_definition(out, {"dimensions": d["dimensions"], "measures": d["measures"]})
    cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(out), r["id"]))
    log.info("rdc_gate_exit_pend_done: %s pages DISPATCH PENDING / DISPATCH DONE", DASH_NAME)
