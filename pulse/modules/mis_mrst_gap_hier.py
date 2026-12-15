"""MRST GAP reports - one report per gap (Planning > STK PLAN) - 14-Dec-2026, user: "both reports have 3 or 4 gaps, I want a
separate gap report for each gap, with hierarchy, and a separate link here - click it and one gap shows in one report".

CURRENT MRST DISPLAY GAP holds three gaps; each is its own report, its own page, its own admin column set:
    page                            report              columns (the gap + the numbers it compares)
    /mis/stk-plan-mrst-gap-fix      MRST FIXTURE GAP    ST-FLR INST GND, ST MDL GND, TTL BGT FIX, AUTO L-7D GND |
                                                        BGT vs MODEL-FIX / G/D%, BGT vs AUTO(L7D)-FIX / G/D%, INST GONDOLA vs BGT FIX
    /mis/stk-plan-mrst-gap-qty      MRST QTY GAP        MODEL MBQ, <MON> BGT MBQ, AUTO L(7D) |
                                                        BGT vs MODEL / AUTO / LYSP qty gap % + GAP flag (beyond +/-20%)
    /mis/stk-plan-mrst-gap-contb    MRST CONTB% GAP     SALE BGT-V, SALE MTD-V, 0001 STK-Q shares of the store |
                                                        BGT / MTD sale share vs 0001 stock share % + GAP flag
Each opens as a drill-down tree Zone > Region > Store > Floor > Division > Sub-division > Maj-cat (Product-first preset:
Division > Sub-division > Maj-cat > Zone > Store; levels can be re-ordered / dropped like on every explorer).

DATA / FORMULAS: nothing new is built. Same rows, source and formulas as CURRENT MRST DISPLAY GAP's floor engine
(mis_stk_plan_div.py, floor=True - the floor is a level here, so the installed-fixture columns are per store x floor). Every
column is an aggregate, so each tree node's gap is recomputed on its own totals. CURRENT MRST itself is unchanged.
Admin column sets: PULSE.MRST_GAP_<KEY>_CFG (made on the first save). Remove this file, its include in mis.py, the
"stk-plan-mrst-gap-*" page entries and deploy/add_stk_plan_gap_hier.sql to undo.
"""
from . import mis_stk_plan_div as div
from . import mis_stk_plan_explorer as stk
from . import mis_stmj_explorer as stmj
from .mis_explorer_engine import Explorer

SCH = stmj.SCH

# key -> (report name, file stem, [(heading block, [CURRENT MRST column ids])])
GAPS = {
    "fix": ("MRST FIXTURE GAP", "MRST_FIXTURE_GAP", [
        ("FIXTURE (GONDOLA)", ["SD_FLR_INST", "SD_MDL_GND", "SD_BGT_FIX", "SD_AUTO_L7D"]),
        ("FIXTURE(GONDOLA )GAP", ["SD_GAP_MDL", "SD_GAP_MDL_PCT", "SD_GAP_L7D", "SD_GAP_L7D_PCT", "SD_INST_VS_BGT"])]),
    "qty": ("MRST QTY GAP", "MRST_QTY_GAP", [
        ("STK QTY", ["SD_MDL_MBQ", "SD_BGT_MBQ", "SD_AUTO_MBQ"]),
        ("QTY GAP", ["SD_QG_MDL", "SD_QG_MDL_F", "SD_QG_AUTO", "SD_QG_AUTO_F", "SD_QG_LYSP", "SD_QG_LYSP_F"])]),
    "contb": ("MRST CONTB% GAP", "MRST_CONTB_GAP", [
        ("CONT%", ["SD_CT_BGT_V", "SD_CT_MTD_V", "SD_CT_0001_Q"]),
        ("CONTB% GAP", ["SD_CB_BGT", "SD_CB_BGT_F", "SD_CB_MTD", "SD_CB_MTD_F"])]),
}

LEVELS = stk.LEVELS
PRESETS = {"store": ["ZONE", "REG", "ST", "FL", "DIV", "SUB_DIV", "MAJ_CAT"],
           "product": ["DIV", "SUB_DIV", "MAJ_CAT", "ZONE", "ST"]}


class _MrstGap(Explorer):
    def __init__(self, blocks, **kw):
        self.blocks = blocks
        super().__init__(**kw)

    def config(self, refresh=False):
        """This report's own saved set; until a MIS admin saves one, its gap columns in their heading blocks."""
        own = super().config(refresh)
        if own.get("updated_by") is None and own.get("updated_at") is None:
            cols = [c for _b, cs in self.blocks for c in cs]
            layout = {"order": list(cols), "frozen": {}, "widths": {}, "outline": {},
                      "groups": [{"name": b, "cols": list(cs)} for b, cs in self.blocks]}
            return dict(own, cols=cols, layout=layout, labels=dict(div.DIM_LABELS))
        return own


ENGINES = {}
for _k, (_name, _stem, _blocks) in GAPS.items():
    _cols = [c for _b, cs in _blocks for c in cs]
    ENGINES[_k] = _MrstGap(
        _blocks, key=f"mrstg{_k}", prefix=f"/api/v1/mis/mrst-gap-{_k}", name=_name, read=stmj._read, connect=stmj._connect,
        meta=div._meta_fn(True), source=div._source, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA}) + {div.SP_VIEW}",
        levels=LEVELS, presets=PRESETS, cfg_table=f"{SCH}.MRST_GAP_{_k.upper()}_CFG", default_cols=_cols, tile_sql=stmj.TILE_SQL,
        grain=["ST_CD", "MAJ_CAT"], first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
        search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "SEG", "REG", "ZONE"], rank_sql="SUM(S_MTD__SALE_V)",
        sort_re=f"^{_cols[0]}$", file_stem=_stem, rebuild=None, link_source=False, rollup=True,
        level_extras={"ST": [("OLD_NEW", "ST\nSTATUS")]})
routers = [e.router for e in ENGINES.values()]


# ---------------------------------------------------------------------------------------------------------------------------
# DISPLAY folder (15-Dec-2026, user: "create a new folder DISPLAY and, from CURRENT MRST DISPLAY GAP, a separate report for each
# gap - FIXTURE (GONDOLA) GAP: BGT VS MODEL-FIX, BGT VS MODEL-G/D%, BGT VS AUTO(L7D)-FIX, BGT VS AUTO(L7D)-G/D%, INST GONDOLA
# VS BGT FIX; STK QTY GAP: BGT VS MODEL / AUTO / LYSP QTY GAP"). Library: Planning > STK PLAN > DISPLAY > FIXTURE (GONDOLA) GAP
# (5 reports) and DISPLAY > STK QTY GAP (3 reports) - deploy/add_stk_plan_display_folder.sql. Each report = ONE gap column (+ its
# GAP flag for the qty gaps) and the two numbers it compares, same tree / rows / formulas as MRST FIXTURE GAP / MRST QTY GAP.
# Two compared numbers CURRENT MRST does not show as columns are added to these reports' catalogue only:
#   SD_FLR_BGT_FIX  the store x floor's total BGT fix (what INST GONDOLA VS BGT FIX subtracts; per floor like ST-FLR INST GND)
#   SD_LYSP_MBQ     LYSP MBQ of the report month (V_RPT_DISPLAY_GAP - what BGT VS LYSP QTY GAP divides by)
# Pages /mis/stk-plan-mrst-gap-d<key>, APIs /api/v1/mis/mrst-gap-d<key>, admin sets PULSE.MRST_GAP_D<KEY>_CFG.
_FX, _FG, _SQ, _QG = "FIXTURE (GONDOLA)", "FIXTURE(GONDOLA )GAP", "STK QTY", "QTY GAP"
DISPLAY_GAPS = {
    "fixmdl": ("BGT VS MODEL-FIX", [(_FX, ["SD_BGT_FIX", "SD_MDL_GND"]), (_FG, ["SD_GAP_MDL"])]),
    "fixmdlpct": ("BGT VS MODEL-G/D%", [(_FX, ["SD_BGT_FIX", "SD_MDL_GND"]), (_FG, ["SD_GAP_MDL_PCT"])]),
    "fixl7d": ("BGT VS AUTO(L7D)-FIX", [(_FX, ["SD_BGT_FIX", "SD_AUTO_L7D"]), (_FG, ["SD_GAP_L7D"])]),
    "fixl7dpct": ("BGT VS AUTO(L7D)-G/D%", [(_FX, ["SD_BGT_FIX", "SD_AUTO_L7D"]), (_FG, ["SD_GAP_L7D_PCT"])]),
    "fixinst": ("INST GONDOLA VS BGT FIX", [(_FX, ["SD_FLR_INST", "SD_FLR_BGT_FIX"]), (_FG, ["SD_INST_VS_BGT"])]),
    "qtymdl": ("BGT VS MODEL QTY GAP", [(_SQ, ["SD_BGT_MBQ", "SD_MDL_MBQ"]), (_QG, ["SD_QG_MDL", "SD_QG_MDL_F"])]),
    "qtyauto": ("BGT VS AUTO QTY GAP", [(_SQ, ["SD_BGT_MBQ", "SD_AUTO_MBQ"]), (_QG, ["SD_QG_AUTO", "SD_QG_AUTO_F"])]),
    "qtylysp": ("BGT VS LYSP QTY GAP", [(_SQ, ["SD_BGT_MBQ", "SD_LYSP_MBQ"]), (_QG, ["SD_QG_LYSP", "SD_QG_LYSP_F"])]),
}
_EXTRA = [{"id": "SD_FLR_BGT_FIX", "label": "ST-FLR\nBGT FIX", "fmt": "x", "sql": div._sf("SDH_SF_BGT_FIX")},
          {"id": "SD_LYSP_MBQ", "label": "LYSP\nMBQ", "fmt": "q", "sql": "SUM(SDH_LYSP_MBQ)"}]
# a DISPLAY-only column takes the heading block / column group (outline) of the CURRENT MRST column next to it
_SIBLING = {"SD_FLR_BGT_FIX": "SD_FLR_INST", "SD_LYSP_MBQ": "SD_BGT_MBQ"}


class _DisplayGap(_MrstGap):
    """15-Dec-2026 (user: "group / ungroup columns - keep as is what we have already developed"): until a MIS admin saves
    this report's own layout, it opens with CURRENT MRST DISPLAY GAP's SAVED layout (div.ENGINE - heading blocks, column
    group / ungroup outline, names, widths) cut down to this report's columns; before CURRENT MRST has a saved layout, the
    plain gap blocks as before."""

    def config(self, refresh=False):
        own = Explorer.config(self, refresh)
        if own.get("updated_by") is not None or own.get("updated_at") is not None:
            return own
        base = super().config(refresh)
        try:
            src = div.ENGINE.config(refresh)
        except Exception:  # noqa: BLE001 - CURRENT MRST's config unreadable: the plain blocks
            return base
        lay = src.get("layout") or {}
        if src.get("updated_by") is None and src.get("updated_at") is None or not lay.get("groups"):
            return base
        cols = list(base["cols"])
        grp_of = {c: g.get("name") for g in lay["groups"] for c in (g.get("cols") or [])}
        dims = next((g for g in lay["groups"] if str(g.get("name", "")).upper().startswith("PRODUCT")), None)
        groups = [dict(dims, cols=list(dims.get("cols") or []))] if dims else [{"name": "PRODUCT HIREARCHY", "cols": list(div.DIM_LABELS)}]
        for c in cols:
            name = grp_of.get(c) or grp_of.get(_SIBLING.get(c, "")) or next(b for b, cs in self.blocks if c in cs)
            if groups[-1]["name"] == name and groups[-1] is not groups[0]:
                groups[-1]["cols"].append(c)
            else:
                groups.append({"name": name, "cols": [c]})
        src_out = lay.get("outline") or {}
        keep = set(cols) | set(groups[0]["cols"])
        outline = {k: 1 for k in keep if src_out.get(k) or src_out.get(_SIBLING.get(k, ""))}
        widths = {k: v for k, v in (lay.get("widths") or {}).items() if k in keep}
        frozen = {k: v for k, v in (lay.get("frozen") or {}).items() if k in keep} if isinstance(lay.get("frozen"), dict) else lay.get("frozen") or {}
        labels = dict(base.get("labels") or {}, **{k: v for k, v in (src.get("labels") or {}).items() if k in keep})
        layout = {"order": cols, "frozen": frozen, "widths": widths, "outline": outline, "groups": groups}
        return dict(base, layout=layout, labels=labels)
_XCAT = {"key": None, "val": None}


def _display_meta(refresh=False):
    """The floor engine's catalogue + the two DISPLAY-only columns (a copy: CURRENT MRST's catalogue is unchanged)."""
    m = div._meta_fn(True)(refresh)
    cat = m.get("cat")
    if not cat or "byId" not in cat:
        return m
    if _XCAT["key"] != id(cat):
        gl = [dict(g, cols=list(g["cols"])) for g in cat["groups"]] + [{"group": "DISPLAY GAP", "cols": [dict(c) for c in _EXTRA]}]
        _XCAT.update(key=id(cat), val=dict(cat, groups=gl, byId={c["id"]: c for g in gl for c in g["cols"]}))
    return dict(m, cat=_XCAT["val"])


for _k, (_name, _blocks) in DISPLAY_GAPS.items():
    _cols = [c for _b, cs in _blocks for c in cs]
    _stem = "".join(ch if ch.isalnum() else "_" for ch in _name).strip("_")
    ENGINES["d" + _k] = _DisplayGap(
        _blocks, key=f"mrstgd{_k}", prefix=f"/api/v1/mis/mrst-gap-d{_k}", name=_name, read=stmj._read, connect=stmj._connect,
        meta=_display_meta, source=div._source, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA}) + {div.SP_VIEW}",
        levels=LEVELS, presets=PRESETS, cfg_table=f"{SCH}.MRST_GAP_D{_k.upper()}_CFG", default_cols=_cols, tile_sql=stmj.TILE_SQL,
        grain=["ST_CD", "MAJ_CAT"], first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
        search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "SEG", "REG", "ZONE"], rank_sql="SUM(S_MTD__SALE_V)",
        sort_re=f"^{_blocks[-1][1][0]}$", file_stem=_stem, rebuild=None, link_source=False, rollup=True,
        level_extras={"ST": [("OLD_NEW", "ST\nSTATUS")]})
routers = [e.router for e in ENGINES.values()]
