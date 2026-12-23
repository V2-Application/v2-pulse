-- 02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT: the 3 ledger tabs (finance 20-Dec file: VND-INV-CLEARED,
-- VND-INV-UNCLEARED-CRD., VND-INV-UNCLEARED-ADV), 2026-12-23 (user OK). Part 1 of 2: run as CRM_DEV_ROLE.
--   python sf_admin.py --user DHYANU_SVC --role CRM_DEV_ROLE --run snowflake_vnd_pur_02_src.sql
--
-- CRM_SILVER.GST_INPUT_REPORT is re-created every night by a CTAS (FinanceHUB refresh-gst-report-silver, 05:25 IST),
-- so a grant on the table itself is lost each night. This view is owned by CRM_DEV_ROLE (the table owner) and only
-- passes the rows through; PROGRAMMER_DEV_ROLE reads the view, and the view keeps working after every rebuild.
-- Nothing on the table changes. Columns are listed (not *) so a column change in the table shows up as an error here.
create or replace view V2RETAIL.CRM_SILVER.V_GST_INPUT_REPORT_FOR_PULSE copy grants as
  select VENDOR_CODE, VENDOR_NAME, VND_CITY, VND_STATE, VND_GST_NO, ST_CD, ST_NM, ST_STATE, BILL_NO, PI_DATE, POSTING_DATE,
         GRC_DATE, PI_NO, PAY_DATE, PAY_DOC, DOC_TYPE, CR_NOTE_DATE, CR_NOTE_NO, CR_NOTE_VAL, PO_NO, PO_DATE, PO_QTY,
         PO_VALUE, MM_GRC_QTY, MM_GRC_VAL, FI_PI_QTY, FI_PI_VAL, DIFF_VAL, DIFF_QTY, NET_PAY_AMT, DEDUCTION, IGST, CGST,
         SGST, ISD_CGST, ISD_SGST, ISD_IGST, TOT_TAX, TTL_INV, TAX_PCT, TDS, CREDIT_DAYS, REMARKS, STATUS
  from V2RETAIL.CRM_SILVER.GST_INPUT_REPORT;
grant select on view V2RETAIL.CRM_SILVER.V_GST_INPUT_REPORT_FOR_PULSE to role PROGRAMMER_DEV_ROLE;
