"""SUPERSEDED 12-11 by build_store_hu_closing.py (user: "make this report on closing data in snowflake, not live").
Do NOT schedule - it writes the same GOLD.STORE_HU_TD_EVENTS / _DETAIL tables.
STORE PRD-0005 dashboard (user 12-11): TD HU created at store + TD HU dispatched from store, HU x article, live SAP.

  CREATED     : VEKP ERDAT = day, VPOBJ 12 (store packing), VEPO.WERKS = a store, LGORT <> ''
                + HUs of store deliveries created the same day (already moved to VPOBJ 01)
  DISPATCHED  : user 12-11 "PGI and invoice creation and gate exit will be counted as dispatched" ->
                store gate exit of the day (ZGEHD PCODE = store, EXDATE) -> invoices CHNO..CHNO5 -> VBRP.VGBEL delivery
                -> VEKP VPOBJ 01 / VPOBJKEY = delivery -> VEPO.  EVENT_DATE = gate exit date.
  IN PROCESS  : store deliveries PGI'd in the last 7 days (LIKP WADAT_IST, VSTEL = store) without gate exit:
                'PGI DONE - INVOICE PENDING' / 'INVOICE DONE - GATE EXIT PENDING' (current snapshot, EVENT_DATE = PGI date)
Writes V2RETAIL.GOLD.STORE_HU_TD_EVENTS (CREATED / DISPATCHED re-pulled for the last --days=2 days, IN PROCESS
replaced every run, history 35 days). Read-only on SAP.
Usage: python load_store_hu_td.py [--days=2]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = "V2RETAIL.GOLD.STORE_HU_TD_EVENTS"
DETAIL = "V2RETAIL.GOLD.STORE_HU_TD_DETAIL"          # enriched copy read by PULSE views
LOG = os.path.join(HERE, "store_hu_td_log.txt")
DAYS = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--days=")), 2)
PGI_DAYS = 7
CH = ["CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5"]
COLS = ["EVENT", "EVENT_DATE", "EVENT_TIME", "STORE_CODE", "HU", "HU_CREATED_DATE", "HU_CREATED_TIME", "CREATED_BY",
        "DELIVERY", "DLV_TYPE", "TO_PLANT", "PGI_DATE", "INVOICE", "GATE_PASS", "GATE_EXIT_NO", "EXIT_DATE",
        "EXIT_TIME", "VEHICLE", "DISPATCH_STAGE", "SLOC", "ARTICLE", "QTY"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def tm(s):
    s = (s or "").strip()
    return f"{s[:2]}:{s[2:4]}:{s[4:6]}" if len(s) >= 6 else ""


def dte(s):
    s = (s or "").strip()
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 and s.strip("0") else ""


def S(r, f):
    return ((r or {}).get(f) or "").strip()


def main():
    t0 = dt.datetime.now()
    today = dt.date.today()
    days = [today - dt.timedelta(days=i) for i in range(DAYS - 1, -1, -1)]
    pgi_days = [today - dt.timedelta(days=i) for i in range(PGI_DAYS - 1, -1, -1)]
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    stores = {r[0] for r in sf.q("SELECT DISTINCT ST_CD FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_TYP = 'STORE'")}
    log(f"run start, created/dispatched {days[0]}..{days[-1]}, PGI window from {pgi_days[0]}, {len(stores)} stores")

    # ---- store gate exits -> invoices
    exits = []
    for d in pgi_days:                   # exit lookup over the whole PGI window (status); DISPATCHED rows = exit in days
        exits += [r for r in h.pull("ZGEHD", ["DOCNO1", "DOCNO2", "PCODE", "SCODE", "EXDATE", "EXTIME", "LRNO"] + CH,
                                    f"EXDATE = '{d:%Y%m%d}'") if S(r, "PCODE") in stores]
    inv_exit = {}
    for e in exits:
        for c in CH:
            if S(e, c):
                inv_exit[S(e, c).zfill(10)] = e
    vb = h.pull_list("VBRP", ["VBELN", "VGBEL"], "VBELN", list(inv_exit)) if inv_exit else []
    dlv_inv, multi = {}, 0
    for r in vb:                         # a delivery on several invoices / exits -> the latest gate exit wins
        dv, iv = S(r, "VGBEL"), S(r, "VBELN")
        if not dv:
            continue
        cur_iv = dlv_inv.get(dv)
        if cur_iv and cur_iv != iv:
            multi += 1
            ce, ne = inv_exit[cur_iv.zfill(10)], inv_exit[iv.zfill(10)]
            if (S(ne, "EXDATE"), S(ne, "EXTIME")) <= (S(ce, "EXDATE"), S(ce, "EXTIME")):
                continue
        dlv_inv[dv] = iv
    log(f"  gate exits {len(exits)}, invoices {len(inv_exit)}, deliveries {len(dlv_inv)}, multi-invoice deliveries {multi}")

    # ---- store deliveries PGI'd in the window (in process if no gate exit)
    likp = {}
    for d in pgi_days:
        for r in h.pull("LIKP", ["VBELN", "VSTEL", "WERKS", "LFART", "WADAT_IST"], f"WADAT_IST = '{d:%Y%m%d}'"):
            if S(r, "VSTEL") in stores:
                likp[S(r, "VBELN")] = r
    miss = [v for v in dlv_inv if v not in likp]
    for r in (h.pull_list("LIKP", ["VBELN", "VSTEL", "WERKS", "LFART", "WADAT_IST"], "VBELN", miss) if miss else []):
        likp[S(r, "VBELN")] = r
    # invoice of the PGI'd deliveries without exit (VBFA by delivery = key read)
    open_dlv = [v for v in likp if v not in dlv_inv]
    for r in (h.pull_list("VBFA", ["VBELV", "VBELN", "VBTYP_N"], "VBELV", open_dlv,
                          prefix_toks=("VBTYP_N IN ('M','U') AND",), per=15) if open_dlv else []):   # small chunks: 1 RFC page each
        dlv_inv.setdefault(S(r, "VBELV"), S(r, "VBELN"))
    log(f"  store deliveries in scope {len(likp)} (PGI window + exited)")

    # ---- HUs on those deliveries + store packing of the days
    dk = h.pull_list("VEKP", ["VENUM", "EXIDV", "ERDAT", "ERUHR", "ERNAM", "VPOBJKEY"], "VPOBJKEY", list(likp),
                     prefix_toks=("VPOBJ = '01' AND",)) if likp else []
    ck = []                              # created at store: VPOBJ 12 (packing) + VPOBJ 01 on a store delivery (VSTEL = store)
    for d in days:
        ck += h.pull("VEKP", ["VENUM", "EXIDV", "ERDAT", "ERUHR", "ERNAM", "VPOBJKEY", "VPOBJ"], f"ERDAT = '{d:%Y%m%d}' AND VPOBJ = '12'")
        ck += [r for r in h.pull("VEKP", ["VENUM", "EXIDV", "ERDAT", "ERUHR", "ERNAM", "VPOBJKEY", "VPOBJ", "VSTEL"],
                                 f"ERDAT = '{d:%Y%m%d}' AND VPOBJ = '01' AND VSTEL LIKE 'H%'") if S(r, "VSTEL") in stores]
    hus = {r["VENUM"]: r for r in ck}
    shipped = {r["VENUM"]: r for r in dk if S(r, "VPOBJKEY") in likp}
    hus.update(shipped)
    vp = h.pull_list("VEPO", ["VENUM", "MATNR", "VEMNG", "WERKS", "LGORT"], "VENUM", list(hus), per=60) if hus else []
    lines = {}
    for p in vp:
        lines.setdefault(p["VENUM"], []).append(p)
    log(f"  HUs: store-packed {len(ck)}, on store deliveries {len(dk)}, VEPO lines {len(vp)}")

    day_set = {f"{d:%Y%m%d}" for d in days}
    out = []
    for venum, k in hus.items():
        dl = likp.get(S(k, "VPOBJKEY")) if venum in shipped else None
        inv = dlv_inv.get(S(dl, "VBELN"), "") if dl else ""
        ex = inv_exit.get(inv.zfill(10)) if inv else None
        stage = ("GATE EXIT DONE" if ex else "INVOICE DONE - GATE EXIT PENDING" if inv else "PGI DONE - INVOICE PENDING")             if dl else "ON DELIVERY - PGI PENDING" if S(k, "VPOBJ") == "01" else "PACKED AT STORE" 
        doc = [S(dl, "VBELN"), S(dl, "LFART"), S(dl, "WERKS"), dte(S(dl, "WADAT_IST")), inv.lstrip("0"),
               S(ex, "DOCNO1"), S(ex, "DOCNO2"), dte(S(ex, "EXDATE")), tm(S(ex, "EXTIME")), S(ex, "LRNO"), stage] \
            if dl else [S(k, "VPOBJKEY") if S(k, "VPOBJ") == "01" else "", "", "", "", "", "", "", "", "", "", stage]
        hu = [(k.get("EXIDV") or "").lstrip("0"), dte(S(k, "ERDAT")), tm(S(k, "ERUHR")), S(k, "ERNAM")]
        for p in lines.get(venum, []):
            werks, lgort = S(p, "WERKS"), S(p, "LGORT")
            art, qty = S(p, "MATNR").lstrip("0"), float(p.get("VEMNG") or 0)
            if werks in stores and S(k, "ERDAT") in day_set and (lgort or S(k, "VPOBJ") == "01" or venum in shipped):
                out.append(["CREATED", dte(S(k, "ERDAT")), tm(S(k, "ERUHR")), werks] + hu + doc + [lgort, art, qty])
            if dl and ex and S(ex, "EXDATE") in day_set:
                out.append(["DISPATCHED", dte(S(ex, "EXDATE")), tm(S(ex, "EXTIME")), S(dl, "VSTEL")] + hu + doc +
                           [lgort, art, qty])
            elif dl and not ex:
                out.append(["IN PROCESS", dte(S(dl, "WADAT_IST")), "", S(dl, "VSTEL")] + hu + doc + [lgort, art, qty])

    sf.load("T_HUTD", COLS, [dict(zip(COLS, ["" if x is None else str(x) for x in r])) for r in out])
    sf.cur.execute(f"""CREATE OR REPLACE TABLE {TARGET}_NEW (EVENT VARCHAR, EVENT_DATE DATE, EVENT_TIME VARCHAR,
        STORE_CODE VARCHAR, HU VARCHAR, HU_CREATED_DATE DATE, HU_CREATED_TIME VARCHAR, CREATED_BY VARCHAR,
        DELIVERY VARCHAR, DLV_TYPE VARCHAR, TO_PLANT VARCHAR, PGI_DATE DATE, INVOICE VARCHAR, GATE_PASS VARCHAR,
        GATE_EXIT_NO VARCHAR, EXIT_DATE DATE, EXIT_TIME VARCHAR, VEHICLE VARCHAR, DISPATCH_STAGE VARCHAR, SLOC VARCHAR,
        ARTICLE VARCHAR, QTY FLOAT, REFRESHED_AT TIMESTAMP_NTZ)""")
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {TARGET} LIKE {TARGET}_NEW")
    old_cols = [r[0] for r in sf.q(f"SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'GOLD' "
                                   f"AND TABLE_NAME = 'STORE_HU_TD_EVENTS' ORDER BY ORDINAL_POSITION")]
    keep = ", ".join(c if c in old_cols else "NULL" for c in COLS + ["REFRESHED_AT"])
    sf.cur.execute(f"""INSERT INTO {TARGET}_NEW SELECT {keep} FROM {TARGET}
                       WHERE EVENT IN ('CREATED', 'DISPATCHED') AND EVENT_DATE < '{days[0]}'
                         AND EVENT_DATE >= DATEADD(day, -35, CURRENT_DATE())""")
    sf.cur.execute(f"""INSERT INTO {TARGET}_NEW
        SELECT EVENT, TRY_TO_DATE(EVENT_DATE), EVENT_TIME, STORE_CODE, HU, TRY_TO_DATE(HU_CREATED_DATE), HU_CREATED_TIME,
               CREATED_BY, DELIVERY, DLV_TYPE, TO_PLANT, TRY_TO_DATE(PGI_DATE), INVOICE, GATE_PASS, GATE_EXIT_NO,
               TRY_TO_DATE(EXIT_DATE), EXIT_TIME, VEHICLE, DISPATCH_STAGE, SLOC, ARTICLE, SUM(QTY::FLOAT),
               CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ
          FROM T_HUTD GROUP BY ALL""")
    sf.cur.execute(f"ALTER TABLE {TARGET}_NEW SWAP WITH {TARGET}")
    sf.cur.execute(f"DROP TABLE {TARGET}_NEW")
    # enriched copy for the dashboard (store + article hierarchy, same sources as STORE PRD-0005 closing)
    sf.cur.execute(f"""CREATE OR REPLACE TABLE {DETAIL} AS
        WITH s AS (SELECT * FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 QUALIFY ROW_NUMBER() OVER (PARTITION BY ST_CD ORDER BY ST_CD) = 1),
        w AS (SELECT WERKS, MAX(NAME1) NAME1 FROM V2RETAIL.BRONZE.T001W GROUP BY 1),
        v AS (SELECT TO_VARCHAR(VAR_ARTICLE) AS ART, * FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
              QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE ORDER BY MODIFY_DATE DESC NULLS LAST) = 1)
        SELECT e.EVENT, e.EVENT_DATE, e.EVENT_TIME, e.STORE_CODE, s.ST_NM AS STORE_NAME, s.ZONE, s.REG AS REGION, s.STATE,
               COALESCE(s.ST_STAT, 'UPC') AS STORE_STATUS, e.HU, e.HU_CREATED_DATE, e.HU_CREATED_TIME, e.CREATED_BY,
               e.DISPATCH_STAGE, e.DELIVERY, e.DLV_TYPE, e.TO_PLANT, COALESCE(t.ST_NM, tw.NAME1) AS TO_PLANT_NAME, e.PGI_DATE,
               e.INVOICE, e.GATE_PASS, e.GATE_EXIT_NO, e.EXIT_DATE, e.EXIT_TIME, e.VEHICLE, e.SLOC, e.ARTICLE,
               COALESCE(NULLIF(v.ARTICLE_DESC, ''), a.ARTICLE_DESC) AS ARTICLE_DESC,
               COALESCE(NULLIF(v.SEG, ''), h.SEGMENT) AS SEG, COALESCE(NULLIF(v.DIV, ''), h.DIVISION) AS DIV,
               COALESCE(NULLIF(v.SUB_DIV, ''), h.SUB_DIVISION) AS SUB_DIV, COALESCE(NULLIF(v.MAJ_CAT, ''), h.MAJ_CATEGORY) AS MAJ_CAT,
               COALESCE(NULLIF(v.MC_DESC, ''), a.MATERIAL_GROUP_DESC, h.WGBEZ) AS MC_DESC, TO_VARCHAR(v.GEN_ART_NUMBER) AS GEN_ART,
               TO_VARCHAR(v.COLOR) AS COLOR, TO_VARCHAR(v.SIZE_1) AS SIZE, e.QTY, e.REFRESHED_AT
          FROM {TARGET} e
          LEFT JOIN s ON s.ST_CD = e.STORE_CODE
          LEFT JOIN s t ON t.ST_CD = e.TO_PLANT LEFT JOIN w tw ON tw.WERKS = e.TO_PLANT
          LEFT JOIN v ON v.ART = e.ARTICLE
          LEFT JOIN V2RETAIL.SILVER.DIM_ARTICLE_V2 a ON a.ARTICLE_CODE = e.ARTICLE
          LEFT JOIN V2RETAIL.SILVER.DIM_MERCH_HIERARCHY h ON h.MATKL = COALESCE(NULLIF(v.MC_CODE, ''), a.MATERIAL_GROUP)""")
    sf.cur.execute(f"GRANT SELECT ON TABLE {DETAIL} TO ROLE PULSE_SVC_ROLE")
    for r in sf.q(f"""SELECT EVENT_DATE, EVENT, COALESCE(DISPATCH_STAGE, ''), COUNT(DISTINCT STORE_CODE), COUNT(DISTINCT HU),
                      SUM(QTY) FROM {TARGET} WHERE EVENT_DATE >= '{pgi_days[0]}' GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"""):
        log(f"  {r[0]} {r[1]} {r[2]}: {r[3]} stores, {r[4]} HUs, {r[5]:.0f} qty")
    log(f"DONE {TARGET} in {(dt.datetime.now() - t0).seconds}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
