"""ASN DONE GATE ENTRY PENDING (V2Pulse, WAREHOUSE > RDC-OPS): vendor PO lines at the RDCs (DH24 / DW01 / DK04) whose
ASN is approved on the SRM portal (ASN done = approved) but the truck has no gate entry at the RDC yet - no SAP ZGENHD gate entry for
the PO at that RDC on or after the ASN date. Once the gate entry is made the line drops out (and moves to the GATE
ENTRY GRC PENDING report). Grain: PO x generic article x RDC (the SRM T&A grain), pending PO qty / value.

ASN side: BRONZE.SRM_TNA_REPORT (SRM portal T&A, full reload once a day ~07:45 IST: ASN applied / approved, dispatch,
LR / transporter / vehicle). SAP has no pre-arrival ASN record: ZVND_HU cartons are written at the RDC gate, the
ZSRM_ASN_LOG tables stopped before Aug-26.
Gate entry side: SAP ZGENHD - Snowflake copy plus live SAP for the last 3 days and every day Snowflake has no RDC gate
entry at all (bronze load gaps). If SAP is unreachable the run goes on with Snowflake only and LIVE_SAP_CHECKED = 'N'.
Writes V2RETAIL.GOLD.ASN_GE_PENDING (owner PROGRAMMER_DEV_ROLE).
Usage: python build_asn_ge_pending.py [--views] [--no-sap]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 90                           # live SAP gap-day look-back (Snowflake covers the rest)
RDCS = ("DH24", "DW01", "DK04")
TARGET = "V2RETAIL.GOLD.ASN_GE_PENDING"
LOG = os.path.join(HERE, "asn_ge_pending_log.txt")
GENHD_F = ["EDOCNO", "EPLANT", "EDATE", "ETIME", "VPONO", "DELET"]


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
    plants = ", ".join(f"'{p}'" for p in RDCS)
    genhd = []
    if sap_ok:
        try:
            have = {r[0] for r in sf.q(f"SELECT DISTINCT EDATE FROM V2RETAIL.BRONZE.ZGENHD WHERE EPLANT IN ({plants}) "
                                       f"AND EDATE >= '{start:%Y%m%d}'")}
            days = [start + dt.timedelta(days=i) for i in range(DAYS + 1)]
            days = [d for d in days if d >= today - dt.timedelta(days=3) or f"{d:%Y%m%d}" not in have]
            cond = " OR ".join(f"EPLANT = '{p}'" for p in RDCS)
            for d in days:   # 1-day windows (RFC paging is unstable past one page)
                genhd += h.pull("ZGENHD", GENHD_F, f"EDATE = '{d:%Y%m%d}' AND ( {cond} )")
            log(f"live SAP ZGENHD {len(genhd)} rows for {len(days)} days: {', '.join(f'{d:%d-%m}' for d in days)}")
        except Exception as e:
            log(f"SAP unreachable, Snowflake only: {e!r}")
            sap_ok = False
    sf.load("T_GENHD_SAP", GENHD_F, genhd)
    # gate entries are matched from the oldest open ASN on (ASNs as old as 05-05 still sit in the feed)
    ge_start = sf.q(f"SELECT MIN(STG_ASN_APPROVED) FROM V2RETAIL.BRONZE.SRM_TNA_REPORT "
                    f"WHERE STORE_CODE IN ({plants})")[0][0] or start
    sql = open(os.path.join(HERE, "asn_ge_pending.sql"), encoding="utf-8").read()
    sf.cur.execute(sql.replace("{TARGET}", TARGET).replace("{START}", f"{ge_start:%Y%m%d}").replace("{RDCS}", plants)
                   .replace("{SAPOK}", "Y" if sap_ok else "N"))
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    n, po, q, v, asof = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT PO_NO), SUM(PENDING_QTY), SUM(PENDING_VALUE), "
                             f"MAX(ASN_DATA_AS_OF) FROM {TARGET}")[0]
    log(f"DONE {TARGET}: {n} lines, {po} POs, pending qty {q or 0:,.0f}, value {v or 0:,.0f}, "
        f"ASN data as of {asof}, live SAP {'Y' if sap_ok else 'N'}")
    if "--views" in sys.argv:
        for stmt in open(os.path.join(HERE, "asn_ge_pending_pulse_views.sql"), encoding="utf-8").read().split(";\n"):
            if stmt.strip() and not any(f"PULSE.{v} " in stmt for _, _, v, _ in HU_REPORTS):   # HU views: hu_step
                sf.cur.execute(stmt)
        log("PULSE views (re)created")
    hu_step(sf, sap_ok)


VND_F = ["EXT_HU", "PO_NO", "ARTICLE_NO", "EAN", "DESIGN", "QUANTITY", "CREATION_DATE", "CREATION_TIME", "CREATION_USER",
         "ASN_INB_NO", "BOX_NO", "BILL_NO"]


INTRANSIT_EXTRA = ("\n       ASN_AGE_BUCKET, DAYS_SINCE_ASN, HANDOVER_STATUS, HANDOVER_DATE, HANDOVER_DATE_D, DAYS_IN_TRANSIT, "
                   "TRANSIT_AGE_BUCKET, LR_NO, TRANSPORTER, VEHICLE_NO, PORTAL_GE_MARKED, TAT_DAYS, TAT_BASIS, "
                   "EXPECTED_GE_DATE, EXPECTED_GE_D, DAYS_OVER_TAT, GE_PLAN_STATUS,")
# report -> (line view, HU table, PULSE HU view, extra columns)
HU_REPORTS = [("V_WM_ASN_HANDOVER_PEND_DETAIL", "ASN_HANDOVER_HU", "V_WM_ASN_HANDOVER_PEND_HU", ""),
              ("V_WM_ASN_INTRANSIT_GE_PEND_DETAIL", "ASN_INTRANSIT_HU", "V_WM_ASN_INTRANSIT_GE_PEND_HU", INTRANSIT_EXTRA)]


def hu_step(sf, sap_ok):
    """ASN lines of both reports x vendor HU packing (SAP ZVND_HU, not in Snowflake) -> GOLD.ASN_HANDOVER_HU /
    GOLD.ASN_INTRANSIT_HU (26-10). One ZVND_HU pull for the POs of both reports."""
    if not sap_ok:
        log("SAP unreachable: HU tables not rebuilt (keep last HU state)")
        return
    pos = [r[0] for r in sf.q("SELECT DISTINCT PO_NO FROM V2RETAIL.PULSE.V_WM_ASN_GE_PENDING_DETAIL")]
    try:
        rows = h.pull_list("ZVND_HU", VND_F, "PO_NO", [p.zfill(10) for p in pos]) if pos else []
    except Exception as e:
        log(f"ZVND_HU pull failed, HU tables kept as is: {e!r}")
        return
    sf.load("T_VND_HU", VND_F, rows)
    try:   # major category budgeted pcs per HU (SAP ZHU_BOX, 376 rows) -> GOLD.ZHU_BOX; kept as is if the pull fails
        box = h.pull("ZHU_BOX", ["MAJ_CAT", "NO_OF_PCS"], "")
        sf.load("T_HU_BOX", ["MAJ_CAT", "NO_OF_PCS"], box)
        sf.cur.execute("CREATE OR REPLACE TABLE V2RETAIL.GOLD.ZHU_BOX COMMENT = 'SAP ZHU_BOX: budgeted pcs per HU by "
                       "major category (ASN HU reports)' AS SELECT UPPER(TRIM(MAJ_CAT)) MAJ_CAT, "
                       "MAX(TRY_TO_NUMBER(NO_OF_PCS)) NO_OF_PCS FROM T_HU_BOX GROUP BY 1")
        sf.cur.execute("GRANT SELECT ON TABLE V2RETAIL.GOLD.ZHU_BOX TO ROLE DATA_PLATFORM_ADMIN")
    except Exception as e:
        log(f"ZHU_BOX pull failed, GOLD.ZHU_BOX kept as is: {e!r}")
    sql = open(os.path.join(HERE, "asn_handover_hu.sql"), encoding="utf-8").read()
    views = open(os.path.join(HERE, "asn_ge_pending_pulse_views.sql"), encoding="utf-8").read().split(";\n")
    for src, tgt, view, extra in HU_REPORTS:
        tgt = f"V2RETAIL.GOLD.{tgt}"
        sf.cur.execute(sql.replace("{TARGET}", tgt).replace("{SRC}", f"V2RETAIL.PULSE.{src}")
                       .replace("{EXTRA}", extra).replace("{SAPOK}", "Y"))
        sf.cur.execute(f"GRANT SELECT ON TABLE {tgt} TO ROLE DATA_PLATFORM_ADMIN")
        for stmt in views:   # the PULSE HU view is SELECT * - recreate it after the table so new columns show
            if f"VIEW V2RETAIL.PULSE.{view} " in stmt or f"VIEW V2RETAIL.PULSE.{view} TO" in stmt:
                sf.cur.execute(stmt)
        n, po, hu, wh = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT PO_NO), COUNT(DISTINCT EXT_HU), "
                             f"COUNT(DISTINCT PO_WITH_HU) FROM {tgt}")[0]
        log(f"HU step: {tgt} {n} rows, {po} POs, {hu} HUs, {wh} POs with HU packing")
    log(f"HU step: ZVND_HU {len(rows)} rows for {len(pos)} POs")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
