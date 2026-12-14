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
