"""MR-ST-TTL-SCM report (24-Dec-2026, Nikhil: "MR-ST NIKHIL - develop this report the same as the Excel MR-ST-TTL-SCM-REPORT, layout,
grouping, sequence, columns; do not disturb other reports").

The report is the saved preset "MR-ST NIKHIL" of the ST-MJ Explorer. This file gives that page the Excel's columns (sheet
06-ST-MJ) which it did not have, ids MS_*, in families "MRST-SCM ...": added to the page's own catalogue only (attach), never
to mis_stmj_explorer._meta / _catalogue, so the reports built on those and the linked-column tables do not see them.
The joins below are made only for a query that shows an MS_ column needing them: every other preset runs the SQL it ran before.

columns() lists the Excel's columns in its order with their heading block; "_d_<column>" = the page's own store / product column.
Every column's SQL is an aggregate, right on a row, a sub total and the total. A column with no source is empty (MS_*, tip
"no source yet"): nothing is estimated in its place.

SOURCES beside STMJ_EXP (one row per store x maj-cat; 82 keys have two rows - joined quantities are split over them):
    sp  PULSE.V_PLN_LAYOUT                      accepted space plan: floor, floor's installed fixtures, cluster (CM, CM+1)
    gd  BRONZE.ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO   book-fold status, area per fixture, LYSP stock / floor achievement of the month
    dv  AKS_GOLD.VW_MIS_DISP_VS_SALE            final density, LYSP fixtures / display qty
    al  PULSE.V_BI_ALC_MRST_STMJ                stock after allocation, MJ STAT (latest run up to the as-of day)
    ly  BRONZE.DAY_WISE_ST_VAR_SALE x AKS_SILVER.SLV_LYSP_MASTER_PLANNING   last year's sale / GM on each store's own LYSP / LYSM day
SNAPSHOT: these sources take ~30 s to read together (Disp vs Sale alone scans 10 GB), so their figures are kept once per ST-MJ
build in PULSE.STMJ_SCM_X (one row per store x maj-cat, only the MSH_ helper columns): written after the scheduled ST-MJ build,
or in the background when the page finds none for the build it shows; until then the page reads the sources themselves.
To undo: drop PULSE.STMJ_SCM_X and remove the attach() lines at the end of mis_stmj_explorer.py and this file.
"""
import calendar
import datetime
import hashlib
import re
import threading
import time

T_DATA = "V2RETAIL.PULSE.STMJ_EXP"
T_LAYOUT = "V2RETAIL.PULSE.V_PLN_LAYOUT"
T_GND = "V2RETAIL.BRONZE.ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO"
T_DVS = "V2RETAIL.AKS_GOLD.VW_MIS_DISP_VS_SALE"
T_ALC = "V2RETAIL.PULSE.V_BI_ALC_MRST_STMJ"
T_SALE = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE"
T_SNAP = "V2RETAIL.PULSE.STMJ_SCM_X"
T_CAL = "V2RETAIL.AKS_SILVER.SLV_LYSP_MASTER_PLANNING"
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
WINS = ("TD", "L7D", "L30D")
GAP_LIM = 20   # % either way, as on the other MRST gap reports

# what each join gives: helper column -> its expression on the join
JOINS = {
    "sp": {"MSH_FL": "sp.FL", "MSH_FL_NM": "sp.FL_NM", "MSH_FL_INST": "sp.INST", "MSH_CLUSTER": "sp.CLUSTER"},
    "gd": {"MSH_BK_ST": "COALESCE(gd.BK_ST, gs.BK_ST)", "MSH_BK_MJ": "gd.BK_MJ", "MSH_APF": "COALESCE(gd.APF, gs.APF)", "MSH_LY_STK_Q": "gd.LY_Q / rn.N",
           "MSH_LY_STK_V": "gd.LY_V / rn.N", "MSH_LY_ACH": "gd.LY_ACH"},
    "dv": {"MSH_DEN": "dv.DEN", "MSH_LY_FIX": "dv.LY_FIX / rn.N",
           "MSH_LY_DISP": "dv.LY_DISP / rn.N"},
    "al": {"MSH_AFT_Q": "al.AFT_Q / rn.N", "MSH_AFT_MBQ": "al.AFT_MBQ / rn.N", "MSH_MJ_STAT": "al.MJ_STAT"},
    "ly": {f"MSH_{k}_{m}": f"ly.{k}_{m} / rn.N" for k in ("SP_TD", "SP_MTD", "SM_TD", "SM_MTD") for m in ("V", "GM")},
}
TEXT = {"MSH_FL", "MSH_FL_NM", "MSH_CLUSTER", "MSH_BK_ST", "MSH_BK_MJ", "MSH_MJ_STAT"}
FLOOR = {f"MSH_FP_{w}": w for w in WINS}   # the floor's GP PSF: a window over the store's floor, needs sp
_HELP = re.compile(r"\bMSH_\w+")


def _day(ready):
    try:
        return datetime.date.fromisoformat(str((ready or {}).get("as_of") or "")[:10])
    except ValueError:
        return datetime.date.today()


def _months(d):
    n = d.replace(day=1) + datetime.timedelta(days=32)
    return f"{d:%Y%m}", f"{n:%Y%m}"


def helpers(sql):
    return set(_HELP.findall(sql or ""))


def live(ready, need):
    """STMJ_EXP + the helper columns `need`, read from the sources themselves."""
    d = _day(ready)
    cm, nm = _months(d)
    fl = sorted(h for h in need if h in FLOOR)
    use = [j for j, cols in JOINS.items() if set(cols) & need or (j == "sp" and fl)]
    want = set(need) | ({"MSH_FL"} if fl else set())
    fy0 = d.year if d.month >= 4 else d.year - 1
    first = d.replace(day=1)
    lo, hi = first - datetime.timedelta(days=430), d - datetime.timedelta(days=300)
    sub = {
        "sp": f"SELECT TRIM(ST_CD) AS J_ST, TRIM(MAJ_CAT) AS J_MC, MAX(IFF(MONTH_ID = {cm}, NULLIF(TRIM(FL), ''), NULL)) AS FL,"
              f" MAX(IFF(MONTH_ID = {nm}, NULLIF(TRIM(FL), ''), NULL)) AS FL_NM, MAX(IFF(MONTH_ID = {cm}, INSTALLED_FIX, NULL)) AS INST,"
              f" MAX(CLUSTER) AS CLUSTER FROM {T_LAYOUT} WHERE MONTH_ID IN ({cm}, {nm}) GROUP BY 1, 2",
        "gd": "SELECT TRIM(ST_CD) AS J_ST, TRIM(MAJ_CAT) AS J_MC, MAX(BK_FLD_STATUS) AS BK_ST, MAX(BOOK_FOLD_CAT) AS BK_MJ,"
              " MAX(NULLIF(APF, 0))::FLOAT AS APF, SUM(LYSP_MONTH_AVG_STK_Q)::FLOAT AS LY_Q, SUM(LYSP_MONTH_AVG_STK_V)::FLOAT AS LY_V,"
              f" MAX(LYSP_MONTH_ST_FLR_ACH_PCT)::FLOAT AS LY_ACH FROM {T_GND} WHERE FY_YEAR = '{fy0}-{fy0 + 1}'"
              f" AND FY_MONTH = '{MON[d.month - 1]}' GROUP BY 1, 2",
        "dv": f"SELECT TRIM(ST_CD) AS J_ST, TRIM(MAJ_CAT) AS J_MC, MAX(IFF(MONTH_ID = {cm}, FINAL_DENSITY, NULL))::FLOAT AS DEN,"
              f" SUM(IFF(MONTH_ID = {cm}, LYSP_FIX, NULL))::FLOAT AS LY_FIX, SUM(IFF(MONTH_ID = {cm}, LYSP_DISP_Q, NULL))::FLOAT AS LY_DISP"
              f" FROM {T_DVS} WHERE MONTH_ID = {cm} GROUP BY 1, 2",
        "al": "SELECT TRIM(ST_CD) AS J_ST, TRIM(MAJ_CAT) AS J_MC, SUM(STK_AFTER)::FLOAT AS AFT_Q, SUM(ALC_MBQ)::FLOAT AS AFT_MBQ,"
              f" MAX(MJ_STAT) AS MJ_STAT FROM {T_ALC} WHERE REPORT_DATE = (SELECT MAX(REPORT_DATE) FROM {T_ALC} WHERE REPORT_DATE <= '{d}'::DATE)"
              " GROUP BY 1, 2",
        # each store's own last-year day of every day of the month so far (festival-shifted by the LYSP master); a last-year day
        # standing for two days counts twice
        "ly": "SELECT s.ST_CD AS J_ST, UPPER(TRIM(s.MAJ_CAT)) AS J_MC, "
              + ", ".join(f"SUM(s.{src} * c.{k})::FLOAT AS {k}_{m}" for k in ("SP_TD", "SP_MTD", "SM_TD", "SM_MTD")
                          for m, src in (("V", "SALE_V"), ("GM", "GM_V")))
              + f" FROM {T_SALE} s JOIN (SELECT ST, DT, SUM(IFF(K = 'P' AND CD = '{d}'::DATE, 1, 0)) AS SP_TD, SUM(IFF(K = 'P', 1, 0)) AS SP_MTD,"
              f" SUM(IFF(K = 'M' AND CD = '{d}'::DATE, 1, 0)) AS SM_TD, SUM(IFF(K = 'M', 1, 0)) AS SM_MTD FROM ("
              + " UNION ALL ".join(f"SELECT DISTINCT TRIM(ST_CD) AS ST, CAL_DATE::DATE AS CD, {c}::DATE AS DT, '{k}' AS K FROM {T_CAL}"
                                   f" WHERE CAL_DATE BETWEEN '{first}'::DATE AND '{d}'::DATE" for c, k in (("LYS_DATE", "P"), ('"LYSM DATE"', "M")))
              + f") GROUP BY 1, 2) c ON c.ST = s.ST_CD AND c.DT = s.DT WHERE s.DT BETWEEN '{lo}'::DATE AND '{hi}'::DATE GROUP BY 1, 2",
    }
    sel = [f"{e} AS {h}" for j in use for h, e in JOINS[j].items() if h in want]
    sql = f"SELECT t.*, {', '.join(sel)} FROM (SELECT *, COUNT(*) OVER (PARTITION BY ST_CD, MAJ_CAT) AS MSH_N FROM {T_DATA}) t"
    sql = sql.replace("rn.N", "t.MSH_N")
    for j in use:
        sql += f" LEFT JOIN ({sub[j]}) {j} ON {j}.J_ST = t.ST_CD AND {j}.J_MC = t.MAJ_CAT"
    if "gd" in use:   # area per fixture and book-fold status are the store's: also for a maj-cat the table does not list (new ones)
        sql += f" LEFT JOIN (SELECT J_ST, MAX(APF) AS APF, MAX(BK_ST) AS BK_ST FROM ({sub['gd']}) GROUP BY 1) gs ON gs.J_ST = t.ST_CD"
    if fl:
        p = "OVER (PARTITION BY u.ST_CD, u.MSH_FL)"
        sql = ("SELECT u.*, " + ", ".join(f"IFF(u.MSH_FL IS NULL, NULL, SUM(u.W_{FLOOR[h]}__AVG_GM_V) {p}"
                                           f" / NULLIF(SUM(u.W_{FLOOR[h]}__AVG_AREA) {p}, 0)) AS {h}" for h in fl) + f" FROM ({sql}) u")
    return f"({sql})"


ALL = set().union(*JOINS.values()) | set(FLOOR)
RETRY_S = 600
_snap = {"key": None, "at": 0.0, "tried": 0.0, "busy": False}
_lock = threading.Lock()


def _key(ready):
    """The snapshot a page needs: its ST-MJ build + the way the helper columns are read (a change here makes a new one)."""
    return f"{(ready or {}).get('build_id')}|{hashlib.md5(live(ready, ALL).encode()).hexdigest()[:10]}"


def snapshot(connect, ready):
    """Write the helper columns of this build (one statement: readers see the old table or the new one). -> rows"""
    key, cols = _key(ready), sorted(ALL)
    conn = connect(compute=True)
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE OR REPLACE TRANSIENT TABLE {T_SNAP} AS SELECT '{key}' AS SNAP_KEY, ST_CD, MAJ_CAT,"
                    f" {', '.join(f'MAX({c}) AS {c}' for c in cols)} FROM {live(ready, ALL)} GROUP BY ST_CD, MAJ_CAT")
        cur.execute(f"SELECT COUNT(*) FROM {T_SNAP}")
        n = cur.fetchone()[0]
    finally:
        conn.close()
    _snap.update(key=key, at=time.time())
    return n


def _snap_ok(read, connect, ready):
    """Is the snapshot of this build there? If not, start one in the background (at most every RETRY_S)."""
    key, now = _key(ready), time.time()
    if _snap["key"] == key:
        return True
    if now - _snap["at"] < 20:
        return False
    _snap["at"] = now
    try:
        rows = read(f"SELECT SNAP_KEY FROM {T_SNAP} LIMIT 1")[1]
        if rows and rows[0][0] == key:
            _snap["key"] = key
            return True
    except Exception:  # noqa: BLE001 - not made yet
        pass
    with _lock:
        go = not _snap["busy"] and now - _snap["tried"] > RETRY_S
        if go:
            _snap.update(busy=True, tried=now)

    def run():
        try:
            print(f"MRST-SCM snapshot: {snapshot(connect, ready)} rows", flush=True)
        except Exception as e:  # noqa: BLE001 - the page goes on reading the sources
            print(f"MRST-SCM snapshot failed ({str(e)[:200]})", flush=True)
        finally:
            _snap["busy"] = False
    if go:
        threading.Thread(target=run, name="mrst-scm-snapshot", daemon=True).start()
    return False


def source(ready, need, read=None, connect=None):
    """The FROM of a query using the helper columns `need`: STMJ_EXP alone when there are none."""
    if not need:
        return T_DATA
    if read is None or not _snap_ok(read, connect, ready):
        return live(ready, need)
    return (f"(SELECT t.*, {', '.join('x.' + h for h in sorted(need))} FROM {T_DATA} t"
            f" LEFT JOIN {T_SNAP} x ON x.ST_CD = t.ST_CD AND x.MAJ_CAT = t.MAJ_CAT)")


# ---------------------------------------------------------------- the columns

def columns(have, ready):
    """[(Excel column, block, id, heading, fmt, sql, tip)] in the Excel's order. fmt: x decimal, q quantity, v value, p percent
    (x100), f text. `have` = STMJ_EXP's columns: one it lacks reads as empty instead of failing the page."""
    d = _day(ready)
    cm, nm = _months(d)
    m0, m1 = MON[d.month - 1], MON[int(nm[4:]) - 1]
    dim = calendar.monthrange(d.year, d.month)[1]

    def c(n):
        return f'"{n}"' if n in have or n.startswith("MSH_") else "NULL::FLOAT"

    def s(n):
        return f"SUM({c(n)})"

    def div(a, b, k=""):
        return f"{k}({a}) / NULLIF({b}, 0)"

    def one(n):
        return f"IFF(MIN({c(n)}) = MAX({c(n)}), MAX({c(n)}), NULL)"   # one value in the group (COUNT DISTINCT is 5x slower)

    def wavg(n, w):   # one value: as it is; several: weighted
        return f"IFF(MIN({n}) = MAX({n}), MAX({n}), SUM({n} * {w}) / NULLIF(SUM(IFF({n} IS NULL, NULL, {w})), 0))"

    def gap(a, b):
        return f"IFF(NVL({b}, 0) = 0, 0, ({a}) / NULLIF({b}, 0) * 100 - 100)"

    def flag(p):
        return f"IFF(ABS({p}) > {GAP_LIM}, 'GAP', '')"

    L, D, N = (lambda m: f"L_{cm}__{m}"), (lambda m: f"D_{cm}__{m}"), (lambda m: f"L_{nm}__{m}")
    den = c("MSH_DEN")
    gnd, mdl = s(L("GANDOLA")), s(D("MODEL_FIX"))
    a_td, a_l7, a_l30 = s(L("AUTO_FIX_MTD")), s(L("AUTO_FIX_L7D")), s(L("AUTO_FIX_L30D"))
    aq = {w: f"SUM({c(L('AUTO_FIX_' + w))} * {den})" for w in ("L7D", "MTD", "L30D")}
    mmbq = f"SUM({c(D('MODEL_FIX'))} * {den})"
    disp, disp_v = s(L("DISPLAY")), s(L("DISPLAY_V"))
    asp = f"{c(L('SALE_BGT_V'))} / NULLIF({c(L('SALE_BGT_Q'))}, 0)"
    bk = f"({c('MSH_BK_ST')} = 'BOOK-FOLD' AND {c('MSH_BK_MJ')} = 'YES')"
    act = f"{c('K_0001__STOCK_Q')} / NULLIF({den}, 0)"
    h_q = f"(NVL({c('K_0001__STOCK_Q')}, 0) + NVL({c('V_PV__STORE-HUB-SIT-QTY')}, 0))"
    h_v = f"(NVL({c('K_0001__STOCK_V')}, 0) + NVL({c('V_PV__STORE-HUB-SIT-VAL')}, 0))"
    ppa = f"{c('MSH_APF')} / NULLIF({den}, 0)"
    b_v, b_q = s(L("SALE_BGT_V")), s(L("SALE_BGT_Q"))
    sh = lambda want, got: f"SUM(GREATEST(NVL({want}, 0) - {got}, 0))"   # noqa: E731
    ex = lambda want, got: f"SUM(GREATEST({got} - NVL({want}, 0), 0))"   # noqa: E731
    # store-level installed fixtures, on every row of the store: one store shows it, several add it once each
    inst = f"IFF(MIN(ST_CD) = MAX(ST_CD), MAX({c('D__ST_INSTALLED_FIX')}), NULL)"
    one_fl = f"MIN(ST_CD) = MAX(ST_CD) AND MIN(NVL({c('MSH_FL')}, '')) = MAX(NVL({c('MSH_FL')}, ''))"
    fl_inst = f"IFF({one_fl}, MAX({c('MSH_FL_INST')}), NULL)"
    fl_area = f"IFF({one_fl}, MAX({c('MSH_FL_INST')} * {c('MSH_APF')}), NULL)"

    def psf(w):
        return div(s(f"W_{w}__AVG_GM_V"), f"SUM(IFF({c(f'W_{w}__AVG_GM_V')} IS NULL, NULL, {c(f'W_{w}__AVG_AREA')}))")

    def fpsf(w):
        return wavg(c(f"MSH_FP_{w}"), c(f"W_{w}__AVG_AREA"))

    def ach(w):
        f = f"{c(f'MSH_FP_{w}')} * {c(f'W_{w}__AVG_AREA')}"
        return f"100 * SUM(IFF({f} IS NULL, NULL, {c(f'W_{w}__AVG_GM_V')})) / NULLIF(SUM(IFF({c(f'W_{w}__AVG_GM_V')} IS NULL, NULL, {f})), 0)"

    def hv(a, b):   # DFS's own rule (VW_MIS_ST_MJ Z_*__HV) on the two achievements
        a, b = f"NVL({ach(a)}, 0)", f"NVL({ach(b)}, 0)"
        return (f"CASE WHEN NVL({s('K_0001__STOCK_Q')}, 0) <= 0 THEN 'NA' WHEN {a} <= 50 AND {b} <= 50 THEN 'VV'"
                f" WHEN {a} >= 150 OR {b} >= 150 THEN 'HH' WHEN {a} > 130 OR {b} > 130 THEN 'H'"
                f" WHEN ({a} > 50 AND {a} < 70) OR ({b} > 50 AND {b} < 70) THEN 'V' ELSE 'NA' END")

    def strw(w):
        q = c(f"W_{w}__AVG_SALE_Q")
        r = c(f"W_{w}__STR")
        return f"IFF(COUNT(*) = 1, MAX({r}), SUM({r} * {q}) / NULLIF(SUM(IFF({r} IS NULL, 0, {q})), 0))"

    out = []

    def add(xl, block, cid, label, fmt, sql, tip):
        out.append((xl, block, cid if cid.startswith("_d_") else "MS_" + cid, label, fmt, sql, tip))

    def none(xl, block, cid, label, fmt="x", why=""):
        add(xl, block, cid, label, fmt, "CAST(NULL AS VARCHAR)" if fmt == "f" else "CAST(NULL AS FLOAT)",
            f"{label.replace(chr(10), ' ')} - no source yet (blank)" + (f": {why}" if why else ""))

    def dimc(xl, col, label):
        add(xl, "", "_d_" + col, label, "", "", "")

    # A - V: store and product
    dimc("A", "ST_CD", "ST CD"); dimc("B", "ST_NM", "ST NM"); dimc("C", "RDC_CD", "RDC"); dimc("D", "STATE", "STATE NM")
    dimc("E", "AREA", "TERITORY NO"); dimc("F", "ZONE", "ZONE")
    add("G", "", "CLUSTER", "CLUSTER-\nCODE", "f", one("MSH_CLUSTER"), "CLUSTER-CODE of the store\nsource: accepted space plan (V_PLN_LAYOUT)")
    dimc("H", "OLD_NEW", "ST STATUS"); dimc("I", "SEG", "SEG"); dimc("J", "DIV", "DIV"); dimc("K", "REG", "REGIONAL")
    add("L", "", "FLR", "FLR", "f", one("MSH_FL"), f"Floor of the store x maj-cat in {m0}\nsource: accepted space plan (V_PLN_LAYOUT)")
    add("M", "", "FLR_NM", f"{m1}\nFLR", "f", one("MSH_FL_NM"), f"Floor of the store x maj-cat in {m1}\nsource: accepted space plan (V_PLN_LAYOUT)")
    dimc("N", "SUB_DIV", "S-DIV"); dimc("O", "MAJ_CAT", "MJ"); add("P", "", "SSN", "SSN", "f", one("SSN"), "Season of the maj-cat")
    add("Q", "", "MJ_STAT", "MJ\nSTAT", "f", one("MSH_MJ_STAT"), "MJ STAT of the store x maj-cat in the latest MR-ST-MJ-ALC run (ACT / T-ACT ...)")
    add("R", "", "BK_ST", "BOOK FLD\nST_STATUS", "f", one("MSH_BK_ST"), "BOOK-FOLD or NRML store\nsource: DFS auto gondola table, BK_FLD_STATUS")
    add("S", "", "BK_MJ", "BOOK FLD\nMJ_STATUS", "f", f"IFF({one('MSH_BK_MJ')} = 'YES', 'YES', '')", "YES = a book-fold maj-cat\nsource: DFS auto gondola table, BOOK_FOLD_CAT")
    none("T", "", "DPN", "DPN\nH/L", "f"); none("U", "", "URL", "URL HYP\nLINK", "f")
    add("V", "", "KEY", "ST CD\n&MJ", "f", "IFF(MIN(ST_CD) = MAX(ST_CD) AND MIN(MAJ_CAT) = MAX(MAJ_CAT), MAX(ST_CD) || MAX(MAJ_CAT), NULL)", "ST CD and MJ joined (the Excel's look-up key)")

    # X - AZ: fixtures
    F = "FIX"
    add("X", F, "FL_INST", "ST-FLR\nINST\nGND", "x", fl_inst, "Installed gondolas of the maj-cat's floor - one value per store x floor, so not added over rows (blank on a total of several floors)\nsource: accepted space plan INSTALLED_FIX")
    add("Y", F, "ST_INST", "ST- INST\nGND", "x", inst, "Installed gondolas of the store - one value per store, not added over rows (blank on a total of several stores)\nsource: DFS Disp vs Sale ST_INSTALLED_FIX")
    add("Z", F, "MDL_GND", "ST MDL\nGND", "x", mdl, f"SUM(model fixtures of {m0})\nsource: DFS Disp vs Sale MODEL_FIX")
    add("AA", F, "CUR_GND", "CURRENT\nGND", "x", gnd, f"SUM(budget gondolas of {m0})\nsource: DFS Plan Store Live GANDOLA")
    add("AB", F, "NM_GND", f"{m1}\nBGT", "x", s(N("GANDOLA")), f"SUM(budget gondolas of {m1})\nsource: DFS Plan Store Live GANDOLA")
    none("AC", F, "FRESH_FIX", "FRESH\nDISP\nFIX"); none("AD", F, "NEW_BK_FIX", "NEW\nBOOK-FOLD\nFIX")
    add("AE", F, "ALC_GND", "ALC\nGND", "x", s("Q_ADP__FIXTURE"), "SUM(allocation gondolas)\nsource: DFS Alloc Desp current month FIXTURE")
    B = F + " / AUTO-GND(ST-FIX CAP)"
    for xl, k, lb in (("AF", "TD", "TD"), ("AG", "L7D", "L-7D"), ("AH", "L4W", "L-4WK")):
        none(xl, B, "CAP_" + k, lb, why="DFS gives no auto fixtures capped to the store's fixtures")
    B = F + " / AUTO-GND"
    add("AI", B, "AUTO_TD", "TD", "x", a_td, "SUM(auto fixtures, month to date)\nsource: DFS Plan Store Live AUTO_FIX_MTD")
    add("AJ", B, "AUTO_L7D", "L-7D", "x", a_l7, "SUM(auto fixtures, last 7 days)\nsource: DFS Plan Store Live AUTO_FIX_L7D")
    add("AK", B, "AUTO_L4W", "L-4WK", "x", a_l30, "SUM(auto fixtures, last 30 days)\nsource: DFS Plan Store Live AUTO_FIX_L30D")
    B = F + " / LYSP-GND"
    lyf = s("MSH_LY_FIX")
    add("AL", B, "LYSP_BGT", "BGT", "x", lyf, f"SUM(LYSP fixtures of {m0})\nsource: DFS Disp vs Sale LYSP_FIX")
    none("AM", B, "LYSP_AUTO", "AUTO")
    B = F + " / TTL GND BGT"
    add("AN", B, "TTL_BGT", "BGT", "x", gnd, "= CURRENT GND")
    add("AO", B, "TTL_ACT", "ACT", "x", f"SUM({act})", "SUM(0001 stock Q / final density): the gondolas today's 0001 stock fills (DFS's stock-base fixture rule)")
    B = F + " / NORMAL GND"
    add("AP", B, "N_BGT", "N BGT\nGND", "x", f"SUM(IFF({bk}, 0, {c(L('GANDOLA'))}))", "CURRENT GND of the rows that are not book-fold (all but a book-fold maj-cat in a BOOK-FOLD store)")
    add("AQ", B, "N_ACT", "N ACT\nGND", "x", f"SUM(IFF({bk}, 0, {act}))", "TTL GND ACT of the rows that are not book-fold")
    none("AR", B, "SET_WISE", "SET\nWISE"); none("AS", B, "MIX", "MIX")
    B = F + " / ACT-STK-BASE-FIX"
    none("AT", B, "SB_CART", "C-ART\nFIX"); none("AU", B, "SB_BS", "BS\nFIX"); none("AV", B, "SB_NOR", "NOR\nFIX")
    B = F + " / BIG SIZE"
    none("AW", B, "BS_BGT", "BIG\nSIZE_BGT"); none("AX", B, "BS_ACT", "BIG\nSIZE")
    B = F + " / BOOK FOLD"
    add("AY", B, "BK_BGT", "BK FOLD\nBGT", "x", f"SUM(IFF({bk}, {c(L('GANDOLA'))}, 0))", "CURRENT GND of the book-fold rows (a book-fold maj-cat in a BOOK-FOLD store)")
    add("AZ", B, "BK_ACT", "ACT\nBK", "x", f"SUM(IFF({bk}, {act}, 0))", "TTL GND ACT of the book-fold rows")

    # BB - BI: gondola gap
    B = "GND GAP"
    for x1, x2, k, lb, ref, nmr in (("BB", "BC", "MDL", "BGT VS\nMODEL\nGAP", mdl, "ST MDL GND"), ("BD", "BE", "AUTO", "BGT VS\nAUTO\nGAP", a_l7, "AUTO-GND L-7D"),
                                    ("BF", "BG", "LYSP", "BGT VS\nLYSP\nGAP", lyf, "LYSP-GND BGT")):
        add(x1, B, "GG_" + k, lb, "p", gap(gnd, ref), f"CURRENT GND / {nmr} - 1 (0 when {nmr} is 0)")
        add(x2, B, "GG_" + k + "_F", "GAP", "f", flag(gap(gnd, ref)), f"GAP when the % before it is above +{GAP_LIM}% or below -{GAP_LIM}%")
    none("BH", B, "GG_LYA", "BGT VS\nLYSP AUTO\nGAP", "p", "needs LYSP-GND AUTO"); none("BI", B, "GG_LYA_F", "GAP", "f", "needs LYSP-GND AUTO")

    # BK - BM: STR
    B = "1+6-STR"
    for xl, w, lb in (("BK", "TD", "TD"), ("BL", "L7D", "L-7D"), ("BM", "L30D", "L-4WK")):
        add(xl, B, "STR_" + w, lb + "\nSTR", "x", strw(w), f"DFS day trend STR, {lb}; a total = sale-weighted average of its rows")

    # BO - CI: GP PSF
    P = "PD-AVG-GP-PSF"
    w3 = (("TD", "TD"), ("L7D", "L-7D"), ("L30D", "L-4WK"))
    for xl, (w, lb) in zip(("BO", "BP", "BQ"), w3):
        add(xl, P + " / BGT-SALE-V", "BSV_" + w, lb, "v", f"{b_v} / {dim}", f"Per-day sale budget = {m0} MTH BGT / {dim} days (the same for every window: only {m0} onwards has a budget in this table)")
    for xl, (w, lb) in zip(("BR", "BS", "BT"), w3):
        none(xl, P + " / BGT-GP-PSF", "BGP_" + w, lb, why="no GP budget")
    for xl, (w, lb) in zip(("BU", "BV", "BW"), w3):
        add(xl, P, "PSF_" + w, lb + "\nGP PSF", "x", psf(w), f"Average GM V per day / average area, {lb}\nsource: DFS day trend VW_DT_ST_MJ_TR")
    for xl, (w, lb) in zip(("BX", "BY", "BZ"), w3):
        add(xl, P + " / ST-FLR-GP-PSF", "FPSF_" + w, lb, "x", fpsf(w), "GP PSF of the store's whole floor = GM V of its maj-cats / their area (worked out here: DFS's floor feed is empty); a total of several floors is area-weighted")
    for xl, (w, lb) in zip(("CA", "CB", "CC"), w3):
        none(xl, P + " / BGT-GP-ACH%", "BGA_" + w, lb, "p", "no GP budget")
    for xl, (w, lb) in zip(("CD", "CE", "CF"), w3):
        add(xl, P + " / ST-MJ-ACH%", "ACH_" + w, lb, "p", ach(w), f"{lb} GP PSF / {lb} ST-FLR-GP-PSF")
    add("CG", P + " / ST-MJ-ACH%", "ACH_LYSP", "LYSP", "p", f"100 * IFF(COUNT({c('MSH_LY_ACH')}) = 1, MAX({c('MSH_LY_ACH')}), NULL)", f"The row's GP PSF / its floor's in {m0} last year (blank on a total)\nsource: DFS auto gondola table LYSP_MONTH_ST_FLR_ACH_PCT")
    rule = "VV both <= 50%, HH either >= 150%, H either above 130%, V either 50 - 70%, else NA; NA without 0001 stock (DFS's rule)"
    add("CH", "", "HV_TD", "GP-H/V\nSTATUS\n(TD-7D)", "f", hv("TD", "L7D"), "From ST-MJ-ACH% TD and L-7D: " + rule)
    add("CI", "", "HV_L7D", "GP-H/V\nSTATUS\n(L-7D-30D)", "f", hv("L7D", "L30D"), "From ST-MJ-ACH% L-7D and L-4WK: " + rule)

    # CK - DD: stock value
    B = "ST-STK-V"
    add("CK", B, "MBV", f"{m0} DISP\nMBV", "v", disp_v, f"SUM(display budget value of {m0})\nsource: DFS Plan Store Live DISPLAY_V")
    add("CL", B, "MBV_NM", f"{m1} DISP\nMBV", "v", s(N("DISPLAY_V")), f"SUM(display budget value of {m1})\nsource: DFS Plan Store Live DISPLAY_V")
    add("CM", B, "AUTO_V", "AUTO-DISP\nSTK-V", "v", f"SUM({c(L('AUTO_FIX_L7D'))} * {den} * {asp})", "AUTO DISP-Q L7D x budget ASP (SALE BGT V / SALE BGT Q - DFS's rule for DISP MBV)")
    add("CN", B, "TRF_V", "BGT\nTRF-IN\nSTK-V", "v", f"SUM({c(L('TRANSFER_QTY'))} * {asp})", f"Budget transfer-in qty of {m0} x budget ASP\nsource: DFS Plan Store Live TRANSFER_QTY")
    none("CO", B, "CF_V", "BGT-CF\nSTK-V", "v", "the weekly transfer-in plan with closing stock is dated and does not agree with Plan Store Live")
    stk = (("V01", "V01", "K_SDC_V01"), ("V02", "V02", "K_LQ_V02"), ("0001", "0001\nACT\nSTK", "K_0001"), ("0005", "0005\nACT\nSTK", "K_0005"),
           ("0006", "0006\nACT\nSTK", "K_0006"), ("0017", "0017\nACT\nSTK", "K_0017"), ("HF", "HUB PRD\n(FRESH)", "K_F_HUBPRD"), ("HG", "HUB PRD\n(GRT)", "K_G_HUBPRD"))
    for xl, (k, lb, t) in zip(("CP", "CQ", "CR", "CS", "CT", "CU", "CV", "CW"), stk):
        add(xl, B, "SV_" + k, lb + ("-V" if "STK" in lb else ""), "v", s(t + "__STOCK_V"), f"SUM(stock value)\nsource: ST-MJ {t}__STOCK_V")
    add("CX", B, "LYSP_V", "LYSP\nSTK-V", "v", s("MSH_LY_STK_V"), f"Average stock value of {m0} last year\nsource: DFS auto gondola table LYSP_MONTH_AVG_STK_V")
    add("CY", B, "FR_V", "FILL\nRATE%", "p", div(f"SUM({h_v})", disp_v, "100 * "), f"(0001 stock V + in transit V) / {m0} DISP MBV")
    add("CZ", B, "SH_V", "SHORT", "v", sh(c(L("DISPLAY_V")), h_v), f"{m0} DISP MBV - (0001 stock V + in transit V), where short; a total adds the short rows only")
    add("DA", B, "EX_V", "EXCESS", "v", ex(c(L("DISPLAY_V")), h_v), f"(0001 stock V + in transit V) - {m0} DISP MBV, where excess; a total adds the excess rows only")
    add("DB", B, "INTRA_V", "INTRA", "v", s("K_0099_STORE__STOCK_V"), "SUM(0099 store in-transit value)")
    msa = "warehouse stock is per RDC, not per store, and takes about 20 s to read"
    none("DC", B, "MSA_V", "TTL-MSA\nV02-VAL", "v", msa)
    add("DD", B, "TTL_V", "TTL STORE\nVAL", "v", s("K_TOTAL_STORE_STOCK__STOCK_V"), "SUM(total store stock value)")

    # DF - EP: stock quantity
    B = "ST-STK-Q"
    add("DF", B, "MMBQ", f"{m0} MDL\nMBQ", "q", mmbq, f"ST MDL GND x final density ({m0} model gondolas)")
    add("DG", B, "MMBQ_NM", f"{m1} MDL\nMBQ", "q", f"SUM({c(f'D_{nm}__MODEL_FIX')} * {den})", f"Model gondolas of {m1} x final density")
    add("DH", B, "MBQ", f"DISP MBQ\n(PUR)\n{m0}", "q", disp, f"SUM(display budget qty of {m0})\nsource: DFS Plan Store Live DISPLAY")
    add("DI", B, "MBQ_NM", f"DISP MBQ\n(PUR)\n{m1}", "q", s(N("DISPLAY")), f"SUM(display budget qty of {m1})\nsource: DFS Plan Store Live DISPLAY")
    add("DJ", B, "CONS", "FINAL\nDENSITY\nCONS%", "p", wavg(c("Q_ADP__DISP_CONSIDERATION"), c("Q_ADP__FIXTURE")), "Share of the density the allocation uses; a total is weighted by ALC GND\nsource: DFS Alloc Desp DISP_CONSIDERATION")
    add("DK", B, "FIX_MBQ", f"DISP-FIX\nMBQ\n{m0}", "q", f"SUM({c(L('GANDOLA'))} * {den})", "CURRENT GND x AVG DENCT (final density)")
    add("DL", B, "ALC_MBQ", "ALC\nMBQ", "q", s("Q_ADP__DISP_Q"), "SUM(allocation display qty)\nsource: DFS Alloc Desp DISP_Q")
    add("DM", B, "AQ_L7D", "AUTO\nDISP-Q\nL7D", "q", aq["L7D"], "AUTO-GND L-7D x final density")
    add("DN", B, "AQ_L7D_D", "DIFF.\nL7D-AUTO VS\nBGT DISP", "q", f"NVL({aq['L7D']}, 0) - NVL({disp}, 0)", f"AUTO DISP-Q L7D - DISP MBQ {m0}")
    add("DO", B, "AQ_MTD", "AUTO\nDISP-Q\nMTD", "q", aq["MTD"], "AUTO-GND TD (month to date) x final density")
    add("DP", B, "AQ_MTD_D", "DIFF.\nMTD-AUTO VS\nBGT DISP", "q", f"NVL({aq['MTD']}, 0) - NVL({disp}, 0)", f"AUTO DISP-Q MTD - DISP MBQ {m0}")
    for xl, (k, lb, t) in zip(("DQ", "DR", "DS", "DT", "DU", "DV", "DW", "DX"), stk):
        add(xl, B, "SQ_" + k, lb + ("-Q" if "STK" in lb else ""), "q", s(t + "__STOCK_Q"), f"SUM(stock qty)\nsource: ST-MJ {t}__STOCK_Q")
    add("DY", B, "LYSP_Q", "LYSP\nSTK-Q", "q", s("MSH_LY_STK_Q"), f"Average stock qty of {m0} last year\nsource: DFS auto gondola table LYSP_MONTH_AVG_STK_Q")
    add("DZ", B, "FR_Q", "FILL\nRATE%", "p", div(f"SUM({h_q})", disp, "100 * "), f"(0001 stock Q + in transit Q) / DISP MBQ {m0}")
    add("EA", B, "FR_ALC", "AFT-ALC-\nFR%", "p", div(s("MSH_AFT_Q"), s("MSH_AFT_MBQ"), "100 * "), "Store stock after allocation / ALC MBQ of the latest MR-ST-MJ-ALC run up to the as-of day")
    al7 = f"{c(L('AUTO_FIX_L7D'))} * {den}"
    add("EB", B + " / BGT-SH/EX", "SH_Q", "SH", "q", sh(c(L("DISPLAY")), h_q), f"DISP MBQ {m0} - (0001 stock Q + in transit Q), where short; a total adds the short rows only")
    add("EC", B + " / BGT-SH/EX", "EX_Q", "EX", "q", ex(c(L("DISPLAY")), h_q), f"(0001 stock Q + in transit Q) - DISP MBQ {m0}, where excess; a total adds the excess rows only")
    add("ED", B + " / AUTO-SH/EX", "ASH_Q", "SH", "q", sh(al7, h_q), "AUTO DISP-Q L7D - (0001 stock Q + in transit Q), where short")
    add("EE", B + " / AUTO-SH/EX", "AEX_Q", "EX", "q", ex(al7, h_q), "(0001 stock Q + in transit Q) - AUTO DISP-Q L7D, where excess")
    for xl, w, lb in (("EF", "MTD", "MTD\nAVG-STK"), ("EG", "L7D", "L_7D\nAVG"), ("EH", "L30D", "L_30D\nAVG")):
        add(xl, B + " / 0001-AVG-STK-Q30-DAYS", "AVS_" + w, lb, "q", s(f"W_{w}__AVG_STK_Q"), "Average 0001 stock qty of the window\nsource: DFS day trend VW_DT_ST_MJ_TR")
    A = B + " / AUTO-STK-Q"
    none("EI", A, "AS_TD", "TD", "q", "DFS has no one-day auto fixtures")
    for xl, w, lb in (("EJ", "MTD", "MTD"), ("EK", "L7D", "L-7D"), ("EL", "L30D", "L-30D")):
        add(xl, A, "AS_" + w, lb, "q", aq[w], f"Auto fixtures {lb} x final density")
    add("EM", B, "INTRA_Q", "INTRA", "q", s("K_0099_STORE__STOCK_Q"), "SUM(0099 store in-transit qty)")
    add("EN", B, "STO", "STO", "q", s("V_PV__ST_STO_PEN_QTY"), "SUM(store STO pending qty)")
    none("EO", B, "MSA_Q", "TTL-MSA\nV02-QTY", "q", msa)
    add("EP", B, "TTL_Q", "TTL STORE\nQTY", "q", s("K_TOTAL_STORE_STOCK__STOCK_Q"), "SUM(total store stock qty)")

    # ER - GX: budget, sale, GM
    till = f"{b_v} * {d.day} / {dim}"
    same = f"\n(no separate target feed: MTH TRG = MTH BGT, as on the other MRST reports)"
    B = "BGT-V"
    add("ER", B, "PD_V", "PD SALE\nTGT", "v", f"{b_v} / {dim}", f"{m0} MTH TRG / {dim} days")
    add("ES", B, "TRG_V", f"{m0} MTH\nTRG", "v", b_v, f"SUM(sale budget V of {m0})" + same)
    add("ET", B, "BGT_V", f"{m0} MTH\nBGT", "v", b_v, f"SUM(sale budget V of {m0})\nsource: DFS Plan Store Live SALE_BGT_V")
    add("EU", B, "BGT_V_NM", f"{m1} MTH\nBGT", "v", s(N("SALE_BGT_V")), f"SUM(sale budget V of {m1})\nsource: DFS Plan Store Live SALE_BGT_V")
    add("EV", B, "BGT_TD", "TD", "v", till, f"Budget till date = {m0} MTH BGT x {d.day} / {dim} days")
    B = "SALE-V-(REF-DATA)"

    def tot(k, xls, m, meas, fmt):
        for xl, w, lb in xls:
            src = f"S_{w}__{meas}"
            add(xl, m, f"{k}_{w}", lb, fmt, s(src), f"SUM({src})")

    def avg(k, x7, x4, m, meas, fmt):
        add(x7, m, k + "_A7", "AVG\nL-7D", fmt, f"{s('S_LAST_7DAYS__' + meas)} / 7", "L-7D / 7 days")
        add(x4, m, k + "_A4", "AVG\nL-4WK", fmt, f"{s('S_LAST_4WEEK__' + meas)} / 28", "L-4WK / 28 days")
    tot("S", (("EW", "TD", "TD"), ("EX", "MTD", "MTD")), B, "SALE_V", "v")
    add("EY", B, "S_TILL", "BGT TILL\nDATE", "v", till, f"{m0} MTH BGT x {d.day} / {dim} days")
    add("EZ", B + " / DFS-AUTO-SALE", "DFS_V", m0, "v", s(D("AUTO_SALE_V")), f"SUM(DFS auto sale V of {m0})\nsource: DFS Disp vs Sale AUTO_SALE_V")
    add("FA", B + " / DFS-AUTO-SALE", "DFS_V_NM", m1, "v", s(f"D_{nm}__AUTO_SALE_V"), f"SUM(DFS auto sale V of {m1})\nsource: DFS Disp vs Sale AUTO_SALE_V")
    avg("S", "FB", "FC", B, "SALE_V", "v")
    tot("S", (("FD", "LAST_7DAYS", "L-7D"), ("FE", "LAST_4WEEK", "L-4WK"), ("FF", "QTR", "QTR\nTILL-DT")), B, "SALE_V", "v")
    tot("SA", (("FG", "LAST_6MONTH", "L-6MTH"), ("FH", "LYSP_SSN", "LYSP\nSSN")), B, "AVG_SALE_V", "v")
    ly = "\nsource: day-wise sale on each store's own last-year day (LYSP master)"
    sp_td, sp_mtd = s("MSH_SP_TD_V"), s("MSH_SP_MTD_V")
    add("FI", B, "S_LY_TD", "TD-LYSP", "v", sp_td, "Sale V of the same day last year" + ly)
    tot("S", (("FJ", "LYSP_MONTH", "LYSP\nMTH"),), B, "SALE_V", "v")
    std, smtd = s("S_TD__SALE_V"), s("S_MTD__SALE_V")
    add("FK", B, "S_PD_ACH", "PD SALE\nACH%", "p", div(std, f"({b_v} / {dim})", "100 * "), "TD sale V / PD SALE TGT")
    add("FL", B, "S_MTD_ACH", "MTD SALE\nACH%", "p", div(smtd, f"({till})", "100 * "), "MTD sale V / BGT TILL DATE")
    add("FM", B, "S_TD_GR", "TD-LYSP\nGR%", "p", div(f"{std} - {sp_td}", sp_td, "100 * "), "TD sale V / TD-LYSP - 1")
    add("FN", B, "S_LY_GR", "LYSP\nGR%", "p", div(f"{smtd} - {sp_mtd}", sp_mtd, "100 * "), "MTD sale V / sale V of the same days last year - 1 (like for like, not against the full LYSP MTH)")
    B = "BGT-Q"
    add("FP", B, "PD_Q", "PD BGT", "q", f"{b_q} / {dim}", f"{m0} MTH TRG / {dim} days")
    add("FQ", B, "TRG_Q", f"{m0} MTH\nTRG", "q", b_q, f"SUM(sale budget Q of {m0})" + same)
    add("FR", B, "BGT_Q", f"{m0} MTH\nBGT", "q", b_q, f"SUM(sale budget Q of {m0})\nsource: DFS Plan Store Live SALE_BGT_Q")
    add("FS", B, "BGT_Q_NM", f"{m1} MTH\nBGT", "q", s(N("SALE_BGT_Q")), f"SUM(sale budget Q of {m1})\nsource: DFS Plan Store Live SALE_BGT_Q")
    B = "SALE-Q-(REF-DATA)"
    tot("Q", (("FT", "TD", "TD"), ("FU", "MTD", "MTD")), B, "SALE_Q", "q")
    add("FV", B + " / DFS-AUTO-SALE", "DFS_Q", m0, "q", s(D("AUTO_SALE_Q")), f"SUM(DFS auto sale Q of {m0})\nsource: DFS Disp vs Sale AUTO_SALE_Q")
    add("FW", B + " / DFS-AUTO-SALE", "DFS_Q_NM", m1, "q", s(f"D_{nm}__AUTO_SALE_Q"), f"SUM(DFS auto sale Q of {m1})\nsource: DFS Disp vs Sale AUTO_SALE_Q")
    avg("Q", "FX", "FY", B, "SALE_Q", "q")
    tot("Q", (("FZ", "LAST_7DAYS", "L-7D"), ("GA", "LAST_4WEEK", "L-4WK"), ("GB", "QTR", "QTR\nTILL-DT")), B, "SALE_Q", "q")
    tot("QA", (("GC", "LAST_6MONTH", "SSN\nTILL-LM"), ("GD", "LYSP_SSN", "LYSP\nSSN")), B, "AVG_SALE_Q", "q")
    tot("Q", (("GE", "LYSP_MONTH", "LYSP\nMTH"),), B, "SALE_Q", "q")
    add("GF", B, "Q_PD_ACH", "PD SALE\nACH%", "p", div(s("S_TD__SALE_Q"), f"({b_q} / {dim})", "100 * "), "TD sale Q / PD BGT")
    B = "GM-V-(REF-DATA)"
    tot("G", (("GH", "TD", "TD"), ("GI", "MTD", "MTD")), B, "GM_V", "v")
    avg("G", "GJ", "GK", B, "GM_V", "v")
    tot("G", (("GL", "LAST_7DAYS", "L-7D"), ("GM", "LAST_4WEEK", "L-4WK"), ("GN", "QTR", "QTR\nTILL-DT")), B, "GM_V", "v")
    tot("GA", (("GO", "LAST_6MONTH", "SSN\nTILL-LM"), ("GP", "LYSP_SSN", "LYSP\nSSN")), B, "AVG_GM_V", "v")
    add("GQ", B, "G_LY_TD", "TD\nLYSP", "v", s("MSH_SP_TD_GM"), "GM V of the same day last year" + ly)
    add("GR", B, "G_LY_MTD", "MTD\nLYSP", "v", s("MSH_SP_MTD_GM"), "GM V of the same days of the month last year" + ly)
    tot("GA", (("GS", "LYSP_MONTH", "LYSP\nMTH"),), B, "AVG_GM_V", "v")
    B = "GM-%"
    for xl, w, lb in (("GT", "TD", "TD"), ("GU", "LAST_7DAYS", "L-7D"), ("GV", "LAST_4WEEK", "L-4WK")):
        add(xl, B, "GP_" + w, lb, "p", div(s(f"S_{w}__GM_V"), s(f"S_{w}__SALE_V"), "100 * "), f"{lb} GM V / {lb} sale V")
    for xl, k, lb in (("GW", "SM_TD", "TD\nLYSM"), ("GX", "SM_MTD", "MTD\nLYSM")):
        add(xl, B, "GP_" + k, lb, "p", div(s(f"MSH_{k}_GM"), s(f"MSH_{k}_V"), "100 * "), "GM V / sale V on the same dates last year\nsource: day-wise sale on the LYSM day of the LYSP master")

    # GZ - HP: price, area, quantity gap
    add("GZ", "", "ASP_STK", "AVG STK\nPRICE", "x", div(s("K_0001__STOCK_V"), s("K_0001__STOCK_Q")), "0001 stock V / 0001 stock Q")
    B = ""   # no block heading in the Excel
    gw = c(L("GANDOLA"))
    add("HB", B, "DEN", "AVG\nDENCT", "x", wavg(den, gw), "Final density (pieces per gondola); a total is weighted by CURRENT GND\nsource: DFS Disp vs Sale FINAL_DENSITY")
    add("HC", B, "APF", "AVG\nAREA/FIX", "x", wavg(c("MSH_APF"), gw), "Area per gondola of the store (sq ft); a total is weighted by CURRENT GND\nsource: DFS auto gondola table APF")
    add("HD", B, "ACC_DEN", "DISP-FIX-\nACC DENS", "x", wavg(c("Q_ADP__ACC_DENSITY"), c("Q_ADP__FIXTURE")), "ACC density of the allocation; a total is weighted by ALC GND\nsource: DFS Alloc Desp ACC_DENSITY")
    add("HE", B, "PPA", "PER PC\nAREA", "x", wavg(f"({ppa})", c("K_0001__STOCK_Q")), "AVG AREA/FIX / AVG DENCT (sq ft per piece); a total is weighted by 0001 stock")
    add("HF", B, "TTL_PPA", "TTL-PER\nPC-AREA", "q", f"SUM({c('K_0001__STOCK_Q')} * {ppa})", "0001 stock Q x PER PC AREA (sq ft)")
    add("HG", B, "FL_AREA", "TT FLR\nAREA", "q", fl_area, "ST-FLR INST GND x AVG AREA/FIX (sq ft) - one value per store x floor, not added over rows")
    add("HH", B, "BGT_AREA", "BGT STK\nAREA", "q", f"SUM({c(L('DISPLAY'))} * {ppa})", f"DISP MBQ {m0} x PER PC AREA (sq ft)")
    none("HI", B, "RVS_AREA", "TTL-RVS\nAREA", "q", "DFS's floor feed (FINAL_AREA) is empty")
    B = "QTY GAP"
    for x1, x2, k, lb, ref, nmr in (("HK", "HL", "MDL", "BGT VS\nMODEL\nQTY GAP", mmbq, f"{m0} MDL MBQ"), ("HM", "HN", "AUTO", "BGT VS\nAUTO\nQTY GAP", aq["L7D"], "AUTO DISP-Q L7D"),
                                    ("HO", "HP", "LYSP", "BGT VS\nLYSP\nQTY GAP", s("MSH_LY_DISP"), "LYSP display qty (Disp vs Sale LYSP_DISP_Q)")):
        add(x1, B, "QG_" + k, lb, "p", gap(disp, ref), f"DISP MBQ {m0} / {nmr} - 1 (0 when it is 0)")
        add(x2, B, "QG_" + k + "_F", "GAP", "f", flag(gap(disp, ref)), f"GAP when the % before it is above +{GAP_LIM}% or below -{GAP_LIM}%")
    return out


def attach(engine):
    """Add the columns to one explorer: its page's catalogue (meta_fn) and, only when one of them is shown, its FROM."""
    inner_meta, inner_src = engine.meta_fn, engine.source
    memo = {"cat": None, "as_of": None, "val": None}
    need = {}

    def with_cols(m):
        cat, ready = (m or {}).get("cat"), (m or {}).get("ready")
        if not cat or not ready:
            return m
        as_of = str(ready.get("as_of"))
        if memo["cat"] is not cat or memo["as_of"] != as_of:
            groups, by_id = {}, dict(cat["byId"])
            for _xl, block, cid, label, fmt, sql, tip in columns(set(cat["cols"]), ready):
                if cid.startswith("_d_"):
                    continue
                col = {"id": cid, "label": label, "fmt": fmt, "sql": sql, "tip": tip}
                by_id[cid] = col
                need[cid] = helpers(sql)
                groups.setdefault("MRST-SCM " + (block.split(" / ")[0] or "STORE / STATUS"), []).append(col)
            val = dict(cat, groups=list(cat["groups"]) + [{"group": g, "cols": cs} for g, cs in groups.items()], byId=by_id)
            memo.update(cat=cat, as_of=as_of, val=val)
        return dict(m, cat=memo["val"])

    last = {"m": None, "val": None}

    def meta(refresh=False):
        m = inner_meta(refresh)
        if last["m"] is not m or last["val"] is None:
            try:
                last.update(m=m, val=with_cols(m))
            except Exception as e:   # noqa: BLE001 - these columns never take the page down
                print(f"{engine.name}: MRST-SCM columns left out ({str(e)[:200]})", flush=True)
                return m
        return last["val"]

    def src(ready, keys=None):
        shown = [k for k in (keys or []) if k in need]
        if not shown:
            return inner_src(ready)
        return source(ready, set().union(*(need[k] for k in shown)), engine.read, engine.connect)

    engine.meta_fn, engine.source, engine._src_keys = meta, src, True
