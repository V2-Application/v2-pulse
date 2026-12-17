"""Inter Store Transfer: excess -> short NEAREST FIRST, MBQ = budget display qty (user rules 21-10-2026).
Input PULSE.IST_BGT_INPUT (store x major category: stock = SLoc 0001 + 0002 (0006 / 0017 left out, user 23-10-2026), sale from SILVER.STORE_FILL_RATE, MBQ_BGT =
BRONZE.BUDGET_SALE_BGT_A_DISP_RAM_SIR.FINAL_AUTO_DISP_Q, store coordinates with HA11 corrected, HX51 left out).
Order (user 23-10-2026): per sending store, short stores grouped by mapped hub, nearest hub first; inside the hub the NEAREST
store first, then the second nearest and so on (user 24-10-2026, was highest short first), each filled completely before the next. Rules: same major category, any distance (150 km limit removed, user 23-10-2026), sending store keeps 100% MBQ + next 30 days plan sale
(PLAN_SALE_30D, AKS_GOLD.GLD_MONTH_PLAN_DAY_WISE_LIVE PLAN_QTY) (MBQ > 0; since 24-10-2026 also MBQ 0 categories that sold in
the last 30 days: they keep MAX(30D plan sale, last 30 days sale) and send the rest), receiving store is an
operating store (sold in the last 7 days) filled up to MBQ, counting its pipeline (in transit + RDC/hub pending + PTL). All pairs are taken in km order and the nearest short store is
filled completely before the next; lines below MIN_QTY are dropped. TO_HUB = receiving store's hub (BRONZE.ZWMHUB01). Writes PULSE.IST_NEAREST_FIRST (read by V_CO_IST_*).
Old Pulse-engine version: ist_nearest_first_bak_ars_engine.py. Usage: python ist_nearest_first.py"""
import collections
import json
import math
import os

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
MIN_QTY = 4        # user 23-10-2026 (was 10)
MAX_KM = None      # no distance limit (user 23-10-2026, was 150)
SLOCS = ("0001", "0002", "0006", "0017")   # stock columns carried (0006 / 0017 for info only)
STOCK_SLOCS = ("0001", "0002")             # stock used for excess / short (user 23-10-2026)
PIPES = ("INTRANSIT", "RDC_PRD", "HUB_PRD", "PTL")   # pipeline to the receiving store (user 21-10-2026)


def stock(r):
    return sum(float(r[f"STOCK_Q_{s}"]) for s in STOCK_SLOCS)


WPW = ("W", "PW")   # 12-11-2026 user: MBQ of W / PW major categories = 0 for the sending store


def send_mbq(r):
    """MBQ the sending store keeps: 0 for W / PW season major categories (they keep only the sale plan), else MBQ."""
    return 0.0 if r.get("PLAN_SEASON") in WPW else float(r["MBQ_BGT"] or 0)


def keep_sale(r):
    """30-day sale the sending store keeps: next 30 days plan sale; for an MBQ 0 category (no budget, so often no plan)
    the higher of that and its actual last 30 days sale (user 24-10-2026)."""
    plan = float(r["PLAN_SALE_30D"] or 0)
    if r.get("PLAN_SEASON") in WPW:   # W / PW: sale plan only
        return plan
    return plan if float(r["MBQ_BGT"] or 0) > 0 else max(plan, float(r["SALE_Q_L30D"] or 0))


def can_send(r):
    """MBQ > 0, or MBQ 0 but the category sold in the store in the last 30 days (active, user 24-10-2026)."""
    return r.get("PLAN_SEASON") in WPW or float(r["MBQ_BGT"] or 0) > 0 or float(r["SALE_Q_L30D"] or 0) > 0


def spare(r):
    """Sending store's excess: stock + its own pipeline - MBQ - 30 days sale (it keeps MBQ + 30-day sale, user
    21-10-2026; pipeline counted as its stock, user 23-10-2026), but never more than the stock physically in the store."""
    return min(stock(r) + float(r["PIPE_Q"]) - send_mbq(r) - keep_sale(r), stock(r))


def need(r):
    """Receiving store's short: MBQ - stock - pipeline already on its way."""
    return float(r["MBQ_BGT"]) - stock(r) - float(r["PIPE_Q"])
SRC = "V2RETAIL.PULSE.IST_BGT_INPUT"
TABLE = "V2RETAIL.PULSE.IST_NEAREST_FIRST"
TABLE_RDC = "V2RETAIL.PULSE.IST_TO_RDC"   # leftover excess -> tagged RDC (12-11-2026)
COLS = ["AS_OF_DT", "FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION", "FROM_CLUSTER", "TO_ST_CD", "TO_ST_NM",
        "TO_ZONE", "TO_REGION", "TO_CLUSTER", "SAME_CLUSTER", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "KM", "UNITS",
        "FROM_MBQ", "FROM_STOCK", "TO_MBQ", "TO_STOCK", "TO_ASP", "STOCK_VALUE", "PEER_RATE", "EXTRA_SALE_30D",
        "ENGINE_UNITS", "NEAREST_RANK", "FROM_STOCK_0001", "FROM_STOCK_0002", "FROM_STOCK_0006", "FROM_STOCK_0017",
        "TO_STOCK_0001", "TO_STOCK_0002", "TO_STOCK_0006", "TO_STOCK_0017",
        "TO_PIPE_INTRANSIT", "TO_PIPE_RDC_PRD", "TO_PIPE_HUB_PRD", "TO_PIPE_PTL", "TO_PIPELINE",
        "FROM_SALE_30D", "SALE_FROM_DT", "SALE_TO_DT", "TO_HUB", "TO_HUB_NAME", "FROM_PIPELINE",
        "FROM_BGT_SALE", "FROM_AUTO_SALE", "PLAN_SEASON"]   # 12-11-2026 user: sale kept = MAX(budget, auto) plan, season window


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


# ---------------------------------------------------------------- size level (user 13-11-2026)
# A major category that has a budget size contribution (BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM / _KIDS, first month
# column with data) is transferred at store x major category x SIZE for every store:
#   sending store size excess = MIN(size stock + size pipeline - size cont x (MBQ + sale plan kept), size stock)
#                               (MBQ 0 for W / PW, sale plan kept = MAX(budget, auto) x leverage as at category level)
#   receiving store size short = size cont x MBQ - size stock - size pipeline (no sale plan)
#   size contribution 0 / missing -> no IST for that store x size (neither sends nor receives)
# Major categories without any size contribution stay at category level (rules above).
SZ_SRC = "V2RETAIL.PULSE.IST_SIZE_INPUT"
STK = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
SIZE_ALIAS = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "XXXXXL": "5XL"}
SZ_COLS = ["SZ", "FROM_SZ_CONT", "FROM_SZ_STOCK", "FROM_SZ_PIPE", "FROM_SZ_KEEP", "FROM_SZ_EXCESS",
           "TO_SZ_CONT", "TO_SZ_STOCK", "TO_SZ_PIPE", "TO_SZ_MBQ", "TO_SZ_SHORT"]
COLS = COLS + SZ_COLS


def sql_size(col):
    whens = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in SIZE_ALIAS.items())
    return f"CASE UPPER(TRIM({col})) {whens} ELSE UPPER(TRIM({col})) END"


def build_size_input(cur):
    """PULSE.IST_SIZE_INPUT: store x size-applicable major category x size -> CONT, STOCK_Q (0001+0002), PIPE_Q."""
    import datetime as dt
    month = None
    for m in range(0, 6):
        d_ = (dt.date.today().replace(day=1) + dt.timedelta(days=32 * m)).replace(day=1).isoformat()
        try:
            if cur.execute(f'SELECT COUNT("{d_}") FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS').fetchone()[0]:
                month = d_
                break
        except snowflake.connector.errors.ProgrammingError:
            continue
    stock_dt = cur.execute(f"SELECT MAX(DT) FROM {STK} WHERE KPI = '0001' AND DT <= (SELECT MAX(AS_OF_DT) FROM {SRC})").fetchone()[0]
    print("size contribution month", month, "stock date", stock_dt)
    cur.execute(f"""CREATE OR REPLACE TABLE {SZ_SRC} COMMENT = 'Inter Store Transfer size input (user 13-11-2026): store x
        major category x size with budget size contribution {month} (CONT), stock SLoc 0001+0002 (STOCK_Q) and pipeline
        RDC/hub pending + PTL + in transit (PIPE_Q), stock date {stock_dt}. Built by ist_nearest_first.py' AS
        WITH zc AS (SELECT UPPER(TRIM(ST_CD)) ST_CD, MAJ_CAT_CD MAJ_CAT, {sql_size('SZ')} SZ, SUM(CONT) CONT FROM (
                      SELECT ST_CD, MAJ_CAT_CD, SZ, "{month}" CONT FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM
                      UNION ALL SELECT ST_CD, MAJ_CAT_CD, SZ, "{month}" FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS)
                    WHERE CONT IS NOT NULL AND SZ IS NOT NULL GROUP BY 1, 2, 3),
        cats AS (SELECT DISTINCT MAJ_CAT FROM zc),
        sk AS (SELECT UPPER(TRIM(s.ST_CD)) ST_CD, s.MAJ_CAT, s.ARTICLE_NUMBER ART, MAX(s.SIZE_1) SIZE_1,
                      GREATEST(SUM(IFF(s.KPI = '0001', s.STOCK_Q, 0)), 0) + GREATEST(SUM(IFF(s.KPI = '0002', s.STOCK_Q, 0)), 0) STK,
                      SUM(IFF(s.KPI IN ('DH24_PRD', 'DW01_PRD', 'F_HUBPRD', 'G_HUBPRD', 'PTL'), GREATEST(s.STOCK_Q, 0), 0)) PP
               FROM {STK} s WHERE s.DT = '{stock_dt}'
                 AND s.KPI IN ('0001', '0002', 'DH24_PRD', 'DW01_PRD', 'F_HUBPRD', 'G_HUBPRD', 'PTL')
                 AND s.MAJ_CAT IN (SELECT MAJ_CAT FROM cats) GROUP BY 1, 2, 3),
        it AS (SELECT UPPER(TRIM(i.FINAL_DEST)) ST_CD, i.MAJ_CAT, TRY_TO_NUMBER(i.ARTICLE) ART, SUM(i.QTY) Q
               FROM V2RETAIL.GOLD.CO_INTRANSIT_HU_ART i WHERE i.FINAL_DEST_TYPE = 'STORE' AND i.MAJ_CAT IN (SELECT MAJ_CAT FROM cats)
               GROUP BY 1, 2, 3),
        h AS (SELECT COALESCE(sk.ST_CD, it.ST_CD) ST_CD, COALESCE(sk.MAJ_CAT, it.MAJ_CAT) MAJ_CAT, COALESCE(sk.ART, it.ART) ART,
                     sk.SIZE_1, NVL(sk.STK, 0) STK, NVL(sk.PP, 0) + NVL(it.Q, 0) PIPE
              FROM sk FULL JOIN it ON it.ST_CD = sk.ST_CD AND it.MAJ_CAT = sk.MAJ_CAT AND it.ART = sk.ART),
        va AS (SELECT VAR_ARTICLE ART, MAX(SIZE_1) SIZE_1 FROM V2RETAIL.GOLD.V_VAR_ARTICLE_MASTER
               WHERE VAR_ARTICLE IN (SELECT ART FROM h WHERE SIZE_1 IS NULL) GROUP BY 1),
        hs AS (SELECT h.ST_CD, h.MAJ_CAT, {sql_size('COALESCE(h.SIZE_1, va.SIZE_1)')} SZ, SUM(h.STK) STK, SUM(h.PIPE) PIPE
               FROM h LEFT JOIN va ON va.ART = h.ART GROUP BY 1, 2, 3)
        SELECT COALESCE(zc.ST_CD, hs.ST_CD) ST_CD, COALESCE(zc.MAJ_CAT, hs.MAJ_CAT) MAJ_CAT, COALESCE(zc.SZ, hs.SZ, 'NO SIZE') SZ,
               NVL(zc.CONT, 0) CONT, ROUND(NVL(hs.STK, 0), 3) STOCK_Q, ROUND(NVL(hs.PIPE, 0), 3) PIPE_Q
        FROM zc FULL JOIN hs ON hs.ST_CD = zc.ST_CD AND hs.MAJ_CAT = zc.MAJ_CAT AND hs.SZ = zc.SZ""")
    cur.execute(f"GRANT SELECT ON TABLE {SZ_SRC} TO ROLE PULSE_SVC_ROLE")
    by = collections.defaultdict(list)
    for st, cat, sz, cont, sq, pq in cur.execute(f"SELECT ST_CD, MAJ_CAT, SZ, CONT, STOCK_Q, PIPE_Q FROM {SZ_SRC}").fetchall():
        by[(st, cat)].append((sz, float(cont or 0), float(sq or 0), float(pq or 0)))
    cats = {c for (_, c), lst in by.items() if any(x[1] > 0 for x in lst)}
    return by, cats


def size_ents(r, by, can_receive=True):
    """Size entities of a store x major category row: (sender list, receiver list) of dicts (cont > 0 only)."""
    snd, rcv = [], []
    for sz, cont, sq, pq in by.get((r["ST_CD"], r["MAJ_CAT"]), []):
        if cont <= 0:
            continue
        keep = cont * (send_mbq(r) + keep_sale(r))
        e = {"r": r, "SZ": sz, "CONT": cont, "STK": sq, "PIPE": pq, "KEEP": keep}
        if can_send(r):
            sp = min(sq + pq - keep, sq)
            if sp >= MIN_QTY:
                e["SPARE"] = sp
                snd.append(e)
                continue
        if can_receive and r["OPERATING_F"] == 1:
            nd = cont * float(r["MBQ_BGT"] or 0) - sq - pq
            if nd >= MIN_QTY:
                e["NEED"] = nd
                rcv.append(e)
    return snd, rcv


conn = connect()
try:
    cur = conn.cursor(snowflake.connector.DictCursor)
    szby, szcats = build_size_input(conn.cursor())
    print("size-level major categories", len(szcats))
    rows = cur.execute(f"SELECT * FROM {SRC} WHERE LAT IS NOT NULL AND LON IS NOT NULL").fetchall()
    hubs = {r["PLANT"]: (r["HUB"], r["HUB_NAME"]) for r in cur.execute(
        "SELECT PLANT, MAX(HUB) HUB, MAX(HUB_NAME) HUB_NAME FROM V2RETAIL.BRONZE.ZWMHUB01 GROUP BY 1").fetchall()}
    groups = collections.defaultdict(lambda: ([], []))   # (maj cat, size or None) -> (senders, receivers)
    for r in rows:
        if r["MAJ_CAT"] in szcats:
            snd, rcv = size_ents(r, szby)
            for e in snd:
                groups[(r["MAJ_CAT"], e["SZ"])][0].append(e)
            for e in rcv:
                groups[(r["MAJ_CAT"], e["SZ"])][1].append(e)
        elif can_send(r) and spare(r) >= MIN_QTY:
            groups[(r["MAJ_CAT"], None)][0].append({"r": r, "SZ": None, "SPARE": spare(r)})
        elif r["OPERATING_F"] == 1 and need(r) >= MIN_QTY:
            groups[(r["MAJ_CAT"], None)][1].append({"r": r, "SZ": None, "NEED": need(r)})
    print("input rows", len(rows), "groups", len(groups), "(size groups", sum(1 for k in groups if k[1] is not None), ")",
          "senders", sum(len(d) for d, _ in groups.values()), "receivers", sum(len(t) for _, t in groups.values()))

    # per (major category, size) group: hub first (user 23-10-2026), nearest short store first inside the hub (24-10-2026),
    # pass 1 one sender covers the whole short, pass 2 the rest from leftover excess. Groups are independent.
    kmc = {}

    def kmx(a, b):
        k_ = (a["ST_CD"], b["ST_CD"])
        if k_ not in kmc:
            kmc[k_] = km(a, b)
        return kmc[k_]
    lines, passes, npairs = [], collections.Counter(), 0
    for (cat, sz), (donors, recvs) in groups.items():
        if not donors or not recvs:
            continue
        pairs = []
        for d in donors:
            hg = collections.defaultdict(list)
            for t in recvs:
                if d["r"]["ST_CD"] != t["r"]["ST_CD"]:
                    k = kmx(d["r"], t["r"])
                    if MAX_KM is None or k <= MAX_KM:
                        hg[hubs.get(t["r"]["ST_CD"], (None, None))[0] or t["r"]["ST_CD"]].append((k, t))
            for hub, lst in hg.items():
                hk = round(min(k for k, _ in lst), 1)
                for k, t in lst:
                    pairs.append((hk, hub, d["r"]["ST_CD"], -t["NEED"], t["r"]["ST_CD"], round(k, 1), d, t))
        pairs.sort(key=lambda p: (p[0], p[1], p[2], p[5], p[3], p[4]))   # hub km, hub, sender, store km, -short, store
        npairs += len(pairs)
        left_out, left_in = {}, {}
        for single in (True, False):
            for hk, hub, dst, negn, tst, k, d, t in pairs:
                ko, ki = id(d), id(t)
                left_out.setdefault(ko, d["SPARE"])
                left_in.setdefault(ki, t["NEED"])
                if single:
                    q = int(left_in[ki])
                    if q < MIN_QTY or q > left_out[ko]:
                        continue
                else:
                    q = int(min(left_out[ko], left_in[ki]))
                    if q < MIN_QTY:
                        continue
                passes[1 if single else 2] += q
                left_out[ko] -= q
                left_in[ki] -= q
                lines.append(((0 if single else 1, hk, hub, dst, k, negn, tst, cat, sz or ""), d, t, q))
    lines.sort(key=lambda x: x[0])
    print("pairs", npairs, "| transfer lines", len(lines), "qty", sum(x[3] for x in lines),
          "| pass 1 qty", passes[1], "| pass 2 qty", passes[2])

    out = []
    for (_, _, _, _, k, _, _, _, _), de, te, q in lines:
        d, t = de["r"], te["r"]
        stk, all_q = stock(d), float(d["STOCK_Q"])
        unit_val = float(d["STOCK_V"]) / all_q if all_q else 0.0
        asp = float(t["ASP"]) if t["ASP"] is not None else None
        s30, tstk = float(t["SALE_Q_L30D"]), stock(t)
        peer = round(s30 / (s30 + tstk), 4) if s30 + tstk > 0 else 0.0   # receiver 30-day sell-through
        szv = ([de["SZ"], de["CONT"], de["STK"], de["PIPE"], round(de["KEEP"], 1), round(de["SPARE"], 1),
                te["CONT"], te["STK"], te["PIPE"], round(te["CONT"] * float(t["MBQ_BGT"] or 0), 1), round(te["NEED"], 1)]
               if de["SZ"] is not None else [None] * len(SZ_COLS))
        out.append((d["AS_OF_DT"], d["ST_CD"], d["ST_NM"], d["ZONE_CODE"], d["REGION_CODE"], d["CLUSTER_CODE"],
                    t["ST_CD"], t["ST_NM"], t["ZONE_CODE"], t["REGION_CODE"], t["CLUSTER_CODE"],
                    d["CLUSTER_CODE"] == t["CLUSTER_CODE"], d["SEG"], d["DIV"], d["SUB_DIV"], d["MAJ_CAT"], k, q,
                    send_mbq(d), stk, float(t["MBQ_BGT"]), tstk, asp, round(unit_val * q, 2), peer,
                    round(q * peer * (asp or 0), 2), None, len(out) + 1,
                    *[float(d[f"STOCK_Q_{s}"]) for s in SLOCS], *[float(t[f"STOCK_Q_{s}"]) for s in SLOCS],
                    *[float(t[f"PIPE_{p}"]) for p in PIPES], float(t["PIPE_Q"]),
                    keep_sale(d), d["PLAN_FROM_DT"], d["PLAN_TO_DT"], *hubs.get(t["ST_CD"], (None, None)), float(d["PIPE_Q"]),
                    float(d["BGT_SALE_PLAN"] or 0), float(d["AUTO_SALE_PLAN"] or 0), d["PLAN_SEASON"], *szv))

    # build in a side table and swap it in, so the portal never reads a half-written list
    c = conn.cursor()
    c.execute(f"""CREATE OR REPLACE TABLE {TABLE}_NEW (AS_OF_DT DATE, FROM_ST_CD VARCHAR, FROM_ST_NM VARCHAR,
        FROM_ZONE VARCHAR, FROM_REGION VARCHAR, FROM_CLUSTER VARCHAR, TO_ST_CD VARCHAR, TO_ST_NM VARCHAR,
        TO_ZONE VARCHAR, TO_REGION VARCHAR, TO_CLUSTER VARCHAR, SAME_CLUSTER BOOLEAN, SEG VARCHAR, DIV VARCHAR,
        SUB_DIV VARCHAR, MAJ_CAT VARCHAR, KM FLOAT, UNITS FLOAT, FROM_MBQ FLOAT, FROM_STOCK FLOAT, TO_MBQ FLOAT,
        TO_STOCK FLOAT, TO_ASP FLOAT, STOCK_VALUE FLOAT, PEER_RATE FLOAT, EXTRA_SALE_30D FLOAT, ENGINE_UNITS FLOAT,
        NEAREST_RANK NUMBER, FROM_STOCK_0001 FLOAT, FROM_STOCK_0002 FLOAT, FROM_STOCK_0006 FLOAT, FROM_STOCK_0017 FLOAT,
        TO_STOCK_0001 FLOAT, TO_STOCK_0002 FLOAT, TO_STOCK_0006 FLOAT, TO_STOCK_0017 FLOAT,
        TO_PIPE_INTRANSIT FLOAT, TO_PIPE_RDC_PRD FLOAT, TO_PIPE_HUB_PRD FLOAT, TO_PIPE_PTL FLOAT, TO_PIPELINE FLOAT,
        FROM_SALE_30D FLOAT, SALE_FROM_DT DATE, SALE_TO_DT DATE, TO_HUB VARCHAR, TO_HUB_NAME VARCHAR, FROM_PIPELINE FLOAT,
        FROM_BGT_SALE FLOAT, FROM_AUTO_SALE FLOAT, PLAN_SEASON VARCHAR, SZ VARCHAR, FROM_SZ_CONT FLOAT, FROM_SZ_STOCK FLOAT,
        FROM_SZ_PIPE FLOAT, FROM_SZ_KEEP FLOAT, FROM_SZ_EXCESS FLOAT, TO_SZ_CONT FLOAT, TO_SZ_STOCK FLOAT, TO_SZ_PIPE FLOAT,
        TO_SZ_MBQ FLOAT, TO_SZ_SHORT FLOAT)
        COMMENT = 'Inter Store Transfer: excess -> short nearest first, same major category, any distance, min {MIN_QTY} pc.
        Size level (13-11-2026): major categories with budget size contribution are done per SIZE (SZ): sender size excess =
        MIN(size stock + size pipeline - size cont x (MBQ + sale kept), size stock), receiver size short = size cont x MBQ -
        size stock - size pipeline, contribution 0 -> no IST; others at category level (SZ NULL). MBQ 0 for W/PW senders,
        sale kept = MAX(budget, auto) plan (x leverage for W/PW). Built by Desktop/INTER STORE TRANSFER/automation/ist_nearest_first.py'""")
    sql = f"INSERT INTO {TABLE}_NEW ({', '.join(COLS)}) VALUES ({', '.join(['%s'] * len(COLS))})"
    for i in range(0, len(out), 2000):
        c.executemany(sql, out[i:i + 2000])
    c.execute(f"GRANT SELECT ON TABLE {TABLE}_NEW TO ROLE PULSE_SVC_ROLE")
    c.execute(f"ALTER TABLE {TABLE} SWAP WITH {TABLE}_NEW")
    c.execute(f"DROP TABLE {TABLE}_NEW")
    print("written", c.execute(f"SELECT COUNT(*), SUM(UNITS), COUNT(SZ) FROM {TABLE}").fetchone())

    # leftover to the store's tagged RDC (user 12-11-2026), per size for size-level categories (13-11-2026)
    sent = collections.Counter()
    for o in out:
        sent[(o[1], o[15], o[COLS.index("SZ")])] += o[17]
    rdc = {}
    for q_, src in (("SELECT ST_CD, RDC_CD FROM V2RETAIL.PULSE.IST_STORE_RDC_MAP", "IST STORE RDC MAP"),
                    ("SELECT UPPER(TRIM(ST_CD)), MAX(UPPER(TRIM(TAGGED_RDC))) FROM V2RETAIL.GOLD.ARS_ST_MASTER GROUP BY 1", "ARS TAGGED RDC"),
                    ("SELECT UPPER(TRIM(PLANT)), MAX(UPPER(TRIM(RDC))) FROM V2RETAIL.BRONZE.ZWMHUB01 WHERE EXTRACT_DATE = "
                     "(SELECT MAX(EXTRACT_DATE) FROM V2RETAIL.BRONZE.ZWMHUB01) GROUP BY 1", "SAP ZWMHUB01")):
        try:
            for st_, r_ in c.execute(q_).fetchall():
                if r_ and str(r_).startswith("D"):   # later sources win; only RDC codes (ZWMHUB01 has a few store codes)
                    rdc[st_] = (r_, src)
        except Exception as e:
            print("RDC source skipped:", src, type(e).__name__, str(e)[:120])
    allr = cur.execute(f"SELECT * FROM {SRC}").fetchall()
    rcols = ["AS_OF_DT", "ST_CD", "ST_NM", "ZONE", "REGION", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "PLAN_SEASON",
             "STOCK", "STOCK_0001", "STOCK_0002", "STOCK_0006", "STOCK_0017", "PIPELINE", "MBQ", "BGT_SALE", "AUTO_SALE",
             "SALE_KEPT", "SALE_L30D", "EXCESS", "QTY_TO_STORES", "QTY_TO_RDC", "RDC_CD", "RDC_SOURCE", "VALUE_TO_RDC",
             "SALE_FROM_DT", "SALE_TO_DT", "SZ", "SZ_CONT", "SZ_STOCK", "SZ_PIPE", "SZ_KEEP"]
    rrows = []
    for d in allr:
        if not can_send(d):
            continue
        all_q = float(d["STOCK_Q"] or 0)
        uv = float(d["STOCK_V"] or 0) / all_q if all_q else 0.0
        if d["MAJ_CAT"] in szcats:
            units = [(e["SZ"], int(e["SPARE"]), e) for e in size_ents(d, szby, can_receive=False)[0]]
        else:
            units = [(None, int(spare(d)), None)]
        for sz, ex, e in units:
            if ex < MIN_QTY:
                continue
            to_st = sent.get((d["ST_CD"], d["MAJ_CAT"], sz), 0)
            q = int(ex - to_st)
            if q < MIN_QTY:
                continue
            rc, rs = rdc.get(d["ST_CD"], (None, "NOT TAGGED"))
            rrows.append((d["AS_OF_DT"], d["ST_CD"], d["ST_NM"], d["ZONE_CODE"], d["REGION_CODE"], d["SEG"], d["DIV"],
                          d["SUB_DIV"], d["MAJ_CAT"], d.get("PLAN_SEASON"), stock(d),
                          *[float(d[f"STOCK_Q_{s_}"]) for s_ in SLOCS], float(d["PIPE_Q"]), send_mbq(d),
                          float(d.get("BGT_SALE_PLAN") or 0), float(d.get("AUTO_SALE_PLAN") or 0), keep_sale(d),
                          float(d["SALE_Q_L30D"] or 0), ex, to_st, q, rc, rs, round(uv * q, 2),
                          d["PLAN_FROM_DT"], d["PLAN_TO_DT"], sz,
                          *((e["CONT"], e["STK"], e["PIPE"], round(e["KEEP"], 1)) if e else (None, None, None, None))))
    print("to RDC lines", len(rrows), "qty", sum(r[23] for r in rrows),
          "| not tagged", sum(r[23] for r in rrows if r[24] is None))
    c.execute(f"""CREATE OR REPLACE TABLE {TABLE_RDC}_NEW (AS_OF_DT DATE, ST_CD VARCHAR, ST_NM VARCHAR, ZONE VARCHAR,
        REGION VARCHAR, SEG VARCHAR, DIV VARCHAR, SUB_DIV VARCHAR, MAJ_CAT VARCHAR, PLAN_SEASON VARCHAR, STOCK FLOAT,
        STOCK_0001 FLOAT, STOCK_0002 FLOAT, STOCK_0006 FLOAT, STOCK_0017 FLOAT, PIPELINE FLOAT, MBQ FLOAT, BGT_SALE FLOAT,
        AUTO_SALE FLOAT, SALE_KEPT FLOAT, SALE_L30D FLOAT, EXCESS FLOAT, QTY_TO_STORES FLOAT, QTY_TO_RDC FLOAT,
        RDC_CD VARCHAR, RDC_SOURCE VARCHAR, VALUE_TO_RDC FLOAT, SALE_FROM_DT DATE, SALE_TO_DT DATE,
        SZ VARCHAR, SZ_CONT FLOAT, SZ_STOCK FLOAT, SZ_PIPE FLOAT, SZ_KEEP FLOAT)
        COMMENT = 'Inter Store Transfer leftover to RDC (user 12-11-2026): per sending store x major category (x SIZE for
        size-level categories, 13-11-2026), excess minus the qty planned to short stores (PULSE.IST_NEAREST_FIRST); >= {MIN_QTY}
        pc goes to the store''s tagged RDC (SAP ZWMHUB01.RDC, else GOLD.ARS_ST_MASTER.TAGGED_RDC, else
        PULSE.IST_STORE_RDC_MAP). EXCESS = size excess on size rows. Built by ist_nearest_first.py'""")
    sql = f"INSERT INTO {TABLE_RDC}_NEW ({', '.join(rcols)}) VALUES ({', '.join(['%s'] * len(rcols))})"
    for i in range(0, len(rrows), 2000):
        c.executemany(sql, rrows[i:i + 2000])
    c.execute(f"GRANT SELECT ON TABLE {TABLE_RDC}_NEW TO ROLE PULSE_SVC_ROLE")
    c.execute(f"CREATE TABLE IF NOT EXISTS {TABLE_RDC} LIKE {TABLE_RDC}_NEW")
    c.execute(f"ALTER TABLE {TABLE_RDC} SWAP WITH {TABLE_RDC}_NEW")
    c.execute(f"DROP TABLE {TABLE_RDC}_NEW")
    print("written", TABLE_RDC, c.execute(f"SELECT COUNT(*), SUM(QTY_TO_RDC), COUNT(SZ) FROM {TABLE_RDC}").fetchone())
finally:
    conn.close()

# 13-11-2026: the size-level build takes ~20 min, so the article split runs right after it (its own 14:30 task disabled)
if __name__ == "__main__":
    import subprocess
    import sys
    rc = subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ist_article_split.py")])
    print("ist_article_split.py exit code", rc)
    # 17-11-2026 user: leftover to RDC -> UPC stores (PULSE.IST_RDC_TO_UPC, portal /ist tab "UPC stores")
    rc = subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ist_rdc_to_upc.py")])
    print("ist_rdc_to_upc.py exit code", rc)
