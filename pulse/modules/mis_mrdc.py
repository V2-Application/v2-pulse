"""CURRENT MRDC DISPLAY GAP (Planning > STK PLAN, page /mis/stk-plan-dc) - the DC Maj-cat report with its own columns.

11-Dec-2026 (V65022 / Mohit Kumar): first "the exact same report as DC_MAJ, we will update it later", then "add a column of BGT vs
model which shows the difference, from the GND section, and in QTY add BGT vs model and BGT vs auto". So this is DC Maj-cat's
explorer (same rows PULSE.DC_MJ_ROWS, same source, levels, tiles, H/V count pop-ups, Rebuild) with:
  - its own admin column set, PULSE.MRDC_X_CFG (made on the first save). Until a MIS admin saves one, it follows DC Maj-cat's
    current set with the columns below added - so DC Maj-cat's admin changes still show here until then; after the first save the
    two are independent. DC Maj-cat itself is unchanged.
  - four extra columns (difference = BGT - the other, in units):
      GND GAP  G__MRDC_BGT_MDL_FIX  BGT-Vs-MDL-FIX   CURRENT-GNG - ST-MDL-GND           (SUM(CUR_GND) - SUM(MDL_GND))
      QTY      V__MRDC_BGT_MDL_Q    BGT-Vs-MDL-Q     DISP-MBQ-PUR - <MON>-MDL-DISP-Q    (SUM(DISP_MBQ) - SUM(MDL_MBQ))
      QTY      V__MRDC_BGT_MDL_Q_PCT BGT-Vs-MDL-Q %  that gap / <MON>-MDL-DISP-Q x 100 (as Rolling Gap's GROWTH / DE-GROWTH %)
      QTY      V__MRDC_BGT_AUTO_Q   BGT-Vs-AUTO-Q    blank for now (user, 11-Dec: "keep it blank, I will update it later")
Remove this file, its include in mis.py and switch the "stk-plan-dc" page's api back to /api/v1/mis/dc-mj to undo.
"""
from . import mis_dc_rpt as dc
from .mis_explorer_engine import Explorer

SCH = dc.SCH
CFG = f"{SCH}.MRDC_X_CFG"


_source = dc._source(dc.T_MJ)   # DC Maj-cat's own rows and source


# (block, id, heading, fmt, sql, anchor) - the new columns, placed after the anchor column ("<id" = before it)
# 11-Dec-2026 (user): BGT-Vs-MDL-FIX stands before BGT-Vs-MDL-GAP
EXTRA = [("GND GAP", "G__MRDC_BGT_MDL_FIX", "BGT-Vs-MDL-FIX", "x", "NVL(SUM(CUR_GND), 0) - NVL(SUM(MDL_GND), 0)", "<G__CUR_MDL"),
         ("QTY", "V__MRDC_BGT_MDL_Q", "BGT-Vs-MDL-Q", "q", "NVL(SUM(DISP_MBQ), 0) - NVL(SUM(MDL_MBQ), 0)", "V__DISP_MBQ"),
         # 11-Dec-2026 (user): BGT-Vs-MDL-Q % = the Planning Rolling Gap "BGT vs SSN AVG GROWTH / DE-GROWTH %" formula (gap / base
         # x 100, mis_pln_explorers SSN_GR) with MODEL as the base: (BGT - MODEL) / MODEL x 100 (+ growth, - de-growth)
         ("QTY", "V__MRDC_BGT_MDL_Q_PCT", "BGT-Vs-MDL-Q %", "p",
          "(NVL(SUM(DISP_MBQ), 0) - NVL(SUM(MDL_MBQ), 0)) / NULLIF(SUM(MDL_MBQ), 0) * 100", "V__MRDC_BGT_MDL_Q"),
         ("QTY", "V__MRDC_BGT_AUTO_Q", "BGT-Vs-AUTO-Q", "q", "CAST(NULL AS NUMBER)", "V__MRDC_BGT_MDL_Q_PCT")]
_CAT = {"key": None, "val": None}


def _catalogue(base):
    """DC Maj-cat's catalogue + the EXTRA columns in their blocks (a new object - DC Maj-cat's own stays as it is)."""
    if _CAT["key"] == id(base):
        return _CAT["val"]
    groups = [dict(g, cols=list(g["cols"])) for g in base["groups"]]
    for blk, cid, lab, fmt, sql, after in EXTRA:
        g = next((x for x in groups if x["group"] == blk), None)
        if g is None:
            g = {"group": blk, "cols": []}
            groups.append(g)
        g["cols"].insert(_pos([c["id"] for c in g["cols"]], after), {"id": cid, "label": lab, "fmt": fmt, "sql": sql})
    val = dict(base, groups=groups, byId={c["id"]: c for g in groups for c in g["cols"]}, cols=list(base["cols"]))
    _CAT.update(key=id(base), val=val)
    return val


def _meta(refresh=False):
    m = dc._meta_for("mj", refresh)
    return dict(m, cat=_catalogue(m["cat"])) if m.get("cat") else m


def _pos(lst, anchor):
    """Where a column goes: after the anchor, before it when the anchor is "<id", at the end when the anchor is not there."""
    a = anchor.lstrip("<")
    if a not in lst:
        return len(lst)
    return lst.index(a) + (0 if anchor.startswith("<") else 1)


def _ins(lst, cid, anchor):
    if cid not in lst:
        lst.insert(_pos(lst, anchor), cid)


class _Mrdc(Explorer):
    def config(self, refresh=False):
        """Own saved set; until one is saved, DC Maj-cat's current set with the EXTRA columns placed at their anchors."""
        own = super().config(refresh)
        if own.get("updated_by") is not None or own.get("updated_at") is not None:
            return own
        base = dc.DC_MJ.config(refresh)
        cols, labels = list(base.get("cols") or []), dict(base.get("labels") or {})
        layout = dict(base.get("layout") or {})
        order = list(layout.get("order") or [])
        groups = [dict(g, cols=list(g.get("cols") or [])) for g in layout.get("groups") or []]
        for blk, cid, lab, _f, _q, after in EXTRA:
            _ins(cols, cid, after)
            labels.setdefault(cid, lab)
            if order:
                _ins(order, cid, after)
            g = next((x for x in groups if after.lstrip("<") in x["cols"]), None) or next((x for x in groups if x.get("name") == blk), None)
            if g is not None:
                _ins(g["cols"], cid, after)
        if order:
            layout["order"] = order
        if groups:
            layout["groups"] = groups
        return dict(base, cols=cols, labels=labels, layout=layout, updated_by=None, updated_at=None)


ENGINE = _Mrdc(
    key="mrdc", prefix="/api/v1/mis/mrdc", name="CURRENT MRDC DISPLAY GAP", read=dc._read, connect=dc._connect, meta=_meta,
    source=_source, source_label=dc.SRC_LABEL, levels=dc.LEVELS_MJ,
    presets=dc.DC_MJ.presets, cfg_table=CFG, default_cols=dc.COLS_MJ + [e[1] for e in EXTRA], tile_sql=dc.DC_MJ.tile_sql,
    grain=dc.DC_MJ.grain, first_dims=dc.DC_MJ.first_dims, search=dc.DC_MJ.search_levels, rank_sql=dc.DC_MJ.rank_sql,
    sort_re=r"^V__CUR_GND$|^V__SALE_MTD$", file_stem="CURRENT_MRDC_DISPLAY_GAP", rebuild=dc._rebuild, unique_grain=True, rollup=True,
    detail_levels=[])
router = ENGINE.router
# the H/V count pop-ups (page: <api>/hv-stores) - DC Maj-cat's own route, same answer
router.post("/hv-stores", dependencies=[dc._Full])(dc.dc_mj_hv_stores)
