"""VENDOR MEETING DETAILED REPORT as an MIS explorer grid (23-Dec-2026, user: screenshot of the ASN / VENDOR GRT DETAILED explorer
"i want to this type of theme"): PO COMT > VENDOR MEETING > MEETING > /mis/vmeet-report, one tab per status set -

    vmeet-approved  APPROVED     the SRM portal's Appointments > Approved summary (confirmed appointments)
    vmeet-all       ALL STATUS   every appointment (pending, cancelled, rejected, sent back too)

One row per appointment with its HO meeting report (station, account manager, person met, PPT no., articles, samples, vendor /
buyer in-out, TAT, remarks). Tree / Detail, drill path DIV > SUB DIV > CATEGORY > APPT, presets, Excel-style filter row,
column bands, TOTAL / SUB TOTAL - the same engine and look as the VENDOR GRT DETAILED REPORT (mis_vgrt_explorers). The
one liner (TD / MTD summary) stays in mis_vmeet_detail.py (/mis/vmeet-oneliner).

Also NEXT 7 DAYS VENDOR MEETING - DETAILED (/mis/vmeet-7d-report, PO COMT > VENDOR MEETING > APPOINTMENT, SPECS[PAGE7]): the
NEXT 7 DAYS page's meeting list as an explorer over PULSE.V_SRM_APPOINTMENTS; that page (mis_vmeet.py) is the folder's one liner.

DATA: PULSE.V_SRM_APPT_MEETINGS (snowflake/srm-appointments/03_*.sql) = BRONZE.SRM_APPOINTMENTS + SRM_APPT_MEETINGS, copied
from the SRM portal by its push edge function at 07:30 / 10:30 / 13:30 / 16:30 IST. Times are IST."""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
SRC = f"{SCH}.V_SRM_APPT_MEETINGS"
_read, _connect = make_reader("mis-vmeet-explorer")
PAGE = "vmeet-report"

# tab code, tab, WHERE
RPTS = [("vmeet-approved", "APPROVED", "m.STATUS = 'CONFIRMED'"), ("vmeet-all", "ALL STATUS", "1 = 1")]
TAT_BKT_SQL = ("CASE WHEN TAT IS NULL THEN 'NO MEETING REPORT' WHEN TAT <= 30 THEN '0-30 MIN' WHEN TAT <= 60 THEN '31-60 MIN' "
               "WHEN TAT <= 120 THEN '1-2 HR' WHEN TAT <= 240 THEN '2-4 HR' ELSE '> 4 HR' END")


def _src(where):
    hm = lambda c: f"TO_CHAR(m.{c}, 'HH24:MI')"   # noqa: E731 - IST already (the view converts)
    return f"""(SELECT v0.*, {TAT_BKT_SQL} AS TAT_BKT FROM (
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D)
SELECT m.APPOINTMENT_NO AS APPT_NO, m.VISIT_DATE AS VISIT_DT, TO_CHAR(m.VISIT_DATE, 'YYYY-MM') AS VISIT_MONTH,
       COALESCE(m.SLOT, 'NOT GIVEN') AS SLOT, m.STATUS, m.APPOINTMENT_DATE AS BOOKED_DT, m.BOOKING,
       COALESCE(TO_VARCHAR(m.STATION_NO), 'NOT GIVEN') AS STATION_NO, COALESCE(m.ACCOUNT_MANAGER, 'NOT GIVEN') AS AM,
       m.VENDOR_CODE, COALESCE(m.VENDOR_NAME, 'NOT GIVEN') AS VENDOR_NM, COALESCE(m.VENDOR_CITY, 'NOT GIVEN') AS CITY,
       COALESCE(m.DIVISION, 'NOT GIVEN') AS DIV, COALESCE(m.SUB_DIVISION, 'NOT GIVEN') AS SUB_DIV,
       COALESCE(m.CATEGORY, 'NOT GIVEN') AS CATEGORY, m.SEASON, m.PRESENTATION_TYPE AS PPT_TYPE,
       COALESCE(m.PERSON_MET, 'NOT GIVEN') AS PERSON_MET, m.PERSON_TO_MEET_SRM AS PERSON_SRM, m.CONFIRMED_BY,
       m.MEETING_TYPE, m.SAMPLE_TYPE, m.PPT_NO,
       {hm('VENDOR_IN')} AS VENDOR_IN, {hm('BUYER_IN')} AS BUYER_IN, {hm('BUYER_OUT')} AS BUYER_OUT, {hm('VENDOR_OUT')} AS VENDOR_OUT,
       m.MEETING_DATE AS MEETING_DT,
       m.PURPOSE_OF_VISIT AS PURPOSE, m.BUYER_REMARKS, m.COSTING_REMARKS, m.FINAL_REMARKS,
       m.APPROVAL_REJECTION_DONE_BY AS APPROVED_BY, m.PPT_NOTING_DONE_BY AS PPT_NOTED_BY,
       1 AS APPTS, m.MEETING_DONE AS MTG_DONE, m.BOOKED_DAYS, m.TOTAL_ARTICLES AS TART, m.ARTICLES_APPROVED AS AART,
       m.ARTICLES_REJECTED AS RART, m.SAMPLES_LEFT_IN_HO AS SMP, m.VENDOR_TAT_MINUTES AS TAT, m.WAIT_MINUTES AS WAIT,
       m.MEETING_MINUTES AS MMIN, IFF(m.VENDOR_TAT_MINUTES > 60, 1, 0) AS TAT60,
       IFF(m.MEETING_DONE = 1 AND m.PPT_DONE = 0, 1, 0) AS NOPPT, DATEDIFF('day', m.VISIT_DATE, td.D) AS VDAYS,
       TO_CHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', m.LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LAST_REFRESHED,
       td.D AS TD
FROM {SRC} m CROSS JOIN td
WHERE {where}
) v0) vm"""


AP, ST, VD, PR, PS, PT, TM, TT, RM = ("APPOINTMENT", "STATION", "VENDOR", "PRODUCT", "PERSON", "PPT & ARTICLES", "IN-OUT TIME (IST)",
                                      "MEETING TAT", "REMARKS")
# ("d", column, label, band) text / date; ("m", id, column, label, band, sql) number - in the portal's column order
ITEMS = [
    ("d", "APPT_NO", "APPT NO", AP), ("d", "VISIT_DT", "VISIT DATE", AP), ("d", "VISIT_MONTH", "VISIT MONTH", AP), ("d", "SLOT", "SLOT", AP), ("d", "STATUS", "STATUS", AP),
    ("d", "BOOKED_DT", "BOOKED ON", AP), ("d", "BOOKING", "PLANNED / ADHOC", AP),
    ("m", "m_bdays", "BOOKED_DAYS", "BOOKED DAYS AHEAD", AP, "ROUND(AVG(BOOKED_DAYS), 0)"),
    ("m", "m_vday", "VDAYS", "DAYS SINCE VISIT", AP, "ROUND(AVG(VDAYS), 0)"),
    ("d", "STATION_NO", "STATION NO.", ST), ("d", "AM", "ACCOUNT MANAGER", ST),
    ("d", "VENDOR_CODE", "VND CD", VD), ("d", "VENDOR_NM", "VND NM", VD), ("d", "CITY", "CITY", VD),
    ("d", "DIV", "DIV", PR), ("d", "SUB_DIV", "SUB DIV", PR), ("d", "CATEGORY", "CATEGORY", PR), ("d", "SEASON", "SEASON", PR),
    ("d", "PERSON_MET", "PERSON MET", PS), ("d", "PERSON_SRM", "PERSON TO MEET (SRM)", PS), ("d", "MEETING_TYPE", "MEETING TYPE", PS),
    ("d", "CONFIRMED_BY", "CONFIRMED BY", PS),
    ("d", "PPT_NO", "PPT NO.", PT), ("d", "PPT_TYPE", "PRESENTATION TYPE", PT), ("d", "SAMPLE_TYPE", "SAMPLE TYPE", PT),
    ("m", "m_tart", "TART", "ARTICLES TOTAL", PT, "SUM(TART)"), ("m", "m_aart", "AART", "ARTICLES APPROVED", PT, "SUM(AART)"),
    ("m", "m_rart", "RART", "ARTICLES REJECTED", PT, "SUM(RART)"), ("m", "m_smp", "SMP", "SAMPLES LEFT IN HO", PT, "SUM(SMP)"),
    ("d", "APPROVED_BY", "APPROVAL / REJECTION BY", PT), ("d", "PPT_NOTED_BY", "PPT NOTING BY", PT),
    ("d", "MEETING_DT", "MEETING DATE", TM), ("d", "VENDOR_IN", "VENDOR IN", TM), ("d", "BUYER_IN", "BUYER IN", TM),
    ("d", "BUYER_OUT", "BUYER OUT", TM), ("d", "VENDOR_OUT", "VENDOR OUT", TM),
    ("m", "m_appt", "APPTS", "APPOINTMENTS", TT, "SUM(APPTS)"), ("m", "m_done", "MTG_DONE", "MEETING DONE", TT, "SUM(MTG_DONE)"),
    ("m", "m_tat", "TAT", "VENDOR TAT (MIN)", TT, "ROUND(AVG(TAT), 0)"),
    ("m", "m_wait", "WAIT", "WAIT VENDOR IN TO BUYER IN (MIN)", TT, "ROUND(AVG(WAIT), 0)"),
    ("m", "m_mmin", "MMIN", "MEETING (MIN)", TT, "ROUND(AVG(MMIN), 0)"),
    ("m", "m_tat60", "TAT60", "MEETING TAT > 1 HR", TT, "SUM(TAT60)"),
    ("m", "m_noppt", "NOPPT", "MEETING DONE AND PPT NOT DONE", TT, "SUM(NOPPT)"),
    ("d", "TAT_BKT", "TAT BUCKET", TT),
    ("d", "PURPOSE", "PURPOSE OF VISIT", RM), ("d", "BUYER_REMARKS", "BUYER REMARKS", RM),
    ("d", "COSTING_REMARKS", "COSTING REMARKS", RM), ("d", "FINAL_REMARKS", "FINAL REMARKS", RM),
]
OUTLINE = ["_d_VISIT_MONTH", "_d_BOOKED_DT", "m_vday", "_d_SEASON", "_d_CONFIRMED_BY", "_d_PPT_TYPE", "_d_SAMPLE_TYPE", "_d_APPROVED_BY", "_d_PPT_NOTED_BY",
           "_d_MEETING_DT", "m_wait", "m_mmin", "_d_COSTING_REMARKS"]
YELLOW = {"_d_APPT_NO", "_d_VISIT_DT", "_d_AM", "_d_VENDOR_NM", "_d_SUB_DIV", "_d_PPT_NO", "_d_VENDOR_IN", "_d_VENDOR_OUT", "m_tat"}
LEVELS = collections.OrderedDict([
    ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("CATEGORY", ("CATEGORY", "CATEGORY", None)),
    ("VENDOR", ("VENDOR", "VENDOR_CODE", "VENDOR_NM")), ("CITY", ("CITY", "CITY", None)), ("AM", ("ACCOUNT MANAGER", "AM", None)),
    ("PERSON", ("PERSON MET", "PERSON_MET", None)), ("BOOKING", ("PLANNED / ADHOC", "BOOKING", None)),
    ("MONTH", ("VISIT MONTH", "VISIT_MONTH", None)), ("VISIT", ("VISIT DATE", "VISIT_DT", None)), ("TAT_BKT", ("TAT BUCKET", "TAT_BKT", None)),
    ("STATUS", ("STATUS", "STATUS", None)), ("APPT", ("APPT NO", "APPT_NO", None))])


# ---- NEXT 7 DAYS VENDOR MEETING - DETAILED (23-Dec-2026, user: the NEXT 7 DAYS page's meeting list "is detailed", its cards +
# division grid "in one liner"): /mis/vmeet-7d-report, PO COMT > VENDOR MEETING > APPOINTMENT. Appointments with a visit date
# today .. today + 6 (IST) from PULSE.V_SRM_APPOINTMENTS, one row per appointment, one tab per status set.
PAGE7 = "vmeet-7d-report"
SRC7 = f"{SCH}.V_SRM_APPOINTMENTS"
RPTS7 = [("vmeet7-open", "CONFIRMED + PENDING", "a.STATUS IN ('CONFIRMED', 'PENDING')"), ("vmeet7-conf", "CONFIRMED", "a.STATUS = 'CONFIRMED'"),
         ("vmeet7-pend", "PENDING", "a.STATUS = 'PENDING'"), ("vmeet7-all", "ALL STATUS", "1 = 1")]


def _src7(where):
    return f"""(SELECT a0.* FROM (
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D)
SELECT a.APPOINTMENT_NO AS APPT_NO, a.VISIT_DATE AS VISIT_DT,
       TO_CHAR(a.VISIT_DATE, 'YYYY-MM-DD') || ' ' || UPPER(DAYNAME(a.VISIT_DATE)) || IFF(a.VISIT_DATE = td.D, ' (TODAY)', '') AS VISIT_DAY,
       COALESCE(a.SLOT, 'NOT GIVEN') AS SLOT, a.STATUS, COALESCE(a.DIVISION, 'NOT GIVEN') AS DIV,
       COALESCE(a.SUB_DIVISION, 'NOT GIVEN') AS SUB_DIV, a.MAJOR_CATEGORY AS MAJ_CAT,
       COALESCE(a.VENDOR_CODE, 'NOT REGISTERED') AS VENDOR_CODE, COALESCE(a.VENDOR_NAME, 'NOT GIVEN') AS VENDOR_NM,
       COALESCE(a.VENDOR_CITY, 'NOT GIVEN') AS CITY, a.WALK_IN, COALESCE(a.PERSON_TO_MEET, 'NOT GIVEN') AS PTM,
       COALESCE(a.PRESENTATION_TYPE, 'NOT GIVEN') AS PTYPE, a.SEASON, a.SAMPLE_TYPE, a.PURPOSE_OF_VISIT AS PURPOSE,
       a.APPOINTMENT_DATE AS BOOKED_DT,
       IFF(a.WALK_IN = 'NO' AND DATEDIFF('day', a.APPOINTMENT_DATE, a.VISIT_DATE) >= 1, 'PLANNED', 'ADHOC') AS BOOKING,
       a.CONFIRMED_BY, a.CONFIRMED_DT,
       1 AS APPTS, IFF(a.STATUS = 'CONFIRMED', 1, 0) AS CONF, IFF(a.STATUS = 'PENDING', 1, 0) AS PEND, a.SAMPLE_COUNT AS SCNT,
       DATEDIFF('day', a.APPOINTMENT_DATE, a.VISIT_DATE) AS BOOKED_DAYS, DATEDIFF('day', td.D, a.VISIT_DATE) AS DLEFT,
       TO_CHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', a.LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LAST_REFRESHED,
       td.D AS TD
FROM {SRC7} a CROSS JOIN td
WHERE a.VISIT_DATE BETWEEN td.D AND DATEADD('day', 6, td.D) AND {where}
) a0) va"""


A7, P7, V7, M7, B7, C7 = "APPOINTMENT", "PRODUCT", "VENDOR", "MEETING", "BOOKING", "COUNT"
ITEMS7 = [
    ("d", "APPT_NO", "APPOINTMENT NO", A7), ("d", "VISIT_DT", "VISIT DATE", A7), ("d", "VISIT_DAY", "DAY", A7), ("d", "SLOT", "SLOT", A7),
    ("d", "STATUS", "STATUS", A7), ("m", "m_dleft", "DLEFT", "DAYS TO VISIT", A7, "ROUND(AVG(DLEFT), 0)"),
    ("d", "DIV", "DIV", P7), ("d", "SUB_DIV", "SUB DIV", P7), ("d", "MAJ_CAT", "MAJ CAT", P7),
    ("d", "VENDOR_CODE", "VND CD", V7), ("d", "VENDOR_NM", "VENDOR", V7), ("d", "CITY", "CITY", V7), ("d", "WALK_IN", "WALK-IN", V7),
    ("d", "PTM", "PERSON TO MEET", M7), ("d", "PTYPE", "TYPE", M7), ("d", "SEASON", "SEASON", M7), ("d", "SAMPLE_TYPE", "SAMPLE TYPE", M7),
    ("m", "m_scnt", "SCNT", "SAMPLES", M7, "SUM(SCNT)"), ("d", "PURPOSE", "PURPOSE OF VISIT", M7),
    ("d", "BOOKED_DT", "APPOINTMENT DATE", B7), ("d", "BOOKING", "PLANNED - ADHOC", B7),
    ("m", "m_bdays", "BOOKED_DAYS", "BOOKED DAYS AHEAD", B7, "ROUND(AVG(BOOKED_DAYS), 0)"),
    ("d", "CONFIRMED_BY", "CONFIRMED BY", B7), ("d", "CONFIRMED_DT", "CONFIRMED ON", B7),
    ("m", "m_appt", "APPTS", "MEETINGS", C7, "SUM(APPTS)"), ("m", "m_conf", "CONF", "CONFIRMED", C7, "SUM(CONF)"),
    ("m", "m_pend", "PEND", "PENDING", C7, "SUM(PEND)"),
]
OUTLINE7 = ["_d_VISIT_DAY", "_d_WALK_IN", "_d_SEASON", "_d_SAMPLE_TYPE", "_d_CONFIRMED_DT", "m_bdays"]
YELLOW7 = {"_d_APPT_NO", "_d_VISIT_DT", "_d_STATUS", "_d_SUB_DIV", "_d_VENDOR_NM", "_d_PTM", "m_appt"}
LEVELS7 = collections.OrderedDict([
    ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("DAY", ("VISIT DATE", "VISIT_DAY", None)),
    ("STATUS", ("STATUS", "STATUS", None)), ("PTM", ("PERSON TO MEET", "PTM", None)), ("VENDOR", ("VENDOR", "VENDOR_CODE", "VENDOR_NM")),
    ("CITY", ("CITY", "CITY", None)), ("PTYPE", ("TYPE", "PTYPE", None)), ("BOOKING", ("PLANNED - ADHOC", "BOOKING", None)),
    ("APPT", ("APPOINTMENT NO", "APPT_NO", None))])

_LBL = "(SRM portal, copied 07:30 / 10:30 / 13:30 / 16:30 IST)"
SPECS = {
    PAGE: dict(src=_src, items=ITEMS, outline=OUTLINE, yellow=YELLOW, levels=LEVELS, name="VENDOR MEETING", cfg="VMEET_RPT_CFG_",
               stem="VENDOR_MEETING_", source_label="PULSE.V_SRM_APPT_MEETINGS " + _LBL,
               presets={"store": ["DIV", "SUB_DIV", "CATEGORY", "APPT"], "product": ["VENDOR", "APPT"]},
               tile_sql={"T_N": "SUM(APPTS)", "T_V": "COUNT(DISTINCT VENDOR_CODE)", "T_Q": "SUM(MTG_DONE)", "T_VAL": "SUM(TAT60)",
                         "T_A": "ROUND(AVG(TAT), 0)"},
               search=["APPT", "VENDOR", "AM"], sort_re=r"^m_(vday|tat|wait|mmin|bdays|tart|appt|done)$",
               note="SRM portal appointments with the meeting report filled at HO, one row per appointment. PLANNED = booked 1+ day "
                    "before the visit, ADHOC = same day or walk-in; VENDOR TAT = vendor in to vendor out."),
    PAGE7: dict(src=_src7, items=ITEMS7, outline=OUTLINE7, yellow=YELLOW7, levels=LEVELS7, name="NEXT 7 DAYS VENDOR MEETING",
                cfg="VMEET7_RPT_CFG_", stem="NEXT7_VENDOR_MEETING_", source_label="PULSE.V_SRM_APPOINTMENTS " + _LBL,
                presets={"store": ["DIV", "SUB_DIV", "DAY", "APPT"], "product": ["DAY", "PTM", "APPT"]},
                tile_sql={"T_N": "SUM(APPTS)", "T_V": "COUNT(DISTINCT VENDOR_CODE || VENDOR_NM)", "T_Q": "SUM(CONF)",
                          "T_VAL": "SUM(PEND)", "T_A": "SUM(IFF(DLEFT = 0, 1, 0))"},
                search=["APPT", "VENDOR", "PTM"], sort_re=r"^m_(dleft|appt|conf|pend|bdays|scnt)$",
                note="SRM portal appointments (vendor meeting requests) with a visit date today and the next 6 days (IST), one row per "
                     "appointment. CONFIRMED = confirmed by the person to meet, PENDING = waiting for approval. PLANNED = booked 1+ "
                     "day before the visit, ADHOC = same day or walk-in."),
}

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|AM|PERSON_MET|PERSON_SRM|PURPOSE|REMARKS|CATEGORY|CONFIRMED_BY|APPROVED_BY|PPT_NOTED_BY|PTM|MAJ_CAT)$")


def _make(code, tab, where, page):
    sp = SPECS[page]
    src = sp["src"](where)
    items = sp["items"]
    LEVELS, OUTLINE, YELLOW = sp["levels"], sp["outline"], sp["yellow"]   # noqa: N806 - this page's
    dims = [(x[1], x[2]) for x in items if x[0] == "d"]
    meas = [{"id": x[1], "col": x[2], "label": x[3], "kind": "measure", "fmt": "q", "qty": False, "sql": x[5], "band": x[4],
             "shown": True} for x in items if x[0] == "m"]
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in meas:
            groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in meas} | {c for c, _l in dims} | {v[1] for v in LEVELS.values()}
                      | {v[2] for v in LEVELS.values() if v[2]} | {"LAST_REFRESHED", "TD"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), COUNT(*), MAX(TD) FROM {src}")
        ref, n, td = rows[0] if rows else (None, 0, None)
        ref, td = str(ref or ""), str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        note = (f"{sp['name']} - {tab}: {sp['note']} Copied to Snowflake {ref or '-'} IST (07:30 / 10:30 / 13:30 / 16:30 IST). "
                "Times IST.")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/{page}/{code}", name=f"{sp['name']} - {tab}", read=_read, connect=_connect,
        meta=meta, source=lambda ready: src, source_label=sp["source_label"],
        levels=LEVELS,
        presets=sp["presets"],
        cfg_table=f"{SCH}." + sp["cfg"] + code.split("-")[-1].upper(),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        tile_sql=sp["tile_sql"],
        grain=["APPT_NO"], first_dims=dims,
        level_order={k: "1" for k in LEVELS},
        search=sp["search"], rank_sql="SUM(APPTS)",
        sort_re=sp["sort_re"], file_stem=sp["stem"] + code.split("-")[-1].upper())
    engine_config = ex.config

    def layout():
        order, groups = [], []
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            band = x[3] if x[0] == "d" else x[4]
            order.append(cid)
            if groups and groups[-1]["name"] == band:
                groups[-1]["cols"].append(cid)
            else:
                groups.append({"name": band, "cols": [cid]})
        return {"order": order, "groups": groups, "frozen": {"_d_APPT_NO": 1},
                "outline": {k: 1 for k in OUTLINE if k in order}}

    def formats():
        out = {}
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            f = {"head": dict(HEAD_Y if cid in YELLOW else HEAD), "cell": dict(CELL)}
            if x[0] == "d" and LEFT.search(x[1]):
                f["cell"]["al"] = "l"
            if x[0] == "m":
                f["num"] = {"dec": 0, "sep": "in"}
            out[cid] = f
        return out

    def config(refresh=False):
        """Until an admin saves a layout, the bands, order and folds above are the layout (nothing is written)."""
        v = engine_config(refresh)
        dflt = layout()
        if not v.get("updated_by"):
            v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
        if not (v.get("layout") or {}).get("outline"):
            v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    ex.config = config
    return ex


EXPLORERS = {r[0]: _make(*r, PAGE) for r in RPTS}
EXPLORERS.update({r[0]: _make(*r, PAGE7) for r in RPTS7})


def routers():
    return [e.router for e in EXPLORERS.values()]


def set_reader(read):
    """LOCAL TEST ONLY: point every explorer at another reader (this PC has no pulse Snowflake key)."""
    global _read
    _read = read
    for e in EXPLORERS.values():
        e.read = read

