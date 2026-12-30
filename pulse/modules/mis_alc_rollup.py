"""ALC-CO-MJ-REPORT and ALC-ST-ONE-REPORT (30-Dec-2026, Nikhil: Downloads\\ALLOCATION TEMPLATE, "these are allocation template"): the Excels CO-MJ TEMPLATE
(sheet 03-CO-MJ, one row per maj-cat of the company) and ST-ONE LINER TEMPLATE (sheet 01-ST-ONE-LINER, one row per store).

/mis/sf-explorer?t=pulse.alc_co_mj_report and ?t=pulse.alc_st_one_report - no such tables exist. Both add up PULSE.ALC_ST_MJ_LATEST with the helper columns of the
ST-MJ layout (mis_alc_template: the run grid's figures and the allocation masters), so the three layouts always agree. A maj-cat's MSA is taken once, not per store.
Only for CO-MJ:
    n    PULSE.ALC_MRST_CO_MJ_LATEST        GRT and 0032 stock of DH24 / DW01 with their option counts. Its MSA columns are NOT used: 0 in some sessions
    bk   SILVER.V_DC_BIN_STOCK_CLASS_SNAP, BRONZE.ET_STOCK_DATA    the same of DK04, which no nightly table has
    az   BRONZE.ARS_MSA_OP_CL_VAR_ART       assorted (A / NA) MSA left
CHECKED with the Excels' sample rows (MW_MUFFLER, LS_BODY_MOISTURIZER; HA10, HA11).
To undo: remove the rollup lines of mis_sf_table and the names in mis_fast_copy.VIRTUAL, and this file.
"""
import collections
import re

from . import mis_alc_co_art as coart
from . import mis_alc_template as alct

CO_MJ = "V2RETAIL.PULSE.ALC_CO_MJ_REPORT"   # the pages' keys, not tables
ST_ONE = "V2RETAIL.PULSE.ALC_ST_ONE_REPORT"
STMJ, MST = alct.STMJ, alct.MST
GRID_COLS = {"B_OP": "DK04_MSA_OP_Q", "B_OPO": "DK04_OP_OPT_CNT__50_PCS", "P_B4": None, "P_B7": "DK04_PTL_V07_Q", "P_B6": "DK04_PTL_V06_Q"}

# the PTL columns of the Excels, in their order. DC PEND-Q and PTL add up these only, as the Excels do: not DH24 V10, DW01 V05 and the other DK04 ones
PTL = ("DH24_V07 DH24_V18 DH24_V25 DW01_V06 DW01_V07 DW01_V18 DW01_V25 DH24_V09 DW01_V19 DW01_V09 DW01_V23 DW01_V24 DW01_V10 DH24_V06 DH24_V19 DH24_V23 DH24_V24 DH24_V05").split()


def _levels(pairs):
    return collections.OrderedDict((k, (lb, k, None)) for k, lb in pairs)


LEVELS = {
    CO_MJ: _levels((("ARS_SESSION", "ARS SESSION"), ("REPORT_DATE", "REPORT DATE"), ("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB DIV"), ("SSN", "SSN"),
                    ("MAJ_CAT", "MAJ-CAT"), ("MJ_STS", "MJ STS"), ("PUJA_MJ", "PUJA MJ"), ("SZ_APP", "MJ-SZ APPLICABLE"))),
    ST_ONE: _levels((("ARS_SESSION", "ARS SESSION"), ("REPORT_DATE", "REPORT DATE"), ("ST_CD", "ST-CD"), ("ST_STAT", "ST STAT"), ("ST_OP_DT", "ST OP DT"),
                     ("ST_NM", "ST-NM"), ("HUB", "HUB"), ("PUJA_ST", "PUJA ST"), ("SCHLD_ST", "SCHLD ST"), ("ALC_FREQ", "ALC FREQ")))}
GRAIN = {CO_MJ: ["ARS_SESSION", "MAJ_CAT"], ST_ONE: ["ARS_SESSION", "ST_CD"]}
_n = lambda h: f"NVL(ALH_{h}, 0)"   # noqa: E731
_FR = "ALH_STK / NULLIF(ALH_MBQ, 0)"
# what is not a plain sum of the ST-MJ rows: helper -> its aggregate over the rows of the maj-cat / the store
_BOTH = {"PTL": " + ".join(f"NVL(SUM(ALH_{h}), 0)" for h in ["V07", *("P_" + p for p in PTL)]), "COV": "AVG(ALH_COV)", "POM": "AVG(ALH_POM)"}
_AGG = {
    CO_MJ: {**{h: f"MAX(ALH_{h})" for h in ("MOF", "MOK", "OOF", "OOK", "MCF", "MCK", "MCB", "MCT", "OCF", "OCK", "OCB", "OCT", "B_OP", "B_OPO")},
            "OPTM": "MAX(ALH_OPT)", "SHOPM": "MAX(ALH_SHOP)", "SHOPC": "COUNT_IF(ALH_SHOP > 0)", "ALCC": "COUNT_IF(ALH_ALC > 0)",
            **{f"X_{t}": f"MAX(ALH_N_{t})" for t in ("RL", "WRL", "NL", "MIX")}, "X_ALL": f"MAX({' + '.join(_n('N_' + t) for t in ('RL', 'WRL', 'NL', 'MIX'))})",
            "SCHQ": "SUM(IFF(ALH_SCH IS NOT NULL, ALH_SHORT, 0))", "LT95": f"COUNT_IF({_FR} < 0.95)",
            **{k: v for s in ("OLD", "UPC") for k, v in ((s + "Q", f"SUM(IFF(ST_STAT = '{s}', ALH_SHORT, 0))"), (s + "C", f"COUNT_IF(ST_STAT = '{s}' AND ALH_SHORT > 50)"))}},
    ST_ONE: {"PTL": _BOTH["PTL"] + " + NVL(SUM(ALH_P_B7), 0) + NVL(SUM(ALH_P_B6), 0)", "LOWC": f"COUNT_IF({_FR} < 0.8 AND NVL(SSN, '') <> 'IN' AND ALH_DISP > 0)", "HIGHC": f"COUNT_IF({_FR} > 1.2 AND NVL(SSN, '') <> 'IN' AND ALH_DISP > 0)"}}
# helpers read from a join on the finished rows
_JOIN = {CO_MJ: {**{f"{d}_{k}": f"n.{c}" for (d, k), c in {("F", "GRT"): "C_DA", ("K", "GRT"): "C_DB", ("F", "GOP"): "C_DD", ("K", "GOP"): "C_DE",
                                                              ("F", "UNP"): "C_DF", ("K", "UNP"): "C_DG", ("F", "UOP"): "C_DI", ("K", "UOP"): "C_DJ"}.items()},
                 **{f"B_{k}": f"bk.{k}" for k in ("GRT", "GOP", "UNP", "UOP")}, **{f"{d}_AST": f"az.{d}" for d in "FKB"}},
         ST_ONE: {"INST": "fx.INST"}}
helpers = coart.helpers


def exprs(name):
    """{helper of a finished row CAH_*: how it is worked out}"""
    out = {"CAH_" + h: v for h, v in {**_BOTH, **_AGG[name], **_JOIN[name]}.items()}
    skip = {"K", "GF", "GK", "ACC"} | alct.TEXT | {h[4:] for h in out} | (alct.ONCE if name == ST_ONE else set())
    base = [h[4:] for h in alct.exprs(STMJ)] + ["P_B4", "P_B7", "P_B6"]
    out.update({"CAH_" + h: f"SUM(ALH_{h})" for h in base if h not in skip})
    return out


def from_sql(name, need, ex=None, sessions=coart.ALL_SESSIONS):
    ex, co = ex or exprs(name), name == CO_MJ
    of = f"IN ({sessions})"
    join = {h: ex[h] for h in need if h[4:] in _JOIN[name]}
    agg = {h: ex[h] for h in need if h not in join}
    hx = alct.exprs(STMJ)
    hx.update({"ALH_" + h: f"(TRY_TO_DOUBLE(g.{c}::VARCHAR))::FLOAT" if c else "(NULL)::FLOAT" for h, c in GRID_COLS.items()})
    text = {"PMJ"} if co else {"OPDT", "PST", "SCH", "FREQ"}
    inner = alct.with_helpers(f"(SELECT * FROM {STMJ} WHERE ARS_SESSION {of})", set(re.findall(r"\bALH_\w+", " ".join(agg.values()))) | {"ALH_" + h for h in text}, STMJ, hx)
    key = "MJ" if co else "ST_CD"
    own = ([("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB_DIV"), ("SSN", "SSN"), ("MJ_STS", "MJ_STAT"), ("PUJA_MJ", "ALH_PMJ")] if co else
           [("ST_STAT", "ST_STAT"), ("ST_OP_DT", "ALH_OPDT"), ("ST_NM", "ST_NM"), ("HUB", "HUB"), ("PUJA_ST", "ALH_PST"), ("SCHLD_ST", "ALH_SCH"), ("ALC_FREQ", "ALH_FREQ")])
    sql = (f"SELECT ARS_SESSION, MAX(REPORT_DATE) AS REPORT_DATE, {key} AS {GRAIN[name][1]}, {', '.join(f'MAX({c}) AS {n}' for n, c in own)}"
           + "".join(f", ({v})::FLOAT AS {h}" for h, v in sorted(agg.items())) + f" FROM {inner} GROUP BY ARS_SESSION, {key}")
    sel, uses = "".join(f", ({v})::FLOAT AS {h}" for h, v in sorted(join.items())), " ".join(join.values())
    on = lambda a: re.search(rf"\b{a}\.", uses)   # noqa: E731
    if not co:
        return (f"(SELECT b.*{sel} FROM ({sql}) b" + (f" LEFT JOIN (SELECT ST_CD, SUM(INSTALLED_GND) AS INST FROM {MST}ST_FIXTURE GROUP BY 1) fx ON fx.ST_CD = b.ST_CD" if on("fx") else "") + ")")
    out = f"SELECT b.*, p.SZ_APP{sel} FROM ({sql}) b LEFT JOIN (SELECT MAJ_CAT, MAX(SZ_APP) AS SZ_APP FROM {MST}SZ_APP GROUP BY 1) p ON p.MAJ_CAT = b.MAJ_CAT"
    if on("n"):
        out += (" LEFT JOIN (SELECT ARS_SESSION AS J_S, C_E AS J_M, " + ", ".join(f"MAX(TRY_TO_DOUBLE({c}::VARCHAR)) AS {c}" for c in ("C_DA", "C_DB", "C_DD", "C_DE", "C_DF", "C_DG", "C_DI", "C_DJ"))
                + f" FROM {alct.COMJ} WHERE ARS_SESSION {of} GROUP BY 1, 2) n ON n.J_S = b.ARS_SESSION AND n.J_M = b.MAJ_CAT")
    if on("bk"):
        ses = f"(SELECT ARS_SESSION AS S, MAX(REPORT_DATE)::DATE AS RD FROM {STMJ} WHERE ARS_SESSION {of} GROUP BY 1)"
        out += (" LEFT JOIN (SELECT S AS J_S, M AS J_M, SUM(G) AS GRT, COUNT_IF(G > 50) AS GOP, SUM(U) AS UNP, COUNT_IF(U > 50) AS UOP FROM (SELECT x.S, d.MAJ_CAT AS M, d.GEN_ART_NUMBER_TXT AS A,"
                " COALESCE(NULLIF(TRIM(d.NEW_COLOR_CODE), ''), TRIM(d.OLD_COLOR_CODE)) AS C, SUM(y.G) AS G, SUM(y.U) AS U FROM ("
                "SELECT SNAP_DATE AS DT, ARTICLE::VARCHAR AS V, QTY_TOTAL AS G, 0 AS U FROM V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS_SNAP WHERE WERKS = 'DK04' AND STK_STATUS = 'GRT STK'"
                f" AND SNAP_DATE IN (SELECT RD FROM {ses}) UNION ALL SELECT STOCK_DATE, LTRIM(MATNR, '0'), 0, LABST FROM V2RETAIL.BRONZE.ET_STOCK_DATA WHERE WERKS = 'DK04' AND LGORT = '0032'"
                f" AND STOCK_DATE IN (SELECT RD FROM {ses})) y JOIN {ses} x ON x.RD = y.DT JOIN V2RETAIL.GOLD.DIM_PRODUCT_V2 d ON LTRIM(d.MATNR, '0') = y.V GROUP BY 1, 2, 3, 4) GROUP BY 1, 2) bk"
                " ON bk.J_S = b.ARS_SESSION AND bk.J_M = b.MAJ_CAT")
    if on("az"):
        out += (" LEFT JOIN (SELECT SESSION_ID AS J_S, MAJ_CAT AS J_M, " + ", ".join(f"SUM(IFF(RDC = '{d}', TRY_TO_DOUBLE(REM_MSA_Q), 0)) AS {k}" for k, d in (("F", "DH24"), ("K", "DW01"), ("B", "DK04")))
                + f" FROM {coart.MSV} WHERE SESSION_ID {of} AND SZ IN ('A', 'NA') GROUP BY 1, 2) az ON az.J_S = b.ARS_SESSION AND az.J_M = b.MAJ_CAT")
    return f"({out})"


def _xl(i):
    return (_xl(i // 26 - 1) if i >= 26 else "") + chr(65 + i % 26)


def _no(xl):
    return sum((ord(c) - 64) * 26 ** i for i, c in enumerate(reversed(xl))) - 1


def columns(name):
    """[(Excel column, heading block, id, label, format, SQL, tip)] in the Excel's order; an id _d_<COL> is a level. Its empty / separator columns are left out."""
    out, co = [], name == CO_MJ

    def add(xl, block, cid, label, fmt, sql, tip):
        out.append((xl, block, cid if cid.startswith("_d_") else "CA_" + cid, label, fmt, sql, tip))

    def dim(xl, col, label, tip=""):
        add(xl, "", "_d_" + col, label, "", "", tip)

    def s(*hs):
        return " + ".join(f"NVL(SUM(CAH_{h}), 0)" for h in hs) if len(hs) > 1 else f"SUM(CAH_{hs[0]})"

    def q(xl, block, cid, label, h, tip, fmt="q"):
        add(xl, block, cid, label, fmt, s(h), tip)

    def top(xl, block, cid, label, h, tip):
        add(xl, block, cid, label, "q", f"MAX(CAH_{h})", tip + ", the highest of the stores")

    def none(xl, block, cid, label, why=""):
        add(xl, block, cid, label, "f", "CAST(NULL AS VARCHAR)", f"{label.replace(chr(10), ' ')} - no source yet (blank)" + (f": {why}" if why else ""))

    def pct(a, b="SUM(CAH_MBQ)", cap=False):
        v = f"100 * ({a}) / NULLIF({b}, 0)"
        return f"IFF({v} > 100, 100, {v})" if cap else v   # not LEAST: the fast copy leaves it to Snowflake, blanks count differently

    def flag(xl, cid, label, sql, tip, block="GAPS"):
        add(xl, block, cid, label, "f", f"IFF(COUNT(*) = 1, {sql}, NULL)", tip + "\nblank on a total")

    def avg(h):
        return f"SUM(CAH_{h}) / NULLIF(COUNT(CAH_{h}), 0)"

    mst = "\nsource: allocation masters (BRONZE.ALC_GAP_MST_{})"
    bef = "NVL(SUM(CAH_STK), 0) - NVL(SUM(CAH_ALC), 0)"
    act = s("S1", "S2", "S4", "S6", "S17")
    pnd = "NVL(SUM(CAH_PEND), 0) - NVL(SUM(CAH_ALC), 0)"
    hold = (("O", "OP\nHOLD-Q", "hold qty at the opening"), ("A", "TD-ALC\nFROM\nHOLD_Q", "allocated from hold today"), ("C", "TD-HOLD\nCONSUMED", "hold consumed today"),
            ("H", "TD-HOLD\nALC-Q", "put on hold for the store by the run"), ("N", "HOLD\nADDED\nTODAY", "hold added today"), ("R", "REM\nHOLD\nMSA-Q", "hold left at the close"))

    def stock(at, ptl):
        """TTL-ST-STK-BREAKUP, the same in both Excels from 0001 to TTL ST-STK-Q; `at` = the column of 0001, `ptl` = the PTL columns in the Excel's order."""
        b, i = "TTL-ST-STK-BREAKUP", _no(at)
        for k, h in enumerate(("S1", "S2", "S4", "S6", "S17")):
            lb = f"{int(h[1:]):04d}"
            q(_xl(i + k), b, h, lb + "\nACT\nSTK", h, f"SUM(store stock in {lb})")
        q(_xl(i + 5), b + " / INTRA-Q", "INTRA", "INTRA", "INTRA", "SUM(stock in transit to the store)")
        q(_xl(i + 6), b + " / INTRA-Q", "HINT", "HUB\nINT", "HINT", "SUM(stock in transit through the hub)")
        for k, (h, lb, w) in enumerate((("PRH", "HUB", "the hub"), ("PRF", "FRK\n(DH24)", "DH24"), ("PRK", "KOL\n(DW01)", "DW01"))):
            q(_xl(i + 7 + k), b + " / PRD-Q", h, lb, h, f"SUM(PRD qty of {w})")
        q(_xl(i + 10), b + (" / PICK-PND-Q"), "PICK", "TTL", "PICK", "SUM(pick pending qty) = STO pending of the run grid"
          + ("\nthe Excel splits it by DC; the run gives it for all DCs together" if co else ""))
        none(_xl(i + 12), b, "V06", "V06"); q(_xl(i + 13), b, "V07", "V07", "V07", "SUM(store stock in V07)")
        q(_xl(i + 14), b, "PEND", "PND-DO\nINCLUDING\nCURRENT-ALC", "PEND", "SUM(pending DO, the current allocation included)")
        for k, p in enumerate(ptl):
            dc, v = p.split("_")
            h = {"DK04_V04": "P_B4", "DK04_V07": "P_B7", "DK04_V06": "P_B6"}.get(p, "P_" + p)
            if h == "P_B4":
                none(_xl(i + 15 + k), b, "P_" + p, f"{dc}\nPTL\n{v}", "the run has no DK04 PTL qty in V04")
            else:
                q(_xl(i + 15 + k), b, "P_" + p, f"{dc}\nPTL\n{v}", h, f"SUM({dc} PTL qty in {v})")
        j = i + 15 + len(ptl) + 1
        add(_xl(j), b, "PNDO", "PND\nDO-Q", "q", pnd, "PND-DO INCLUDING CURRENT-ALC - TTL ALC-Q")
        add(_xl(j + 1), b, "DCP", "DC\nPEND-Q", "q", f"{pnd} + {s('PTL', 'PICK', 'PRF', 'PRK')}", "PND DO-Q + V07 + the PTL columns shown + PICK-PND-Q + PRD-Q of DH24 and DW01")
        q(_xl(j + 2), b, "STKT", "TTL\nST-STK-Q\n(AFT ALC)", "STK", "SUM(all store stock after the allocation)")

    if co:
        _co_mj(add, dim, s, q, top, none, pct, flag, mst, bef, act, hold, stock)
    else:
        _st_one(add, dim, s, q, none, pct, flag, avg, mst, bef, act, pnd, hold, stock)
    return sorted(out, key=lambda c: (len(c[0]), c[0]))


def _co_mj(add, dim, s, q, top, none, pct, flag, mst, bef, act, hold, stock):
    b = "PRODUCT-HIERARCHY"
    for xl, col, lb in (("A", "SEG", "SEG"), ("B", "DIV", "DIV"), ("C", "SUB_DIV", "SUB\nDIV"), ("D", "SSN", "SSN"), ("E", "MAJ_CAT", "MAJ-CAT"), ("F", "MJ_STS", "MJ\nSTS"), ("G", "PUJA_MJ", "PUJA\nMJ")):
        dim(xl, col, lb)
    dim("H", "SZ_APP", "MJ-SZ\nAPPLI\nCABLE")
    q("J", "", "BGND", "BGT\nGND", "BGND", "SUM(budget gondolas)" + mst.format("BGT_DISP"), "x"); q("K", "", "AGND", "ALC\nGND", "AGND", "SUM(allocation gondolas)" + mst.format("ALC_GND"), "x")
    add("L", "", "L7PD", "L-7D\nPD-Q", "x", "SUM(CAH_L7) / 7", "Last 7 days' sale used by the run / 7"); q("M", "", "PDB", "PD SALE\nBGT-Q", "PDB", "SUM(budgeted sale qty a day)", "x")
    stock("O", PTL)
    q("BA", "", "BDISP", "BGT\nDISP-Q", "BDISP", "SUM(budget display qty)" + mst.format("BGT_DISP")); q("BB", "", "DISP", "ALC\nDISP-Q", "DISP", "SUM(allocation display qty)")
    none("BC", "", "BMBQ", "BGT\n(MBQ)\nST-TTL"); q("BD", "", "MBQ", "ST-MJ\nALC-MBQ", "MBQ", "SUM(MBQ of the run)")
    add("BE", "", "BEF", "BEFORE\nST-TTL\nSTK-Q", "q", bef, "Stock after the allocation - TTL ALC-Q"); add("BF", "", "FRB", "BEFORE\nST-MJ\nFILLRATE%", "p", pct(bef), "Stock before the allocation / ALC MBQ")
    none("BG", "", "NA", "NA")
    q("BH", "", "AF", "DH24\nALC-Q", "AF", "SUM(allocated from DH24)"); q("BI", "", "AK", "DW01\nALC-Q", "AK", "SUM(allocated from DW01)"); q("BJ", "", "ALC", "TTL\nALC-Q", "ALC", "SUM(allocated qty)")
    q("BK", "", "AFT", "AFTER\nST-TTL\nSTK-Q", "STK", "SUM(store stock after the allocation)")
    q("BL", "", "WOX", "AFTER\nST-TTL\nSTK-Q W/O\nEXCESS", "WOX", "SUM(stock after the allocation, not more than the ALC MBQ of each store)")
    for xl, (h, lb, tip) in zip(("BM", "BN", "BO", "BP", "BQ", "BR"), hold):
        q(xl, "HOLD ALC-DETAILS", "HT_" + h, lb, "HT_" + h, f"SUM({tip})")
    add("BS", "", "FRA", "FILL\nRATE%\n(AFT-ALC)", "p", pct("SUM(CAH_WOX)"), "AFTER ST-TTL STK-Q W/O EXCESS / ST-MJ ALC-MBQ, as the Excel has it")
    add("BT", "", "FRW", "CO-MJ\nFR%\nW/O\nINTRA", "p", pct(act), "(0001 + 0002 + 0004 + 0006 + 0017 stock) / ST-MJ ALC-MBQ")
    q("BU", "", "SCHQ", "SCHLD\nST\nSHORT", "SCHQ", "Short after the allocation of the stores scheduled on the weekday of the session\nthe Excel shows all stores here: its test <>0 is also true for an empty cell" + mst.format("SCHEDULE"))
    q("BV", "", "SHORT", "SHORT\nAFTER\nALC\nMBQ WISE", "SHORT", "SUM(ALC MBQ - stock after the allocation, 0 when it is more), store by store")
    q("BW", "", "SHBD", "SHORT\nAFTER\nALC\nBGT DISP", "SHBD", "SUM(BGT DISP-Q - stock after the allocation, 0 when it is more), store by store" + mst.format("BGT_DISP"))
    for (x1, x2), h, lb in ((("BX", "BY"), "OLD", "OLD"), (("BZ", "CA"), "UPC", "UPC")):
        q(x1, "", h + "Q", lb + " ST\nSHORT\nAFT ALC", h + "Q", f"SHORT AFTER ALC MBQ WISE of the {lb} stores"); q(x2, "", h + "C", "ST\nCOUNT", h + "C", f"{lb} stores short by more than 50 pieces")
    q("CB", "", "LT95", "ST-SH-\nCNT\n<95%", "LT95", "Stores with a fill rate below 95% after the allocation")
    q("CC", "", "EXC", "EXCESS\nAFTER\nALC", "EXC", "SUM(stock after the allocation above 110% of the ALC MBQ), store by store"); q("CD", "", "EXA", "EXCESS\nALC-Q\n(110%)", "EXA", "SUM(the part of TTL ALC-Q above 110% of the ALC MBQ)")
    sap = "the run and the nightly tables have no GRT allocation / SAP GRT stock"
    none("CE", "", "GRA", "GRT\nALC\nQTY", sap)
    b = "OPT-COUNT DETAILS (AFT ALC)"
    top("CF", b, "OPTM", "MAX-BGT\nOPT CNT", "OPTM", "Options the display takes")
    for xl, h, lb in (("CG", "RL", "RL-\nART CNT"), ("CH", "WRL", "WRL-\nART CNT"), ("CI", "NL", "NL-\nART CNT"), ("CJ", "MIX", "MIX\nOPT CNT")):
        top(xl, b, "X_" + h, lb, "X_" + h, f"Options of type {h} (blank in the Excel)")
    top("CK", b, "X_ALL", "TTL-ACT\nOPT CNT", "X_ALL", "RL + WRL + NL + MIX options (blank in the Excel)"); top("CL", b, "SHOPM", "SHORT\nOPT", "SHOPM", "Short after the allocation / MBQ per option, whole options")
    none("CM", b, "RLC", "RL ALC\nCNT", "the run has no count of allocated options"); none("CN", b, "NLC", "NL ALC\nCNT", "the run has no count of allocated options")
    q("CO", "", "SHOPC", "OPT SH\nST-\nCOUNT", "SHOPC", "Stores short by an option or more")
    for (x1, x2, x3), dc, h, o in ((("CQ", "CR", "CS"), "DH24", "MOF", "OOF"), (("CT", "CU", "CV"), "DW01", "MOK", "OOK"), (("CW", "CX", "CY"), "DK04", "B_OP", "B_OPO")):
        b = dc + "-OP-MSA"
        q(x1, b, h, "EXTRA\nMSA-Q", h, "Opening MSA stock of the maj-cat"); none(x2, b, h + "_H", "HOLD\nMSA-Q"); q(x3, b, o, "OPT", o, "Options with 50 pieces or more at the opening")
    q("CZ", "", "HALL", "ALL-ST\nHOLD\nALC-Q", "HT_H", "SUM(put on hold by the run)")
    for (x1, x2, x3), dc, d in ((("DA", "DB", "DC"), "DH24", "F"), (("DD", "DE", "DF"), "DW01", "K"), (("DG", "DH", "DI"), "DK04", "B")):
        b = dc + "-REM-MSA"
        q(x1, b, "MC" + d, "EXTRA\nMSA-Q", "MC" + d, "MSA stock of the maj-cat left after the allocation"); none(x2, b, f"MC{d}_H", "HOLD\nMSA-Q"); q(x3, b, "OC" + d, "OPT", "OC" + d, "Options with 50 pieces or more left")
    rem = "NVL(SUM(CAH_MCT), 0)"
    add("DJ", "", "MCT", "TTL\nMSA", "q", rem, "MSA stock of the maj-cat left in all DCs after the allocation"); add("DK", "", "OCT", "TTL\nOPT\nCOUNT", "q", s("OCT"), "Options with 50 pieces or more left in all DCs")
    for (x1, x2, x3, x4, x5), dc, d in ((("DL", "DO", "DV", "DY", "EC"), "DH24", "F"), (("DM", "DP", "DW", "DZ", "ED"), "DW01", "K"), (("DN", "DQ", "DX", "EA", "EE"), "DK04", "B")):
        q(x1, "ASR SZ MSA-Q", d + "_AST", dc, d + "_AST", f"SUM(MSA stock of {dc} left in the sizes A and NA)\nsource: ARS_MSA_OP_CL_VAR_ART")
        q(x2, "PROC GRT STK", d + "_GRT", dc, d + "_GRT", f"SUM(processed GRT stock in {dc})" + ("\nkept for the last sessions only: older ones show 0" if d == "B" else "")); q(x3, "GRT OPT COUNT", d + "_GOP", dc, d + "_GOP", f"Article colours with more than 50 pieces of processed GRT in {dc}")
        q(x4, "UN-PROC GRT (0032)", d + "_UNP", dc, d + "_UNP", f"SUM(stock in 0032 of {dc})"); q(x5, "UN-PROC GRT OPT COUNT", d + "_UOP", dc, d + "_UOP", f"Article colours with more than 50 pieces in 0032 of {dc}")
    add("DR", "PROC GRT STK", "GRT", "TTL", "q", s("F_GRT", "K_GRT"), "DH24 + DW01, without DK04 as in the Excel")
    none("DS", "PROC GRT STK", "GRTS", "TTL\n(SAP)", sap); none("DT", "", "GRTD", "DIFF\nMRDC\nVS SAP", sap); none("DU", "", "GRTR", "AFTER\nGRT ALC\nSTK", sap)
    unp = s("F_UNP", "K_UNP")
    add("EB", "UN-PROC GRT (0032)", "UNP", "TTL", "q", unp, "DH24 + DW01, without DK04 as in the Excel")
    aft = "IFF(SUM(CAH_STK) > 0, SUM(CAH_STK), 0)"
    add("EG", "", "CT_S", "ST\nCONT%", "p", f"100 * {aft} / NULLIF({aft} + {rem}, 0)", "Stock after the allocation / (it + TTL MSA)"); add("EH", "", "CT_M", "REM MSA\nCONT%", "p", f"100 * ({rem}) / NULLIF({aft} + {rem}, 0)", "TTL MSA / (stock after the allocation + it)")
    sh, alc = "NVL(SUM(CAH_SHORT), 0)", "NVL(SUM(CAH_ALC), 0)"
    flag("EI", "G_ZERO", "ZERO\nALC", f"IFF({rem} > 0 AND {sh} > 0 AND {alc} = 0, 'ZERO ALLOC', 'NA')", "ZERO ALLOC = MSA left and stores short, but nothing allocated")
    flag("EJ", "G_LOW", "CO SHORT\nVS LOW OR\nZERO MSA", f"CASE WHEN MAX(SEG) = 'APP' AND {sh} > 3000 AND {rem} < 2000 THEN 'SHORT DUE TO MSA' WHEN MAX(SEG) = 'GM' AND {sh} > 3000 AND {rem} < 3000 THEN 'LOW MSA' ELSE 'OK' END",
         "Short > 3000 and TTL MSA < 2000 (APP) / < 3000 (GM)")
    flag("EK", "G_OPT", "CO SHORT\nVS OPT-\nSHORT", "IFF(MAX(CAH_SHOPC) > 10 AND MAX(CAH_OPTM) > 1, 'OPTION SHORT', 'OK')", "OPTION SHORT = more than 10 stores short by an option")
    flag("EL", "G_MAN", "MSA VS\nCO-SHORT", f"IFF({rem} > 1000 AND {sh} > 1000, 'MANUAL REVIEW', 'NA')", "MANUAL REVIEW = TTL MSA > 1000 and short > 1000")
    flag("EM", "G_ZCO", "MSA VS\nZERO ALC\nCO-SHORT", f"IFF(NVL(SUM(CAH_DISP), 0) > 0 AND {rem} > 1000 AND {alc} = 0, 'GAP', 'OKAY')", "GAP = a display, TTL MSA > 1000 and nothing allocated")
    pri = "'NEED PRIORITY OF THESE MAJ-CAT-BINS IN GRT', 'OKAY'"
    flag("EN", "G_GRT", "PROC-GRT\nSTK VS\nCO-SHORT", f"IFF({sh} > 1000 AND {s('F_GRT', 'K_GRT')} > 1000, {pri})", "Short > 1000 and processed GRT > 1000")
    flag("EO", "G_UNP", "UN-PROC GRT\nSTK VS\nCO-SHORT", f"IFF({sh} > 1000 AND {unp} > 1000, {pri})", "Short > 1000 and unprocessed GRT > 1000")
    for xl, cid, lb in (("EP", "G_H1", "HOLD\nMSA GAP"), ("EQ", "G_H2", "HOLD VS\nTTL-MSA\nCONTB%"), ("ER", "G_H3", "HOLD\nGAP")):
        none(xl, "GAPS", cid, lb)
    flag("ES", "G_DISP", "DISP\nZERO", "IFF(MAX(MJ_STS) IN ('ACT', 'T-ACT') AND NVL(SUM(CAH_BDISP), 0) = 0, 'BGT DISP IS ZERO', 'OK')", "An ACT / T-ACT maj-cat without a budget display")
    flag("ET", "G_LMSA", "LOW\nMSA", f"IFF({sh} > 500 AND {rem} < 500, 'LOW MSA', 'OK')", "Short > 500 and TTL MSA < 500")
    q("EV", "", "ALCC", "ALC-\nST-CNT", "ALCC", "Stores that got an allocation (blank in the Excel)"); none("EW", "", "PGM", "PRO GRT\nMSA-Q")


def _st_one(add, dim, s, q, none, pct, flag, avg, mst, bef, act, pnd, hold, stock):
    dim("A", "ST_CD", "ST-CD"); dim("B", "ST_STAT", "ST\nSTAT"); dim("C", "ST_OP_DT", "ST\nOP\nDT"); dim("D", "ST_NM", "ST-NM")
    dim("N", "PUJA_ST", "PUJA\nST"); dim("O", "SCHLD_ST", "SCHLD\nST"); dim("P", "ALC_FREQ", "ALC\nFREQ")
    q("R", "", "BGND", "BGT\nGND", "BGND", "SUM(budget gondolas)" + mst.format("BGT_DISP"), "x"); q("S", "", "AGND", "ALC\nGND", "AGND", "SUM(allocation gondolas)" + mst.format("ALC_GND"), "x")
    q("T", "", "INST", "INSTALL\nGND", "INST", "Installed gondolas" + mst.format("ST_FIXTURE"), "x")
    diff = "SUM(IFF(CAH_INST <> 0 AND CAH_AGND <> 0, CAH_INST - CAH_AGND, NULL))"
    add("U", "", "INTV", "INT VS\nALC\nGND", "x", diff, "INSTALL GND - ALC GND; blank when a store has none of one")
    q("V", "SALE-Q", "L7", "L-7D", "L7", "SUM(last 7 days' sale used by the run)", "x"); add("W", "SALE-Q", "L7PD", "L-7D\nPD", "x", "SUM(CAH_L7) / 7", "L-7D / 7")
    q("X", "SALE-Q", "PDB", "PD SALE\nBGT-Q", "PDB", "SUM(budgeted sale qty a day)", "x")
    stock("Z", [*PTL, "DK04_V04", "DK04_V07", "DK04_V06"])
    q("BO", "", "BDISP", "BGT\nDISP-Q", "BDISP", "SUM(budget display qty)" + mst.format("BGT_DISP")); q("BP", "", "DISP", "ALC\nDISP-Q", "DISP", "SUM(allocation display qty)")
    add("BQ", "", "COV", "ALC\nCOVER\nDAYS", "q", avg("COV"), "Allocation cover days, average of the maj-cats"); none("BU", "", "BMBQ", "BGT\n(MBQ)\nST-TTL"); q("BV", "", "MBQ", "(MBQ)\nST-TTL", "MBQ", "SUM(MBQ of the run)")
    add("BW", "", "STR", "STR\n(TTL-ST-STK\nBEF-ALC)", "q", f"7 * ({bef}) / NULLIF(SUM(CAH_L7), 0)", "Stock before the allocation / (L-7D sale / 7), in days\nthe Excel adds up the STR of all maj-cats (493690), which is not a number of days")
    q("BX", "", "ARTX", "ART-EXCESS\nST-STK-Q NOT\nCONSIDERED\nIN ALC", "ARTX", "SUM(article excess stock not considered in the allocation)")
    add("BY", "", "BEF", "ST-TTL\nSTK-Q\n(BEFORE)", "q", bef, "Stock after the allocation - TTL ALC-Q"); add("BZ", "", "FRB", "ST-MJ\nFR%\n(BEFORE)", "p", pct(bef), "Stock before the allocation / MBQ")
    q("CA", "", "REQ", "ST-MJ\nREQ\n(BEFORE)", "REQ", "SUM(MBQ - stock before the allocation, 0 when it is more), maj-cat by maj-cat")
    q("CB", "", "AF", "DH24\nALC-Q", "AF", "SUM(allocated from DH24)"); q("CC", "", "AK", "DW01\nALC-Q", "AK", "SUM(allocated from DW01)"); q("CD", "", "ALC", "TTL\nALC-Q", "ALC", "SUM(allocated qty)")
    q("CE", "", "AFT", "ST-TTL\nSTK-Q\n(AFT ALC)", "STK", "SUM(store stock after the allocation)")
    for dc, d, at in (("DH24", "F", "CF"), ("DW01", "K", "CL"), ("TTL", "T", "CR")):
        for i, (h, lb, tip) in enumerate(hold):
            xl, b = _xl(_no(at) + i), dc + "- HOLD ALC-DETAILS"
            if h in "AH" and d != "T":
                none(xl, b, f"H{d}_{h}", lb, "the run gives it for all DCs together only")
            else:
                q(xl, b, f"H{d}_{h}", lb, f"H{d}_{h}", f"SUM({tip})")
    add("CX", "", "FRA", "FILL\nRATE%\n(AFT-ALC)", "p", pct("SUM(CAH_STK)"), "Stock after the allocation / MBQ"); add("CY", "", "FRW", "ST FR%\nW/O\nINTRA", "p", pct(act), "(0001 + 0002 + 0004 + 0006 + 0017 stock) / MBQ")
    add("CZ", "", "WART", "ST-STK\nW/O ART\nEXCESS\nSTK", "q", "NVL(SUM(CAH_STK), 0) - NVL(SUM(CAH_ARTX), 0)", "Stock after the allocation - article excess")
    q("DA", "", "WOX", "ST-STK\nW/O\nEXCESS\nSTK", "WOX", "SUM(stock after the allocation, not more than the MBQ of each maj-cat)"); add("DB", "", "FRX", "FR%\nW/O\nEXCESS\nSTK", "p", pct("SUM(CAH_WOX)"), "ST-STK W/O EXCESS STK / MBQ")
    none("DC", "", "OAG", "OVER\nAGING\nSTK-Q")
    q("DD", "SHORT-Q", "SHORT", "AFTER\nALC", "SHORT", "SUM(MBQ - stock after the allocation, 0 when it is more), maj-cat by maj-cat")
    q("DE", "SHORT-Q", "SHBD", "AFTER\nALC-BGT\nDISP", "SHBD", "SUM(BGT DISP-Q - stock after the allocation, 0 when it is more), maj-cat by maj-cat" + mst.format("BGT_DISP"))
    q("DF", "EXCESS Q", "EXC0", "AFTER\nALC", "EXC0", "SUM(stock after the allocation above the MBQ)"); q("DG", "", "EXA", "EXCESS\nALC-Q\n(110%)", "EXA", "SUM(the part of TTL ALC-Q above 110% of the MBQ)")
    q("DH", "", "LOWC", "LOW\nFR% MJ-\nCOUNT", "LOWC", "Maj-cats with a display (without season IN) and a fill rate below 80%"); q("DI", "", "HIGHC", "HIGH\nFR% MJ-\nCOUNT", "HIGHC", "The same with a fill rate above 120%")
    b = "OPT-COUNT DETAILS (AFT ALC)"
    add("DJ", b, "POM", "PER\nOPT\nMBQ", "q", avg("POM"), "MBQ per option, average of the maj-cats"); q("DK", b, "OPT", "BGT\nOPT\nCNT", "OPT", "SUM(options the display takes)")
    for xl, h, lb in (("DL", "RL", "RL-\nART\nCNT"), ("DM", "WRL", "WRL-\nART\nCNT"), ("DN", "NL", "NL-\nART\nCNT"), ("DO", "MIX", "MIX\nOPT\nCNT")):
        q(xl, b, "N_" + h, lb, "N_" + h, f"SUM(options of type {h})")
    add("DP", b, "N_TTL", "TTL-ACT\nOPT\nCNT", "q", s("N_RL", "N_WRL", "N_NL", "N_MIX"), "RL + WRL + NL + MIX options"); q("DQ", b, "SHOP", "SHORT\nOPT", "SHOP", "SUM(short after the allocation / MBQ per option, whole options)")
    cnt = "the run has no count of allocated options"
    none("DR", b, "RLC", "RL\nALC\nCNT", cnt); q("DS", b, "Q_RL", "RL\nALC\nQTY", "Q_RL", "SUM(allocated qty of RL options)"); none("DT", b, "RLV", "RL-VAR\nSHORT\nBTM-UP-Q")
    none("DU", b, "NLC", "NL\nALC\nCNT", cnt); q("DV", b, "Q_NL", "NL\nALC\nQTY", "Q_NL", "SUM(allocated qty of NL options)"); q("DW", b, "N_UNQ", "UN-LISTED\nOPT\nCNT", "N_UNQ", "SUM(options not listed)")
    why = "MSA stock belongs to the DC and the maj-cat, not to a store (blank in the Excel too)"
    for xl, b, cid, lb in (("DY", "OP-MSA", "M1", "V02\n(W/O\nHOLD)"), ("DZ", "OP-MSA", "M2", "OPT\nCOUNT"), ("EA", "OP-MSA", "M3", "HOLD\nMSA-Q"), ("EC", "REM-MSA", "M4", "REM\nMSA-Q"), ("ED", "REM-MSA", "M5", "OPT"), ("EE", "REM-MSA", "M6", "HOLD\nMSA-Q")):
        none(xl, b, cid, lb, why)
    q("EB", "", "HALL", "ALL-ST\nHOLD\nALC-Q", "HT_H", "SUM(put on hold for the store by the run)")
    for xl, cid, lb in (("EG", "AG1", "0-90"), ("EH", "AG2", "91-180"), ("EI", "AG3", "181-360"), ("EJ", "AG4", "360\nABOVE")):
        none(xl, "0001-AGING-STK-QTY", cid, lb)
    flag("EK", "G_INT", "INT VS\nALC\nGND", f"IFF({diff} IS NULL, 'INSTALLED/ALC-FIX-NOT-GIVEN', IFF(ABS({diff}) > 5, 'GAP', 'OK'))", "GAP = installed and allocation gondolas differ by more than 5")
    fr = "SUM(CAH_STK) / NULLIF(SUM(CAH_MBQ), 0)"   # CHR(37): a bare percent sign would be read as a query parameter
    for xl, st in (("EL", "UPC"), ("EM", "OLD")):
        flag(xl, "G_" + st, st + "-ST\nFR%", f"IFF(MAX(ST_STAT) = '{st}', CASE WHEN {fr} < 0.9 THEN 'LOW-FR' || CHR(37) WHEN {fr} > 1.1 THEN 'HIGH-FR' || CHR(37) ELSE 'OK' END, 'NA')", f"Of the {st} stores: fill rate below 90% / above 110% after the allocation")
    dsp, alc = "NVL(SUM(CAH_DISP), 0)", "NVL(SUM(CAH_ALC), 0)"
    flag("EN", "G_D0", "DISP=0\n&\nALC DONE", f"IFF({dsp} = 0 AND {alc} > 0, 'GAP', 'OKAY')", "Allocated without a display"); flag("EO", "G_DN", "DISP GIVEN\n&\nALC NOT\nDONE", f"IFF({dsp} > 0 AND {alc} = 0, 'GAP', 'OKAY')", "A display and nothing allocated")
    b, run = "ALL-LOC WISE SUMMARY", ["S1", "S2", "S4", "S6"]
    cap = "; not more than 100%, as in the Excel"
    q("EV", b, "Z_MBQ", "ALC MBQ", "MBQ", "SUM(MBQ of the run)"); add("EW", b, "Z_STK", "TTL ST STK\n(1,2,6)", "q", s(*run), "0001 + 0002 + 0004 + 0006 stock: the Excel's figures have 0004 in too")
    add("EX", b, "Z_F0", "FILLRATE%", "p", pct(s(*run), cap=True), "TTL ST STK / ALC MBQ" + cap)
    for (x1, x2), cid, lb, hs, tip in ((("EY", "EZ"), "INT", "INTRA", ["INTRA", "HINT"], "INTRA + HUB INT"), (("FA", "FB"), "PTL", "PTL", ["PTL"], "V07 + the PTL columns shown"),
                                       (("FC", "FD"), "PRD", "PRD", ["PRH", "PRF", "PRK"], "PRD-Q of the hub, DH24 and DW01"), (("FE", "FF"), "PICK", "PICK-PENDING", ["PICK"], "PICK-PND-Q TTL")):
        run += hs
        add(x1, b, "Z_" + cid, lb, "q", s(*hs), tip); add(x2, b, "Z_F" + cid, "FILLRATE%", "p", pct(s(*run), cap=True), f"(TTL ST STK and all columns up to {lb}) / ALC MBQ" + cap)
    add("FG", b, "Z_PND", "PEND\nALC", "q", pnd, "PND DO-Q"); add("FH", b, "Z_FPND", "FILLRATE%", "p", pct(f"{s(*run)} + {pnd}", cap=True), "(TTL ST STK and all columns up to PEND ALC) / ALC MBQ" + cap)


NOTES = {CO_MJ: ["One row per maj-cat of the company: the ST-MJ rows of all stores added up, the MSA of a maj-cat taken once.",
                 "BGT GND, ALC GND, BGT DISP-Q, SCHLD ST SHORT and MJ-SZ APPLICABLE come from the allocation masters, which are loaded by hand."],
         ST_ONE: ["One row per store: its ST-MJ rows of all maj-cats added up.",
                  "BGT GND, ALC GND, INSTALL GND, BGT DISP-Q, SCHLD ST, PUJA ST, ALC FREQ and ST OP DT come from the allocation masters, which are loaded by hand."]}


class _Report:
    """What mis_sf_table.STACKED asks of a report's module."""

    def __init__(self, name):
        self.NAME = name

    def build(self, read, connect, _safe, prefix, cfg_table):
        name, co = self.NAME, self.NAME == CO_MJ
        hx = exprs(name)
        return coart.make(read, connect, prefix, cfg_table, name, columns(name), hx, lambda need, ex=None, sessions=coart.ALL_SESSIONS: from_sql(name, need, ex or hx, sessions),
                          LEVELS[name], GRAIN[name], [STMJ, alct.GRID, coart.SHEET] + ([alct.COMJ, coart.MSV] if co else []), NOTES[name],
                          "PULSE.ALC_ST_MJ_LATEST and PULSE.ALC_ARS_RUN_GRID, " + ("by maj-cat" if co else "by store"), block="CO-MJ" if co else "ST-ONE",
                          drill=["SEG", "DIV", "SUB_DIV", "MAJ_CAT"] if co else ["HUB", "ST_STAT", "ST_CD"],
                          search=["MAJ_CAT", "SEG", "DIV", "SUB_DIV"] if co else ["ST_CD", "ST_NM", "HUB"])


REPORTS = [_Report(CO_MJ), _Report(ST_ONE)]
