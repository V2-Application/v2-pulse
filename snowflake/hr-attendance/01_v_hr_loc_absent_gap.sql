-- V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP: "LOC._ABSENT TD/MTD GAP REPORT", one row per location (11-Dec-2026, Pinku: the Retail HR
-- Excel "LOC._ABSENT TD MTD GAP REPORT-<date>.xlsb", sheet LOC. WISE, as a V2Pulse report in HR > ATTENDANCE).
--
-- V2Pulse: HR > ATTENDANCE > LOC._ABSENT TD/MTD GAP REPORT, the MIS Excel grid /mis/hr-gap?rpt=hr-gap-absent
-- (pulse/modules/mis_hr_gap_explorers.py; folder entry deploy/add_hr_loc_absent_gap.sql).
--
-- Same rules as V_HR_LOC_MIS_PUNCH_GAP (the LOC._MIS PUNCH TD/MTD GAP REPORT beside it), with HRMS status 'Absent':
--   REPORT DATE  current_date - 1 in the Snowflake session's clock (as the MIS PUNCH report, so both show the same day);
--                MTD FROM = the 26th that starts the attendance month
--   ACT EMP.     active HRMS employees (IsActive, not deleted) whose location is the row's location
--   TD           those employees' 'Absent' days on REPORT DATE (attendance location)
--   DIFF         ACT EMP. - TD (as the Excel's =E-F)
--   MTD          'Absent' days from MTD FROM to REPORT DATE
--   ATR / RCA / HR REMARKS  blank (typed by HR in the Excel)
-- Checked against the Excel of 08-Dec-2026 (report date set to 08-Dec): TD equal for every location sampled (DB03 7, DB05 6,
-- U139 9, VWW01 33); MTD equal for stores (U139 89, VWW01 346); totals 16,876 / 4,433 / 42,270 vs the Excel's
-- 16,973 / 4,384 / 37,398 - employees joined / left and attendance regularised in HRMS since the Excel was made.
--
-- Run as DATA_PLATFORM_ADMIN. Idempotent (create or replace).
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP
  comment = 'V2Pulse: LOC._ABSENT TD/MTD GAP REPORT (HR > ATTENDANCE), location-wise absent TD / MTD from HRMS. snowflake/hr-attendance/'
as
with p as (select current_date - 1 as rd,
                  iff(day(current_date - 1) >= 26, date_from_parts(year(current_date - 1), month(current_date - 1), 26),
                      dateadd(month, -1, date_from_parts(year(current_date - 1), month(current_date - 1), 26))) as ms),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        where e."IsActive" and not coalesce(e."IsDeleted", false)),
ab as (select a."STCode" loc, count_if(a."AttendanceDate" = p.rd) td, count(*) mtd
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p
       join (select distinct ec from emp) e on e.ec = a."ECode"
       where a."Status" = 'Absent' and a."AttendanceDate" between p.ms and p.rd group by 1),
loc as (select loc, max(loc_nm) loc_nm, count(*) act from emp group by 1)
select p.rd as REPORT_DATE, p.ms as MTD_FROM, l.loc as LOC_CD, l.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(l.loc_nm) like '%HUB%' or upper(l.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  l.act as ACT_EMP, coalesce(x.td, 0) as TD, l.act - coalesce(x.td, 0) as DIFF, coalesce(x.mtd, 0) as MTD,
  round(coalesce(x.td, 0) * 100 / nullif(l.act, 0), 1) as TD_PCT,
  null::varchar as ATR, null::varchar as RCA, null::varchar as HR_REMARKS,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from loc l cross join p
left join ab x on x.loc = l.loc
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l.loc
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l.loc;

grant select on view V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP to role PULSE_SVC_ROLE;
