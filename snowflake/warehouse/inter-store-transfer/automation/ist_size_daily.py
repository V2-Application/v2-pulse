"""Inter Store Transfer - DAILY list at major category x SIZE (user 23-10-2026: "make the transfer list at maj cat size",
chose the size-checked daily list). Replaces ist_nearest_first.py + ist_article_split.py in the 14:20 IST daily run:
  1. ist_grid_prep.py rebuilds PULSE.IST_GRID_KEYS / _POOL / _NEED from PULSE.IST_BGT_INPUT (14:00 IST task)
  2. the portal's grid engine (ZSTODO5 PORTAL\\ist_grid.py) builds the plan with grid SZ = budget size contribution:
     category rules as before (sender excess = MIN(stock + pipeline - MBQ - 30D plan sale, stock), receiver short =
     MBQ - stock - pipeline, any distance, nearest short store filled first, min 4 pc a line) AND every piece must fit the
     receiving store's size need (MBQ x size contribution - size stock - size pipeline) and the sending store's size
     spare (size stock + pipeline - (MBQ + 30D sale) x size contribution). No size contribution row / no size on the
     article -> only the category check.
  3. writes PULSE.IST_NEAREST_FIRST (lines, read by V_CO_IST_* / Pulse / portal / 0005 HU plan),
     PULSE.IST_NEAREST_FIRST_ART (line x article) and PULSE.IST_NEAREST_FIRST_SIZE (line x size).
Category-only version: ist_nearest_first.py + ist_article_split.py (kept as fallback). Usage: python ist_size_daily.py"""
import csv
import json
import os
import subprocess
import sys
import tempfile

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
HERE = os.path.dirname(os.path.abspath(__file__))
PORTAL = r"C:\Users\anupam.singh\Desktop\ZSTODO5 PORTAL"
sys.path.insert(0, PORTAL)
sys.path.insert(0, HERE)

GRIDS = ["SZ"]
SLOCS = ("0001", "0002", "0006", "0017")
PIPES = ("INTRANSIT", "RDC_PRD", "HUB_PRD", "PTL")
LINE_COLS = ["AS_OF_DT", "FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION", "FROM_CLUSTER", "TO_ST_CD", "TO_ST_NM",
             "TO_ZONE", "TO_REGION", "TO_CLUSTER", "SAME_CLUSTER", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "KM", "UNITS",
             "FROM_MBQ", "FROM_STOCK", "TO_MBQ", "TO_STOCK", "TO_ASP", "STOCK_VALUE", "PEER_RATE", "EXTRA_SALE_30D",
             "ENGINE_UNITS", "NEAREST_RANK", *[f"FROM_STOCK_{s}" for s in SLOCS], *[f"TO_STOCK_{s}" for s in SLOCS],
             *[f"TO_PIPE_{p}" for p in PIPES], "TO_PIPELINE", "FROM_SALE_30D", "SALE_FROM_DT", "SALE_TO_DT",
             "TO_HUB", "TO_HUB_NAME", "FROM_PIPELINE"]
LINE_TYPES = ["DATE", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR",
              "VARCHAR", "BOOLEAN", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "FLOAT", "FLOAT", "FLOAT", "FLOAT",
              "FLOAT", "FLOAT", "FLOAT", "FLOAT", "FLOAT", "FLOAT", "FLOAT", "NUMBER", *["FLOAT"] * 8, *["FLOAT"] * 4,
              "FLOAT", "FLOAT", "DATE", "DATE", "VARCHAR", "VARCHAR", "FLOAT"]
ART_COLS = ["AS_OF_DT", "STOCK_DT", "NEAREST_RANK", "FROM_ST_CD", "TO_ST_CD", "MAJ_CAT", "KM", "LINE_QTY", "LINE_ART_QTY",
            "ART_SHORT", "PICK_SEQ", "GEN_ART", "ARTICLE", "ARTICLE_DESC", "COLOR", "SIZE", "QTY", "VALUE",
            "FROM_ART_STOCK", "FROM_ART_0001", "FROM_ART_0002", "FROM_ART_0006", "FROM_ART_0017",
            "FROM_GENART_STOCK", "FROM_GENART_SALE_L30D", "TO_GENART_STOCK", "TO_GENART_SALE_L30D", "PICK_RULE", "SZ"]
ART_TYPES = ["DATE", "DATE", "NUMBER", "VARCHAR", "VARCHAR", "VARCHAR", "FLOAT", "NUMBER", "NUMBER", "NUMBER", "NUMBER",
             "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "NUMBER", "FLOAT", "NUMBER", "NUMBER", "NUMBER",
             "NUMBER", "NUMBER", "NUMBER", "NUMBER", "NUMBER", "NUMBER", "VARCHAR", "VARCHAR"]
SIZE_TYPES = ["NUMBER", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "FLOAT", "VARCHAR", "NUMBER", "NUMBER", "FLOAT",
              "FLOAT", "FLOAT", "FLOAT", "FLOAT", "FLOAT", "FLOAT", "FLOAT"]


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"), network_timeout=900)


def write(cur, table, cols, types, rows, comment):
    """Bulk PUT + COPY into <table>_NEW, then swap it in (same as ist_article_split.py)."""
    assert len(cols) == len(types), (table, len(cols), len(types))
    cur.execute(f"CREATE OR REPLACE TABLE {table}_NEW ({', '.join(f'{c} {t}' for c, t in zip(cols, types))}) "
                f"COMMENT = '{comment}'")
    stage = f"@{'.'.join(table.split('.')[:-1])}.%{table.split('.')[-1]}_NEW"
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "rows.csv")
        with open(f, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        cur.execute(f"PUT 'file://{f.replace(os.sep, '/')}' {stage} AUTO_COMPRESS = TRUE")
        n = cur.execute(f"COPY INTO {table}_NEW FROM {stage} FILE_FORMAT = (TYPE = CSV "
                        f"FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = TRUE) PURGE = TRUE").fetchall()
    loaded = sum(r[3] for r in n)
    assert loaded == len(rows), f"{table}: loaded {loaded} of {len(rows)} rows"
    cur.execute(f"CREATE TABLE IF NOT EXISTS {table} LIKE {table}_NEW")
    cur.execute(f"ALTER TABLE {table} SWAP WITH {table}_NEW")
    cur.execute(f"DROP TABLE {table}_NEW")
    cur.execute(f"GRANT SELECT ON TABLE {table} TO ROLE PULSE_SVC_ROLE")


def main():
    print("1. grid prep", flush=True)
    subprocess.run([sys.executable, os.path.join(HERE, "ist_grid_prep.py")], check=True, cwd=HERE)

    import ist_grid                      # portal engine (same code as the /ist "Build grid plan" button)

    print("2. size-checked plan", flush=True)
    d = ist_grid.inputs(GRIDS)
    import time
    t0 = time.time()

    def prog(i, n):
        if i % 200000 == 0 or i == n:
            print(f"   {time.strftime('%H:%M:%S')} pairs {i:,} / {n:,} ({time.time() - t0:.0f}s)", flush=True)
    res = ist_grid.plan(GRIDS, prog)
    sizes = ist_grid.size_rows(res)
    print(f"   {len(res['lines']):,} lines, {sum(l['QTY'] for l in res['lines']):,.0f} pc, {len(res['arts']):,} article rows,"
          f" {len(sizes):,} size rows; size blocked {res['blocked']}", flush=True)

    conn = connect()
    try:
        cur = conn.cursor()
        extra = {(s, c): (cl, fd, td, asp) for s, c, cl, fd, td, asp in cur.execute(
            "SELECT ST_CD, MAJ_CAT, CLUSTER_CODE, PLAN_FROM_DT, PLAN_TO_DT, ASP FROM V2RETAIL.PULSE.IST_BGT_INPUT").fetchall()}
        as_of = d["as_of"]
        lines = []
        for l in res["lines"]:
            fc, tc = extra.get((l["FROM_ST_CD"], l["MAJ_CAT"]), (None,) * 4), extra.get((l["TO_ST_CD"], l["MAJ_CAT"]), (None,) * 4)
            asp = float(tc[3]) if tc[3] is not None else None
            peer = round(l["EXTRA_SALE_30D"] / (l["QTY"] * asp), 4) if asp and l["QTY"] else 0.0
            lines.append([as_of, l["FROM_ST_CD"], l["FROM_ST_NM"], l["FROM_ZONE"], l["FROM_REGION"], fc[0],
                          l["TO_ST_CD"], l["TO_ST_NM"], l["TO_ZONE"], l["TO_REGION"], tc[0], fc[0] == tc[0],
                          l["SEG"], l["DIV"], l["SUB_DIV"], l["MAJ_CAT"], l["KM"], l["QTY"], l["FROM_MBQ"], l["FROM_STOCK"],
                          l["TO_MBQ"], l["TO_STOCK"], asp, l["STOCK_VALUE"], peer, l["EXTRA_SALE_30D"], l["CAT_QTY"],
                          l["NEAREST_RANK"], *[l[f"FROM_STOCK_{s}"] for s in SLOCS], *[l[f"TO_STOCK_{s}"] for s in SLOCS],
                          *[l[f"TO_PIPE_{p}"] for p in PIPES], l["TO_PIPELINE"], l["FROM_SALE_30D"], fc[1], fc[2],
                          l.get("TO_HUB"), l.get("TO_HUB_NAME"), l.get("FROM_PIPELINE")])
        stock_dt = d["stock_dt"]
        line_qty = {l["NEAREST_RANK"]: l["QTY"] for l in res["lines"]}
        arts = [[as_of, stock_dt, a["NEAREST_RANK"], a["FROM_ST_CD"], a["TO_ST_CD"], a["MAJ_CAT"], a["KM"], a["LINE_QTY"],
                 line_qty[a["NEAREST_RANK"]], 0, a["PICK_SEQ"], a["GEN_ART"], a["ARTICLE"], a["ARTICLE_DESC"], a["COLOR"],
                 a["SIZE"], a["QTY"], a["VALUE"], a["FROM_ART_STOCK"], *[a[f"FROM_ART_{s}"] for s in SLOCS],
                 a["FROM_GENART_STOCK"], a["FROM_GENART_SALE_L30D"], None, None, a["PICK_RULE"], a.get("SZ")]
                for a in res["arts"]]
        print("3. writing tables", flush=True)
        write(cur, "V2RETAIL.PULSE.IST_NEAREST_FIRST", LINE_COLS, LINE_TYPES, lines,
              "Inter Store Transfer DAILY list, major category x SIZE checked (budget size contribution), nearest short store "
              "first, any distance, min 4 pc. ENGINE_UNITS = category qty before the size check. Built by "
              "Desktop\\\\INTER STORE TRANSFER\\\\automation\\\\ist_size_daily.py")
        write(cur, "V2RETAIL.PULSE.IST_NEAREST_FIRST_ART", ART_COLS, ART_TYPES, arts,
              "Inter Store Transfer daily line x article (size checked) - ist_size_daily.py")
        write(cur, "V2RETAIL.PULSE.IST_NEAREST_FIRST_SIZE", ist_grid.SIZE_COLS, SIZE_TYPES,
              [[s.get(c) for c in ist_grid.SIZE_COLS] for s in sizes],
              "Inter Store Transfer daily line x size: qty, receiver size target / have / need, sender size have / keep / "
              "spare (budget size contribution) - ist_size_daily.py")
        print("written", cur.execute("SELECT COUNT(*), SUM(UNITS) FROM V2RETAIL.PULSE.IST_NEAREST_FIRST").fetchone(),
              cur.execute("SELECT COUNT(*), SUM(QTY) FROM V2RETAIL.PULSE.IST_NEAREST_FIRST_SIZE").fetchone(), flush=True)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
