"""Inter-store transfer plan for one store: send a major category's excess stock (stock above MBQ) to the nearest
short stores (stock below MBQ), nearest first, each filled up to its MBQ, until the excess is used up. The whole excess
is always placed (user 2026-10-19): if every short store is full and excess is left, round 2 fills stores selling the
category up to --cap x MBQ (default 110%) nearest first, and round 3 gives any remainder to the nearest selling store.

Usage:
  python ist_plan.py HO23 M_TEES_HS              one major category
  python ist_plan.py HO23 M_TEES_HS L_PLAZO      several
  python ist_plan.py HA11 ALL                    every major category where the store has excess
  python ist_plan.py HA11 M_JEANS --qty 1200     what-if: plan this excess qty instead of the actual one
  python ist_plan.py HO23 M_TEES_HS --days 30    take off 30 days of expected sale at every store first, then plan
  options: --days 0 (sale days to project)  --rate L30D|L7D (daily sale basis: last 30 or last 7 days)
  options: --km 500 (max straight-line distance, default none)  --min 1 (drop lines below this qty, default 1)
           --cap 1.1 (round 2 ceiling x MBQ)  --no-open (do not open the Excel file)
Run with no arguments to be asked for the inputs (IST-PLAN.bat does this).

Data: SILVER.STORE_FILL_RATE latest snapshot (ARS store x major category MBQ / stock), read through the
v2-universal-mcp sf_query tool (the local Snowflake key cannot read it); store coordinates from
PULSE.V_MST_STORE_LOCATION with the fixes in COORD_FIX / EXCLUDE. Output: plans\\<STORE>-<CAT>-<date>.xlsx.
"""
import argparse
import datetime as dt
import os
import sys
import time

import pandas as pd

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call  # noqa: E402  (generic v2-universal-mcp HTTP call)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(os.path.dirname(HERE), "plans")
# wrong coordinates in the store location master (found 2026-10-19)
COORD_FIX = {"HA11": (28.0660, 95.3260)}   # Pasighat: master has 25.778, 93.621 (near Dimapur)
EXCLUDE = ["HX51"]                         # Osmanabad: master puts it in Arunachal / Assam


def sf(sql):
    """Run a query through the MCP (500-row cap per call) and page through the whole result."""
    rows, off = [], 0
    while True:
        for attempt in range(4):   # the MCP endpoint sometimes resets the connection
            try:
                r = sap_call("sf_query", {"sql": f"SELECT * FROM ({sql}) ORDER BY 1, 2, 3 LIMIT 500 OFFSET {off}"})
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(5)
        if "rows" not in r:
            raise RuntimeError(str(r)[:500])
        rows += r["rows"]
        if len(r["rows"]) < 500:
            return pd.DataFrame(rows, columns=r.get("columns"))
        off += 500


def q(v):
    return "'" + str(v).replace("'", "''") + "'"


RATES = {"L30D": "SALE_Q_L30D / 30", "L7D": "SALE_Q_L7D / 7"}


def fill_sql(days=0, rate="L30D"):
    """Latest store x major-category snapshot with MBQ replaced by the target stock the plan works to.
    ARS MBQ = display qty (DISP_Q) + a few days of sale cover (median ~5-7 days, checked 2026-10-19), so with `days` > 0
    the target is DISP_Q + expected sale over `days` at the store's own daily rate (the user's days replace MBQ's cover;
    sale is not counted twice). days = 0 (sale not considered) keeps ARS MBQ. STOCK_NOW = STOCK_Q = today's stock."""
    sale = f"ROUND(GREATEST(COALESCE({RATES[rate]}, 0), 0) * {int(days)})"
    target = f"COALESCE(DISP_Q, MBQ) + {sale}" if days else "MBQ"
    return f"""SELECT * EXCLUDE (MBQ), MBQ AS MBQ_ARS, STOCK_Q AS STOCK_NOW, {sale} AS SALE_N, {target} AS MBQ
               FROM V2RETAIL.SILVER.STORE_FILL_RATE
               WHERE AS_OF_DT = (SELECT MAX(AS_OF_DT) FROM V2RETAIL.SILVER.STORE_FILL_RATE) AND MBQ > 0"""


STAGES = {1: "1-FILL SHORT TO TARGET", 2: "2-ABOVE TARGET (UP TO CAP)", 3: "3-NEAREST STORE (REST)"}


def plan_sql(store, cats, qty, km, min_qty, stage=1, left=None, cap=1.1, days=0, rate="L30D"):
    """stage 1: short stores filled up to MBQ. stage 2 (left = {cat: qty} still unplaced): stores selling the category
    filled up to cap x MBQ. stage 3: whatever is still left goes to the nearest store selling the category."""
    loc_fix = " ".join(f"WHEN '{k}' THEN {v[0]}" for k, v in COORD_FIX.items())
    lon_fix = " ".join(f"WHEN '{k}' THEN {v[1]}" for k, v in COORD_FIX.items())
    cat_f = "" if cats == ["ALL"] else f"AND MAJ_CAT IN ({', '.join(q(c) for c in cats)})"
    exc = f"{int(qty)}" if qty is not None else "STOCK_Q - MBQ"
    if stage > 1:   # only the categories still left, with the qty still left
        cat_f = f"AND MAJ_CAT IN ({', '.join(q(c) for c in left)})"
        exc = "CASE MAJ_CAT " + " ".join(f"WHEN {q(c)} THEN {int(v)}" for c, v in left.items()) + " END"
    room = {1: "f.MBQ - f.STOCK_Q",
            2: f"CEIL({cap} * f.MBQ) - GREATEST(f.STOCK_Q, f.MBQ)",   # after stage 1 every short store sits at MBQ
            3: "1e9"}[stage]
    km_f = f"AND HAVERSINE(o.LAT, o.LON, l.LAT, l.LON) <= {km}" if km and stage < 3 else ""
    min_f = int(min_qty) if stage < 3 else 1
    return f"""
WITH f AS ({fill_sql(days, rate)}),
loc AS (SELECT STORE_CODE, COALESCE(CASE STORE_CODE {loc_fix} END, LATITUDE::float) LAT,
               COALESCE(CASE STORE_CODE {lon_fix} END, LONGITUDE::float) LON
        FROM V2RETAIL.PULSE.V_MST_STORE_LOCATION
        WHERE STORE_CODE NOT IN ({', '.join(q(x) for x in EXCLUDE)}) AND LATITUDE IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY STORE_CODE ORDER BY STORE_CODE) = 1),
o AS (SELECT * FROM loc WHERE STORE_CODE = {q(store)}),
d AS (SELECT AS_OF_DT, ST_CD, ST_NM, SEG, DIV, SUB_DIV, MAJ_CAT, MBQ, STOCK_Q, {exc} AS EXCESS, ASP
      FROM f WHERE ST_CD = {q(store)} {cat_f} AND {exc} > 0),
r AS (SELECT f.MAJ_CAT, f.ST_CD, f.ST_NM, f.ZONE_CODE, f.REGION_CODE, f.MBQ, f.MBQ_ARS, f.DISP_Q, f.SALE_N,
             {"GREATEST(f.STOCK_Q, f.MBQ)" if stage > 1 else "f.STOCK_Q"} AS STOCK_Q, {room} AS SHORT,
             ROUND(HAVERSINE(o.LAT, o.LON, l.LAT, l.LON), 1) AS KM
      FROM f JOIN loc l ON l.STORE_CODE = f.ST_CD CROSS JOIN o
      WHERE f.ST_CD <> {q(store)} AND {room} > 0 AND f.MAJ_CAT IN (SELECT MAJ_CAT FROM d) {km_f}
      {"QUALIFY ROW_NUMBER() OVER (PARTITION BY f.MAJ_CAT ORDER BY KM, f.ST_CD) = 1" if stage == 3 else ""}),
c AS (SELECT d.*, r.ST_CD TO_ST_CD, r.ST_NM TO_ST_NM, r.ZONE_CODE TO_ZONE, r.REGION_CODE TO_REGION, r.KM,
             r.MBQ TO_MBQ, r.MBQ_ARS TO_MBQ_ARS, r.DISP_Q TO_DISP_Q, r.SALE_N TO_SALE_N, r.STOCK_Q TO_STOCK, r.SHORT TO_SHORT,
             COALESCE(SUM(r.SHORT) OVER (PARTITION BY d.MAJ_CAT ORDER BY r.KM, r.ST_CD
                                         ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS PREV
      FROM d JOIN r ON r.MAJ_CAT = d.MAJ_CAT)
SELECT MAJ_CAT, KM, TO_ST_CD, {q(STAGES[stage])} AS ROUND, TO_ST_NM, TO_ZONE, TO_REGION, TO_MBQ_ARS, TO_DISP_Q, TO_SALE_N, TO_MBQ,
       TO_STOCK, TO_SHORT,
       LEAST(TO_SHORT, EXCESS - PREV) AS SEND_QTY, TO_STOCK + LEAST(TO_SHORT, EXCESS - PREV) AS TO_STOCK_AFTER,
       PREV + LEAST(TO_SHORT, EXCESS - PREV) AS CUMULATIVE, SEG, DIV, SUB_DIV, MBQ AS FROM_MBQ, STOCK_Q AS FROM_STOCK,
       EXCESS AS FROM_EXCESS, ROUND(ASP, 2) AS ASP, TO_VARCHAR(AS_OF_DT, 'DD-MM-YYYY') AS AS_OF
FROM c WHERE PREV < EXCESS AND LEAST(TO_SHORT, EXCESS - PREV) >= {min_f}"""


def ask():
    store = input("Store code (e.g. HO23): ").strip().upper()
    cats = input("Major category, several with spaces, or ALL: ").strip().upper().split() or ["ALL"]
    days = input("Consider sale for next how many days? (e.g. 30, 40; Enter or 0 = do not consider sale): ").strip()
    qty = input("What-if excess qty (Enter = actual excess): ").strip()
    return store, cats, (int(qty) if qty else None), (int(days) if days else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("store", nargs="?")
    ap.add_argument("cats", nargs="*")
    ap.add_argument("--qty", type=int)
    ap.add_argument("--km", type=float)
    ap.add_argument("--min", type=int, default=1)
    ap.add_argument("--cap", type=float, default=1.1, help="round 2 fills stores up to this x MBQ (1 = skip round 2)")
    ap.add_argument("--days", type=int, default=0, help="project stock after this many days of sale before planning")
    ap.add_argument("--rate", choices=sorted(RATES), default="L30D", help="daily sale rate basis")
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    store, cats, qty, days = ((a.store.upper(), [c.upper() for c in a.cats] or ["ALL"], a.qty, a.days) if a.store
                              else ask())
    if qty is not None and (cats == ["ALL"] or len(cats) > 1):
        sys.exit("--qty works with one major category only")

    # the store's own position in each requested category (also shows categories with no excess)
    cat_f = "" if cats == ["ALL"] else f"AND MAJ_CAT IN ({', '.join(q(c) for c in cats)})"
    own = sf(f"""SELECT MAJ_CAT, ST_CD, ST_NM, TO_VARCHAR(AS_OF_DT, 'DD-MM-YYYY') AS AS_OF, DIV, MBQ_ARS, DISP_Q, SALE_N, MBQ, STOCK_Q, STOCK_Q - MBQ AS EXCESS,
                        ROUND(ASP, 2) ASP
                 FROM ({fill_sql(days, a.rate)}) WHERE ST_CD = {q(store)} {cat_f}""")
    if own.empty:
        sys.exit(f"No fill-rate rows for store {store} {' '.join(cats)} - check the codes.")
    for c in ("MBQ_ARS", "DISP_Q", "SALE_N", "MBQ", "STOCK_Q", "EXCESS", "ASP"):
        own[c] = pd.to_numeric(own[c])
    if cats == ["ALL"]:
        own = own[own.EXCESS > 0]
    excess = ({own.MAJ_CAT.iloc[0]: qty} if qty is not None
              else dict(zip(own.MAJ_CAT, own.EXCESS.clip(lower=0))))
    parts = []
    for stage in (1, 2, 3):   # keep going until every piece of excess has a store
        if stage == 1:
            part = sf(plan_sql(store, cats, qty, a.km, a.min, days=days, rate=a.rate))
        else:
            done = pd.concat(parts).groupby("MAJ_CAT").SEND_QTY.sum() if parts else {}
            left = {c: v - float(done.get(c, 0)) for c, v in excess.items() if v - float(done.get(c, 0)) > 0}
            if not left or (stage == 2 and a.cap <= 1):
                continue
            part = sf(plan_sql(store, cats, qty, a.km, a.min, stage, left, a.cap, days, a.rate))
        if not part.empty:
            part["SEND_QTY"] = pd.to_numeric(part["SEND_QTY"])
            parts.append(part)
    lines = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    num = ["KM", "TO_MBQ", "TO_MBQ_ARS", "TO_DISP_Q", "TO_SALE_N", "TO_STOCK", "TO_SHORT", "SEND_QTY", "TO_STOCK_AFTER", "CUMULATIVE", "FROM_MBQ", "FROM_STOCK",
           "FROM_EXCESS", "ASP"]
    for c in num:
        if c in lines:
            lines[c] = pd.to_numeric(lines[c])
    if not lines.empty:
        lines = lines.sort_values(["MAJ_CAT", "ROUND", "KM", "TO_ST_CD"])
        lines.insert(0, "SN", lines.groupby("MAJ_CAT").cumcount() + 1)
        lines["CUMULATIVE"] = lines.groupby("MAJ_CAT").SEND_QTY.cumsum()
        lines["SEND_VALUE"] = (lines.SEND_QTY * lines.ASP).round(0)

    # per category: excess, planned, left
    sent = lines.groupby("MAJ_CAT").SEND_QTY.sum() if not lines.empty else pd.Series(dtype=float)
    summ = own[["MAJ_CAT", "DIV", "MBQ_ARS", "DISP_Q", "SALE_N", "MBQ", "STOCK_Q", "EXCESS", "ASP"]].copy()
    if qty is not None:
        summ["EXCESS"] = qty
    summ["PLANNED_QTY"] = summ.MAJ_CAT.map(sent).fillna(0)
    summ["EXCESS_LEFT"] = (summ.EXCESS.clip(lower=0) - summ.PLANNED_QTY)
    summ["STORES"] = summ.MAJ_CAT.map(lines.groupby("MAJ_CAT").TO_ST_CD.nunique() if not lines.empty else {}).fillna(0)
    summ = summ.sort_values("EXCESS", ascending=False)

    # readable names: the stock columns are the projection after `days` of sale
    sale_col = f"SALE_NEXT_{days}D"
    summ = summ.rename(columns={"SALE_N": sale_col, "MBQ": "TARGET", "STOCK_Q": "STOCK"})
    if not days:
        summ = summ.drop(columns=["DISP_Q", sale_col, "TARGET"])
    as_of = own.AS_OF.iloc[0]
    if not lines.empty:
        lines = lines.rename(columns={"TO_SALE_N": "TO_" + sale_col, "TO_MBQ": "TO_TARGET", "FROM_MBQ": "FROM_TARGET"})
        if not days:
            lines = lines.drop(columns=["TO_DISP_Q", "TO_" + sale_col, "TO_TARGET"])
    name = own.ST_NM.iloc[0]
    sale_txt = f"sale considered: next {days} days ({a.rate} rate)" if days else "sale NOT considered (ARS MBQ)"
    print(f"\n{store} - {name}   snapshot {as_of}   {sale_txt}"
          f"   {'what-if qty ' + str(qty) if qty is not None else ''}")
    print(summ.to_string(index=False))
    if not lines.empty:
        show = (["MAJ_CAT", "SN", "ROUND", "TO_ST_CD", "TO_ST_NM", "KM", "TO_MBQ_ARS"]
                + (["TO_DISP_Q", "TO_" + sale_col, "TO_TARGET"] if days else [])
                + ["TO_STOCK", "TO_SHORT", "SEND_QTY", "CUMULATIVE"])
        print("\n" + lines[show].head(60).to_string(index=False))
        if len(lines) > 60:
            print(f"... {len(lines) - 60} more lines in the Excel file")
        by_store = (lines.groupby(["TO_ST_CD", "TO_ST_NM", "KM"])
                    .agg(MAJ_CATS=("MAJ_CAT", "nunique"), SEND_QTY=("SEND_QTY", "sum"), SEND_VALUE=("SEND_VALUE", "sum"))
                    .reset_index().sort_values("KM"))
    else:
        print("\nNo short store found for these categories" + (f" within {a.km} km" if a.km else "") + ".")
        by_store = pd.DataFrame()

    os.makedirs(OUT_DIR, exist_ok=True)
    tag = "ALL" if cats == ["ALL"] else "-".join(cats)[:60]
    out = os.path.join(OUT_DIR, f"{store}-{tag}-D{days}{'-QTY' + str(qty) if qty is not None else ''}-"
                                f"{dt.datetime.now():%Y%m%d-%H%M%S}.xlsx")
    notes = [f"Store {store} - {name}. Snapshot {as_of} (SILVER.STORE_FILL_RATE, ARS store x major category).",
             (f"Sale considered: next {days} days. TARGET = display qty (DISP_Q) + expected sale for {days} days "
              f"({a.rate} rate = {RATES[a.rate]}). ARS MBQ is display + a few days of sale cover, so the {days} "
              f"days replace that cover (sale is not counted twice)." if days else
              "Sale not considered: TARGET = ARS MBQ (display + ARS sale cover)."),
             "Excess = stock - TARGET; short = TARGET - stock. The whole excess is placed, nearest store to farthest:",
             "Round 1: short stores filled up to TARGET, nearest first.",
             f"Round 2 (only if excess is left after every short store is full): stores selling the category filled "
             f"up to {a.cap:.0%} of TARGET, nearest first.",
             "Round 3 (only if still left): the rest goes to the nearest store selling the category.",
             "KM = straight line between store coordinates (road distance is longer).",
             f"Coordinate fixes: {COORD_FIX}; excluded stores (wrong coordinates): {EXCLUDE}.",
             "Other stores' transfers are not taken into account (one-store plan)."]
    if qty is not None:
        notes.insert(1, f"WHAT-IF: excess qty set to {qty} instead of the actual {int(own.EXCESS.iloc[0])}.")
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        lines.drop(columns=["AS_OF"], errors="ignore").to_excel(w, sheet_name="TRANSFER-PLAN", index=False)
        by_store.to_excel(w, sheet_name="STORE-WISE", index=False)
        summ.to_excel(w, sheet_name="CATEGORY-SUMMARY", index=False)
        pd.DataFrame({"NOTE": notes}).to_excel(w, sheet_name="NOTES", index=False)
        for ws in w.sheets.values():
            ws.freeze_panes = "A2"
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(max(len(str(x.value or "")) for x in col) + 2, 45)
    print(f"\nSaved: {out}")
    if not a.no_open:
        try:
            os.startfile(out)
        except Exception:
            pass


if __name__ == "__main__":
    main()
