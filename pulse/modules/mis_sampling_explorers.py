"""SAMPLING PRODUCTIVITY - DETAIL (24-Dec-2026, user: "SAMPLING PRODUCTIVITY REPORT IN PULSE.xlsx ... make the detail sheet input in the
srm sample section ... and then we will be making the pulse report for this and also one liner report") - PO COMT > PP, next to
the PP SAMPLE reports. The workbook's DETAIL SHEET ("PROCESS WISE_MP WISE DAILY PRODUCTIVITY REPORT") as an MIS explorer grid,
page /mis/sampling-report?rpt=<code> (mis_ui/pages/stmj-explorer.js, register "sampling-report"):

    samp-month   THIS MONTH    ENTRY_MONTH = the current month (IST) - the default, as the workbook's month filter
    samp-last    LAST MONTH    ENTRY_MONTH = the month before
    samp-all     ALL MONTHS    every entry (MONTH is a slicer)

COLUMNS  DATE, PROCESS, MP NAME, BGT DONE, ACT DONE QTY, EFF % (ACT / BGT x 100; TOTAL / SUB TOTAL = their own totals' ratio),
         REMARKS OF EFF, STYLE 1 .. STYLE 25, then (folded) STYLES, PHOTOS, ENTERED BY, MONTH. One row per date x process x MP.
STYLES   a style with a photo carries "<style no> <photo url>" (the photo from STYLES_JSON, the R2 bucket's sampling-productivity/
         folder on files.v2retail.net); the page shows the style number only and links it to the photo (P.linkCols / P.dimFmt).
DATA     PULSE.V_SRM_SAMPLING_PRODUCTIVITY over BRONZE.SRM_SAMPLING_PRODUCTIVITY = the SRM portal's sampling_productivity table
         (srm.v2retail.com /presentations/sampling-productivity), pushed by edge function push-srm-reports-to-snowflake lane
         `sampling` (a `pp` companion) at 07:30 / 10:30 / 13:30 / 16:30 IST; snowflake/sampling-productivity/. The table may be
         empty (data entry goes live later): every tab then opens empty, without an error.
LIBRARY  B&M > PRODUCT DEVELOPMENT (was PO COMT > PP) > "SAMPLING PRODUCTIVITY - DETAIL" (REPORTS / seed() in mis_sampling.py, with the one liner)."""
import collections
import datetime
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
SRC = f"{SCH}.V_SRM_SAMPLING_PRODUCTIVITY"
_read, _connect = make_reader("mis-sampling-report")
NSTYLE = 25
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

# code, tab, WHERE (s = the view + J = STYLES_JSON parsed, td.D = today IST)
RPTS = [
    ("samp-month", "THIS MONTH", "s.ENTRY_MONTH = TO_VARCHAR(td.D, 'YYYY-MM')"),
    ("samp-last", "LAST MONTH", "s.ENTRY_MONTH = TO_VARCHAR(DATEADD('month', -1, td.D), 'YYYY-MM')"),
    ("samp-all", "ALL MONTHS", "TRUE"),
]


def _style(i):
    """STYLE i+1: the style number from STYLES_JSON (else the view's STYLE_n), + ' <photo url>' when that style has a photo."""
    n = i + 1
    sn = f"COALESCE(NULLIF(TRIM(s.J[{i}]:style_no::STRING), ''), TRIM(s.STYLE_{n}))"
    url = f"TRIM(s.J[{i}]:photo_url::STRING)"
    return (f"NULLIF(TRIM(COALESCE({sn}, '') || IFF(s.J IS NOT NULL AND {url} ILIKE 'https://%', ' ' || {url}, '')), '')"
            f" AS STYLE_{n}")


def _src(where):
    styles = ",\n       ".join(_style(i) for i in range(NSTYLE))
    return f"""(
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D),
s AS (SELECT v.*, TRY_PARSE_JSON(v.STYLES_JSON) AS J FROM {SRC} v)
SELECT TO_VARCHAR(s.ENTRY_DATE, 'YYYY-MM-DD') || '|' || COALESCE(s.PROCESS, '') || '|' || COALESCE(s.MP_NAME, '') AS ENTRY_KEY,
       s.ENTRY_DATE, COALESCE(s.ENTRY_MONTH, TO_VARCHAR(s.ENTRY_DATE, 'YYYY-MM')) AS ENTRY_MONTH,
       COALESCE(NULLIF(UPPER(TRIM(s.PROCESS)), ''), 'NOT GIVEN') AS PROCESS,
       COALESCE(NULLIF(UPPER(TRIM(s.MP_NAME)), ''), 'NOT GIVEN') AS MP_NAME,
       COALESCE(s.BGT_QTY, 0) AS BGT_QTY, COALESCE(s.ACT_QTY, 0) AS ACT_QTY, NULLIF(TRIM(s.REMARKS), '') AS REMARKS,
       COALESCE(s.STYLE_COUNT, 0) AS STYLE_COUNT, COALESCE(s.PHOTO_COUNT, 0) AS PHOTO_COUNT, 1 AS ENTRIES,
       {styles},
       s.ENTERED_BY,
       -- LOADED_AT is the push's current_timestamp()::timestamp_ntz = Snowflake session time (America/Los_Angeles)
       CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', s.LOADED_AT) AS LOADED_AT, td.D AS TD
FROM s CROSS JOIN td
WHERE {where}
) sp"""


DT, BG, ST, MORE = ("PROCESS WISE_MP WISE DAILY PRODUCTIVITY", "PRODUCTIVITY", "STYLES", "MORE")
# ("d", column, label, band) text / date; ("m", id, column, label, band, sql, fmt) number - in the workbook's column order
ITEMS = [
    ("d", "ENTRY_DATE", "DATE", DT), ("d", "PROCESS", "PROCESS", DT), ("d", "MP_NAME", "MP NAME", DT),
    ("m", "m_bgt", "BGT_QTY", "BGT DONE", BG, "SUM(BGT_QTY)", "q"),
    ("m", "m_act", "ACT_QTY", "ACT DONE QTY", BG, "SUM(ACT_QTY)", "q"),
    ("m", "m_eff", "ACT_QTY", "EFF %", BG, "ROUND(SUM(ACT_QTY) * 100 / NULLIF(SUM(BGT_QTY), 0), 2)", "p"),
    ("d", "REMARKS", "REMARKS OF EFF", BG),
] + [("d", f"STYLE_{i}", f"STYLE {i}", ST) for i in range(1, NSTYLE + 1)] + [
    ("m", "m_styles", "STYLE_COUNT", "STYLES", MORE, "SUM(STYLE_COUNT)", "q"),
    ("m", "m_photos", "PHOTO_COUNT", "PHOTOS", MORE, "SUM(PHOTO_COUNT)", "q"),
    ("d", "ENTERED_BY", "ENTERED BY", MORE), ("d", "ENTRY_MONTH", "MONTH", MORE),
]
OUTLINE = ["m_styles", "m_photos", "_d_ENTERED_BY", "_d_ENTRY_MONTH"]
YELLOW = {"_d_ENTRY_DATE", "_d_PROCESS", "_d_MP_NAME", "m_bgt", "m_act", "m_eff"}
LEVELS = collections.OrderedDict([
    ("MONTH", ("MONTH", "ENTRY_MONTH", None)), ("PROCESS", ("PROCESS", "PROCESS", None)), ("MP", ("MP NAME", "MP_NAME", None)),
    ("DATE", ("DATE", "ENTRY_DATE", None)), ("ENTRY", ("ENTRY", "ENTRY_KEY", None))])

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(REMARKS|_BY|MP_NAME|PROCESS)$")


def _today():
    return datetime.datetime.now(IST).date()


def _make(code, tab, where):
    src = _src(where)
    dims = [(x[1], x[2]) for x in ITEMS if x[0] == "d"]
    meas = [{"id": x[1], "col": x[2], "label": x[3], "kind": "measure", "fmt": x[6], "qty": False, "sql": x[5], "band": x[4],
             "shown": True} for x in ITEMS if x[0] == "m"]
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in meas:
            groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in meas} | {c for c, _l in dims} | {v[1] for v in LEVELS.values()}
                      | {"ENTRIES", "LOADED_AT", "TD"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        # MAX(LOADED_AT) over the whole view, so an empty month still says when SRM last pushed
        _n, rows = _read(f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', MAX(LOADED_AT)), 'YYYY-MM-DD HH24:MI'),"
                         f" (SELECT COUNT(*) FROM {src}) FROM {SRC}")
        ref, n = rows[0] if rows else (None, 0)
        ref, td = str(ref or "")[:16], _today().isoformat()
        ready = {"run_id": ref or td, "as_of": ref[:10] or td, "status": "OK", "started_at": None, "finished_at": ref or None,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref or td}:{int(n or 0)}"}
        note = (f"SAMPLING PRODUCTIVITY - {tab}: the SRM portal's Sampling Productivity entries (Presentations > Sampling Productivity), "
                f"one row per date x process x MP name (BRONZE.SRM_SAMPLING_PRODUCTIVITY, pushed from SRM at 07:30 / 10:30 / 13:30 / 16:30 IST"
                f"{' - last load ' + ref + ' IST' if ref else ' - nothing pushed yet'}). EFF % = ACT DONE QTY / BGT DONE x 100 (blank when BGT is 0); "
                f"TOTAL / SUB TOTAL EFF % is the ratio of their totals. A style number links to its photo when one was uploaded.")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/sampling-report/{code}", name=f"SAMPLING PRODUCTIVITY - {tab}", read=_read, connect=_connect,
        meta=meta, source=lambda ready: src, source_label="BRONZE.SRM_SAMPLING_PRODUCTIVITY (SRM portal, 4 loads a day)",
        levels=LEVELS,
        presets={"store": ["PROCESS", "MP", "DATE", "ENTRY"], "product": ["MP", "DATE", "ENTRY"]},
        cfg_table=f"{SCH}.SAMP_RPT_CFG_" + code[5:].upper(),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        # tiles are summed over the page's rows (SUM(..) OVER ()), so only additive figures here; EFF % = T_Q / T_B in the page
        tile_sql={"T_N": "SUM(ENTRIES)", "T_B": "SUM(BGT_QTY)", "T_Q": "SUM(ACT_QTY)", "T_P": "SUM(STYLE_COUNT)",
                  "T_F": "SUM(PHOTO_COUNT)"},
        grain=["ENTRY_KEY"], first_dims=dims, unique_grain=True, detail_levels=[],
        level_order={k: "1" for k in LEVELS},
        search=["PROCESS", "MP"], rank_sql="SUM(ACT_QTY)",
        sort_re=r"^m_(bgt|act|eff|styles|photos)$", file_stem="SAMPLING_PRODUCTIVITY_" + code[5:].upper())
    engine_config = ex.config

    def layout():
        order, groups = [], []
        for x in ITEMS:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            band = x[3] if x[0] == "d" else x[4]
            order.append(cid)
            if groups and groups[-1]["name"] == band:
                groups[-1]["cols"].append(cid)
            else:
                groups.append({"name": band, "cols": [cid]})
        return {"order": order, "groups": groups, "frozen": {"_d_ENTRY_DATE": 1, "_d_PROCESS": 1, "_d_MP_NAME": 1},
                "outline": {k: 1 for k in OUTLINE if k in order}}

    def formats():
        out = {}
        for x in ITEMS:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            f = {"head": dict(HEAD_Y if cid in YELLOW else HEAD), "cell": dict(CELL)}
            if x[0] == "d" and LEFT.search(x[1]):
                f["cell"]["al"] = "l"
            if x[0] == "m":
                f["num"] = {"dec": 2 if x[6] == "p" else 0, "sep": "in"}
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


EXPLORERS = {r[0]: _make(*r) for r in RPTS}


def routers():
    return [e.router for e in EXPLORERS.values()]
