"""MONTHLY-STOCK-SALE-STORE (31-Dec-2026, Nikhil: "develop this new report refer format": MONTHLY-STOCK-SALE-STORE_2026-2027_STORE_HA10_APR-MAR.xlsx):
one row per fiscal month x store x maj-cat - budget, model and the five reference averages (last week, L-30D, L-6 months, LYSP season, LYSP month).

/mis/sf-explorer?t=pulse.monthly_stock_sale_store - no such table exists, the report is made of
    a   BRONZE.ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO          DFS's D-Monthly plan: fixtures, densities, model, the reference averages
    sb  BRONZE.ST_MAJ_CAT_MONTH_WISE_SALE_BUDGET       BGT SALE-Q / SALE-V of the month
    db  BRONZE.ST_MAJ_CAT_MONTH_WISE_DISP_BUDGET       CURRENT GND / STK-Q / STOCK-V
    m   BRONZE.ST_MASTER                               CLUSTER, STATE, STATUS
CHECKED: all 43 figures of the Excel's sample row are those of HA10, JG_H_HOT_PANT, APR of 2026-2027 (the Excel's own MTH cell says DEC-27).
STR = stock value / (sale value - GM value) and ST-FLR ACH% = GM / (area x floor GP-PSF) on every row of the plan with a figure (590,066 of APR and DEC): totals use the sums.
Every average is a day's average and every fixture / stock figure a level: a total of several months is their average, only BGT SALE-Q / -V are added up.
ST-FIX and FRESH FIX are one figure for the store, INST GND, C-ART FIX and B-SZ FIX one for its floor: a total counts each once.
To undo: remove the mthss lines of mis_sf_table and this file.
"""
import collections
import datetime
import re
import threading
import time

from . import mis_explorer_engine as eng

NAME = "V2RETAIL.PULSE.MONTHLY_STOCK_SALE_STORE"   # the page's key, not a table
_B = "V2RETAIL.BRONZE."
PLAN, SALE, DISP, STORE = _B + "ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO", _B + "ST_MAJ_CAT_MONTH_WISE_SALE_BUDGET", _B + "ST_MAJ_CAT_MONTH_WISE_DISP_BUDGET", _B + "ST_MASTER"
GRAIN = ["MONTH_ID", "ST_CD", "MAJ_CAT"]
PICK = "PICK_MONTH"
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
LEVELS = collections.OrderedDict((k, (lb, k, None)) for k, lb in (
    ("ST_CD", "ST-CD"), ("ST_NM", "ST-NM"), ("CLUSTER", "CLUSTER"), ("FLR", "FLR"), ("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB DIV"), ("MAJ_CAT", "MJ"), ("SSN", "SSN"),
    ("BK_FLD", "BK_FLD_STATUS"), ("BK_CAT", "BOOK-FOLD CAT"), ("FY", "FY-YEAR"), ("MTH", "MTH"), ("STATE", "STATE"), ("STATUS", "STORE STATUS"), ("MONTH_ID", "MONTH NO")))
# block of the Excel: plan prefix, its heading, first column's heading, first Excel column, what it is
BLOCKS = (("LW", "LW-AVG-REF-DATA", "LW\nFIX", "AK", "last week"), ("LW4", "L30D-AVG-REF-DATA", "L-4 WK\nFIX", "AR", "the last 30 days"), ("L6M", "L-6MTH-AVG-REF", "L-MTH\nGND", "AY", "the last 6 full months"),
          ("LY_SSN", "LYSP SSN-AVG-REF", "LYSP\nSSN-GND", "BF", "last year's season"), ("LYSP_MONTH", "LYSP MTH-AVG-REF", "LYSP\nMNTH-GND", "BM", "the same month last year"))


def month_sql(a, year="FY_YEAR"):
    """202612 for DEC of 2026-2027, 202701 for its JAN."""
    no = f"DECODE({a}.FY_MONTH, {', '.join(f'{m!r}, {i}' for i, m in enumerate(MON, 1))})"
    return f"(TRY_TO_NUMBER(LEFT({a}.{year}, 4)) + IFF({no} <= 3, 1, 0)) * 100 + {no}"


def exprs():
    """{helper: its SQL on one row}."""
    e = {h: "a." + c for h, c in dict(ND="NRML_DENSITY", BD="BOOK_FOLD_DENSITY", FD="FINAL_DENSITY", MIN="MIN_FIX_REV", MAX="MAX_FIX_REV", FIX="ST_FIX",
                                      INST="ST_INSTALLED_FIX", CART="ST_C_ART_FIX", BSZ="ST_B_SZ_FIX", MG="REV_NAT_FIX_ROUNDOFF", MQ="MODEL_STK_QTY").items()}
    e["FRESH"] = "NULLIF(a.ST_FLR_FIX, 0)"
    e.update(BG="db.BGT_FIX", BQ="db.BGT_DISP_Q", BV="db.BGT_DISP_VAL", SQ="sb.QTY", SV='sb."VALUE"', SD=f"sb.QTY / DAY(LAST_DAY(TO_DATE(TO_VARCHAR({month_sql('a')}), 'YYYYMM')))",
             MN=month_sql("a"), KS="ks.K", KF="kf.K")
    for p, *_x in BLOCKS:
        e.update({f"{p}_FX": f"a.{p}_STK_BASE_FIX", f"{p}_SQ": f"a.{p}_AVG_SALE_Q", f"{p}_SV": f"a.{p}_AVG_SALE_V", f"{p}_KV": f"a.{p}_AVG_STK_V", f"{p}_GM": f"a.{p}_AVG_GM_V",
                  f"{p}_EX": f"a.{p}_AREA * a.{p}_ST_FLR_GP_PSF", f"{p}_RF": f"a.{p}_F_ST_FIX"})
    return {"MS_" + h: f"({x})::FLOAT" for h, x in e.items()}


def from_sql(need, ex=None):
    """The report's FROM with the helper columns `need`. Every join has one row per key."""
    ex = ex or exprs()
    sel = [f"{ex[h]} AS {h}" for h in sorted(need)]
    uses = " ".join(sel)
    on = lambda a: re.search(rf"\b{a}\.", uses)   # noqa: E731
    text = lambda c: f"NULLIF(TRIM(a.{c}), '')"   # noqa: E731
    dims = [f"TO_VARCHAR({month_sql('a')}) AS MONTH_ID", "a.ST_CD", "a.ST_NM", "m.CLUSTER", "NVL(a.FLR, 'NA') AS FLR", *(f"{text(c)} AS {c}" for c in ("SEG", "DIV", "SUB_DIV")), "a.MAJ_CAT",
            f"{text('SSN')} AS SSN", "a.BK_FLD_STATUS AS BK_FLD", "a.BOOK_FOLD_CAT AS BK_CAT", "a.FY_YEAR AS FY",
            "a.FY_MONTH || '-' || RIGHT(TO_VARCHAR(TRY_TO_NUMBER(LEFT(a.FY_YEAR, 4)) + IFF(a.FY_MONTH IN ('JAN', 'FEB', 'MAR'), 1, 0)), 2) AS MTH", "m.STATE", "m.STATUS"]
    sql = (f"SELECT {', '.join(dims + sel)} FROM {PLAN} a LEFT JOIN (SELECT TRIM(ST_CD) AS J, MAX(CLUSTER) AS CLUSTER, MAX(STATE) AS STATE, MAX(STATUS) AS STATUS FROM {STORE} GROUP BY 1) m ON m.J = a.ST_CD")
    for a, t, cols in (("sb", SALE, 'SUM(QTY) AS QTY, SUM("VALUE") AS "VALUE"'), ("db", DISP, "SUM(BGT_FIX) AS BGT_FIX, SUM(BGT_DISP_Q) AS BGT_DISP_Q, SUM(BGT_DISP_VAL) AS BGT_DISP_VAL")):
        if on(a):   # these tables write the year 2026-27
            sql += (f" LEFT JOIN (SELECT TRIM(ST_CD) AS J1, TRIM(MAJ_CAT) AS J2, LEFT(TRIM(FY), 4) AS J3, UPPER(TRIM(FY_MONTH)) AS J4, {cols} FROM {t} GROUP BY 1, 2, 3, 4) {a}"
                    f" ON {a}.J1 = a.ST_CD AND {a}.J2 = a.MAJ_CAT AND {a}.J3 = LEFT(a.FY_YEAR, 4) AND {a}.J4 = a.FY_MONTH")
    for a, keys in (("ks", ["ST_CD"]), ("kf", ["ST_CD", "FLR"])):   # a number for each store (and floor) of a month: _once counts by it
        if on(a):
            k = ", ".join(["FY_YEAR", "FY_MONTH", *keys])
            sql += (f" LEFT JOIN (SELECT {k}, ROW_NUMBER() OVER (ORDER BY {k}) AS K FROM {PLAN} GROUP BY {k}) {a} ON {a}.FY_YEAR = a.FY_YEAR AND {a}.FY_MONTH = a.FY_MONTH AND "
                    + " AND ".join(f"{a}.{c} IS NOT DISTINCT FROM a.{c}" for c in keys))
    return f"({sql})"


def columns(_name=NAME):
    """[(Excel column, heading block, id, label, format, SQL, tip)] in the Excel's order; an id _d_<COL> is a level. The Excel's two thin separator columns (Q, AJ) are left out."""
    from .mis_alc_st_art import at, xl
    out = []
    n = "NULLIF(COUNT(DISTINCT MS_MN), 0)"
    s = lambda h: f"SUM(MS_{h})"   # noqa: E731
    level = "\na total of several months = their average"

    def add(col, block, cid, label, fmt, sql, tip):
        out.append((col, block, cid if cid.startswith("_d_") else "MSS_" + cid, label, fmt, sql, tip))

    def avg(col, block, cid, label, tip, fmt="x"):
        add(col, block, cid, label, fmt, f"{s(cid)} / {n}", tip + level)

    def same(col, cid, label, tip):
        add(col, "", cid, label, "q", f"IFF(MIN(MS_{cid}) = MAX(MS_{cid}), MAX(MS_{cid}), NULL)", tip + "; blank on a total of different ones")

    def once(col, cid, label, k, of, fmt="q"):
        v, key = f"CAST(ROUND(MS_{cid} * 10000) AS BIGINT)", f"CAST(MS_{k} AS BIGINT) * 1000000000000"
        add(col, "", cid, label, fmt, f"(SUM(DISTINCT {key} + {v}) - SUM(DISTINCT IFF({v} IS NULL, NULL, {key}))) / 10000 / {n}", f"One figure for the {of}, the same on all its maj-cats: a total counts it once" + level)

    for col, c, label in (("A", "ST_CD", "ST-CD"), ("B", "ST_NM", "ST-NM"), ("C", "CLUSTER", "CLUSTER"), ("D", "FLR", "FLR"), ("E", "SEG", "SEG"), ("F", "DIV", "DIV"), ("G", "SUB_DIV", "SUB\nDIV"),
                          ("H", "MAJ_CAT", "MJ"), ("I", "SSN", "SSN"), ("J", "BK_FLD", "BK_FLD\nSTATUS"), ("K", "BK_CAT", "BOOK-\nFOLD\nCAT"), ("O", "FY", "FY-YEAR"), ("P", "MTH", "MTH")):
        add(col, "", "_d_" + c, label, "", "", "")
    same("L", "ND", "NRML\nDENSITY", "Pieces in one fixture"); same("M", "BD", "BOOK-\nFOLD\nDENSITY", "Pieces in one book-fold fixture"); same("N", "FD", "FINAL\nDENSITY", "The density the plan used")
    avg("R", "", "MIN", "REV\nMIN\nGND", "SUM(lowest fixtures of the maj-cat)"); avg("S", "", "MAX", "REV\nMAX\nGND", "SUM(highest fixtures of the maj-cat)")
    once("T", "FIX", "ST-FIX", "KS", "store"); once("U", "INST", "ST-FLR\nINST\nGND", "KF", "store's floor"); once("V", "CART", "ST-FLR\nC-ART FIX", "KF", "store's floor", "x")
    once("W", "BSZ", "ST-FLR\nB-SZ\nFIX", "KF", "store's floor", "x"); once("X", "FRESH", "ST-FLR\nFRESH\nFIX", "KS", "store", "x")
    avg("Y", "", "MG", "ST\nMODEL\nGND", "SUM(national model fixtures of the store, rounded)"); avg("Z", "", "MQ", "ST\nMODEL\nSTK-Q", "SUM(ST MODEL GND x FINAL DENSITY)", "q")
    b = "BGT-SALE"
    avg("AA", b, "BG", "CURRENT\nGND", "SUM(budgeted fixtures)"); avg("AB", b, "BQ", "CURRENT\nSTK-Q", "SUM(budgeted display qty)", "q")
    add("AC", b, "SQ", "SALE-Q", "q", s("SQ"), "SUM(budgeted sale qty of the month); months are added up"); add("AD", b, "BMAP", "MAP", "q", f"{s('BV')} / NULLIF({s('BQ')}, 0)", "STOCK-V / STK-Q")
    avg("AE", b, "BV", "STOCK-V", "SUM(budgeted display value)", "q")
    add("AF", b, "BSTR", "BGT STR", "q", f"{s('BQ')} / NULLIF({s('SD')}, 0)", "STK-Q / (SALE-Q / days of the month) = days of cover\nthe Excel divides every month by 31")
    add("AG", b, "SV", "SALE-V", "q", s("SV"), "SUM(budgeted sale value of the month); months are added up")
    for col, cid, label in (("AH", "GAPQ", "STK-Q"), ("AI", "GAPP", "STK\n%")):
        add(col, "STK GAP", cid, label, "f", "CAST(NULL AS VARCHAR)", "Empty in the Excel too: its formula is not known yet")
    for p, head, first, start, what in BLOCKS:
        i, r = at(start), "x" if p == "LW" else "q"
        avg(xl(i), head, f"{p}_FX", first, f"SUM(average stock of {what} / FINAL DENSITY) = fixtures the stock filled")
        avg(xl(i + 1), head, f"{p}_SQ", "SALE-Q", f"SUM(sale qty a day, average of {what})", r)
        cost = f"({s(p + '_SV')} - {s(p + '_GM')})"
        add(xl(i + 2), head, f"{p}_STR", "STR", r, f"IFF({cost} > 0, {s(p + '_KV')} / NULLIF({cost}, 0), NULL)", f"Average stock value / (sale value - GM value) a day of {what} = days of cover at cost")
        add(xl(i + 3), head, f"{p}_MAP", "MAP", r, f"{s(p + '_SV')} / NULLIF({s(p + '_SQ')}, 0)", "SALE-V / SALE-Q")
        avg(xl(i + 4), head, f"{p}_SV", "SALE-V", f"SUM(sale value a day, average of {what})", "q")
        add(xl(i + 5), head, f"{p}_ACH", "ST-FLR\nACH%", "p", f"100 * {s(p + '_GM')} / NULLIF({s(p + '_EX')}, 0)", "GP-PSF of the maj-cat / GP-PSF of its floor\na total = SUM(GM) / SUM(area x floor GP-PSF)")
        avg(xl(i + 6), head, f"{p}_RF", "AUTO\nREV FIX", "SUM(fixtures x ST-FLR ACH%) = fixtures the sale of that period earned")
    return sorted(out, key=lambda c: at(c[0]))


def months(rows, today):
    """[(202612, rows), ...] -> the dropdown: this month first (the newest plan month when it has none), then the plan's months in order, the newest year first."""
    have = sorted({int(r[0]) for r in rows if r[0]})
    if not have:
        return []
    now = today.year * 100 + today.month
    first = now if now in have else have[-1]
    fy = lambda m: m // 100 - (m % 100 <= 3)   # noqa: E731
    rest = sorted((m for m in have if m != first), key=lambda m: (-fy(m), m))
    return [{"value": str(m), "label": f"{MON[m % 100 - 1]}-{m // 100 % 100}"} for m in [first, *rest]]


NOTES = ["One row per month x store x maj-cat of DFS's D-Monthly plan, with the month's sale and display budget. Opens with this month; tick more in MONTH.",
         "The averages are a day's figures. The plan is only as new as its last run in DFS: LW, L30D and L-6MTH are those before that run, and the coming months repeat them.",
         "Stores without a display budget show no CURRENT GND, STK-Q and STOCK-V."]


def build(read, connect, _safe, prefix, cfg_table):
    """The report's explorer; read / connect are mis_sf_table's."""
    lock, cache = threading.Lock(), {"at": 0.0, "val": None}
    hx, groups, need = exprs(), collections.OrderedDict(), {}
    for _xl, head, cid, text, fmt, sql, tip in columns():
        if not cid.startswith("_d_"):
            need[cid] = set(re.findall(r"\bMS_\w+", sql))
            groups.setdefault(head or "STORE FIX / MODEL", []).append({"id": cid, "label": text, "fmt": fmt, "sql": sql, "tip": tip})
    groups = [{"group": g, "cols": cs} for g, cs in groups.items()]
    tables = (PLAN, SALE, DISP, STORE)

    def meta(refresh=False):
        with lock:
            if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
                return cache["val"]
            got = read(f"SELECT {month_sql('a')}, COUNT(*) FROM {PLAN} a GROUP BY 1")[1]
            t = read("SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', LAST_ALTERED), 'YYYY-MM-DD HH24:MI:SS'), TABLE_NAME FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'BRONZE' AND TABLE_NAME IN ("
                     + ", ".join(["%s"] * len(tables)) + ") ORDER BY 2", [x.split(".")[-1] for x in tables])[1]
            opts = months(got, datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).date())
            ex.pick = {"key": PICK, "col": "MONTH_ID", "label": "Month", "default": opts[0]["value"], "options": opts, "multi": True, "follow": True, "noun": "month",
                       "first": "this month"} if opts else None
            last = next((str(r[0]) for r in t if r[1] == PLAN.split(".")[-1]), time.strftime("%Y-%m-%d"))
            ready = {"run_id": None, "as_of": last[:10], "status": "OK", "started_at": None, "finished_at": last, "rows": sum(int(r[1]) for r in got), "error": None,
                     "build_id": "|".join(str(x[0]) for x in t)}
            val = {"ready": ready, "latest": ready, "history": [ready], "cat": {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": list(LEVELS)},
                   "notices": [f"Plan last run {last[:10]}.", *NOTES]}
            cache.update(at=time.time(), val=val)
            return val

    def source(_ready, keys=None):
        return from_sql(set().union(*(need.get(k, set()) for k in keys or [])), hx)

    ex = eng.Explorer(
        key="monthly-stock-sale-store", prefix=prefix, name="MONTHLY-STOCK-SALE-STORE", read=read, connect=connect, meta=meta, source=source,
        source_label="BRONZE.ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO and the month-wise sale / display budgets", levels=LEVELS,
        presets={"store": ["ST_CD", "SEG", "DIV", "MAJ_CAT"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]}, cfg_table=cfg_table, default_cols=[c["id"] for g in groups for c in g["cols"]],
        tile_sql={}, grain=GRAIN, first_dims=[], search=["ST_CD", "ST_NM", "MAJ_CAT", "SUB_DIV", "DIV", "CLUSTER"], rank_sql="COUNT(*)", sort_re=r"^MSS_SQ$",
        file_stem="MONTHLY_STOCK_SALE_STORE", rebuild=None, pick=None, unique_grain=True, sort_as={"MTH": "TRY_TO_DATE('01-' || {c}, 'DD-MON-YY')"})
    ex.par_count = True
    ex.total_keys = (PICK,)   # TOTAL = every store of the ticked months, not of the opening month
    return ex
