"""ALC-ST-GEN-CLR-REPORT and ALC-ST-VAR-ART-REPORT (31-Dec-2026, Nikhil: "design 2 allocation report two presets": the Excels ST-MJ-GEN-CLR TEMPLATE and
ST-MJ-VAR-ART TEMPLATE): the allocation run by store x article colour, and by store x variant article.

/mis/sf-explorer?t=pulse.alc_st_gen_clr_report and ?t=pulse.alc_st_var_art_report - no such tables exist, the reports are made of
    BRONZE.ARS_ST_GEN_CLR   store x article colour of each run, with the budgets of its maj-cat, range segments, fabric and fit
    BRONZE.ARS_ST_VAR_ART   store x variant of each run
    BRONZE.ALC_GAP_MST_STORE   ST STAT and ST NM (the Excel's DATA sheet)
Every column of both tables is text: a blank or a word is no number.

ARS_ST_GEN_CLR HAS REPEATED ROWS (session 20261230_180432_585: 1,82,79,483 rows, 1,25,12,084 different ones). An article listed twice for a store differs
only in its MBQ / OPT REQ / I-ROD; its ALC-Q is on both. The row with the highest MBQ is kept: ARS_ST_VAR_ART has that one. The MIX rows (GEN-ART 0) are one per RNG SEG, each
repeated up to 125 times. Kept once, ALC-Q is 1,58,922 as in ALC_ST_MJ_LATEST (the raw rows add up to 1,67,490).
The figures of the maj-cat / segment / fabric / fit, and those of the DC's article (MSA, ALC TTL), are repeated on every row of theirs: a total counts each once (_once).

EXTRA MSA-Q is the run's own ledger of the DC's stock (ARS_MSA_OP_CL_*: REM_MSA_Q), not the EXTRA_MSA_QTY of these two tables (31-Dec-2026, a user: "showing wrong
value"). Theirs is OP MSA-Q less what the stores OF THAT DC got; but a DC short of an article is served from the other one: article 1240061686 had 0 in DW01 and 44,935 in
DH24, DW01's stores got 156 of DH24's: the tables say -156 and 44,911, the ledger 0 and 44,755. OP MSA-Q is the same in both (all 1,39,566 DC x article colours).

One session is up to 1.8 crore rows: the fast copy holds the newest session only (make(newest=True)); Snowflake answers the older ones.
To undo: remove the starts lines of mis_sf_table, the two names in mis_fast_copy.VIRTUAL, and this file.
"""
import collections
import re

from . import mis_alc_co_art as coart

GEN_CLR, VAR_ART = "V2RETAIL.PULSE.ALC_ST_GEN_CLR_REPORT", "V2RETAIL.PULSE.ALC_ST_VAR_ART_REPORT"   # the pages' keys, not tables
GEN, VAR, STORE = "V2RETAIL.BRONZE.ARS_ST_GEN_CLR", "V2RETAIL.BRONZE.ARS_ST_VAR_ART", "V2RETAIL.BRONZE.ALC_GAP_MST_STORE"
BASE = {GEN_CLR: GEN, VAR_ART: VAR}
LEDGER = {GEN_CLR: coart.MSA, VAR_ART: coart.MSV}   # opening and remaining MSA of each DC in the run
KEYS = {GEN_CLR: ["ARS_SESSION", "ST_CD", "MAJ_CAT", "GEN_ART", "CLR", "RNG_SEG"], VAR_ART: ["ARS_SESSION", "ST_CD", "VAR_ART"]}
NEWEST = {n: f"SELECT MAX(SESSION_ID) FROM {t}" for n, t in BASE.items()}   # no session picked = the newest; make() puts the picked ones here

_n = "TRY_TO_DOUBLE({})".format
_t = "NULLIF(TRIM({}), '')".format


def _levels(*pairs):
    return collections.OrderedDict((k, (lb, k, None)) for k, lb in pairs)


_HEAD = (("ARS_SESSION", "ARS SESSION"), ("REPORT_DATE", "REPORT DATE"), ("ST_CD", "ST-CD"), ("ST_STAT", "ST STAT"), ("ST_NM", "ST-NM"), ("RDC", "RDC CD"), ("RDC_NM", "RDC NM"),
         ("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB DIV"), ("MAJ_CAT", "MJ"), ("SSN", "SSN"), ("GEN_ART", "GEN-ART"), ("GEN_DESC", "GEN-DESC"), ("CLR", "CLR"),
         ("RNG_SEG", "RNG SEG"), ("RNG_MERGE", "RNG SEG (MERGE)"), ("FAB_MVGR_1", "FAB MAIN MVGR-1"), ("FAB_MVGR_2", "FAB MAIN MVGR-2"),
         ("ART_TYPE", "ART TYP (LISTING)"), ("ART_TYPE_F", "ART TYP (FINAL)"))
LEVELS = {
    GEN_CLR: _levels(*_HEAD, ("SZ_APP", "SZ APPLICABLE"), ("FIT", "FIT"), ("ALC_GRID", "ALC GRID"), ("LISTED_REASON", "LISTED REASON"), ("ALLOC_REASON", "ALLOC REASON"),
                     ("ALLOC_REMARKS", "ALLOC REMARKS"), ("GAP_HOLD", "GAP (HOLD-Q)"), ("GAP_LIST", "LISTING GAP"), ("GAP_ALC", "ALC-Q GAP"), ("GAP_PART", "PARTIAL ALC DONE"),
                     ("GAP_IROD", "I-ROD GAP")),
    VAR_ART: _levels(*_HEAD, ("VAR_ART", "VAR ART"), ("VAR_DESC", "VAR ART-DESC"), ("SZ", "SZ"), ("ALLOC_WAVE", "ALLOC WAVE"), ("ALLOC_ROUND", "ALLOC ROUND"),
                     ("ALLOC_STATUS", "ALLOC STATUS"), ("ALLOC_REMARKS", "ALLOC REMARKS"), ("SKIP_REASON", "SKIP REASON"))}

# the five budget blocks of GEN-CLR: alias, heading, the column its rows are counted by, first Excel column, the table's nine columns
_NINE = ("D", "M", "E", "B", "A", "R", "Q", "X", "C")   # BGT DISP, MBQ, excess left out, before, after, required, allocated, still required, option count
BLOCKS = (
    ("kj", "ST-MJ-Q", None, "BJ", "BGT_DISP_Q BGT_MBQ MAJ_CAT_EXCESS BEFORE_ALC_ST_TTL_STK_Q AFTER_ALC_ST_TTL_STK_Q ST_MJ_REQ ALC_QTY REQ_REM_Q BGT_OPT_CNT", "the maj-cat"),
    ("ke", "ST-MJ-MERGE-RNG-SEG-Q", "M_RNG_SEG", "BY", "BGT_MERGE_RNG_SEG_DISP_Q BGT_MERGE_RNG_SEG_MBQ MERGE_SEG_EXCESS BEFORE_ALC_MERGE_RNG_SEG_STK_Q AFTER_ALC_MERGE_RNG_SEG_STK_Q"
     " ST_MERGE_RNG_SEG_REQ ALC_MERGE_RNG_SEG_QTY ST_MERGE_RNG_SEG_REQ_REM_Q MERGE_RNG_SEG_BGT_OPT_CNT", "the merged range segment"),
    ("kr", "ST-MJ-RNG-SEG-Q", "RNG_SEG", "CN", "BGT_RNG_SEG_DISP_Q BGT_RNG_SEG_MBQ RNG_SEG_EXCESS BEFORE_ALC_RNG_SEG_STK_TTL AFTER_ALC_RNG_SEG_STK_Q ST_RNG_SEG_REQ ALC_RNG_SEG_QTY"
     " ST_RNG_SEG_REQ_REM_Q RNG_SEG_BGT_OPT_CNT", "the range segment"),
    ("kf", "ST-MJ-FAB-MVGR-1", "FAB_MAIN_MVGR_1", "DC", "BGT_FAB_MVGR_1_DISP_Q BGT_FAB_MVGR_1_MBQ FAB_MVGR_1_EXCESS BEFORE_ALC_FAB_MVGR_1_STK_TTL AFTER_ALC_MVGR_1_STK_Q ST_MVGR_1_REQ"
     " ALC_MVGR_1_QTY ST_MVGR_1_REQ_REM_Q MVGR_1_BGT_OPT_CNT", "the fabric (MVGR-1)"),
    ("kt", "ST-MJ-FIT", "FIT", "DR", "BGT_FIT_DISP_Q BGT_FIT_MBQ FIT_EXCESS BEFORE_ALC_FIT_STK_TTL AFTER_ALC_FIT_STK_Q ST_FIT_REQ ALC_FIT_QTY ST_FIT_REQ_REM_Q FIT_BGT_OPT_CNT", "the fit"))


def xl(i):
    """1 -> A, 27 -> AA."""
    s = ""
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def at(col):
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return n


def _final(kind, alc, before, after, mbq, msa):
    """ART TYP (FINAL), the Excel's formula; a blank counts as 0 there."""
    fr = lambda v: f"IFF({mbq} = 0, 0, {v} / NULLIF({mbq}, 0))"   # noqa: E731
    return (f"CASE WHEN {kind} = 'TBL' AND {alc} > 0 THEN IFF({fr(after)} >= 0.6, 'NL', 'MIX') WHEN {kind} = 'RL' AND {alc} > 0 THEN 'RL'"
            f" WHEN {kind} = 'RL' AND {alc} = 0 AND {msa} > 50 THEN 'WRL' WHEN {kind} = 'TBC' THEN IFF({alc} > 0 AND {fr(after)} >= 0.6, 'RL', 'MIX')"
            f" WHEN {fr(before)} >= 0.6 AND {alc} = 0 AND {msa} = 0 THEN 'L' ELSE 'NA' END")


_DAY = "DATEADD(day, -1, TRY_TO_DATE(LEFT({0}.SESSION_ID, 8), 'YYYYMMDD'))"
_RDC_NM = "CASE {0} WHEN 'DW01' THEN 'KOL' WHEN 'DH24' THEN 'FRK' ELSE 'NA' END"
_MERGE = "IFF({0} IN ('E', 'V'), 'EV', 'PSP')"
_STORE = f" LEFT JOIN (SELECT ST_CD, MAX(ST_STS) AS ST_STAT, MAX(ST_NM) AS ST_NM FROM {STORE} GROUP BY 1) s ON s.ST_CD = b.ST_CD"


def _num(c, a="b"):
    return f"NVL({_n(a + '.' + c)}, 0)"


def _extra(a="b"):
    """MSA left in the DC. No ledger row = the DC had none; a session without a ledger (one: 20261002_162404_169) keeps the run table's figure, not below 0."""
    src = _n("b.EXTRA_MSA_QTY") if a == "b" else a + ".EXTRA"
    return f"NVL(l.R, GREATEST({src}, 0))"


def exprs(name):
    """{helper: its SQL on one row}."""
    if name == GEN_CLR:
        e = {h: _n("b." + c) for h, c in dict(
            MRP="MRP", AG1="FIRST_AGING", ACC="ACC_DENSISTY", DAYS="ALC_DAYS", MAXI="MAX_I_ROD", ALCI="ALC_I_ROD", MBQ="OPT_MBQ", MBQW="OPT_MBQ_WH", VMBQ="SZ_MBQ_BU", HMBQ="HOLD_MBQ_BU",
            BEF="BEFORE_ST_TTL", VSH="VAR_SHORT_BU", PD="PD_SALE", REQ="OPT_REQ", REQW="OPT_REQ_WH", ALC="ALLOC_Q_MACHINE", HOLD="HOLD_QTY", FHOLD="FROM_HOLD_QTY",
            SZB="BGT_SZ_COUNT", SZM="SZ_COUNT_WITH_MSA", SZR="SZ_COUNT_AFTER_ALC").items()}
        mbq, bef, alc = (_num(c) for c in ("OPT_MBQ", "BEFORE_ST_TTL", "ALLOC_Q_MACHINE"))
        final = _final("b.ART_TYPE", alc, bef, f"({bef} + {alc})", mbq, _num("OP_MSA_QTY"))
        e.update(ATTL="ka.ATTL", OP="ka.OP", EXTRA=_extra("ka"), FHTTL="ka.FHTTL", KA="ka.K", HALL="kh.H", KH="kh.K",
                 GHOLD=f"IFF(({final}) = 'NL' AND {_num('HOLD_MBQ_BU')} > 0, {_num('HOLD_MBQ_BU')} - {_num('HOLD_QTY')}, 0)",
                 GEXC=f"IFF({bef} + {alc} - {mbq} > {mbq} * 0.1, LEAST(GREATEST({bef} + {alc} - {mbq}, 0), {alc}), 0)")
        for a, *_x in BLOCKS:
            u = a.upper()
            e.update({f"{u}_{v}": f"{a}.{v}" for v in _NINE})
            have = f"{a}.A + NVL({a}.E, 0)"
            e.update({f"{u}_K": f"{a}.K", f"{u}_SH": f"GREATEST({a}.M - ({have}), 0)", f"{u}_EX": f"GREATEST({a}.A - {a}.M, 0)", f"{u}_AE": f"LEAST(GREATEST({a}.A - {a}.M, 0), {a}.Q)"})
        e["CHK"] = f"({e['KR_SH']}) - kr.X"
    else:
        e = {h: _n("b." + c) for h, c in dict(PAK="PAK_SZ", MAXI="MAX_I_ROD", ALCI="ALC_I_ROD", MBQ="OPT_MBQ_VAR_ART", CONT="CONT", BEF="STK_BFR_ALC", PD="BGT_PD_SALE_Q", ALC="ALC_Q",
                                               HOLD="HOLD_Q").items()}
        e.update(MRP="x.MRP", GMBQ="kc.M", KC="kc.K", OP="ka.OP", EXTRA=_extra("ka"), KA="ka.K", HALL="kh.H", KH="kh.K")
        mbq, bef, alc = (_num(c) for c in ("OPT_MBQ_VAR_ART", "STK_BFR_ALC", "ALC_Q"))
    e["AFT"] = f"{bef} + {alc}"
    e["SHB"], e["SHA"] = f"GREATEST({mbq} - {bef}, 0)", f"GREATEST({mbq} - ({bef} + {alc}), 0)"
    e["EXB"], e["EXA"] = f"GREATEST({bef} - {mbq}, 0)", f"GREATEST({bef} + {alc} - {mbq}, 0)"
    return {"CAH_" + h: f"({x})::FLOAT" for h, x in e.items()}


def _gen_dims():
    n = _num
    mbq, alc, req = n("OPT_MBQ"), n("ALLOC_Q_MACHINE"), n("REQ_REM_Q")
    aft = f"({n('BEFORE_ST_TTL')} + {alc})"
    final = _final("b.ART_TYPE", alc, n("BEFORE_ST_TTL"), aft, mbq, n("OP_MSA_QTY"))
    hold, hm, extra, short = n("HOLD_QTY"), n("HOLD_MBQ_BU"), f"NVL({_extra()}, 0)", n("VAR_SHORT_BU")
    on = lambda word, c: f"(NOT CONTAINS(NVL(b.ALC_GRID, ''), '{word}') OR {n(c)} > {mbq} * 0.5)"   # noqa: E731
    listing = " AND ".join([f"{extra} > 50", on("SEG", "ST_RNG_SEG_REQ_REM_Q"), on("SEG", "ST_MERGE_RNG_SEG_REQ_REM_Q"), on("YARN", "ST_MVGR_1_REQ_REM_Q"), on("FIT", "ST_FIT_REQ_REM_Q"),
                            f"{req} > {mbq} * 0.5", f"{n('SZ_COUNT_AFTER_ALC')} > 2", f"{mbq} > {aft}", f"{short} > 0"])
    acc = n("ACC_DENSISTY")
    return ["b.SESSION_ID AS ARS_SESSION", _DAY.format("b") + " AS REPORT_DATE", "b.ST_CD", "s.ST_STAT", "s.ST_NM", "b.RDC", _RDC_NM.format("b.RDC") + " AS RDC_NM",
            *(f"{_t('b.' + c)} AS {c}" for c in ("SEG", "DIV", "SUB_DIV")), "b.MAJ_CAT", f"{_t('b.SSN')} AS SSN", "b.GEN_ART", f"{_t('b.GEN_ART_DESC')} AS GEN_DESC", "b.CLR",
            f"NVL({_t('b.RNG_SEG')}, 'NA') AS RNG_SEG", _MERGE.format("b.RNG_SEG") + " AS RNG_MERGE", f"{_t('b.FAB_MAIN_MVGR_1')} AS FAB_MVGR_1", f"{_t('b.FAB_MAIN_MVGR_2')} AS FAB_MVGR_2",
            f"{_t('b.ART_TYPE')} AS ART_TYPE", f"{final} AS ART_TYPE_F", f"{_t('b.SIZE_APPLICABLE')} AS SZ_APP",
            *(f"{_t('b.' + c)} AS {c}" for c in ("FIT", "ALC_GRID", "LISTED_REASON", "ALLOC_REASON", "ALLOC_REMARKS")),
            f"CASE WHEN ({final}) = 'NL' AND {hold} = 0 AND {extra} > 0 AND {hm} > 0 THEN 'ZERO HOLD IN NL' WHEN ({final}) <> 'NL' AND {hold} > 0 THEN 'HOLD-Q IN NON-NL' ELSE 'NA' END AS GAP_HOLD",
            f"IFF({listing}, IFF({alc} = 0, 'GAP', 'PARTIAL-TBC'), 'NA') AS GAP_LIST",
            f"IFF({alc} > GREATEST({mbq}, {n('SZ_MBQ_BU')}) + 1, 'GAP', 'NA') AS GAP_ALC", f"IFF({short} > 0 AND {alc} > 0, 'GAP', 'NA') AS GAP_PART",
            f"IFF({acc} > {req} OR {n('ALC_I_ROD')} = 0 OR {extra} < 50 OR NVL(b.ART_TYPE, '') = 'MIX' OR {req} = 0 OR ({n('MAX_I_ROD')} > 1 AND {mbq} >= {acc} * {n('MAX_I_ROD')}), 'OK', 'GAP') AS GAP_IROD"]


def from_sql(name, need, ex=None, sessions=None):
    """The report's FROM with the helper columns `need`. Every join has one row per key."""
    ex, of = ex or exprs(name), f"IN ({sessions or NEWEST[name]})"
    sel = [f"{ex[h]} AS {h}" for h in sorted(need)]
    uses = " ".join(sel)
    on = lambda a: re.search(rf"\b{a}\.", uses)   # noqa: E731

    def join(a, keys, cols, table):
        """LEFT JOIN of `cols` by `keys` as a, with K = a number for each key: _once counts by it."""
        k = ", ".join(f"{c} AS J{i}" for i, c in enumerate(keys))
        return (f" LEFT JOIN (SELECT SESSION_ID AS J_S, {k}, ROW_NUMBER() OVER (ORDER BY SESSION_ID, {', '.join(keys)}) AS K, {', '.join(cols)} FROM {table} WHERE SESSION_ID {of}"
                f" GROUP BY SESSION_ID, {', '.join(keys)}) {a} ON {a}.J_S = b.SESSION_ID AND " + " AND ".join(f"{a}.J{i} = b.{c}" for i, c in enumerate(keys)))

    def ledger(keys, of_row):
        """LEFT JOIN of the MSA left as l.R: some variants have several rows there."""
        k = ", ".join(f"{c} AS J{i}" for i, c in enumerate(keys))
        return (f" LEFT JOIN (SELECT SESSION_ID AS J_S, {k}, SUM({_n('REM_MSA_Q')}) AS R FROM {LEDGER[name]} WHERE SESSION_ID {of} GROUP BY SESSION_ID, {', '.join(keys)}) l"
                " ON l.J_S = b.SESSION_ID AND " + " AND ".join(f"l.J{i} = b.{c}" for i, c in enumerate(of_row)))

    top = lambda c, as_: f"MAX({_n(c)}) AS {as_}"   # noqa: E731
    if name == GEN_CLR:
        key = "SESSION_ID, ST_CD, MAJ_CAT, GEN_ART, CLR, NVL(NULLIF(TRIM(RNG_SEG), ''), 'NA')"
        order = ", ".join(f"{_n(c)} DESC NULLS LAST" for c in ("OPT_MBQ", "OPT_MBQ_WH", "BEFORE_ST_TTL", "AFTER_ALC_RNG_SEG_STK_Q"))
        sql = (f"SELECT {', '.join(_gen_dims() + sel)} FROM (SELECT * FROM {GEN} WHERE SESSION_ID {of} QUALIFY ROW_NUMBER() OVER (PARTITION BY {key} ORDER BY {order}) = 1) b" + _STORE
               + ledger(["RDC", "MAJ_CAT", "GEN_ART_NUMBER", "CLR"], ["RDC", "MAJ_CAT", "GEN_ART", "CLR"]))
        for a, _h, by, _c, cols, _w in BLOCKS:
            if on(a):   # a MIX row (GEN-ART 0) can carry another segment's figure: the articles' one counts. No article = nothing allocated: the lowest
                sql += join(a, ["ST_CD", "MAJ_CAT"] + ([by] if by else []),
                            [f"NVL(MAX(IFF(GEN_ART <> '0', {_n(c)}, NULL)), {'MIN' if v in 'QA' else 'MAX'}({_n(c)})) AS {v}" for v, c in zip(_NINE, cols.split())], GEN)
        if on("ka"):
            sql += join("ka", ["RDC", "MAJ_CAT", "GEN_ART", "CLR"], [top("OP_MSA_QTY", "OP"), top("EXTRA_MSA_QTY", "EXTRA"), top("ALC_TTL", "ATTL"), top("FROM_HOLD_TTL", "FHTTL")], GEN)
        if on("kh"):
            once = f"(SELECT SESSION_ID, MAJ_CAT, MAX({_n('HOLD_QTY')}) AS HOLD_QTY FROM {GEN} WHERE SESSION_ID {of} GROUP BY {key})"
            sql += join("kh", ["MAJ_CAT"], ["SUM(HOLD_QTY) AS H"], once)
        return f"({sql})"
    mbq, bef, alc = _num("OPT_MBQ_VAR_ART"), _num("STK_BFR_ALC"), _num("ALC_Q")
    dims = ["b.SESSION_ID AS ARS_SESSION", _DAY.format("b") + " AS REPORT_DATE", "b.ST_CD", "s.ST_STAT", "s.ST_NM", "b.RDC_CD AS RDC", _RDC_NM.format("b.RDC_CD") + " AS RDC_NM",
            *(f"{_t('b.' + c)} AS {c}" for c in ("SEG", "DIV", "SUB_DIV")), "b.MAJ_CAT", f"{_t('b.SSN')} AS SSN", "b.GEN_ART", f"{_t('b.GEN_DESC')} AS GEN_DESC", "b.CLR", "x.RNG_SEG",
            _MERGE.format("x.RNG_SEG") + " AS RNG_MERGE", "x.M1 AS FAB_MVGR_1", "x.M2 AS FAB_MVGR_2", f"{_t('b.ART_TYP__LISTING')} AS ART_TYPE",
            _final("b.ART_TYP__LISTING", alc, bef, f"({bef} + {alc})", mbq, f"NVL({_extra()}, 0)") + " AS ART_TYPE_F", "b.VAR_ART",
            *(f"{_t('b.' + c)} AS {c}" for c in ("VAR_DESC", "SZ", "ALLOC_WAVE", "ALLOC_ROUND", "ALLOC_STATUS", "ALLOC_REMARKS", "SKIP_REASON"))]
    sql = (f"SELECT {', '.join(dims + sel)} FROM (SELECT * FROM {VAR} WHERE SESSION_ID {of}) b" + _STORE + ledger(["RDC", "ARTICLE_NUMBER"], ["RDC_CD", "VAR_ART"])
           + f" LEFT JOIN (SELECT SESSION_ID AS J_S, MAJ_CAT AS J_M, GEN_ART AS J_G, MAX({_n('MRP')}) AS MRP, MAX({_t('RNG_SEG')}) AS RNG_SEG, MAX({_t('FAB_MAIN_MVGR_1')}) AS M1,"
             f" MAX({_t('FAB_MAIN_MVGR_2')}) AS M2 FROM {GEN} WHERE SESSION_ID {of} AND GEN_ART <> '0' GROUP BY 1, 2, 3) x ON x.J_S = b.SESSION_ID AND x.J_M = b.MAJ_CAT AND x.J_G = b.GEN_ART")
    if on("kc"):
        sql += join("kc", ["ST_CD", "MAJ_CAT", "GEN_ART", "CLR"], [top("OPT_MBQ_GEN_ART", "M")], VAR)
    if on("ka"):
        sql += join("ka", ["RDC_CD", "VAR_ART"], [top("OP_MSA_QTY", "OP"), top("EXTRA_MSA_QTY", "EXTRA")], VAR)
    if on("kh"):
        sql += join("kh", ["MAJ_CAT"], [f"SUM({_n('HOLD_Q')}) AS H"], VAR)
    return f"({sql})"


def columns(name):
    """[(Excel column, heading block, id, label, format, SQL, tip)] in the Excel's order; an id _d_<COL> is a level. The Excel's thin separator columns are left out."""
    out = []

    def add(col, block, cid, label, fmt, sql, tip):
        out.append((col, block, cid if cid.startswith("_d_") else "CA_" + cid, label, fmt, sql, tip))

    def dim(col, c, label, tip=""):
        add(col, "", "_d_" + c, label, "", "", tip)

    def s(h):
        return f"SUM(CAH_{h})"

    def q(col, block, cid, label, tip, fmt="q"):
        add(col, block, cid, label, fmt, s(cid), tip)

    def once(h, k):
        v, k = f"CAST(ROUND(CAH_{h}) AS BIGINT)", f"CAST(CAH_{k} AS BIGINT) * 1000000000"
        return f"SUM(DISTINCT {k} + {v}) - SUM(DISTINCT IFF({v} IS NULL, NULL, {k}))"

    def none(col, block, cid, label):
        add(col, block, cid, label, "f", "CAST(NULL AS VARCHAR)", f"{label.replace(chr(10), ' ')} - no source yet (blank)")

    def top(col, block, cid, label, tip, fmt="q"):
        add(col, block, cid, label, fmt, f"MAX(CAH_{cid})", tip + "; a total shows the highest")

    def row(col, block, cid, label, tip, fmt="q"):
        add(col, block, cid, label, fmt, f"IFF(COUNT(*) = 1, MAX(CAH_{cid}), NULL)", tip + "; blank on a total")

    def same(col, cid, label, tip):
        add(col, "", cid, label, "q", f"IFF(MIN(CAH_{cid}) = MAX(CAH_{cid}), MAX(CAH_{cid}), NULL)", tip + "; blank on a total of several")

    ratio = lambda a, b, m=1: f"{'100 * ' if m > 1 else ''}{s(a)} / NULLIF({s(b)}, 0)"   # noqa: E731
    final = ("Worked out as in the Excel: TBL with an allocation = NL (fill rate after it >= 60%) or MIX; RL = RL, or WRL when nothing was allocated and more than 50 are in the MSA;"
             " TBC = RL (allocated, >= 60%) or MIX; nothing allocated, no MSA and >= 60% before = L; else NA")
    dim("A", "ST_CD", "ST-CD"); dim("B", "ST_STAT", "ST\nSTAT", "Store master"); dim("C", "ST_NM", "ST-NM", "Store master"); dim("D", "RDC", "RDC\nCD"); dim("E", "RDC_NM", "RDC\nNM", "DW01 = KOL, DH24 = FRK")
    dim("F", "SEG", "SEG"); dim("G", "DIV", "DIV"); dim("H", "SUB_DIV", "SUB\nDIV"); dim("I", "MAJ_CAT", "MJ")
    if name == VAR_ART:
        look = "Of the article in the same run's store x article-colour table"
        dim("J", "SSN", "SSN"); dim("K", "GEN_ART", "GEN-ART"); dim("L", "GEN_DESC", "GEN-DESC"); dim("M", "VAR_ART", "VAR\nART"); dim("N", "VAR_DESC", "VAR\nART-DESC"); dim("O", "SZ", "SZ")
        dim("P", "CLR", "CLR"); same("Q", "MRP", "MRP", "MRP. " + look); dim("R", "RNG_SEG", "RNG\nSEG", look); dim("S", "RNG_MERGE", "RNG\nSEG\n(MERGE)", "E and V = EV, others PSP")
        dim("T", "FAB_MVGR_1", "FAB\nMAIN\nMVGR-1", look); dim("U", "FAB_MVGR_2", "FAB\nMAIN\nMVGR-2", look); dim("V", "ART_TYPE", "ART\nTYP\n(LISTING)"); dim("W", "ART_TYPE_F", "ART\nTYP\n(FINAL)", final)
        top("Y", "", "PAK", "PAK\nSZ", "Pack size"); top("Z", "", "MAXI", "MAX-\nI-ROD", "Highest I-ROD allowed"); top("AA", "", "ALCI", "ALC-\nI-ROD", "I-ROD of the allocation")
        add("AB", "", "GMBQ", "OPT\nMBQ\n(GEN-CLR)", "q", once("GMBQ", "KC"), "MBQ of the article colour in the store, the highest of its sizes; the same on all of them: a total counts it once")
        q("AC", "", "MBQ", "OPT\nMBQ\n(VAR-ART)", "SUM(MBQ of the variant)")
        add("AD", "", "BMBQ", "BGT\nST-TTL\nSTK-Q\n(MBQ)", "q", s("MBQ"), "SUM(MBQ of the variant), as in the Excel's sample rows")
        row("AE", "", "CONT", "CONT%", "Share of the size in the article colour (1 = all of it)", "x")
        q("AF", "", "BEF", "BEFORE\nST-TTL\nSTK-Q", "SUM(store stock before the allocation)"); q("AG", "", "AFT", "AFTER\nST-TTL\nSTK-Q", "BEFORE + ALC-Q"); none("AH", "", "OVER", "OVER\nAGING\nSTK-Q")
        cols = ("AI", "AJ", "AK", "AL"); pd, alc, fr = "AM", "AN", ("AO", "AP")
    else:
        dim("J", "SZ_APP", "SZ\nAPPLICABLE"); dim("K", "SSN", "SSN"); dim("L", "GEN_ART", "GEN-ART", "0 = the store's MIX stock, one row for each RNG SEG"); dim("M", "GEN_DESC", "GEN-DESC"); dim("N", "CLR", "CLR")
        same("O", "MRP", "MRP", "MRP"); dim("P", "RNG_SEG", "RNG\nSEG"); dim("Q", "RNG_MERGE", "RNG\nSEG\n(MERGE)", "E and V = EV, others PSP"); dim("R", "FAB_MVGR_1", "FAB\nMAIN\nMVGR-1")
        dim("S", "FAB_MVGR_2", "FAB\nMAIN\nMVGR-2"); dim("T", "FIT", "FIT"); dim("U", "ALC_GRID", "ALC\nGRID"); dim("V", "ART_TYPE", "ART\nTYP\n(LISTING)"); dim("W", "ART_TYPE_F", "ART\nTYP\n(FINAL)", final)
        add("X", "", "AG1", "FIRST\nAGING", "q", "SUM(CAH_AG1) / NULLIF(COUNT(CAH_AG1), 0)", "Days since the first receipt; total = average of the rows"); none("Y", "", "AG2", "LAST\nAGING")
        top("AA", "", "ACC", "ACC\nDENSITY", "Accessory density"); top("AB", "", "DAYS", "ALC\nDAYS", "Cover days of the allocation"); top("AC", "", "MAXI", "MAX\nI-ROD", "Highest I-ROD allowed")
        top("AD", "", "ALCI", "ALC\nI-ROD", "I-ROD of the allocation"); q("AE", "", "MBQ", "BGT-ST\nSTK-Q\n(MBQ)", "SUM(MBQ of the article colour)"); q("AF", "", "MBQW", "BGT-ST\nSTK-Q\n(MBQ) WH", "SUM(MBQ with hold)")
        q("AG", "", "VMBQ", "VAR-MBQ\nBTM-UP\n(COL-GEN)", "SUM(MBQ added up from the sizes)"); q("AH", "", "HMBQ", "BGT\nHOLD-Q\nBTM-UP", "SUM(budgeted hold qty added up from the sizes)")
        q("AI", "", "BEF", "BEFORE\nST-TTL\nSTK-Q", "SUM(store stock before the allocation)"); q("AJ", "", "AFT", "AFTER\nST-TTL\nSTK-Q", "BEFORE + ALC-Q"); none("AK", "", "OVER", "OVER\nAGING\nSTK-Q")
        cols = ("AL", "AM", "AO", "AP"); pd, alc, fr = "AQ", "AT", ("AV", "AW")
        q("AN", "", "VSH", "VAR-SHORT-Q\nBTM-UP-AFT-ALC\n(COL-GEN)", "SUM(short after the allocation, added up from the sizes)")
        q("AR", "", "REQ", "OPT\nREQ", "SUM(required qty)"); q("AS", "", "REQW", "OPT\nREQ WH", "SUM(required qty with hold)")
        add("AU", "", "STR", "STR\nAFT\nALC", "x", ratio("AFT", "PD"), "AFTER stock / PD SALE = days of cover")
    q(cols[0], "SHORT Q", "SHB", "BEFORE", "SUM(MBQ - stock before, where the store is short)"); q(cols[1], "SHORT Q", "SHA", "AFTER\nALC", "SUM(MBQ - stock after, where the store is short)")
    q(cols[2], "EXCESS Q", "EXB", "BEFORE", "SUM(stock before - MBQ, where there is more)"); q(cols[3], "EXCESS Q", "EXA", "AFTER\nALC", "SUM(stock after - MBQ, where there is more)")
    q(pd, "", "PD", "PD\nSALE\nBGT-Q", "SUM(budgeted sale qty a day)", "x"); q(alc, "", "ALC", "ALC-Q\n(MACHINE)", "SUM(allocated qty)")
    add(fr[0], "", "FRB", "FILL RATE%\nBEFORE\nALLOC", "p", ratio("BEF", "MBQ", 100), "BEFORE stock / MBQ" + ("; the Excel's own formula reads the AFTER stock here, so it repeats the next column" if name == VAR_ART else ""))
    add(fr[1], "", "FRA", "FILL RATE%\nAFT\nALLOC", "p", ratio("AFT", "MBQ", 100), "AFTER stock / MBQ")
    dc = "\none figure for the article in its DC, the same for all its stores: a total counts it once"
    every = "SUM(hold qty of all stores in the maj-cat)\nthe same on all its rows: a total counts it once"
    if name == VAR_ART:
        q("AQ", "", "HOLD", "HOLD\nQTY", "SUM(hold qty)"); add("AR", "", "HALL", "ALL-ST\nHOLD\nQTY", "q", once("HALL", "KH"), every)
        add("AS", "", "EXTRA", "EXTRA\nMSA-Q", "q", once("EXTRA", "KA"), "MSA stock left in the store's DC after the allocation, as in the run's MSA table\nstock sent to stores of the other DC is taken off too" + dc); add("AT", "", "OP", "OP\nMSA-Q", "q", once("OP", "KA"), "MSA stock of the store's DC before the allocation\n0 with an allocation = served from the other DC" + dc)
        none("AU", "", "SZB", "BGT-SZ\nCOUNT"); none("AV", "", "SZM", "SZ\nCOUNT\n(WITH-MSA)")
        for col, c in (("AX", "WAVE"), ("AY", "ROUND"), ("AZ", "STATUS"), ("BA", "REMARKS")):
            dim(col, "ALLOC_" + c, "ALLOC\n" + c)
        dim("BB", "SKIP_REASON", "SKIP\nREASON")
        return sorted(out, key=lambda c: at(c[0]))
    add("AX", "", "ATTL", "ALC\nTTL", "q", once("ATTL", "KA"), "Allocated to all stores of the DC" + dc); q("AY", "", "HOLD", "HOLD\nQTY", "SUM(hold qty)"); q("AZ", "", "FHOLD", "FROM HOLD\nQTY", "SUM(allocated from hold)")
    add("BA", "", "FHTTL", "FROM HOLD\nTTL", "q", once("FHTTL", "KA"), "Allocated from hold to all stores of the DC" + dc); add("BB", "", "HALL", "ALL-ST\nHOLD\nQTY", "q", once("HALL", "KH"), every)
    add("BC", "", "EXTRA", "EXTRA\nMSA-Q", "q", once("EXTRA", "KA"), "MSA stock left in the store's DC after the allocation, as in the run's MSA table\nstock sent to stores of the other DC is taken off too" + dc)
    add("BD", "", "OP", "OP\nMSA-Q", "q", once("OP", "KA"), "MSA stock of the store's DC before the allocation\n0 with an allocation = served from the other DC" + dc)
    b = "SIZE-COUNT"
    row("BE", b, "SZB", "BGT\nMJ-SZ", "Budgeted sizes"); none("BF", b, "SZC", "COL-GEN\nSZ"); row("BG", b, "SZM", "MSA\nBEFOR ALC", "Sizes with MSA stock before the allocation"); row("BH", b, "SZR", "REM-MSA\nAFTER ALC", "Sizes with MSA stock left")
    for a, head, _by, first, _cols, what in BLOCKS:
        u, i = a.upper(), at(first)
        tip = f"\none figure for {what} in the store, the same on all its articles: a total counts it once"
        o = lambda v, u=u: once(f"{u}_{v}", f"{u}_K")   # noqa: E731
        for j, v, label, text in ((0, "D", "BGT\nDISP-Q", "Budgeted display qty"), (1, "M", "BGT\nMBQ", "Budgeted MBQ"), (2, "E", "ART-EX NOT\nCONSIDERED IN ALC", "Excess of articles the allocation leaves out"),
                                  (3, "B", "BEFORE-ALC\nST-TTL\nSTK-Q", "Store stock before the allocation"), (4, "A", "AFT-ALC\nST-TTL\nSTK-Q", "Store stock after the allocation"), (5, "R", "ST-MJ\nREQ", "Required qty"),
                                  (6, "Q", "ALC-Q", "Allocated qty"), (8, "SH", "AFTER\nALC-SH", "BGT MBQ - (AFT-ALC stock + ART-EX), not below 0"), (9, "EX", "AFTER\nALC-EX", "AFT-ALC stock - BGT MBQ, not below 0"),
                                  (10, "AE", "ALC\nEXCESS" if a == "kj" else "STK\nEXCESS", "The part of AFTER ALC-EX that was allocated"), (11, "X", "REQ\nREM", "Required qty still open"), (12, "C", "BGT\nOPT\nCNT", "Budgeted option count")):
            add(xl(i + j), head, f"{u}_{v}", label, "q", o(v), text + tip)
        add(xl(i + 7), head, f"{u}_FR", "FR%", "p", f"100 * (NVL({o('A')}, 0) + NVL({o('E')}, 0)) / NULLIF({o('M')}, 0)", "(AFT-ALC stock + ART-EX) / BGT MBQ")
        none(xl(i + 13), head, f"{u}_OR", "OPT\nREQ")
    dim("EG", "LISTED_REASON", "LISTED\nREASON"); dim("EH", "ALLOC_REASON", "ALLOC\nREASON"); dim("EI", "ALLOC_REMARKS", "ALLOC\nREMARKS")
    dim("EJ", "GAP_HOLD", "GAP\n(HOLD-Q)", "ZERO HOLD IN NL: final type NL, no hold although MSA is left and hold is budgeted. HOLD-Q IN NON-NL: hold on another type")
    q("EK", "", "GHOLD", "HOLD-Q\nGAP", "SUM(BGT HOLD-Q - HOLD QTY) of the final type NL")
    dim("EL", "GAP_LIST", "LISTING\nGAP", "More than 50 left in the MSA, more than 2 sizes left, the store is short of it and still requires more than half its MBQ in every grid of ALC GRID:"
        " GAP = nothing allocated, PARTIAL-TBC = something")
    q("EM", "", "GEXC", "EXCESS\nALC-GAP", "SUM(allocated qty above the MBQ, where the excess is more than 10% of the MBQ)")
    dim("EN", "GAP_ALC", "ALC-Q\nGAP", "GAP when ALC-Q is more than 1 above the higher of MBQ and VAR-MBQ"); dim("EO", "GAP_PART", "PARTIAL\nALC\nDONE", "GAP when something was allocated and sizes are still short")
    dim("EP", "GAP_IROD", "I-ROD\nGAP", "GAP when the MBQ is below ACC DENSITY x MAX I-ROD (or MAX I-ROD is 1), more than 50 are left in the MSA and the maj-cat still requires a full rod")
    add("EQ", "", "CHK", "CHECK", "q", once("CHK", "KR_K"), "RNG-SEG: AFTER ALC-SH - REQ REM; should be 0\na total counts each range segment of a store once")
    return sorted(out, key=lambda c: at(c[0]))


_ONE = " Opens with the newest ARS session; pick others in ARS SESSION. The fast copy holds the newest one: older ones come from Snowflake and take longer."
NOTES = {GEN_CLR: ["One row per store x article colour of the run (BRONZE.ARS_ST_GEN_CLR); rows the source repeats are counted once." + _ONE,
                   "GEN-ART 0 is the store's MIX stock, a row for each RNG SEG. The segments NT, MKT and FAB are included: ALC-ST-MJ has APP and GM only."],
         VAR_ART: ["One row per store x variant of the run (BRONZE.ARS_ST_VAR_ART): only articles the run looked at for the store, so the stock is not the store's whole stock." + _ONE]}


class _Report:
    """What mis_sf_table.STACKED needs of a report's module."""

    def __init__(self, name):
        self.NAME, self.LEVELS, self.GRAIN = name, LEVELS[name], KEYS[name]

    def columns(self, _name=None):
        return columns(self.NAME)

    def build(self, read, connect, _safe, prefix, cfg_table):
        n, two = self.NAME, self.NAME == VAR_ART
        make_from = lambda need, ex=None, sessions=None: from_sql(n, need, ex, sessions)   # noqa: E731
        return coart.make(read, connect, prefix, cfg_table, n, columns(n), exprs(n), make_from, self.LEVELS, self.GRAIN, [GEN, VAR, STORE, LEDGER[n]] if two else [GEN, STORE, LEDGER[n]], NOTES[n],
                          BASE[n].replace("V2RETAIL.", "") + " (the allocation run)", block="VAR-ART" if two else "GEN-CLR", drill=("SEG", "DIV", "MAJ_CAT", "ST_CD"),
                          search=(["VAR_ART"] if two else []) + ["GEN_ART", "ST_CD", "MAJ_CAT", "CLR", "GEN_DESC", "ST_NM", "SUB_DIV"],
                          runs=f"SELECT SESSION_ID, NULL, COUNT(*) FROM {BASE[n]} GROUP BY 1 ORDER BY 1 DESC", unpicked=NEWEST[n])


REPORTS = tuple(_Report(n) for n in (GEN_CLR, VAR_ART))
