"""GATE ENTRY GRC PENDING (V2Pulse, WAREHOUSE): vendor PO gate entries (SAP ZGENHD, PO 51*, not deleted) at the
RDCs DH24 / DW01 with no GRC material document against the gate entry in ZWM_ITEM_PUTWAY (MBLNR on a line with that
EDOCNO). Gate entries with GRC done drop out. Grain: gate entry x PO article with PO qty / value, qty already GRC'd
on the PO (ZWM_ITEM_PUTWAY GR_MENGE, lines with MBLNR) and pending qty / value; vendor, invoice, vehicle, hierarchy.

Live SAP (top-up over Snowflake, which lags a day, misses whole ZGENHD days and keeps ZWM_ITEM_PUTWAY rows as at scan
day): ZGENHD of the last 3 days and of every day missing in Snowflake, ZWM_ITEM_PUTWAY of every PO with a gate entry still pending in Snowflake. If SAP is unreachable the run goes on
with Snowflake only and LIVE_SAP_CHECKED = 'N'. Snowflake: ZGENHD, ZWM_ITEM_PUTWAY, EKKO, EKPO, LFA1, T001W, article
and hierarchy dims. Writes V2RETAIL.GOLD.GE_GRC_PENDING (owner PROGRAMMER_DEV_ROLE).
Usage: python build_ge_grc_pending.py [--views] [--no-sap]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list / SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 90
TARGET = "V2RETAIL.GOLD.GE_GRC_PENDING"
LOG = os.path.join(HERE, "ge_grc_pending_log.txt")
GENHD_F = ["EDOCNO", "EPLANT", "EDATE", "ETIME", "VVENDOR", "CITY", "VPONO", "INVNO", "INVNO1", "INVNO2", "INVNO3",
           "INVNO4", "INVNO5", "INVNO6", "INVDT", "VEHNO", "TRNAM", "VLRNO", "DRNAM", "INV_QTY", "INV_VAL", "DELET"]
ITEM_F = ["EDOCNO", "EBELN", "MATNR", "MBLNR", "GR_MENGE", "POSNR", "CRATE"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    today = dt.date.today()
    start = today - dt.timedelta(days=DAYS)
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")
    sap_ok = "--no-sap" not in sys.argv
    genhd, items = [], []
    if sap_ok:
        try:
            # last 3 days + every day the Snowflake copy has no RDC gate entry at all (bronze load gaps, e.g. 16-10)
            have = {r[0] for r in sf.q("SELECT DISTINCT EDATE FROM V2RETAIL.BRONZE.ZGENHD WHERE EPLANT IN ('DH24','DW01') "
                                       f"AND EDATE >= '{start:%Y%m%d}'")}
            days = [start + dt.timedelta(days=i) for i in range(DAYS + 1)]
            days = [d for d in days if d >= today - dt.timedelta(days=3) or f"{d:%Y%m%d}" not in have]
            for d in days:   # 1-day windows (RFC paging is unstable past one page)
                genhd += h.pull("ZGENHD", GENHD_F, f"EDATE = '{d:%Y%m%d}' AND ( EPLANT = 'DH24' OR EPLANT = 'DW01' )")
            log(f"live SAP ZGENHD {len(genhd)} rows for {len(days)} days: {', '.join(f'{d:%d-%m}' for d in days)}")
        except Exception as e:
            log(f"SAP unreachable, Snowflake only: {e!r}")
            sap_ok = False
    sf.load("T_GENHD_SAP", GENHD_F, genhd)
    sf.load("T_ITEM_SAP", ITEM_F, [])
    if sap_ok:
        # POs of gate entries still without a material document in the Snowflake copy
        pos = [r[0] for r in sf.q(f"""
            WITH ge AS (SELECT EDOCNO, VPONO, DELET FROM V2RETAIL.BRONZE.ZGENHD
                        WHERE EPLANT IN ('DH24','DW01') AND EDATE >= '{start:%Y%m%d}'
                        UNION ALL SELECT EDOCNO, VPONO, DELET FROM T_GENHD_SAP),
                 done AS (SELECT DISTINCT EDOCNO FROM V2RETAIL.BRONZE.ZWM_ITEM_PUTWAY
                          WHERE NULLIF(LTRIM(TRIM(MBLNR), '0'), '') IS NOT NULL
                            AND EDOCNO IS NOT NULL)   -- 538 rows have no EDOCNO; one NULL makes NOT IN match nothing
            SELECT DISTINCT TRIM(VPONO) FROM ge WHERE LTRIM(TRIM(VPONO), '0') LIKE '51%'
              AND COALESCE(TRIM(DELET), '') = '' AND EDOCNO NOT IN (SELECT EDOCNO FROM done)""")]
        try:
            items = h.pull_list("ZWM_ITEM_PUTWAY", ITEM_F, "EBELN", pos, ("( WERKS = 'DH24' OR WERKS = 'DW01' )", "AND"),
                                per=150)
            log(f"live SAP ZWM_ITEM_PUTWAY {len(items)} lines for {len(pos)} POs with a pending gate entry")
            sf.load("T_ITEM_SAP", ITEM_F, items)
        except Exception as e:
            log(f"SAP ZWM_ITEM_PUTWAY failed, Snowflake only: {e!r}")
            sap_ok = False
    sql = open(os.path.join(HERE, "ge_grc_pending.sql"), encoding="utf-8").read()
    sf.cur.execute(sql.replace("{TARGET}", TARGET).replace("{START}", f"{start:%Y%m%d}")
                   .replace("{SAPOK}", "Y" if sap_ok else "N"))
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    n, ge, po, q, v = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT GATE_ENTRY_NO), COUNT(DISTINCT PO_NO), SUM(PENDING_QTY), "
                           f"SUM(PENDING_VALUE) FROM {TARGET}")[0]
    log(f"DONE {TARGET}: {n} rows, {ge} gate entries, {po} POs, pending qty {q or 0:,.0f}, value {v or 0:,.0f}, "
        f"live SAP {'Y' if sap_ok else 'N'}")
    if "--views" in sys.argv:
        for stmt in open(os.path.join(HERE, "ge_grc_pending_pulse_views.sql"), encoding="utf-8").read().split(";\n"):
            if stmt.strip():
                sf.cur.execute(stmt)
        log("PULSE views (re)created")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
