"""Inter Store Transfer - leftover to RDC -> UPC stores (user 17-11-2026: "which ever stock is coming from store to RDC,
should be allocated / transferred to UPC stores").

Input  PULSE.IST_TO_RDC       leftover excess of every sending store x major category (x size) that goes to its tagged RDC
       PULSE.IST_BGT_INPUT    UPC store MBQ (budget display qty), stock 0001+0002, pipeline
       PULSE.IST_SIZE_INPUT   size contribution / size stock / size pipeline (size-level major categories)
       PULSE.IST_NEAREST_FIRST qty already planned to the store by the normal IST (operating UPC stores receive there too)
UPC store = BRONZE.STORE_PLANT_MASTER_DV2.ST_STAT = 'UPC'.
UPC need  = MBQ - stock - pipeline - IST already planned in   (size level: size cont x MBQ - size stock - size pipe - IST in;
            size contribution 0 -> no need). Most UPC stores have no coordinates, so the route is by RDC, not km:
pass 1 SAME RDC  : leftover of stores tagged to RDC X -> UPC stores tagged to RDC X
pass 2 OTHER RDC : what is still left -> UPC stores of the other RDC
Inside a pass: biggest leftover line first, UPC store with the biggest need first, whole numbers, min MIN_QTY pc.
Writes PULSE.IST_RDC_TO_UPC (one line per sending store x UPC store x major category x size).
Run after ist_nearest_first.py (it calls this script at the end). Usage: python ist_rdc_to_upc.py
"""
import collections
import json
import os

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
MIN_QTY = 4
TABLE = "V2RETAIL.PULSE.IST_RDC_TO_UPC"
COLS = ["AS_OF_DT", "PASS", "FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION", "FROM_RDC", "TO_ST_CD", "TO_ST_NM",
        "TO_ZONE", "TO_REGION", "TO_RDC", "TO_RDC_SOURCE", "TO_OPERATING", "SEG", "DIV", "SUB_DIV", "MAJ_CAT",
        "PLAN_SEASON", "SZ", "QTY", "VALUE", "FROM_QTY_TO_RDC", "TO_MBQ", "TO_SZ_CONT", "TO_STOCK", "TO_PIPELINE",
        "TO_IST_IN", "TO_NEED"]


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def f(v):
    return float(v or 0)


def main():
    conn = connect()
    try:
        cur = conn.cursor(snowflake.connector.DictCursor)
        c = conn.cursor()
        upc = {r["ST_CD"]: r for r in cur.execute(
            "SELECT UPPER(TRIM(ST_CD)) ST_CD, MAX(ST_NM) ST_NM, MAX(ZONE) ZONE, MAX(REG) REGION "
            "FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_STAT = 'UPC' GROUP BY 1").fetchall()}
        # RDC of a store: same sources and order as ist_nearest_first.py (later source wins, RDC codes only)
        rdc = {}
        for q_, src in (("SELECT ST_CD, RDC_CD FROM V2RETAIL.PULSE.IST_STORE_RDC_MAP", "IST STORE RDC MAP"),
                        ("SELECT UPPER(TRIM(ST_CD)), MAX(UPPER(TRIM(TAGGED_RDC))) FROM V2RETAIL.GOLD.ARS_ST_MASTER GROUP BY 1", "ARS TAGGED RDC"),
                        ("SELECT UPPER(TRIM(PLANT)), MAX(UPPER(TRIM(RDC))) FROM V2RETAIL.BRONZE.ZWMHUB01 WHERE EXTRACT_DATE = "
                         "(SELECT MAX(EXTRACT_DATE) FROM V2RETAIL.BRONZE.ZWMHUB01) GROUP BY 1", "SAP ZWMHUB01")):
            try:
                for st_, r_ in c.execute(q_).fetchall():
                    if r_ and str(r_).startswith("D"):
                        rdc[st_] = (r_, src)
            except Exception as e:
                print("RDC source skipped:", src, type(e).__name__, str(e)[:120])

        bgt = {(r["ST_CD"], r["MAJ_CAT"]): r for r in cur.execute(
            "SELECT * FROM V2RETAIL.PULSE.IST_BGT_INPUT WHERE ST_CD IN (" + ",".join(f"'{s}'" for s in upc) + ")").fetchall()}
        szcats = {r[0] for r in c.execute("SELECT DISTINCT MAJ_CAT FROM V2RETAIL.PULSE.IST_SIZE_INPUT WHERE CONT > 0").fetchall()}
        sz = collections.defaultdict(dict)
        for r in cur.execute("SELECT * FROM V2RETAIL.PULSE.IST_SIZE_INPUT WHERE ST_CD IN ("
                             + ",".join(f"'{s}'" for s in upc) + ")").fetchall():
            sz[(r["ST_CD"], r["MAJ_CAT"])][r["SZ"]] = r
        ist_in = collections.Counter()
        for st_, mj, s_, q in c.execute("SELECT TO_ST_CD, MAJ_CAT, SZ, SUM(UNITS) FROM V2RETAIL.PULSE.IST_NEAREST_FIRST "
                                        "GROUP BY 1, 2, 3").fetchall():
            ist_in[(st_, mj, s_)] += f(q)

        # UPC needs per (maj cat, size)
        needs = collections.defaultdict(list)
        for (st_, mj), b in bgt.items():
            mbq = f(b["MBQ_BGT"])
            if mbq <= 0:
                continue
            base = dict(st=st_, mj=mj, mbq=mbq, op=int(b.get("OPERATING_F") or 0), rdc=rdc.get(st_, (None, "NOT TAGGED")))
            if mj in szcats:
                for s_, z in sz.get((st_, mj), {}).items():
                    cont = f(z["CONT"])
                    if cont <= 0:
                        continue
                    n = cont * mbq - f(z["STOCK_Q"]) - f(z["PIPE_Q"]) - ist_in[(st_, mj, s_)]
                    if n >= MIN_QTY:
                        needs[(mj, s_)].append(dict(base, sz=s_, cont=cont, stock=f(z["STOCK_Q"]), pipe=f(z["PIPE_Q"]),
                                                    ist=ist_in[(st_, mj, s_)], need=n))
            else:
                stk = f(b["STOCK_Q_0001"]) + f(b["STOCK_Q_0002"])
                n = mbq - stk - f(b["PIPE_Q"]) - ist_in[(st_, mj, None)]
                if n >= MIN_QTY:
                    needs[(mj, None)].append(dict(base, sz=None, cont=None, stock=stk, pipe=f(b["PIPE_Q"]),
                                                  ist=ist_in[(st_, mj, None)], need=n))
        print("UPC stores", len(upc), "with budget", len({k[0] for k in bgt}), "| need lines",
              sum(len(v) for v in needs.values()), "qty", round(sum(t["need"] for v in needs.values() for t in v)))

        lefts = collections.defaultdict(list)
        for r in cur.execute("SELECT * FROM V2RETAIL.PULSE.IST_TO_RDC WHERE QTY_TO_RDC >= %s", (MIN_QTY,)).fetchall():
            lefts[(r["MAJ_CAT"], r["SZ"])].append(dict(r=r, left=int(f(r["QTY_TO_RDC"]))))
        print("leftover to RDC lines", sum(len(v) for v in lefts.values()),
              "qty", sum(x["left"] for v in lefts.values() for x in v))

        out = []
        for key, snd in lefts.items():
            rcv = needs.get(key)
            if not rcv:
                continue
            snd.sort(key=lambda x: -x["left"])
            rcv.sort(key=lambda t: (-t["need"], t["st"]))
            for p in (1, 2):
                for x in snd:
                    frdc = x["r"]["RDC_CD"]
                    for t in rcv:
                        if x["left"] < MIN_QTY:
                            break
                        if t["st"] == x["r"]["ST_CD"] or (p == 1) != (t["rdc"][0] == frdc and frdc is not None):
                            continue
                        q = int(min(x["left"], t["need"]))
                        if q < MIN_QTY:
                            continue
                        x["left"] -= q
                        t["need"] -= q
                        r, u = x["r"], upc[t["st"]]
                        uv = f(r["VALUE_TO_RDC"]) / f(r["QTY_TO_RDC"]) if f(r["QTY_TO_RDC"]) else 0.0
                        out.append((r["AS_OF_DT"], "1 SAME RDC" if p == 1 else "2 OTHER RDC", r["ST_CD"], r["ST_NM"],
                                    r["ZONE"], r["REGION"], frdc, t["st"], u["ST_NM"], u["ZONE"], u["REGION"], t["rdc"][0],
                                    t["rdc"][1], t["op"], r["SEG"], r["DIV"], r["SUB_DIV"], r["MAJ_CAT"], r["PLAN_SEASON"],
                                    r["SZ"], q, round(uv * q, 2), f(r["QTY_TO_RDC"]), t["mbq"], t["cont"], t["stock"],
                                    t["pipe"], t["ist"], round(t["need"] + q, 1)))
        tot = sum(o[20] for o in out)
        print("UPC lines", len(out), "qty", tot, "| same RDC", sum(o[20] for o in out if o[1].startswith("1")),
              "| UPC stores", len({o[7] for o in out}))

        c.execute(f"""CREATE OR REPLACE TABLE {TABLE}_NEW (AS_OF_DT DATE, PASS VARCHAR, FROM_ST_CD VARCHAR, FROM_ST_NM VARCHAR,
            FROM_ZONE VARCHAR, FROM_REGION VARCHAR, FROM_RDC VARCHAR, TO_ST_CD VARCHAR, TO_ST_NM VARCHAR, TO_ZONE VARCHAR,
            TO_REGION VARCHAR, TO_RDC VARCHAR, TO_RDC_SOURCE VARCHAR, TO_OPERATING NUMBER, SEG VARCHAR, DIV VARCHAR,
            SUB_DIV VARCHAR, MAJ_CAT VARCHAR, PLAN_SEASON VARCHAR, SZ VARCHAR, QTY FLOAT, VALUE FLOAT, FROM_QTY_TO_RDC FLOAT,
            TO_MBQ FLOAT, TO_SZ_CONT FLOAT, TO_STOCK FLOAT, TO_PIPELINE FLOAT, TO_IST_IN FLOAT, TO_NEED FLOAT)
            COMMENT = 'IST leftover to RDC -> UPC stores (user 17-11-2026). PULSE.IST_TO_RDC lines allocated to UPC stores
            (STORE_PLANT_MASTER_DV2 ST_STAT UPC): need = MBQ - stock - pipeline - normal IST in (size: cont x MBQ - size stock
            - size pipe - IST in). Pass 1 same tagged RDC, pass 2 other RDC; biggest leftover / biggest need first, min {MIN_QTY} pc.
            TO_NEED = UPC need before this line. Built by INTER STORE TRANSFER/automation/ist_rdc_to_upc.py'""")
        sql = f"INSERT INTO {TABLE}_NEW ({', '.join(COLS)}) VALUES ({', '.join(['%s'] * len(COLS))})"
        for i in range(0, len(out), 2000):
            c.executemany(sql, out[i:i + 2000])
        c.execute(f"GRANT SELECT ON TABLE {TABLE}_NEW TO ROLE PULSE_SVC_ROLE")
        c.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} LIKE {TABLE}_NEW")
        c.execute(f"ALTER TABLE {TABLE} SWAP WITH {TABLE}_NEW")
        c.execute(f"DROP TABLE {TABLE}_NEW")
        print("written", TABLE, c.execute(f"SELECT COUNT(*), SUM(QTY), COUNT(DISTINCT TO_ST_CD) FROM {TABLE}").fetchone())
    finally:
        conn.close()


if __name__ == "__main__":
    main()
