"""VEHICLE IN OUT - STORE / HUB / DC (2 KM GEOFENCE) - "HU QTY" in the vehicle halts table of every tab, "HU OUT" in the DC one
(30-Dec-2026, V64150: "add the hu qty column", hub tab; 31-Dec-2026: "add hu qty in store and dc tab").

HU QTY = the HUs the truck brought there: packages (LIKP.ANZPK) of the deliveries on its SAP gate exits to the store / hub / DC.
HU OUT = the HUs it was loaded with at the DC: the same count on its gate exits from the DC. Both are worked out in Snowflake, columns
HU_QTY and HU_OUT of the dataset's view (snowflake/scm-vehicle/v_scm_vehicle_halt_in_out_hu_qty.sql).

At start-up, idempotent: the measures on the dataset + the columns in front of the minutes in the halts tables. Nothing is written until
the view has both columns, so a deploy before the Snowflake step cannot break the tables.
Undo: take the keys out of the tables' measures, then out of the dataset's measures.
Called from hero_catalog.seed in its own savepoint, after scm_geofence_vehicle_of.
"""
import json
import logging

from .scm_geofence_vehicle_of import DASH_ID, DS, VIEW

log = logging.getLogger("pulse")

MEASURES = [{"agg": "sum", "col": "HU_QTY", "key": "hu_qty", "label": "HU QTY", "format": "count"},
            {"agg": "sum", "col": "HU_OUT", "key": "hu_out", "label": "HU OUT", "format": "count"}]
TABLES = {"store_det": ["hu_qty"], "hub_det": ["hu_qty"], "dc_det": ["hu_qty", "hu_out"]}


def with_measure(measures):
    have = {m["key"] for m in measures}
    return measures + [m for m in MEASURES if m["key"] not in have]


def with_column(defn):
    """A copy of the layout with the HU columns in the halts tables."""
    out = json.loads(json.dumps(defn))
    for p in out.get("pages", []):
        for v in p.get("visuals", []):
            keys = TABLES.get(v.get("id"), [])
            old = v.get("measures") or []
            if any(k not in old for k in keys):
                v["measures"] = keys + [k for k in old if k not in keys]
    return out


def _view_ready():
    from .mis_explorer_engine import make_reader
    try:
        read, _ = make_reader("scm-geofence-hu-qty")
        read("select HU_QTY, HU_OUT from %s limit 1" % VIEW, None)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("scm_geofence_hu_qty: %s has no HU_QTY / HU_OUT yet - not changed (%s)", VIEW, str(e)[:120])
        return False


def _js(x):
    return x if isinstance(x, (dict, list)) else json.loads(x or "[]")


def seed(cur):
    from .bi import validate_definition
    cur.execute("select dimensions, measures, source_object from bi.dataset where code = %s for update", (DS,))
    d = cur.fetchone()
    cur.execute("select id, definition from bi.report where id = %s for update", (DASH_ID,))
    r = cur.fetchone()
    if not d or not r or (d["source_object"] or "").replace('"', "").strip().upper() != VIEW:
        return
    old_m, defn = _js(d["measures"]), _js(r["definition"])
    new_m, out = with_measure(old_m), with_column(defn)
    if (new_m == old_m and out == defn) or not _view_ready():
        return
    validate_definition(out, {"dimensions": _js(d["dimensions"]), "measures": new_m})
    cur.execute("update bi.dataset set measures = %s, updated_at = now() where code = %s", (json.dumps(new_m), DS))
    cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(out), r["id"]))
    log.info("scm_geofence_hu_qty: HU QTY / HU OUT on %s", DASH_ID)
