-- LOCAL STAFF BGV views on the daily HRMS sync (14-Dec-2026, V64150: "all reports should use the new candidate list table data").
-- Run as DATA_PLATFORM_ADMIN.
--
-- Before: V_HR_LOCAL_STAFF_BGV_STORE (and V_HR_LOCAL_STAFF_BGV_GAP_REPORT on top of it, the source of the flat master
--         hr-local-staff-bgv-gap-report) read PULSE.HR_LOCAL_STAFF_BGV_RAW, a one-time pull of the HRMS Candidate List
--         (10-Dec-2026 13:47). They were the last Snowflake objects reading it.
-- Now   : PULSE.V_HR_LOCAL_STAFF_BGV_CAND rebuilds that Candidate List, same columns, from the synced tables
--         BRONZE.HRMS_CANDIDATE + HRMS_CANDIDATE_APPROVAL (daily, from 14-Dec-2026) + HRMS_LOCATION_MASTER /
--         HRMS_DESIGNATION_MASTER, and the store view reads it. V_HR_LOCAL_STAFF_BGV_GAP_REPORT needs no change.
--         Checked against the 10-Dec pull: all its candidates are there; store code matches 6,908 of 6,912; statuses ~98%
--         (the rest moved on since 10-Dec); upload time = the approval row's CreatedOn.
--   Rows     the Candidate List screen's set: candidates still in approval - not approved at all three of LP (audit),
--            cluster manager and HR. Job applicants (IsApplicant, no store) and deleted rows are left out.
--   Status   1 Approved, 2 Rejected, 4 Pending (StatusId; AuditApprovalStatus = LP, ClusterManagerApprovalStatus = CM,
--            HRApprovalStatus = HR).
--   Ageing   hours pending up to the last successful sync, as the pull did: LP from the upload, CM from LP approval,
--            HR from CM approval.
--   LOADED_AT the last successful sync of HRMS_CANDIDATE_APPROVAL (BRONZE.HRMS_SYNC_LOG), shown as DATA AS OF.
-- The V2Pulse tree /mis/hr-local-bgv (pulse/modules/mis_hr_local_bgv_explorer.py) reads the BRONZE tables directly; this keeps
-- the views (and anything else reading them) on the same data. HR_LOCAL_STAFF_BGV_RAW is kept as it is, unused after this.

use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_CAND
  comment = 'HRMS Candidate List (candidates still in LP / CM / HR approval), same columns as PULSE.HR_LOCAL_STAFF_BGV_RAW, from the daily HRMS sync: BRONZE.HRMS_CANDIDATE + HRMS_CANDIDATE_APPROVAL + HRMS_LOCATION_MASTER / HRMS_DESIGNATION_MASTER. Status ids 1 Approved, 2 Rejected, 4 Pending. AGEING_HRS = hours pending up to LOADED_AT (last successful sync). No name / mobile / email / DOB.'
as
with sync as (
  select max(LOG_TS) as LOADED_AT
  from V2RETAIL.BRONZE.HRMS_SYNC_LOG
  where TARGET_TABLE = 'HRMS_CANDIDATE_APPROVAL' and STATUS = 'SUCCESS'
)
select
  k."Id"                                       as CANDIDATE_ID,
  k."DESIGNATION"                              as DESIGNATION_ID,
  coalesce(d."DesignationName", 'NA')          as DESIGNATION,
  k."DEPARTMENT"                               as DEPARTMENT,
  nullif(upper(trim(l."STCode")), '')          as ST_CD,
  l."LocationName"                             as ST_NAME,
  k."StatusId"                                 as STATUS_ID,
  a."AuditApprovalStatus"                      as LP_STATUS_ID,
  a."ClusterManagerApprovalStatus"             as CM_STATUS_ID,
  a."HRApprovalStatus"                         as HR_STATUS_ID,
  a."CreatedOn"                                as DOC_UPLOADED_ON,
  a."AuditApprovedOn"                          as LP_APPROVED_ON,
  a."ClusterManagerApprovedOn"                 as CM_APPROVED_ON,
  a."HRApprovedOn"                             as HR_APPROVED_ON,
  iff(a."AuditApprovalStatus" = 4, datediff('second', a."CreatedOn", s.LOADED_AT) / 3600, null)                as LP_AGEING_HRS,
  iff(a."ClusterManagerApprovalStatus" = 4, datediff('second', a."AuditApprovedOn", s.LOADED_AT) / 3600, null)   as CM_AGEING_HRS,
  iff(a."HRApprovalStatus" = 4, datediff('second', a."ClusterManagerApprovedOn", s.LOADED_AT) / 3600, null)     as HR_AGEING_HRS,
  null::text                                   as LP_REVIEWER_NAME,
  a."AuditReviewedBy"                          as LP_REVIEWER_ECODE,
  null::text                                   as CM_REVIEWER_NAME,
  a."ClusterManagerReviewBy"                   as CM_REVIEWER_ECODE,
  null::text                                   as HR_REVIEWER_NAME,
  a."HRReviewedBy"                             as HR_REVIEWER_ECODE,
  k."ReportHeadEcode"                          as REPORT_HEAD_ECODE,
  s.LOADED_AT                                  as LOADED_AT
from V2RETAIL.BRONZE.HRMS_CANDIDATE k
join V2RETAIL.BRONZE.HRMS_CANDIDATE_APPROVAL a on a."CandidateId" = k."Id"
left join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = try_to_number(k."LOCATION")
left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER d on d."DesignationId" = try_to_number(k."DESIGNATION")
cross join sync s
where coalesce(k."IsApplicant", false) = false
  and coalesce(k."IsDeleted", false) = false
  and not (a."AuditApprovalStatus" = 1 and a."ClusterManagerApprovalStatus" = 1 and a."HRApprovalStatus" = 1);

grant select on view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_CAND to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_CAND to role PROGRAMMER_DEV_ROLE;

-- The store view as it was, with HR_LOCAL_STAFF_BGV_RAW -> V_HR_LOCAL_STAFF_BGV_CAND (both places). Same columns, so
-- V_HR_LOCAL_STAFF_BGV_GAP_REPORT and the V2Pulse master need no change.
create or replace view V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_STORE(
  ST_CD, ST_NAME, OP_MONTH, OP_DT, STATE, LOC_TYPE, AREA, TERRITORY, TERRITORY_NM, ZONE, ZM_NM, CLUSTER, CM_NM, ST_STATUS,
  BGT, ACT, UPLOADED,
  LP_APPROVED, LP_REJECTED, LP_PENDING, LP_PEND_LE_2D, LP_PEND_GT_2D,
  CM_APPROVED, CM_REJECTED, CM_PENDING, CM_PEND_LE_2D, CM_PEND_GT_2D,
  HR_REJECTED, HR_PENDING, HR_PEND_LE_2D, HR_PEND_GT_2D,
  TTL_PENDING, TTL_PEND_GT_2D, DATA_AS_OF
) comment = 'LOCAL STAFF BGV (joining approval) gap, one row per location. Source: PULSE.V_HR_LOCAL_STAFF_BGV_CAND (HRMS Candidate List, daily HRMS sync) + PULSE.HR_SEAT_MASTER (BGT/ACT) + GOLD.HR_HIER_STORE. LP = LP/audit approval, CM = cluster manager approval (pending counted only after LP approved), HR = HR approval (pending counted only after CM approved). Ageing buckets on pending hours up to the last sync: <=2 DAYS = <=48 h.'
as
with c as (
  select coalesce(ST_CD,'NO STORE') as ST_CD, *  exclude (ST_CD) from V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_CAND
), seat as (
  select ST_CODE, max(LOC_TYPE) as LOC_TYPE, max(LOCATION) as LOCATION, max(STATE) as STATE, sum(BGT) as BGT, sum(ACT) as ACT
  from V2RETAIL.PULSE.HR_SEAT_MASTER group by 1
), agg as (
  select ST_CD, max(ST_NAME) as CAND_ST_NAME,
    count(*) as UPLOADED,
    count_if(LP_STATUS_ID=1) as LP_APPROVED, count_if(LP_STATUS_ID=2) as LP_REJECTED, count_if(LP_STATUS_ID=4) as LP_PENDING,
    count_if(LP_STATUS_ID=4 and coalesce(LP_AGEING_HRS,0)<=48) as LP_PEND_LE_2D, count_if(LP_STATUS_ID=4 and LP_AGEING_HRS>48) as LP_PEND_GT_2D,
    count_if(CM_STATUS_ID=1) as CM_APPROVED, count_if(CM_STATUS_ID=2) as CM_REJECTED, count_if(CM_STATUS_ID=4 and LP_STATUS_ID=1) as CM_PENDING,
    count_if(CM_STATUS_ID=4 and LP_STATUS_ID=1 and coalesce(CM_AGEING_HRS,0)<=48) as CM_PEND_LE_2D, count_if(CM_STATUS_ID=4 and LP_STATUS_ID=1 and CM_AGEING_HRS>48) as CM_PEND_GT_2D,
    count_if(HR_STATUS_ID=2) as HR_REJECTED, count_if(HR_STATUS_ID=4 and CM_STATUS_ID=1) as HR_PENDING,
    count_if(HR_STATUS_ID=4 and CM_STATUS_ID=1 and coalesce(HR_AGEING_HRS,0)<=48) as HR_PEND_LE_2D, count_if(HR_STATUS_ID=4 and CM_STATUS_ID=1 and HR_AGEING_HRS>48) as HR_PEND_GT_2D,
    max(LOADED_AT) as LOADED_AT
  from c group by 1
), loc as (
  select ST_CODE as ST_CD from seat where LOC_TYPE='STORE'
  union select ST_CD from agg
)
select l.ST_CD,
  coalesce(h.ST_NM, s.LOCATION, a.CAND_ST_NAME, iff(l.ST_CD='NO STORE','STORE NOT MAPPED IN HRMS',null)) as ST_NAME,
  to_char(h.ST_OP_DT,'Mon-YY') as OP_MONTH, h.ST_OP_DT as OP_DT,
  coalesce(h.STATE, s.STATE) as STATE,
  coalesce(s.LOC_TYPE, iff(l.ST_CD='NO STORE','NO STORE','OTHER')) as LOC_TYPE,
  h.AREA_SQFT as AREA, coalesce(nullif(h.TERRITORY,''),'NOT MAPPED') as TERRITORY, h.TERRITORY_HEAD as TERRITORY_NM, coalesce(nullif(h.ZONE,''),'NOT MAPPED') as ZONE, h.ZM_NM, h.CLUSTER, h.CM_NM, h.ST_STATUS,
  coalesce(s.BGT,0) as BGT, coalesce(s.ACT,0) as ACT,
  coalesce(a.UPLOADED,0) as UPLOADED,
  coalesce(a.LP_APPROVED,0) as LP_APPROVED, coalesce(a.LP_REJECTED,0) as LP_REJECTED, coalesce(a.LP_PENDING,0) as LP_PENDING,
  coalesce(a.LP_PEND_LE_2D,0) as LP_PEND_LE_2D, coalesce(a.LP_PEND_GT_2D,0) as LP_PEND_GT_2D,
  coalesce(a.CM_APPROVED,0) as CM_APPROVED, coalesce(a.CM_REJECTED,0) as CM_REJECTED, coalesce(a.CM_PENDING,0) as CM_PENDING,
  coalesce(a.CM_PEND_LE_2D,0) as CM_PEND_LE_2D, coalesce(a.CM_PEND_GT_2D,0) as CM_PEND_GT_2D,
  coalesce(a.HR_REJECTED,0) as HR_REJECTED, coalesce(a.HR_PENDING,0) as HR_PENDING,
  coalesce(a.HR_PEND_LE_2D,0) as HR_PEND_LE_2D, coalesce(a.HR_PEND_GT_2D,0) as HR_PEND_GT_2D,
  coalesce(a.LP_PENDING,0)+coalesce(a.CM_PENDING,0)+coalesce(a.HR_PENDING,0) as TTL_PENDING,
  coalesce(a.LP_PEND_GT_2D,0)+coalesce(a.CM_PEND_GT_2D,0)+coalesce(a.HR_PEND_GT_2D,0) as TTL_PEND_GT_2D,
  (select to_char(max(LOADED_AT),'DD-Mon-YYYY HH24:MI')||' IST' from V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_CAND) as DATA_AS_OF
from loc l
left join seat s on s.ST_CODE=l.ST_CD
left join agg a on a.ST_CD=l.ST_CD
left join V2RETAIL.GOLD.HR_HIER_STORE h on h.ST_CD=l.ST_CD;
