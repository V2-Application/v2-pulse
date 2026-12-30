"""VEHICLE IN OUT - STORE / HUB / DC (2 KM GEOFENCE), HUB tab - "HU QTY" in "Hubs - vehicle halts" (30-Dec-2026, V64150: "add the hu
qty column").

HU QTY = the HUs the truck brought to that hub: packages (LIKP.ANZPK) of the deliveries on its SAP gate exits to the hub. Worked out in
Snowflake, column HU_QTY of the dataset's view (snowflake/scm-vehicle/v_scm_vehicle_halt_in_out_hu_qty.sql).

At start-up, idempotent: measure "HU QTY" on the dataset + the column in front of the minutes in the HUB table. Nothing is written until
the view has HU_QTY, so a deploy before the Snowflake step cannot break the table.
Undo: take hu_qty out of the table's measures, then out of the dataset's measures.
Called from hero_catalog.seed in its own savepoint, after scm_geofence_vehicle_of.
"""
import json
import logging

from .scm_geofence_vehicle_of import DASH_ID, DS, VIEW

log = logging.getLogger("pulse")

KEY = "hu_qty"
MEASURE = {"agg": "sum", "col": "HU_QTY", "key": KEY, "label": "HU QTY", "format": "count"}
TABLE = "hub_det"


def with_measure(measures):
    return measures if any(m["key"] == KEY for m in measures) else measures + [MEASURE]


def with_column(defn):
    """A copy of the layout with HU QTY in the HUB halts table."""
    out = json.loads(json.dumps(defn))
    for p in out.get("pages", []):
        for v in p.get("visuals", []):
            if v.get("id") == TABLE and KEY not in (v.get("measures") or []):
                v["measures"] = [KEY] + (v.get("measures") or [])
    return out


def _view_ready():
    from .mis_explorer_engine import make_reader
    try:
        read, _ = make_reader("scm-geofence-hu-qty")
        read("select HU_QTY from %s limit 1" % VIEW, None)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("scm_geofence_hu_qty: %s has no HU_QTY yet - not changed (%s)", VIEW, str(e)[:120])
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
    log.info("scm_geofence_hu_qty: HU QTY on %s", DASH_ID)
