"""VEHICLE HOLDING REPORT Dashboard - holding counted on every day a vehicle is inside (21-Dec-2026, V64150: "the holding vehicle count
is wrong, also it shows the wrong count after the date filter").

The dataset scm_logi_holding read V_SCM_LOGI_HOLDING_BI: one row per stay, dated by its IN day. A date filter therefore missed every
vehicle still holding from an earlier day (20-Dec: 69 vehicles shown, 90 holding; 21-Dec: 19 against 71) and put a multi-day stay's
hours all on its first day. It now reads V_SCM_LOGI_HOLDING_BI_DAY (snowflake/scm-vehicle/v_scm_logi_holding_bi_day.sql): one row per
stay per day it covers, that day's hours. Totals over all days stay the same (5,430 stays, 122 vehicles, 50,105 hrs on 21-Dec).

At start-up, idempotent, only while the dataset reads one of those two views:
  dataset   source -> the _DAY view; "Stays" = distinct STAY_ID (a 3-day stay is one stay); "Max holding hrs" = the whole stay's
            hours (STAY_HOLDING_HRS); + field "In time" (the stay's IN date-time)
  dashboard "Inside now" page, table "Vehicles inside a geofence now": one line per vehicle (vehicle, location, type, in time) with
            the stay's hours so far - by day it would list a vehicle once per day it has been inside
Undo: the dataset's source back to V_SCM_LOGI_HOLDING_BI, Stays = sum(STAY), Max = max(HOLDING_HRS); the table's dims back to
vehicle / location / loc_type / hold_date with hold_hrs.
Called from hero_catalog.seed in its own savepoint.
"""
import json
import logging

log = logging.getLogger("pulse")

DS = "scm_logi_holding"
OLD_VIEW = "V2RETAIL.PULSE.V_SCM_LOGI_HOLDING_BI"
VIEW = "V2RETAIL.PULSE.V_SCM_LOGI_HOLDING_BI_DAY"
DASH_ID = "8cb48028-a3f2-44e4-ad1e-60c905c3e603"
DASH_NAME = "VEHICLE HOLDING REPORT Dashboard"
IN_TIME = {"col": "IN_TIME", "key": "in_time", "type": "text", "group": "Status", "label": "In time"}
MEAS = {"stays": {"agg": "count_distinct", "col": "STAY_ID"},
        "max_hold": {"agg": "max", "col": "STAY_HOLDING_HRS"}}


def _dataset(cur):
    cur.execute("select dimensions, measures, source_object from bi.dataset where code = %s for update", (DS,))
    d = cur.fetchone()
    if not d:
        return None
    src = (d["source_object"] or "").replace('"', "").strip().upper()
    if src not in (OLD_VIEW, VIEW):
        log.warning("scm_logi_holding_day: %s reads %s - not changed", DS, d["source_object"])
        return None
    dims = d["dimensions"] if isinstance(d["dimensions"], list) else json.loads(d["dimensions"] or "[]")
    meas = d["measures"] if isinstance(d["measures"], list) else json.loads(d["measures"] or "[]")
    new_d = [x for x in dims if x["key"] != "in_time"] + [IN_TIME]
    new_m = [dict(x, **MEAS[x["key"]]) if x["key"] in MEAS else x for x in meas]
    if new_d != dims or new_m != meas or src != VIEW:
        cur.execute("update bi.dataset set source_object = %s, dimensions = %s, measures = %s, updated_at = now() where code = %s",
                    (VIEW, json.dumps(new_d), json.dumps(new_m), DS))
        log.info("scm_logi_holding_day: %s -> %s", DS, VIEW)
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
    out = json.loads(json.dumps(defn))
    for p in out.get("pages", []):
        for v in p.get("visuals", []):
            if v.get("id") == "n3":
                v.update({"title": "Vehicles inside a geofence now (holding hrs so far)",
                          "dims": ["vehicle", "location", "loc_type", "in_time"], "measures": ["max_hold"],
                          "sort": {"by": "max_hold", "dir": "desc"}})
    if out == defn:
        return
    validate_definition(out, {"dimensions": d["dimensions"], "measures": d["measures"]})
    cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(out), r["id"]))
    log.info("scm_logi_holding_day: %s Inside now table", DASH_NAME)
