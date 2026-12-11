"""CURRENT MRDC DISPLAY GAP (11-Dec-2026, V65022 / Mohit Kumar, user: "in MIS there is a report DC MAJ_CAT, and you have made
CURRENT MRST DISPLAY GAP - I want the same report but for maj-cat, below it, with the DC level (MRDC); DC MAJ_CAT is the
reference; the format the same as CURRENT MRST, for now a single tab MAJ_CAT, data from DC MAJ_CAT").

One tab, MAJ_CAT: one row per maj-cat (all stores) per as-at day, in CURRENT MRST DISPLAY GAP's column format (headings,
blocks and formulas of pulse/modules/mis_stk_plan_div.py), plus a DC STOCK block (the DCs' own stock - the "DC level").

DATA: nothing new is built or scheduled. Rows = V2RETAIL.PULSE.DC_MJ_ROWS (the DC Maj-cat report's table, built after every
Display / Sales Gap + ST-ARTICLE build of the same day: SEG x DIV x SUB_DIV x MAJ_CAT x as-at day, sums over all stores),
read through the DC Maj-cat source (calendar columns for the Month period). Added at query time:
    SDH_T_*   the day's company totals (window over all maj-cats of the as-at day) - CONT% = the maj-cat's share of the company
Column -> DC_MJ_ROWS (the MRST column it stands for in brackets where the name differs):
    ST MDL GND MDL_GND · TTL BGT FIX CUR_GND (DC Maj-cat CURRENT-GNG) · AUTO-GND L-7D / L-4WK AUTO_GND_L7D / _L4W · LYSP-GND
    BGT LYSP_GND · MODEL MBQ MDL_MBQ · <MON> BGT MBQ DISP_MBQ (DISP-MBQ-PUR) · TTL STK STORE_STK_Q (all store slocs) ·
    0001 STK_0001 · BGT SALE V BGT_V · PD SALE TGT = BGT_V / days of month (DC Maj-cat TD-TGT) · sale TD / MTD / L-7D / L-4WK
    SALE_* (AVG = / 7, / 30 as DC Maj-cat) · STR and GP-PSF = DC Maj-cat's formulas (XD_* parts) · DIV-GP-PSF / DIV-ACH% =
    DC Maj-cat's DIV GP / DIV GP ACH (the MRST's ST-GP-PSF / ST-ACH%: at DC level the reference is the division, not a store)
    DC STOCK = DC Maj-cat's DH24 / DW01 / DK04 Q and V, MSA-V02-Q, CO-STK-V
Blank (no DC-level source): FRESH / C_ART / BS_FIX, ALC GND, AUTO-GND TD, LYSP-GND AUTO, ACT GND, AUTO / LYSP MBQ (and their
QTY GAPs), 0006 / 0017, QTR / SSN / LYSP sales, BGT-GP AVG-PSF. Store-only MRST columns (ST-FLR INST GND, INST GONDOLA VS BGT FIX)
are left out. Columns / headings: until a MIS admin saves a set (PULSE.MRDC_GAP_CONFIG, made on the first save) the page shows
these. Remove this file, its include in mis.py, the "stk-plan-dc" page entries and deploy/add_current_mrdc_display_gap.sql to undo.
"""
from . import mis_dc_rpt as dc
from .mis_explorer_engine import Explorer

SCH = dc.SCH
T_CFG = f"{SCH}.MRDC_GAP_CONFIG"
TOT = {"SDH_T_BGT_V": "BGT_V", "SDH_T_MTD": "SALE_MTD", "SDH_T_DISP": "DISP_MBQ", "SDH_T_0001": "STK_0001"}
_DC_SRC = dc._source(dc.T_MJ)


def _source(ready):
    tot = ", ".join(f"SUM(s.{c}) OVER (PARTITION BY s.AS_OF) AS {k}" for k, c in TOT.items())
    return f"(SELECT s.*, {tot} FROM {_DC_SRC(ready)} s)"


NULLN = "CAST(NULL AS NUMBER)"


def _s(c):
    return f"SUM({c})"


def _pct(num, den):
    """(num / den - 1) x 100, 0 when den is 0 (as CURRENT MRST)."""
    return f"IFF(NVL({den}, 0) = 0, 0, ({num}) / ({den}) * 100 - 100)"


def _flag(p):
    return f"IFF(ABS({p}) > 20, 'GAP', '')"


def _share(c, tot):
    return f"{_s(c)} / NULLIF(MAX({tot}), 0) * 100"


def _cols(mon):
    """[(band, id, label, fmt, sql)] in CURRENT MRST DISPLAY GAP's order (fmt: x decimal, q quantity, v value, p percent, t text)."""
    bgt, mdl, l7d = _s("CUR_GND"), _s("MDL_GND"), _s("AUTO_GND_L7D")
    bmbq, mmbq = _s("DISP_MBQ"), _s("MDL_MBQ")
    sh_bgt, sh_mtd, sh_0001 = _share("BGT_V", "SDH_T_BGT_V"), _share("SALE_MTD", "SDH_T_MTD"), _share("STK_0001", "SDH_T_0001")
    pd_tgt = "SUM(BGT_V / NULLIF(DIM_N, 0))"
    one_div = "COUNT(DISTINCT DIV) = 1"

    def gp(w):
        return f"IFF(SUM(XD_AREA_{w}) > 0, NVL(SUM(XD_HGM_{w}), 0) / SUM(XD_AREA_{w}), NULL)"

    def div_gp(w):
        return f"IFF({one_div}, MAX(DIV_HGM_{w}) / NULLIF(MAX(DIV_AREA_{w}), 0), NULL)"

    def strw(w):
        cogs = f"(NVL(SUM(XD_SALE_V_{w}), 0) - NVL(SUM(XD_GM_V_{w}), 0))"
        return f"IFF({cogs} <> 0, NVL(SUM(XD_STK_V_{w}), 0) / NULLIF({cogs}, 0), NULL)"

    F, FB, FA, FL, FC = ("FIXTURE(GONDOLA)", "FIXTURE(GONDOLA) / BGT GND", "FIXTURE(GONDOLA) / AUTO-GND",
                         "FIXTURE(GONDOLA) / LYSP-GND", "FIXTURE(GONDOLA) / ACT GND")
    G, Q, K, D, C, CB = "FIXTURE(GONDOLA )GAP", "QTY GAP", "STK QTY", "DC STOCK", "CONT%", "CONTB% GAP"
    B, S, R, P = "BGT SALE -V", "SALE-V-(REF-DATA)-ACT", "1+6-STR", "PD-AVG-GP-PSF"
    PG, PA = "PD-AVG-GP-PSF / DIV-GP-PSF", "PD-AVG-GP-PSF / DIV-ACH%"
    p_mdl, p_l7d = _pct(bgt, mdl), _pct(bgt, l7d)
    q_mdl = _pct(bmbq, mmbq)
    cb_bgt, cb_mtd = _pct(sh_0001, sh_bgt), _pct(sh_0001, sh_mtd)
    dc_q = "NVL(SUM(DH24_Q), 0) + NVL(SUM(DW01_Q), 0) + NVL(SUM(DK04_Q), 0)"
    dc_v = "NVL(SUM(DH24_V), 0) + NVL(SUM(DW01_V), 0) + NVL(SUM(DK04_V), 0)"
    return [
        (F, "SD_MDL_GND", "ST\nMDL\nGND", "x", mdl),
        (FB, "SD_BGT_FIX", "TTL BGT\nFIX-MTH", "x", bgt),
        (FB, "SD_BGT_FRESH", "FRESH\nGND", "x", NULLN),
        (FB, "SD_BGT_CART", "C_ART\nGND", "x", NULLN),
        (FB, "SD_BGT_BSFIX", "BS_FIX\nGND", "x", NULLN),
        (F, "SD_ALC_GND", "ALC\nGND", "x", NULLN),
        (FA, "SD_AUTO_TD", "TD", "x", NULLN),
        (FA, "SD_AUTO_L7D", "L-7D", "x", l7d),
        (FA, "SD_AUTO_L4W", "L-4WK", "x", _s("AUTO_GND_L4W")),
        (FL, "SD_LYSP_BGT", "BGT", "x", _s("LYSP_GND")),
        (FL, "SD_LYSP_AUTO", "AUTO", "x", NULLN),
        (FC, "SD_ACT_TTL", "TTL-ACT\nGONDOLA", "x", NULLN),
        (FC, "SD_ACT_FRESH", "FRESH\nGND", "x", NULLN),
        (FC, "SD_ACT_CART", "C_ART\nGND", "x", NULLN),
        (FC, "SD_ACT_BSFIX", "BS_FIX\nGND", "x", NULLN),
        (G, "SD_GAP_MDL", "BGT VS\nMODEL-FIX", "x", f"{bgt} - {mdl}"),
        (G, "SD_GAP_MDL_PCT", "BGT VS\nMODEL-G/D%", "p", p_mdl),
        (G, "SD_GAP_L7D", "BGT VS\nAUTO(L7D)-FIX", "x", f"{bgt} - {l7d}"),
        (G, "SD_GAP_L7D_PCT", "BGT VS\nAUTO(L7D)-G/D%", "p", p_l7d),
        (Q, "SD_QG_MDL", "BGT VS MODEL\nQTY GAP", "p", q_mdl),
        (Q, "SD_QG_MDL_F", "GAP", "t", _flag(q_mdl)),
        (Q, "SD_QG_AUTO", "BGT VS AUTO\nQTY GAP", "p", NULLN),
        (Q, "SD_QG_AUTO_F", "GAP ", "t", "CAST(NULL AS VARCHAR)"),
        (Q, "SD_QG_LYSP", "BGT VS LYSP\nQTY GAP", "p", NULLN),
        (Q, "SD_QG_LYSP_F", "GAP  ", "t", "CAST(NULL AS VARCHAR)"),
        (K, "SD_MDL_MBQ", "MODEL\nMBQ", "q", mmbq),
        (K, "SD_BGT_MBQ", f"{mon} BGT\nMBQ", "q", bmbq),
        (K, "SD_AUTO_MBQ", "AUTO\nL(7D)", "q", NULLN),
        (K, "SD_TTL_STK", "TTL STK\n(ALL SLOC)", "q", _s("STORE_STK_Q")),
        (K, "SD_STK_0001", "0001", "q", _s("STK_0001")),
        (K, "SD_STK_0006", "0006", "q", NULLN),
        (K, "SD_STK_0017", "0017", "q", NULLN),
        (D, "SD_DC_MSA_Q", "MSA\nV02-Q", "q", _s("MSA_V02_Q")),
        (D, "SD_DC_DH24_Q", "DH24\nSTK-Q", "q", _s("DH24_Q")),
        (D, "SD_DC_DW01_Q", "DW01\nSTK-Q", "q", _s("DW01_Q")),
        (D, "SD_DC_DK04_Q", "DK04\nSTK-Q", "q", _s("DK04_Q")),
        (D, "SD_DC_TTL_Q", "TTL DC\nSTK-Q", "q", dc_q),
        (D, "SD_DC_DH24_V", "DH24\nSTK-V", "v", _s("DH24_V")),
        (D, "SD_DC_DW01_V", "DW01\nSTK-V", "v", _s("DW01_V")),
        (D, "SD_DC_DK04_V", "DK04\nSTK-V", "v", _s("DK04_V")),
        (D, "SD_DC_CO_V", "CO\nSTK-V", "v", f"NVL(SUM(STORE_STK_V), 0) + {dc_v}"),
        (C, "SD_CT_BGT_V", "SALE\nBGT-V", "p", sh_bgt),
        (C, "SD_CT_MTD_V", "SALE\nMTD-V", "p", sh_mtd),
        (C, "SD_CT_BGT_DISP", "BGT\nDISP-Q", "p", _share("DISP_MBQ", "SDH_T_DISP")),
        (C, "SD_CT_0001_Q", "0001\nSTK-Q", "p", sh_0001),
        (C, "SD_CT_AUTO_Q", "AUTO\nSTK-Q", "p", NULLN),
        (C, "SD_CT_LYSP_Q", "LYSP\nSTK-Q", "p", NULLN),
        (CB, "SD_CB_BGT", "BGT SALE VS ACT\nSTK CONTB%", "p", cb_bgt),
        (CB, "SD_CB_BGT_F", "BGT SALE VS ACT\nSTK CONTB%-GAP", "t", _flag(cb_bgt)),
        (CB, "SD_CB_MTD", "MTD SALE VS ACT\nSTK 0001 CONTB%", "p", cb_mtd),
        (CB, "SD_CB_MTD_F", "MTD SALE VS ACT\nSTK 0001 CONTB%-GAP", "t", _flag(cb_mtd)),
        (B, "SD_PD_TGT", "PD\nSALE\nTGT", "v", pd_tgt),
        (B, "SD_MTH_TGT", "MTH\nTGT", "v", _s("BGT_V")),
        (B, "SD_MTH_BGT", "MTH\nBGT", "v", _s("BGT_V")),
        (S, "SD_S_TD", "TD", "v", _s("SALE_TD")),
        (S, "SD_S_MTD", "MTD", "v", _s("SALE_MTD")),
        (S, "SD_S_AVG_L7D", "AVG\nL-7D", "v", "SUM(SALE_L7D) / 7"),
        (S, "SD_S_AVG_L4W", "AVG\nL-4WK", "v", "SUM(SALE_L4W) / 30"),
        (S, "SD_S_L7D", "L-7D", "v", _s("SALE_L7D")),
        (S, "SD_S_L4W", "L-4WK", "v", _s("SALE_L4W")),
        (S, "SD_S_QTR", "QTR\nTILL-DT", "v", NULLN),
        (S, "SD_S_SSN_LM", "SSN\nTILL-LM", "v", NULLN),
        (S, "SD_S_LYSP_SSN", "LYSP\nSSN", "v", NULLN),
        (S, "SD_S_LYSP_MTH", "LYSP\nMTH", "v", NULLN),
        (S, "SD_PD_ACH", "PD\nSALE\nACH%", "p", f"{_s('SALE_TD')} / NULLIF({pd_tgt}, 0) * 100"),
        (R, "SD_STR_TD", "TD\nSTR", "x", strw("TD")),
        (R, "SD_STR_L7D", "L-7D\nSTR", "x", strw("L7D")),
        (R, "SD_STR_L4W", "L-4WK\nSTR", "x", strw("L30D")),
        (P, "SD_GP_BGT", "BGT-GP\nAVG-PSF", "x", NULLN),
        (P, "SD_GP_TD", "TD\nGP\nPSF", "x", gp("TD")),
        (P, "SD_GP_L7D", "L-7D\nGP\nPSF", "x", gp("L7D")),
        (P, "SD_GP_L4W", "L-4WK\nGP\nPSF", "x", gp("L30D")),
        (PG, "SD_DIVGP_TD", "TD", "x", div_gp("TD")),
        (PG, "SD_DIVGP_L7D", "L-7D", "x", div_gp("L7D")),
        (PG, "SD_DIVGP_L4W", "L-4WK", "x", div_gp("L30D")),
        (PA, "SD_DIVACH_TD", "TD", "p", f"IFF({one_div}, 100 * {gp('TD')} / NULLIF(MAX(DIV_HGM_TD) / NULLIF(MAX(DIV_AREA_TD), 0), 0), NULL)"),
        (PA, "SD_DIVACH_L7D", "L-7D", "p", f"IFF({one_div}, 100 * {gp('L7D')} / NULLIF(MAX(DIV_HGM_L7D) / NULLIF(MAX(DIV_AREA_L7D), 0), 0), NULL)"),
        (PA, "SD_DIVACH_L4W", "L-4WK", "p", f"IFF({one_div}, 100 * {gp('L30D')} / NULLIF(MAX(DIV_HGM_L30D) / NULLIF(MAX(DIV_AREA_L30D), 0), 0), NULL)"),
    ]


_CAT = {"key": None, "val": None}


def _catalogue(base, ready):
    mon = dc._mon(ready)
    if _CAT["key"] == (mon, id(base)):
        return _CAT["val"]
    gl = []
    for band, cid, lab, fmt, sql in _cols(mon):
        if not gl or gl[-1]["group"] != band:
            gl.append({"group": band, "cols": []})
        gl[-1]["cols"].append({"id": cid, "label": lab, "fmt": fmt, "sql": sql})
    val = {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": list(base["cols"]) + list(TOT)}
    _CAT.update(key=(mon, id(base)), val=val)
    return val


def _meta(refresh=False):
    m = dc._meta_for("mj", refresh)
    if not m.get("cat"):
        return m
    return dict(m, cat=_catalogue(m["cat"], m.get("ready")))


# PRODUCT HIREARCHY: SEG, DIV, SUB DIV, MAJ CAT, SSN and the as-at DATE (the DC Maj-cat row's keys)
DIM_LABELS = {"_d_SEG": "SEG", "_d_DIV": "DIV", "_d_SUB_DIV": "SUB\nDIV", "_d_MAJ_CAT": "MAJ\nCAT", "_d_SSN": "SSN", "_d_DAY_LBL": "DATE"}


def default_cols(mon="CM"):
    return [c[1] for c in _cols(mon)]


def default_layout(mon="CM"):
    groups = [{"name": "PRODUCT HIREARCHY", "cols": list(DIM_LABELS)}]
    for band, cid, _l, _f, _q in _cols(mon):
        if groups[-1]["name"] == band:
            groups[-1]["cols"].append(cid)
        else:
            groups.append({"name": band, "cols": [cid]})
    return {"order": list(DIM_LABELS) + default_cols(mon), "frozen": {"_d_MAJ_CAT": 1}, "widths": {}, "groups": groups, "outline": {}}


class _MrdcGap(Explorer):
    def config(self, refresh=False):
        """The admin's saved columns, or - until a MIS admin saves some - CURRENT MRST's format at DC level."""
        own = super().config(refresh)
        if own.get("updated_by") is None and own.get("updated_at") is None:
            mon = dc._mon(_meta(False).get("ready"))
            return dict(own, cols=default_cols(mon), layout=default_layout(mon), labels=dict(DIM_LABELS))
        return dict(own, labels=dict(DIM_LABELS, **(own.get("labels") or {})))


ENGINE = _MrdcGap(
    key="mrdc", prefix="/api/v1/mis/mrdc-gap", name="CURRENT MRDC DISPLAY GAP", read=dc._read, connect=dc._connect, meta=_meta,
    source=_source, source_label=f"{dc.T_MJ} (the DC Maj-cat report's rows) - " + dc.SRC_LABEL, levels=dc.LEVELS_MJ,
    presets={"store": ["DIV", "MAJ_CAT"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]}, cfg_table=T_CFG, default_cols=default_cols(),
    tile_sql=dc.DC_MJ.tile_sql, grain=["DAY_LBL", "SEG", "DIV", "SUB_DIV", "MAJ_CAT"],
    first_dims=[("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB-DIV"), ("MAJ_CAT", "MAJ"), ("SSN", "SSN"), ("DAY_LBL", "DATE")],
    search=["SEG", "DIV", "SUB_DIV", "MAJ_CAT", "DAY", "MON"], rank_sql="SUM(NVL(SALE_MTD, 0))", sort_re=r"^SD_BGT_FIX$|^SD_S_MTD$",
    file_stem="CURRENT_MRDC_DISPLAY_GAP", rebuild=None, unique_grain=True, rollup=True, detail_levels=[])
router = ENGINE.router
