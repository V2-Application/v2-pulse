"""(Re)create the GOLD views for the HU swap report (V2Pulse portal: Reports > Warehouse & DC).

  V2RETAIL.GOLD.V_HU_SWAP_DETAIL   one row per swapped HU (= Excel sheet HU-SWAP-DETAIL)
  V2RETAIL.GOLD.V_HU_SWAP_SUMMARY  swap date / RDC / swap status / new DO status counts (no HU detail)
  V2RETAIL.PULSE.V_WM_HU_SWAP_DETAIL / _SUMMARY  pass-through copies the portal (PULSE_SVC_ROLE) reads

Built on hu_swap.sql (BRONZE.ZWM_HU_SWAP + LIKP/EKBE/T001W) plus two lookups that build_hu_swap_report.py
refreshes from live SAP on every run:
  GOLD.HU_SWAP_SAP_HU  new HU in VEKP/VEPO; rows with a DROP_REASON (deleted HU) are hidden by the view
               + for swaps not received on NEW_DO: LOADED_DO (NEW_DO, VEKP or ZWM_HU_PGI delivery that was PGI'd) and its live LIKP/EKBE status
HUs swapped after the last builder run have no lookup row yet and show the Snowflake status.
Usage: python create_gold_views.py
"""
import os
import re

from build_hu_swap_report import GOLD_HU, GOLD_ROLE, HERE, connect

DETAIL = "V2RETAIL.GOLD.V_HU_SWAP_DETAIL"
SUMMARY = "V2RETAIL.GOLD.V_HU_SWAP_SUMMARY"
# V2Pulse portal (PULSE_SVC_ROLE) only reads the PULSE schema: thin pass-through views registered as masters
PULSE = {DETAIL: "V2RETAIL.PULSE.V_WM_HU_SWAP_DETAIL", SUMMARY: "V2RETAIL.PULSE.V_WM_HU_SWAP_SUMMARY"}


def main():
    sql = open(os.path.join(HERE, "hu_swap.sql")).read()
    sql = re.sub(r"\nORDER BY [^\n]*\s*$", "\n", sql.rstrip())          # views carry no ORDER BY
    detail = f"""CREATE OR REPLACE VIEW {DETAIL}
COMMENT = 'HU swap report, HU wise (SAP ZWM_HU_SWAP). New HUs deleted in SAP are excluded; new DO status re-checked in live SAP by build_hu_swap_report.py (lookup {GOLD_HU}: deleted HUs, delivery actually loaded on + its live status).'
AS
SELECT b.SWAP_DATE, TO_VARCHAR(b.SWAP_TIME, 'HH24:MI:SS') AS SWAP_TIME,   -- text: portal cannot serialise TIME
       b.SWAP_BY, b.RDC,
       DECODE(b.RDC, 'DH24', 'FRK', 'DW01', 'KOL', b.RDC)                AS RDC_NAME,
       b.OLD_HU, b.OLD_HU_QTY, b.NEW_HU, b.NEW_HU_QTY,
       h.NEW_HU_SAP_STATUS,
       b.EXT_HU_LABEL, b.OLD_DEST, b.OLD_DEST_NAME, b.NEW_DEST, b.NEW_DEST_NAME, b.VIA_HUB, b.VIA_HUB_NAME,
       b.DEST_CHANGE, b.OLD_STO, b.OLD_DO, b.OLD_HU_UNASSIGN, b.OLD_HU_DEL, b.OLD_TO_REV,
       b.NEW_STO, b.NEW_DO,
       COALESCE(h.LOADED_DO, b.NEW_DO)                                   AS LOADED_DO,   -- delivery the HU actually moved on
       b.NEW_TO, b.NEW_HU_ASSIGN, b.SWAP_STATUS,
       IFF(h.LIVE_DO_STATUS IS NOT NULL, h.RECV_PLANT, b.NEW_DO_RECV_PLANT)                          AS NEW_DO_RECV_PLANT,
       COALESCE(h.LIVE_DO_STATUS, b.NEW_DO_STATUS)                                                   AS NEW_DO_STATUS,
       IFF(h.LIVE_DO_STATUS IS NOT NULL, TRY_TO_DATE(h.PGI_DATE, 'YYYYMMDD'), b.NEW_DO_PGI_DATE)     AS NEW_DO_PGI_DATE,
       IFF(h.LIVE_DO_STATUS IS NOT NULL, TRY_TO_DATE(h.GRN_DATE, 'YYYYMMDD'), b.NEW_DO_GRN_DATE)     AS NEW_DO_GRN_DATE,
       b.DAYS_SINCE_SWAP,
       h.CHECKED_AT                                                      AS SAP_CHECKED_AT
FROM (
{sql}
) b
LEFT JOIN {GOLD_HU} h ON h.NEW_HU = b.NEW_HU
WHERE h.DROP_REASON IS NULL"""
    summary = f"""CREATE OR REPLACE VIEW {SUMMARY}
COMMENT = 'HU swap summary by swap date / RDC / swap status / new DO status. Source: {DETAIL}'
AS
SELECT SWAP_DATE, RDC, RDC_NAME, SWAP_STATUS, NEW_DO_STATUS,
       COUNT(*)                                              AS HU_SWAPPED,
       SUM(NEW_HU_QTY)                                       AS QTY,
       COUNT_IF(SWAP_STATUS <> 'SWAP COMPLETE')              AS SWAP_INCOMPLETE,
       COUNT_IF(NEW_DO_STATUS = 'NEW DO DELETED IN SAP')     AS NEW_DO_DELETED,
       COUNT_IF(NEW_DO_STATUS = 'PGI PENDING')               AS NEW_DO_PGI_PENDING,
       COUNT_IF(NEW_DO_STATUS = 'PGI DONE - IN TRANSIT')     AS NEW_DO_IN_TRANSIT,
       COUNT_IF(NEW_DO_STATUS = 'RECEIVED')                  AS NEW_DO_RECEIVED
FROM {DETAIL}
GROUP BY SWAP_DATE, RDC, RDC_NAME, SWAP_STATUS, NEW_DO_STATUS"""
    cur = connect().cursor()
    cur.execute(f"USE ROLE {GOLD_ROLE}")
    for name, ddl in ((DETAIL, detail), (SUMMARY, summary)):
        cur.execute(ddl)
        cur.execute(f"GRANT SELECT ON VIEW {name} TO ROLE DATA_PLATFORM_ADMIN")
        print("created", name)
        cur.execute(f"CREATE OR REPLACE VIEW {PULSE[name]} COMMENT = 'V2Pulse: Warehouse & DC > HU swap. Source: {name}' "
                    f"AS SELECT * FROM {name}")
        cur.execute(f"GRANT SELECT ON VIEW {PULSE[name]} TO ROLE PULSE_SVC_ROLE")
        print("created", PULSE[name], "(SELECT to PULSE_SVC_ROLE)")


if __name__ == "__main__":
    main()
