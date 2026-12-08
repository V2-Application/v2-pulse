"""Current MRST Display Gap - the STK PLAN explorer (08-Dec-2026; renamed the same day by the user, V65022, user: "MRST report - make a new report under Planning > STK PLAN, same format,
tabs ST DIV, ST FL DIV, ST FL SUBDIV, ST-SSN, ST_MAJCAT, data according to the selected tab").

The ST-MJ Explorer's (MRST) numbers and column layout, rolled up to the grain of the tab the viewer picks:
    ST DIV        store x division
    ST FL DIV     store x floor x division
    ST FL SUBDIV  store x floor x sub-division
    ST-SSN        store x season
    ST_MAJCAT     store x maj-cat (the MRST grain itself)
Each tab is the page's Detail view grouped by those levels (pulse/mis_ui/pages/stmj-explorer.js, "stk-plan-explorer").

DATA: nothing new is built or scheduled. Every query reads V2RETAIL.PULSE.STMJ_EXP (the ST-MJ Explorer's table, rebuilt
every morning by mis_stmj_explorer.py) with two columns added at query time:
    STK_FLR  the store x division's floor(s) - the build's Z__FLR (AKS_SILVER.SLV_SP_FLOOR_DIV, "FF,GF" when a division
             sits on more than one floor of the store); blank where DFS's space plan has no floor for it
    STK_SSN  the maj-cat's season from DFS's product master AKS_SILVER.SLV_DIM_PRODUCT (latest row per maj-cat)
The column catalogue, ratio rules (GM %, PSF, STR ... recomputed on each group's totals) and tiles are the ST-MJ
Explorer's own.

COLUMNS: until a MIS admin saves this page's own column set (PUT /config -> PULSE.STKPLN_EXP_CONFIG, made on the first
save), the page shows the ST-MJ Explorer's admin columns, names, headings and formats - the MRST format as it is.
Remove this file, its include in mis.py and the "stk-plan-explorer" page entries to undo.
"""
import collections

from . import mis_stmj_explorer as stmj
from .mis_explorer_engine import Explorer

SCH = stmj.SCH
T_CFG = f"{SCH}.STKPLN_EXP_CONFIG"
PRODUCT_DIM = "V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT"

SOURCE = (f"(SELECT t.*, NULLIF(TRIM(t.Z__FLR), '') AS STK_FLR, NULLIF(TRIM(pm.SSN), '') AS STK_SSN FROM {stmj.T_DATA} t"
          f" LEFT JOIN (SELECT UPPER(TRIM(MAJ_CAT)) AS PM_MC, SSN FROM {PRODUCT_DIM}"
          f" QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(MAJ_CAT)) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) pm"
          f" ON pm.PM_MC = UPPER(TRIM(t.MAJ_CAT)))")

# the ST-MJ levels + floor and season (both placed with the product levels: floor before division, season after maj-cat)
LEVELS = collections.OrderedDict()
for _k, _v in stmj.LEVELS.items():
    if _k == "SEG":
        LEVELS["FL"] = ("Floor", "STK_FLR", None)
    LEVELS[_k] = _v
LEVELS["SSN"] = ("Season", "STK_SSN", None)

# the five tabs (the page holds the same list): tab key -> levels
TABS = {"st-div": ["ST", "DIV"], "st-fl-div": ["ST", "FL", "DIV"], "st-fl-subdiv": ["ST", "FL", "SUB_DIV"],
        "st-ssn": ["ST", "SSN"], "st-majcat": ["ST", "MAJ_CAT"]}
PRESETS = {"store": ["ZONE", "REG", "ST", "FL", "DIV", "SUB_DIV", "MAJ_CAT"],
           "product": ["DIV", "SUB_DIV", "MAJ_CAT", "ZONE", "ST"]}


class _StkPlanExplorer(Explorer):
    def config(self, refresh=False):
        """This page's own saved columns, or - until a MIS admin saves some here - the ST-MJ Explorer's (MRST format)."""
        own = super().config(refresh)
        if own.get("updated_by") is None and own.get("updated_at") is None:
            return stmj.ENGINE.config(refresh)
        return own


ENGINE = _StkPlanExplorer(
    key="stkpl", prefix="/api/v1/mis/stk-plan-explorer", name="CURRENT MRST DISPLAY GAP", read=stmj._read, connect=stmj._connect,
    meta=stmj._meta, source=lambda ready: SOURCE, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA})", levels=LEVELS,
    presets=PRESETS, cfg_table=T_CFG, default_cols=stmj.DEFAULT_COLS, tile_sql=stmj.TILE_SQL, grain=["ST_CD", "MAJ_CAT"],
    first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
    search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "REG"], rank_sql="SUM(S_MTD__SALE_V)", sort_re=r"^S_\w+__SALE_V$",
    file_stem="CURRENT_MRST_DISPLAY_GAP", rebuild=None, link_source=False)
router = ENGINE.router
