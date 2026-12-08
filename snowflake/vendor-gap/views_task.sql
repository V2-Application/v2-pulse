create or replace view V2RETAIL.PULSE.V_GAP_VND_MJ
comment = 'V2Pulse Gap Reports > Vendor: vendor x major category per period (L12M..LM) and plant group, from SILVER.VND_GAP_VND_MJ (SP_VND_GAP_BUILD).'
as
select g.*,
       DEPEND_F + OVERCAP_F + NOCAP_F + LOWFILL_F + LATE_F + OVERDUE_F + COST_F + FRAG_F + NEW_F + DORMANT_F GAP_COUNT,
       nullif(array_to_string(array_construct_compact(
         iff(DEPEND_F = 1, 'Single-vendor dependency', null), iff(OVERCAP_F = 1, 'Over capacity', null),
         iff(NOCAP_F = 1, 'Capacity not on file', null), iff(LOWFILL_F = 1, 'Low fill rate', null),
         iff(LATE_F = 1, 'Late delivery', null), iff(OVERDUE_F = 1, 'Overdue open qty', null),
         iff(COST_F = 1, 'Cost above category', null), iff(FRAG_F = 1, 'Many small POs', null),
         iff(NEW_F = 1, 'New vendor, large order', null), iff(DORMANT_F = 1, 'Top vendor gone quiet', null)), ' · '), '') GAP_LIST,
       iff(TOP_F = 1, 'Top (80% of category value)', 'Tail') VND_TIER,
       (select to_varchar(convert_timezone('Asia/Kolkata', max(BUILT_AT)), 'YYYY-MM-DD HH24:MI') from V2RETAIL.SILVER.VND_GAP_BUILD_LOG) BUILT_AT_IST
from V2RETAIL.SILVER.VND_GAP_VND_MJ g;

create or replace view V2RETAIL.PULSE.V_GAP_VND_PR
comment = 'V2Pulse Gap Reports > Vendor: PR (GOLD.PRPO_OTB) vs vendor orders by delivery month, major category; one PR row + one row per vendor and plant group.'
as
select g.*,
       PR_OPEN_F + PR_OVER_F + NO_VENDOR_F + OVERCAP_F GAP_COUNT,
       nullif(array_to_string(array_construct_compact(
         iff(PR_OPEN_F = 1, 'PR not yet ordered', null), iff(PR_OVER_F = 1, 'Ordered beyond PR', null),
         iff(NO_VENDOR_F = 1, 'No vendor ordered yet', null), iff(OVERCAP_F = 1, 'Vendor over capacity this month', null),
         iff(CONC_F = 1, 'One vendor holds 50%+ of the month', null), iff(NOCAP_F = 1, 'Capacity not on file', null)), ' · '), '') GAP_LIST,
       (select to_varchar(convert_timezone('Asia/Kolkata', max(BUILT_AT)), 'YYYY-MM-DD HH24:MI') from V2RETAIL.SILVER.VND_GAP_BUILD_LOG) BUILT_AT_IST
from V2RETAIL.SILVER.VND_GAP_PR g;

grant select on view V2RETAIL.PULSE.V_GAP_VND_MJ to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_GAP_VND_PR to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.SILVER.TASK_VND_GAP_DAILY
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 15 9,15 * * * Asia/Kolkata'
  comment = 'V2Pulse Gap Reports > Vendor: SILVER.SP_VND_GAP_BUILD() (after the 14:30 PRPO_OTB refresh for the second run)'
as call V2RETAIL.SILVER.SP_VND_GAP_BUILD();
alter task V2RETAIL.SILVER.TASK_VND_GAP_DAILY resume;

call V2RETAIL.SILVER.SP_VND_GAP_BUILD();
select * from V2RETAIL.SILVER.VND_GAP_BUILD_LOG;
select ROW_KIND, count(*), sum(GAP_COUNT>0::int) from V2RETAIL.PULSE.V_GAP_VND_PR group by 1;
select PERIOD_CODE, count(*) rows_, count_if(GAP_COUNT>0) gap_rows from V2RETAIL.PULSE.V_GAP_VND_MJ where PLANT_GRP='All plants' group by 1;
