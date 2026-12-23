"""VEHICLE IN OUT - STORE / HUB / DC (2 KM GEOFENCE) - is the vehicle V2's own, and if not, whose (21-Dec-2026, V64150: "add a column:
vehicle is of V2 or from transport"; then "I need the transporter name instead of only TRANSPORT").

The dataset scm_store_geofence_in_out read V_SCM_VEHICLE_HALT_IN_OUT_FILLED. It now reads V_SCM_VEHICLE_HALT_IN_OUT_OWNER
(snowflake/scm-vehicle/v_scm_vehicle_halt_in_out_owner.sql): the same rows plus VEHICLE_OF ('V2' when the vehicle is in the V2 vehicle
master, else its transporter's name from SAP gate exits, 'TRANSPORT' when none is known) and TRANSPORTER.

At start-up, idempotent, only while the dataset reads one of those two views:
  dataset   source -> the _OWNER view; + fields "V2 / TRANSPORTER" (vehicle_of) and "TRANSPORTER" (transporter)
  dashboard STORE / HUB / DC pages: "V2 / TRANSPORTER" right after "Vehicle" in the vehicle-halts table, and a slicer on it
Undo: the dataset's source back to V_SCM_VEHICLE_HALT_IN_OUT_FILLED, drop the two fields, the columns and the slicer.
Called from hero_catalog.seed in its own savepoint.
"""
import json
import logging

log = logging.getLogger("pulse")

DS = "scm_store_geofence_in_out"
OLD_VIEW = "V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT_FILLED"
VIEW = "V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT_OWNER"
DASH_ID = "9a38d9af-5bd5-455e-8aa0-3bf602d1b2c6"
NEW_DIMS = [{"col": "VEHICLE_OF", "key": "vehicle_of", "type": "text", "group": "Vehicle", "label": "V2 / TRANSPORTER"},
            {"col": "TRANSPORTER", "key": "transporter", "type": "text", "group": "Vehicle", "label": "TRANSPORTER"}]
KEYS = [x["key"] for x in NEW_DIMS]
TABLE_KEYS = ["vehicle_of"]   # "V2" or the transporter's name; TRANSPORTER stays a field only (it repeats the name)


def _dataset(cur):
    cur.execute("select dimensions, measures, source_object from bi.dataset where code = %s for update", (DS,))
    d = cur.fetchone()
    if not d:
        return None
    src = (d["source_object"] or "").replace('"', "").strip().upper()
    if src not in (OLD_VIEW, VIEW):
        log.warning("scm_geofence_vehicle_of: %s reads %s - not changed", DS, d["source_object"])
        return None
    dims = d["dimensions"] if isinstance(d["dimensions"], list) else json.loads(d["dimensions"] or "[]")
    rest = [x for x in dims if x["key"] not in KEYS]
    # the new fields sit with the other Vehicle fields, after "Vehicle"
    at = next((i + 1 for i, x in enumerate(rest) if x["key"] == "vehicle_no"), len(rest))
    new_d = rest[:at] + NEW_DIMS + rest[at:]
    if new_d != dims or src != VIEW:
        cur.execute("update bi.dataset set source_object = %s, dimensions = %s, updated_at = now() where code = %s",
                    (VIEW, json.dumps(new_d), DS))
        log.info("scm_geofence_vehicle_of: %s -> %s", DS, VIEW)
    cur.execute("select * from bi.dataset where code = %s", (DS,))
    return cur.fetchone()


def seed(cur):
    from .bi import validate_definition
    d = _dataset(cur)
    if not d:
        return
    cur.execute("select id, definition from bi.report where id = %s for update", (DASH_ID,))
    r = cur.fetchone()
    if not r:
        return
    defn = r["definition"] if isinstance(r["definition"], dict) else json.loads(r["definition"])
    out = json.loads(json.dumps(defn))
    for p in out.get("pages", []):
        sl = p.setdefault("slicers", [])
        if not any(s.get("dim") == "vehicle_of" for s in sl):
            at = next((i + 1 for i, s in enumerate(sl) if s.get("dim") == "vehicle_no"), len(sl))
            sl.insert(at, {"dim": "vehicle_of"})
        for v in p.get("visuals", []):
            dims = v.get("dims") or []
            if v.get("type") == "table" and "vehicle_no" in dims and "driver_name" in dims:
                rest = [k for k in dims if k not in KEYS]
                at = rest.index("vehicle_no") + 1
                v["dims"] = rest[:at] + TABLE_KEYS + rest[at:]
    if out == defn:
        return
    validate_definition(out, {"dimensions": d["dimensions"], "measures": d["measures"]})
    cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(out), r["id"]))
    log.info("scm_geofence_vehicle_of: V2 / TRANSPORT columns on %s", DASH_ID)
