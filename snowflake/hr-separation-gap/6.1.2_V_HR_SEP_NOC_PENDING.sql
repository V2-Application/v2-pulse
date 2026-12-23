create or replace view V2RETAIL.PULSE.V_HR_SEP_NOC_PENDING
comment='6.1.2 SEPERATION DONE BUT NOC PENDING: V-code employees separated (inactive in HRMS) in FY 2026-27 (separation date = date of leaving, else inactivated-on, from 01-Apr-2026) whose NOC is not marked submitted. CHECKLIST_STATUS from BRONZE.HRMS_RESIGN_CHECKLIST_RESPONSE item 5 (No Dues form submitted, latest answer per employee): NOC NOT SUBMITTED / NO CHECKLIST RECORD (NOC SUBMITTED rows left out). CHECKLIST_PENDING_ITEMS = other checklist items answered No. NOC_REVIEW_* = latest row of the new HRMS NOC review module (BRONZE.HRMS_NOC_REVIEW_ITEM, automated form check, from 09-Dec-2026). All separation types. Base PULSE.V_HR_SEPARATION_FULL. STATS OLD/NEW, ATR, HR REMARKS blank. 16-Dec-2026.'
as
with sd as (select "SubDepartmentId" id, any_value("SubDepartmentName") nm from V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT group by 1),
m as (select "Ecode", "EmployeeId", "SubDepartmentId1" from V2RETAIL.BRONZE.HRMS_EMP_MASTER qualify row_number() over (partition by "Ecode" order by "UpdatedOn" desc nulls last) = 1),
cl as (select r."EmployeeId", r."EmployeeResignationChecklistMasterId" item, r."ResignationChecklistResponse" ans, cm."CheckListName" nm, r."CreatedOn"
       from V2RETAIL.BRONZE.HRMS_RESIGN_CHECKLIST_RESPONSE r
       left join V2RETAIL.BRONZE.HRMS_RESIGN_CHECKLIST_MASTER cm on cm."EmployeeResignationChecklistMasterId" = r."EmployeeResignationChecklistMasterId"
       qualify row_number() over (partition by r."EmployeeId", r."EmployeeResignationChecklistMasterId" order by r."LastUpdatedOn" desc nulls last, r."EmployeeResignationChecklistResponseId" desc) = 1),
ce as (select "EmployeeId", max(iff(item = 5, iff(ans, 1, 0), null)) noc_ans, max("CreatedOn") cl_on,
              listagg(iff(not ans and item <> 5, nm, null), ', ') within group (order by item) pend_items
       from cl group by 1),
nr as (select * from V2RETAIL.BRONZE.HRMS_NOC_REVIEW_ITEM qualify row_number() over (partition by upper(trim("Ecode")) order by "ItemId" desc) = 1)
select f.LOC_CD, f.LOCATION as LOC_NM, coalesce(lm.LOC_TYPE, f.LOC_TYPE) as LOC_TYPE, cast(null as varchar) as STATS_OLD_NEW, lm.LOC_STATUS,
       f.E_CODE as EMP_CODE, f.NAME as EMP_NM, f.JOINING_DATE as DOJ, f.LEAVING_DATE as DOL,
       f.DEPARTMENT as DEPT, sd.nm as SUB_DEPT, f.DESIGNATION as DESGN, 'IN-ACT' as EMP_STATUS,
       f.SEPARATION_DATE, f.LAST_PUNCH_DATE as L_PUNCH_DATE,
       case when ce.noc_ans = 0 then 'NOC NOT SUBMITTED' else 'NO CHECKLIST RECORD' end as CHECKLIST_STATUS,
       nullif(ce.pend_items, '') as CHECKLIST_PENDING_ITEMS, ce.cl_on as CHECKLIST_ON,
       f.INACTIVATION_TYPE as SEPARATION_TYPE, f.INACTIVATION_REASON as SEPARATION_REASON, f.INACTIVATED_ON,
       nr."AiStatus" as NOC_REVIEW_AI_STATUS, nr."FinalStatus" as NOC_REVIEW_FINAL_STATUS, nr."AiRemarks" as NOC_REVIEW_REMARKS,
       cast(null as varchar) as ATR, cast(null as varchar) as HR_REMARKS
from V2RETAIL.PULSE.V_HR_SEPARATION_FULL f
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP lm on lm.LOC_CD = f.LOC_CD
left join m on m."Ecode" = f.E_CODE
left join sd on sd.id = m."SubDepartmentId1"
left join ce on ce."EmployeeId" = to_varchar(m."EmployeeId")
left join nr on upper(trim(nr."Ecode")) = upper(f.E_CODE)
where f.SEPARATION_DATE >= '2026-04-01' and upper(left(f.E_CODE, 1)) = 'V' and coalesce(ce.noc_ans, 0) = 0;
grant select on view V2RETAIL.PULSE.V_HR_SEP_NOC_PENDING to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_SEP_NOC_PENDING to role PROGRAMMER_DEV_ROLE;
