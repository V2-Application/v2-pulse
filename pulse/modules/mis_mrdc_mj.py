"""The "MR-DC-MJ" layout on the report of the Snowflake table REPORTING.T_DC_MJ (24-Dec-2026, Nikhil: "this is my DC-MJ level report
format - use this layout, column sequence, grouping"; Excel MR-DC-MJ-2026-12-23.xlsx, sheet Sheet1, columns A - QX).

columns() lists the Excel's columns in its order with their heading block, ids MD_*. Every SQL is an aggregate, right on a row, a sub
total and the total, with the Excel's own row and total formulas. A column with no source is empty (tip "no source yet"): nothing is estimated.
CHECKED against the Excel's sample row (MW_JKT_FS, 23-Dec) on the DC stock snapshot of that day: FRK = DH24, KOL = DW01, BGLR = DK04,
MSA V02 = the F1 bins, PRO GRT = the G1 bins; GRT (G03) and GRT (G01) are the location's stock of the whole company.
What T_DC_MJ does not have is joined, only for a query that shows a column needing it (helpers MDH_*):
    st  REPORTING.T_ST_MJ            model and allocation gondolas; short / excess and its number of stores, worked out per store
    sc  PULSE.STMJ_SCM_X             MAJ STA (MJ STAT of the allocation)
    pp  PULSE.V_PLN_VAR_PO_PR_PO_MJ  INT-PR, pending PO and GRC TD / MTD by calendar month (the PR-PO report's source)
    ap  the approved Auto Sale purchase plan: A-PR (as the PR-PO report's AUTO-PR-Q)
The plan is kept by maj-cat: a maj-cat on several rows (sub-divisions of NT) has it on one row, so totals count it once.
T_DC_MJ_RNG_SEG, _FAB_MVGR_01, _FAB_MVGR_02, _SZ, _CLR, _FIT, _WEAVE_01, _WEAVE_02 and _MERGE_VND (24-Dec-2026, Nikhil: "do with this report as well") have the same layout by maj-cat x range segment / fabric / size / colour / fit / weave / vendor (FINE). Budget, auto sale,
stock and sale are its own columns, short / excess is by store x segment (ST_FINE), PO / GRC MTD come from the PR-PO ALL GRID
view. What exists by maj-cat only is split over its rows (_splits, _pp_fine) and says so in its tip; the parts add up to the maj-cat.
Only these tables' explorers are changed (mis_sf_table._build). To undo: remove the two mrdc lines there and this file.
"""
import calendar
import re
import threading

from . import mis_fast_copy as fast
from . import mis_mrst_scm as scm
from . import mis_mrst_scm_tstmj as mrst

NAME = "V2RETAIL.REPORTING.T_DC_MJ"
T_PP = "V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ"
T_PG = "V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_GRID"
KEYS = ("MAJ_CAT", "SUB_DIV", "DIV", "SEG")
# the tables finer than maj-cat: (their extra key, its word, the tag in the B_ budget columns, in the I_ auto columns, the GRID TYPE of the PR-PO grid);
# tags None = the table has no budget and no auto sale by its key: the maj-cat's are split by the MTD sale qty (as mis_mrst_scm_tstmj does for MRP);
# GRID TYPE None = the PR-PO grid does not have the key: the whole plan is the maj-cat's, split the same way
FINE = {NAME + "_RNG_SEG": ("REG_SEG", "range segment", "RNG_SEG", "SEG", "REG SEG"),
        NAME + "_FAB_MVGR_01": ("M_FAB_MAIN_MVGR_1", "fabric", "MVGR1", "YRN", "FAB-MVGR-1"),
        NAME + "_FAB_MVGR_02": ("M_FAB_MAIN_MVGR_2", "fabric (MVGR-2)", "MVGR2", "WVE", "FAB-MVGR-2"),
        NAME + "_SZ": ("NEW_SIZE_DESC", "size", "SZ", "SZ", "SIZE"),
        NAME + "_CLR": ("NEW_COLOR_CODE", "colour", "CLR", "CLR", "COLOR"),
        NAME + "_FIT": ("M_FIT", "fit", "FIT", "FIT", "FIT"),
        NAME + "_WEAVE_01": ("M_WEAVE_01", "weave", None, None, "WEAVE-1"),
        NAME + "_WEAVE_02": ("M_WEAVE_02", "weave (WEAVE-2)", None, None, None),
        NAME + "_MERGE_VND": ("MERGE_VENDOR_CODE", "vendor", "VND", "VND", "M VND"),
        NAME + "_MRP": ("MRP", "MRP", None, None, None),
        NAME + "_BODY_STYLE": ("M_BODY_STYLE", "body style", None, None, None)}
GRID_ONLY = {NAME + "_MRP", NAME + "_BODY_STYLE"}   # 28-Dec-2026: only for DC-GRID-REPORT (mis_dc_grid), their own reports stay as they are
# the PR-PO grid knows the vendor by name; a name with two codes in a maj-cat has its plan on the code with the most stock
GRID_KEY = {NAME + "_MERGE_VND": "MERGE_VENDOR_NAME"}
# the same key's table by store
ST_FINE = {NAME + "_RNG_SEG": mrst.SEG_NAME, NAME + "_FAB_MVGR_01": mrst.FAB_NAME, NAME + "_FAB_MVGR_02": mrst.FAB2_NAME, NAME + "_SZ": mrst.SZ_NAME,
           NAME + "_CLR": mrst.CLR_NAME, NAME + "_FIT": mrst.FIT_NAME,
           NAME + "_WEAVE_01": mrst.NAME + "_WEAVE_01", NAME + "_WEAVE_02": mrst.NAME + "_WEAVE_02",
           NAME + "_MERGE_VND": mrst.NAME + "_MERGE_VND", NAME + "_MRP": mrst.MRP_NAME}   # none by body style: its short / excess is blank
# a finer row's average sale a day is over the days IT sold, which does not add up to the maj-cat's: here over the maj-cat's days
AVG = [(w, k) for w in ("MTD", "YTD", "LAST_7DAYS", "LAST_4WEEK", "QTR", "LAST_6MONTH", "LYSP_SSN", "LYSP_MONTH") for k in ("SALE_V", "SALE_Q", "GM_V")]
NEED = {"MAJ_CAT", "SUB_DIV", "DIV", "SEG", "SNAPSHOT_DATE", "S_MTD__SALE_V", "K_0001__STOCK_Q", "K_MSA_DH24_F1__STOCK_Q", "TR_L7D__TTL_AREA"}
_HELP = re.compile(r"\bMDH_\w+")
WINS = (("TD", "TD"), ("MTD", "MTD"), ("L7D", "L-7D"), ("L30D", "L-30D"))
# the DCs: heading, plant, the location of its GRT column, the Excel's first column of the quantity and of the value block
DCS = (("FRK", "DH24", "G03"), ("KOL", "DW01", "G01"), ("BGLR", "DK04", "G04"))
PTL = ("V05", "V06", "V07", "V08", "V09", "V10", "V11", "V15", "V16", "V17", "V18", "V19")
LOOSE = ("V21", "V23", "V24", "V25", "V26", "V51")
SSNL = (("0032", "NEW-GRT\n(32)"), ("0033", "33"), ("0036", "36"), ("0044", "SSNL-GRT\n(44)"))
SPACER = {"G", "M", "AJ", "AZ", "BI", "CQ", "DY", "FG", "GO", "HW", "JE", "KF", "LG", "LP", "MD", "NJ", "OH", "PM", "PT", "QD", "QM", "QR"}


def spec(name, have):
    return name not in GRID_ONLY and (name == NAME or name in FINE and FINE[name][0] in have) and NEED <= set(have)


def _key(name):
    """The finer key as text (the vendor's is a number)."""
    return FINE[name][0] + ("::VARCHAR" if name in GRID_KEY else "")


def _st_table(name):
    return ST_FINE.get(name, mrst.NAME)


def copy_tables(name):
    """The tables with_helpers() reads that change with a load: a fast copy is made again when one does."""
    return [t for t in dict.fromkeys([NAME, mrst.NAME, _st_table(name), scm.T_SNAP]) if t != name]


# where the plan helpers come from; these change through the day
PLAN_TABLES = ["V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ", "V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_GRID", "V2RETAIL.AKS_GOLD.AUTO_SALE_AJAY_PURCHASE",
               "V2RETAIL.AKS_OPS.AUTO_SALE_AJAY_APPROVAL"]


def _alias(name, day):
    """{a column of T_DC_MJ: the finer table's own column, or the helper with the maj-cat's figure split}"""
    if name not in FINE:
        return {}
    _k, _w, bt, it, _g = FINE[name]
    cm, nm = ("%04d%02d" % _month(day, n) for n in (0, 1))
    out = {"J_NOW__GND_ACTUAL_NEW": "MDH_J_ACT", "R_TD__LYSP_SALE_V": "MDH_J_LYT", "R_MTD__LYSP_SALE_V": "MDH_J_LYM"}
    out.update({f"S_{w}__AVG_{k}": f"MDH_V_{w}_{k}" for w, k in AVG})
    for m, h in ((cm, "MDH_J_GND"), (nm, "MDH_J_GNN")):
        out[f"L_{m}__GANDOLA"] = h
        for a, c in (("SALE_BGT_Q", "SALE_Q"), ("SALE_BGT_V", "SALE_V"), ("DISPLAY", "DISP_Q"), ("DISPLAY_V", "DISP_V")):
            out[f"L_{m}__{a}"] = f"B_{m}_{bt}__BGT_{c}" if bt else f"MDH_J_{'CN'[m == nm]}_{a}"
        for a in ("L7D_AUTO_QTY", "AUTO_SALE_VAL_TTL", "AUTO_SALE_QTY_TTL"):
            out[f"I_{m}_MJ__{a}"] = f"I_{m}_{it}__{a}" if it else f"MDH_J_{'CN'[m == nm]}_{a}"
    return out


def _put(sql, alias):
    return re.sub(r"\b[A-Z]+_\w+\b", lambda m: alias.get(m.group(0), m.group(0)), sql) if alias else sql


def _splits(name, day):
    """{helper: (the maj-cat's figure in T_DC_MJ (j) or T_ST_MJ (sm), the share that splits it)} of a finer table"""
    if name not in FINE:
        return {}
    cm, nm = ("%04d%02d" % _month(day, n) for n in (0, 1))
    out = {"MDH_J_GND": (f"j.L_{cm}__GANDOLA", "P1"), "MDH_J_GNN": (f"j.L_{nm}__GANDOLA", "P2"), "MDH_J_ACT": ("j.J_NOW__GND_ACTUAL_NEW", "K"),
            "MDH_J_AQM": (f"j.L_{cm}__AUTO_FIX_MTD * j.TR_NOW__AVG_DENSITY", "A"), "MDH_J_LYT": ("j.R_TD__LYSP_SALE_V", "S"),
            "MDH_J_LYM": ("j.R_MTD__LYSP_SALE_V", "S"), "MDH_MDL": ("sm.S_MDL", "P1"), "MDH_ALC": ("sm.S_ALC", "P1")}
    if FINE[name][2] is None:
        out = {h: (e, "Q" if y in ("P1", "P2", "A") else y) for h, (e, y) in out.items()}
        out.update({h: (f"j.{c}", "Q") for c, h in _alias(name, day).items() if c[:2] in ("L_", "I_") and h not in out})
    return out


SHARE = {"P1": ("L_{cm}__DISPLAY", "display budget"), "P2": ("L_{nm}__DISPLAY", "next month's display budget"), "K": ("K_0001__STOCK_Q", "0001 stock"),
         "A": ("I_{cm}_MJ__L7D_AUTO_QTY", "auto display L7D"), "S": ("S_LYSP_MONTH__SALE_V", "LYSP month sale"),
         "Q": ("S_MTD__SALE_Q", "MTD sale qty")}


def helpers(sql):
    return set(_HELP.findall(sql or ""))


def _xl(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _month(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return y, m + 1


def _q(have, n):
    return f"NVL({n}, 0)" if n in have else "0"


def _rows(have):
    """Row expressions used by both the columns and the window helpers."""
    q = lambda n: _q(have, n)   # noqa: E731
    v02 = " + ".join(q(f"K_MSA_{p}_F1__STOCK_Q") for _n, p, _g in DCS)
    # the area of the day's stock: the Excel's PER_PC_ARIA (0001 + 0006 + TD sale pieces x area per piece)
    td_area = f"((GREATEST({q('K_0001__STOCK_Q')} + {q('K_0006__STOCK_Q')}, 0) + GREATEST({q('S_TD__SALE_Q')}, 0)) * {q('TR_NOW__PER_PC_AREA')})::FLOAT"
    return v02, {"TD": td_area, "MTD": "TR_MTD__TTL_AREA::FLOAT", "L7D": "TR_L7D__TTL_AREA::FLOAT", "L30D": "TR_L30D__TTL_AREA::FLOAT"}


def columns(have, day, mtd_days=None, name=NAME):
    """_columns() for the table: a finer table reads its own columns, and a split figure says so in its tip."""
    al = _alias(name, day)
    if not al:
        return _columns(have, day, mtd_days)
    word, sp, out = FINE[name][1], _splits(name, day), []
    for x, block, cid, label, fmt, sql, tip in _columns(set(have) | set(al), day, mtd_days, True):
        sql = _put(sql, al)
        by = list(dict.fromkeys(SHARE[sp[h][1]][1] for h in sorted(helpers(sql)) if h in sp))
        if helpers(sql) & {f"MDH_APR{n}" for n in range(6)}:
            by.append("AUTO PR in the PR-PO grid")
        if helpers(sql) & {f"MDH_IPR{n}" for n in range(6)}:
            by.append("INT-PR in the PR-PO grid")
        if helpers(sql) & {"MDH_GRC_TD_Q", "MDH_GRC_TD_V"}:
            by.append("GRC MTD")
        if FINE[name][4] is None and any(re.match(r"MDH_(IPR|PNQ|PNV|APR|OTB|GRC_)", h) for h in helpers(sql)):
            by = [b for b in by if b not in ("AUTO PR in the PR-PO grid", "INT-PR in the PR-PO grid", "GRC MTD")] or [SHARE["Q"][1]]
        if by:
            tip += f"\nkept by maj-cat, not by {word}: split over its rows by their share of the {' / '.join(by)}"
        elif FINE[name][2] is None and re.search(r"MDH_[BA1](SH|EX)", sql):
            tip += f"\nthe store's budget / auto qty is kept by maj-cat: split over its {word}s by their share of the store's MTD sale qty"
        elif cid in ("MD_BSH_N", "MD_BEX_N", "MD_ASH_N", "MD_AEX_N"):
            tip += f" x {word}"
        out.append((x, block, cid, label, fmt, sql, tip))
    return out


def _columns(have, day, mtd_days=None, fine=False):
    """[(Excel column, block, id, heading, fmt, sql, tip)] in the Excel's order; fmt as mis_mrst_scm.columns()."""
    have, d = set(have), day
    dim, days = calendar.monthrange(d.year, d.month)[1], int(mtd_days or d.day)
    cm, nm = ("%04d%02d" % _month(d, n) for n in (0, 1))
    mon = [scm.MON[_month(d, n)[1] - 1] for n in range(7)]
    m0, m1 = mon[0], mon[1]
    q = lambda n: _q(have, n)   # noqa: E731
    out, at = [], [0]

    def add(block, cid, label, fmt, sql, tip):
        at[0] += 1
        while _xl(at[0]) in SPACER:
            at[0] += 1
        out.append((_xl(at[0]), block, cid if cid.startswith("_d_") else "MD_" + cid, label, fmt, sql, tip))

    def none(block, cid, label, fmt="q", why="empty in the Excel too"):
        add(block, cid, label, fmt, "CAST(NULL AS VARCHAR)" if fmt == "f" else "CAST(NULL AS FLOAT)", f"{label.replace(chr(10), ' ')} - no source yet (blank): {why}")

    def s(e):
        return f"SUM({e if e.startswith('MDH_') or e in have else 'NULL::FLOAT'})"

    def plus(*cols):
        return "SUM(" + " + ".join(q(c) for c in cols) + ")"

    def pct(a, b):
        return f"100 * {a} / NULLIF({b}, 0)"

    def one(n):
        return f"IFF(MIN({n}) = MAX({n}), MAX({n}), NULL)"

    def in_sub(n):   # a figure of the whole sub-division: only when the rows are of one
        return f"IFF(MIN(NVL(SUB_DIV, '')) = MAX(NVL(SUB_DIV, '')), MAX({n}), NULL)"

    def in_mj(n):   # the same for the whole maj-cat
        return f"IFF(MIN(NVL(MAJ_CAT, '')) = MAX(NVL(MAJ_CAT, '')), MAX({n}), NULL)"

    def wavg(n, w):
        return f"IFF(MIN({n}) = MAX({n}), MAX({n}), SUM({n} * {w}) / NULLIF(SUM(IFF({n} IS NULL, NULL, {w})), 0))" if n in have else "CAST(NULL AS FLOAT)"

    v02, area = _rows(have)
    disp, disp_v = f"L_{cm}__DISPLAY", f"L_{cm}__DISPLAY_V"
    aq = f"I_{cm}_MJ__L7D_AUTO_QTY"
    am = "NVL(MDH_J_AQM, 0)" if fine else f"({q(f'L_{cm}__AUTO_FIX_MTD')} * {q('TR_NOW__AVG_DENSITY')})"
    fq, fv = plus("K_0001__STOCK_Q", "K_0006__STOCK_Q"), plus("K_0001__STOCK_V", "K_0006__STOCK_V")
    st = "worked out store by store (T_ST_MJ) and added up"

    # A - L
    for col, lab in (("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB\nDIV"), ("MAJ_CAT", "MJ"), ("SSN", "SSN")):
        add("", "_d_" + col, lab, "", "", "")
    add("", "MJ_STA", "MAJ\nSTA", "f", one("MDH_MJ_STA"), "MJ STAT of the maj-cat in the latest MR-ST-MJ-ALC run (ACT / T-ACT / IN ...)")
    add("", "MDL_GND", "ST-MDL\nNEW", "x", s("MDH_MDL"), f"SUM(model gondolas of {m0}, all stores)\nsource: T_ST_MJ (DFS Disp vs Sale MODEL_FIX)")
    add("", "CUR_GND", "CURRENT\nGND", "x", s(f"L_{cm}__GANDOLA"), f"SUM(budget gondolas of {m0})\nsource: DFS Plan Store Live GANDOLA")
    add("", "NM_GND", f"{m1}\nBGT", "x", s(f"L_{nm}__GANDOLA"), f"SUM(budget gondolas of {m1})")
    add("", "ALC_GND", f"{m0} ALC\nGND", "x", s("MDH_ALC"), "SUM(allocation gondolas, all stores)\nsource: T_ST_MJ (DFS Alloc Desp FIXTURE)")
    add("", "ACT_GND", f"{m0} ACT\nGND", "x", s("J_NOW__GND_ACTUAL_NEW"), "SUM(actual gondolas)\nsource: T_DC_MJ J_NOW__GND_ACTUAL_NEW")
    # N - AI: display budget against store stock
    add("", "MBQ", f"{m0}\nBGT-DISP\nMBQ", "q", s(disp), f"SUM(display budget qty of {m0})\nsource: DFS Plan Store Live DISPLAY")
    none("", "AUTO_STK", "AUTO DISP\nSTK-Q", why="hidden and 0 in the Excel")
    add("", "AQ_L7D", "AUTO\nDISP-Q\nL7D", "q", s(aq), "Auto display qty on the last 7 days' sale\nsource: T_DC_MJ L7D_AUTO_QTY")
    add("", "AQ_L7D_D", "DIFF\n7D-AUTO VS\nBGT DISP", "q", f"SUM({q(disp)} - {q(aq)})", f"{m0} BGT-DISP MBQ - AUTO DISP-Q L7D")
    add("", "AQ_MTD", "AUTO\nDISP-Q\nMTD", "q", f"SUM({am})", "Auto gondolas month to date x density")
    add("", "AQ_MTD_D", "DIFF\nMTD AUTO VS\nBGT DISP", "q", f"SUM({q(disp)} - {am})", f"{m0} BGT-DISP MBQ - AUTO DISP-Q MTD")
    add("", "SQ_0001", "ACT\n0001-QTY\nDISP-AREA", "q", s("K_0001__STOCK_Q"), "SUM(0001 stock qty)")
    add("", "FR_Q", "0001-Q\nFR%(PUR)", "p", pct(fq, s(disp)), f"(0001 qty + 0006 qty) / {m0} BGT-DISP MBQ")
    for blk, k, ref in (("BGT SH/EX", "B", f"{m0} display budget"), ("AUTO SH/EX", "A", "auto display L7D")):
        for side, w, lb in (("SH", f"{ref} - (0001 + 0006 stock), where short", "SH"), ("EX", f"(0001 + 0006 stock) - {ref}, where excess", "EX")):
            add(blk, f"{k}{side}_Q", lb, "q", s(f"MDH_{k}{side}"), f"{w}; {st}")
            add(blk, f"{k}{side}_N", f"{lb}\nNO OF\nST", "x", s(f"MDH_{k}{side}_N"), f"Number of stores {'short' if side == 'SH' else 'excess'} against the {ref} (a store counts once per maj-cat)")
    add("", "SQ_0006", "0006\nQTY", "q", s("K_0006__STOCK_Q"), "SUM(0006 stock qty)")
    add("", "MBV", f"{m0}\nDISP_MBV", "v", s(disp_v), f"SUM(display budget value of {m0})")
    add("", "MBV_NM", f"{m1}\nDISP_MBV", "v", s(f"L_{nm}__DISPLAY_V"), f"SUM(display budget value of {m1})")
    add("", "SV_0001", "0001-VAL\nDISP-AREA", "v", s("K_0001__STOCK_V"), "SUM(0001 stock value)")
    add("", "FR_V", "0001-V\nFR%(PUR)", "p", pct(fv, s(disp_v)), f"(0001 value + 0006 value) / {m0} DISP MBV")
    add("", "SV_0006", "0006-VAL\nPRO-C-ART", "v", s("K_0006__STOCK_V"), "SUM(0006 stock value)")
    # AK - AY: MSA
    msa = f"({q(f'L_{nm}__SALE_BGT_Q')} / 30 * 20)"
    mv = f"({q(f'L_{cm}__SALE_BGT_V')} / 30 * 15 * 0.65)"
    tot = lambda pat, k: [pat.format(p=p) + f"__STOCK_{k}" for _n, p, _g in DCS]   # noqa: E731
    add("", "MSA_BGT", "MSA-BGT\nSTK-Q", "q", f"SUM({msa})", f"{m1} INT sale budget qty / 30 x 20 days")
    none("", "MSA_AUTO", "MSA-AUTO\nSTK-Q")
    add("", "MSA_Q", "TTL-MSA\nV02-QTY", "q", plus(*tot("K_MSA_{p}_F1", "Q")), "MSA V02 qty of FRK + KOL + BGLR")
    add("MSA-BGT SH/EX", "MSA_SH", "SH", "q", f"SUM(GREATEST({msa} - ({v02}), 0))", "MSA-BGT STK-Q - TTL-MSA V02, where short (by maj-cat)")
    add("MSA-BGT SH/EX", "MSA_EX", "EX", "q", f"SUM(GREATEST(({v02}) - {msa}, 0))", "TTL-MSA V02 - MSA-BGT STK-Q, where excess (by maj-cat)")
    none("MSA-AUTO SH/EX", "MSA_ASH", "SH"); none("MSA-AUTO SH/EX", "MSA_AEX", "EX")
    add("", "MSA_FR", "MSA\nFILL\nRATE-%", "p", pct(plus(*tot("K_MSA_{p}_F1", "Q")), f"SUM({msa})"), "TTL-MSA V02-QTY / MSA-BGT STK-Q")
    add("", "MSA_V", "TTL-MSA\nV02-VAL", "v", plus(*tot("K_MSA_{p}_F1", "V")), "MSA V02 value of FRK + KOL + BGLR")
    add("", "DC_MBV", "DC\nMBV", "v", f"SUM({mv})", f"{m0} INT sale budget value / 30 x 15 days x 0.65")
    add("", "MSA_FRV", "MSA\nFILL\nRATE-%", "p", pct(plus(*tot("K_MSA_{p}_F1", "V")), f"SUM({mv})"), "TTL-MSA V02-VAL / DC MBV")
    for k, u in (("Q", "QTY"), ("V", "VAL")):
        add("", "MSA1_" + k, "TTL-MSA\nV01-" + u, k.lower(), plus(*tot("K_V2R_V01_{p}", k)), f"MSA V01 {u.lower()} of FRK + KOL + BGLR")
    for k, u in (("Q", "QTY"), ("V", "VAL")):
        add("", "PGRT_" + k, "TTL-PRO\nGRT-" + u, k.lower(), plus(*tot("K_MSA_{p}_G1", k)), f"Processed GRT {u.lower()} of FRK + KOL + BGLR")

    # what each DC's total adds up, as the Excel: 33 and 36 are in the FRK and KOL quantity totals only
    def dc_cols(i, k):
        _n, p, g = DCS[i]
        loc = [f"K_MSA_{p}_F1", f"K_MSA_{p}_G1", f"K_V2R_{g}", f"K_V2R_V01_{p}", f"K_V2R_V04_{p}", f"K_0032_{p}"]
        loc += [f"K_0033_{p}", f"K_0036_{p}"] if k == "Q" and i < 2 else []
        return [f"{x}__STOCK_{k}" for x in loc + [f"K_V2R_{v}_{p}" for v in PTL[:9]]]

    # BA - BH: company stock
    stores = ("0001", "0002", "0004", "0005", "0006", "0009", "0011", "0017")
    for k, blk in (("V", "CO-TTL-STK-V"), ("Q", "CO-TTL-STK-Q")):
        f, a = k.lower(), [f"K_{x}__STOCK_{k}" for x in stores]
        b = a + [f"K_0099_STORE__STOCK_{k}", f"K_F_HUBPRD__STOCK_{k}", f"K_0099_HUB__STOCK_{k}"]
        dc = [c for i in range(3) for c in dc_cols(i, k)] + [f"K_0099_DC__STOCK_{k}", f"K_HUB_GRT__STOCK_{k}"]
        add(blk, "ST_" + k, f"ST\nSTK-{k}", f, plus(*a), "0001 + 0002 + 0004 + 0005 + 0006 + 0009 + 0011 + 0017")
        add(blk, "TST_" + k, f"TTL-ST\nSTK-{k}", f, plus(*b), f"ST STK-{k} + ST-INT + HUB PRD + HUB INT")
        add(blk, "TDC_" + k, f"TTL-DC\nSTK-{k}", f, plus(*dc), "TTL FRK + KOL + BGLR + DC-TO-ST INT + HUB GRT")
        add(blk, "TCO_" + k, f"TTL-CO\nSTK-{k}", f, plus(*b, *dc), f"TTL-ST STK-{k} + TTL-DC STK-{k}")

    # BJ - JD: the stock of each DC, quantity then value
    for i, (n, p, g) in enumerate(DCS):
        for k in ("Q", "V"):
            f, B, pre = k.lower(), f"MSA-STK-{k} ({n})", f"{n}_{k}_"
            none(B, pre + "MBQ", "DC\nMBV" if (n, k) == ("KOL", "V") else "DC\nMBQ", f)
            add(B, pre + "V02", "MSA\nV02", f, s(f"K_MSA_{p}_F1__STOCK_{k}"), f"MSA V02 at {p} (F1 bins)")
            add(B, pre + "PGRT", "PRO\nGRT", f, s(f"K_MSA_{p}_G1__STOCK_{k}"), f"Processed GRT at {p} (G1 bins)")
            add(B, pre + "GRT", f"GRT\n({g})", f, s(f"K_V2R_{g}__STOCK_{k}"), f"Location {g}, whole company - as the Excel shows it under {n}")
            for c, lb, fm in (("SH", "SH", f), ("EX", "EX", f), ("FR", "DC\nFR%", "p")):
                none(B, pre + c, lb, fm, "needs DC MBQ, empty in the Excel too")
            add(B, pre + "V01", "MSA\nV01", f, s(f"K_V2R_V01_{p}__STOCK_{k}"), f"Location V01 at {p}")
            add(B, pre + "V04", "MSA\nV04", f, s(f"K_V2R_V04_{p}__STOCK_{k}"), f"Location V04 at {p}")
            none(B, pre + "PICK", "V04\nPICK-PND", f)
            for v in PTL + LOOSE:
                blk = f"PTL-STK-{k}-({n})" if v in PTL else ""
                if v == "V17":
                    none(blk, pre + v, v, f, "T_DC_MJ has no V17")
                else:
                    add(blk, pre + v, v, f, s(f"K_V2R_{v}_{p}__STOCK_{k}"), f"Location {v} at {p}")
            for x, lb in SSNL:
                add(f"SSNL-STK-{'QTY' if k == 'Q' else 'V'}-({n})", pre + x, lb, f, s(f"K_{x}_{p}__STOCK_{k}"), f"Storage location {x} at {p}")
            add("", f"TTL_{n}_{k}", f"TTL-{n}\nSTK-{k}", f, plus(*dc_cols(i, k)), "MSA V02 + PRO GRT + GRT + V01 + V04 + 32"
                + (" + 33 + 36" if k == "Q" and i < 2 else "") + " + V05 to V11 + V15 + V16 (the Excel's sum: 44, V18 and above are not in it)")

    # JF - LF: store stock, quantity then value
    for k in ("Q", "V"):
        f, B = k.lower(), f"ST-STK-{k}"
        add(B + " / 0001 SH/EX", f"SH1_{k}", "SHORT", f, s(f"MDH_1SH_{k}"), f"{m0} display budget - 0001 stock, where short; {st}")
        add(B + " / 0001 SH/EX", f"EX1_{k}", "EXCESS", f, s(f"MDH_1EX_{k}"), f"0001 stock - {m0} display budget, where excess; {st}")
        for w, lb in (("L7D", "L-7D"), ("L30D", "L-30D")):
            add(f"{B} / 0001-AVG-STK-{k}", f"AVS_{w}_{k}", lb, f, s(f"TR_{w}__0001_AVG_STK_{k}"), f"Average 0001 stock, {lb}")
        add(B, f"S0002_{k}", "0002", f, s(f"K_0002__STOCK_{k}"), "SUM(0002 stock)")
        for b, t in (("V01", "K_SDC_V01"), ("V02", "K_LQ_V02"), ("V04", "K_SDC_V04")):
            add(B + " / 0002-BIN-WISE-STK", f"BIN_{b}_{k}", b, f, s(f"{t}__STOCK_{k}"), f"0002 stock in bin {b}")
        none(B + " / 0002-BIN-WISE-STK", f"BIN_V09_{k}", "V09", f)
        for x in ("0003", "0004", "0005", "0007", "0009", "0011", "0013", "0017"):
            add(B, f"S{x}_{k}", x, f, s(f"K_{x}__STOCK_{k}"), f"SUM({x} stock)")
        for x, lb in (("STORE", "ST-INT"), ("HUB", "HUB\nINT"), ("DC", "DC-TO-ST\nINT")):
            add(f"INT-STK-{k}", f"INT_{x}_{k}", lb, f, s(f"K_0099_{x}__STOCK_{k}"), "In transit (0099)")
        for x, lb, t in (("HGRT", "HUB\nGRT", "K_HUB_GRT"), ("PRD24", "DH24\nPRD", "K_DH24_PRD"), ("PRD01", "DW01\nPRD", "K_DW01_PRD"), ("HPRD", "HUB\nPRD", "K_F_HUBPRD")):
            add("", f"{x}_{k}", f"{lb}-{k}", f, s(f"{t}__STOCK_{k}"), f"source: T_DC_MJ {t}")
        for n, p in (("FRK", "DH24"), ("KOL", "DW01")):
            add("", f"STO_{n}_{k}", f"STO-PND-{k}\n({n})", f, f"SUM(GREATEST({q(f'K_V2R_V04_{p}__STOCK_{k}')} - {q(f'K_{p}_PRD__STOCK_{k}')}, 0))",
                f"MSA V04 at {n} - {p} PRD, not below 0" + (" (the Excel's quantity formula took HUB PRD here, its value formula DW01 PRD)" if (n, k) == ("KOL", "Q") else ""))

    # LH - LO: STR. A maj-cat with stock and no sale shows blank (the Excel's K)
    cost = {w: f"(TR_{w}__PER_AVG_SALE_V - TR_{w}__AVG_GP_PSF * TR_{w}__TTL_AREA)::FLOAT" for w in ("MTD", "L7D", "L30D")}
    ctd, cmtd = f"SUM({q('S_TD__SALE_V')} - {q('S_TD__GM_V')})", f"(SUM({q('S_MTD__SALE_V')} - {q('S_MTD__GM_V')}) / {days})"
    ratio = lambda a, b: f"IFF({b} > 0, GREATEST({a}, 0) / NULLIF({b}, 0), NULL)"   # noqa: E731
    B, stk = "0001+6-STR", "0001 + 0006 stock value / the day's cost of sale (sale - GM)"
    add(B, "STR_TD", "TD", "x", ratio(fv, ctd), stk)
    for blk, w, lb in ((B, "MTD", "MTD"), (B + " / AVG-STR", "L7D", "L-7D"), (B + " / AVG-STR", "L30D", "L-30")):
        t = f"TR_{w}__0001_AVG_STR"
        add(blk, "STR_" + w, lb, "x", f"IFF(COUNT(*) = 1, MAX({t}), {ratio(f'SUM(TR_{w}__0001_AVG_STK_V)', f'SUM({cost[w]})')})",
            f"source: T_DC_MJ {t}; a total = average 0001 stock value / average cost of sale a day")
    per = f"cost of sale MTD a day ({days} days)"
    ttl = {c[2]: c[5] for c in out}
    add("", "STR_ST", "TTL-ST\nSTR", "x", ratio(ttl["MD_TST_V"], cmtd), "TTL-ST STK-V / " + per)
    add("MSA-STR / MSA V02", "MSTR_TD", "TD", "x", ratio(ttl["MD_MSA_V"], ctd), "TTL-MSA V02-VAL / the day's cost of sale")
    add("MSA-STR / MSA V02", "MSTR_MTD", "MTD", "x", ratio(ttl["MD_MSA_V"], cmtd), "TTL-MSA V02-VAL / " + per)
    add("MSA-STR", "STR_CO", "CO\nSTR", "x", ratio(ttl["MD_TCO_V"], cmtd), "TTL-CO STK-V / " + per)

    # LQ - MC: GP PSF
    def psf(w):
        t = f"TR_{w}__AVG_GP_PSF"
        return f"IFF(COUNT(*) = 1, MAX({t}), SUM({t} * {area[w]}) / NULLIF(SUM(IFF({t} IS NULL, NULL, {area[w]})), 0))"
    ach = {w: f"100 * ({psf(w)}) / NULLIF({in_sub('MDH_SP_' + w)}, 0)" for w, _l in WINS}
    for w, lb in WINS:
        add("GP-PSF" + (" / AVG" if w[0] == "L" else ""), "PSF_" + w, lb, "x", psf(w), f"source: T_DC_MJ TR_{w}__AVG_GP_PSF (GM a day / area); a total is weighted by area")
    for w, lb in WINS:
        add("GP-PSF / SUB-DIV-GP", "SPSF_" + w, lb, "x", in_sub("MDH_SP_" + w), "GP PSF of the whole sub-division: GM of its maj-cats / their area (blank on a total of several)")
    for w, lb in WINS:
        add("GP-PSF / MAJ-ACH%", "ACH_" + w, lb, "p", ach[w], f"GP-PSF {lb} / SUB-DIV-GP {lb}")
    a, b = (f"NVL({ach[w]}, 0)" for w in ("L7D", "L30D"))
    add("", "HV", "GP H/V\nSTAT", "f", f"CASE WHEN COUNT(*) > 1 THEN NULL WHEN ({ach['L7D']}) IS NULL AND ({ach['L30D']}) IS NULL THEN 'NA' WHEN {a} <= 50 AND {b} <= 50 THEN 'VV'"
        f" WHEN {a} >= 150 OR {b} >= 150 THEN 'HH' WHEN {a} > 130 OR {b} > 130 THEN 'H' WHEN ({a} > 50 AND {a} < 70) OR ({b} > 50 AND {b} < 70) THEN 'V' ELSE 'NA' END",
        "From MAJ-ACH% L-7D and L-30D: VV both <= 50%, HH either >= 150%, H either above 130%, V either 50 - 70%, else NA (blank on a total)")

    # ME - OG: sale
    trg = f"\n(no separate target feed: {m0} TRG = {m0} INT, as on the other MRST reports)"
    TOT = (("TD", "TD"), ("MTD", "MTD"), ("YTD", "YTD"), ("LAST_7DAYS", "L-7D"), ("LAST_4WEEK", "L-4WK"), ("QTR", "QTR"), ("LAST_6MONTH", "L-6MTH"), ("LYSP_SSN", "LYSP\nSSN"), ("LYSP_MONTH", "LYSP\nMTH"))
    for k in ("V", "Q"):
        f, B, bg = k.lower(), f"SALE-{k}", s(f"L_{cm}__SALE_BGT_{k}")
        add(B + " / SALE-BGT", "TRG_" + k, m0 + "\nTRG", f, bg, f"SUM(sale budget of {m0}){trg}")
        add(B + " / SALE-BGT", "INT_" + k, m0 + "\nINT", f, bg, f"SUM(sale budget of {m0})\nsource: DFS Plan Store Live SALE_BGT_{k}")
        add(B + " / SALE-BGT", "INT_NM_" + k, m1 + "\nINT", f, s(f"L_{nm}__SALE_BGT_{k}"), f"SUM(sale budget of {m1})")
        for m, lb, c in ((cm, m0, "DFS_"), (nm, m1, "DFS_NM_")):
            t = f"I_{m}_MJ__AUTO_SALE_{'VAL' if k == 'V' else 'QTY'}_TTL"
            add(B + " / DFS-AUTO-SALE", c + k, lb, f, s(t), f"SUM(DFS auto sale of {lb})")
        add(B, "PD_" + k, "PD SALE\nTGT", f, f"{bg} / {dim}", f"{m0} TRG / {dim} days")
        if k == "V":
            add(B, "TILL_V", "BGT TILL\nDATE", f, f"{bg} * {d.day} / {dim}", f"{m0} TRG x {d.day} / {dim} days")
        for w, lb in TOT:
            add(B, f"S_{w}_{k}", lb, f, s(f"S_{w}__SALE_{k}"), f"SUM(S_{w}__SALE_{k})")
        if k == "V":
            none(B, "SAME_ST", "SAME ST\nSALE", f, "DFS gives no same-store sale by maj-cat")
        for w, lb in TOT[1:]:
            add(B + " / AVG-SALE", f"A_{w}_{k}", lb.replace("\n", "-"), f, s(f"S_{w}__AVG_SALE_{k}"), "Average sale a day of the window")
        if k == "V":
            G, lt, lm = B + " / GRWTH%", s("R_TD__LYSP_SALE_V"), s("R_MTD__LYSP_SALE_V")
            td, mt = s("S_TD__SALE_V"), s("S_MTD__SALE_V")
            add(G, "LY_TD", "LYSP-TD", f, lt, "Sale of the same day last year")
            add(G, "LY_MTD", "LYSP-MTD", f, lm, "Sale of the same days of the month last year")
            add(G, "ACH_PD", "PD\nACH%", "p", pct(td, f"({bg} / {dim})"), "TD / PD SALE TGT")
            add(G, "ACH_M", "MTD\nACH%", "p", pct(mt, f"({bg} * {d.day} / {dim})"), "MTD / BGT TILL DATE")
            add(G, "GR_TD", "TD LYSP\nGR%", "p", pct(f"({td} - {lt})", lt), "TD / LYSP-TD - 1")
            add(G, "GR_MTD", "MTD LYSP\nGR%", "p", pct(f"({mt} - {lm})", lm), "MTD / LYSP-MTD - 1")

    # OI - PL: purchase
    src = "\nsource: PR-PO report (DFS PR / PO by delivery month)"
    for n in range(6):
        B = f"DEL-PND-Q / {mon[n]}"
        add(B, f"IPR_{n}", "INT-PR", "q", s(f"MDH_IPR{n}"), f"Purchase plan of {mon[n]}{src}")
        add(B, f"APR_{n}", "A-PR", "q", s(f"MDH_APR{n}"), f"Auto purchase plan of {mon[n]}\nsource: the approved Auto Sale purchase plan, BGT PUR INIT")
        add(B, f"PND_{n}", "DEL-PND", "q", s(f"MDH_PNQ{n}"), f"PO qty pending for delivery in {mon[n]}{src}")
        add(B, f"OTB_{n}", "A-OTB", "q", s(f"MDH_OTB{n}"), "A-PR - DEL-PND - GRC MTD" if not n else f"A-PR - DEL-PND + the {mon[n - 1]} A-OTB where it is below 0 (by maj-cat)")
    for n in range(1, 7):
        add(f"DEL-PND-V / {mon[n]}", f"PNDV_{n}", "PEND", "v", s(f"MDH_PNV{n}"), f"PO value pending for delivery in {mon[n]}{src}")
    # PN - PS
    for k in ("Q", "V"):
        for w in ("TD", "MTD"):
            add("PUR-" + k, f"PUR_{w}_{k}", w, k.lower(), s(f"MDH_GRC_{w}_{k}"), f"GRC {w}{src}")
        add("PUR-" + k, f"PUR_YTD_{k}", "YTD", k.lower(), s(f"V_PV__GRC_YTD_{'QTY' if k == 'Q' else 'VAL'}"), "GRC year to date\nsource: T_DC_MJ")
    # PU - QC
    for w, lb, t in (("TD", "TD", "TD__GM_V"), ("MTD", "MTD", "MTD__GM_V"), ("L7D", "LW", "LAST_7DAYS__GM_V"), ("L4W", "L-4WK", "LAST_4WEEK__AVG_GM_V"), ("YTD", "YTD", "YTD__GM_V"), ("LYM", "LYSP\nMTH", "LYSP_MONTH__AVG_GM_V")):
        add("GM_V", "GM_" + w, lb, "v", s("S_" + t), f"SUM(S_{t})" + (" - the average a day, as in the Excel" if "AVG" in t else ""))
    for w in ("TD", "MTD", "YTD"):
        add("GM_%", "GMP_" + w, w, "p", pct(s(f"S_{w}__GM_V"), s(f"S_{w}__SALE_V")), f"GM_V {w} / SALE-V {w}")
    # QE - QL: share of the sub-division; in a finer table the share of the maj-cat (28-Dec-2026, Nikhil: the segments of a maj-cat add up to 100%)
    for k, lb, what in (("STK", "0001\nSTK-Q", "0001 stock qty"), ("MTD", "SALE\nMTD-V", "MTD sale value"), ("YTD", "SALE\nYTD-V", "YTD sale value"), ("BGT", "SALE\nBGT-V", f"{m0} INT sale budget"),
                        ("DISP", "DISP\nBGT-Q", f"{m0} display budget"), ("MSA", "MSA\nV02-Q", "MSA V02 qty"), ("PMTD", "PUR\nMTD-Q", "purchase MTD qty"), ("PYTD", "PUR\nYTD-Q", "purchase YTD qty")):
        add("CONTB%", "CT_" + k, lb, "p", pct(f"SUM(MDH_C_{k})", (in_mj if fine else in_sub)("MDH_T_" + k)),
            f"Share of the row in its maj-cat's {what} (blank on a total of several maj-cats)" if fine else
            f"Share of the maj-cat in its sub-division's {what} (blank on a total of several sub-divisions)")
    # QN - QX
    add("", "ASP_STK", "AVG STK\nPRICE", "x", f"{ttl['MD_TST_V']} / NULLIF({ttl['MD_TST_Q']}, 0)", "TTL-ST STK-V / TTL-ST STK-Q")
    add("ACP", "ACP", "MTD", "x", f"{s('MDH_GRC_MTD_V')} / NULLIF({s('MDH_GRC_MTD_Q')}, 0)", "PUR-V MTD / PUR-Q MTD")
    add("ASP / MRP", "ASP_MRP", "MTD", "x", f"{s('S_MTD__SALE_V')} / NULLIF({s('S_MTD__SALE_Q')}, 0)", "SALE-V MTD / SALE-Q MTD")
    add("ASP / ON COST", "ASP_CST", "MTD", "x", f"SUM({q('S_MTD__SALE_V')} - {q('S_MTD__GM_V')}) / NULLIF({s('S_MTD__SALE_Q')}, 0)", "(SALE-V MTD - GM_V MTD) / SALE-Q MTD")
    for cid, lb, t in (("AVG_FIX", "AVG\nFIX", "FIXTURE"), ("AVG_DEN", "AVG\nDENST", "DENSITY"), ("PPA", "PER PC\nAREA", "")):
        t = f"TR_NOW__AVG_{t}" if t else "TR_NOW__PER_PC_AREA"
        add("", cid, lb, "x", wavg(t, q("K_0001__STOCK_Q")), f"source: T_DC_MJ {t}; a total is weighted by the 0001 stock")
    none("", "MJ_AREA", "MJ\nAREA", "q", "the Excel's look-up sheet for it is not in the file")
    add("", "TPPA", "PER_PC\nARIA", "q", f"SUM({area['TD']})", "(0001 qty + 0006 qty + TD sale qty) x PER PC AREA (sq ft)")
    none("", "FINAL_AREA", "FINAL\nAREA", "q", "a typed value in the Excel; no Snowflake column gives the same figure")
    return out


# ---------------------------------------------------------------- the joins

def _exprs(have, day, name=NAME):
    """{helper: (its expression, the join it needs or None)}"""
    al = _alias(name, day)
    have = set(have) | set(al)
    cm, nxt = "%04d%02d" % _month(day, 0), {}
    v02, area = _rows(have)
    q = lambda n: _q(have, n)   # noqa: E731
    for h in ("MDL", "ALC", "BSH", "BSH_N", "BEX", "BEX_N", "ASH", "ASH_N", "AEX", "AEX_N", "1SH_Q", "1EX_Q", "1SH_V", "1EX_V"):
        nxt["MDH_" + h] = (f"st.S_{h}", "st") if name not in FINE or name in ST_FINE else ("NULL::FLOAT", None)
    nxt["MDH_MJ_STA"] = ("sc.STA", "sc")
    for n in range(7):
        nxt[f"MDH_PNV{n}"] = (f"pp.PNV{n}", "pp")
        if n < 6:
            nxt[f"MDH_IPR{n}"], nxt[f"MDH_PNQ{n}"], nxt[f"MDH_APR{n}"] = (f"pp.IPR{n}", "pp"), (f"pp.PNQ{n}", "pp"), (f"pp.APR{n}", "pp")
            nxt[f"MDH_OTB{n}"] = (f"pp.OTB{n}", "pp")
    for w in ("TD", "MTD"):
        for k in ("Q", "V"):
            nxt[f"MDH_GRC_{w}_{k}"] = (f"pp.G_{w}_{k}", "pp")
    by_sub = "OVER (PARTITION BY NVL(b.SUB_DIV, ''))"
    for w, _l in WINS:
        t = f"b.TR_{w}__AVG_GP_PSF"
        ar = re.sub(r"\b([A-Z]+_\w+)\b", r"b.\1", _put(area[w], al))
        nxt["MDH_SP_" + w] = (f"SUM({t} * {ar}) {by_sub} / NULLIF(SUM(IFF({t} IS NULL, NULL, {ar})) {by_sub}, 0)", None)
    share = {"STK": q("K_0001__STOCK_Q"), "MTD": q("S_MTD__SALE_V"), "YTD": q("S_YTD__SALE_V"), "BGT": q(f"L_{cm}__SALE_BGT_V"), "DISP": q(f"L_{cm}__DISPLAY"),
             "MSA": v02, "PMTD": "NVL(pp.G_MTD_Q, 0)", "PYTD": q("V_PV__GRC_YTD_QTY")}
    whole = "OVER (PARTITION BY NVL(b.MAJ_CAT, ''))" if name in FINE else by_sub   # CONTB%: of what
    for k, e in share.items():
        e = _put(e, al)
        e, j = (e, "pp") if "pp." in e else (re.sub(r"\b([A-Z]+_\w+)\b", r"b.\1", e), None)
        for h, (x, y) in _splits(name, day).items():   # a split figure is not a column of the row: its expression
            if f"b.{h}" in e:
                e, j = re.sub(rf"\bb\.{h}\b", f"({x} * b.Y_{y})", e), "j"
        nxt["MDH_C_" + k], nxt["MDH_T_" + k] = (f"({e})::FLOAT", j), (f"(SUM({e}) {whole})::FLOAT", j)
    for w, k in AVG if al else []:
        nxt[f"MDH_V_{w}_{k}"] = (f"(b.S_{w}__{k} * j.S_{w}__AVG_{k} / NULLIF(j.S_{w}__{k}, 0))::FLOAT", "j")
    for h, (e, y) in _splits(name, day).items():
        nxt[h] = (f"({e} * b.Y_{y})::FLOAT", e.split(".")[0])
    return nxt


def _st_sql(day, name=NAME):
    al, ks = _alias(name, day), KEYS + ((_key(name),) if name in FINE else ())
    cm = "%04d%02d" % _month(day, 0)
    n = lambda c: f"SUM(NVL({c}, 0))::FLOAT"   # noqa: E731
    pairs = [("B", "D", "H"), ("A", "A", "H"), ("1", "D", "Q1"), ("1V", "DV", "V1")]
    sel = []
    for tag, want, got in pairs:
        sh, ex = (("1SH_Q", "1EX_Q") if tag == "1" else ("1SH_V", "1EX_V") if tag == "1V" else (tag + "SH", tag + "EX"))
        sel += [f"SUM(GREATEST({want} - {got}, 0)) AS S_{sh}", f"SUM(GREATEST({got} - {want}, 0)) AS S_{ex}"]
        if tag in ("B", "A"):
            sel += [f"SUM(IFF({want} > {got}, 1, 0)) AS S_{sh}_N", f"SUM(IFF({got} > {want}, 1, 0)) AS S_{ex}_N"]
    keys = ", ".join(f"NVL({k}, '') AS K{i}" for i, k in enumerate(ks))
    if name in FINE and FINE[name][2] is None:
        ko, k4 = ", ".join(f"K{i}" for i in range(len(ks))), ", ".join(f"NVL({k}, '') AS K{i}" for i, k in enumerate(KEYS))
        w = "OVER (PARTITION BY w.ST_CD, w.K0, w.K1, w.K2, w.K3)"
        y = f"IFF(SUM(w.W) {w} > 0, w.W / NULLIF(SUM(w.W) {w}, 0), 1 / COUNT(*) {w})"
        on = lambda a, b: " AND ".join(f"{a}.K{i} = {b}.K{i}" for i in range(4))   # noqa: E731
        # a store with a budget and nothing of the maj-cat has no row by the finer key: it is short too, split by the company's share
        none = (f" UNION ALL SELECT m.ST_CD, {', '.join(f't.K{i}' for i in range(len(ks)))}, 0, 0, 0, t.W FROM (SELECT DISTINCT ST_CD, {k4} FROM {mrst.NAME}"
                f" WHERE L_{cm}__DISPLAY > 0 OR I_{cm}_MJ__L7D_AUTO_QTY > 0) m JOIN (SELECT {keys}, GREATEST({n('S_MTD__SALE_Q')}, 0) AS W FROM {name} GROUP BY {ko}) t"
                f" ON {on('t', 'm')} LEFT JOIN (SELECT DISTINCT ST_CD, {k4} FROM {_st_table(name)}) h ON h.ST_CD = m.ST_CD AND {on('h', 'm')} WHERE h.ST_CD IS NULL")
        return (f"SELECT {ko}, {', '.join(sel)} FROM (SELECT {', '.join(f'w.K{i}' for i in range(len(ks)))}, NVL(m.D, 0) * {y} AS D, NVL(m.DV, 0) * {y} AS DV,"
                f" NVL(m.A, 0) * {y} AS A, w.Q1, w.V1, w.H FROM (SELECT ST_CD, {keys}, {n('K_0001__STOCK_Q')} AS Q1, {n('K_0001__STOCK_V')} AS V1,"
                f" SUM(NVL(K_0001__STOCK_Q, 0) + NVL(K_0006__STOCK_Q, 0))::FLOAT AS H, GREATEST({n('S_MTD__SALE_Q')}, 0) AS W FROM {_st_table(name)}"
                f" GROUP BY ST_CD, {ko}{none}) w LEFT JOIN (SELECT ST_CD, {k4}, {n(f'L_{cm}__DISPLAY')} AS D, {n(f'L_{cm}__DISPLAY_V')} AS DV,"
                f" {n(f'I_{cm}_MJ__L7D_AUTO_QTY')} AS A FROM {mrst.NAME} GROUP BY 1, 2, 3, 4, 5) m ON m.ST_CD = w.ST_CD"
                f" AND {' AND '.join(f'm.K{i} = w.K{i}' for i in range(4))}) GROUP BY {ko}")
    mdl = "" if al else f" {n(f'D_{cm}__MODEL_FIX')} AS MDL, {n('Q_ADP__FIXTURE')} AS ALC,"
    ko = ", ".join(f"K{i}" for i in range(len(ks)))
    return (f"SELECT {ko}, {'' if al else 'SUM(MDL) AS S_MDL, SUM(ALC) AS S_ALC, '}{', '.join(sel)} FROM (SELECT ST_CD, {keys},{mdl}" + _put(
            f" {n(f'L_{cm}__DISPLAY')} AS D, {n(f'L_{cm}__DISPLAY_V')} AS DV, {n(f'I_{cm}_MJ__L7D_AUTO_QTY')} AS A,"
            f" {n('K_0001__STOCK_Q')} AS Q1, {n('K_0001__STOCK_V')} AS V1, SUM(NVL(K_0001__STOCK_Q, 0) + NVL(K_0006__STOCK_Q, 0))::FLOAT AS H", al)
            + f" FROM {_st_table(name)} GROUP BY ST_CD, {ko}) GROUP BY {ko}")


def _gk(fk):
    """The row's key in the PR-PO grid. It calls a product without the key NA: that is the maj-cat's blank row when the maj-cat has no NA row."""
    return f"IFF(NVL(TRIM({fk}), '') = '' AND SUM(IFF(TRIM({fk}) = 'NA', 1, 0)) OVER (PARTITION BY MAJ_CAT) = 0, 'NA', TRIM({fk}))"


def _pp_fine(day, name):
    """The plan by maj-cat x month x the finer key. PO and GRC are the PR-PO grid's (they add up to the maj-cat). Its INT-PR does
    not (fabric 1: 3.5 times the maj-cat's), so the maj-cat's is split by the grid's INT-PR; so is the approved A-PR, by the grid's AUTO PR (else its
    INT-PR), and the GRC of the day by the month's GRC. Split over the rows the table has (the last resort: their display budget), so nothing of a
    maj-cat is lost."""
    from .mis_pln_explorers import _AJP_FROM
    mon = ["%04d-%02d" % _month(day, n) for n in range(7)]
    w, m0, bud = "OVER (PARTITION BY g.MC, g.M)", mon[0], ("B_%04d%02d_" % _month(day, 0) + FINE[name][2] + "__BGT_DISP_Q") if FINE[name][2] else "S_MTD__SALE_Q"
    part = lambda *cs: "CASE " + " ".join(f"WHEN SUM({c}) {w} > 0 THEN {c} / NULLIF(SUM({c}) {w}, 0)" for c in cs) + f" ELSE 1 / COUNT(*) {w} END"   # noqa: E731
    grid = (f"SELECT TRIM(MAJ_CAT) AS MC, TRIM(GRID) AS RS, DEL_MONTH AS M, SUM(GREATEST(NVL(INT_PR_Q, 0), 0))::FLOAT AS IPR,"
            f" SUM(DEL_PEND_PO_QTY)::FLOAT AS PNQ, SUM(DEL_PEND_PO_VAL)::FLOAT AS PNV, SUM(GRC_MTD_QTY)::FLOAT AS G_MTD_Q, SUM(GRC_MTD_VAL)::FLOAT AS G_MTD_V,"
            f" SUM(GREATEST(NVL(AUTO_PR_Q, 0), 0))::FLOAT AS AW, SUM(GREATEST(NVL(GRC_MTD_QTY, 0), 0))::FLOAT AS GPOS FROM {T_PG}"
            f" WHERE GRID_TYPE = '{FINE[name][4]}' GROUP BY 1, 2, 3") if FINE[name][4] else (
            f"SELECT q.MC, s.RS, q.M, 0 AS IPR, q.PNQ * s.Y AS PNQ, q.PNV * s.Y AS PNV, q.GQ * s.Y AS G_MTD_Q, q.GV * s.Y AS G_MTD_V, 0 AS AW, 0 AS GPOS FROM"
            f" (SELECT TRIM(MAJ_CAT) AS MC, DEL_MONTH AS M, SUM(DEL_PEND_PO_QTY)::FLOAT AS PNQ, SUM(DEL_PEND_PO_VAL)::FLOAT AS PNV, SUM(GRC_MTD_QTY)::FLOAT AS GQ,"
            f" SUM(GRC_MTD_VAL)::FLOAT AS GV FROM {T_PP} GROUP BY 1, 2) q JOIN (SELECT MC, RS, IFF(SUM(SUM(BW)) OVER (PARTITION BY MC) > 0,"
            f" SUM(BW) / NULLIF(SUM(SUM(BW)) OVER (PARTITION BY MC), 0), 1 / COUNT(*) OVER (PARTITION BY MC)) AS Y FROM (SELECT MAJ_CAT AS MC, {_gk(GRID_KEY.get(name, FINE[name][0]))} AS RS,"
            f" GREATEST(NVL({bud}, 0), 0)::FLOAT AS BW FROM {name}) GROUP BY 1, 2) s ON s.MC = q.MC")
    return (f"SELECT g.MC, g.RS, g.M, d.IPR * {part('g.IPR', 'g.AW', 'g.BW')} AS IPR, g.PNQ, g.PNV, IFF(g.M = '{m0}', d.TDQ, 0) * {part('g.GPOS', 'g.BW')} AS G_TD_Q, IFF(g.M = '{m0}', d.TDV, 0) * {part('g.GPOS', 'g.BW')} AS G_TD_V, g.G_MTD_Q, g.G_MTD_V,"
            f" a.APR * {part('g.AW', 'g.IPR', 'g.BW')} AS APR FROM (SELECT k.MC, k.RS, k.M, k.BW, NVL(x.IPR, 0) AS IPR, NVL(x.PNQ, 0) AS PNQ, NVL(x.PNV, 0) AS PNV,"
            f" NVL(x.G_MTD_Q, 0) AS G_MTD_Q, NVL(x.G_MTD_V, 0) AS G_MTD_V, NVL(x.AW, 0) AS AW, NVL(x.GPOS, 0) AS GPOS FROM"
            f" (SELECT t.MC, t.RS, m.M, SUM(t.BW) AS BW FROM (SELECT MAJ_CAT AS MC, {_gk(GRID_KEY.get(name, FINE[name][0]))} AS RS, GREATEST(NVL({bud}, 0), 0)::FLOAT AS BW FROM {name}) t"
            f" CROSS JOIN ({' UNION ALL '.join(f'SELECT {chr(39)}{m}{chr(39)} AS M' for m in mon)}) m GROUP BY 1, 2, 3) k"
            f" LEFT JOIN ({grid}) x ON x.MC = k.MC AND x.RS = k.RS AND x.M = k.M) g"
            f" LEFT JOIN (SELECT TRIM(MAJ_CAT) AS MC, TO_CHAR(TO_DATE(MONTH_YEAR, 'MON-YYYY'), 'YYYY-MM') AS M, SUM(PUR_INIT_Q)::FLOAT AS APR"
            f" FROM {_AJP_FROM} GROUP BY 1, 2) a ON a.MC = g.MC AND a.M = g.M"
            f" LEFT JOIN (SELECT TRIM(MAJ_CAT) AS MC, DEL_MONTH AS M, SUM(INT_PR_Q)::FLOAT AS IPR, SUM(GRC_TD_QTY)::FLOAT AS TDQ, SUM(GRC_TD_VAL)::FLOAT AS TDV"
            f" FROM {T_PP} GROUP BY 1, 2) d ON d.MC = g.MC AND d.M = g.M")


def _pp_sql(day, name=NAME):
    from .mis_pln_explorers import _AJP_FROM
    mon = ["%04d-%02d" % _month(day, n) for n in range(7)]
    pick = lambda c, m: f"SUM(IFF(M = '{m}', NVL({c}, 0), 0))::FLOAT"   # noqa: E731
    cols = [f"{pick('PNV', m)} AS PNV{n}" for n, m in enumerate(mon)]
    for n, m in enumerate(mon[:6]):
        cols += [f"{pick(c, m)} AS {c}{n}" for c in ("IPR", "PNQ", "APR")]
    cols += [f"{pick(f'G_{w}_{k}', mon[0])} AS G_{w}_{k}" for w in ("TD", "MTD") for k in ("Q", "V")]
    z = ", ".join(f"0 AS {c}" for c in ("IPR", "PNQ", "PNV", "G_TD_Q", "G_TD_V", "G_MTD_Q", "G_MTD_V"))
    sql = f"SELECT MC, RS, {', '.join(cols)} FROM ({_pp_fine(day, name)}) GROUP BY 1, 2" if name in FINE else (
           f"SELECT MC, {', '.join(cols)} FROM (SELECT TRIM(MAJ_CAT) AS MC, DEL_MONTH AS M, INT_PR_Q AS IPR, DEL_PEND_PO_QTY AS PNQ, DEL_PEND_PO_VAL AS PNV,"
           f" GRC_TD_QTY AS G_TD_Q, GRC_TD_VAL AS G_TD_V, GRC_MTD_QTY AS G_MTD_Q, GRC_MTD_VAL AS G_MTD_V, 0 AS APR FROM {T_PP}"
           f" UNION ALL SELECT TRIM(MAJ_CAT), TO_CHAR(TO_DATE(MONTH_YEAR, 'MON-YYYY'), 'YYYY-MM'), {z}, PUR_INIT_Q FROM {_AJP_FROM}) GROUP BY 1")
    # A-OTB: each month takes over what the month before is short of
    sql = f"SELECT *, APR0 - PNQ0 - GREATEST(G_MTD_Q, 0) AS OTB0 FROM ({sql})"
    for n in range(1, 6):
        sql = f"SELECT *, LEAST(OTB{n - 1}, 0) + APR{n} - PNQ{n} AS OTB{n} FROM ({sql})"
    return sql


def with_helpers(src, need, have, day, name=NAME):
    """`src` + the helper columns `need`; no join adds or drops a row."""
    if not need:
        return src
    ex, fk = _exprs(have, day, name), _key(name) if name in FINE else None
    pk = GRID_KEY.get(name, fk)
    use = {ex[h][1] for h in need} - {None}
    if "pp" in use:   # the plan is by maj-cat: on one row of a maj-cat that has several
        gk = (f" {_gk(pk)} AS MDH_GK,") if fk else ""
        part = f", NVL({pk}, '')" if fk else ""   # outside the f-string below: the servers run Python 3.11, which cannot nest the same quote
        # 28-Dec-2026: the key last, so that two codes of a vendor with the same stock do not swap the plan from one query to the next
        src = f"(SELECT y.*,{gk} ROW_NUMBER() OVER (PARTITION BY MAJ_CAT{part} ORDER BY K_0001__STOCK_Q DESC NULLS LAST, SUB_DIV{', ' + fk if fk else ''}) AS MDH_RN FROM {src} y)"
    ys = sorted({y for h in need for y in re.findall(r"\bb\.Y_(\w+)", ex[h][0])})
    if ys:   # a row's share of its maj-cat; equal parts when no row has any
        w, al = "OVER (PARTITION BY " + ", ".join(f"NVL({k}, '')" for k in KEYS) + ")", _alias(name, day)
        mon = {k: "%04d%02d" % _month(day, n) for n, k in enumerate(("cm", "nm"))}
        v = {y: f"GREATEST(NVL({_put(SHARE[y][0].format(**mon), al)}, 0), 0)" for y in ys}
        src = "(SELECT y.*, " + ", ".join(f"IFF(SUM({v[y]}) {w} > 0, {v[y]}::FLOAT / NULLIF(SUM({v[y]}) {w}, 0), 1 / COUNT(*) {w}) AS Y_{y}" for y in ys) + f" FROM {src} y)"
    if fk and "st" in use:   # T_DC_MJ_SZ, _CLR: a maj-cat can have a NULL and a '' row; the stores' figure of the blank key goes on one of them
        ks = ", ".join(f"NVL({k}, '')" for k in KEYS + (fk,))
        src = f"(SELECT y.*, ROW_NUMBER() OVER (PARTITION BY {ks} ORDER BY K_0001__STOCK_Q DESC NULLS LAST, {fk}) AS MDH_RS FROM {src} y)"
    sql = f"SELECT b.*, {', '.join(f'{ex[h][0]} AS {h}' for h in sorted(need))} FROM {src} b"
    if "st" in use:
        sql += f" LEFT JOIN ({_st_sql(day, name)}) st ON " + " AND ".join(f"st.K{i} = NVL(b.{k}, '')" for i, k in enumerate(KEYS + ((fk,) if fk else ()))) + (" AND b.MDH_RS = 1" if fk else "")
    if "sm" in use:
        cm = "%04d%02d" % _month(day, 0)
        sql += (f" LEFT JOIN (SELECT {', '.join(f'NVL({k}, {chr(39) * 2}) AS K{i}' for i, k in enumerate(KEYS))}, SUM(D_{cm}__MODEL_FIX)::FLOAT AS S_MDL,"
                f" SUM(Q_ADP__FIXTURE)::FLOAT AS S_ALC FROM {mrst.NAME} GROUP BY 1, 2, 3, 4) sm ON " + " AND ".join(f"sm.K{i} = NVL(b.{k}, '')" for i, k in enumerate(KEYS)))
    if "j" in use:
        sql += f" LEFT JOIN {NAME} j ON " + " AND ".join(f"NVL(j.{k}, '') = NVL(b.{k}, '')" for k in KEYS)
    if "sc" in use:
        sql += f" LEFT JOIN (SELECT TRIM(MAJ_CAT) AS MC, MAX(MSH_MJ_STAT) AS STA FROM {scm.T_SNAP} GROUP BY 1) sc ON sc.MC = b.MAJ_CAT"
    if "pp" in use:
        sql += f" LEFT JOIN ({_pp_sql(day, name)}) pp ON pp.MC = b.MAJ_CAT AND b.MDH_RN = 1" + (" AND pp.RS = b.MDH_GK" if fk else "")
    return f"({sql})"


def notice(day, mtd_days):
    if not mtd_days or mtd_days == day.day:
        return None
    return (f"Check the sale and stock columns: the table's snapshot is for {day:%d-%b-%Y} ({day.day} days in the month), but its MTD sale holds {mtd_days} days."
            " SALE with its ACH% / GR%, GM, STOCK (stores, DCs, company), fill rate, short / excess, the STR of TD / TTL-ST / MSA / CO, CONTB% and PUR YTD"
            " are therefore of an older day until the table is loaded again. Budget, gondolas, average stock, the MTD / L-7D / L-30D STR and GP-PSF,"
            " INT-PR / A-PR / DEL-PND and PUR TD / MTD are not affected.")


def attach(ex, read, name=NAME):
    """Add the columns to the table's explorer: its catalogue and, only when one of them is shown, its FROM."""
    inner_meta, inner_src = ex.meta_fn, ex.source
    st, need, lock = {"m": None, "val": None, "day": None, "have": set()}, {}, threading.Lock()

    def meta(refresh=False):
        m = inner_meta(refresh)
        with lock:
            if st["m"] is m and st["val"] is not None:
                return st["val"]
            try:
                f, cat = mrst._facts(read, name), m["cat"]
                groups, by_id = {}, dict(cat["byId"])
                for _x, block, cid, label, fmt, sql, tip in columns(cat["cols"], f["day"], f["mtd_days"], name):
                    if cid.startswith("_d_"):
                        continue
                    by_id[cid] = col = {"id": cid, "label": label, "fmt": fmt, "sql": sql, "tip": tip}
                    need[cid] = helpers(sql)
                    groups.setdefault("MR-DC-MJ " + (block.split(" / ")[0] or "GENERAL"), []).append(col)
                more = [f"Gondolas, auto display MTD, last year's day and month to date, INT-PR, A-PR and the GRC of the day are kept by maj-cat, not by {FINE[name][1]}: here"
                        " they are split over its rows (the column's tip says by what), so they add up to the maj-cat."] if name in FINE else []
                if name in FINE and FINE[name][2] is None:
                    more.append(f"This table has no budget and no auto sale by {FINE[name][1]}: DISP MBQ / MBV, sale budget and AUTO columns are the maj-cat's, split by the"
                                f" {FINE[name][1]}'s share of the MTD sale qty. Read their short / excess and ACH% by {FINE[name][1]} as a guide, not as a plan.")
                if name in FINE and FINE[name][4] is None:
                    more.append(f"The PR-PO report has no {FINE[name][1]} either: INT-PR, A-PR, DEL-PND, A-OTB and PUR TD / MTD are the maj-cat's, split by the same share.")
                note = notice(f["day"], f["mtd_days"])
                val = dict(m, notices=list(m.get("notices") or []) + more + ([note] if note else []),
                           cat=dict(cat, groups=list(cat["groups"]) + [{"group": g, "cols": cs} for g, cs in groups.items()], byId=by_id))
                st.update(m=m, val=val, day=f["day"], have=set(cat["cols"]))
                return val
            except Exception as e:   # noqa: BLE001 - these columns never take the page down
                print(f"{ex.name}: MR-DC-MJ columns left out ({str(e)[:200]})", flush=True)
                return m

    def source(ready, keys=None):
        shown = [k for k in (keys or []) if k in need]
        base = inner_src(ready, keys)
        return with_helpers(base, set().union(*(need[k] for k in shown)), st["have"], st["day"], name) if shown else base

    def wide(src):
        """For the fast copy: `src` with every helper worked out, and which of them are the PR/PO and purchase plan's."""
        meta(True)   # of the table as it is now
        hs = set().union(*need.values()) if need else set()
        plan = {h for h, (_e, j) in _exprs(st["have"], st["day"], name).items() if j == "pp"} if hs else set()
        return with_helpers(src, hs, st["have"], st["day"], name), hs, plan

    ex.copy_wide = wide
    ex.meta_fn, ex.source, ex._src_keys = meta, fast.noted(ex, source, inner_src, need), True
    ex.row_source = None   # a row needs the helper columns too: its FROM is source(ready, keys)
