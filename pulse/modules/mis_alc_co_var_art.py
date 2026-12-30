"""ALC-CO-VAR-ART-REPORT (30-Dec-2026, Nikhil: "looking for variant article wise but showing here generic article number", "create separate preset"):
ALC-CO-ART-REPORT (mis_alc_co_art, the Excel CO-ART TEMPLATE) by variant article - one row per ARS session x variant, the same columns + VAR-ART and SZ.

/mis/sf-explorer?t=pulse.alc_co_var_art_report - no such table exists, the report is made of, all by variant:
    v    BRONZE.ARS_ST_VAR_ART          ALC-Q, I-ROD, description
    m    BRONZE.ARS_MSA_OP_CL_VAR_ART   V02, opening, hold and remaining MSA by DC, pack size, fabric; ALC-Q of a DC = opening - remaining MSA
    st   BRONZE.ET_STOCK_DATA           store stock by location at the stores of the run, and 0032 of the DCs, on the report date
    sl   BRONZE.DAY_WISE_ST_VAR_SALE    sale of the 30 days up to the report date
    bn   SILVER.V_DC_BIN_STOCK_CLASS_SNAP   V01 and processed GRT of the DCs, the newest snapshot before the run day
    gr dl   BRONZE.ET_GRC_DATA, BRONZE.LIPS   first / last receipt in DH24 / DW01, last delivery order of 30 days
    d    GOLD.DIM_PRODUCT_V2            vendor, MRP, season ...; the run's colour is its NEW_COLOR_CODE
These are the sources and rules of the nightly 04-CO-ART sheet (snowflake/alc-mrst/alc_gap_report.sql), which keeps them by article colour only.
Rows: every variant the run had, and those with store stock, a sale in the 30 days, or V01 / GRT / 0032 stock in a DC. The stock in transit has no source by variant: blank.
GAPS are rules for an article colour (MSA < 50 ...): worked out on its sum over the sizes, the same on each of them.
CHECKED for session 20261229_193139_474: ALC-Q = opening - remaining MSA on each of the run's 1,49,662 variants, 1,44,633 in all.
To undo: remove the covar lines of mis_sf_table, the name in mis_fast_copy.VIRTUAL, and this file.
"""
import collections
import re

from . import mis_alc_co_art as coart

NAME = "V2RETAIL.PULSE.ALC_CO_VAR_ART_REPORT"   # the page's key, not a table
GRAIN = ["ARS_SESSION", "VAR_ART"]
KEYS = {NAME: GRAIN}
LEVELS = collections.OrderedDict()
for _k, _v in coart.LEVELS.items():
    LEVELS[_k] = _v
    if _k == "GEN_ART":
        LEVELS["VAR_ART"], LEVELS["SZ"] = ("VAR-ART", "VAR_ART", None), ("SZ", "SZ", None)
_N = "TRY_TO_DOUBLE"
_LOC = {"S1": "0001", "S2": "0002", "S4": "0004", "S6": "0006", "S9": "0009", "S17": "0017"}
_DCS = {"F": "DH24", "K": "DW01", "B": "DK04"}
helpers = coart.helpers


def exprs():
    """{helper: its SQL on one row} - the names of mis_alc_co_art, so that its columns read them."""
    e = {h: f"NVL(st.{h}, 0)" for h in _LOC}
    e.update({f"{d}_UNP": f"st.{d}_UNP" for d in _DCS})
    e.update({f"{d}_{c}": f"bn.{d}_{c}" for d in _DCS for c in ("V01", "GRT")})
    e.update({h: f"sl.{h}" for h in ("TD", "MTD", "L7", "L30", "T30")})
    e.update({h: f"m.{h}" for h in ("F_V02", "K_V02", "B_V02", "F_OP", "K_OP", "F_REM", "K_REM", "H_OP", "H_A", "H_H", "H_R", "PAK", "F_AST", "K_AST",
                                    "F_SZ", "F_SZS", "K_SZ", "K_SZS")})
    z = lambda h: f"NVL({e[h]}, 0)"   # noqa: E731
    run = "DATEADD(DAY, 1, b.RD)"
    e.update(MRP=f"{_N}(d.MRP::VARCHAR)", ALC="v.ALC", IROD="v.IROD", ACC="s.ACC", SCH="s.SCH", SHORT="s.SHORT", CNT="s.CNT", K="s.K",
             KEY="b.MAJ_CAT || b.GEN_ART || b.CLR", AG1=f"DATEDIFF(DAY, gr.D1, {run})", AG2=f"DATEDIFF(DAY, gr.D2, {run})",
             DOA=f"IFF(dl.D IS NULL, 999, DATEDIFF(DAY, dl.D, {run}) + IFF(dl.D = {run}, 1, 0))", DODT="TO_CHAR(dl.D, 'DD-MM-YYYY')",
             STK=" + ".join(f"NVL(st.{h}, 0)" for h in _LOC))
    e["TST"] = e["STK"]
    e["REM"] = f"({z('F_REM')} + {z('K_REM')})"
    e["F_ALC"], e["K_ALC"] = f"({z('F_OP')} - {z('F_REM')})", f"({z('K_OP')} - {z('K_REM')})"
    e["AFT"] = f"({e['STK']} + {z('ALC')})"
    e["AFTP"], e["REMK"] = f"GREATEST({e['AFT']}, 0)", e["REM"]
    e["SZM"] = f"GREATEST({z('F_SZS')}, {z('K_SZS')})"
    of = "OVER (PARTITION BY b.ARS_SESSION, b.MAJ_CAT, b.GEN_ART, b.CLR)"   # the article colour: all its sizes
    alc, rem, stk = f"SUM({z('ALC')}) {of}", f"SUM({e['REM']}) {of}", f"SUM({e['STK']}) {of}"
    doa, last = f"MIN({e['DOA']}) {of}", f"NVL(MIN({e['AG2']}) {of}, 0)"
    e["G_DO"] = f"IFF(({doa} > 0 AND {doa} < 15) OR {alc} > 0 OR {last} <= 5 OR {rem} < 50 OR {z('SHORT')} < 1, 'OK', 'GAP')"
    e["G_AGE"] = f"IFF({z('SHORT')} > 1000 AND {last} > 15 AND {alc} = 0 AND {rem} > 50 AND {stk} = 0, 'NEED ALC IN ART', NULL)"
    e["G_MAN"] = (f"IFF({rem} > 0 AND (({rem} < 5 AND {alc} = 0) OR SUM({e['REM']}) OVER (PARTITION BY b.ARS_SESSION, b.MAJ_CAT) < 50), 'MANUAL ALC', NULL)")
    e["G_ROD"] = f"IFF(b.SEG = 'GM' OR b.CLR IN ('A_MIX', 'A') OR NVL(MAX(v.IROD) {of}, 0) <= 2, 'OK', 'GAP')"
    old = "'MSA AGING STOCK NOT DISPATCHED', 'OKAY'"
    e["G_HI"] = f"IFF({rem} > 0 AND {stk} = 0 AND {last} > 20, {old})"
    e["G_LO"] = f"IFF({rem} > 0 AND {stk} = 0 AND {last} < 20 AND {alc} = 0, {old})"
    return {"CAH_" + h: f"({x})" + ("" if h in {"DODT", "KEY", "K"} or h.startswith("G_") else "::FLOAT") for h, x in e.items()}


def from_sql(need, ex=None, sessions=coart.ALL_SESSIONS):
    """The report's FROM with the helper columns `need`. Every join has one row per session x variant (or per variant / maj-cat)."""
    ex = ex or exprs()
    sel = [f"{ex[h]} AS {h}" for h in sorted(need)]
    uses = " ".join(sel)
    on = lambda a: re.search(rf"\b{a}\.", uses)   # noqa: E731
    of = f"IN ({sessions})"
    ses = f"(SELECT ARS_SESSION AS S, MAX(REPORT_DATE)::DATE AS RD FROM {coart.SHEET} WHERE ARS_SESSION {of} GROUP BY 1)"
    q = lambda col, d, more="": f"SUM(IFF(RDC = '{d}'{more}, {_N}({col}), 0))"   # noqa: E731
    dc2 = {k: _DCS[k] for k in "FK"}
    msv = ("(SELECT SESSION_ID AS J_S, ARTICLE_NUMBER AS J_V, MAX(SEG) AS SEG, MAX(DIV) AS DIV, MAX(SUB_DIV) AS SUB_DIV, MAX(MAJ_CAT) AS MAJ_CAT, MAX(GEN_ART_NUMBER) AS GEN_ART,"
           f" MAX(CLR) AS CLR, MAX(SZ) AS SZ, MAX(FAB_MVGR_1) AS M1, MAX(FAB_MVGR_2) AS M2, MAX({_N}(PAK_SZ)) AS PAK, {q('V02_BEFORE_ALC', 'DK04')} AS B_V02, "
           + ", ".join(f"{q('V02_BEFORE_ALC', d)} AS {k}_V02, {q('OP_MSA_Q_USE_IN_ALC', d)} AS {k}_OP, {q('REM_MSA_Q', d)} AS {k}_REM,"
                       f" {q('REM_MSA_Q', d, more_ast)} AS {k}_AST, MAX(IFF(RDC = '{d}', 1, 0)) AS {k}_SZ, MAX(IFF(RDC = '{d}' AND {_N}(REM_MSA_Q) > 0, 1, 0)) AS {k}_SZS"
                       for k, d in dc2.items() for more_ast in [" AND SZ IN ('A', 'NA')"])
           + f", SUM({_N}(HOLD_INT)) AS H_OP, SUM({_N}(TD_ALC_FROM_HOLD_Q)) AS H_A, SUM({_N}(TD_HOLD_ALC_Q)) AS H_H, SUM({_N}(HOLD_AFT_ALC)) AS H_R"
           f" FROM {coart.MSV} WHERE SESSION_ID {of} GROUP BY 1, 2)")
    var = (f"(SELECT SESSION_ID AS J_S, VAR_ART AS J_V, SUM({_N}(ALC_Q)) AS ALC, MAX({_N}(MAX_I_ROD)) AS IROD FROM {coart.VAR} WHERE SESSION_ID {of} GROUP BY 1, 2)")
    dcs = ", ".join(f"'{d}'" for d in _DCS.values())
    locs = ", ".join(f"'{x}'" for x in _LOC.values())
    st = ("(SELECT x.S AS J_S, LTRIM(e.MATNR, '0') AS J_V, "
          + ", ".join(f"SUM(IFF(w.ST_CD IS NOT NULL AND e.LGORT = '{x}', e.LABST, 0)) AS {h}" for h, x in _LOC.items())
          + "".join(f", SUM(IFF(e.WERKS = '{d}' AND e.LGORT = '0032', e.LABST, 0)) AS {k}_UNP" for k, d in _DCS.items())
          + f", MAX(IFF((w.ST_CD IS NOT NULL AND e.LGORT IN ({locs}) OR e.WERKS IN ({dcs}) AND e.LGORT = '0032') AND e.LABST <> 0, 1, 0)) AS HAS"
          f" FROM V2RETAIL.BRONZE.ET_STOCK_DATA e JOIN {ses} x ON e.STOCK_DATE = x.RD"
          f" LEFT JOIN (SELECT DISTINCT ARS_SESSION, ST_CD FROM {coart.STMJ} WHERE ARS_SESSION {of}) w ON w.ARS_SESSION = x.S AND w.ST_CD = e.WERKS"
          f" WHERE e.LGORT IN ({locs}, '0032') AND e.STOCK_DATE IN (SELECT RD FROM {ses}) GROUP BY 1, 2)")
    day = lambda n: f"y.DT > DATEADD(DAY, -{n}, x.RD)"   # noqa: E731
    sl = (f"(SELECT x.S AS J_S, y.ARTICLE_NUMBER::VARCHAR AS J_V, SUM(IFF(y.DT = x.RD, y.SALE_Q, 0)) AS TD, SUM(IFF(y.DT >= DATE_TRUNC(MONTH, x.RD), y.SALE_Q, 0)) AS MTD,"
          f" SUM(IFF({day(7)}, y.SALE_Q, 0)) / 7 AS L7, SUM(IFF({day(30)}, y.SALE_Q, 0)) / 30 AS L30, SUM(IFF({day(30)}, y.SALE_Q, 0)) AS T30"
          f" FROM V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE y JOIN {ses} x ON y.DT <= x.RD AND y.DT > LEAST(DATEADD(DAY, -30, x.RD), DATEADD(DAY, -1, DATE_TRUNC(MONTH, x.RD)))"
          f" WHERE y.DT > (SELECT DATEADD(DAY, -32, MIN(RD)) FROM {ses}) AND y.SEG IN ('APP', 'GM') GROUP BY 1, 2)")
    snap = "V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS_SNAP"
    bn = ("(SELECT x.S AS J_S, y.ARTICLE::VARCHAR AS J_V, "
          + ", ".join(f"SUM(IFF(y.WERKS = '{d}' AND y.LGTYP = 'V01', y.QTY_TOTAL, 0)) AS {k}_V01, SUM(IFF(y.WERKS = '{d}' AND y.STK_STATUS = 'GRT STK', y.QTY_TOTAL, 0)) AS {k}_GRT"
                      for k, d in _DCS.items())
          + f" FROM {snap} y JOIN {ses} x ON y.SNAP_DATE = x.RD WHERE y.WERKS IN ({dcs}) AND (y.LGTYP = 'V01' OR y.STK_STATUS = 'GRT STK') AND y.QTY_TOTAL <> 0"
            f" AND y.SNAP_DATE IN (SELECT RD FROM {ses}) GROUP BY 1, 2)")
    key = lambda a: f"{a}.J_S = b.ARS_SESSION AND {a}.J_V = b.VAR_ART"   # noqa: E731
    # the product master: one row per variant
    dim = ("(SELECT LTRIM(MATNR, '0') AS J_V, SEG, DIV, SUB_DIV, MAJ_CAT, GEN_ART_NUMBER_TXT AS GEN_ART, GEN_ART_DESC, COALESCE(NULLIF(TRIM(NEW_COLOR_CODE), ''),"
           " TRIM(OLD_COLOR_CODE)) AS CLR, SIZE_1, MRP, REG_SEG, FIT, SSN, M_FAB_1, M_FAB_2, MERGE_VENDOR_CODE, MERGE_VENDOR_NAME FROM V2RETAIL.GOLD.DIM_PRODUCT_V2"
           " WHERE SEG IN ('APP', 'GM') AND GEN_ART_NUMBER_TXT IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY LTRIM(MATNR, '0') ORDER BY MATNR) = 1)")
    cte = (f"WITH m AS {msv}, st AS {st}, sl AS {sl}, bn AS {bn}, d AS {dim}, u AS (SELECT J_S, J_V FROM m UNION SELECT J_S, J_V FROM st WHERE HAS = 1 UNION SELECT J_S, J_V FROM sl WHERE T30 <> 0"
           " UNION SELECT J_S, J_V FROM bn)")
    base = ("(SELECT u.J_S AS ARS_SESSION, x.RD, u.J_V AS VAR_ART, NVL(m.SEG, d.SEG) AS SEG, NVL(m.DIV, d.DIV) AS DIV, NVL(m.SUB_DIV, d.SUB_DIV) AS SUB_DIV,"
            " NVL(m.MAJ_CAT, d.MAJ_CAT) AS MAJ_CAT, NVL(m.GEN_ART, d.GEN_ART) AS GEN_ART, NVL(m.CLR, d.CLR) AS CLR, NVL(m.SZ, d.SIZE_1) AS SZ"
            f" FROM u JOIN {ses} x ON x.S = u.J_S LEFT JOIN m ON m.J_S = u.J_S AND m.J_V = u.J_V LEFT JOIN d ON d.J_V = u.J_V WHERE m.J_V IS NOT NULL OR d.J_V IS NOT NULL)")
    dims = ["b.ARS_SESSION", "b.RD AS REPORT_DATE", "TO_VARCHAR(d.MERGE_VENDOR_CODE) AS MERG_V_CD", "d.MERGE_VENDOR_NAME AS MERG_V_NM", "b.SEG", "b.DIV", "b.SUB_DIV", "b.MAJ_CAT",
            "b.GEN_ART", "b.VAR_ART", "b.SZ", "d.GEN_ART_DESC AS ART_DESC", "b.CLR", "p.SZ_APP", "d.REG_SEG AS RNG_SEG", "NVL(m.M1, d.M_FAB_1) AS FAB_MVGR_1",
            "NVL(m.M2, d.M_FAB_2) AS FAB_MVGR_2", "d.FIT AS M_FIT", "j.MJ_STS AS MAJ_STAT", "d.SSN",
            "'https://articlemaster.v2retail.net/' || b.GEN_ART || '.jpg' AS PIC_URL"]
    sql = (f"{cte} SELECT {', '.join(dims + sel)} FROM {base} b LEFT JOIN d ON d.J_V = b.VAR_ART LEFT JOIN m ON {key('m')}"
           f" LEFT JOIN (SELECT MAJ_CAT, MAX(SZ_APP) AS SZ_APP FROM {coart.MST}SZ_APP GROUP BY 1) p ON p.MAJ_CAT = b.MAJ_CAT"
           f" LEFT JOIN (SELECT MAJ_CAT, MAX(MJ_STS) AS MJ_STS FROM {coart.MST}MAJCAT GROUP BY 1) j ON j.MAJ_CAT = b.MAJ_CAT")
    for a, text in (("v", var),):
        if on(a):
            sql += f" LEFT JOIN {text} {a} ON {key(a)}"
    for a in ("st", "sl", "bn"):
        if on(a):
            sql += f" LEFT JOIN {a} ON {key(a)}"
    if on("gr"):
        sql += (f" LEFT JOIN (SELECT x.S AS J_S, LTRIM(y.MATNR, '0') AS J_V, MIN(y.BUDAT)::DATE AS D1, MAX(y.BUDAT)::DATE AS D2 FROM V2RETAIL.BRONZE.ET_GRC_DATA y"
                f" JOIN {ses} x ON y.BUDAT <= x.RD WHERE y.WERKS IN ('DH24', 'DW01') AND y.BWART = '101' GROUP BY 1, 2) gr ON {key('gr')}")
    if on("dl"):
        sql += (f" LEFT JOIN (SELECT x.S AS J_S, y.J_V, MAX(y.D) AS D FROM (SELECT LTRIM(MATNR, '0') AS J_V, TRY_TO_DATE(ERDAT, 'YYYYMMDD') AS D FROM V2RETAIL.BRONZE.LIPS"
                f" WHERE WERKS IN ('DH24', 'DW01') AND ERDAT >= (SELECT TO_CHAR(DATEADD(DAY, -30, MIN(RD)), 'YYYYMMDD') FROM {ses}) GROUP BY 1, 2) y"
                f" JOIN {ses} x ON y.D <= DATEADD(DAY, 1, x.RD) AND y.D >= DATEADD(DAY, -29, x.RD) GROUP BY 1, 2) dl ON {key('dl')}")
    if on("s"):
        sql += coart.short_join(sessions)
    return f"({sql})"


def columns(_name=NAME):
    """mis_alc_co_art's columns with VAR-ART and SZ after GEN-ART, and what differs by variant."""
    blank = {"CA_INTRA", "CA_HINT", "CA_PRD", "CA_PRH", "CA_STO"}
    of_sizes = "\nthe check of the article colour, all its sizes together: the same on each size"
    tips = {"CA_AG1": "Days since the variant's first receipt in DH24 / DW01; total = average of the variants",
            "CA_AG2": "Days since the variant's last receipt in DH24 / DW01; total = average of the variants",
            "CA_DODT": "Date of the variant's last delivery order from DH24 / DW01 in the last 30 days",
            "CA_DOA": "Days since the variant's last delivery order from DH24 / DW01; 999 = none in the last 30 days; total = average of the variants",
            "CA_TST": "= ST-STK-Q: the stock in transit is not known by variant", "CA_PAK": "Pack size of the variant\nsource: ARS_MSA_OP_CL_VAR_ART",
            "CA_IROD": "MAX_I_ROD of the run; blank when the variant was not looked at for any store\nsource: ARS_ST_VAR_ART"}
    out = []
    for xl, block, cid, label, fmt, sql, tip in coart.columns():
        if cid in blank:
            fmt, sql, tip = "f", "CAST(NULL AS VARCHAR)", f"{label.replace(chr(10), ' ')} - no source yet by variant article (blank)"
        elif cid in ("CA_B_V01", "CA_B_GRT", "CA_B_UNP"):   # the bin snapshot and the stock table have DK04 too
            what = {"V01": "V01 stock", "GRT": "processed GRT stock", "UNP": "stock in 0032"}[cid[5:]]
            fmt, sql, tip = "q", f"SUM(CAH_{cid[3:]})", f"SUM({what} of DK04)"
        elif re.match(r"CA_[FK]_SZ$", cid):
            tip = f"1 = the variant is in the MSA of {_DCS[cid[3]]}; a total counts the sizes"
        elif re.match(r"CA_[FK]_SZS$", cid):
            tip = f"1 = the variant has MSA stock left in {_DCS[cid[3]]}; a total counts the sizes"
        elif cid.startswith("CA_G_"):
            tip = tip.replace("\nblank on a total", of_sizes + "\nblank on a total")
        out.append((xl, block, cid, label, fmt, sql, tips.get(cid, tip.replace("source: ARS_MSA_OP_CL_GEN_CLR", "source: ARS_MSA_OP_CL_VAR_ART"))))
        if cid == "_d_GEN_ART":
            out += [("G", "", "_d_VAR_ART", "VAR-ART", "", "", ""), ("G", "", "_d_SZ", "SZ", "", "", "")]
    return out


NOTES = ["One row per variant article of the company: those the run had, and those with store or DC stock or a sale in the last 30 days. Same layout as ALC-CO-ART-REPORT"
         " (one row per article colour).",
         "Stock in transit (INTRA, PRD, STO) is not available by variant article, so TTL ST-STK is the stock in the stores. The GAPS checks are of the article colour,"
         " all sizes together. The short columns are of the maj-cat.",
         "V01 and processed GRT stock come from the daily bin snapshot, which is kept for a few days only: older sessions show 0."]


def build(read, connect, _safe, prefix, cfg_table):
    # the stock, sale and receipt tables change all day, but the report reads them for the report date only: a copy need not be made again for them
    return coart.make(read, connect, prefix, cfg_table, NAME, columns(), exprs(), from_sql, LEVELS, GRAIN, [coart.SHEET, coart.STMJ, coart.VAR, coart.MSV], NOTES,
                      "BRONZE.ARS_ST_VAR_ART, ARS_MSA_OP_CL_VAR_ART, ET_STOCK_DATA and DAY_WISE_ST_VAR_SALE", wait=20)   # Snowflake itself takes ~25 s
