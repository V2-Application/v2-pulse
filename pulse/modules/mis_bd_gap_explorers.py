"""The 14 BD gap reports as MIS Excel grids (24-Dec-2026: "gap report in gap report formats", "I want all in Excel view"):
/mis/bd-gap?rpt=<report>-<sheet>, e.g. b02-pending, one grid per sheet, shown inside the reports of BD > SUB DEPT > ROUTING (GAP) by
pulse/static/assets/pulse-bdrouting.js. Formats: bd_gap_formats.py. Grid: the factory of mis_bd_routing_explorers.py.

DATA: V2RETAIL.PULSE.V_RTG_BD_GAP_FMT - the gap reports of the routing portal only, no Excel; loaded about 09:10, 13:10, 17:10, 20:10 IST.
"""
import collections
import datetime

from . import bd_gap_formats as F
from .mis_bd_routing_explorers import BLACK, SCH, _make, _one

VIEW = f"{SCH}.V_RTG_BD_GAP_FMT"
API = "/api/v1/mis/bd-gap"


def _month(offset):
    """The portal's opening-month columns: @-1 = last month, @0 = this month ..., as DEC-26."""
    t = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
    y, m = divmod(t.year * 12 + t.month - 1 + offset, 12)
    return datetime.date(y, m + 1, 1).strftime("%b-%y").upper()


def _spec(code, sheet, f):
    cols, fold, blocks = F.parse(f)
    months = {("m_" + c.lower()): int(h[1:]) for c, h, _k in cols if h.startswith("@")}
    have = {c for c, _h, _k in cols}
    where = f"REPORT_CODE = '{code}' AND SHEET = '{sheet}'"
    adm = code in F.ADMIN
    view = f"{SCH}.{F.ADMIN[code][0]}" if adm else VIEW   # 28-Dec-2026: Admin reports (Karma issues) have their own view
    site = "STORE_NAME" if "STORE_NAME" in have else "CITY"
    levels = [("RM", "ADMIN" if adm else "RM NAME", "PM", None)]
    if sheet != "SUMMARY":
        levels += [("STATE", "STATE", "STATE", None), ("SITE", "SITE", site, None), ("STATUS", "STATUS", "STATUS", None)]
    po = F.PORTAL.get(code)   # 30-Dec-2026: an Admin report on routing portal data
    if po:
        levels = [(k, lab, col, None) for k, (lab, col) in po["levels"].items()]
    title = f["title"]
    return {
        "title": title, "src": f"(SELECT * FROM {view} WHERE {where}) bdg", "grain": ["LINE_KEY"], "sno": "SNO",
        "sno_sql": "IFF(COUNT(*) = 1, MAX(SNO), COUNT(*))" if sheet != "SUMMARY" else _one("SNO"),
        "cols": cols, "fold": fold, "head": f["head"], "heads": f["heads"], "fg": BLACK,
        "frozen": f["frozen"] or (2 if sheet == "SUMMARY" else 1 + [c for c, _h, _k in cols].index(site) + 1),
        "levels": levels, "bands": list(blocks.items()), "bands_css": dict({b: [f["head"], BLACK] for b in blocks}, **{title: [f["band"], BLACK]}),
        "labels": (lambda: {k: _month(o) for k, o in months.items()}) if months else None,
        "ready_sql": f"SELECT MAX(LAST_REFRESHED), COUNT_IF({where}) FROM {view}",
        "api": API, "key": f"bdg{code.lower()}{sheet.lower()}", "dec": po["dec"] if po else {},
        "name": f"{(po or {}).get('dept', 'Admin') if adm else 'BD'}{'' if po else ' gap'} - {title} - {f['name']}",   # 30-Dec-2026: dept of a portal report
        "source_label": f"PULSE.{F.ADMIN[code][0]} (routing portal, {F.ADMIN[code][1]})" if po else f"PULSE.{F.ADMIN[code][0]} (Karma ADMIN SUPPORT issues, {F.ADMIN[code][1]})" if adm else "PULSE.V_RTG_BD_GAP_FMT (BD routing portal)",
        "notice": po["notice"] if po else f"Karma app issues (ADMIN SUPPORT, {F.ADMIN[code][1]}), live; Karma data is copied to Snowflake about 04:00 IST." if adm else None, "cfg": f"{SCH}.BD_GAP_{code}_{sheet}_EXP_CONFIG",
        "stem": f"{title}_{f['name']}".replace(" ", "_").replace("/", "").replace(",", "").upper(),
    }


EXPLORERS = collections.OrderedDict(
    (f"{code}-{sheet}".lower(), _make(f"{code}-{sheet}".lower(), _spec(code, sheet, f))) for (code, sheet), f in F.FORMATS.items())


def routers():
    return [e.router for e in EXPLORERS.values()]
