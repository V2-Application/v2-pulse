"""Audit Cockpit (/audit/cockpit): the audit exception deck in the CEO Cockpit's style, in Audit > AUDIT-COCKPIT.

One line per LIVE audit parameter of GOLD.AUDIT_COCKPIT_PARAM (in-transit legs, V01, C article, negative, banking,
cashier, 0003, PRD 0005, scrap); each line shows its gap count in the parameter's own unit (HU / locations / cases), the
locations behind it and the value, for Open now (snapshot parameters) / TD / L-7D / MTD / YTD. A click lists the
locations. Numbers: Snowflake PULSE.AUD_CKPT_META / NUMS / LOC, small tables built from V_AUD_COCKPIT_SUMMARY / _LOCATION after
each GOLD.AUDIT_COCKPIT_GAP refresh (08 / 12 / 16 IST), so the page reads in about a second. Company level, zone filter optional; the gate is reports.view (same as the other Audit reports)."""
import logging
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException

from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/audit-cockpit", tags=["audit"])
VIEW = require("reports.view")
# small tables rebuilt by PULSE.SP_AUD_CKPT_SNAP (task GOLD.TASK_AUD_CKPT_SNAP, 15 min after each GOLD.TASK_AUDIT_COCKPIT run)
META = "V2RETAIL.PULSE.AUD_CKPT_META"
NUMS = "V2RETAIL.PULSE.AUD_CKPT_NUMS"
LOCATION = "V2RETAIL.PULSE.AUD_CKPT_LOC"
CACHE_SECONDS = 900
PERIODS = {"OPEN": "OPEN", "TD": "TD", "L7D": "L_7D", "MTD": "MTD", "YTD": "YTD"}   # period -> column stem in the location view
ZONE_RE = re.compile(r"^[A-Za-z0-9 _-]{1,20}$")

TREE, FOLDER, REPORT_CODE = "dept:AUDIT", "REVIEW SCORE CARD", "audit-cockpit-page"   # was AUDIT-COCKPIT until 14-Dec-2026
OLD_REPORT = "746cf818-5d0a-4b99-8daa-3026e19fc299"   # the dynamic AUDIT COCKPIT report this page replaces in the folder


def _run(code, sql, binds, key, ctx, max_rows=5000):
    try:
        return gateway.run_sql(code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=max_rows,
                               bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e


def _rows(res):
    cols = [str(c).lower() for c in res["columns"]]
    return [dict(zip(cols, r)) for r in res["rows"]]


def _zone(zone):
    if zone and not ZONE_RE.match(zone):
        raise HTTPException(422, "Unknown zone.")
    return zone or None


@router.get("")
def cockpit(zone: str | None = None, ctx: Ctx = Depends(VIEW)):
    z = _zone(zone)
    # one small query over the pre-built tables (PULSE.SP_AUD_CKPT_SNAP): parameters, their numbers for the zone, the zone list
    cols = ", ".join(f"n.{p}_N, n.{p}_LOC, n.{p}_VAL" for p in PERIODS)
    res = _rows(_run("audck:cells", f"select m.PARAM_SEQ, m.PARAMETER, m.JOURNEY, m.SUB_PARAMETER, m.GAP_DEFINITION, m.METRIC, m.DATA_DATE,"
                     f" m.SOURCE_REPORT, m.NOTE, m.LAST_REFRESHED, m.SNAP, {cols},"
                     f" (select listagg(distinct ZONE, '|') within group (order by ZONE) from {NUMS} where ZONE not in ('ALL', 'NO ZONE')) ZONES"
                     f" from {META} m left join {NUMS} n on n.PARAM_SEQ = m.PARAM_SEQ and n.ZONE = coalesce(%(z)s, 'ALL') order by m.PARAM_SEQ",
                     {"z": z}, ["cells", z or ""], ctx, 100))
    out = [{"seq": int(m["param_seq"]), "parameter": m["parameter"], "journey": m["journey"] or "", "sub": m["sub_parameter"],
            "gap": m["gap_definition"], "metric": m["metric"], "snapshot": bool(m["snap"]), "data_date": m["data_date"],
            "source": m["source_report"], "note": m["note"],
            "cells": {p: {"n": m.get(p.lower() + "_n"), "loc": m.get(p.lower() + "_loc"), "val": m.get(p.lower() + "_val")} for p in PERIODS}}
           for m in res]
    zones = (res[0]["zones"] or "").split("|") if res and res[0]["zones"] else []
    return {"data": {"rows": out, "zones": zones, "zone": z, "refreshed": max((m["last_refreshed"] or "" for m in res), default="")}}


@router.get("/drill")
def drill(seq: int, period: str = "MTD", zone: str | None = None, ctx: Ctx = Depends(VIEW)):
    if period not in PERIODS or not 0 < seq < 1000:
        raise HTTPException(422, "Unknown drill.")
    z, c = _zone(zone), PERIODS[period]
    res = _run("audck:drill", f"select ZONE, REGION, CLUSTER, LOCATION, LOCATION_NAME, {c}_ITEMS ITEMS, {c}_VALUE VAL, OPEN_ITEMS, YTD_GAP_DAYS,"
               f" MAX_AGING_DAYS, LAST_GAP_DATE, DATA_DATE from {LOCATION}"
               f" where PARAM_SEQ = %(s)s and {c}_ITEMS > 0 and (%(z)s is null or ZONE = %(z)s) order by ITEMS desc, VAL desc nulls last",
               {"s": seq, "z": z}, ["drill", str(seq), period, z or ""], ctx)
    return {"data": {"seq": seq, "period": period, "zone": z, "rows": _rows(res), "truncated": res.get("truncated", False)}}


def seed(cur, rid=None):
    cur.execute("savepoint audck_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint audck_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint audck_seed")
        logging.getLogger("pulse").warning("audit_cockpit seed skipped: %s", e)


def _seed(cur):
    """A link to the page first in Audit > AUDIT-COCKPIT, and the old dynamic AUDIT COCKPIT report taken out of that folder
    (it stays in the catalog). Idempotent; does nothing until the Audit tree has that folder."""
    cur.execute("select id from nav.folder where section = 'reports' and tree = %s and lower(name) = lower(%s) and not is_archived"
                " order by (parent_id is null) desc, created_at limit 1", (TREE, FOLDER))
    f = cur.fetchone()
    if not f:
        return
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department','AUDIT','Data Platform','link','/audit/cockpit',%s)"
                " on conflict (code) do update set url = excluded.url, name = excluded.name, description = excluded.description",
                (REPORT_CODE, "Audit Cockpit", "Audit exceptions (in-transit, V01, C article, negative, banking, cashier, 0003, PRD 0005,"
                 " scrap) for Open / TD / L-7D / MTD / YTD in the CEO Cockpit style; click a count to see the locations.", ["Audit", "cockpit"]))
    cur.execute("select id from rpt.report where code = %s", (REPORT_CODE,))
    rep = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rep))
    if not cur.fetchone():
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,1)", (uuid.uuid4(), f["id"], rep))
    # the old dynamic report's library link (a rpt.report whose url opens /reports/dynamic/<id>) leaves every Audit folder
    cur.execute("delete from nav.item i using rpt.report r, nav.folder f where i.report_id = r.id and f.id = i.folder_id and f.tree = %s"
                " and r.url like %s", (TREE, "%/reports/dynamic/" + OLD_REPORT + "%"))
