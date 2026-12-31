"""ALC-CO-ART-REPORT (30-Dec-2026, Nikhil: "add new presets using this source as well ARS_ST_VAR_ART & CO-ART TEMPLATE.xlsx"): the Excel's sheet
04-CO-ART, one row per ARS session x maj-cat x generic article x colour of the company.

/mis/sf-explorer?t=pulse.alc_co_art_report - no such table exists, the report is made of:
    v    BRONZE.ARS_ST_VAR_ART            ALC-Q (summed over the stores and sizes), I-ROD, and the description / season of an article the sheet lacks
    m    BRONZE.ARS_MSA_OP_CL_GEN_CLR     V02, opening, hold and remaining MSA by DC. ALC-Q of a DC = opening - remaining MSA: the table's own ALC_Q
                                          leaves a part of the allocation out, and only opening - remaining adds up to ARS_ST_VAR_ART
    z    BRONZE.ARS_MSA_OP_CL_VAR_ART     sizes, pack size, assorted MSA, fabric
    b    PULSE.ALC_MRST_CO_ART_LATEST     vendor, MRP, ageing, sale, store and DC stock (the nightly sheet, its latest 8 sessions). Its own MSA / ALC-Q /
                                          size columns are NOT used: they are 0 in some sessions, the one of 29-Dec-2026 among them
    s    PULSE.ALC_ST_MJ_LATEST           short of the maj-cat, one figure for all its articles: a total counts it once (r = remaining MSA of the maj-cat)
Rows: every article of the sheet and those only the run has (no sale / stock is known for them, so their stock checks are blank).
CHECKED for session 20261229_193139_474 with the data saved in the Excel: ALC-Q of 91,133 articles, V02 / opening / remaining MSA of 1,19,330 DC x
article rows, I-ROD of 1,606, pack size and assorted MSA of 91,133 articles: all the same.
To undo: remove the coart lines of mis_sf_table and mis_fast_copy, and this file.
"""
import collections
import re
import threading
import time

from . import mis_explorer_engine as eng
from . import mis_fast_copy as fast

NAME = "V2RETAIL.PULSE.ALC_CO_ART_REPORT"   # the page's key, not a table
VAR = "V2RETAIL.BRONZE.ARS_ST_VAR_ART"
MSA = "V2RETAIL.BRONZE.ARS_MSA_OP_CL_GEN_CLR"
MSV = "V2RETAIL.BRONZE.ARS_MSA_OP_CL_VAR_ART"
SHEET = "V2RETAIL.PULSE.ALC_MRST_CO_ART_LATEST"
STMJ = "V2RETAIL.PULSE.ALC_ST_MJ_LATEST"
MST = "V2RETAIL.BRONZE.ALC_GAP_MST_"
GRAIN = ["ARS_SESSION", "MAJ_CAT", "GEN_ART", "CLR"]
KEYS = {NAME: GRAIN}
LEVELS = collections.OrderedDict((k, (lb, k, None)) for k, lb in (
    ("ARS_SESSION", "ARS SESSION"), ("REPORT_DATE", "REPORT DATE"), ("MERG_V_CD", "MERG V-CD"), ("MERG_V_NM", "MERG V-NM"), ("SEG", "SEG"), ("DIV", "DIV"),
    ("SUB_DIV", "SUB DIV"), ("MAJ_CAT", "MAJ CAT"), ("GEN_ART", "GEN-ART"), ("ART_DESC", "ART DESC"), ("CLR", "CLR"), ("SZ_APP", "SZ APP"),
    ("RNG_SEG", "RNG SEG"), ("FAB_MVGR_1", "FAB-MAIN-MVGR-1"), ("PIC_URL", "PIC"), ("FAB_MVGR_2", "FAB-MAIN-MVGR-2"), ("M_FIT", "M_FIT"),
    ("MAJ_STAT", "MAJ STAT"), ("SSN", "SSN")))
_HELP = re.compile(r"\bCAH_\w+")
_SESS = re.compile(r"^\d{8}_\d{6}_\d+$")
ALL_SESSIONS = f"SELECT DISTINCT ARS_SESSION FROM {SHEET}"   # lean() puts the session picked here
_N = "TRY_TO_DOUBLE"

# the figures of the nightly sheet, by its column (C_<letters>); text columns there are numbers all the same
SHEET_N = {"MRP": "P", "AG1": "AA", "AG2": "AB", "DOA": "AD", "TD": "AF", "MTD": "AG", "L7": "AH", "L30": "AI", "T30": "AJ",
           "S1": "AL", "S2": "AM", "S4": "AN", "S6": "AO", "S9": "AP", "S17": "AQ", "STK": "AS", "INTRA": "AT", "HINT": "AU", "PRD": "AV", "PRH": "AW", "STO": "AX",
           "TST": "AY", "F_V01": "BC", "F_GRT": "BD", "F_UNP": "BE", "K_V01": "BH", "K_GRT": "BI", "K_UNP": "BJ"}


def exprs():
    """{helper: its SQL on one row}."""
    e = {h: f"{_N}(b.C_{c}::VARCHAR)" for h, c in SHEET_N.items()}
    e.update({h: f"m.{h}" for h in ("F_V02", "K_V02", "B_V02", "F_OP", "K_OP", "F_REM", "K_REM", "H_OP", "H_A", "H_H", "H_R")})
    e.update({h: f"z.{h}" for h in ("PAK", "F_AST", "K_AST", "F_SZ", "F_SZS", "K_SZ", "K_SZS")})
    z = lambda h: f"NVL({e[h]}, 0)"   # noqa: E731
    e.update(ALC="v.ALC", IROD="v.IROD", ACC="s.ACC", SCH="s.SCH", SHORT="s.SHORT", CNT="s.CNT", K="s.K", DODT="TO_CHAR(b.C_AC, 'DD-MM-YYYY')",
             KEY="b.MAJ_CAT || b.GEN_ART || b.CLR")
    e["REM"] = f"({z('F_REM')} + {z('K_REM')})"
    e["F_ALC"], e["K_ALC"] = f"({z('F_OP')} - {z('F_REM')})", f"({z('K_OP')} - {z('K_REM')})"
    e["AFT"] = f"({z('TST')} + {z('ALC')})"
    e["AFTP"] = f"IFF(b.IN_SHEET = 1, GREATEST({z('TST')} + {z('ALC')}, 0), NULL)"   # CONT%: only articles whose store stock is known
    e["REMK"] = f"IFF(b.IN_SHEET = 1, {e['REM']}, NULL)"
    e["SZM"] = f"GREATEST({z('F_SZS')}, {z('K_SZS')})"
    known = "b.IN_SHEET = 1"
    e["G_DO"] = (f"IFF({known}, IFF(({e['DOA']} > 0 AND {e['DOA']} < 15) OR {z('ALC')} > 0 OR {z('AG2')} <= 5 OR {e['REM']} < 50 OR {z('SHORT')} < 1,"
                 " 'OK', 'GAP'), NULL)")
    e["G_AGE"] = (f"IFF({known} AND {z('SHORT')} > 1000 AND {z('AG2')} > 15 AND {z('ALC')} = 0 AND {e['REM']} > 50 AND {e['AFT']} = 0, 'NEED ALC IN ART', NULL)")
    e["G_MAN"] = f"IFF({e['REM']} > 0 AND (({e['REM']} < 5 AND {z('ALC')} = 0) OR NVL(r.R, 0) < 50), 'MANUAL ALC', NULL)"
    e["G_ROD"] = f"IFF(b.SEG = 'GM' OR b.CLR IN ('A_MIX', 'A') OR {z('IROD')} <= 2, 'OK', 'GAP')"
    old = "'MSA AGING STOCK NOT DISPATCHED', 'OKAY'"
    e["G_HI"] = f"IFF({known}, IFF({e['REM']} > 0 AND {z('TST')} = 0 AND {z('AG2')} > 20, {old}), NULL)"
    e["G_LO"] = f"IFF({known}, IFF({e['REM']} > 0 AND {z('TST')} = 0 AND {z('AG2')} < 20 AND {z('ALC')} = 0, {old}), NULL)"
    text = {"DODT", "KEY", "K"}
    return {"CAH_" + h: f"({x})" + ("" if h in text or h.startswith("G_") else "::FLOAT") for h, x in e.items()}


def helpers(sql):
    return set(_HELP.findall(sql))


def short_join(sessions):
    """LEFT JOIN of the maj-cat's short after the allocation as s, to the rows b."""
    of, day = f"IN ({sessions})", "TRY_TO_DATE(LEFT({0}, 8), 'YYYYMMDD')"
    sh = "GREATEST(NVL(t.ALC_MBQ, 0) - NVL(t.ST_STK_AFT_ALC, 0), 0)"
    return (f" LEFT JOIN (SELECT t.ARS_SESSION AS J_S, t.MJ AS J_M, SUM({sh}) AS SHORT, MAX(t.ACC_DENSITY) AS ACC, COUNT_IF({sh} > 1000) AS CNT, SUM(IFF(CASE DAYNAME({day.format('t.ARS_SESSION')})"
            + "".join(f" WHEN '{d}' THEN d.{d.upper()}" for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat"))
            + f" END = 1, {sh}, 0)) AS SCH, ROW_NUMBER() OVER (ORDER BY t.ARS_SESSION, t.MJ) AS K FROM {STMJ} t LEFT JOIN (SELECT ST_CD, MAX(MON) AS MON, MAX(TUE) AS TUE,"
            f" MAX(WED) AS WED, MAX(THU) AS THU, MAX(FRI) AS FRI, MAX(SAT) AS SAT FROM {MST}SCHEDULE GROUP BY 1) d ON d.ST_CD = t.ST_CD WHERE t.ARS_SESSION {of}"
            " GROUP BY 1, 2) s ON s.J_S = b.ARS_SESSION AND s.J_M = b.MAJ_CAT")


def from_sql(need, ex=None, sessions=ALL_SESSIONS):
    """The report's FROM with the helper columns `need`. Every join has one row per key."""
    ex = ex or exprs()
    sel = [f"{ex[h]} AS {h}" for h in sorted(need)]
    uses = " ".join(sel)
    on = lambda a: re.search(rf"\b{a}\.", uses)   # noqa: E731
    of = f"IN ({sessions})"
    day = "TRY_TO_DATE(LEFT({0}, 8), 'YYYYMMDD')"
    c_cols = sorted(set(re.findall(r"\bb\.(C_[A-Z]+)", uses)))
    dc = lambda col, d: f"SUM(IFF(RDC = '{d}', {_N}({col}), 0))"   # noqa: E731
    msa = (f"(SELECT SESSION_ID AS J_S, MAJ_CAT AS J_M, GEN_ART_NUMBER AS J_G, CLR AS J_C, MAX(SEG) AS SEG, MAX(DIV) AS DIV, MAX(SUB_DIV) AS SUB_DIV,"
           f" {dc('V02_BEFORE_ALC', 'DH24')} AS F_V02, {dc('V02_BEFORE_ALC', 'DW01')} AS K_V02, {dc('V02_BEFORE_ALC', 'DK04')} AS B_V02,"
           f" {dc('OP_MSA_Q_USE_IN_ALC', 'DH24')} AS F_OP, {dc('OP_MSA_Q_USE_IN_ALC', 'DW01')} AS K_OP, {dc('REM_MSA_Q', 'DH24')} AS F_REM, {dc('REM_MSA_Q', 'DW01')} AS K_REM,"
           f" SUM({_N}(HOLD_INT)) AS H_OP, SUM({_N}(TD_ALC_FROM_HOLD_Q)) AS H_A, SUM({_N}(TD_HOLD_ALC_Q)) AS H_H, SUM({_N}(HOLD_AFT_ALC)) AS H_R"
           f" FROM {MSA} WHERE SESSION_ID {of} GROUP BY 1, 2, 3, 4)")
    ast = lambda d: f"SUM(IFF(RDC = '{d}' AND SZ IN ('A', 'NA'), {_N}(REM_MSA_Q), 0))"   # noqa: E731
    msv = (f"(SELECT SESSION_ID AS J_S, MAJ_CAT AS J_M, GEN_ART_NUMBER AS J_G, CLR AS J_C, MAX(FAB_MVGR_1) AS M1, MAX(FAB_MVGR_2) AS M2, MAX(RNG_SEG) AS RNG,"
           f" MAX({_N}(PAK_SZ)) AS PAK, {ast('DH24')} AS F_AST, {ast('DW01')} AS K_AST, COUNT_IF(RDC = 'DH24') AS F_SZ, COUNT_IF(RDC = 'DW01') AS K_SZ,"
           f" COUNT_IF(RDC = 'DH24' AND {_N}(REM_MSA_Q) > 0) AS F_SZS, COUNT_IF(RDC = 'DW01' AND {_N}(REM_MSA_Q) > 0) AS K_SZS"
           f" FROM {MSV} WHERE SESSION_ID {of} GROUP BY 1, 2, 3, 4)")
    var = (f"(SELECT SESSION_ID AS J_S, MAJ_CAT AS J_M, GEN_ART AS J_G, CLR AS J_C, MAX(NULLIF(GEN_DESC, '')) AS GEN_DESC, MAX(NULLIF(SSN, '')) AS SSN,"
           f" SUM({_N}(ALC_Q)) AS ALC, MAX({_N}(MAX_I_ROD)) AS IROD FROM {VAR} WHERE SESSION_ID {of} GROUP BY 1, 2, 3, 4)")
    key = lambda a, b="b": " AND ".join(f"{a}.{j} = {b}.{k}" for j, k in zip(("J_S", "J_M", "J_G", "J_C"), GRAIN))   # noqa: E731
    own = [("MERG_V_CD", "TO_VARCHAR(C_A)"), ("MERG_V_NM", "C_B"), ("SEG", "C_E"), ("DIV", "C_F"), ("SUB_DIV", "C_G"), ("MAJ_CAT", "C_H"), ("GEN_ART", "C_I::VARCHAR"),
           ("ART_DESC", "C_J"), ("CLR", "C_L"), ("RNG_SEG", "C_T"), ("M_FIT", "C_W"), ("MAJ_STAT", "C_X"), ("SSN", "C_Z")]
    run = {"SEG": "x.SEG", "DIV": "x.DIV", "SUB_DIV": "x.SUB_DIV", "MAJ_CAT": "x.J_M", "GEN_ART": "x.J_G", "CLR": "x.J_C"}
    base = (f"(SELECT ARS_SESSION, REPORT_DATE, {', '.join(f'{x} AS {n}' for n, x in own)}, 1 AS IN_SHEET{''.join(', ' + c for c in c_cols)}"
            f" FROM {SHEET} WHERE ARS_SESSION {of}"
            f" UNION ALL SELECT x.J_S, {day.format('x.J_S')} - 1, {', '.join(run.get(n, 'NULL') for n, _x in own)}, 0{', NULL' * len(c_cols)} FROM {msa} x"
            f" LEFT JOIN (SELECT ARS_SESSION, C_H AS MAJ_CAT, C_I::VARCHAR AS GEN_ART, C_L AS CLR FROM {SHEET} WHERE ARS_SESSION {of}) h ON {key('x', 'h')}"
            " WHERE h.ARS_SESSION IS NULL)")
    dims = ["b.ARS_SESSION", "b.REPORT_DATE", *(f"b.{c}" for c in ("MERG_V_CD", "MERG_V_NM", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART", "CLR", "M_FIT", "MAJ_STAT")),
            "NVL(b.ART_DESC, v.GEN_DESC) AS ART_DESC", "NVL(b.SSN, v.SSN) AS SSN", "NVL(b.RNG_SEG, z.RNG) AS RNG_SEG", "z.M1 AS FAB_MVGR_1", "z.M2 AS FAB_MVGR_2",
            "p.SZ_APP", "'https://articlemaster.v2retail.net/' || b.GEN_ART || '.jpg' AS PIC_URL"]
    sql = (f"SELECT {', '.join(dims + sel)} FROM {base} b LEFT JOIN {var} v ON {key('v')} LEFT JOIN {msv} z ON {key('z')}"
           f" LEFT JOIN (SELECT MAJ_CAT, MAX(SZ_APP) AS SZ_APP FROM {MST}SZ_APP GROUP BY 1) p ON p.MAJ_CAT = b.MAJ_CAT")
    if on("m"):
        sql += f" LEFT JOIN {msa} m ON {key('m')}"
    if on("r"):
        sql += (f" LEFT JOIN (SELECT SESSION_ID AS J_S, MAJ_CAT AS J_M, SUM(IFF(RDC IN ('DH24', 'DW01'), {_N}(REM_MSA_Q), 0)) AS R FROM {MSA} WHERE SESSION_ID {of}"
                " GROUP BY 1, 2) r ON r.J_S = b.ARS_SESSION AND r.J_M = b.MAJ_CAT")
    if on("s"):
        sql += short_join(sessions)
    return f"({sql})"


def columns(_name=NAME):
    """[(Excel column, heading block, id, label, format, SQL, tip)] in the Excel's order; an id _d_<COL> is a level. Its empty / separator columns
    (O, Z, AF, AV, BA, BF, BK, CK, CQ, CT) are left out."""
    out = []

    def add(xl, block, cid, label, fmt, sql, tip):
        out.append((xl, block, cid if cid.startswith("_d_") else "CA_" + cid, label, fmt, sql, tip))

    def dim(xl, col, label, tip=""):
        add(xl, "", "_d_" + col, label, "", "", tip)

    def s(h):
        return f"SUM(CAH_{h})"

    def q(xl, block, cid, label, h, tip, fmt="q"):
        add(xl, block, cid, label, fmt, s(h), tip)

    def one(h):
        return f"IFF(COUNT(DISTINCT CAH_{h}) = 1, MAX(CAH_{h}), NULL)"

    def once(h):
        v, k = f"CAST(ROUND(CAH_{h}) AS BIGINT)", "CAST(CAH_K AS BIGINT) * 1000000000"
        return f"SUM(DISTINCT {k} + {v}) - SUM(DISTINCT IFF({v} IS NULL, NULL, {k}))"

    def none(xl, block, cid, label, why=""):
        add(xl, block, cid, label, "f", "CAST(NULL AS VARCHAR)", f"{label.replace(chr(10), ' ')} - no source yet (blank)" + (f": {why}" if why else ""))

    def flag(xl, cid, label, tip):
        add(xl, "GAPS", cid, label, "f", f"IFF(COUNT(*) = 1, MAX(CAH_{cid}), NULL)", tip + "\nblank on a total")

    dim("A", "MERG_V_CD", "MERG\nV-CD"); dim("B", "MERG_V_NM", "MERG\nV-NM"); dim("C", "SEG", "SEG"); dim("D", "DIV", "DIV"); dim("E", "SUB_DIV", "SUB\nDIV")
    dim("F", "MAJ_CAT", "MAJ\nCAT"); dim("G", "GEN_ART", "GEN-ART"); dim("H", "ART_DESC", "ART\nDESC"); dim("I", "CLR", "CLR")
    add("J", "", "KEY", "MJ-ART-CLR", "f", one("KEY"), "MAJ CAT & GEN-ART & CLR")
    add("K", "", "MRP", "MRP", "q", one("MRP"), "MRP; blank on a total of several MRPs")
    dim("L", "SZ_APP", "SZ\nAPP"); dim("M", "RNG_SEG", "RNG\nSEG"); dim("N", "FAB_MVGR_1", "FAB-MAIN-MVGR-1"); dim("P", "PIC_URL", "PIC\nCLR")
    dim("Q", "FAB_MVGR_2", "FAB-MAIN-MVGR-2"); dim("R", "M_FIT", "M_FIT"); dim("S", "MAJ_STAT", "MAJ\nSTAT"); dim("T", "SSN", "SSN")
    add("U", "", "ACC", "ACC\nDEN", "q", "MAX(CAH_ACC)", "Accessory density of the maj-cat, the highest of its stores")
    avg = lambda h: f"SUM(CAH_{h}) / NULLIF(COUNT(CAH_{h}), 0)"   # noqa: E731
    add("V", "", "AG1", "FIRST\nAGING\nDAYS", "q", avg("AG1"), "Days since the first DC receipt; total = average of the articles")
    add("W", "", "AG2", "F-LAST\nAGING\nDAYS", "q", avg("AG2"), "Days since the last DC receipt; total = average of the articles")
    add("X", "", "DODT", "LAST DO\nCREATE\nDT", "f", one("DODT"), "Date of the last delivery order")
    add("Y", "", "DOA", "DO\nCREATION\nAGING", "q", avg("DOA"), "Days since the last delivery order; total = average of the articles (the Excel's formula has a broken #REF! date)")

    b = "SALE-Q"
    q("AA", b, "TD", "TD", "TD", "SUM(sale qty of the day)"); q("AB", b, "MTD", "MTD", "MTD", "SUM(sale qty of the month to date)")
    q("AC", b, "L7", "L_7D\nAVG", "L7", "SUM(sale qty a day, last 7 days)", "x")
    q("AD", b, "L30", "L_30D\nAVG", "L30", "SUM(sale qty a day, last 30 days = TTL L-30D / 30)", "x")
    q("AE", b, "T30", "TTL\nL-30D", "T30", "SUM(sale qty of the last 30 days)\nthe Excel's sample rows repeat the MTD here")
    b = "ST-STK-Q"
    for xl, h, lb in (("AG", "S1", "0001"), ("AH", "S2", "0002"), ("AI", "S4", "0004"), ("AJ", "S6", "0006"), ("AK", "S9", "0009"), ("AL", "S17", "0017")):
        q(xl, b, h, lb + "\nACT-Q", h, f"SUM(store stock in {lb})")
    none("AM", b, "BLK", "BLANK"); q("AN", b, "STK", "ST-STK-Q", "STK", "0001 + 0002 + 0004 + 0006 + 0009 + 0017")
    now = "\nkept by the nightly sheet for its newest session only"
    q("AO", b, "INTRA", "INTRA", "INTRA", "SUM(stock in transit to the stores)" + now); q("AP", b, "HINT", "INTRA\nHUB", "HINT", "SUM(stock in transit through a hub)" + now)
    q("AQ", b, "PRD", "PRD", "PRD", "SUM(PRD qty); empty in the nightly sheet"); q("AR", b, "PRH", "PRD\nHUB", "PRH", "SUM(PRD qty of the hubs)" + now)
    q("AS", b, "STO", "TTL\nSTO", "STO", "SUM(STO qty); empty in the nightly sheet")
    q("AT", b, "TST", "TTL\nST-STK", "TST", "ST-STK-Q + INTRA + INTRA HUB + PRD + PRD HUB + TTL STO")
    q("AU", b, "AFT", "TTL\nST-STK AFTER ALC", "AFT", "TTL ST-STK + TTL ALC-Q")
    run = "\nsource: ARS_MSA_OP_CL_GEN_CLR"
    for xs, dc, h in ((("AW", "AX", "AY", "AZ"), "DH24", "F"), (("BB", "BC", "BD", "BE"), "DW01", "K"), (("BG", "BH", "BI", "BJ"), "DK04", "B")):
        b = dc + " MSA-Q"
        q(xs[0], b, h + "_V02A", "V02\nQ", h + "_V02", f"SUM(V02 stock of {dc} before the allocation)" + run)
        for xl, c, lb, what in ((xs[1], "V01", "V01\nQ", "V01 stock"), (xs[2], "GRT", "GRT-PRO\nMSA_Q", "processed GRT stock"), (xs[3], "UNP", "UN-PROC\nGRT\n(0032)", "stock in 0032")):
            if h == "B":
                none(xl, b, f"B_{c}", lb, "the run's tables and the nightly sheet have no DK04 stock of it")
            else:
                q(xl, b, f"{h}_{c}", lb, f"{h}_{c}", f"SUM({what} of {dc})")
    q("BL", "", "F_V02", "DH24\nARS\nMSA\nV02-Q", "F_V02", "SUM(V02 stock of DH24 before the allocation)" + run)
    q("BM", "", "K_V02", "DW01\nARS\nMSA\nV02-Q", "K_V02", "SUM(V02 stock of DW01 before the allocation)" + run)
    add("BN", "", "V02", "TTL\nARS\nMSA\nV02-Q", "q", f"NVL({s('F_V02')}, 0) + NVL({s('K_V02')}, 0)", "DH24 + DW01")
    b = "HOLD-DETAILS"
    for xl, h, lb, tip in (("BO", "H_OP", "OP\nHOLD-Q", "hold qty at the opening"), ("BP", "H_A", "TD-ALC\nFROM\nHOLD_Q", "allocated from hold"),
                           ("BQ", "H_H", "TD-HOLD\nALC-Q", "put on hold by the run"), ("BR", "H_R", "REM\nHOLD\nMSA-Q", "hold qty left after the allocation")):
        q(xl, b, h, lb, h, f"SUM({tip})" + run)
    for (x1, x2, x3), h, lb, tip in ((("BS", "BT", "BU"), "OP", "OP-MSA\nBEFORE\nALC", "MSA stock the allocation could use"),
                                     (("BZ", "CA", "CB"), "REM", "REM MSA-Q\nAFT\nALLOC", "MSA stock left after the allocation")):
        q(x1, "", "F_" + h, "DH24\n" + lb, "F_" + h, f"SUM({tip}, DH24)" + run); q(x2, "", "K_" + h, "DW01\n" + lb, "K_" + h, f"SUM({tip}, DW01)" + run)
        add(x3, "", h, "TTL\n" + lb, "q", f"NVL({s('F_' + h)}, 0) + NVL({s('K_' + h)}, 0)", "DH24 + DW01")
    none("BV", "", "NA", "NA")
    for xl, h, dc in (("BW", "F_ALC", "DH24"), ("BX", "K_ALC", "DW01")):
        q(xl, "", h, dc + "\nALC-Q", h, f"SUM(allocated from {dc}) = its opening MSA - its remaining MSA")
    q("BY", "", "ALC", "TTL\nALC-Q", "ALC", "SUM(allocated qty of all stores and sizes)\nsource: ARS_ST_VAR_ART")
    add("CC", "", "REMH", "TTL\nMSA\nREM AFT\n(HOLD+ALC)", "q", f"NVL({s('F_REM')}, 0) + NVL({s('K_REM')}, 0) + NVL({s('H_R')}, 0)", "TTL REM MSA-Q + REM HOLD MSA-Q")
    mj = "\none figure for the maj-cat, the same on all its articles: a total counts it once"
    add("CD", "", "SCH", "SCHLD\nST\nSHORT", "q", once("SCH"), "Short after the allocation (ALC MBQ - stock) of the stores scheduled on the weekday of the session\n"
        "the Excel's formula adds up all stores: its test <>0 is also true for an empty cell" + mj)
    add("CE", "", "SHORT", "CO.MJ-SH", "q", once("SHORT"), "Short after the allocation (ALC MBQ - stock) of all stores" + mj)
    add("CF", "", "CNT", "ST-SH-\nCNT >=1000 PC", "q", once("CNT"), "Stores that are short by more than 1000 pieces" + mj)
    add("CG", "", "PAK", "PK\nSZ", "q", "MAX(CAH_PAK)", "Pack size, the highest of the sizes\nsource: ARS_MSA_OP_CL_VAR_ART")
    add("CH", "", "IROD", "I-ROD\nCOUNT", "q", "MAX(CAH_IROD)", "MAX_I_ROD of the run; blank when the article was not looked at for any store\nsource: ARS_ST_VAR_ART")
    for xl, h, dc in (("CI", "F_AST", "DH24"), ("CJ", "K_AST", "DW01")):
        q(xl, "", h, dc + "\nASSORTED\nSZ\nMSA-Q", h, f"SUM(MSA stock of {dc} left in the sizes A and NA)\nsource: ARS_MSA_OP_CL_VAR_ART")
    for (x1, x2), h, dc in ((("CL", "CM"), "F", "DH24"), (("CN", "CO"), "K", "DW01")):
        q(x1, dc, h + "_SZ", "NO OF SZ\n(COL-GEN)", h + "_SZ", f"Sizes of the article in {dc}"); q(x2, dc, h + "_SZS", "NO OF SZ\nWITH STK\n(COL-GEN)", h + "_SZS", f"Sizes with MSA stock left in {dc}")
    q("CP", "", "SZM", "TTL", "SZM", "The higher of the two NO OF SZ WITH STK")
    add("CR", "", "CT_S", "ST\nCONT%", "p", "100 * SUM(CAH_AFTP) / NULLIF(SUM(CAH_AFTP) + SUM(CAH_REMK), 0)", "TTL ST-STK AFTER ALC / (it + TTL REM MSA-Q), of the articles whose store stock is known")
    add("CS", "", "CT_M", "MSA-CONT%", "p", "100 * SUM(CAH_REMK) / NULLIF(SUM(CAH_AFTP) + SUM(CAH_REMK), 0)", "TTL REM MSA-Q / (TTL ST-STK AFTER ALC + it), of the articles whose store stock is known")
    flag("CU", "G_DO", "DO\nGAPS", "OK when DO CREATION AGING is 1 - 14, or something was allocated, or F-LAST AGING <= 5, or TTL REM MSA-Q < 50, or CO.MJ-SH < 1; else GAP")
    flag("CV", "G_AGE", "AGING GAP", "NEED ALC IN ART: CO.MJ-SH > 1000, F-LAST AGING > 15, nothing allocated, TTL REM MSA-Q > 50 and no store stock")
    flag("CW", "G_MAN", "MANUAL\nALC", "MANUAL ALC: MSA is left, and it is < 5 with nothing allocated, or the whole maj-cat has < 50 left\n"
         "only articles with MSA left (allocation team, 22-Oct-2026); the Excel's formula also marks those with none")
    flag("CX", "G_ROD", "1-ART\nMULTIPLE\nI-ROD", "GAP when I-ROD COUNT > 2, except GM and the colours A / A_MIX")
    flag("CY", "G_HI", "MSA HIGH\nAGING STK\nNOT\nDISPATCHED", "MSA is left, no store has stock, F-LAST AGING > 20")
    flag("CZ", "G_LO", "MSA LOW\nAGING STK\nNOT\nDISPATCHED", "MSA is left, no store has stock, nothing allocated, F-LAST AGING < 20")
    at = lambda c: (len(c[0]), c[0])   # noqa: E731
    return sorted(out, key=at)


def picked(sql, params):
    """The sessions a query is filtered to, or None. The engine writes a filter as one AND term: TO_VARCHAR(ARS_SESSION) IN (%s, ...),
    or ARS_SESSION = %s for one session."""
    hits = list(re.finditer(r"(?:TO_VARCHAR\()?\bARS_SESSION\b\)? (?:IN \((%s(?:, ?%s)*)\)|= (%s))", sql))
    if len(hits) != 1 or re.search(r"\bOR\b|\bNOT\b", sql[max(0, hits[0].start() - 40):hits[0].start()]) or re.match(r"[\s)]*OR\b", sql[hits[0].end():]):
        return None
    at = sql[:hits[0].start()].count("%s")
    got = [str(x) for x in (params or [])[at:at + (hits[0][1] or hits[0][2]).count("%s")]]
    return got if got and all(_SESS.match(x) for x in got) else None


NOTES = ["One row per article colour of the company. ALC-Q and I-ROD come from ARS_ST_VAR_ART, MSA and sizes from the run's MSA tables;"
         " vendor, ageing, sale and stock from the nightly 04-CO-ART sheet.",
         "Articles the run has but the nightly sheet does not are included: their sale, stock and ageing are not known (shown as 0) and"
         " their stock checks are blank."]


def build(read, connect, _safe, prefix, cfg_table):
    """The report's explorer; read / connect are mis_sf_table's."""
    return make(read, connect, prefix, cfg_table, NAME, columns(), exprs(), from_sql, LEVELS, GRAIN, [SHEET, STMJ, VAR, MSA, MSV], NOTES,
                "BRONZE.ARS_ST_VAR_ART, the ARS MSA tables and PULSE.ALC_MRST_CO_ART_LATEST")


def make(read, connect, prefix, cfg_table, name, cols, hx, from_sql, levels, grain, more, notes, label, block="CO-ART",
         drill=("SEG", "DIV", "SUB_DIV", "MAJ_CAT"), search=None, wait=8,
         runs=None, unpicked=None):
    """The explorer of this report, of its twin by variant article (mis_alc_co_var_art) or of a roll-up (mis_alc_rollup).
    runs = the query of its sessions; unpicked = the sessions read when none is picked. A report with `unpicked` is copied for its newest session only (mis_alc_st_art)."""
    lock, cache = threading.Lock(), {"at": 0.0, "val": None}
    title = name.split(".")[-1]
    groups, need = collections.OrderedDict(), {}
    for _xl, head, cid, text, fmt, sql, tip in cols:
        if not cid.startswith("_d_"):
            need[cid] = helpers(sql)
            groups.setdefault(f"{block} " + (head or "ARTICLE / MSA / ALC"), []).append({"id": cid, "label": text, "fmt": fmt, "sql": sql, "tip": tip})
    groups = [{"group": g, "cols": cs} for g, cs in groups.items()]

    def meta(refresh=False):
        with lock:
            if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
                return cache["val"]
            from .mis_sf_table import SESS_KEY, _sess_options
            got = read(runs or f"SELECT ARS_SESSION, MAX(REPORT_DATE), COUNT(*) FROM {SHEET} GROUP BY 1 ORDER BY 1 DESC")[1]
            t = read("SELECT TO_VARCHAR(LAST_ALTERED) FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA || '.' || TABLE_NAME IN (" + ", ".join(["%s"] * len(more)) + ")"
                     " ORDER BY LAST_ALTERED DESC", [".".join(x.split(".")[1:]) for x in more])[1]
            opts = _sess_options(got)
            ex.pick = {"key": SESS_KEY, "col": "ARS_SESSION", "label": "ARS session", "default": opts[0]["value"], "options": opts, "multi": True,
                       "follow": True, "level": "ARS_SESSION", "date": "REPORT_DATE"} if opts else None
            last = str(t[0][0]) if t else time.strftime("%Y-%m-%d")
            ready = {"run_id": None, "as_of": max((str(r[1]) for r in got if r[1]), default=last[:10]), "status": "OK", "started_at": None, "finished_at": last,
                     "rows": sum(int(r[2]) for r in got), "error": None, "build_id": "|".join(str(x[0]) for x in t)}
            val = {"ready": ready, "latest": ready, "history": [ready],
                   "cat": {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": list(levels)},
                   "notices": list(notes)}
            cache.update(at=time.time(), val=val)
            return val

    def source(_ready, keys=None):
        return from_sql(set().union(*(need.get(k, set()) for k in keys or [])), hx)

    def lean(sql, params=None):
        """The session(s) picked go into every part of the FROM: the run tables hold months of sessions."""
        got = picked(sql, params)
        return read(sql.replace(unpicked or ALL_SESSIONS, ", ".join(f"'{x}'" for x in got)) if got else sql, params)

    def wide(_src):
        """For the fast copy: every helper column worked out."""
        meta(True)
        hs = set().union(*need.values())
        return from_sql(hs, hx, f"'{ex.pick['default']}'") if unpicked and ex.pick else from_sql(hs, hx), hs, set()

    ids = [c["id"] for g in groups for c in g["cols"]]
    ex = eng.Explorer(
        key=title.lower().replace("_", "-").replace("-report", ""), prefix=prefix, name=title.replace("_", "-"), read=read, connect=connect, meta=meta, source=source,
        source_label=label, levels=levels,
        presets={"store": list(drill), "product": list(drill)}, cfg_table=cfg_table,
        default_cols=ids, tile_sql={}, grain=grain, first_dims=[], search=search or [*[x for x in ("VAR_ART",) if x in levels], "GEN_ART", "MAJ_CAT", "ART_DESC", "CLR", "MERG_V_NM", "SEG", "DIV", "SUB_DIV"][:8],
        rank_sql="COUNT(*)", sort_re=r"^CA_ALC$", file_stem=title, rebuild=None, pick=None, unique_grain=True)
    ex.par_count = True
    ex.source, ex.copy_wide = fast.noted(ex, source, lambda _r, _k=None: name, need), wide
    ex.fast_spec = {"src": name, "full": name, "base": name, "cols": set(levels), "area": None, "more": more, "order": grain, "wait": wait}
    if unpicked:
        ex.total_keys = ("PICK_SESSION",)   # TOTAL = the session(s) picked, as SUB TOTAL without another filter: one query, not the same one twice
        ex.fast_spec.update(picked=picked, apart=set(re.findall(r"CAST\((CAH_\w+) AS BIGINT\) \* 1000000000", " ".join(c[5] for c in cols))))
    ex.read, ex.data_from = fast.reader(ex, name, lean), fast.answered_by
    return ex
