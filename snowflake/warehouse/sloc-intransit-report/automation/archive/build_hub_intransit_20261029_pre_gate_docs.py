"""HUB INTRANSIT REPORT (V2Pulse) refresh: in-transit HUs whose RECEIVING plant (next plant to GR the HU) is a hub,
on the in-transit SLOC master (GOLD.SLOC_INTRANSIT_MASTER), HU x article grain with invoice + vehicle.

Pulls live SAP (VEKP status, plus LIKP / VBFA / ZGEHD / VEPO top-ups for what Snowflake does not have yet) through the
v2-universal-mcp HTTP endpoint, runs sloc_intransit.sql for all plants and replaces V2RETAIL.GOLD.HUB_INTRANSIT_HU_ART
(owner PROGRAMMER_DEV_ROLE). PULSE views: hub_intransit_pulse_views.sql.
Same run also replaces V2RETAIL.GOLD.CO_INTRANSIT_HU_ART = every receiving plant (CO-Intransit Report, central tree;
views co_intransit_pulse_views.sql). SAP top-ups cover all receiving plants.
Usage: python build_hub_intransit.py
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
DAYS = 60
GOLD_ROLE = "PROGRAMMER_DEV_ROLE"
TARGET = "V2RETAIL.GOLD.HUB_INTRANSIT_HU_ART"
CO_TARGET = "V2RETAIL.GOLD.CO_INTRANSIT_HU_ART"
VEKP_F = ["VENUM", "EXIDV", "HANDLE", "VPOBJ", "VPOBJKEY", "STATUS", "VSTEL", "ERLKZ", "SEALN4", "SEALN5", "ERDAT", "EXIDA",
          "PSTYV", "VEGR5"]
VEPO_F = ["VENUM", "VEPOS", "MATNR", "VEMNG", "WERKS"]
LIKP_F = ["VBELN", "VSTEL", "KUNNR", "LFART", "WADAT_IST"]
VBFA_F = ["VBELV", "VBELN", "VBTYP_N", "ERDAT", "ERZET", "BWART"]
ZGEHD_F = ["CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5", "LRNO", "VLRNO", "TNAME", "DRNAM", "EXDATE"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "hub_intransit_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pull(table, fields, where):
    rows, off = [], 0
    while True:
        for attempt in range(3):
            try:
                r = sap_call("sap_read_table", {"table": table, "env": "prod", "fields": fields, "where": where,
                                                "limit": PAGE, "offset": off})
                break
            except Exception as e:   # transient RFC / HTTP errors
                if attempt == 2:
                    raise
                log(f"retry {table}: {e}"); time.sleep(10)
        if "rows" not in r:
            raise RuntimeError(f"{table} {where[:80]}: {str(r)[:300]}")
        rows += [{k: v.strip() for k, v in x.items()} for x in r["rows"]]
        if len(r["rows"]) < PAGE:
            return rows
        off += PAGE


def padded_where(toks):
    """The RFC wrapper cuts WHERE into 72-char lines; pad so no literal straddles a cut."""
    lines, line = [], ""
    for t in toks:
        if line and len(line) + 1 + len(t) > 72:
            lines.append(line.ljust(72)); line = t
        else:
            line = f"{line} {t}".strip()
    lines.append(line)
    return "".join(lines)


def pull_list(table, fields, keyf, keys, prefix_toks=(), per=200):
    out = []
    keys = sorted(keys)
    for i in range(0, len(keys), per):
        toks = [("OR " if j else "") + f"{keyf} = '{v}'" for j, v in enumerate(keys[i:i + per])]
        if prefix_toks:
            toks = list(prefix_toks) + ["("] + toks + [")"]
        out += pull(table, fields, padded_where(toks))
    return out


def pull_vekp():
    today = dt.date.today()
    start = today - dt.timedelta(days=DAYS)
    cuts, d = [], start
    while d <= today:   # weekly windows, daily for the last 8 days (most un-received HUs are recent)
        step = 1 if (today - d).days < 8 else 7
        e = min(d + dt.timedelta(days=step - 1), today)
        cuts.append((d, e)); d = e + dt.timedelta(days=1)
    rows = {}
    for a, b in cuts:
        for r in pull("VEKP", VEKP_F, f"ERDAT >= '{a:%Y%m%d}' AND ERDAT <= '{b:%Y%m%d}' AND VPOBJ = '01' AND SEALN5 = ''"):
            rows[r["VENUM"]] = r
    for r in pull("VEKP", VEKP_F, f"ERDAT < '{start:%Y%m%d}' AND VPOBJ = '01' AND STATUS = '0020'"):
        rows[r["VENUM"]] = r
    return list(rows.values())


class SF:
    def __init__(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")

    def q(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchall()

    def load(self, table, cols, rows, append=False):
        if not append:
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
                         "FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = FALSE "
                         "ESCAPE_UNENCLOSED_FIELD = NONE) PURGE = TRUE")  # SAP text like 'AYUSH\' must stay literal
        os.remove(tmp)

    def run_sql(self):
        for stmt in open(os.path.join(HERE, "sloc_intransit.sql")).read().replace("@@DEST@@", "ALL").split(";\n"):
            if stmt.strip() and not all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
                self.cur.execute(stmt)


def main():
    t0 = time.time()
    sf = SF()
    vekp = pull_vekp()
    log(f"VEKP live {len(vekp):,} HUs ({time.time() - t0:.0f}s)")
    sf.load("T_LIVE_VEKP", VEKP_F, vekp)
    zg = pull("ZGEHD", ZGEHD_F, f"EXDATE >= '{dt.date.today() - dt.timedelta(days=3):%Y%m%d}'")
    sf.load("T_LIVE_ZGEHD", ZGEHD_F, zg)
    for t, f in (("T_LIVE_VEPO", VEPO_F), ("T_LIVE_LIKP", LIKP_F), ("T_LIVE_VBFA", VBFA_F)):
        sf.load(t, f, [])

    # deliveries not (yet) in BRONZE.LIKP: pull by 10K number blocks
    need = [r[0] for r in sf.q("""SELECT DISTINCT VPOBJKEY FROM T_LIVE_VEKP
        WHERE VPOBJKEY NOT IN (SELECT VBELN FROM V2RETAIL.BRONZE.LIKP WHERE VBELN IN (SELECT VPOBJKEY FROM T_LIVE_VEKP))""")]
    likp = []
    for b in sorted({int(k) // 10000 for k in need if k.isdigit()}):
        likp += pull("LIKP", LIKP_F, f"VBELN >= '{b * 10000:010d}' AND VBELN <= '{b * 10000 + 9999:010d}'")
    sf.load("T_LIVE_LIKP", LIKP_F, [r for r in likp if r["VBELN"] in set(need)])
    log(f"LIKP top-up {len(need):,} deliveries, ZGEHD {len(zg):,} gate exits ({time.time() - t0:.0f}s)")

    sf.run_sql()
    log(f"pass 1 done ({time.time() - t0:.0f}s)")
    hub = "WHERE 1 = 1"   # top-ups for every receiving plant (CO table); hub table is filtered at the end
    no_inv = [r[0] for r in sf.q(f"SELECT DISTINCT DELIVERY FROM T_SLOC_DETAIL {hub} AND INV_NO IS NULL AND DELIVERY IS NOT NULL")]
    no_pgi = [r[0] for r in sf.q(f"SELECT DISTINCT DELIVERY FROM T_SLOC_DETAIL {hub} AND PGI_DATE IS NULL AND DELIVERY IS NOT NULL")]
    no_items = [r[0] for r in sf.q(f"SELECT DISTINCT VENUM FROM T_SLOC_DETAIL {hub} AND ITEM_SRC = 'NO ITEMS'")]
    if no_inv:
        vbfa = pull_list("VBFA", VBFA_F, "VBELV", no_inv,
                         ("( POSNV = '000010' OR POSNV = '900001' ) AND", "( VBTYP_N = 'U' OR VBTYP_N = 'M' OR",
                          "VBTYP_N = '5' OR VBTYP_N = 'N' ) AND"))
        sf.load("T_LIVE_VBFA", VBFA_F, vbfa)
    if no_pgi:
        sf.load("T_LIVE_LIKP", LIKP_F, pull_list("LIKP", LIKP_F, "VBELN", [d for d in no_pgi if d not in set(need)]),
                append=True)
    if no_items:
        sf.load("T_LIVE_VEPO", VEPO_F, pull_list("VEPO", VEPO_F, "VENUM", no_items))
    log(f"top-ups: no invoice {len(no_inv)}, no PGI {len(no_pgi)}, no items {len(no_items)} ({time.time() - t0:.0f}s)")
    if no_inv or no_pgi or no_items:
        sf.run_sql()
        log(f"pass 2 done ({time.time() - t0:.0f}s)")

    sf.cur.execute(f"USE ROLE {GOLD_ROLE}")
    sf.cur.execute("USE SECONDARY ROLES ALL")   # session temp tables were created under the default role
    sf.cur.execute(f"""CREATE OR REPLACE TABLE {TARGET} AS
        SELECT LEG_TO AS HUB_CODE, IFF(VIA IS NULL, DEST_NAME, VIA_NAME) AS HUB_NAME,
               G_FATHER, FATHER_INT, CHILD_INT, CHILD_IN_MASTER, HIER_SEQ,
               LEG_FROM AS SENDING_PLANT, SOURCE_NAME AS SENDING_PLANT_NAME, FROM_ROLE AS SENDING_ROLE,
               DEST AS FINAL_DEST, DEST_NAME AS FINAL_DEST_NAME, DEST_TYPE AS FINAL_DEST_TYPE,
               HU, HU_STAGE, DELIVERY, DLV_TYPE, STO, HU_DATE, PGI_DATE, INV_NO, INV_DATE,
               VEHICLE_NO, LR_NO, TRANSPORTER, DRIVER, GATE_EXIT_DATE, AGING_DAYS,
               SEG, DIV, SUB_DIV, MAJ_CAT, MC_CODE, MC_DESC, GEN_ART, ARTICLE, ARTICLE_DESC, COLOR, SIZE, MRP,
               QTY, MAP, VALUE, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ AS REFRESHED_AT
        FROM T_SLOC_DETAIL WHERE TO_ROLE = 'HUB'""")
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")   # CREATE OR REPLACE drops grants
    hus, val = sf.q(f"SELECT COUNT(DISTINCT HU), ROUND(SUM(VALUE)) FROM {TARGET}")[0]
    log(f"{TARGET}: {hus:,} HUs, value {val or 0:,.0f} ({time.time() - t0:.0f}s)")

    # CO-Intransit: same rows for every receiving plant (next plant to GR the HU: VIA, else final destination)
    sf.cur.execute(f"""CREATE OR REPLACE TABLE {CO_TARGET} AS
        SELECT LEG_TO AS RECEIVING_PLANT, IFF(VIA IS NULL, DEST_NAME, VIA_NAME) AS RECEIVING_PLANT_NAME,
               TO_ROLE AS RECEIVING_ROLE, G_FATHER, FATHER_INT, CHILD_INT, CHILD_IN_MASTER, HIER_SEQ,
               LEG_FROM AS SENDING_PLANT, SOURCE_NAME AS SENDING_PLANT_NAME, FROM_ROLE AS SENDING_ROLE,
               VIA AS VIA_PLANT, DEST AS FINAL_DEST, DEST_NAME AS FINAL_DEST_NAME, DEST_TYPE AS FINAL_DEST_TYPE,
               HU, HU_STAGE, DELIVERY, DLV_TYPE, STO, HU_DATE, PGI_DATE, INV_NO, INV_DATE,
               VEHICLE_NO, LR_NO, TRANSPORTER, DRIVER, GATE_EXIT_DATE, AGING_DAYS,
               SEG, DIV, SUB_DIV, MAJ_CAT, MC_CODE, MC_DESC, GEN_ART, ARTICLE, ARTICLE_DESC, COLOR, SIZE, MRP,
               QTY, MAP, VALUE, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ AS REFRESHED_AT
        FROM T_SLOC_DETAIL""")
    sf.cur.execute(f"GRANT SELECT ON TABLE {CO_TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    hus, val = sf.q(f"SELECT COUNT(DISTINCT HU), ROUND(SUM(VALUE)) FROM {CO_TARGET}")[0]
    log(f"{CO_TARGET}: {hus:,} HUs, value {val or 0:,.0f} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        log("FAILED " + repr(e)); log(traceback.format_exc())
        raise
