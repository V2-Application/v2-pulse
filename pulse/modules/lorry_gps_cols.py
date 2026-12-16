"""WAREHOUSE > LORRY RUNNING KM masters - 3 columns of the 16-Dec-2026 GPS fix (user: piyush).

The views V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX / _DC_HUB / _HUB_STORE (snowflake/scm-vehicle/
v_scm_lorry_running_km_tabs.sql) got three columns at the end:
  IALERT_LORRY    Y = the lorry had iAlert GPS km in the 7 days before (its km for the day is GPS PENDING until iAlert loads)
  SAP_GATE_EXITS  SAP gate exits (YWM_GENR, ZGEHD) of the lorry that day
  SAP_FIRST_EXIT  HH:MI of the first SAP gate exit that day
The 07:45 masters_profile job would add them with machine labels ("Ialert lorry"); this adds them at start-up with
readable labels. Idempotent, no marker: a missing column is appended at the end, and a label is set only while it is
still the automatic one, so an admin's own label or hidden flag is never changed. Masters that do not exist, or that
read another view (which would not have these columns), are skipped.
Called from hero_catalog.seed in its own savepoint.
"""
import json
import logging

from . import masters_catalog as cat

log = logging.getLogger("pulse")

VIEWS = {"V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_" + v for v in ("GPSFIX", "DC_HUB", "HUB_STORE")}
CODES = ("scm-lorry-running-km", "scm-lorry-running-km-dc-hub", "scm-lorry-running-km-hub-store")
COLS = (("IALERT_LORRY", "IALERT LORRY (Y/N)", "text"),
        ("SAP_GATE_EXITS", "SAP GATE EXITS", "number"),
        ("SAP_FIRST_EXIT", "SAP FIRST EXIT", "text"))


def add_columns(columns: list) -> tuple[list, list]:
    """The column list with the 3 columns added / relabelled, and the names changed."""
    out = [dict(c) for c in columns]
    by_name = {c.get("name"): c for c in out}
    changed = []
    for name, label, typ in COLS:
        c = by_name.get(name)
        if c is None:
            out.append({"name": name, "label": label, "key": False, "searchable": typ == "text",
                        "filterable": True, "hidden": False, "type": typ})
            changed.append(name)
        elif c.get("label") in (None, "", cat.label(name)) and c.get("label") != label:
            c["label"] = label
            changed.append(name)
    return out, changed


def seed(cur):
    for code in CODES:
        cur.execute("select id, columns, source_object from mst.master where code = %s for update", (code,))
        m = cur.fetchone()
        if not m:
            continue
        if (m["source_object"] or "").replace('"', "").strip().upper() not in VIEWS:
            log.warning("lorry_gps_cols: %s reads %s, not a view with the new columns - skipped", code, m["source_object"])
            continue
        cols = m["columns"] if isinstance(m["columns"], list) else json.loads(m["columns"] or "[]")
        new, changed = add_columns(cols)
        if changed:
            cur.execute("update mst.master set columns = %s, updated_at = now() where id = %s", (json.dumps(new), m["id"]))
            log.info("lorry_gps_cols: %s %s", code, ",".join(changed))
