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
30-Dec-2026 (V64150): HALTING_HRS, RUNNING_HRS, HALTING_LOCATION of the two tabs (_DC_HUB / _HUB_STORE only, the GPSFIX view does
not have them), right after PRODUCTIVITY. A column that already has its own label keeps its place.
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
HALT_COLS = (("HALTING_HRS", "HALTING HOURS", "number"),
             ("RUNNING_HRS", "RUNNING HOURS", "number"),
             ("HALTING_LOCATION", "HALTING LOCATION", "text"))
HALT_AFTER = "PRODUCTIVITY"


def add_halting(columns: list) -> tuple[list, list]:
    """The column list with the halting columns added / relabelled after PRODUCTIVITY, and the names changed."""
    out = [dict(c) for c in columns]
    changed, after = [], HALT_AFTER
    for name, label, typ in HALT_COLS:
        c = next((x for x in out if x.get("name") == name), None)
        if c is not None and c.get("label") not in (None, "", cat.label(name)):
            after = name                                               # labelled already (by this or an admin): left as it is
            continue
        if c is None:
            c = {"name": name, "key": False, "searchable": typ == "text", "filterable": True, "hidden": False, "type": typ}
        else:
            out.remove(c)
        c["label"] = label
        at = next((i for i, x in enumerate(out) if x.get("name") == after), len(out) - 1)
        out.insert(at + 1, c)
        after = name
        changed.append(name)
    return out, changed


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
        if not (m["source_object"] or "").replace('"', "").strip().upper().endswith("_GPSFIX"):
            new, more = add_halting(new)
            changed += more
        if changed:
            cur.execute("update mst.master set columns = %s, updated_at = now() where id = %s", (json.dumps(new), m["id"]))
            log.info("lorry_gps_cols: %s %s", code, ",".join(changed))
