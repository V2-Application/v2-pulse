"""The "MR-ST NIKHIL" layout on the report of the Snowflake table REPORTING.T_ST_MJ (24-Dec-2026, Nikhil: "use this layout, column
sequence, grouping in this report as is").

mis_mrst_scm.columns() makes the Excel's columns (MS_*, same ids, headings, blocks and formulas as on the ST-MJ Explorer); here they
read T_ST_MJ. What that table does not have is joined, only for a query that shows a column needing it:
    store fields (zone, region, state, RDC, territory, old / new) and the store's installed fixtures     PULSE.STMJ_EXP, by store
    the plan / last year / allocation helpers MSH_*                                  PULSE.STMJ_SCM_X, by store x maj-cat
    STR, GP PSF, area and average stock of the windows    the table's own TR_ columns (its W_ and S_ columns can be of an older day);
                                                          the area and pieces of TD, which it lacks, from PULSE.STMJ_EXP
RANGE SEGMENTS (24-Dec-2026, Nikhil: "do with this st-mj-rng seg report as well"): T_ST_MJ_RNG_SEG has a row per store x maj-cat x
range segment (REG_SEG: E / V / P / SP); T_ST_MJ_CLR ("st-mj-clr report as well") one per store x maj-cat x colour,
T_ST_MJ_SZ ("st-mj-sz report as well") one per store x maj-cat x size,
T_ST_MJ_FAB_MVGR1 / _MVGR2 ("ST-MJ-FAB-MAIN-MVGR1 / 2 report as well") one per store x maj-cat x main fabric,
T_ST_MJ_FIT ("ST_MJ_FIT report as well") one per store x maj-cat x fit,
T_ST_MJ_MRP ("ST_MJ_MRP report as well") one per store x maj-cat x MRP and
T_ST_MJ_WEAVE_01 / _02 ("ST-MJ-WEAVE1 / 2 report as well") one per store x maj-cat x weave; these three have no budget and auto columns, those are split too.
T_ST_MJ_MERGE_VND (28-Dec-2026) one per store x maj-cat x vendor. T_ST_MJ_PATTERN lacks the TR_ columns: only mis_st_grid reads it.
Sale, stock, budget, auto sale, auto qty, STR, PSF and area are its own, by segment / colour. A figure
that exists only by maj-cat (gondolas, model fixtures, allocation, last year's days ...) is SPLIT over the maj-cat's
segments / colours, so that it adds up to the maj-cat: by the segments' share of the budget display (plan figures), of the auto qty (auto fixtures),
of the 0001 stock (stock figures) or of the LYSP month sale (last year's sale). Those columns say so in their tip.
Only these eleven tables' explorers are changed (mis_sf_table._build). To undo: remove the spec() / attach() lines there and this file.
"""
import datetime
import re
import threading

from . import mis_fast_copy as fast
from . import mis_mrst_scm as scm

NAME = "V2RETAIL.REPORTING.T_ST_MJ"
STORE = [("ZONE", "Zone"), ("REG", "Region"), ("STATE", "State"), ("RDC_CD", "RDC"), ("AREA", "Area"), ("OLD_NEW", "Old / new store")]
SEG_NAME, CLR_NAME, SZ_NAME, FAB_NAME, FAB2_NAME, FIT_NAME, MRP_NAME, WEAVE_NAME, WEAVE2_NAME, VND_NAME, PAT_NAME = (
    f"{NAME}_{t}" for t in ("RNG_SEG", "CLR", "SZ", "FAB_MVGR1", "FAB_MVGR2", "FIT", "MRP", "WEAVE_01", "WEAVE_02", "MERGE_VND", "PATTERN"))
# the tables finer than store x maj-cat: (their extra key, its word, the tag in the B_ budget columns, the tag in the I_ auto columns;
# None = the table has no budget / auto columns: the maj-cat's are split by the MTD sale qty)
FINE = {SEG_NAME: ("REG_SEG", "range segment", "RNG_SEG", "SEG"), CLR_NAME: ("NEW_COLOR_CODE", "colour", "CLR", "CLR"),
        SZ_NAME: ("NEW_SIZE_DESC", "size", "SZ", "SZ"), FAB_NAME: ("M_FAB_MAIN_MVGR_1", "fabric", "MVGR1", "YRN"),
        FAB2_NAME: ("M_FAB_MAIN_MVGR_2", "fabric (MVGR-2)", "MVGR2", "WVE"),
        FIT_NAME: ("M_FIT", "fit", "FIT", "FIT"), MRP_NAME: ("MRP", "MRP", None, None),
        WEAVE_NAME: ("M_WEAVE_01", "weave", None, None), WEAVE2_NAME: ("M_WEAVE_02", "weave (WEAVE-2)", None, None),
        VND_NAME: ("MERGE_VENDOR_CODE", "vendor", "VND", "VND"), PAT_NAME: ("M_PATTERN", "pattern", None, None)}
FINE_NEED = {"ST_CD", "MAJ_CAT", "SNAPSHOT_DATE", "S_MTD__SALE_V", "K_0001__STOCK_Q", "S_LYSP_MONTH__SALE_V", "TR_TD__TTL_AREA", "TR_TD__AVG_GP_PSF"}
NEED = {"ST_CD", "MAJ_CAT", "SNAPSHOT_DATE", "S_MTD__SALE_V", "K_0001__STOCK_Q", "TR_L7D__TTL_AREA", "TR_TD__AVG_GP_PSF"}
_WINS = ("TD", "L7D", "L30D", "MTD")
# 29-Dec-2026 (Nikhil: "add these columns in st-mj and store grid level reports"): the DC report's TTL-MSA V02 and TTL-PRO GRT, by maj-cat (x the
# finer key, which the DC tables call the same). No DC table has the pattern: empty there.
DC_NAME = "V2RETAIL.REPORTING.T_DC_MJ"
DC_OF = {NAME: DC_NAME, SEG_NAME: DC_NAME + "_RNG_SEG", CLR_NAME: DC_NAME + "_CLR", SZ_NAME: DC_NAME + "_SZ", FAB_NAME: DC_NAME + "_FAB_MVGR_01",
         FAB2_NAME: DC_NAME + "_FAB_MVGR_02", FIT_NAME: DC_NAME + "_FIT", MRP_NAME: DC_NAME + "_MRP", WEAVE_NAME: DC_NAME + "_WEAVE_01",
         WEAVE2_NAME: DC_NAME + "_WEAVE_02", VND_NAME: DC_NAME + "_MERGE_VND"}
DC_STK = {f"{h}_{k}": " + ".join(f"NVL(K_MSA_{p}_{b}__STOCK_{k}, 0)" for p in ("DH24", "DW01", "DK04")) for h, b in (("MSA", "F1"), ("PG", "G1")) for k in ("V", "Q")}


def _own():
    """{the column columns() asks for: (helper name, its expression)} - b = T_ST_MJ, e = STMJ_EXP by key, s = by store."""
    out = {"D__ST_INSTALLED_FIX": ("MSH_ST_INST", "s.INST"),
           "V_PV__STORE-HUB-SIT-QTY": ("MSH_SIT_Q", "b.V_PV__STORE_HUB_SIT_QTY"),
           "V_PV__STORE-HUB-SIT-VAL": ("MSH_SIT_V", "b.V_PV__STORE_HUB_SIT_VAL")}
    for w in _WINS:
        area = "e.TD_AREA" if w == "TD" else f"b.TR_{w}__TTL_AREA"
        out[f"W_{w}__STR"] = (f"MSH_W_{w}_STR", f"b.TR_{w}__0001_AVG_STR")
        out[f"W_{w}__AVG_AREA"] = (f"MSH_W_{w}_AREA", area)
        out[f"W_{w}__AVG_GM_V"] = (f"MSH_W_{w}_GM", f"(b.TR_{w}__AVG_GP_PSF * {area})::FLOAT")
        out[f"W_{w}__AVG_SALE_Q"] = (f"MSH_W_{w}_SQ", "e.TD_Q" if w == "TD" else f"b.TR_{w}__PER_AVG_SALE_Q")
        if w != "TD":
            out[f"W_{w}__AVG_STK_Q"] = (f"MSH_W_{w}_KQ", f"b.TR_{w}__0001_AVG_STK_Q")
    return out


OWN = _own()
SPLIT = {"P1": "the budget display of the month", "P2": "the budget display of next month", "A": "the auto qty L7D", "K": "the 0001 stock",
         "S": "the LYSP month sale"}


def _split_word(name, y):
    return "the MTD sale qty" if FINE[name][2] is None and y in ("P1", "P2", "A") else SPLIT[y]


def _own_fine(name, day, have):
    """_own() of a FINE table: j = T_ST_MJ by store x maj-cat, b.Y_* = the row's share of its maj-cat (see _shares)."""
    (_k, _word, bt, it), (cm, nm) = FINE[name], scm._months(day)
    out = {"D__ST_INSTALLED_FIX": "s.INST",
           "Q_ADP__DISP_Q": "j.Q_ADP__DISP_Q * b.Y_P1", "Q_ADP__FIXTURE": "j.Q_ADP__FIXTURE * b.Y_P1",
           "Q_ADP__DISP_CONSIDERATION": "j.Q_ADP__DISP_CONSIDERATION", "Q_ADP__ACC_DENSITY": "j.Q_ADP__ACC_DENSITY",
           # gondolas = pieces / density: the segment's own auto qty
           f"L_{cm}__AUTO_FIX_L7D": f"b.I_{cm}_{it}__L7D_AUTO_QTY / NULLIF(x.MSH_DEN, 0)"}
    if "SSN" not in have:
        out["SSN"] = "j.SSN"
    # stock figures: the table's own where it has them, else the maj-cat's split by the 0001 stock
    for c in ("V_PV__STORE-HUB-SIT-QTY", "V_PV__STORE-HUB-SIT-VAL", "V_PV__ST_STO_PEN_QTY", "K_SDC_V01__STOCK_Q", "K_SDC_V01__STOCK_V",
              "K_LQ_V02__STOCK_Q", "K_LQ_V02__STOCK_V"):
        mine = c.replace("-", "_")   # the name mis_sf_table reads it under
        if mine not in have:
            out[c] = f'j."{c}" * b.Y_K'
        elif mine != c:
            out[c] = f"b.{mine}"
    for w in ("MTD", "L30D"):
        out[f"L_{cm}__AUTO_FIX_{w}"] = f"j.L_{cm}__AUTO_FIX_{w} * b.Y_A"
    out[f"L_{cm}__TRANSFER_QTY"] = f"j.L_{cm}__TRANSFER_QTY * b.Y_P1"
    for m, y in ((cm, "P1"), (nm, "P2")):
        out[f"L_{m}__GANDOLA"] = f"j.L_{m}__GANDOLA * b.Y_{y}"
        out[f"D_{m}__MODEL_FIX"] = f"j.D_{m}__MODEL_FIX * b.Y_{y}"
        for a, c in (("SALE_BGT_Q", "SALE_Q"), ("SALE_BGT_V", "SALE_V"), ("DISPLAY", "DISP_Q"), ("DISPLAY_V", "DISP_V")):
            out[f"L_{m}__{a}"] = f"b.B_{m}_{bt}__BGT_{c}"
        out[f"D_{m}__AUTO_SALE_V"], out[f"D_{m}__AUTO_SALE_Q"] = f"b.I_{m}_{it}__AUTO_SALE_VAL_TTL", f"b.I_{m}_{it}__AUTO_SALE_QTY_TTL"
    if bt is None:   # no budget / auto columns by this key: the maj-cat's, split
        out[f"L_{cm}__AUTO_FIX_L7D"] = f"j.L_{cm}__AUTO_FIX_L7D * b.Y_A"
        for m, y in ((cm, "P1"), (nm, "P2")):
            for c in (f"L_{m}__SALE_BGT_Q", f"L_{m}__SALE_BGT_V", f"L_{m}__DISPLAY", f"L_{m}__DISPLAY_V", f"D_{m}__AUTO_SALE_V", f"D_{m}__AUTO_SALE_Q"):
                out[c] = f"j.{c} * b.Y_{y}"
    for w in _WINS:
        out[f"W_{w}__STR"], out[f"W_{w}__AVG_AREA"] = f"b.TR_{w}__0001_AVG_STR", f"b.TR_{w}__TTL_AREA"
        out[f"W_{w}__AVG_GM_V"] = f"(b.TR_{w}__AVG_GP_PSF * b.TR_{w}__TTL_AREA)::FLOAT"
        out[f"W_{w}__AVG_SALE_Q"], out[f"W_{w}__AVG_STK_Q"] = f"b.TR_{w}__PER_AVG_SALE_Q", f"b.TR_{w}__0001_AVG_STK_Q"
    # a segment's / colour's daily average is over the days IT sold: they do not add up to the maj-cat's. Here: over the maj-cat's days
    for w in ("LAST_6MONTH", "LYSP_SSN", "LYSP_MONTH"):
        for k in ("SALE_V", "SALE_Q", "GM_V"):
            out[f"S_{w}__AVG_{k}"] = f"(b.S_{w}__{k} * j.S_{w}__AVG_{k} / NULLIF(j.S_{w}__{k}, 0))::FLOAT"
    return {c: ("MSH_O_" + re.sub(r"\W", "_", c), e) for c, e in out.items()}


# the snapshot's helpers that are quantities of the whole maj-cat -> the share that splits them
_SNAP_SPLIT = dict({"MSH_LY_STK_Q": "K", "MSH_LY_STK_V": "K", "MSH_AFT_Q": "K", "MSH_AFT_MBQ": "P1", "MSH_LY_FIX": "P1", "MSH_LY_DISP": "P1"},
                   **{h: "S" for h in scm.JOINS["ly"]})


def _shares(name, day):
    (_k, _word, bt, it), (cm, nm) = FINE[name], scm._months(day)
    if bt is None:
        return {"P1": "S_MTD__SALE_Q", "P2": "S_MTD__SALE_Q", "A": "S_MTD__SALE_Q", "K": "K_0001__STOCK_Q", "S": "S_LYSP_MONTH__SALE_V"}
    return {"P1": f"B_{cm}_{bt}__BGT_DISP_Q", "P2": f"B_{nm}_{bt}__BGT_DISP_Q", "A": f"I_{cm}_{it}__L7D_AUTO_QTY",
            "K": "K_0001__STOCK_Q", "S": "S_LYSP_MONTH__SALE_V"}


def own(name, day, have):
    """{column columns() asks for: (helper, expression)} of a table; a month column the table does not have is left out (empty)."""
    if name not in FINE:
        return OWN
    ok = lambda e: all(c in have for c in re.findall(r"\bb\.(?!Y_)(\w+)", e))   # noqa: E731
    return {c: v for c, v in _own_fine(name, day, have).items() if ok(v[1])}


def exprs(name, mine, have=(), day=None):
    """{helper: expression} that differ from the snapshot's own column."""
    out = {h: e for h, e in mine.values()}
    if name in FINE:
        out.update({h: f"x.{h} * b.Y_{y}" for h, y in _SNAP_SPLIT.items()})
    if name in DC_OF:
        out.update({f"MSH_DC_{h}": f"dc.{h}" for h in ("K", *DC_STK)})
    if day:   # CONTB%: the row's figure and the store's whole
        whole = "MAJ_CAT" if name in FINE else "SUB_DIV"
        for k, col, _lb, _what in _contb(day):
            e = mine[col][1] if col in mine else f"b.{col}" if col in have else None
            if e and whole in have:
                out[f"MSH_CC_{k}"] = f"({e})::FLOAT"
                out[f"MSH_CT_{k}"] = f"(SUM({e}) OVER (PARTITION BY b.ST_CD, NVL(b.{whole}, '')))::FLOAT"
    return out


def _contb(day):
    """[(key, the column columns() asks for, heading, words)] of the CONTB% block: the DC report's (mis_mrdc_mj), less MSA and
    purchase, which no store has."""
    cm, m0 = scm._months(day)[0], scm.MON[day.month - 1]
    return [("STK", "K_0001__STOCK_Q", "0001\nSTK-Q", "0001 stock qty"), ("MTD", "S_MTD__SALE_V", "SALE\nMTD-V", "MTD sale value"),
            ("YTD", "S_YTD__SALE_V", "SALE\nYTD-V", "YTD sale value"), ("BGT", f"L_{cm}__SALE_BGT_V", "SALE\nBGT-V", f"{m0} sale budget"),
            ("DISP", f"L_{cm}__DISPLAY", "DISP\nBGT-Q", f"{m0} display budget")]


def _contb_cols(name, day):
    """28-Dec-2026 (Nikhil: CONTB% "in st-mj level as we have done dc-mj level"): a finer table's row as a share of its maj-cat IN
    ITS STORE, T_ST_MJ's maj-cat as a share of its sub-division in its store. Only when the rows are of one store and one such whole."""
    whole, word = ("MAJ_CAT", "maj-cat") if name in FINE else ("SUB_DIV", "sub-division")
    one = " AND ".join(f"MIN(NVL({c}, '')) = MAX(NVL({c}, ''))" for c in ("ST_CD", whole))
    return [("", "CONTB%", f"MS_CT_{k}", lb, "p", f"100 * SUM(MSH_CC_{k}) / NULLIF(IFF({one}, MAX(MSH_CT_{k}), NULL), 0)",
             f"Share of the row in the {what} of its {word} in the same store (blank on a total of several stores or {word}s)")
            for k, _col, lb, what in _contb(day)]


def dc_stock(h):
    """(heading, fmt, SQL, tip) of a DC stock column. Every store's row carries the same company figure, so a total takes each maj-cat (x key) once:
    SUM(DISTINCT key number and figure in one whole number) less the key numbers. Whole numbers: exact in Snowflake and in the fast copy."""
    k, v = "CAST(MSH_DC_K AS BIGINT) * 100000000000", f"MSH_DC_{h}"
    what, lb = ("MSA V02", "TTL-MSA\nV02-") if h[:3] == "MSA" else ("Processed GRT", "TTL-PRO\nGRT-")
    unit = "QTY" if h[-1] == "Q" else "VAL"
    return (lb + unit, h[-1].lower(), f"SUM(DISTINCT {k} + CAST({v} AS BIGINT)) - SUM(DISTINCT IFF({v} IS NULL, NULL, {k}))",
            f"{what} {unit.lower()} of the DCs FRK + KOL + BGLR, as in the DC-MJ report. It is the company's stock, not the store's: every store shows"
            " the same figure, and a total counts it once, not once per store")


def _dc_cols():
    """{id: its row} of the four, for columns()."""
    out = {}
    for cid, h in (("MS_MSA_V", "MSA_V"), ("MS_PGRT_V", "PG_V"), ("MS_MSA_Q", "MSA_Q"), ("MS_PGRT_Q", "PG_Q")):
        lb, fmt, sql, tip = dc_stock(h)
        out[cid] = ("", "ST-STK-" + h[-1], cid, lb, fmt, sql, tip)
    return out


def spec(name, have):
    """The store fields to add to this table's explorer, or None when the layout is not for it."""
    if not (name == NAME and NEED <= have or name in FINE and FINE_NEED | {FINE[name][0]} <= have):
        return None
    return [(c, lab) for c, lab in [("ST_NM", "ST_NM")] + STORE if c not in have]   # a field the table has itself stays its own


def _bare(sql, mine):
    """columns()' SQL on the helper names, without quotes (the engine turns COUNT(X) of an unquoted name into a row's value)."""
    return re.sub(r'"([^"]+)"', lambda m: mine[m.group(1)][0] if m.group(1) in mine else m.group(1), sql)


def columns(have, day, name=NAME):
    """scm.columns() for the table (its columns `have`) on `day`; a split figure says so in its tip."""
    mine = own(name, day, have)
    ex, out = exprs(name, mine, have, day), []
    cols = scm.columns(set(have) | set(mine), {"as_of": str(day)})
    if name in FINE or "SUB_DIV" in have:
        at = 1 + max(i for i, c in enumerate(cols) if c[1] == "GM-%")   # after GM-%, as in the DC report
        cols[at:at] = _contb_cols(name, day)
    dc = _dc_cols()
    cols = [x for c in cols for x in ([(c[0], *dc[c[2]][1:]), dc[c[2].replace("MSA", "PGRT")]] if c[2] in dc else [c])]
    for xl, block, cid, label, fmt, sql, tip in cols:
        sql = _bare(sql, mine)
        by = sorted({y for h in scm.helpers(sql) for y in re.findall(r"b\.Y_(\w+)", ex.get(h, ""))})
        if by:
            tip += "\nkept by maj-cat, not by " + FINE[name][1] + ": split over its rows by their share of " + " / ".join(dict.fromkeys(_split_word(name, y) for y in by))
        out.append((xl, block, cid, label, fmt, sql, tip))
    return out


def with_store(src, add=None):
    """`src` with the store fields; one row per store is joined, so no row is added or lost."""
    add = add or STORE
    return (f"(SELECT b0.*, {', '.join('s0.' + c for c, _l in add)} FROM {src} b0 LEFT JOIN (SELECT ST_CD AS J_ST,"
            f" {', '.join(f'MAX({c}) AS {c}' for c, _l in add)} FROM {scm.T_DATA} GROUP BY 1) s0 ON s0.J_ST = b0.ST_CD)")


def with_helpers(src, need, snap, ex=None, day=None, name=NAME):
    """`src` + the helper columns `need`. snap = the columns STMJ_SCM_X has: one it lacks is empty instead of failing the page."""
    if not need:
        return src
    ex = exprs(NAME, OWN) if ex is None else ex
    sel, used = [], []
    for h in sorted(need):
        e = ex.get(h) if h not in _SNAP_SPLIT or h in snap else None
        e = e or (f"x.{h}" if h in snap else f"NULL::{'VARCHAR' if h in scm.TEXT else 'FLOAT'}")
        used.append(e)
        sel.append(f"{e} AS {h}")
    uses = " ".join(used)
    ys = sorted(set(re.findall(r"\bb\.Y_(\w+)", uses)))
    if ys:
        w, col = "OVER (PARTITION BY ST_CD, MAJ_CAT)", _shares(name, day)
        v = {y: f"GREATEST(NVL({col[y]}, 0), 0)" for y in ys}
        src = ("(SELECT y.*, " + ", ".join(f"IFF(SUM({v[y]}) {w} > 0, ({v[y]})::FLOAT / NULLIF(SUM({v[y]}) {w}, 0), 1 / COUNT(*) {w}) AS Y_{y}" for y in ys)
               + f" FROM {src} y)")
    sql = f"SELECT b.*, {', '.join(sel)} FROM {src} b"
    js = sorted(set(re.findall(r'\bj\.("[^"]+"|\w+)', uses)))
    if js:   # quantities of a key's (rare) double rows add up, its rates and texts are one value
        agg = lambda c: "MAX" if c in ("SSN", "Q_ADP__DISP_CONSIDERATION", "Q_ADP__ACC_DENSITY") else "SUM"   # noqa: E731
        sql += (f" LEFT JOIN (SELECT ST_CD AS J_ST, MAJ_CAT AS J_MC, {', '.join(f'{agg(c)}({c}) AS {c}' for c in js)} FROM {NAME}"
                " GROUP BY 1, 2) j ON j.J_ST = b.ST_CD AND j.J_MC = b.MAJ_CAT")
    if "x." in uses:
        sql += f" LEFT JOIN {scm.T_SNAP} x ON x.ST_CD = b.ST_CD AND x.MAJ_CAT = b.MAJ_CAT"
    if "e." in uses:
        sql += (f" LEFT JOIN (SELECT ST_CD AS J_ST, MAJ_CAT AS J_MC, MAX(W_TD__AVG_AREA) AS TD_AREA, MAX(W_TD__AVG_SALE_Q) AS TD_Q"
                f" FROM {scm.T_DATA} GROUP BY 1, 2) e ON e.J_ST = b.ST_CD AND e.J_MC = b.MAJ_CAT")
    if "dc." in uses:   # one row per maj-cat (x key): no row is added
        fk = f"NVL(TRIM({FINE[name][0]}::VARCHAR), '')" if name in FINE else "''"
        sql += (f" LEFT JOIN (SELECT MAJ_CAT AS J_MC, {fk} AS J_FK, ROW_NUMBER() OVER (ORDER BY MAJ_CAT, {fk}) AS K,"
                f" {', '.join(f'ROUND(SUM({e})) AS {h}' for h, e in DC_STK.items())} FROM {DC_OF[name]} GROUP BY 1, 2) dc"
                f" ON dc.J_MC = b.MAJ_CAT AND dc.J_FK = {fk.replace('TRIM(', 'TRIM(b.') if name in FINE else fk}")
    if "s." in uses:
        sql += f" LEFT JOIN (SELECT ST_CD AS J_ST, MAX(D__ST_INSTALLED_FIX) AS INST FROM {scm.T_DATA} GROUP BY 1) s ON s.J_ST = b.ST_CD"
    return f"({sql})"


def sides(name):
    """[(table, its columns)] that with_helpers() joins: a fast copy (mis_fast_copy) keeps them beside the table."""
    out = [(scm.T_DATA, "ST_CD, MAJ_CAT, W_TD__AVG_AREA, W_TD__AVG_SALE_Q, D__ST_INSTALLED_FIX"), (scm.T_SNAP, "*")]
    return out + ([(NAME, "*")] if name in FINE else []) + ([(DC_OF[name], "*")] if name in DC_OF else [])


def _facts(read, name):
    """What the page has to know of the data: its day, the days in its MTD sale, the helper columns there are."""
    day, mtd_days = read(f"SELECT MAX(SNAPSHOT_DATE), MAX(S_MTD__SAL_DAYS) FROM {name}")[1][0]
    day = datetime.date.fromisoformat(str(day)[:10]) - datetime.timedelta(days=1)   # the snapshot of a morning holds the day before
    snap = {r[0] for r in read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                               ["PULSE", scm.T_SNAP.split(".")[-1]])[1]}
    return {"day": day, "mtd_days": int(mtd_days or 0), "snap": snap}


def notice(day, mtd_days):
    """The warning when the sale columns are of another day than the snapshot says (None when they agree)."""
    if not mtd_days or mtd_days == day.day:
        return None
    return (f"Check the sale columns: the table's snapshot is for {day:%d-%b-%Y} ({day.day} days in the month), but its MTD sale holds {mtd_days}"
            " days. SALE, GM, GM% and sale ACH% / GR% columns are therefore not of this date until the table is loaded again.")


def attach(ex, read, name=NAME):
    """Add the columns to the table's explorer: its catalogue and, only when one of them is shown, its FROM."""
    inner_meta, inner_src = ex.meta_fn, ex.source
    st, need, lock = {"m": None, "val": None, "snap": set(), "day": None, "ex": None}, {}, threading.Lock()

    def meta(refresh=False):
        m = inner_meta(refresh)
        with lock:
            if st["m"] is m and st["val"] is not None:
                return st["val"]
            try:
                f, cat = _facts(read, name), m["cat"]
                groups, by_id = {}, dict(cat["byId"])
                for _xl, block, cid, label, fmt, sql, tip in columns(cat["cols"], f["day"], name):
                    if cid.startswith("_d_"):
                        continue
                    by_id[cid] = col = {"id": cid, "label": label, "fmt": fmt, "sql": sql, "tip": tip}
                    need[cid] = scm.helpers(sql)
                    groups.setdefault("MRST-SCM " + (block.split(" / ")[0] or "STORE / STATUS"), []).append(col)
                word = FINE[name][1] if name in FINE else ""
                more = [f"Gondolas, model fixtures, allocation, last year's day figures and the like are kept by maj-cat, not by {word}: here they are"
                        f" split over its rows (the column's tip says by what), so they add up to the maj-cat."] if word else []
                if word and FINE[name][2] is None:
                    more.append(f"This table has no budget and no auto sale by {word}: DISP MBQ, budget and AUTO columns are the maj-cat's, split by the {word}'s"
                                f" share of the MTD sale qty. Read their short / excess and ACH% by {word} as a guide, not as a plan.")
                note = notice(f["day"], f["mtd_days"])
                val = dict(m, notices=list(m.get("notices") or []) + more + ([note] if note else []),
                           cat=dict(cat, groups=list(cat["groups"]) + [{"group": g, "cols": cs} for g, cs in groups.items()], byId=by_id))
                st.update(m=m, val=val, snap=f["snap"], day=f["day"], ex=exprs(name, own(name, f["day"], cat["cols"]), cat["cols"], f["day"]))
                return val
            except Exception as e:   # noqa: BLE001 - these columns never take the page down
                print(f"{ex.name}: MRST-SCM columns left out ({str(e)[:200]})", flush=True)
                return m

    def source(ready, keys=None):
        shown = [k for k in (keys or []) if k in need]
        base = inner_src(ready, keys)
        return with_helpers(base, set().union(*(need[k] for k in shown)), st["snap"], st["ex"], st["day"], name) if shown else base

    def wide(src):
        """For the fast copy: `src` with every helper worked out, so that no report has to (see mis_fast_copy)."""
        meta(True)   # of the table as it is now
        hs = set().union(*need.values()) if need else set()
        return with_helpers(src, hs, st["snap"], st["ex"], st["day"], name), hs, set()

    ex.copy_wide = wide
    ex.meta_fn, ex.source, ex._src_keys = meta, fast.noted(ex, source, inner_src, need), True
    ex.row_source = None   # a row needs the helper columns too: its FROM is source(ready, keys)
