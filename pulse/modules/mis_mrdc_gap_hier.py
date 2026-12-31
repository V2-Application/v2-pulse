"""MRDC GAP reports - one report per gap (Planning > STK PLAN) - 14-Dec-2026, user: "both reports have 3 or 4 gaps, I want a
separate gap report for each gap, with hierarchy, and a separate link here - click it and one gap shows in one report".

CURRENT MRDC DISPLAY GAP (DC level - per maj-cat, all stores) holds three gaps; each is its own report, page and admin column set:
    page                            report              columns (the gap + the numbers it compares)
    /mis/stk-plan-mrdc-gap-gnd      MRDC GND GAP        ST-MDL-GND, CURRENT-GNG, L-7D-AUTO-GND, LYSP-GND-BGT |
                                                        BGT-Vs-MDL-FIX, BGT-Vs-MDL-GAP, BGT-Vs-AUTO-GAP (both ways), BGT-Vs-LYSP-GAP
    /mis/stk-plan-mrdc-gap-qty      MRDC QTY GAP        <MON>-MDL-DISP-Q, DISP-MBQ-PUR | BGT-Vs-MDL-Q, BGT-Vs-MDL-Q %, BGT-Vs-AUTO-Q
    /mis/stk-plan-mrdc-gap-fill     MRDC FILL RATE GAP  DISP-MBQ-PUR, 0001-STK-Q, DC-STK-Q | FILL RATE % (0001 / DISP MBQ)
Each opens as a drill-down tree Segment > Division > Sub-division > Maj-cat (Division > Maj-cat is the other preset), on the
month's latest built day like CURRENT MRDC.

DATA / FORMULAS: nothing new is built. Same rows (PULSE.DC_MJ_ROWS), source, catalogue and formulas as CURRENT MRDC DISPLAY
GAP (mis_mrdc.py). Every column is an aggregate, so each tree node's gap is recomputed on its own totals. CURRENT MRDC itself
is unchanged. Admin column sets: PULSE.MRDC_GAP_<KEY>_CFG (made on the first save). Remove this file, its include in mis.py,
the "stk-plan-mrdc-gap-*" page entries and deploy/add_stk_plan_gap_hier.sql to undo.
"""
from . import mis_dc_rpt as dc
from . import mis_mrdc as mrdc
from .mis_explorer_engine import Explorer

SCH = dc.SCH

# key -> (report name, file stem, [(heading block, [CURRENT MRDC column ids])])
GAPS = {
    "gnd": ("MRDC GND GAP", "MRDC_GND_GAP", [
        ("GND", ["V__MDL_GND", "V__CUR_GND", "V__AUTO_GND_L7D", "V__LYSP_GND"]),
        ("GND GAP", ["G__MRDC_BGT_MDL_FIX", "G__CUR_MDL", "G__AUTO_CUR", "G__CUR_AUTO", "G__CUR_LYSP"])]),
    "qty": ("MRDC QTY GAP", "MRDC_QTY_GAP", [
        ("QTY", ["V__MDL_MBQ", "V__DISP_MBQ"]),
        ("QTY GAP", ["V__MRDC_BGT_MDL_Q", "V__MRDC_BGT_MDL_Q_PCT", "V__MRDC_BGT_AUTO_Q"])]),
    "fill": ("MRDC FILL RATE GAP", "MRDC_FILL_RATE_GAP", [
        ("STOCK", ["V__DISP_MBQ", "V__STK_0001", "V__DC_Q"]),
        ("FILL RATE GAP", ["G__FILL"])]),
}
LABELS = {"V__MDL_GND": "ST-MDL-GND", "V__CUR_GND": "CURRENT-GNG", "V__AUTO_GND_L7D": "L-7D-AUTO-GND", "V__LYSP_GND": "LYSP-GND-BGT",
          "G__MRDC_BGT_MDL_FIX": "BGT-Vs-MDL-FIX", "G__CUR_MDL": "BGT-Vs-MDL-GAP", "G__AUTO_CUR": "BGT-Vs-AUTO-GAP (AUTO / BGT)",
          "G__CUR_AUTO": "BGT-Vs-AUTO-GAP (BGT / AUTO)", "G__CUR_LYSP": "BGT-Vs-LYSP-GAP", "V__DISP_MBQ": "DISP-MBQ-PUR",
          "V__STK_0001": "0001-STK-Q", "V__MRDC_BGT_MDL_Q": "BGT-Vs-MDL-Q", "V__MRDC_BGT_MDL_Q_PCT": "BGT-Vs-MDL-Q %",
          "V__MRDC_BGT_AUTO_Q": "BGT-Vs-AUTO-Q", "G__FILL": "FILL RATE %", "V__DC_Q": "DC-STK-Q",
          "_d_SEG": "SEG", "_d_DIV": "DIV", "_d_SUB_DIV": "SUB-DIV", "_d_MAJ_CAT": "MAJ"}
PRESETS = {"store": ["DIV", "MAJ_CAT"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]}


class _MrdcGap(Explorer):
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
            return dict(own, cols=cols, layout=layout, labels={k: v for k, v in LABELS.items() if k in cols or k.startswith("_d_")})
        return own


ENGINES = {}
for _k, (_name, _stem, _blocks) in GAPS.items():
    _cols = [c for _b, cs in _blocks for c in cs]
    ENGINES[_k] = _MrdcGap(
        _blocks, key=f"mrdcg{_k}", prefix=f"/api/v1/mis/mrdc-gap-{_k}", name=_name, read=dc._read, connect=dc._connect,
        meta=mrdc._meta, source=mrdc._source, source_label=dc.SRC_LABEL, levels=dc.LEVELS_MJ, presets=PRESETS,
        cfg_table=f"{SCH}.MRDC_GAP_{_k.upper()}_CFG", default_cols=_cols, tile_sql=dc.DC_MJ.tile_sql, grain=dc.DC_MJ.grain,
        first_dims=dc.DC_MJ.first_dims, search=dc.DC_MJ.search_levels, rank_sql=dc.DC_MJ.rank_sql,
        sort_re=f"^{_cols[0]}$|^V__CUR_GND$", file_stem=_stem, rebuild=dc._rebuild, unique_grain=True, rollup=True, detail_levels=[])
    ENGINES[_k].router.post("/hv-stores", dependencies=[dc._Full])(dc.dc_mj_hv_stores)   # the H/V count pop-ups if an admin adds those columns
routers = [e.router for e in ENGINES.values()]
