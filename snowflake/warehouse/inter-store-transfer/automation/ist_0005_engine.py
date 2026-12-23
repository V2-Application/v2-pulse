"""0005 PRD HU Inter Store Transfer engine (settings-driven; used by the daily ist_0005_hu.py and the portal planner).

Store return stock in SLoc 0005 packed in store HUs (GOLD.STORE_PRD_0005_HU_ART, STOCK_TYPE 'IN HU'). For every HU,
biggest first:
  An HU is NEVER split (user 23-10-2026): it is kept whole or sent whole.
  1. Own store first: if the HU's own store needs >= pass_pct of the HU pieces, the WHOLE HU stays (0005 -> 0001 at
     that store). The store keeps MBQ + its next 30 days sale (as in the regular Inter Store Transfer; actual
     last-30-days sale when the plan has no rows).
  2. Else the WHOLE HU goes to the NEAREST operating store (<= max_km) that alone needs >= pass_pct of it (up to MBQ).
  3. Else the WHOLE HU goes to the nearest RDC.
Category need = target - stock - pipeline (PULSE.IST_BGT_INPUT) - regular IST qty in - qty already kept / sent here.
GRIDS (user 22-10-2026): need is also checked against each selected budget contribution grid for `month`
(BRONZE.BUDGET_CONT_ST_MAJ_*): grid need = category target x contribution of the article's value - stock - pipeline of
that value (article attributes from BRONZE.DIM_PRODUCT) - regular IST qty in x contribution - qty kept / sent there.
A piece counts only within its category need AND every selected grid's need. A store x category without the grid, or a
value not in it, skips that grid. Needs are whole pieces.
MVGR (user 23-10-2026): MVGR contribution for ALL divisions = BUDGET_CONT_ST_MAJ_MENS_LADIES + BUDGET_CONT_ST_MAJ_KIDS_GM
(DISP_MVGR_MATRIX) against the article's DIM_PRODUCT.MACRO_MVGR.
MICRO (all divisions, user 23-10-2026): kids micro MVGR contribution table first; every other store x category takes its
share from the budget micro MVGR display qty plan (BUDGET_SALE_BGT_ST_MAJ_MICRO_MVGR_DISP_Q_PLAN: qty / store x category
total) - "fill" tables are used only where the main tables have no row for that store x category.
VND (all divisions, user 23-10-2026): kids BUDGET_CONT_ST_MAJ_VND_CONT_KIDS + men / ladies BUDGET_CONT_LADIES_AND_MENS +
GM BUDGET_CONT_GM (no store x category overlap), fill BUDGET_CONT_KIDS for kids categories the kids table lacks; vendor
codes compared as numbers against DIM_PRODUCT.MERGE_VENDOR_CODE.
Combined grids ("parts": two grids, value "A|B"): need per cell = category target x contribution A x contribution B -
stock - pipeline of that cell (- regular IST qty in x both contributions - qty already kept / sent there), rounded to
the NEAREST piece. Where one part has no contribution (or the article no value) the other part's need is used alone;
neither -> not checked. SZMVGR = Size x MVGR (all divisions), SZMICRO = Size x Micro MVGR (kids).
Previous version (partial keep + send, no combined grid): ist_0005_engine_bak_nocombo.py
"""
import collections
import csv
import json
import math
import os
import tempfile
import time

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
DEFAULTS = {"grids": ["SZ"], "month": "2026-11-01", "pass_pct": 0.70, "max_km": 150, "min_qty": 10,
            "sale30": True, "ist_deduct": True}
SIZE_ALIAS = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "XXXXXL": "5XL"}   # stock / HU size codes -> contribution codes
B = "V2RETAIL.BRONZE."
# grid -> contribution tables (table, value column) + DIM_PRODUCT attribute; `match` = share of 0005 HU pcs in the grid's
# categories whose value is in the grid (measured 22-10-2026)
GRIDS = {
    "SZ": {"label": "Size", "attr": "SIZE_1", "match": 0.92,
           "tables": [("BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM", "SZ"), ("BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS", "SZ")]},
    "SEG": {"label": "Price segment", "attr": "REG_SEG", "match": 0.98,
            "tables": [("BUDGET_CONT_ST_MAJ_CAT_SEG_CONT", "SEG")]},
    "MVGR": {"label": "MVGR (all divisions)", "attr": "MACRO_MVGR", "match": 0.71,
             "tables": [("BUDGET_CONT_ST_MAJ_MENS_LADIES", "DISP_MVGR_MATRIX"), ("BUDGET_CONT_ST_MAJ_KIDS_GM", "DISP_MVGR_MATRIX")]},
    "MICRO": {"label": "Micro MVGR (all divisions)", "attr": "MAIN_MVGR", "match": 0.64,
              "fill": [("BUDGET_SALE_BGT_ST_MAJ_MICRO_MVGR_DISP_Q_PLAN", "MICRO_MVGR")],
              "tables": [("BUDGET_CONT_ST_MAJ_MICRO_MVGR_CONT_KIDS", "MICRO_MVGR")]},
    "VND": {"label": "Vendor (all divisions)", "attr": "MERGE_VENDOR_CODE", "match": 0.70,
            "tables": [("BUDGET_CONT_ST_MAJ_VND_CONT_KIDS", "M_VND_CD"), ("BUDGET_CONT_LADIES_AND_MENS", "M_VND_CD"),
                       ("BUDGET_CONT_GM", "M_VND_CD")],
            "fill": [("BUDGET_CONT_KIDS", "M_VND_CD")]},
    "FAB1": {"label": "Fabric MVGR-1", "attr": "MACRO_MVGR", "match": 0.36,
             "tables": [("BUDGET_CONT_ST_MAJ_CAT_MVGR_1_MEN_LADIES_GM", "FAB_MAIN MVGR_1"),
                        ("BUDGET_CONT_ST_MAJ_CAT_MVGR_1_CONT_KIDS", "FAB_MAIN MVGR_1")]},
    "CLR": {"label": "Colour", "attr": "COLOR", "match": 0.09,
            "tables": [("BUDGET_CONT_ST_MAJ_CAT_CLR_CONT", "CLR")]},
    # combined cell of two grids (size x micro MVGR); value "SIZE|MICRO", falls back to one grid where the other is missing
    "SZMVGR": {"label": "Size x MVGR combined (all divisions)", "match": 0.66, "parts": ("SZ", "MVGR"), "tables": []},
    "SZMICRO": {"label": "Size x Micro MVGR combined (all divisions)", "match": 0.58, "parts": ("SZ", "MICRO"), "tables": []},
}
MONTHS = ["2026-11-01", "2026-12-01", "2027-01-01", "2027-02-01", "2027-03-01", "2027-04-01", "2027-05-01",
          "2027-06-01", "2027-07-01", "2027-08-01"]   # budget contribution months with values
SRC_HU = "V2RETAIL.GOLD.STORE_PRD_0005_HU_ART"
SRC_IN = "V2RETAIL.PULSE.IST_BGT_INPUT"
SRC_IST = "V2RETAIL.PULSE.IST_NEAREST_FIRST"
SRC_RDC = "V2RETAIL.PULSE.IST_RDC_LOCATION"
SRC_MAP = "V2RETAIL.PULSE.IST_STORE_RDC_MAP"
KPIS = "('0001', '0002', '0006', '0017', 'DH24_PRD', 'DW01_PRD', 'F_HUBPRD', 'G_HUBPRD', 'PTL')"
KEEP, KEEP_SEND, SEND, RDC = "KEEP AT STORE", "KEEP + SEND TO STORE", "SEND TO STORE", "SEND TO RDC"
COLS = ["CLOSING_DATE", "AS_OF_DT", "PLAN_RANK", "HU", "HU_DATE", "AGING_DAYS", "FROM_ST_CD", "FROM_ST_NM",
        "FROM_ZONE", "FROM_REGION", "HU_QTY", "HU_VALUE", "HU_CATS", "HU_ARTICLES", "MAIN_MAJ_CAT", "MAIN_DIV",
        "STATUS", "KEEP_QTY", "KEEP_NEED_QTY", "SEND_QTY", "TO_ST_CD", "TO_ST_NM", "TO_ZONE", "TO_REGION", "KM",
        "TO_NEED_QTY", "RDC_QTY", "RDC_CD", "RDC_KM", "PASS_QTY", "PASS_PCT", "REASON", "OWN_SALE_30D", "SALE_BASIS",
        "SALE_FROM_DT", "SALE_TO_DT"]
COL_TYPES = ["DATE", "DATE", "NUMBER", "VARCHAR", "DATE", "NUMBER", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR",
             "FLOAT", "FLOAT", "NUMBER", "NUMBER", "VARCHAR", "VARCHAR", "VARCHAR", "FLOAT", "FLOAT", "FLOAT", "VARCHAR",
             "VARCHAR", "VARCHAR", "VARCHAR", "FLOAT", "FLOAT", "FLOAT", "VARCHAR", "FLOAT", "FLOAT", "FLOAT", "VARCHAR",
             "FLOAT", "VARCHAR", "DATE", "DATE"]
ART_COLS = ["HU", "FROM_ST_CD", "STATUS", "SEG", "DIV", "MAJ_CAT", "GEN_ART", "ARTICLE", "ARTICLE_DESC", "COLOR",
            "SIZE", "MRP", "QTY", "VALUE", "KEEP_0001_QTY", "SEND_QTY", "DEST", "DEST_TYPE", "DEST_KM"]
ART_TYPES = ["VARCHAR"] * 11 + ["FLOAT"] * 5 + ["VARCHAR", "VARCHAR", "FLOAT"]


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def km(a, b):
    p1, p2 = math.radians(a["LAT"]), math.radians(b["LAT"])
    dp, dl = p2 - p1, math.radians(b["LON"] - a["LON"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def norm_val(g, v):
    v = str(v if v is not None else "").strip().upper()
    return SIZE_ALIAS.get(v, v) if g == "SZ" else v


def sql_val(g, col):
    if g == "VND":   # vendor codes: text in the budget tables, number in DIM_PRODUCT
        return f"TO_VARCHAR(TRY_TO_NUMBER(TRIM({col}::VARCHAR)))"
    base = f"UPPER(TRIM({col}::VARCHAR))"
    if g != "SZ":
        return base
    whens = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in SIZE_ALIAS.items())
    return f"CASE {base} {whens} ELSE {base} END"


def settings(params=None):
    """Validated settings (defaults for anything missing)."""
    p = dict(DEFAULTS)
    p.update({k: v for k, v in (params or {}).items() if v is not None})
    p["grids"] = [g for g in GRIDS if g in (p["grids"] or [])]
    if p["month"] not in MONTHS:
        raise ValueError(f"month must be one of {MONTHS}")
    p["pass_pct"] = float(p["pass_pct"])
    if p["pass_pct"] > 1:
        p["pass_pct"] /= 100
    if not 0 < p["pass_pct"] <= 1:
        raise ValueError("pass % must be between 1 and 100")
    p["max_km"], p["min_qty"] = float(p["max_km"]), float(p["min_qty"])
    p["sale30"], p["ist_deduct"] = bool(p["sale30"]), bool(p["ist_deduct"])
    return p


def build(params=None, progress=print):
    """Run the plan. Returns {"meta", "hus": [dict per HU with COLS], "arts": [dict per HU article with ART_COLS]}."""
    p = settings(params)
    t0 = time.time()
    grids, month, pass_pct, max_km, min_qty = p["grids"], p["month"], p["pass_pct"], p["max_km"], p["min_qty"]
    conn = connect()
    try:
        cur = conn.cursor()
        progress("Reading store stock, MBQ, pipeline and 30-day sale")
        st, recv, mbq_of, sale30 = {}, {}, {}, {}
        filled = collections.defaultdict(float)   # (store, cat) -> regular IST qty in + qty kept / received here
        has_plan = cur.execute(f"SELECT SUM(PLAN_SALE_30D) > 0 FROM {SRC_IN}").fetchone()[0]
        sale_basis = ("PLAN" if has_plan else "ACTUAL L30D") if p["sale30"] else "OFF"
        for s, nm, z, r, lat, lon, cat, mbq, stk, pipe, op, asof, plan, pf, pt, l30 in cur.execute(
                f"SELECT ST_CD, ST_NM, ZONE_CODE, REGION_CODE, LAT, LON, MAJ_CAT, MBQ_BGT, STOCK_Q, PIPE_Q, OPERATING_F,"
                f" AS_OF_DT, PLAN_SALE_30D, PLAN_FROM_DT, PLAN_TO_DT, SALE_Q_L30D FROM {SRC_IN}"):
            if lat is not None and lon is not None:
                st.setdefault(s, {"LAT": float(lat), "LON": float(lon), "NM": nm, "ZONE": z, "REGION": r, "OP": op})
            if op == 1:
                recv[(s, cat)] = float(mbq or 0) - float(stk or 0) - float(pipe or 0)
                mbq_of[(s, cat)] = float(mbq or 0)
                sale30[(s, cat)] = max(float((plan if has_plan else l30) or 0), 0) if p["sale30"] else 0.0
        as_of, sale_from, sale_to = asof, pf, pt
        ist_in = collections.defaultdict(float)
        if p["ist_deduct"]:
            for s, cat, q in cur.execute(f"SELECT TO_ST_CD, MAJ_CAT, SUM(UNITS) FROM {SRC_IST} GROUP BY 1, 2"):
                filled[(s, cat)] += float(q)
                ist_in[(s, cat)] += float(q)
        rdcs = [{"CD": c, "LAT": float(la), "LON": float(lo)}
                for c, la, lo in cur.execute(f"SELECT RDC_CD, LAT, LON FROM {SRC_RDC} WHERE ACTIVE")]
        rdc_map = dict(cur.execute(f"SELECT ST_CD, RDC_CD FROM {SRC_MAP}").fetchall())
        by_prefix = collections.defaultdict(collections.Counter)   # last fallback: RDC of most stores with the same prefix
        for s, c in rdc_map.items():
            by_prefix[s[:2]][c] += 1

        progress("Reading 0005 HUs")
        def attr_sql(g, size_col):
            if "parts" in GRIDS[g]:   # combined grid: "A|B", either part may be blank
                return " || '|' || ".join(f"COALESCE({attr_sql(x, size_col)}, '')" for x in GRIDS[g]["parts"])
            return sql_val(g, size_col if g == "SZ" else f"p.{GRIDS[g]['attr']}")
        attr_cols = "".join(", " + attr_sql(g, "COALESCE(p.SIZE_1, h.SIZE)") for g in grids)
        hus, arts = {}, collections.defaultdict(list)
        for row in cur.execute(
                f"WITH p AS (SELECT * FROM {B}DIM_PRODUCT QUALIFY ROW_NUMBER() OVER (PARTITION BY ARTICLE_NUMBER"
                f" ORDER BY MODIFY_DATE DESC NULLS LAST) = 1)"
                f" SELECT h.CLOSING_DATE, h.HU, h.HU_DATE, h.AGING_DAYS, h.STORE_CODE, h.STORE_NAME, h.ZONE, h.REGION,"
                f" h.SEG, h.DIV, h.MAJ_CAT, h.GEN_ART, h.ARTICLE, h.ARTICLE_DESC, h.COLOR, h.SIZE, h.MRP, h.QTY, h.VALUE"
                f"{attr_cols} FROM {SRC_HU} h LEFT JOIN p ON p.ARTICLE_NUMBER = TRY_TO_NUMBER(h.ARTICLE)"
                f" WHERE h.STOCK_TYPE = 'IN HU' AND h.QTY > 0"):
            cd, hu, hdt, age, s, nm, z, r, seg, div, cat, gen, art, desc, col, size, mrp, q, v = row[:19]
            vals = tuple(norm_val(g, x) for g, x in zip(grids, row[19:]))
            cat = cat or "UNMAPPED"
            h = hus.setdefault((s, hu), {"CLOSING_DATE": cd, "HU": hu, "HU_DATE": hdt, "AGING_DAYS": age,
                                         "FROM_ST_CD": s, "FROM_ST_NM": nm, "FROM_ZONE": z, "FROM_REGION": r,
                                         "cats": collections.Counter(), "lines": collections.Counter(),
                                         "divs": collections.Counter(), "HU_VALUE": 0.0})
            h["cats"][cat] += float(q)
            h["lines"][(cat, vals)] += float(q)
            h["divs"][div] += float(q)
            h["HU_VALUE"] += float(v or 0)
            arts[(s, hu)].append({"HU": hu, "FROM_ST_CD": s, "SEG": seg, "DIV": div, "MAJ_CAT": cat, "GEN_ART": gen,
                                  "ARTICLE": art, "ARTICLE_DESC": desc, "COLOR": col, "SIZE": size,
                                  "MRP": float(mrp) if mrp is not None else None, "QTY": float(q),
                                  "VALUE": float(v or 0), "key": (cat, vals)})
        hu_cats = sorted({c for h in hus.values() for c in h["cats"]})

        # grid bases: (grid, store, cat, value) -> (contribution, stock + pipeline of that value)
        gbase, filled_g = {}, collections.defaultdict(float)
        sale_term = "GREATEST(COALESCE(PLAN_SALE_30D, 0), COALESCE(SALE_Q_L30D, 0))" if p["sale30"] else "0"
        need_sql = (f"SELECT ST_CD, MAJ_CAT FROM {SRC_IN} WHERE OPERATING_F = 1 AND MBQ_BGT + {sale_term} - STOCK_Q"
                    f" - PIPE_Q > 0 AND MAJ_CAT IN (SELECT DISTINCT MAJ_CAT FROM {SRC_HU} WHERE STOCK_TYPE = 'IN HU')")
        cell_have = {}   # combined grids: (grid, store, cat, "A|B") -> stock + pipeline of that cell

        def load_base(g, key):
            progress(f"Reading {GRIDS[g]['label']} contribution ({month[:7]}) and stock by {GRIDS[g]['label'].lower()}")
            vcol = GRIDS[g]["tables"][0][1]
            src = " UNION ALL ".join(f'SELECT ST_CD, MAJ_CAT_CD, "{c}" V, "{month}" CONT FROM {B}{t}'
                                     for t, c in GRIDS[g]["tables"])
            if GRIDS[g].get("fill"):   # qty plans -> share of the store x category, only where the main tables have none
                main = " UNION ".join(f'SELECT ST_CD, MAJ_CAT_CD FROM {B}{t} WHERE "{month}" IS NOT NULL'
                                      for t, _ in GRIDS[g]["tables"])
                src += "".join(f' UNION ALL SELECT ST_CD, MAJ_CAT_CD, "{c}" V, "{month}" / NULLIF(SUM("{month}") OVER '
                               f'(PARTITION BY ST_CD, MAJ_CAT_CD), 0) CONT FROM {B}{t} WHERE "{month}" IS NOT NULL '
                               f'AND (ST_CD, MAJ_CAT_CD) NOT IN ({main})' for t, c in GRIDS[g]["fill"])
            n0 = len(gbase)
            for s, cat, v, cont, have in cur.execute(f"""
                    WITH need AS ({need_sql}),
                    c AS (SELECT ST_CD, MAJ_CAT_CD MAJ_CAT, {sql_val(g, 'V')} V, SUM(CONT) CONT FROM ({src})
                          WHERE CONT IS NOT NULL AND (ST_CD, MAJ_CAT_CD) IN (SELECT ST_CD, MAJ_CAT FROM need)
                          GROUP BY 1, 2, 3),
                    a AS (SELECT ARTICLE_NUMBER, {sql_val(g, GRIDS[g]['attr'])} V FROM {B}DIM_PRODUCT
                          QUALIFY ROW_NUMBER() OVER (PARTITION BY ARTICLE_NUMBER ORDER BY MODIFY_DATE DESC NULLS LAST) = 1),
                    dt AS (SELECT MAX(DT) D FROM {B}DAY_WISE_ST_VAR_STOCK WHERE KPI = '0001'
                           AND DT <= (SELECT MAX(AS_OF_DT) FROM {SRC_IN})),
                    k AS (SELECT d.ST_CD, d.MAJ_CAT, a.V, d.KPI, SUM(d.STOCK_Q) Q FROM {B}DAY_WISE_ST_VAR_STOCK d
                          JOIN a ON a.ARTICLE_NUMBER = d.ARTICLE_NUMBER
                          WHERE d.DT = (SELECT D FROM dt) AND d.KPI IN {KPIS}
                            AND (d.ST_CD, d.MAJ_CAT) IN (SELECT ST_CD, MAJ_CAT FROM need) GROUP BY 1, 2, 3, 4),
                    ks AS (SELECT ST_CD, MAJ_CAT, V, SUM(GREATEST(Q, 0)) Q FROM k GROUP BY 1, 2, 3),
                    it AS (SELECT i.FINAL_DEST ST_CD, i.MAJ_CAT, a.V, SUM(i.QTY) Q FROM V2RETAIL.GOLD.CO_INTRANSIT_HU_ART i
                           JOIN a ON a.ARTICLE_NUMBER = TRY_TO_NUMBER(i.ARTICLE)
                           WHERE i.FINAL_DEST_TYPE = 'STORE' GROUP BY 1, 2, 3)
                    SELECT c.ST_CD, c.MAJ_CAT, c.V, c.CONT, COALESCE(ks.Q, 0) + COALESCE(it.Q, 0)
                    FROM c LEFT JOIN ks ON ks.ST_CD = c.ST_CD AND ks.MAJ_CAT = c.MAJ_CAT AND ks.V = c.V
                           LEFT JOIN it ON it.ST_CD = c.ST_CD AND it.MAJ_CAT = c.MAJ_CAT AND it.V = c.V"""):
                gbase[(key, s, cat, v)] = (float(cont), float(have))
            progress(f"{GRIDS[g]['label']}: {len(gbase) - n0:,} store x category x {vcol} rows")

        def load_cells(g):
            progress(f"Reading stock by {GRIDS[g]['label'].lower()}")
            both = " INTERSECT ".join(
                "(" + " UNION ".join(f'SELECT ST_CD, MAJ_CAT_CD FROM {B}{t} WHERE "{month}" IS NOT NULL'
                                     for t, _ in GRIDS[x]["tables"] + GRIDS[x].get("fill", [])) + ")"
                for x in GRIDS[g]["parts"])
            for s, cat, v, have in cur.execute(f"""
                    WITH need AS ({need_sql}),
                    mc AS (SELECT ST_CD, MAJ_CAT_CD MAJ_CAT FROM ({both})
                           WHERE (ST_CD, MAJ_CAT_CD) IN (SELECT ST_CD, MAJ_CAT FROM need)),
                    a AS (SELECT ARTICLE_NUMBER, {attr_sql(g, 'SIZE_1').replace('p.', '')} V FROM {B}DIM_PRODUCT
                          QUALIFY ROW_NUMBER() OVER (PARTITION BY ARTICLE_NUMBER ORDER BY MODIFY_DATE DESC NULLS LAST) = 1),
                    dt AS (SELECT MAX(DT) D FROM {B}DAY_WISE_ST_VAR_STOCK WHERE KPI = '0001'
                           AND DT <= (SELECT MAX(AS_OF_DT) FROM {SRC_IN})),
                    k AS (SELECT d.ST_CD, d.MAJ_CAT, a.V, d.KPI, SUM(d.STOCK_Q) Q FROM {B}DAY_WISE_ST_VAR_STOCK d
                          JOIN a ON a.ARTICLE_NUMBER = d.ARTICLE_NUMBER
                          WHERE d.DT = (SELECT D FROM dt) AND d.KPI IN {KPIS}
                            AND (d.ST_CD, d.MAJ_CAT) IN (SELECT ST_CD, MAJ_CAT FROM mc) GROUP BY 1, 2, 3, 4),
                    ks AS (SELECT ST_CD, MAJ_CAT, V, SUM(GREATEST(Q, 0)) Q FROM k GROUP BY 1, 2, 3),
                    it AS (SELECT i.FINAL_DEST ST_CD, i.MAJ_CAT, a.V, SUM(i.QTY) Q FROM V2RETAIL.GOLD.CO_INTRANSIT_HU_ART i
                           JOIN a ON a.ARTICLE_NUMBER = TRY_TO_NUMBER(i.ARTICLE)
                           WHERE i.FINAL_DEST_TYPE = 'STORE' AND (i.FINAL_DEST, i.MAJ_CAT) IN (SELECT ST_CD, MAJ_CAT FROM mc)
                           GROUP BY 1, 2, 3)
                    SELECT COALESCE(ks.ST_CD, it.ST_CD), COALESCE(ks.MAJ_CAT, it.MAJ_CAT), COALESCE(ks.V, it.V),
                           COALESCE(ks.Q, 0) + COALESCE(it.Q, 0)
                    FROM ks FULL JOIN it ON it.ST_CD = ks.ST_CD AND it.MAJ_CAT = ks.MAJ_CAT AND it.V = ks.V"""):
                cell_have[(g, s, cat, v)] = float(have)
            progress(f"{GRIDS[g]['label']}: {len(cell_have):,} store x category x cell rows")

        for g in grids:
            if "parts" in GRIDS[g]:
                for i, x in enumerate(GRIDS[g]["parts"]):
                    load_base(x, f"{g}#{i}")
                load_cells(g)
            else:
                load_base(g, g)

        def own_need(s, c):
            return max(recv[(s, c)] + sale30.get((s, c), 0) - filled[(s, c)], 0) if (s, c) in recv else 0

        def recv_need(s, c):
            return max(recv[(s, c)] - filled[(s, c)], 0) if (s, c) in recv else 0

        def ckey(g, s, c, v):
            """(grid key, value) whose need applies to this piece; combined grid -> cell, else part 1, else part 2."""
            if "parts" not in GRIDS[g]:
                return g, v
            a, b = (v.split("|", 1) + [""])[:2]
            ha = a and (f"{g}#0", s, c, a) in gbase
            hb = b and (f"{g}#1", s, c, b) in gbase
            return (g, v) if ha and hb else (f"{g}#0", a) if ha else (f"{g}#1", b) if hb else (None, None)

        def grid_need(g, s, c, v, own):
            if (s, c) not in recv:
                return None
            k, kv = ckey(g, s, c, v)
            target0 = mbq_of[(s, c)] + (sale30.get((s, c), 0) if own else 0)
            if k in GRIDS and "parts" in GRIDS[k]:   # combined cell, nearest piece
                a, b = kv.split("|", 1)
                cont = gbase[(f"{k}#0", s, c, a)][0] * gbase[(f"{k}#1", s, c, b)][0]
                n = target0 * cont - cell_have.get((k, s, c, kv), 0) - ist_in[(s, c)] * cont - filled_g[(k, s, c, kv)]
                return max(math.floor(n + 0.5), 0)
            b = gbase.get((k, s, c, kv)) if k else None
            if b is None:
                return None   # no contribution for it: this grid is not checked
            cont, have = b
            return max(math.floor(target0 * cont - have - ist_in[(s, c)] * cont - filled_g[(k, s, c, kv)] + 1e-9), 0)

        def alloc(s, lines, own):
            """Qty of HU lines {(cat, values): qty} the store needs: within the category AND every grid need."""
            got, cat_left, used = {}, {}, collections.defaultdict(float)
            for (c, vals), q in sorted(lines.items(), key=lambda kv: (kv[0][0], -kv[1], kv[0][1])):
                if q <= 0:
                    continue
                if c not in cat_left:
                    cat_left[c] = own_need(s, c) if own else recv_need(s, c)
                a = min(q, cat_left[c])
                for g, v in zip(grids, vals):
                    if a <= 0:
                        break
                    n = grid_need(g, s, c, v, own)
                    if n is not None:
                        a = min(a, n - used[(ckey(g, s, c, v), c)])
                a = math.floor(max(a, 0) + 1e-9)
                if a > 0:
                    got[(c, vals)] = a
                    cat_left[c] -= a
                    for g, v in zip(grids, vals):
                        used[(ckey(g, s, c, v), c)] += a
            return got

        def book(s, lines):
            for (c, vals), q in lines.items():
                filled[(s, c)] += q
                for g, v in zip(grids, vals):
                    if "parts" in GRIDS[g]:   # book the cell and both single parts (used by the fallbacks)
                        a, b = (v.split("|", 1) + [""])[:2]
                        filled_g[(g, s, c, v)] += q
                        filled_g[(f"{g}#0", s, c, a)] += q
                        filled_g[(f"{g}#1", s, c, b)] += q
                    else:
                        filled_g[(g, s, c, v)] += q

        progress(f"Planning {len(hus):,} HUs")
        ops = [s for s, d in st.items() if d["OP"] == 1]
        near = {}
        for s in {h["FROM_ST_CD"] for h in hus.values()}:
            if s in st:
                near[s] = sorted((round(km(st[s], st[t]), 1), t) for t in ops if t != s and km(st[s], st[t]) <= max_km)

        out, art_out, rank = [], [], 0
        coverage = collections.Counter()
        for key, h in sorted(hus.items(), key=lambda kv: (-sum(kv[1]["cats"].values()), kv[1]["HU"])):
            s, qty = h["FROM_ST_CD"], sum(h["cats"].values())
            for (c, vals), q in h["lines"].items():
                for g, v in zip(grids, vals):
                    if ("parts" in GRIDS[g] and ckey(g, s, c, v)[0] == g) or (g, s, c, v) in gbase:
                        coverage[g] += q
            if s in st:   # same zone / region codes as the receiving side
                h.update(FROM_ZONE=st[s]["ZONE"], FROM_REGION=st[s]["REGION"])
            h.update(HU_QTY=qty, HU_CATS=len(h["cats"]), HU_ARTICLES=len(arts[key]),
                     MAIN_MAJ_CAT=h["cats"].most_common(1)[0][0], MAIN_DIV=max(h["divs"], key=lambda d: h["divs"][d]),
                     AS_OF_DT=as_of, KEEP_QTY=0.0, KEEP_NEED_QTY=0.0, SEND_QTY=0.0, TO_ST_CD=None, TO_ST_NM=None,
                     TO_ZONE=None, TO_REGION=None, KM=None, TO_NEED_QTY=0.0, RDC_QTY=0.0, RDC_CD=None, RDC_KM=None,
                     REASON=None, SALE_BASIS=sale_basis, SALE_FROM_DT=sale_from, SALE_TO_DT=sale_to,
                     OWN_SALE_30D=sum(sale30.get((s, c), 0) for c in h["cats"]), PLAN_RANK=None)
            own_fit = sum(alloc(s, h["lines"], True).values())    # 1. own store first - HU kept whole
            h["KEEP_NEED_QTY"] = own_fit
            to, best = None, (0, None)
            if own_fit < pass_pct * qty - 1e-9 and s in near:     # 2. nearest store needing >= pass % - HU sent whole
                for k, t in near[s]:
                    fit = sum(alloc(t, h["lines"], False).values())
                    if fit > best[0]:
                        best = (fit, t)
                    if fit >= min_qty and fit >= pass_pct * qty - 1e-9:
                        to = (k, t, fit)
                        break
            if own_fit >= pass_pct * qty - 1e-9:
                rank += 1
                h.update(PLAN_RANK=rank, STATUS=KEEP, KEEP_QTY=qty, PASS_QTY=own_fit, PASS_PCT=round(own_fit / qty, 4),
                         REASON=None if own_fit >= qty else f"Own store needs {own_fit:.0f} of {qty:.0f} pc - whole HU kept")
                book(s, h["lines"])
            elif to:
                k, t, fit = to
                rank += 1
                h.update(PLAN_RANK=rank, STATUS=SEND, SEND_QTY=qty, TO_ST_CD=t, TO_ST_NM=st[t]["NM"],
                         TO_ZONE=st[t]["ZONE"], TO_REGION=st[t]["REGION"], KM=k, TO_NEED_QTY=fit, PASS_QTY=fit,
                         PASS_PCT=round(fit / qty, 4),
                         REASON=None if fit >= qty else f"{t} needs {fit:.0f} of {qty:.0f} pc - whole HU sent")
                book(t, h["lines"])
            else:
                pass_qty = max(own_fit, best[0])
                h.update(PASS_QTY=pass_qty, PASS_PCT=round(pass_qty / qty, 4))
                h.update(STATUS=RDC, RDC_QTY=qty)
                if s in st and rdcs:
                    k, c = min((km(st[s], r), r["CD"]) for r in rdcs)
                    h.update(RDC_CD=c, RDC_KM=round(k, 1))
                else:
                    h.update(RDC_CD=rdc_map.get(s) or
                             (by_prefix[s[:2]].most_common(1)[0][0] if by_prefix[s[:2]] else "UNMAPPED"))
                h["REASON"] = (f"Own store needs {own_fit:.0f}, best store within {max_km:.0f} km "
                               + (f"{best[1]} needs {best[0]:.0f}" if best[1] else "none")
                               + f" of {qty:.0f} pc - below {pass_pct:.0%}"
                               + ("" if s in st else "; store has no coordinates (RDC from store mapping)"))
            keep_all = h["STATUS"] == KEEP                         # HU x article split: the whole HU goes one way
            for a in sorted(arts[key], key=lambda a: (a["key"], -a["QTY"], a["ARTICLE"])):
                k_q = a["QTY"] if keep_all else 0.0
                s_q = 0.0 if keep_all else a["QTY"]
                if h["STATUS"] == RDC:
                    dest, dtype, dkm = h["RDC_CD"], "RDC", h["RDC_KM"]
                elif h["STATUS"] == SEND:
                    dest, dtype, dkm = h["TO_ST_CD"], "STORE", h["KM"]
                else:
                    dest, dtype, dkm = s, "OWN STORE 0001", 0.0
                art_out.append({**{c: a[c] for c in ART_COLS if c in a}, "STATUS": h["STATUS"], "KEEP_0001_QTY": k_q,
                                "SEND_QTY": s_q, "DEST": dest, "DEST_TYPE": dtype, "DEST_KM": dkm})
            out.append({c: h.get(c) for c in COLS})
        total = sum(h["HU_QTY"] for h in out)
        tally = {s_: {"hus": sum(1 for h in out if h["STATUS"] == s_),
                      "qty": sum(h["HU_QTY"] for h in out if h["STATUS"] == s_)} for s_ in (KEEP, KEEP_SEND, SEND, RDC)}
        meta = {"settings": p, "sale_basis": sale_basis, "as_of": str(as_of), "sale_from": str(sale_from),
                "sale_to": str(sale_to), "closing": str(out[0]["CLOSING_DATE"]) if out else None,
                "hus": len(out), "qty": total, "keep_qty": sum(h["KEEP_QTY"] for h in out),
                "send_qty": sum(h["SEND_QTY"] for h in out), "rdc_qty": sum(h["RDC_QTY"] for h in out),
                "outcomes": tally, "grid_coverage": {g: round(coverage[g] / total, 3) if total else 0 for g in grids},
                "seconds": round(time.time() - t0)}
        progress(f"Done in {meta['seconds']} s")
        return {"meta": meta, "hus": out, "arts": art_out}
    finally:
        conn.close()


def write_tables(result, table="V2RETAIL.PULSE.IST_0005_HU_PLAN", table_art="V2RETAIL.PULSE.IST_0005_HU_ART_PLAN"):
    """Publish a plan to Snowflake (the daily plan): CSV PUT + COPY into _NEW tables, then atomic SWAP."""
    p = result["meta"]["settings"]
    grids = ", ".join(GRIDS[g]["label"] for g in p["grids"]) or "none"
    conn = connect()
    try:
        cur = conn.cursor()
        for tbl, cols, types, rows, comment in [
                (table, COLS, COL_TYPES, [tuple(h[c] for c in COLS) for h in result["hus"]],
                 f"0005 PRD HU Inter Store Transfer, one row per store SLoc 0005 HU. Own store need first (0005 -> 0001),"
                 f" rest to the nearest store <= {p['max_km']:.0f} km, needed >= {p['pass_pct']:.0%} else whole HU to"
                 f" the nearest RDC. Grids checked: {grids} ({p['month'][:7]}). Built by ist_0005_engine.py"),
                (table_art, ART_COLS, ART_TYPES, [tuple(a[c] for c in ART_COLS) for a in result["arts"]],
                 "0005 PRD HU Inter Store Transfer, HU x article: KEEP_0001_QTY moves 0005 -> 0001 at the own store,"
                 " SEND_QTY goes with the HU to DEST (store or RDC). Built by ist_0005_engine.py")]:
            db_schema, name = tbl.rsplit(".", 1)
            cur.execute(f"CREATE OR REPLACE TABLE {tbl}_NEW ({', '.join(f'{c} {t}' for c, t in zip(cols, types))})"
                        f" COMMENT = '{comment}'")
            with tempfile.TemporaryDirectory() as tmp:   # bulk load: row inserts take minutes for 4 L rows
                f = os.path.join(tmp, "rows.csv")
                with open(f, "w", newline="", encoding="utf-8") as fh:
                    csv.writer(fh).writerows(rows)
                cur.execute(f"PUT 'file://{f.replace(os.sep, '/')}' @{db_schema}.%{name}_NEW AUTO_COMPRESS = TRUE")
                res = cur.execute(f"COPY INTO {tbl}_NEW FROM @{db_schema}.%{name}_NEW FILE_FORMAT = (TYPE = CSV"
                                  f" FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = TRUE) PURGE = TRUE").fetchall()
            loaded = sum(r[3] for r in res)
            assert loaded == len(rows), f"{tbl}: loaded {loaded} of {len(rows)} rows"
            cur.execute(f"CREATE TABLE IF NOT EXISTS {tbl} LIKE {tbl}_NEW")
            cur.execute(f"ALTER TABLE {tbl} SWAP WITH {tbl}_NEW")
            cur.execute(f"DROP TABLE {tbl}_NEW")
            cur.execute(f"GRANT SELECT ON TABLE {tbl} TO ROLE PULSE_SVC_ROLE")
    finally:
        conn.close()
