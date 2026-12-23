"""SCM > LOG-OPS > FLEET MANAGEMENT: FLEET - Vehicle Online Paper Master (dynamic report a1497f6c-..., dataset
scm_fleet_vehicle_paper), 23-Dec-2026.

The report and its dataset were made through the admin API on 06-Nov (not by a seed). Until 23-Dec they read only the 06-Nov load
of the SCM Excel. Now V2RETAIL.PULSE.V_SCM_VEHICLE_PAPER_MASTER (snowflake/scm-fleet-compliance/) takes the online paper dates
from the Vehicle Log app (transport.v2retail.net, Supabase evlog vehicles / drivers, pulled into BRONZE.SCM_GPS_APP_RAW at 02:30
and 12:00 IST) and keeps the Excel columns the app does not have. Every daily copy has two kinds of rows:
  ROW_TYPE VEHICLE - one per vehicle, APP_STATUS = ACTIVE / INACTIVE / NOT IN APP ('BEFORE APP SYNC' on days before 23-Dec);
  ROW_TYPE ALERT   - the app's Compliance screen row for row: active vehicles' insurance / road tax / fitness / pollution and
                     active drivers' licence with under 30 days left (EXPIRED < 0, URGENT 0-15, WARNING = the app's SOON, 16-29).

This seed (on every deploy, idempotent):
  * adds the new fields to the dataset (by key; the 06-Nov fields are left as they are),
  * once (marker definition.fleet_comp = 1): puts a COMPLIANCE tab first - one stat per paper, the paper x status grid, and a
    bar per box ("INSURANCE - EXPIRED") that filters the list when clicked (V2Pulse stat cards are not clickable; bars are) -
    and gives the old tabs a filter to vehicle rows of active app vehicles, so their numbers stay one row per vehicle.
"""
import json

from .bi_catalog import D, M, V

REPORT_ID = "a1497f6c-b646-403d-8c69-6162f645d478"
DS_CODE = "scm_fleet_vehicle_paper"
MARK = "fleet_comp"

NEW_DIMS = [
    D("row_type", "ROW TYPE", "ROW_TYPE", group="Parameter"),
    D("app_status", "VEHICLE LOG APP STATUS", "APP_STATUS", group="Parameter"),
    D("paper", "PAPER", "PAPER", group="Compliance"),
    D("alert_status", "ALERT STATUS", "ALERT_STATUS", group="Compliance"),
    D("alert_box", "PAPER - STATUS", "ALERT_BOX", group="Compliance"),
    D("driver_name", "DRIVER NAME", "DRIVER_NAME", group="Compliance"),
    D("doc_no", "DOCUMENT NO", "DOC_NO", group="Compliance"),
    D("expiry_date", "EXPIRY DATE", "EXPIRY_DATE", "date", group="Compliance"),
]
NEW_MEAS = [
    M("a_all", "ALERTS", "A_ALL", fmt="count"),
    M("a_exp", "EXPIRED", "A_EXP", fmt="count"),
    M("a_urg", "URGENT (0-15 DAYS)", "A_URG", fmt="count"),
    M("a_warn", "SOON (16-29 DAYS)", "A_WARN", fmt="count"),
    M("a_ins", "INSURANCE", "A_INS", fmt="count"),
    M("a_tax", "ROAD TAX", "A_TAX", fmt="count"),
    M("a_fit", "FITNESS TEST", "A_FIT", fmt="count"),
    M("a_puc", "POLLUTION CERT.", "A_PUC", fmt="count"),
    M("a_dl", "DRIVER LICENSE", "A_DL", fmt="count"),
    M("x_days_left", "DAYS LEFT", "DAYS_LEFT", agg="min", fmt="count"),
]

VEHICLE_ROWS = [{"dim": "row_type", "op": "in", "values": ["VEHICLE"]},
                {"dim": "app_status", "op": "not_in", "values": ["INACTIVE", "NOT IN APP"]}]

COMP_PAGE = {
    "id": "p_comp", "name": "COMPLIANCE (VEHICLE LOG APP)",
    "filters": [{"dim": "row_type", "op": "in", "values": ["ALERT"]}],
    "slicers": [{"dim": "as_of_date"}, {"dim": "paper"}, {"dim": "alert_status"}, {"dim": "station"}],
    "visuals": [
        V("p_comp_k0", "kpi", "TOTAL ALERTS", 0, 0, 2, 2, measures=["a_all"]),
        V("p_comp_k1", "kpi", "INSURANCE", 2, 0, 2, 2, measures=["a_ins"]),
        V("p_comp_k2", "kpi", "ROAD TAX", 4, 0, 2, 2, measures=["a_tax"]),
        V("p_comp_k3", "kpi", "FITNESS TEST", 6, 0, 2, 2, measures=["a_fit"]),
        V("p_comp_k4", "kpi", "POLLUTION CERT.", 8, 0, 2, 2, measures=["a_puc"]),
        V("p_comp_k5", "kpi", "DRIVER LICENSE", 10, 0, 2, 2, measures=["a_dl"]),
        V("p_comp_m1", "matrix", "PAPER x STATUS (as in the Vehicle Log app: EXPIRED / URGENT 0-15 D / SOON 16-29 D)",
          0, 2, 5, 7, dims=["paper", "alert_status"], measures=["a_all"]),
        V("p_comp_c1", "bar", "CLICK A BAR TO LIST THOSE PAPERS (red = expired, urgent = 0-15 days, soon = 16-29 days)",
          5, 2, 7, 7, dims=["alert_box"], measures=["a_exp", "a_urg", "a_warn"], sort={"by": "alert_box", "dir": "asc"},
          limit=50),
        V("p_comp_t1", "table", "COMPLIANCE ALERTS (most overdue first)", 0, 9, 12, 13,
          dims=["paper", "alert_status", "vehicle_no", "driver_name", "doc_no", "expiry_date", "station"],
          measures=["x_days_left"], sort={"by": "x_days_left", "dir": "asc"}, limit=1000),
    ],
}

COLORS = {"a_all": {"good": "down", "at": [0]}, "a_exp": {"good": "down", "at": [0]},
          "a_urg": {"good": "down", "at": [0]}, "a_warn": {"good": "down", "at": [0, 1000000]},
          "a_ins": {"good": "down", "at": [0]}, "a_tax": {"good": "down", "at": [0]}, "a_fit": {"good": "down", "at": [0]},
          "a_puc": {"good": "down", "at": [0]}, "a_dl": {"good": "down", "at": [0]}}

DESCRIPTION = ("Fleet vehicle papers. Online paper dates from the Vehicle Log app (transport.v2retail.net), pulled into Snowflake "
               "02:30 and 12:00 IST, daily copy 07:30 IST; rent, avg km, physical papers, tools and NP AUTH from the SCM Excel "
               "V2 MASTER. COMPLIANCE tab = the app's Compliance screen (active vehicles and drivers): EXPIRED, URGENT 0-15 days, "
               "SOON 16-29 days per paper - click a bar to list those papers. Other tabs: active vehicles. "
               "Export CSV: http://datacenter.v2rd.com:8875/masters/view/scm-fleet-vehicle-paper-master")
REFRESH = ("Vehicle Log app (Supabase evlog vehicles / drivers) -> BRONZE.SCM_GPS_APP_RAW at 02:30 and 12:00 IST "
           "(SRM_OPS.SP_SCM_GPS_PULL full); daily copy GOLD.SCM_VEHICLE_PAPER_DAILY 07:30 IST (GOLD.TASK_SCM_FLEET_DAILY). "
           "Rent / physical papers / tools: the SCM Excel loaded into Snowflake (reloaded when SCM updates it).")


def merge_dataset(dims: list, meas: list) -> tuple[list, list, bool]:
    """The dataset's fields with ours added by key; changed = something was added."""
    have_d, have_m = {x["key"] for x in dims}, {x["key"] for x in meas}
    add_d = [x for x in NEW_DIMS if x["key"] not in have_d]
    add_m = [x for x in NEW_MEAS if x["key"] not in have_m]
    return dims + add_d, meas + add_m, bool(add_d or add_m)


def merge_report(defn: dict) -> tuple[dict, bool]:
    """The report definition with the COMPLIANCE tab first and the old tabs on vehicle rows. Once only."""
    if defn.get(MARK):
        return defn, False
    out = json.loads(json.dumps(defn))
    pages = [p for p in out.get("pages") or [] if p.get("id") != COMP_PAGE["id"]]
    for p in pages:
        keep = [f for f in p.get("filters") or [] if f.get("dim") not in ("row_type", "app_status")]
        p["filters"] = VEHICLE_ROWS + keep
    out["pages"] = [json.loads(json.dumps(COMP_PAGE))] + pages
    out["colors"] = {**(out.get("colors") or {}), **COLORS}
    out[MARK] = 1
    return out, True


def seed(cur):
    cur.execute("select dimensions, measures from bi.dataset where code = %s for update", (DS_CODE,))
    d = cur.fetchone()
    if not d:
        return                                   # not on this database (dev / test): nothing to change
    dims, meas, changed = merge_dataset(d["dimensions"] or [], d["measures"] or [])
    if changed:
        cur.execute("update bi.dataset set dimensions = %s, measures = %s, description = %s, refresh_note = %s,"
                    " updated_at = now() where code = %s",
                    (json.dumps(dims), json.dumps(meas),
                     "One row per fleet vehicle per day (AS OF DATE, ROW TYPE VEHICLE): online paper dates from the Vehicle Log "
                     "app, other columns from the SCM Excel V2 MASTER; plus ROW TYPE ALERT rows = the app's Compliance screen "
                     "(papers and driver licences with under 30 days left). Source V2RETAIL.PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY.",
                     REFRESH, DS_CODE))
    cur.execute("select definition from bi.report where id = %s for update", (REPORT_ID,))
    r = cur.fetchone()
    if not r:
        return
    defn, changed = merge_report(r["definition"] or {})
    if changed:
        cur.execute("update bi.report set definition = %s, description = %s, updated_at = now() where id = %s",
                    (json.dumps(defn), DESCRIPTION, REPORT_ID))
