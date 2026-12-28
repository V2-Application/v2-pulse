-- 28-Dec-2026 (Finance, Dhyanu; user: "Vendor STO Purchase Gaps 23.12.2026.xlsx make this and have this infront of the
-- sto gap report"). Finance's STO Purchase GAP Report: the STO invoices of 05-STO-PUR-INV-WISE-GST-INPUT where the
-- receiving site's goods receipt (MM) and its purchase invoice (FI, PI) differ, one row per STO invoice, TD and MTD as of
-- each day.
--   PI PENDING  MM posted, no PI yet (FI qty and value 0)
--   SHORT PI    PI posted for less than the MM value (MM - FI above 0)
--   SHORT GRC   PI posted for more than the MM value (MM - FI below 0, e.g. PI before the goods receipt)
-- Cut-off: a difference below Rs 10 is not a gap. Finance's 23-Dec file leaves Rs 0.47 / 2.76 / 2.77 unremarked and
-- remarks Rs 25.40 and 55.34 (inferred, not told).
-- Source: GOLD.MIS_GST_IN_STO (SP_REFRESH_GST_INPUT, VM job gst_input_gold.py 07:45 IST, SAP ZMM_STO_PURN_RFC), the same
-- rows as 05-STO-PUR-INV-WISE-GST-INPUT. Intra-state STOs are transfers (TRF-IN, no MM / FI), so they never show here.
-- Checked 28-Dec against finance's 23-Dec file: all 10,100 invoices match on MM / FI qty and value; the 19 remarked
-- invoices are the same, except 264010000230 (DX01 -> DH24), whose PI was posted on 24-Dec.
-- Run: python ..\fin-brs\run_sql.py fin_sto_pur_gap.sql (DHYANU_SVC / PROGRAMMER_DEV_ROLE). Statements end with ;;

create or replace view V2RETAIL.PULSE.V_FIN_STO_PUR_GAP copy grants as
with i as (
  select g.SNAP_DATE, g.SND_CD, g.INV_NO, g.RCV_CD,
         max(g.SND_NM) as SND_NM, max(g.SND_CITY) as SND_CITY, max(g.SND_STATE) as SND_STATE, max(g.SND_GST_NO) as SND_GST_NO,
         max(g.INV_DT) as INV_DT, max(g.STO_TYPE) as STO_TYPE,
         max(g.RCV_NM) as RCV_NM, max(g.LOC_TYP) as LOC_TYP, max(g.RCV_STATE) as RCV_STATE,
         max(g.LAST_GRC_DT) as LAST_GRC_DT, max(g.LAST_PI_DT) as LAST_PI_DT,
         sum(g.TD_MM_Q) as TD_MM_Q, sum(g.MTD_MM_Q) as MTD_MM_Q, sum(g.TD_MM_V) as TD_MM_V, sum(g.MTD_MM_V) as MTD_MM_V,
         sum(g.TD_FI_Q) as TD_FI_Q, sum(g.MTD_FI_Q) as MTD_FI_Q, sum(g.TD_FI_V) as TD_FI_V, sum(g.MTD_FI_V) as MTD_FI_V,
         sum(g.TD_TRF_Q) as TD_TRF_Q, sum(g.MTD_TRF_Q) as MTD_TRF_Q, sum(g.TD_TRF_V) as TD_TRF_V, sum(g.MTD_TRF_V) as MTD_TRF_V,
         sum(g.TD_DIFF_V) as TD_DIFF_V, sum(g.MTD_DIFF_V) as MTD_DIFF_V,
         sum(g.TD_IGST) as TD_IGST, sum(g.MTD_IGST) as MTD_IGST,
         sum(g.TD_CGST) as TD_CGST, sum(g.MTD_CGST) as MTD_CGST, sum(g.TD_SGST) as TD_SGST, sum(g.MTD_SGST) as MTD_SGST,
         sum(g.TD_TOT_TAX) as TD_TOT_TAX, sum(g.MTD_TOT_TAX) as MTD_TOT_TAX,
         sum(g.TD_INV_VAL) as TD_INV_VAL, sum(g.MTD_INV_VAL) as MTD_INV_VAL
  from V2RETAIL.GOLD.MIS_GST_IN_STO g
  group by g.SNAP_DATE, g.SND_CD, g.INV_NO, g.RCV_CD
)
select i.*,
       case when i.MTD_FI_Q = 0 and i.MTD_FI_V = 0 then 'PI PENDING'
            when i.MTD_DIFF_V > 0 then 'SHORT PI'
            else 'SHORT GRC' end as REMARKS,
       datediff(day, i.LAST_GRC_DT, i.SNAP_DATE) as PENDING_DAYS,
       (select to_char(max(LOADED_AT), 'DD-Mon-YYYY HH24:MI') || ' IST' from V2RETAIL.GOLD.GST_IN_STO_RAW) as LAST_REFRESHED
from i
where abs(i.MTD_DIFF_V) >= 10;;

grant select on view V2RETAIL.PULSE.V_FIN_STO_PUR_GAP to role PULSE_SVC_ROLE;;
