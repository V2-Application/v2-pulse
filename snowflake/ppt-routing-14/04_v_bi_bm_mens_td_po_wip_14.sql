-- MENS - TD PO WIP TRACKER (dataset bm_mens_td_po_wip) on the portal's 14-step routing (16-Dec-2026 piyush).
-- GOLD.SP_REFRESH_BM_TD_PO_WIP (ACCOUNTADMIN) writes STEP as '<stored no> <NAME>'. For PRES-/APP- pipeline rows this view shows the
-- portal's step number and name instead; its stored-range counters (S_*_N, GAP_PRST, STEP_LIMIT) are left on the stored numbers.
-- V2PD- rows and the OTB rows are unchanged. Replaces V_BI_BM_MENS_TD_PO_WIP (ACCOUNTADMIN, left as it was). Owner DATA_PLATFORM_ADMIN.
create or replace view V2RETAIL.PULSE.V_BI_BM_MENS_TD_PO_WIP_14
  comment = 'V2Pulse B&M > MENS > PLANNING: TD PO WIP TRACKER (OTB + PO pipeline), MENS division only. SELECT from GOLD.BM_TD_PO_WIP; STEP of PRES-/APP- pipeline rows on the buying portal 14-step routing (PULSE.PPT_ROUTING_*).'
as
select * replace (
  iff(ROW_TYPE = 'PIPELINE' and V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO) and try_to_number(left(STEP, 2)) is not null
        and V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(PPT_NO, try_to_number(left(STEP, 2))) is not null,
      lpad(V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(PPT_NO, try_to_number(left(STEP, 2)))::varchar, 2, '0') || ' '
        || upper(V2RETAIL.PULSE.PPT_ROUTING_STEP_NAME(PPT_NO, try_to_number(left(STEP, 2)))),
      STEP) as STEP)
from V2RETAIL.GOLD.BM_TD_PO_WIP
where DIV = 'MENS';
grant select on view V2RETAIL.PULSE.V_BI_BM_MENS_TD_PO_WIP_14 to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_BI_BM_MENS_TD_PO_WIP_14 to role PROGRAMMER_DEV_ROLE;
