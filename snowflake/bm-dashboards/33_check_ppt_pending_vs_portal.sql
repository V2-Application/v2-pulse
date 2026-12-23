-- B&M DASHBOARD PPT check (read only, no change). Run before and after 33_v_bi_bm_dashboard_ppt_app.sql.

-- 1) Dashboard totals for the latest report date (before fix: 66 / 5; after fix: 90 / 10 on the 17-Dec copy)
select sum(PPT_V_PENDING) pending_ppt, sum(PPT_V_HOLD) on_hold_ppt,
       sum(PPT_PEND_GT3) pend_gt3, sum(PPT_PEND_GT7) pend_gt7, sum(PPT_PEND_GT30) pend_gt30
from V2RETAIL.PULSE.V_BI_BM_DASHBOARD
where REPORT_DATE = (select max(REPORT_DATE) from V2RETAIL.PULSE.V_BI_BM_DASHBOARD);

-- 2) Pending vendor PPTs in the daily copy, PRES vs APP (same rule as the dashboard)
select split_part(PPT_NO, '-', 1) ppt_type, count(*) pending
from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING
where SNAPSHOT_DATE = (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING)
  and (PPT_NO ilike 'PRES%' or PPT_NO ilike 'APP%')
  and trim(coalesce(PO_NUMBER, '')) = ''
  and lower(coalesce(SRM_STATUS, '')) not in ('rejected', 'hold', 'on_hold', 'closed', 'closed_no_po')
group by 1 order by 1;

-- 3) APP PPTs pending (the ones V2Pulse missed before the fix)
select PPT_NO, to_char(convert_timezone('Asia/Kolkata', CREATED_AT), 'DD-Mon-YY') received,
       VENDOR_NAME, DIVISION, SUBDIVISION, MAJOR_CATEGORY,
       CURRENT_PENDING_STEP_NO || ' ' || CURRENT_PENDING_STEP_NAME pending_step
from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING
where SNAPSHOT_DATE = (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING)
  and PPT_NO ilike 'APP%'
  and trim(coalesce(PO_NUMBER, '')) = ''
  and lower(coalesce(SRM_STATUS, '')) not in ('rejected', 'hold', 'on_hold', 'closed', 'closed_no_po')
order by PPT_NO desc;

-- 4) On-hold vendor PPTs (portal shows 10)
select split_part(REF_NO, '-', 1) ppt_type, count(*) on_hold
from V2RETAIL.BRONZE.SRM_PRESENTATIONS
where SNAPSHOT_DATE = (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_PRESENTATIONS)
  and (REF_NO ilike 'PRES%' or REF_NO ilike 'APP%')
  and lower(coalesce(STATUS, '')) in ('hold', 'on_hold')
  and trim(coalesce(PO_NUMBER, '')) = ''
group by 1 order by 1;
