"""HUB DISPATCH REPORT (V2Pulse): hub -> store dispatch, HU wise. Snowflake rebuild of SAP ZHUB_TO_ST_DISP_REP
(RFC ZWM_DIS_HUB), date mode: gate exits (ZGEHD.EXDATE) -> their invoices (CHNO..CHNO5) -> ZWM_VIA_HUB.STORE_INV
-> HU contents (VEKP/VEPO) x MAP (MBEW at the sending DC), DC->hub invoice date, hub->store invoice date, external HU.

Live SAP (via v2-universal-mcp HTTP): ZGEHD, ZWM_VIA_HUB, VBRK (invoice dates / cancellation), ZWM_EXREF, and VEKP/VEPO for
HUs not yet in Snowflake. Snowflake BRONZE: VEKP, VEPO, MBEW, T001W.
Writes V2RETAIL.GOLD.HUB_DISPATCH_HU (owner PROGRAMMER_DEV_ROLE): rows for the gate-exit dates in the window are replaced.
Differences vs the SAP report: never writes to SAP (the report UPDATEs ZWM_VIA_HUB.STORE_INV to the live invoice of
STORE_VBELN; tested 14-16.10: every hub gate-exit invoice already matched STORE_INV), gate exits with several invoices
(CHNO1..5) are covered, full hub / store names, extra columns (articles, DC, deliveries, GRC date, out-scan date).
External HU map lives in GOLD.HUB_DISPATCH_EXREF (first run loads all of ZWM_EXREF, later runs top up by DATUM).
Usage: python build_hub_dispatch.py [--days=3] [--from=YYYYMMDD --to=YYYYMMDD]
"""
import csv
import datetime as dt
import os
import sys
import time

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402
from build_bulk_bin_report import sap_call  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = 50000
GOLD_ROLE = "PROGRAMMER_DEV_ROLE"
TARGET = "V2RETAIL.GOLD.HUB_DISPATCH_HU"
CHNO = ["CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5"]
ZGEHD_F = ["DOCNO1", "DOCNO2", "PCODE", "SCODE", "EXDATE", "EXTIME", "SNO", "VLRNO", "LRNO", "TNAME", "DRNAM", "ZJOUR"] + CHNO
VIA_F = ["EBELN", "DELIVERY", "EXIDV", "INVOICE", "SWERKS", "RWERKS", "GRC_MBLNR", "GRC_BUDAT", "STORE_WERKS",
         "STORE_EBELN", "STORE_VBELN", "STORE_INV", "OUT_SCAN_DT", "OUT_SCAN_TIME"]
VBRK_F = ["VBELN", "FKDAT", "FKART", "FKSTO", "SFAKN", "RFBSK"]
EXREF_F = ["EXIDV", "SAP_HU", "DATUM"]
EXREF_T = "V2RETAIL.GOLD.HUB_DISPATCH_EXREF"
VEKP_F = ["VENUM", "EXIDV"]
VEPO_F = ["VENUM", "VEPOS", "MATNR", "VEMNG"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "hub_dispatch_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pull(table, fields, where):
    rows, off = [], 0
    while True:
        for attempt in range(3):
            try:
                r = sap_call("sap_read_table", {"table": table, "env": "prod", "fields": fields, "where": where,
                                                "limit": PAGE, "offset": off})
                if "rows" not in r:
                    raise RuntimeError(f"{table} {where[:80]}: {str(r)[:300]}")
                break
            except Exception as e:   # transient RFC / HTTP errors
                if attempt == 2:
                    raise
                log(f"retry {table}: {e}"); time.sleep(10)
        rows += [{k: v.strip() for k, v in x.items()} for x in r["rows"]]
        if len(r["rows"]) < PAGE:
            return rows
        off += PAGE


def pull_in(table, fields, keyf, keys, extra="", per=150):
    out, keys = [], sorted(set(k for k in keys if k))
    for i in range(0, len(keys), per):
        w = f"{keyf} IN (" + ",".join(f"'{k}'" for k in keys[i:i + per]) + ")"
        out += pull(table, fields, f"{w} AND {extra}" if extra else w)
    return out


class SF:
    def __init__(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")
        self.role = self.q("SELECT CURRENT_ROLE()")[0][0]

    def q(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchall()

    def load(self, table, cols, rows):
        self.cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {table} ({', '.join(c + ' VARCHAR' for c in cols)})")
        if not rows:
            return
        tmp = os.path.join(HERE, f"_{table}.csv")
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(cols)
            for r in rows:
                w.writerow([r.get(c, "") for c in cols])
        self.cur.execute(f"PUT 'file://{tmp.replace(os.sep, '/')}' @%{table} AUTO_COMPRESS=TRUE OVERWRITE=TRUE")
        self.cur.execute(f"COPY INTO {table} FROM @%{table} FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1 "
                         "FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = FALSE) PURGE = TRUE")
        os.remove(tmp)


def sync_exref(sf):
    """SAP HU -> external HU map (ZWM_EXREF, 2M+ rows) kept in GOLD and topped up by DATUM; the HU can sit months at a hub."""
    sf.cur.execute(f"USE ROLE {GOLD_ROLE}")
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {EXREF_T} (SAP_HU VARCHAR, EXIDV VARCHAR, DATUM VARCHAR)")
    since = sf.q(f"SELECT DATEADD(DAY, -2, TO_DATE(MAX(DATUM), 'YYYYMMDD')) FROM {EXREF_T}")[0][0]
    d = since or dt.date.today() - dt.timedelta(days=300)   # first load: HUs have sat up to ~212 days at a hub
    rows = []
    while d <= dt.date.today():   # 1-day windows: RFC offset paging is unstable past one 50K page
        rows += pull("ZWM_EXREF", EXREF_F, f"DATUM = '{d:%Y%m%d}' AND SAP_HU <> ''")
        d += dt.timedelta(days=1)
    sf.cur.execute(f"USE ROLE {sf.role}")
    sf.load("T_HD_EXREF", EXREF_F, rows)
    sf.cur.execute(f"USE ROLE {GOLD_ROLE}")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute(f"""MERGE INTO {EXREF_T} t USING (SELECT SAP_HU, MAX(EXIDV) EXIDV, MAX(DATUM) DATUM FROM T_HD_EXREF
        GROUP BY 1) s ON t.SAP_HU = s.SAP_HU WHEN MATCHED THEN UPDATE SET EXIDV = s.EXIDV, DATUM = s.DATUM
        WHEN NOT MATCHED THEN INSERT VALUES (s.SAP_HU, s.EXIDV, s.DATUM)""")
    sf.cur.execute(f"GRANT SELECT ON TABLE {EXREF_T} TO ROLE DATA_PLATFORM_ADMIN")
    sf.cur.execute(f"USE ROLE {sf.role}")
    return len(rows)


def window():
    args = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    today = dt.date.today()
    if "from" in args:
        return dt.datetime.strptime(args["from"], "%Y%m%d").date(), \
            dt.datetime.strptime(args.get("to", f"{today:%Y%m%d}"), "%Y%m%d").date()
    return today - dt.timedelta(days=int(args.get("days", 3)) - 1), today


def main():
    t0 = time.time()
    d_from, d_to = window()
    sf = SF()

    zg = pull("ZGEHD", ZGEHD_F, f"EXDATE >= '{d_from:%Y%m%d}' AND EXDATE <= '{d_to:%Y%m%d}'")
    invs = {r[c] for r in zg for c in CHNO if r[c]}
    log(f"window {d_from}..{d_to}: ZGEHD {len(zg):,} gate exits, {len(invs):,} invoices ({time.time() - t0:.0f}s)")

    via = pull_in("ZWM_VIA_HUB", VIA_F, "STORE_INV", invs)
    log(f"ZWM_VIA_HUB {len(via):,} HU rows on {len({r['STORE_INV'] for r in via}):,} hub->store invoices "
        f"({time.time() - t0:.0f}s)")
    sf.load("T_HD_ZGEHD", ZGEHD_F, zg)
    sf.load("T_HD_VIA", VIA_F, via)

    # invoice dates: Snowflake BRONZE.VBRK, live SAP for invoices it does not have yet (recent STO invoices lag)
    all_inv = invs | {r["INVOICE"] for r in via} | {r["STORE_INV"] for r in via}
    sf.load("T_HD_INV", ["VBELN"], [{"VBELN": v} for v in all_inv if v])
    sf.cur.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_HD_SF_VBRK AS
        SELECT {', '.join('b.' + c for c in VBRK_F)} FROM V2RETAIL.BRONZE.VBRK b JOIN T_HD_INV i ON i.VBELN = b.VBELN
        WHERE NULLIF(b.FKDAT, '') IS NOT NULL""")
    have = {r[0] for r in sf.q("SELECT DISTINCT VBELN FROM T_HD_SF_VBRK")}
    vbrk = pull_in("VBRK", VBRK_F, "VBELN", [v for v in all_inv if v and v not in have])
    sf.load("T_HD_VBRK", VBRK_F, vbrk)
    sf.cur.execute(f"INSERT INTO T_HD_VBRK SELECT {', '.join(VBRK_F)} FROM T_HD_SF_VBRK")
    exref = sync_exref(sf)
    log(f"VBRK {len(vbrk):,}, ZWM_EXREF +{exref:,} ({time.time() - t0:.0f}s)")

    # HU contents: Snowflake BRONZE (current to yesterday), live SAP for the rest
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_HD_HU AS
        SELECT DISTINCT EXIDV FROM T_HD_VIA""")
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_HD_SF_VEKP AS
        SELECT k.EXIDV, k.VENUM FROM V2RETAIL.BRONZE.VEKP k JOIN T_HD_HU h ON h.EXIDV = k.EXIDV
        QUALIFY ROW_NUMBER() OVER (PARTITION BY k.EXIDV ORDER BY k.VENUM DESC) = 1""")
    missing = [r[0] for r in sf.q("""SELECT h.EXIDV FROM T_HD_HU h LEFT JOIN T_HD_SF_VEKP k ON k.EXIDV = h.EXIDV
        LEFT JOIN (SELECT DISTINCT VENUM FROM V2RETAIL.BRONZE.VEPO WHERE VENUM IN (SELECT VENUM FROM T_HD_SF_VEKP)) p
          ON p.VENUM = k.VENUM WHERE p.VENUM IS NULL""")]
    lvekp = pull_in("VEKP", VEKP_F, "EXIDV", missing) if missing else []
    lvepo = pull_in("VEPO", VEPO_F, "VENUM", [r["VENUM"] for r in lvekp]) if lvekp else []
    sf.load("T_HD_LVEKP", VEKP_F, lvekp)
    sf.load("T_HD_LVEPO", VEPO_F, lvepo)
    log(f"HUs {sf.q('SELECT COUNT(*) FROM T_HD_HU')[0][0]:,}; live VEKP/VEPO top-up {len(missing):,} HUs, "
        f"{len(lvepo):,} items ({time.time() - t0:.0f}s)")

    # 17-12-2026: packing of each hub->store delivery (VBFA 'X': delivery -> HU VENUM). Out-scanned HUs not packed on the
    # delivery are dropped in hub_dispatch.sql. Snowflake BRONZE.VBFA first, live SAP for deliveries it does not have yet.
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_HD_PACK AS
        SELECT DISTINCT b.VBELV AS DLV, LPAD(LTRIM(b.VBELN, '0'), 10, '0') AS VENUM FROM V2RETAIL.BRONZE.VBFA b
        WHERE b.VBTYP_N = 'X' AND b.VBELV IN (SELECT DISTINCT STORE_VBELN FROM T_HD_VIA WHERE STORE_VBELN <> '')""")
    nopack = [r[0] for r in sf.q("""SELECT DISTINCT STORE_VBELN FROM T_HD_VIA WHERE STORE_VBELN <> ''
        AND STORE_VBELN NOT IN (SELECT DLV FROM T_HD_PACK)""")]
    lpack = pull_in("VBFA", ["VBELV", "VBELN"], "VBELV", nopack, "VBTYP_N = 'X'", per=20) if nopack else []
    sf.load("T_HD_LPACK", ["VBELV", "VBELN"], lpack)
    sf.cur.execute("""INSERT INTO T_HD_PACK SELECT DISTINCT VBELV, LPAD(LTRIM(VBELN, '0'), 10, '0') FROM T_HD_LPACK
        WHERE VBELV NOT IN (SELECT DLV FROM T_HD_PACK)""")
    log(f"packing: {sf.q('SELECT COUNT(DISTINCT DLV) FROM T_HD_PACK')[0][0]:,} deliveries "
        f"({len(nopack):,} looked up live, {len(lpack):,} rows) ({time.time() - t0:.0f}s)")

    sql = open(os.path.join(HERE, "hub_dispatch.sql")).read()
    sf.cur.execute(sql)
    n = sf.q("SELECT COUNT(*), COUNT(DISTINCT HU) FROM T_HD_OUT")[0]
    dropped = sf.q("SELECT COUNT(DISTINCT EXIDV) FROM T_HD_VIA WHERE EXIDV NOT IN (SELECT HU FROM T_HD_OUT)")[0][0]
    log(f"HUs out-scanned but not packed on the hub->store delivery (dropped): {dropped:,}")

    sf.cur.execute(f"USE ROLE {GOLD_ROLE}")
    sf.cur.execute("USE SECONDARY ROLES ALL")   # session temp tables were created under the default role
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {TARGET} AS SELECT * FROM T_HD_OUT WHERE 1 = 0")
    sf.cur.execute(f"ALTER TABLE {TARGET} ADD COLUMN IF NOT EXISTS VENUM VARCHAR")   # 17-12-2026, used by store GRC
    sf.cur.execute("BEGIN")
    sf.cur.execute(f"DELETE FROM {TARGET} WHERE GATE_EXIT_DATE BETWEEN '{d_from}' AND '{d_to}'")
    sf.cur.execute(f"INSERT INTO {TARGET} SELECT * FROM T_HD_OUT")
    sf.cur.execute(f"UPDATE {TARGET} SET REFRESHED_AT = (SELECT MAX(REFRESHED_AT) FROM T_HD_OUT) WHERE "
                   f"EXISTS (SELECT 1 FROM T_HD_OUT)")
    sf.cur.execute("COMMIT")
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    tot = sf.q(f"SELECT COUNT(*), MIN(GATE_EXIT_DATE), MAX(GATE_EXIT_DATE), ROUND(SUM(VALUE)) FROM {TARGET}")[0]
    log(f"{TARGET}: window {n[0]:,} rows / {n[1]:,} HUs; table {tot[0]:,} rows {tot[1]}..{tot[2]}, value "
        f"{tot[3] or 0:,.0f} ({time.time() - t0:.0f}s)")


def store_grc(sf):
    """08-12-2026: store GRC status per HU (GOLD.HUB_DISPATCH_STORE_GRC) - table statements of hub_dispatch_store_grc.sql."""
    try:
        sql = open(os.path.join(HERE, "hub_dispatch_store_grc.sql")).read()
        sf.cur.execute(f"USE ROLE {GOLD_ROLE}")
        for st in [s.strip() for s in sql.split(";\n") if s.strip()]:
            body = "\n".join(l for l in st.splitlines() if not l.strip().startswith("--")).strip()
            if body.upper().startswith(("CREATE OR REPLACE TABLE", "GRANT SELECT ON TABLE")):
                sf.cur.execute(body)
        r = sf.q("SELECT STORE_GRC_STATUS, COUNT(*) FROM V2RETAIL.GOLD.HUB_DISPATCH_STORE_GRC GROUP BY 1 ORDER BY 1")
        log("Store GRC: " + ", ".join(f"{a} {b:,}" for a, b in r))
    except Exception as e:
        log("Store GRC FAILED " + repr(e))


if __name__ == "__main__":
    try:
        if "--store-grc" in sys.argv:      # 08-12-2026 user: store GRC status once a day at 07:00 (task Hub-Dispatch-Store-GRC-Daily)
            store_grc(SF())
        else:
            main()
    except Exception as e:
        import traceback
        log("FAILED " + repr(e)); log(traceback.format_exc())
        raise
