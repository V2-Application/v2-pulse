-- LOCAL STAFF BGV GAP REPORT - store rows only, candidate list as the main source.
-- Run as DATA_PLATFORM_ADMIN. Then point mst.master 'hr-local-staff-bgv-gap-report'
-- source_object at V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_GAP_STORES (same column names
-- as V_HR_LOCAL_STAFF_BGV_GAP_REPORT, so the master's column list stays as it is).
--
-- Rows    : one per store code that has at least one candidate in the HRMS Candidate List
--           (PULSE.HR_LOCAL_STAFF_BGV_RAW). Candidates without a store (NO STORE) and
--           non-store locations (DC / CENTRAL / HUB / HO in the seat master) are left out.
-- Hierarchy: GOLD.HR_HIER_STORE; name falls back to the candidate list's store name.
-- BGT/ACT : PULSE.HR_SEAT_MASTER (by e-code), 0 when the store has no seat rows.
-- Stages  : LP -> CM -> HR. CM counts only LP-approved candidates, HR only CM-approved
--           (as in the Excel, where LP approved = CM approved + rejected + pending).
--           Status ids 1 Approved, 2 Rejected, 4 Pending. HR_REJECTED is HR status 2,
--           labelled "Rejected" as in the Excel's HR block.
-- Ageing  : pending hours as of the snapshot, <=48 h = <=2 DAYS.
-- Refresh : follows HR_LOCAL_STAFF_BGV_RAW; daily once the candidate table is synced.

use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_GAP_STORES
  comment = 'LOCAL STAFF BGV GAP, store rows only. Main source PULSE.HR_LOCAL_STAFF_BGV_RAW (HRMS Candidate List); hierarchy GOLD.HR_HIER_STORE; BGT/ACT PULSE.HR_SEAT_MASTER. CM counts only LP-approved candidates, HR only CM-approved.'
as
with c as (
  select * from V2RETAIL.PULSE.HR_LOCAL_STAFF_BGV_RAW
  where nullif(trim(ST_CD), '') is not null
), seat as (
  select upper(trim(ST_CODE)) as ST_CD, max(LOC_TYPE) as LOC_TYPE, sum(BGT) as BGT, sum(ACT) as ACT
  from V2RETAIL.PULSE.HR_SEAT_MASTER group by 1
), agg as (
  select upper(trim(ST_CD)) as ST_CD, max(ST_NAME) as CAND_ST_NAME,
    count(*) as UPLOADED,
    count_if(LP_STATUS_ID = 1) as LP_APPROVED,
    count_if(LP_STATUS_ID = 2) as LP_REJECTED,
    count_if(LP_STATUS_ID = 4) as LP_PENDING,
    count_if(LP_STATUS_ID = 4 and coalesce(LP_AGEING_HRS, 0) <= 48) as LP_PEND_LE_2D,
    count_if(LP_STATUS_ID = 4 and LP_AGEING_HRS > 48) as LP_PEND_GT_2D,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 1) as CM_APPROVED,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 2) as CM_REJECTED,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 4) as CM_PENDING,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 4 and coalesce(CM_AGEING_HRS, 0) <= 48) as CM_PEND_LE_2D,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 4 and CM_AGEING_HRS > 48) as CM_PEND_GT_2D,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 1 and HR_STATUS_ID = 2) as HR_REJECTED,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 1 and HR_STATUS_ID = 4) as HR_PENDING,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 1 and HR_STATUS_ID = 4 and coalesce(HR_AGEING_HRS, 0) <= 48) as HR_PEND_LE_2D,
    count_if(LP_STATUS_ID = 1 and CM_STATUS_ID = 1 and HR_STATUS_ID = 4 and HR_AGEING_HRS > 48) as HR_PEND_GT_2D,
    max(LOADED_AT) as LOADED_AT
  from c group by 1
)
select
  coalesce(nullif(h.TERRITORY, ''), 'NOT MAPPED') as TERRITORY,
  coalesce(nullif(h.ZONE, ''), 'NOT MAPPED') as ZONE,
  'STORE' as ROW_TYPE,
  a.ST_CD,
  coalesce(h.ST_NM, a.CAND_ST_NAME) as ST_NAME,
  to_char(h.ST_OP_DT, 'Mon-YY') as OP_MONTH,
  h.ST_OP_DT as OP_DT,
  upper(h.STATE) as STATE,
  'STORE' as LOC_TYPE,
  h.AREA_SQFT as AREA,
  h.TERRITORY_HEAD as TERRITORY_NM,
  h.ZM_NM,
  h.CLUSTER,
  h.CM_NM,
  h.ST_STATUS,
  1 as STORES,
  coalesce(s.BGT, 0) as BGT,
  coalesce(s.ACT, 0) as ACT,
  a.UPLOADED,
  a.LP_APPROVED, a.LP_REJECTED, a.LP_PENDING, a.LP_PEND_LE_2D, a.LP_PEND_GT_2D,
  a.CM_APPROVED, a.CM_REJECTED, a.CM_PENDING, a.CM_PEND_LE_2D, a.CM_PEND_GT_2D,
  a.HR_REJECTED, a.HR_PENDING, a.HR_PEND_LE_2D, a.HR_PEND_GT_2D,
  a.LP_PENDING + a.CM_PENDING + a.HR_PENDING as TTL_PENDING,
  a.LP_PEND_GT_2D + a.CM_PEND_GT_2D + a.HR_PEND_GT_2D as TTL_PEND_GT_2D,
  to_char(a.LOADED_AT, 'DD-Mon-YYYY HH24:MI') || ' IST' as DATA_AS_OF,
  '1|' || iff(h.TERRITORY is null, 'ZZ', h.TERRITORY) || '|' || coalesce(h.ZONE, 'ZZ') || '|1|' || a.ST_CD as SORT_KEY
from agg a
left join seat s on s.ST_CD = a.ST_CD
left join V2RETAIL.GOLD.HR_HIER_STORE h on h.ST_CD = a.ST_CD
where coalesce(s.LOC_TYPE, 'STORE') = 'STORE';

grant select on view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_GAP_STORES to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_GAP_STORES to role PROGRAMMER_DEV_ROLE;
