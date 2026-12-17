"""HUB PRD - 3-hourly incremental live refresh (V2Pulse folder "HUB PRD Report", master wm-hub-prd, dashboard 3dbf57be).

Same logic as SAP report ZPRD_REPORT_HUB_ART_WISE (FORM GET_DATA), read-only (the SAP report's F_UPDATE_DATA writes
ZWM_VIA_HUB.STORE_WERKS from ZWM_HU_STGRT.HU_TO - here that is only mapped in Snowflake, nothing is written to SAP):
  ZWM_VIA_HUB rows with RWERKS in ZMM_HUB, GRC_MBLNR <> '', STORE_PGI = ''  x  VEKP/VEPO (HU x article)
  MAP = MBEW.VERPR at SWERKS, HU_TYPE G if T001W(SWERKS).VLFKZ = 'A' else F, GRC time/user from MKPF,
  drop SWERKS VLFKZ 'B' with blank STORE_WERKS, drop VLFKZ 'B' HUs re-routed through STORE_WERKS as a hub.

SAP load per run (light):
  * ZWM_VIA_HUB open hub rows only, 9 narrow columns, 1-day GRC windows for recent days (~50K rows in total)
  * ZWM_HU_STGRT only rows created since the last run (cached in GOLD.HUB_PRD_STGRT)
  * VEKP/VEPO only for HUs that are new since the last run and not yet in Snowflake BRONZE
  * MKPF only for GRC docs that are new since the last run
HU contents / MAP / GRC time of HUs already open are reused from the previous run (or the nightly BRONZE.ZWM_PRD_HUB).
Writes V2RETAIL.GOLD.HUB_PRD_LIVE (owner PROGRAMMER_DEV_ROLE); GOLD.V_HUB_PRD_HU_ART reads it while it is fresh.
Usage: python build_hub_prd_live.py
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list / padded_where / SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = "V2RETAIL.GOLD.HUB_PRD_LIVE"
STGRT = "V2RETAIL.GOLD.HUB_PRD_STGRT"
LOG = os.path.join(HERE, "hub_prd_live_log.txt")
VH_F = ["EBELN", "DELIVERY", "EXIDV", "SWERKS", "RWERKS", "GRC_MBLNR", "GRC_BUDAT", "STORE_WERKS", "STORE_VBELN"]
STGRT_START = dt.date(2026, 1, 1)


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def windows(start, end, step):
    d = start
    while d <= end:
        e = min(d + dt.timedelta(days=step - 1), end)
        yield d, e
        d = e + dt.timedelta(days=1)


def open_rows(hubs):
    """Open (GRC done, store PGI pending) ZWM_VIA_HUB rows at hubs. Pages kept < 50K (RFC offset paging unstable)."""
    today = dt.date.today()
    hub_toks = ["("] + [("OR " if i else "") + f"RWERKS = '{w}'" for i, w in enumerate(hubs)] + [")"]
    base = ["STORE_PGI = ''", "AND", "GRC_MBLNR <> ''", "AND"] + hub_toks
    cuts = [(None, today - dt.timedelta(days=181))]                                  # everything older
    cuts += list(windows(today - dt.timedelta(days=180), today - dt.timedelta(days=46), 15))
    cuts += list(windows(today - dt.timedelta(days=45), today, 1))
    rows = {}
    for a, b in cuts:
        rng = [f"AND GRC_BUDAT <= '{b:%Y%m%d}'"] if a is None else \
              [f"AND GRC_BUDAT >= '{a:%Y%m%d}'", f"AND GRC_BUDAT <= '{b:%Y%m%d}'"]
        for r in h.pull("ZWM_VIA_HUB", VH_F, h.padded_where(base + rng)):
            rows[(r["EBELN"], r["DELIVERY"], r["EXIDV"])] = r
    return list(rows.values())


def main():
    t0 = dt.datetime.now()
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")

    hubs = sorted(r["WERKS"] for r in h.pull("ZMM_HUB", ["WERKS"], ""))
    vh = open_rows(hubs)
    sf.load("T_VH", VH_F, vh)
    log(f"ZMM_HUB {len(hubs)} hubs; ZWM_VIA_HUB open rows {len(vh)} ({len({r['EXIDV'] for r in vh})} HUs)")

    # ZWM_HU_STGRT (HU -> store) incremental cache
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {STGRT} (HU VARCHAR, HU_TO VARCHAR, CREATED_DT VARCHAR)")
    last = sf.q(f"SELECT MAX(CREATED_DT) FROM {STGRT}")[0][0]
    start = (dt.datetime.strptime(last, "%Y%m%d").date() - dt.timedelta(days=1)) if last else STGRT_START
    st = []
    for a, b in windows(start, dt.date.today(), 1 if last else 7):
        st += h.pull("ZWM_HU_STGRT", ["HU", "HU_TO", "CREATED_DT"],
                     f"CREATED_DT >= '{a:%Y%m%d}' AND CREATED_DT <= '{b:%Y%m%d}'")
    sf.load("T_ST", ["HU", "HU_TO", "CREATED_DT"], st)
    sf.cur.execute(f"""MERGE INTO {STGRT} t USING (SELECT HU, MAX(HU_TO) HU_TO, MAX(CREATED_DT) CREATED_DT FROM T_ST GROUP BY 1) s
        ON t.HU = s.HU WHEN MATCHED THEN UPDATE SET HU_TO = s.HU_TO, CREATED_DT = s.CREATED_DT
        WHEN NOT MATCHED THEN INSERT (HU, HU_TO, CREATED_DT) VALUES (s.HU, s.HU_TO, s.CREATED_DT)""")
    log(f"ZWM_HU_STGRT {len(st)} rows since {start}")

    # rows after the STORE_WERKS mapping, with plant flags
    sf.cur.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_VH2 AS
        WITH t AS (SELECT WERKS, MAX(NAME1) NAME1, MAX(VLFKZ) VLFKZ FROM V2RETAIL.BRONZE.T001W GROUP BY 1)
        SELECT v.EBELN, v.DELIVERY, v.EXIDV, v.SWERKS, v.RWERKS, v.GRC_MBLNR, v.GRC_BUDAT, v.STORE_VBELN,
               COALESCE(NULLIF(v.STORE_WERKS, ''), s.HU_TO, '') STORE_WERKS, COALESCE(t.VLFKZ, '') SW_VLFKZ
        FROM T_VH v LEFT JOIN {STGRT} s ON s.HU = v.EXIDV AND v.STORE_WERKS = ''
        LEFT JOIN t ON t.WERKS = v.SWERKS""")
    # exclusion: store-source HU that also has a hub row received at its STORE_WERKS
    cand = [r[0] for r in sf.q("SELECT DISTINCT EXIDV FROM T_VH2 WHERE SW_VLFKZ = 'B' AND STORE_WERKS <> ''")]
    x1 = h.pull_list("ZWM_VIA_HUB", ["EXIDV", "RWERKS"], "EXIDV", cand) if cand else []
    sf.load("T_X1", ["EXIDV", "RWERKS"], x1)
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_V AS SELECT * FROM T_VH2 v
        WHERE NOT (SW_VLFKZ = 'B' AND STORE_WERKS = '')
          AND NOT (SW_VLFKZ = 'B' AND EXISTS (SELECT 1 FROM T_X1 x WHERE x.EXIDV = v.EXIDV AND x.RWERKS = v.STORE_WERKS))""")

    # HU contents: previous live run / nightly snapshot first, then BRONZE VEKP/VEPO, then live SAP
    have_prev = sf.q(f"SELECT COUNT(*) FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'GOLD' "
                     f"AND TABLE_NAME = 'HUB_PRD_LIVE'")[0][0] > 0
    cols = "HU, DELIVERY, ARTICLE, QTY, MAP, GRC_MBLNR, GRC_TIME, GRC_BY"
    prev = f"SELECT 1 SRC, {cols} FROM {TARGET}" if have_prev else f"SELECT 1 SRC, {cols} FROM V2RETAIL.BRONZE.ZWM_PRD_HUB LIMIT 0"
    sf.cur.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_PREV AS
        SELECT * FROM ({prev}) UNION ALL
        SELECT 2 SRC, {cols} FROM V2RETAIL.BRONZE.ZWM_PRD_HUB
        WHERE PUR_DATE = (SELECT MAX(PUR_DATE) FROM V2RETAIL.BRONZE.ZWM_PRD_HUB)""")
    # one source per HU (previous live run beats nightly snapshot); one delivery's content per HU-article
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_CONT AS
        WITH d AS (SELECT SRC, HU, DELIVERY, ARTICLE, SUM(QTY) QTY, MAX(MAP) MAP FROM T_PREV
                   WHERE HU IN (SELECT EXIDV FROM T_V) GROUP BY 1, 2, 3, 4),
             a AS (SELECT SRC, HU, ARTICLE, MAX(QTY) QTY, MAX(MAP) MAP FROM d GROUP BY 1, 2, 3)
        SELECT HU, ARTICLE, QTY, MAP FROM a
        QUALIFY DENSE_RANK() OVER (PARTITION BY HU ORDER BY SRC) = 1""")
    new_hus = [r[0] for r in sf.q("SELECT DISTINCT EXIDV FROM T_V WHERE EXIDV NOT IN (SELECT HU FROM T_CONT)")]
    sf.load("T_NEWHU", ["EXIDV"], [{"EXIDV": x} for x in new_hus])
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_BRZ AS
        SELECT DISTINCT k.EXIDV, p.VENUM, p.VEPOS, p.MATNR, p.VEMNG FROM V2RETAIL.BRONZE.VEKP k
        JOIN V2RETAIL.BRONZE.VEPO p ON p.VENUM = k.VENUM WHERE k.EXIDV IN (SELECT EXIDV FROM T_NEWHU)""")
    miss = [r[0] for r in sf.q("SELECT EXIDV FROM T_NEWHU WHERE EXIDV NOT IN (SELECT EXIDV FROM T_BRZ)")]
    vekp = h.pull_list("VEKP", ["EXIDV", "VENUM"], "EXIDV", miss) if miss else []
    vepo = h.pull_list("VEPO", ["VENUM", "VEPOS", "MATNR", "VEMNG"], "VENUM", [r["VENUM"] for r in vekp]) if vekp else []
    sf.load("T_LVEKP", ["EXIDV", "VENUM"], vekp)
    sf.load("T_LVEPO", ["VENUM", "VEPOS", "MATNR", "VEMNG"], vepo)
    log(f"HU contents: {len(new_hus)} new HUs, {len(miss)} not in BRONZE VEKP -> live {len(vekp)} VEKP / {len(vepo)} VEPO")
    sf.cur.execute("""INSERT INTO T_CONT
        WITH it AS (SELECT EXIDV, VENUM, VEPOS, MATNR, VEMNG FROM T_BRZ UNION
                    SELECT k.EXIDV, p.VENUM, p.VEPOS, p.MATNR, p.VEMNG FROM T_LVEKP k JOIN T_LVEPO p ON p.VENUM = k.VENUM),
             sw AS (SELECT DISTINCT EXIDV, SWERKS FROM T_V),
             mb AS (SELECT LTRIM(MATNR, '0') M, BWKEY, MAX(TRY_TO_DECIMAL(VERPR, 18, 2)) VERPR FROM V2RETAIL.BRONZE.MBEW
                    WHERE BWKEY IN (SELECT SWERKS FROM sw) GROUP BY 1, 2)
        SELECT it.EXIDV, LPAD(LTRIM(it.MATNR, '0'), 18, '0'), SUM(TRY_TO_DECIMAL(it.VEMNG, 18, 3)), MAX(mb.VERPR)
        FROM it JOIN sw ON sw.EXIDV = it.EXIDV
        LEFT JOIN mb ON mb.M = LTRIM(it.MATNR, '0') AND mb.BWKEY = sw.SWERKS
        GROUP BY 1, 2""")

    # GRC time / user: previous runs, then live MKPF for new GRC docs
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_GRC AS
        SELECT GRC_MBLNR, MAX(GRC_TIME) GRC_TIME, MAX(GRC_BY) GRC_BY FROM T_PREV
        WHERE GRC_MBLNR IN (SELECT GRC_MBLNR FROM T_V) AND GRC_TIME IS NOT NULL GROUP BY 1""")
    docs = [r[0] for r in sf.q("SELECT DISTINCT GRC_MBLNR FROM T_V WHERE GRC_MBLNR NOT IN (SELECT GRC_MBLNR FROM T_GRC)")]
    mk = h.pull_list("MKPF", ["MBLNR", "CPUTM", "USNAM"], "MBLNR", docs) if docs else []
    sf.load("T_MKPF", ["MBLNR", "CPUTM", "USNAM"], mk)
    sf.cur.execute("""INSERT INTO T_GRC SELECT MBLNR, MAX(SUBSTR(CPUTM,1,2)||':'||SUBSTR(CPUTM,3,2)||':'||SUBSTR(CPUTM,5,2)),
        MAX(USNAM) FROM T_MKPF GROUP BY 1""")
    log(f"MKPF live for {len(docs)} new GRC docs -> {len(mk)}")

    sf.cur.execute(f"""CREATE OR REPLACE TABLE {TARGET} AS
        WITH t AS (SELECT WERKS, MAX(NAME1) NAME1 FROM V2RETAIL.BRONZE.T001W GROUP BY 1),
        v AS (SELECT * FROM T_V)
        SELECT v.SWERKS, v.RWERKS, e.NAME1 HUB_NAME, NULLIF(v.STORE_WERKS, '') STORE_WERKS, f.NAME1 STORE_NAME,
               v.DELIVERY, v.EXIDV HU, c.ARTICLE, v.GRC_MBLNR, NULLIF(v.STORE_VBELN, '') HUB_DO, v.GRC_BUDAT,
               g.GRC_TIME, g.GRC_BY, c.QTY::NUMBER(18,6) QTY, c.MAP::NUMBER(18,6) MAP,
               (c.QTY * COALESCE(c.MAP, 0))::NUMBER(18,6) VALUE,
               IFF(v.SW_VLFKZ = 'A', 'G', 'F') HU_TYPE,
               CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE PUR_DATE,
               CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ REFRESHED_AT
        FROM v JOIN T_CONT c ON c.HU = v.EXIDV
        LEFT JOIN T_GRC g ON g.GRC_MBLNR = v.GRC_MBLNR
        LEFT JOIN t e ON e.WERKS = v.RWERKS
        LEFT JOIN t f ON f.WERKS = v.STORE_WERKS""")
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    n, hu, hubs_n, val = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT HU), COUNT(DISTINCT RWERKS), SUM(VALUE) FROM {TARGET}")[0]
    log(f"DONE {TARGET}: {n} rows, {hu} HUs, {hubs_n} hubs, value {val or 0:,.0f} in {(dt.datetime.now()-t0).seconds}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
