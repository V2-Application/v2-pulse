"""B&M DASHBOARD (library report 6297b3ba, dataset bm_dashboard) - PRPO columns, 15-Dec-2026 (user: piyush).

The report and its dataset live only in the database (made in the report designer). This applies the user's change list at
start-up, once, from code (no console script):
  1. PRESENTATION: TOTAL PPT, DONE PPT and REJECTED PPT removed (PENDING PPT and ON HOLD PPT stay).
  2. PRESENTATION: + PEND > 3 DAYS, PEND > 7 DAYS, PEND > 30 DAYS (vendor + app PPTs still pending in SRM, by upload age).
  3. Every PR-PO month: REV PR and TTL DEL PEN hidden by default; the "+" on the month heading shows them (pulse-bmprpo.js).
  4. Every PR-PO month: + AUTO OTB after OTB (PR-PO MJ data, PULSE.PLN_VAR_PO_PR_PO_MJ - see the view SQL).
  5. PO PENDING: the 6 qty / value columns replaced by OVERDUE PO QTY / VAL and STATUS OVER AGEING QTY / VAL (T&A).
  6. DC SHORT QTY / VAL after PO PENDING (step 2, its own marker "bm_prpo_dc").
The Snowflake columns come from snowflake/bm-dashboards/32_bm_dashboard_prpo_cols.sql (applied 15-Dec-2026).

Runs once: the report definition gets the marker "bm_prpo": APPLIED, and a report that has it is never touched again, so
later edits in the designer are kept. The measures are added to the dataset only when missing. The old definition is
written to the API log at WARNING level (one line of JSON) before the update, for rollback.
Called from hero_catalog.seed in its own savepoint: any error is logged and changes nothing.
Every V2Pulse instance seeds at start-up, the DEV server included, and DEV uses the live database: a deploy to dev applies it.
"""
import copy
import json
import logging
import re

log = logging.getLogger("pulse")

RID = "6297b3ba-db95-41b6-b237-12af98ed21f3"
DS = "bm_dashboard"
VIEW = "V2RETAIL.PULSE.V_BI_BM_DASHBOARD"
APPLIED = "20261215"

NEW_MEASURES = (
    [{"key": "ppt_pend_gt%d" % n, "label": "PRESENTATION PEND > %d DAYS" % n, "col": "PPT_PEND_GT%d" % n,
      "agg": "sum", "format": "num", "time_agg": "last"} for n in (3, 7, 30)]
    + [{"key": "m%d_auto_otb" % n, "label": "PR-PO M%d AUTO OTB" % n, "col": "M%d_AUTO_OTB" % n,
        "agg": "sum", "format": "count", "time_agg": "last"} for n in range(6)]
    + [{"key": k, "label": lab, "col": k.upper(), "agg": "sum", "format": "count", "time_agg": "last"} for k, lab in (
        ("overdue_po_qty", "PO PENDING OVERDUE PO QTY (K)"),
        ("overdue_po_val", "PO PENDING OVERDUE PO VAL (L)"),
        ("stat_ovr_aging_qty", "PO PENDING STATUS OVER AGEING QTY (K)"),
        ("stat_ovr_aging_val", "PO PENDING STATUS OVER AGEING VAL (L)"))]
)
DROP_PPT = {"ppt_v_total", "ppt_v_done", "ppt_v_rejected"}
OLD_PO = {"po_ttl_qty", "po_ttl_val", "po_td_qty", "po_td_val", "po_mth_qty", "po_mth_val"}
PPT_NEW = (("ppt_pend_gt3", "PEND > 3 DAYS"), ("ppt_pend_gt7", "PEND > 7 DAYS"), ("ppt_pend_gt30", "PEND > 30 DAYS"))
PO_NEW = (("overdue_po_qty", "OVERDUE PO QTY"), ("overdue_po_val", "OVERDUE PO VAL"),
          ("stat_ovr_aging_qty", "STATUS OVER AGEING QTY"), ("stat_ovr_aging_val", "STATUS OVER AGEING VAL"))
HIDE = re.compile(r"^m\d_(rev_pr|del_pend)$")
OTB = re.compile(r"^m(\d)_otb$")


def transform(defn: dict) -> tuple[dict, int]:
    """The changed definition and how many tables changed (0 = nothing to do)."""
    out_def = copy.deepcopy(defn)
    changed = 0
    for page in out_def.get("pages") or []:
        for v in page.get("visuals") or []:
            tree = v.get("tree")
            if not tree or not isinstance(tree.get("columns"), list):
                continue
            if any(re.match(r"^m\d_auto_otb$", c.get("key", "")) for c in tree["columns"]):
                continue
            cols, po_done = [], False
            for c in tree["columns"]:
                k = c.get("key", "")
                if k in DROP_PPT:
                    continue
                if k in OLD_PO:
                    if not po_done:
                        cols.extend({"key": nk, "band": c.get("band"), "label": nl} for nk, nl in PO_NEW)
                        po_done = True
                    continue
                if HIDE.match(k):
                    cols.append({**c, "hidden": True})
                    continue
                cols.append(c)
                if k == "ppt_v_hold":
                    cols.extend({"key": nk, "band": c.get("band"), "label": nl} for nk, nl in PPT_NEW)
                m = OTB.match(k)
                if m:
                    cols.append({"key": "m%s_auto_otb" % m.group(1), "band": c.get("band"), "label": "AUTO OTB"})
            meas = [k for k in (v.get("measures") or []) if k not in DROP_PPT and k not in OLD_PO]
            meas += [c["key"] for c in cols if c["key"] not in meas]
            tree["columns"], v["measures"] = cols, meas
            changed += 1
    return out_def, changed


def seed(cur):
    _step1(cur)
    _step2_dc_short(cur)


# ---------------------------------------------------------------- step 2 (15-Dec-2026, later the same day)
# User: DC SHORT after the PO PENDING columns, from the PR-PO MJ data (PULSE.PLN_VAR_PO_PR_PO_MJ, current month) - the view
# columns DC_SHORT_QTY ('000) / DC_SHORT_VAL (lakh). BGT VS ACT STOCK follows when its source is known. Own marker, runs once.
APPLIED_DC = "20261215"
DC_MEASURES = [
    {"key": "dc_short_qty", "label": "DC SHORT QTY (K)", "col": "DC_SHORT_QTY", "agg": "sum", "format": "count", "time_agg": "last"},
    {"key": "dc_short_val", "label": "DC SHORT VAL (L)", "col": "DC_SHORT_VAL", "agg": "sum", "format": "count", "time_agg": "last"},
]
DC_COLS = (("dc_short_qty", "QTY"), ("dc_short_val", "VAL"))


def add_dc_short(defn: dict) -> tuple[dict, int]:
    """DC SHORT QTY / VAL right after the last PO PENDING column of every table that has PO PENDING."""
    out_def = copy.deepcopy(defn)
    changed = 0
    for page in out_def.get("pages") or []:
        for v in page.get("visuals") or []:
            cols = (v.get("tree") or {}).get("columns")
            if not isinstance(cols, list) or any(c.get("key") == "dc_short_qty" for c in cols):
                continue
            last = max((i for i, c in enumerate(cols) if c.get("band") == "PO PENDING"), default=None)
            if last is None:
                continue
            cols[last + 1:last + 1] = [{"key": k, "band": "DC SHORT", "label": lab} for k, lab in DC_COLS]
            meas = v.setdefault("measures", [])
            meas += [k for k, _ in DC_COLS if k not in meas]
            changed += 1
    return out_def, changed


def _step2_dc_short(cur):
    cur.execute("select definition from bi.report where id = %s", (RID,))
    rep = cur.fetchone()
    if not rep or (rep["definition"] or {}).get("bm_prpo") != APPLIED or rep["definition"].get("bm_prpo_dc") == APPLIED_DC:
        return
    cur.execute("select code, source_object, dimensions, measures from bi.dataset where code = %s for update", (DS,))
    ds = cur.fetchone()
    if not ds or ds["source_object"] != VIEW:
        return
    have = {m["key"] for m in ds["measures"]}
    add = [m for m in DC_MEASURES if m["key"] not in have]
    if add:
        cur.execute("update bi.dataset set measures = %s, updated_at = now() where code = %s",
                    (json.dumps(ds["measures"] + add), DS))
        ds = {**ds, "measures": ds["measures"] + add}
    new_def, n = add_dc_short(rep["definition"])
    new_def["bm_prpo_dc"] = APPLIED_DC
    from .bi import validate_definition
    validate_definition(new_def, ds)
    cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(new_def), RID))
    log.warning("bm_dashboard_prpo: DC SHORT applied - %d measures added, %d tables changed", len(add), n)


def _step1(cur):
    cur.execute("select definition from bi.report where id = %s", (RID,))
    rep = cur.fetchone()
    if not rep or (rep["definition"] or {}).get("bm_prpo") == APPLIED:
        return
    cur.execute("select code, source_object, dimensions, measures from bi.dataset where code = %s for update", (DS,))
    ds = cur.fetchone()
    if not ds or ds["source_object"] != VIEW:
        log.warning("bm_dashboard_prpo: dataset %s missing or not on %s - not applied", DS, VIEW)
        return
    have = {m["key"] for m in ds["measures"]}
    add = [m for m in NEW_MEASURES if m["key"] not in have]
    if add:
        cur.execute("update bi.dataset set measures = %s, updated_at = now() where code = %s",
                    (json.dumps(ds["measures"] + add), DS))
        ds = {**ds, "measures": ds["measures"] + add}
    new_def, n = transform(rep["definition"])
    new_def["bm_prpo"] = APPLIED
    from .bi import validate_definition
    validate_definition(new_def, ds)          # raises -> the savepoint rolls back, nothing changes
    log.warning("bm_dashboard_prpo: old definition of report %s (rollback): %s", RID, json.dumps(rep["definition"]))
    cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(new_def), RID))
    log.warning("bm_dashboard_prpo: applied - %d measures added, %d tables changed", len(add), n)
