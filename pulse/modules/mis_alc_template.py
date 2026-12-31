"""The allocation layout "ST-MJ" (30-Dec-2026, Nikhil: "add new presets like we have store and dc format ... allocation format"; Excel
TEMPLATE ST-MJ.xlsx, sheet 02-ST-MJ, columns A - GM) on the reports of PULSE.ALC_ARS_RUN_GRID and PULSE.ALC_ST_MJ_LATEST.

columns() lists the Excel's columns in its order with their heading block, ids AL_*: the same columns on both tables. Every SQL is an aggregate,
right on a row, a sub total and the total. A column with no source is empty (tip "no source yet"): nothing is estimated.
CHECKED on the 2,84,698 rows both tables have for the session 20261229_193139_474 (what the grid gives = what ALC_ST_MJ_LATEST has) and on the
Excel's three sample rows (HD22). The 22 pipeline columns headed #REF! in the Excel are in the order of ALC_ST_MJ_LATEST's PTL columns.
Helpers ALH_*, joined only for a query that shows a column needing them (all of them are worked out in the fast copy):
    g   the ARS run grid's row of the same session x store x maj-cat (ALC_ST_MJ_LATEST lacks 0006, 0017, pick pending, option counts ...)
    k   one number per session x maj-cat: the MSA and GRT stock of a DC is the maj-cat's, the same on every store: a total counts it once
    c   PULSE.ALC_MRST_CO_MJ_LATEST    processed GRT stock of DH24 / DW01
    st pj pm fr sd bd ag   BRONZE.ALC_GAP_MST_* the allocation masters (opening date, puja, frequency, schedule, gondolas, budget display)
To undo: remove the alct lines of mis_sf_table and this file.
"""
import re
import threading

from . import mis_fast_copy as fast

GRID = "V2RETAIL.PULSE.ALC_ARS_RUN_GRID"
STMJ = "V2RETAIL.PULSE.ALC_ST_MJ_LATEST"
COMJ = "V2RETAIL.PULSE.ALC_MRST_CO_MJ_LATEST"
MST = "V2RETAIL.BRONZE.ALC_GAP_MST_"
KEYS = {GRID: ("SESSION_ID", "WERKS", "MAJ_CAT"), STMJ: ("ARS_SESSION", "ST_CD", "MJ")}
NEED = {GRID: {"MBQ", "STK_TTL", "ALC_Q", "PEND_ALC", "_0006", "_0017", "CNT_RL", "MSA_CL_Q"}, STMJ: {"ALC_MBQ", "ST_STK_AFT_ALC", "TTL_ALC_Q", "PND_DO_INCL_ALC"}}
_HELP = re.compile(r"\bALH_\w+")

# a figure: its column in the run grid (text there), in ALC_ST_MJ_LATEST (None = it is empty there: the grid's row is joined)
BASE = {"ACC": ("ACS_D", "ACC_DENSITY"), "L7": ("L_7_DAYS_SALE_Q", "SALE_Q_L7D"), "PDB": ("SAL_PD", "PD_SALE_BGT_Q"), "L30": ("LAST_30_DAYS_SALE_Q", None),
        "S1": ("_0001", "STK_0001"), "S2": ("_0002", "STK_0002"), "S4": ("_0004", "STK_0004"), "S6": ("_0006", None), "S17": ("_0017", None),
        "INTRA": ("_0099", "INTRA_Q"), "HINT": ("HUB_INTRA", "HUB_INTRA"), "PRH": ("HUB_PRD_Q", "HUB_PRD_Q"),
        "PRF": ("DH24_PRD_QTY", None), "PRK": ("DW01_PRD_QTY", None), "PICK": ("STO_PENDING", None), "V07": ("ST_STK_V07_QTY", "STK_V07"),
        "PEND": ("PEND_ALC", "PND_DO_INCL_ALC"), "DISP": ("DISP_Q", "ALC_DISP_Q"), "COV": ("ALC_D", "ALC_COVER_DAYS"),
        "GRD": ("DISP_GR_DGR", "DISP_GR_DGR"), "GRL": ("LW_ACT_SL_GR_DGR", "LW_ACT_SALE_GR_DGR"), "GRB": ("BGT_SL_GR_DGR", "BGT_SALE_GR_DGR"),
        "MBQ": ("MBQ", "ALC_MBQ"), "STR": ("STR", "STR"), "ARTX": ("ART_EXCESS_QTY", "ART_EXCESS_Q"), "STK": ("STK_TTL", "ST_STK_AFT_ALC"),
        "AF": ("DH24_ALC_Q", "DH24_ALC_Q"), "AK": ("DW01_ALC_Q", "DW01_ALC_Q"), "ALC": ("ALC_Q", "TTL_ALC_Q"),
        "HT_A": ("ALC_FROM_HOLD_Q", "TTL_TD_ALC_FROM_HOLD"), "HT_H": ("HOLD_ALC_Q", "TTL_TD_HOLD_ALC"),
        "POM": ("MJ_PER_OPT_MBQ", "PER_OPT_MBQ"), "OPT": ("OPT_CNT", "BGT_OPT_CNT")}
for _h, _g, _s in (("F", "DH24_", "DH24_"), ("K", "DW01_", "DW01_"), ("T", "", "TTL_")):
    BASE.update({f"H{_h}_O": (_g + "HOLD_OPEN_REM", _s + "HOLD_OP"), f"H{_h}_C": (_g + "HOLD_CONSUMED_TODAY", _s + "TD_HOLD_CONSUMED"),
                 f"H{_h}_N": (_g + "HOLD_ADDED_TODAY", _s + "HOLD_ADDED"), f"H{_h}_R": (_g + "HOLD_CLOSE_REM", _s + "REM_HOLD"),
                 f"MO{_h}": (_g + "MSA_OP_Q", _s + "OP_MSA"), f"OO{_h}": (_g + "OP_OPT_CNT__50_PCS", _s + "OP_OPT_CNT"),
                 f"MC{_h}": (_g + "MSA_CL_Q", _s + "REM_MSA"), f"OC{_h}": (_g + "CL_OPT_CNT__50_PCS", _s + "REM_OPT")})
BASE.update({"MCB": ("DK04_MSA_CL_Q", None), "OCB": ("DK04_CL_OPT_CNT__50_PCS", None)})
for _t in ("RL", "WRL", "NL", "MIX", "UNQ"):
    BASE.update({"N_" + _t: ("CNT_" + _t, None), "Q_" + _t: ("ALCQ_" + _t, None)})
# the 22 pipeline columns AX - BS: DC, bin class ("" = the other DK04 ones together)
PTL = [("DH24", "V07"), ("DH24", "V18"), ("DH24", "V25"), ("DW01", "V06"), ("DW01", "V07"), ("DW01", "V18"), ("DW01", "V25"), ("DH24", "V09"),
       ("DW01", "V19"), ("DW01", "V09"), ("DW01", "V23"), ("DW01", "V24"), ("DW01", "V10"), ("DH24", "V06"), ("DH24", "V19"), ("DH24", "V23"),
       ("DH24", "V24"), ("DH24", "V05"), ("DH24", "V10"), ("DW01", "V05"), ("DK04", "V24"), ("DK04", "")]
_NOT_IN_STMJ = {"DW01_V19", "DW01_V23", "DW01_V24", "DH24_V19", "DH24_V23", "DH24_V24", "DH24_V05", "DH24_V10", "DW01_V05"}
for _dc, _v in PTL:
    if _v:
        _c = f"{_dc}_PTL_{_v}_Q"
        BASE[f"P_{_dc}_{_v}"] = (_c, None if _dc == "DK04" or f"{_dc}_{_v}" in _NOT_IN_STMJ else _c)
ONCE = {h for h in BASE if re.match(r"(MO|OO|MC|OC)[FKTB]$", h)} | {"GF", "GK"}   # the maj-cat's, not the store's
TEXT = {"OPDT", "SCH", "PST", "PMJ", "FREQ", "MJST", "KEY", "G_ALC", "G_EXC", "G_MSA", "G_D0", "G_DN"}
COPY_MORE = {GRID: [STMJ, COMJ], STMJ: [GRID, COMJ]}


def spec(name, have):
    return name in NEED and NEED[name] <= set(have)


def copy_tables(name):
    """The other tables of the nightly run with_helpers() reads: a fast copy is made again when one changes. The masters are not among them: they are
    loaded by hand once in months, the next night's copy has them, and asking Snowflake for their versions as well took twice as long."""
    return COPY_MORE[name]


def exprs(name):
    """{helper: its SQL on one row} - b = the report's row, g = the run grid's row of the same session x store x maj-cat (b itself for the grid)."""
    grid = name == GRID
    s, w, mj = (f"b.{k}" for k in KEYS[name])
    num = lambda c: f"TRY_TO_DOUBLE({'b' if grid else 'g'}.{c}::VARCHAR)"   # noqa: E731
    e = {h: num(g) if grid or n is None else f"b.{n}::FLOAT" for h, (g, n) in BASE.items()}
    e["P_DK04_"] = " + ".join(f"NVL({num(f'DK04_PTL_{v}_Q')}, 0)" for v in ("V05", "V06", "V07", "V09", "V10", "V18", "V19", "V23", "V25"))
    z = lambda h: f"NVL({e[h]}, 0)"   # noqa: E731
    e["L7A"] = f"{e['L7']} / NULLIF({e['GRL']}, 0)"
    e["PTL"] = " + ".join([z("V07")] + [z(f"P_{d}_{v}") for d, v in PTL])
    e["SHORT"] = f"GREATEST({z('MBQ')} - {z('STK')}, 0)"
    e["EXC"] = f"GREATEST({z('STK')} - 1.1 * {z('MBQ')}, 0)"
    e["EXC0"] = f"GREATEST({z('STK')} - {z('MBQ')}, 0)"
    e["EXA"] = f"LEAST({z('ALC')}, GREATEST({z('STK')} - 1.1 * {z('MBQ')}, 0))"
    e["REQ"] = f"GREATEST({z('MBQ')} - ({z('STK')} - {z('ALC')}), 0)"
    e["WOX"] = f"LEAST({z('STK')}, {z('MBQ')})"
    e["SHOP"] = f"IFF({z('POM')} > 0, ROUND(GREATEST({z('MBQ')} - {z('STK')}, 0) / NULLIF({e['POM']}, 0)), 0)"
    e.update(BGND="bd.BGT_GND::FLOAT", BDISP="bd.BGT_DISP::FLOAT", AGND="ag.ALC_GND::FLOAT", GF="c.GF", GK="c.GK", K="k.K")
    e["SHBD"] = f"IFF(bd.BGT_DISP > 0, GREATEST(bd.BGT_DISP - {z('STK')}, 0), 0)::FLOAT"
    e["OPDT"] = "TO_CHAR(st.OP_DT, 'DD-MM-YYYY')"
    day = f"DAYNAME(TRY_TO_DATE(LEFT({s}, 8), 'YYYYMMDD'))"
    e["SCH"] = (f"IFF(CASE {day} " + " ".join(f"WHEN '{d}' THEN sd.{d.upper()}" for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat")) + f" END = 1, {w}, NULL)")
    e.update(PST="pj.ST_CD", PMJ="pm.MAJ_CAT", FREQ="fr.ALC_FREQ", MJST="ms.MJ_STAT" if grid else "b.MJ_STAT", KEY=f"{w} || {mj}")
    gap = lambda cond, word: f"IFF({cond}, '{word}', 'OKAY')"   # noqa: E731
    e["G_EXC"] = gap(f"{z('ALC')} > 0 AND {z('STK')} - {z('ALC')} > {z('MBQ')}", "EXCESS ALC")
    e["G_MSA"] = gap(f"{z('MBQ')} > {z('STK')} AND {z('MCT')} > 0", "MSA STK AVAILABLE VS STORE SHORT (ST_MAJ)")
    e["G_D0"] = gap(f"{z('DISP')} = 0 AND {z('ALC')} > 0", "DISP=0 & ALC DONE")
    e["G_DN"] = gap(f"{z('DISP')} > 0 AND {z('ALC')} = 0 AND {z('MBQ')} > {z('STK')}", "DISP GIVEN & ALC NOT DONE")
    return {"ALH_" + h: f"({x})" + ("" if h in TEXT or h == "K" else "::FLOAT") for h, x in e.items()}


def helpers(sql):
    return set(_HELP.findall(sql))


def with_helpers(src, need, name, ex=None):
    """`src` + the helper columns `need`. Every join has one row per key, so no row is added or lost."""
    if not need:
        return src
    ex = ex or exprs(name)
    s, w, mj = KEYS[name]
    sel = [f"{ex[h]} AS {h}" for h in sorted(need)]
    uses = " ".join(sel)
    sql = f"SELECT b.*, {', '.join(sel)} FROM {src} b"
    on = lambda a: re.search(rf"\b{a}\.", uses)   # noqa: E731
    if on("g"):
        cols = sorted(set(re.findall(r"\bg\.(\w+)", uses)))
        sql += (f" LEFT JOIN (SELECT SESSION_ID AS J_S, WERKS AS J_W, MAJ_CAT AS J_M, {', '.join(cols)} FROM {GRID}) g"
                f" ON g.J_S = b.{s} AND g.J_W = b.{w} AND g.J_M = b.{mj}")
    if on("k"):
        sql += (f" LEFT JOIN (SELECT {s} AS J_S, {mj} AS J_M, ROW_NUMBER() OVER (ORDER BY {s}, {mj}) AS K FROM {name} GROUP BY 1, 2) k"
                f" ON k.J_S = b.{s} AND k.J_M = b.{mj}")
    if on("c"):
        sql += (f" LEFT JOIN (SELECT ARS_SESSION AS J_S, C_E AS J_M, MAX(TRY_TO_DOUBLE(C_DA::VARCHAR)) AS GF, MAX(TRY_TO_DOUBLE(C_DB::VARCHAR)) AS GK"
                f" FROM {COMJ} GROUP BY 1, 2) c ON c.J_S = b.{s} AND c.J_M = b.{mj}")
    if on("ms"):
        sql += f" LEFT JOIN (SELECT MJ AS J_M, MAX_BY(MJ_STAT, ARS_SESSION) AS MJ_STAT FROM {STMJ} GROUP BY 1) ms ON ms.J_M = b.{mj}"
    for a, t, by, vals in (("st", "STORE", "ST_CD", ["OP_DT"]), ("pj", "PUJA_STORE", "ST_CD", []), ("pm", "PUJA_MAJCAT", "MAJ_CAT", []),
                           ("fr", "ALC_FREQ", "ST_CD", ["ALC_FREQ"]), ("sd", "SCHEDULE", "ST_CD", ["MON", "TUE", "WED", "THU", "FRI", "SAT"])):
        if on(a):
            sql += (f" LEFT JOIN (SELECT {', '.join([by] + [f'MAX({v}) AS {v}' for v in vals])} FROM {MST}{t} GROUP BY {by}) {a}"
                    f" ON {a}.{by} = b.{w if by == 'ST_CD' else mj}")
    for a, t, vals in (("bd", "BGT_DISP", ["BGT_GND", "BGT_DISP"]), ("ag", "ALC_GND", ["ALC_GND"])):
        if on(a):
            sql += (f" LEFT JOIN (SELECT ST_CD, MAJ_CAT, {', '.join(f'MAX({v}) AS {v}' for v in vals)} FROM {MST}{t} GROUP BY 1, 2) {a}"
                    f" ON {a}.ST_CD = b.{w} AND {a}.MAJ_CAT = b.{mj}")
    return f"({sql})"


def columns(name):
    """[(Excel column, heading block "BLOCK" / "BLOCK / SUB BLOCK", id, label, format, SQL, tip)] in the Excel's order. An id _d_<COL> is the
    table's own text column. The Excel's empty and separator columns (E, S, AH, AT, BX, DT, EK, FJ, FY, GN, GO) are left out."""
    grid, out = name == GRID, []

    def add(xl, block, cid, label, fmt, sql, tip):
        out.append((xl, block, cid if cid.startswith("_d_") else "AL_" + cid, label, fmt, sql, tip))

    def none(xl, block, cid, label, _fmt="f", why=""):   # as text: an empty number is drawn as 0, which would read as a figure
        add(xl, block, cid, label, "f", "CAST(NULL AS VARCHAR)",
            f"{label.replace(chr(10), ' ')} - no source yet (blank)" + (f": {why}" if why else ""))

    def dim(xl, of_grid, of_stmj, label):
        add(xl, "", "_d_" + (of_grid if grid else of_stmj), label, "", "", "")

    def s(*hs):
        return " + ".join(f"NVL(SUM(ALH_{h}), 0)" for h in hs) if len(hs) > 1 else f"SUM(ALH_{hs[0]})"

    def once(h):
        v = f"CAST(ALH_{h} AS BIGINT)"
        k = "CAST(ALH_K AS BIGINT) * 1000000000"
        return f"SUM(DISTINCT {k} + {v}) - SUM(DISTINCT IFF({v} IS NULL, NULL, {k}))"

    def one(h):
        return f"IFF(COUNT(DISTINCT ALH_{h}) = 1, MAX(ALH_{h}), NULL)"

    def row(h):
        return f"IFF(COUNT(*) = 1, MAX(ALH_{h}), NULL)"

    def avg(h):
        return f"SUM(ALH_{h}) / NULLIF(COUNT(ALH_{h}), 0)"

    def pct(a, b="SUM(ALH_MBQ)"):
        return f"100 * ({a}) / NULLIF({b}, 0)"

    q = lambda xl, block, cid, label, h, tip, fmt="q": add(xl, block, cid, label, fmt, s(h), tip)   # noqa: E731
    dcs = "\nthe maj-cat's stock in the DC, the same on every store: a total counts it once, not once per store"
    mst = "\nsource: allocation masters (BRONZE.ALC_GAP_MST_{})"
    dim("A", "WERKS", "ST_CD", "ST-CD"); dim("B", "ST_STATUS", "ST_STAT", "ST\nSTAT"); dim("C", "STORE_NAME", "ST_NM", "ST-NM")
    add("D", "", "OPDT", "ST\nOP\nDT", "f", one("OPDT"), "Opening date of the store" + mst.format("STORE"))
    dim("F", "HUB", "HUB", "HUB"); dim("G", "SEG", "SEG", "SEG"); dim("H", "DIV", "DIV", "DIV"); dim("I", "SUB_DIV", "SUB_DIV", "SUB\nDIV")
    dim("J", "MAJ_CAT", "MJ", "MJ")
    add("K", "", "MJST", "MJ\nSTAT", "f", one("MJST"), "MJ STAT of the maj-cat" + (" in the latest MR-ST-MJ-ALC run that has it" if grid else ""))
    dim("L", "SSN", "SSN", "SSN"); none("M", "", "PIC", "ST\nPIC", "f")
    add("N", "", "SCH", "SCHLD\nST", "f", one("SCH"), "The store's code when it is scheduled on the weekday of the session" + mst.format("SCHEDULE"))
    add("O", "", "PST", "PUJA\nST", "f", one("PST"), "The store's code when it is a puja store" + mst.format("PUJA_STORE"))
    add("P", "", "PMJ", "PUJA\nMJ", "f", one("PMJ"), "The maj-cat when it is a puja maj-cat" + mst.format("PUJA_MAJCAT"))
    add("Q", "", "FREQ", "ALC\nFREQ", "f", one("FREQ"), "Allocation frequency of the store" + mst.format("ALC_FREQ"))
    add("R", "", "KEY", "ST-CDMJ", "f", one("KEY"), "ST-CD & MJ")
    q("T", "", "BGND", "BGT\nGND", "BGND", "SUM(budget gondolas)" + mst.format("BGT_DISP"), "x")
    q("U", "", "AGND", "ALC\nGND", "AGND", "SUM(allocation gondolas)" + mst.format("ALC_GND"), "x")
    add("V", "", "ACC", "ACC\nDENSITY", "q", avg("ACC"), "Accessory density; total = average of the rows")

    b = "SALE"
    q("W", b, "L7", "L-7D", "L7", "SUM(last 7 days' sale used by the run = actual x LW-ACT-SALE growth)", "x")
    add("X", b, "L7PD", "L-7D\nPD", "x", "SUM(ALH_L7) / 7", "L-7D / 7")
    q("Y", b, "PDB", "PD\nBGT-Q", "PDB", "SUM(budgeted sale qty a day)", "x")
    q("Z", b, "L7A", "L-7D\n(ACT)", "L7A", "SUM(actual sale of the last 7 days) = L-7D / LW-ACT-SALE growth", "x")
    q("AA", b, "L30", "30 D", "L30", "SUM(sale of the last 30 days)", "x")
    st = s("S1", "S2", "S6", "S17")
    add("AB", "STR", "STR7", "STR\nL-7", "q", f"({st}) / NULLIF(SUM(ALH_L7A) / 7, 0)", "(0001 + 0002 + 0006 + 0017 stock) / (actual L-7D sale / 7)")
    add("AC", "STR", "STR30", "STR\nL-30", "q", f"({st}) / NULLIF(SUM(ALH_L30) / 7, 0)",
        "(0001 + 0002 + 0006 + 0017 stock) / (30 D sale / 7), exactly as the Excel has it\nNote: it divides 30 days' sale by 7, not by 30")
    for xl, cid, label in (("AD", "AS0", "MONTH"), ("AE", "AS1", "MONTH+1"), ("AF", "AS2", "MONTH+2"), ("AG", "AS3", "TTL 3M\nSALE")):
        none(xl, "AUTO SALE-BGT", cid, label, why="the auto sale plan of T_ST_MJ does not give the Excel's figures")

    b = "TTL-ST-STK-BREAKUP"
    for xl, h, lb in (("AI", "S1", "0001"), ("AJ", "S2", "0002"), ("AK", "S4", "0004"), ("AL", "S6", "0006"), ("AM", "S17", "0017")):
        q(xl, b, h, lb + "\nACT\nSTK", h, f"SUM(store stock in {lb})")
    q("AN", b + " / INTRA-Q", "INTRA", "INTRA", "INTRA", "SUM(stock in transit to the store)")
    q("AO", b + " / INTRA-Q", "HINT", "HUB\nINT", "HINT", "SUM(stock in transit through the hub)")
    q("AP", b + " / PRD-Q", "PRH", "HUB", "PRH", "SUM(PRD qty of the hub)")
    q("AQ", b + " / PRD-Q", "PRF", "FRK\n(DH24)", "PRF", "SUM(PRD qty of DH24)")
    q("AR", b + " / PRD-Q", "PRK", "KOL\n(DW01)", "PRK", "SUM(PRD qty of DW01)")
    q("AS", b, "PICK", "PICK-PND-Q\nTTL", "PICK", "SUM(pick pending qty) = STO pending of the run grid")
    none("AU", b, "V06", "V06"); q("AV", b, "V07", "V07", "V07", "SUM(store stock in V07)")
    q("AW", b, "PEND", "PND-DO\nINCLUDING\nCURRENT-ALC", "PEND", "SUM(pending DO, the current allocation included)")
    xls = ["AX", "AY", "AZ"] + ["B" + c for c in "ABCDEFGHIJKLMNOPQRS"]
    for xl, (dc, v) in zip(xls, PTL):
        q(xl, b, f"P_{dc}_{v or 'OTH'}", f"{dc}\n{v}" if v else f"{dc}\nOTHER\nPTL", f"P_{dc}_{v}",
          (f"SUM({dc} PTL qty in {v})" if v else f"SUM({dc} PTL qty in V05, V06, V07, V09, V10, V18, V19, V23, V25)") + "\nthe heading is #REF! in the Excel")
    none("BT", b, "TMP", "TEMP\nALC\nFOR CROSS")
    pnd = "NVL(SUM(ALH_PEND), 0) - NVL(SUM(ALH_ALC), 0)"
    add("BU", b, "PNDO", "PND\nDO-Q", "q", pnd, "PND-DO INCLUDING CURRENT-ALC - TTL ALC-Q")
    add("BV", b, "DCP", "DC\nPEND-Q", "q", f"{pnd} + {s('PTL', 'PICK', 'PRF', 'PRK')}",
        "PND DO-Q + V07 + all PTL columns + PICK-PND-Q + PRD-Q of DH24 and DW01\nthe rule that gives the Excel's sample rows (PRD-Q is 0 in them)")
    q("BW", b, "STKT", "TTL\nST-STK-Q\n(AFT ALC)", "STK", "SUM(all store stock after the allocation)")

    q("BY", "", "BDISP", "BGT\nDISP-Q", "BDISP", "SUM(budget display qty)" + mst.format("BGT_DISP"))
    q("BZ", "", "DISP", "ALC\nDISP-Q", "DISP", "SUM(allocation display qty)")
    add("CA", "", "COV", "ALC\nCOVER\nDAYS", "q", avg("COV"), "Allocation cover days; total = average of the rows")
    for xl, h, lb in (("CB", "GRD", "DISP\nGRWTH/\nDE-GRWTH"), ("CC", "GRL", "LW-ACT-SALE\nGR/\nDE-GR"), ("CD", "GRB", "BGT-SALE\nGR/\nDE-GR")):
        add(xl, "", h, lb, "x", avg(h), "Growth factor of the run; total = average of the rows")
    none("CE", "", "BMBQ", "BGT\n(MBQ)\nST-TTL")
    q("CF", "", "MBQ", "ALC\n(MBQ)\nST-TTL", "MBQ", "SUM(MBQ of the run) = ALC DISP-Q + PD BGT-Q x cover days")
    add("CG", "", "STR", "STR\n(TTL-ST-STK\nBEF-ALC)", "q", "IFF(COUNT(*) = 1, MAX(ALH_STR), 7 * (SUM(ALH_STK) - SUM(ALH_ALC)) / NULLIF(SUM(ALH_L7), 0))",
        "Stock before the allocation / (L-7D sale / 7), in days")
    q("CH", "", "ARTX", "ART-EXCESS\nST-STK-Q\nNOT\nCONSIDERED\nIN ALC", "ARTX", "SUM(article excess stock not considered in the allocation)")
    bef = "NVL(SUM(ALH_STK), 0) - NVL(SUM(ALH_ALC), 0)"
    add("CI", "", "BEF", "ST-TTL\nSTK-Q\n(BEFORE)", "q", bef, "Stock after the allocation - TTL ALC-Q")
    add("CJ", "", "FRB", "ST-MJ\nFR%\n(BEFORE)", "p", pct(bef), "Stock before the allocation / ALC MBQ")
    q("CK", "", "REQ", "ST-MJ\nREQ\n(BEFORE)", "REQ", "SUM(ALC MBQ - stock before the allocation, 0 when it is more)")
    none("CL", "", "BLK", "BLANK"); none("CM", "", "AG", "GRT\nALC-Q")
    q("CN", "", "AF", "DH24\nALC-Q", "AF", "SUM(allocated from DH24)"); q("CO", "", "AK", "DW01\nALC-Q", "AK", "SUM(allocated from DW01)")
    q("CP", "", "ALC", "TTL\nALC-Q", "ALC", "SUM(allocated qty)"); q("CQ", "", "AFT", "ST-TTL\nSTK-Q\n(AFT ALC)", "STK", "SUM(store stock after the allocation)")
    for (b, d), xs in zip((("DH24", "F"), ("DW01", "K"), ("TTL", "T")), (("CR", "CS", "CT", "CU", "CV", "CW"), ("CX", "CY", "CZ", "DA", "DB", "DC"), ("DD", "DE", "DF", "DG", "DH", "DI"))):
        b += "-HOLD ALC-DETAILS"
        q(xs[0], b, f"H{d}_O", "OP\nHOLD-Q", f"H{d}_O", "SUM(hold qty at the opening)")
        for xl, h, lb in ((xs[1], "A", "TD-ALC\nFROM\nHOLD_Q"), (xs[3], "H", "TD-HOLD\nALC-Q")):
            if d == "T":
                q(xl, b, f"H{d}_{h}", lb, f"H{d}_{h}", "SUM(" + ("allocated from hold today" if h == "A" else "put on hold for the store by the run") + ")")
            else:
                none(xl, b, f"H{d}_{h}", lb, why="the run gives it for all DCs together only")
        q(xs[2], b, f"H{d}_C", "TD-HOLD\nCONSUMED", f"H{d}_C", "SUM(hold consumed today)")
        q(xs[4], b, f"H{d}_N", "HOLD\nADDED\nTODAY", f"H{d}_N", "SUM(hold added today)")
        q(xs[5], b, f"H{d}_R", "REM\nHOLD\nMSA-Q", f"H{d}_R", "SUM(hold left at the close)")
    order = {x: i for i, x in enumerate(sorted((o[0] for o in out), key=lambda c: (len(c), c)))}
    out.sort(key=lambda o: order[o[0]])

    add("DJ", "", "FRA", "FILL\nRATE%\n(AFT-ALC)", "p", pct("SUM(ALH_STK)"), "Stock after the allocation / ALC MBQ")
    add("DK", "", "FRW", "ST-MJ\nFR%\nW/O\nINTRA", "p", pct(st), "(0001 + 0002 + 0006 + 0017 stock) / ALC MBQ")
    add("DL", "", "WART", "ST-STK\nW/O ART\nEXCESS", "q", "NVL(SUM(ALH_STK), 0) - NVL(SUM(ALH_ARTX), 0)", "Stock after the allocation - article excess")
    q("DM", "", "WOX", "ST-STK\nW/O EXCESS", "WOX", "SUM(stock after the allocation, not more than the ALC MBQ of each row)")
    none("DN", "", "OAG", "OVER\nAGING\nSTK-Q")
    q("DO", "SHORT-Q", "SHORT", "AFTER\nALC-MBQ", "SHORT", "SUM(ALC MBQ - stock after the allocation, 0 when it is more)")
    q("DP", "SHORT-Q", "SHBD", "AFTER\nALC-BGT\nDISP", "SHBD", "SUM(BGT DISP-Q - stock after the allocation, 0 when it is more)" + mst.format("BGT_DISP"))
    q("DQ", "EXCESS Q", "EXC", "AFTER\nALC\n(110%)", "EXC", "SUM(stock after the allocation above 110% of the ALC MBQ)")
    q("DR", "EXCESS Q", "EXC0", "AFTER\nALC", "EXC0", "SUM(stock after the allocation above the ALC MBQ)")
    q("DS", "", "EXA", "EXCESS\nALC-Q\n(110%)", "EXA", "SUM(the part of TTL ALC-Q above 110% of the ALC MBQ)")

    b = "OPT-COUNT DETAILS (AFT ALC)"
    add("DU", b, "POM", "PER\nOPT\nMBQ", "q", avg("POM"), "MBQ per option; total = average of the rows")
    q("DV", b, "OPT", "BGT\nOPT\nCNT", "OPT", "SUM(options the display takes)")
    for xl, h, lb in (("DW", "RL", "RL-\nART\nCNT"), ("DX", "WRL", "WRL-\nART\nCNT"), ("DY", "NL", "NL-\nART\nCNT"), ("DZ", "MIX", "MIX\nOPT\nCNT")):
        q(xl, b, "N_" + h, lb, "N_" + h, f"SUM(options of type {h})")
    add("EA", b, "N_TTL", "TTL-ACT\nOPT\nCNT", "q", s("N_RL", "N_WRL", "N_NL", "N_MIX"), "RL + WRL + NL + MIX options (blank in the Excel)")
    q("EB", b, "SHOP", "SHORT\nOPT", "SHOP", "SUM(SHORT-Q AFTER ALC-MBQ / PER OPT MBQ, whole options)")
    cnt = "\nthe Excel shows the quantity under this heading; the run has no count of allocated options"
    q("EC", b, "Q_RL_C", "RL\nALC\nCNT", "Q_RL", "SUM(allocated qty of RL options)" + cnt); q("ED", b, "Q_RL", "RL\nALC\nQTY", "Q_RL", "SUM(allocated qty of RL options)")
    none("EE", b, "RLV", "RL-VAR\nSHORT\nBTM-UP-Q")
    q("EF", b, "Q_NL_C", "NL\nALC\nCNT", "Q_NL", "SUM(allocated qty of NL options)" + cnt); q("EG", b, "Q_NL", "NL\nALC\nQTY", "Q_NL", "SUM(allocated qty of NL options)")
    q("EH", b, "Q_WRL", "WRL\nALC\nQTY", "Q_WRL", "SUM(allocated qty of WRL options)"); q("EI", b, "Q_MIX", "MIX\nALC\nCNT", "Q_MIX", "SUM(allocated qty of MIX options)" + cnt)
    q("EJ", b, "N_UNQ", "UN-LISTED\nOPT\nCNT", "N_UNQ", "SUM(options not listed)")

    for (dc, h), (x1, x2, x3) in zip((("DH24", "F"), ("DW01", "K"), ("TTL", "T")), (("EL", "EM", "EN"), ("EO", "EP", "EQ"), ("ER", "ES", "ET"))):
        b = dc + "-OP-MSA"
        add(x1, b, "MO" + h, "V02\n(W/O\nHOLD)", "q", once("MO" + h), "Opening MSA stock of the maj-cat" + dcs)
        add(x2, b, "OO" + h, "OPT\nCOUNT", "q", once("OO" + h), "Options with 50 pieces or more at the opening" + dcs)
        none(x3, b, "MOH" + h, "HOLD\nMSA-Q")
    none("EU", "", "HALL", "ALL-ST\nHOLD\nALC-Q")
    for (dc, h), (x1, x2, x3) in zip((("DH24", "F"), ("DW01", "K"), ("DK04", "B"), ("TTL", "T")), (("EV", "EW", "EX"), ("EY", "EZ", "FA"), ("FB", "FC", "FD"), ("FE", "FF", "FG"))):
        b = dc + "-REM-MSA"
        add(x1, b, "MC" + h, "REM\nMSA-Q", "q", once("MC" + h), "MSA stock of the maj-cat left after the allocation" + dcs)
        add(x2, b, "OC" + h, "OPT", "q", once("OC" + h), "Options with 50 pieces or more left after the allocation" + dcs)
        none(x3, b, "MCH" + h, "HOLD\nMSA-Q")
    for xl, h, dc in (("FH", "GF", "DH24"), ("FI", "GK", "DW01")):
        add(xl, "PROC GRT-Q", h, dc, "q", once(h), f"Processed GRT stock of the maj-cat in {dc}\nsource: PULSE.ALC_MRST_CO_MJ_LATEST, which keeps the latest sessions only" + dcs)
    for xl, cid, lb in (("FK", "AG1", "0-90"), ("FL", "AG2", "91-180"), ("FM", "AG3", "181-360"), ("FN", "AG4", "360\nABOVE")):
        none(xl, "0001-AGING-STK-QTY", cid, lb)

    b, chk = "GAPS", "\nblank on a total"
    none("FO", b, "G_ALC", "ST-MJ\nALC-CHECK", "f")
    add("FP", b, "G_EXC", "EXC-ALC\nST-MJ", "f", row("G_EXC"), "EXCESS ALC = allocated although the stock before it was above the ALC MBQ" + chk)
    add("FQ", b, "G_MSA", "MSA STK\nAVAILABLE\nVS ST-SHORT", "f", row("G_MSA"), "The store is short after the allocation and the DCs still have MSA stock" + chk)
    add("FR", b, "G_D0", "DISP=0\n&\nALC DONE", "f", row("G_D0"), "Allocated without a display" + chk)
    add("FS", b, "G_DN", "DISP GIVEN\n&\nALC NOT\nDONE", "f", row("G_DN"), "A display, short, and nothing allocated" + chk)
    none("FT", b, "G_RL", "RL SHORT\nBUT NL\nALC DONE", "f"); none("FU", b, "G_HOLD", "HOLD\nALC\nCHECK", "f"); none("FV", b, "G_MBQ", "MBQ\nGAP", "f")
    add("FW", b, "G_ART", "ART\nEXCESS\nCONT%", "p", pct("SUM(ALH_ARTX)"), "Article excess stock / ALC MBQ")
    none("FX", b, "G_DISP", "DISP\nGAP", "p"); none("FZ", b, "REM", "REM", "f")

    b, run = "ALL-LOC WISE SUMMARY", ["S1", "S2", "S6"]
    q("GA", b, "Z_MBQ", "ALC MBQ", "MBQ", "SUM(MBQ of the run)")
    add("GB", b, "Z_STK", "TTL ST STK\n(1,2,6)", "q", s(*run), "0001 + 0002 + 0006 stock")
    add("GC", b, "Z_F0", "FILLRATE%", "p", pct(s(*run)), "TTL ST STK (1,2,6) / ALC MBQ")
    for (x1, x2), cid, lb, hs in ((("GD", "GE"), "INT", "INTRA", ["INTRA", "HINT"]), (("GF", "GG"), "PTL", "PTL", ["PTL"]),
                                  (("GH", "GI"), "PRD", "PRD", ["PRH", "PRF", "PRK"]), (("GJ", "GK"), "PICK", "PICK-PENDING", ["PICK"])):
        run += hs
        add(x1, b, "Z_" + cid, lb, "q", s(*hs), {"INT": "INTRA + HUB INT", "PTL": "V07 + all PTL columns", "PRD": "PRD-Q of the hub, DH24 and DW01", "PICK": "PICK-PND-Q TTL"}[cid])
        add(x2, b, "Z_F" + cid, "FILLRATE%", "p", pct(s(*run)), f"(TTL ST STK and all columns up to {lb}) / ALC MBQ")
    add("GL", b, "Z_PND", "PEND\nALC", "q", pnd, "PND DO-Q")
    add("GM", b, "Z_FPND", "FILLRATE%", "p", pct(f"{s(*run)} + {pnd}"), "(TTL ST STK and all columns up to PEND ALC) / ALC MBQ")
    return out


def attach(ex, read, name):
    """Add the columns to the table's explorer: its catalogue and, only when one of them is shown, its FROM."""
    inner_meta, inner_src, hx = ex.meta_fn, ex.source, exprs(name)
    st, lock = {"m": None, "val": None}, threading.Lock()
    groups, by_id, need = {}, {}, {}
    for _xl, block, cid, label, fmt, sql, tip in columns(name):
        if not cid.startswith("_d_"):
            by_id[cid] = col = {"id": cid, "label": label, "fmt": fmt, "sql": sql, "tip": tip}
            need[cid] = helpers(sql)
            groups.setdefault("ALC-TEMPLATE " + (block.split(" / ")[0] or "STORE / MBQ / ALC"), []).append(col)

    def meta(refresh=False):
        m = inner_meta(refresh)
        with lock:
            if st["m"] is not m:
                cat = m["cat"]
                note = []
                try:
                    at = read(f"SELECT TO_CHAR(MAX(LOADED_AT), 'DD-Mon-YYYY') FROM {MST}BGT_DISP")[1][0][0]
                    note = [f"Template columns BGT GND, ALC GND, BGT DISP-Q, SCHLD ST, PUJA, ALC FREQ and ST OP DT are the allocation masters', last loaded on {at}."]
                except Exception as e:   # noqa: BLE001 - the date of a master never takes the page down
                    print(f"{ex.name}: date of the allocation masters not read ({str(e)[:200]})", flush=True)
                st.update(m=m, val=dict(m, notices=list(m.get("notices") or []) + note,
                                        cat=dict(cat, groups=list(cat["groups"]) + [{"group": g, "cols": cs} for g, cs in groups.items()],
                                                 byId={**cat["byId"], **by_id})))
            return st["val"]

    def source(ready, keys=None):
        return with_helpers(inner_src(ready, keys), set().union(*(need[k] for k in keys or [] if k in need)), name, hx)

    def wide(src):
        """For the fast copy: `src` with every helper worked out, so that no report has to (see mis_fast_copy)."""
        hs = set().union(*need.values())
        return with_helpers(src, hs, name, hx), hs, set()

    ex.copy_wide = wide
    ex.meta_fn, ex.source, ex._src_keys = meta, fast.noted(ex, source, inner_src, need), True
    ex.row_source = None   # a row needs the helper columns too: its FROM is source(ready, keys)
