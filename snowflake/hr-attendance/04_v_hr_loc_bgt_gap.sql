-- V2RETAIL.PULSE.V_HR_LOC_BGT_GAP: "LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT", one row per location (11-Dec-2026, Pinku: the
-- Retail HR Excel "LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT-<date>.xlsb", sheet STORE, as a V2Pulse report in HR > ATTENDANCE).
--
-- V2Pulse: HR > ATTENDANCE > LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT - master hr-loc-bgt-gap shown as the Excel grid
-- hr-gap-bgt (pulse/modules/mis_hr_gap_explorers.py; folder entry deploy/add_hr_loc_bgt_gap.sql).
--
--   BGT EMP.     SUM(BGT) of PULSE.HR_SEAT_MASTER (the seat budget master) for the location; 0 when it has no seat rows.
--                Checked against the Excel of 08-Dec-2026: equal for 530 of the 532 locations in the master (DH24 1,458).
--   ACT ATTEND.  the Excel's heading; its numbers are the location's active HRMS employees (IsActive, not deleted) - the same
--                head count as ACT EMP. in the ABSENT / ACT EMP. VS. ACT ATTEND. reports (Excel 16,984; HRMS today 16,876).
--   DIFF.        BGT EMP. - ACT ATTEND. (the Excel's =E-F; below 0 = more staff than budget)
--   ATR / RCA    blank (typed by HR in the Excel)
-- No attendance rows are read, so the view is quick and V2Pulse reads it directly (no stored copy).
--
-- Run as DATA_PLATFORM_ADMIN, the whole file. Idempotent. Undo: drop view V2RETAIL.PULSE.V_HR_LOC_BGT_GAP;
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_LOC_BGT_GAP
  comment = 'V2Pulse: LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT (HR > ATTENDANCE), location-wise seat budget vs active HRMS employees. snowflake/hr-attendance/'
as
with emp as (select l."STCode" loc, max(l."LocationName") loc_nm, count(*) act
             from V2RETAIL.BRONZE.HRMS_EMP_MASTER e join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
             where e."IsActive" and not coalesce(e."IsDeleted", false) group by 1),
bgt as (select ST_CODE loc, max(LOCATION) loc_nm, sum(BGT) bgt from V2RETAIL.PULSE.HR_SEAT_MASTER group by 1),
l as (select coalesce(e.loc, b.loc) loc, coalesce(e.loc_nm, b.loc_nm) loc_nm, coalesce(b.bgt, 0) bgt, coalesce(e.act, 0) act
      from emp e full outer join bgt b on b.loc = e.loc)
select l.loc as LOC_CD, l.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(l.loc_nm) like '%HUB%' or upper(l.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  l.bgt as BGT_EMP, l.act as ACT_ATTEND, l.bgt - l.act as DIFF,
  null::varchar as ATR, null::varchar as RCA,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from l
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l.loc
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l.loc;

grant select on view V2RETAIL.PULSE.V_HR_LOC_BGT_GAP to role PULSE_SVC_ROLE;

-- Check: select count(*), sum(BGT_EMP), sum(ACT_ATTEND), sum(DIFF) from V2RETAIL.PULSE.V_HR_LOC_BGT_GAP;
