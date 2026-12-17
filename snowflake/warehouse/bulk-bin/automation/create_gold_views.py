"""(Re)create the GOLD views for the RDC bulk-bin report.

  V2RETAIL.GOLD.V_RDC_BULK_BIN_MVMT         detail: bin x pallet x HU x article (= Excel sheet BULK BIN-HU-ART-WISE)
  V2RETAIL.GOLD.V_RDC_BULK_BIN_SUMMARY      RDC / LOB / TYP / BIN TYPE / CONTENT / HU STATUS  (= BULK-SUMMARY)
  V2RETAIL.GOLD.V_RDC_BULK_BIN_SUMMARY_DIV  same + DIV / MAJ CAT                              (= BULK-SUMMARY-DIV)

The views read two lookup tables that build_bulk_bin_report.py refreshes from live SAP on every (non --sf) run:
  GOLD.BULK_BIN_SAP_EXREF   external box label -> SAP HU (ZWM_EXREF, not replicated to Snowflake)
  GOLD.BULK_BIN_SAP_VIA_HUB hub -> store leg per HU (ZWM_VIA_HUB; Snowflake copies lack STORE_* fields)
Usage: python create_gold_views.py
"""
import os
import re

from build_bulk_bin_report import GOLD_ROLE, HERE, connect

DETAIL = "V2RETAIL.GOLD.V_RDC_BULK_BIN_MVMT"
EXTMAP = ("(SELECT EXT_HU, SAP_HU FROM V2RETAIL.GOLD.BULK_BIN_SAP_EXREF UNION "   # single line: also lands in a -- comment
          "SELECT EXIDV, SAP_HU FROM V2RETAIL.BRONZE.ZWM_EXREF WHERE NULLIF(SAP_HU, '') IS NOT NULL)")
VIAHUB = "V2RETAIL.GOLD.BULK_BIN_SAP_VIA_HUB"

SUMMARY = """
CREATE OR REPLACE VIEW {name}
COMMENT = 'RDC bulk-bin summary without article/bin/pallet/HU detail (counts of those + qty totals). Source: {detail}'
AS
SELECT RDC_CD, LOB, LGTYP AS TYP, BIN_TYPE, CONTENT, CURRENT_HU_STATUS{extra_cols},
       COUNT(DISTINCT LGTYP || '|' || LGPLA)                               AS NO_OF_BINS,
       COUNT(DISTINCT IFF(BIN_STATUS = 'Full', LGTYP || '|' || LGPLA, NULL)) AS FULL_BINS,
       COUNT(DISTINCT IFF(SRC IN ('HU', 'PAL'), NULLIF(PLT, ''), NULL))    AS NO_OF_PALLETS,
       COUNT(DISTINCT HU_NO)                                               AS NO_OF_HUS,
       COUNT(DISTINCT ART_NO)                                              AS NO_OF_ARTICLES,
       SUM(OP_QTY) AS OP_STK_QTY, SUM(CL_QTY) AS CL_STK_QTY, SUM(CL_VAL) AS CL_STK_VAL,
       SUM(TD_IN) AS TD_IN, SUM(TD_OUT) AS TD_OUT, SUM(MTD_IN) AS MTD_IN, SUM(MTD_OUT) AS MTD_OUT,
       SUM(PEND_QTY) AS PICK_PEND_QTY, SUM(HU_QTY) AS HU_QTY,
       MAX(CL_DATE) AS CL_DATE
FROM {detail}
GROUP BY RDC_CD, LOB, LGTYP, BIN_TYPE, CONTENT, CURRENT_HU_STATUS{extra_cols}
"""


def main():
    sql = open(os.path.join(HERE, "bulk_bin_mvmt.sql")).read()
    sql = re.sub(r"\nORDER BY [^\n]*\s*$", "\n", sql.rstrip())          # views carry no ORDER BY
    sql = sql.replace("@@EXTMAP@@", EXTMAP).replace("@@VIAHUB@@", VIAHUB)
    detail = f"""CREATE OR REPLACE VIEW {DETAIL}
COMMENT = 'RDC bulk-bin movement (DH24+DW01): bins with LAGP picking area BLK/BLF, WM stock + HUs on pallets with current HU status. Lookups refreshed by build_bulk_bin_report.py'
AS
SELECT d.*,
       CASE d.SRC WHEN 'HU' THEN 'HU ON PALLET' WHEN 'PAL' THEN 'PALLET (NO HU)' ELSE 'WM STOCK' END AS CONTENT,
       COALESCE(d.HU_STATUS, IFF(d.SRC = 'WM', '-', ''))                                          AS CURRENT_HU_STATUS
FROM (
{sql}
) d"""
    cur = connect().cursor()
    cur.execute(f"USE ROLE {GOLD_ROLE}")          # only this role may create in GOLD
    cur.execute(detail)
    print("created", DETAIL)
    names = [DETAIL]
    for name, extra in (("V2RETAIL.GOLD.V_RDC_BULK_BIN_SUMMARY", ""),
                        ("V2RETAIL.GOLD.V_RDC_BULK_BIN_SUMMARY_DIV", ", DIV, MAJ_CAT")):
        cur.execute(SUMMARY.format(name=name, detail=DETAIL, extra_cols=extra))
        print("created", name)
        names.append(name)
    for obj in names + ["V2RETAIL.GOLD.BULK_BIN_SAP_EXREF", "V2RETAIL.GOLD.BULK_BIN_SAP_VIA_HUB"]:
        cur.execute(f"GRANT SELECT ON {obj} TO ROLE DATA_PLATFORM_ADMIN")
    print("granted SELECT to DATA_PLATFORM_ADMIN")


if __name__ == "__main__":
    main()
