create or replace view V2RETAIL.PULSE.V_HR_SEP_LPUNCH_VS_SEP_GAP
comment='6.1.3 LAST PUNCH VS. SEPERATION HIGH AGEING GAP: V-code employees separated (inactive in HRMS) in FY 2026-27 (separation date = date of leaving, else inactivated-on, from 01-Apr-2026) whose separation date is later than their last valid punch (BRONZE.HRMS_ATTENDANCE ValidPunchCount > 0), even by 1 day (user rule). LPUNCH_VS_SEP_AGEING = separation date - last punch date (days). All separation types. Base PULSE.V_HR_SEPARATION_FULL. STATS OLD/NEW, ATR, HR REMARKS blank (not in Snowflake; LOC_STATUS = ACT/INACT from HR_ONE_LINER_LOC_MAP). 16-Dec-2026.'
as
with sd as (select "SubDepartmentId" id, any_value("SubDepartmentName") nm from V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT group by 1),
m as (select "Ecode", "SubDepartmentId1" from V2RETAIL.BRONZE.HRMS_EMP_MASTER qualify row_number() over (partition by "Ecode" order by "UpdatedOn" desc nulls last) = 1)
select f.LOC_CD, f.LOCATION as LOC_NM, coalesce(lm.LOC_TYPE, f.LOC_TYPE) as LOC_TYPE, cast(null as varchar) as STATS_OLD_NEW, lm.LOC_STATUS,
       f.E_CODE as EMP_CODE, f.NAME as EMP_NM, f.JOINING_DATE as DOJ, f.LEAVING_DATE as DOL,
       f.DEPARTMENT as DEPT, sd.nm as SUB_DEPT, f.DESIGNATION as DESGN, 'IN-ACT' as EMP_STATUS,
       f.SEPARATION_DATE, f.LAST_PUNCH_DATE as L_PUNCH_DATE, datediff(day, f.LAST_PUNCH_DATE, f.SEPARATION_DATE) as LPUNCH_VS_SEP_AGEING,
       f.INACTIVATION_TYPE as SEPARATION_TYPE, f.INACTIVATION_REASON as SEPARATION_REASON,
       f.INACTIVATED_ON, cast(null as varchar) as ATR, cast(null as varchar) as HR_REMARKS
from V2RETAIL.PULSE.V_HR_SEPARATION_FULL f
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP lm on lm.LOC_CD = f.LOC_CD
left join m on m."Ecode" = f.E_CODE
left join sd on sd.id = m."SubDepartmentId1"
where f.SEPARATION_DATE >= '2026-04-01' and f.SEPARATION_DATE > f.LAST_PUNCH_DATE and upper(left(f.E_CODE, 1)) = 'V';
grant select on view V2RETAIL.PULSE.V_HR_SEP_LPUNCH_VS_SEP_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_SEP_LPUNCH_VS_SEP_GAP to role PROGRAMMER_DEV_ROLE;
