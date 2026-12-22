-- Project % on V2Pulse = the NSO rule (nsorouting.pr_project_summary, 22-Dec-2026): average of done_pct over applicable steps,
-- 100 only when every applicable step is Done, max 99 while one is open, min 1 once started.
-- Column names and order are unchanged, except DONE_PCT added at the end of VW_RTG_PROJECT_STEP.
-- Applied 22-Dec-2026 (Pranjul). Previous version: view DDL backup kept by Pranjul (project_pct_views_BACKUP_2026-12-22.sql).

create or replace view V2RETAIL.SILVER.VW_RTG_PROJECT_STEP(
	STEP_ID,
	PROJECT_ID,
	FUNCTION,
	SEQ,
	STEP_NAME,
	FUNCTION_OWNER,
	STATUS_RAW,
	BGT_DATE,
	ACT_DATE,
	REMARKS,
	UPDATED_DATE,
	DONE_PCT
) copy grants as
select ROW_DATA:id::varchar as STEP_ID, ROW_DATA:project_id::varchar as PROJECT_ID,
       ROW_DATA:function::varchar as FUNCTION, ROW_DATA:seq::number as SEQ, ROW_DATA:step_name::varchar as STEP_NAME,
       ROW_DATA:function_owner::varchar as FUNCTION_OWNER, ROW_DATA:status::varchar as STATUS_RAW,
       try_to_date(ROW_DATA:bgt_date::varchar) as BGT_DATE, try_to_date(ROW_DATA:act_date::varchar) as ACT_DATE,
       ROW_DATA:remarks::varchar as REMARKS, try_to_date(left(ROW_DATA:updated_at::varchar, 10)) as UPDATED_DATE,
       ROW_DATA:done_pct::number(5,2) as DONE_PCT
from V2RETAIL.BRONZE.ROUTING_APP_RAW
where SRC = 'project_routing_step' and not coalesce(ROW_DATA:is_deleted::boolean, false);

create or replace view V2RETAIL.SILVER.VW_PROJECT_ROUTING_ONELINER_ALL(
	ZONE,
	STATE,
	STORE_CODE,
	STORE_NAME,
	PROJ_MAN,
	FUNCTION,
	SEQ,
	ROUTING_STEP,
	OWNER,
	BGT_ST_DT,
	ACT_ST_DT,
	BGT_CL_DT,
	ACT_CL_DT,
	BGT_TAT,
	ACT_TAT,
	TAT_DIFF,
	STATUS,
	TAT_STATUS,
	OVERAGEING,
	SCOPE,
	SITE_COMP_PCT,
	REMARKS,
	LAST_UPDATED,
	PROJECT_ID,
	MORDER,
	AS_OF_DATE,
	LAST_REFRESHED
) copy grants as
with s as (
  select s.*, coalesce(m.MORDER, 9999) as MORDER,
         case s.STATUS_RAW when 'Done' then 'DONE' when 'In Progress' then 'WIP' when 'Not Started' then 'PENDING'
                           when 'N/A' then 'NA' else upper(s.STATUS_RAW) end as STATUS
  from V2RETAIL.SILVER.VW_RTG_PROJECT_STEP s
  left join V2RETAIL.SILVER.VW_RTG_PROJECT_MASTER m on m.FUNCTION = s.FUNCTION and m.SEQ = s.SEQ
),
o as (
  select s.*,
         row_number() over (partition by PROJECT_ID, FUNCTION order by MORDER, SEQ) as RN,
         lag(BGT_DATE) over (partition by PROJECT_ID, FUNCTION order by MORDER, SEQ) as PREV_BGT,
         lag(ACT_DATE) over (partition by PROJECT_ID, FUNCTION order by MORDER, SEQ) as PREV_ACT
  from s
),
x as (
  select o.*, p.ZONE, p.STATE, p.STORE_CODE, p.STORE_NAME, p.PROJECT_MANAGER, l.TODAY_IST, l.LAST_REFRESHED,
         iff(o.RN = 1, p.HANDOVER_DATE, o.PREV_BGT) as BGT_ST_DT,
         iff(o.RN = 1, null, o.PREV_ACT) as ACT_ST_DT
  from o join V2RETAIL.SILVER.VW_RTG_PROJECT p on p.PROJECT_ID = o.PROJECT_ID
  cross join V2RETAIL.SILVER.VW_RTG_LOAD l
)
select ZONE, STATE, STORE_CODE, STORE_NAME, PROJECT_MANAGER as PROJ_MAN, FUNCTION, SEQ, STEP_NAME as ROUTING_STEP, FUNCTION_OWNER as OWNER,
       BGT_ST_DT, ACT_ST_DT, BGT_DATE as BGT_CL_DT, ACT_DATE as ACT_CL_DT,
       datediff(day, BGT_ST_DT, BGT_DATE) as BGT_TAT, datediff(day, ACT_ST_DT, ACT_DATE) as ACT_TAT,
       datediff(day, ACT_ST_DT, ACT_DATE) - datediff(day, BGT_ST_DT, BGT_DATE) as TAT_DIFF,
       STATUS,
       case when STATUS = 'DONE' and ACT_DATE is not null and BGT_DATE is not null
            then case when ACT_DATE > BGT_DATE then 'DELAYED' when ACT_DATE = BGT_DATE then 'ON TIME' else 'ADVANCE' end end as TAT_STATUS,
       case when STATUS in ('PENDING', 'WIP') and BGT_DATE is not null then greatest(0, datediff(day, BGT_DATE, TODAY_IST)) end as OVERAGEING,
       iff(FUNCTION = 'LL SOW', 'L-LandLord Scope', 'V-V2 Scope') as SCOPE,
       case when count_if(STATUS <> 'NA') over (partition by PROJECT_ID) > 0
                 and count_if(STATUS = 'DONE') over (partition by PROJECT_ID) >= count_if(STATUS <> 'NA') over (partition by PROJECT_ID) then 100
            when count_if(STATUS in ('DONE', 'WIP') or (STATUS <> 'NA' and coalesce(DONE_PCT, 0) > 0)) over (partition by PROJECT_ID) > 0
            then greatest(1, least(99, coalesce(round(avg(iff(STATUS <> 'NA', DONE_PCT, null)) over (partition by PROJECT_ID), 0), 0)))
            else 0 end::number(5,1) as SITE_COMP_PCT,
       REMARKS, UPDATED_DATE as LAST_UPDATED, PROJECT_ID, MORDER, TODAY_IST as AS_OF_DATE, LAST_REFRESHED
from x;

create or replace view V2RETAIL.SILVER.VW_PROJECT_ROUTING_ONELINER_SITEWISE(
	SITE_CODE,
	ZONE,
	STATE,
	SITE_NAME,
	PROJECT_MANAGER,
	DELAYED,
	ON_TIME,
	ADVANCE,
	PENDING_TTL,
	PEND_GT7_DAYS,
	PEND_GT30_DAYS,
	WIP,
	DONE,
	START_DT,
	SITE_AGEING,
	TTL_COMP_PCT,
	V_SCOPE_COMP_PCT,
	L_SCOPE_COMP_PCT,
	BGT_HO_DT,
	ACT_HO_DT,
	HO_OVERAGEING,
	BGT_MTH,
	BGT_OP_DT,
	PROJECT_ID,
	AS_OF_DATE,
	LAST_REFRESHED
) copy grants as
with a as (select * from V2RETAIL.SILVER.VW_PROJECT_ROUTING_ONELINER_ALL),
agg as (
  select PROJECT_ID,
         count_if(TAT_STATUS = 'DELAYED') as DELAYED, count_if(TAT_STATUS = 'ON TIME') as ON_TIME, count_if(TAT_STATUS = 'ADVANCE') as ADVANCE,
         count_if(STATUS = 'PENDING') as PENDING_TTL,
         count_if(STATUS = 'PENDING' and OVERAGEING > 7) as PEND_GT7, count_if(STATUS = 'PENDING' and OVERAGEING > 30) as PEND_GT30,
         count_if(STATUS = 'WIP') as WIP, count_if(STATUS = 'DONE') as DONE,
         max(SITE_COMP_PCT) as TTL_COMP_PCT
  from a group by PROJECT_ID
),
scope_pct as (
  select PROJECT_ID,
         case when count_if(FUNCTION <> 'LL SOW') > 0 and count_if(FUNCTION <> 'LL SOW' and STATUS_RAW = 'Done') >= count_if(FUNCTION <> 'LL SOW') then 100
              when count_if(FUNCTION <> 'LL SOW' and (STATUS_RAW in ('Done', 'In Progress') or coalesce(DONE_PCT, 0) > 0)) > 0
              then greatest(1, least(99, coalesce(round(avg(iff(FUNCTION <> 'LL SOW', DONE_PCT, null)), 0), 0)))
              else 0 end::number(5,1) as V_SCOPE_COMP_PCT,
         case when count_if(FUNCTION = 'LL SOW') > 0 and count_if(FUNCTION = 'LL SOW' and STATUS_RAW = 'Done') >= count_if(FUNCTION = 'LL SOW') then 100
              when count_if(FUNCTION = 'LL SOW' and (STATUS_RAW in ('Done', 'In Progress') or coalesce(DONE_PCT, 0) > 0)) > 0
              then greatest(1, least(99, coalesce(round(avg(iff(FUNCTION = 'LL SOW', DONE_PCT, null)), 0), 0)))
              else 0 end::number(5,1) as L_SCOPE_COMP_PCT
  from V2RETAIL.SILVER.VW_RTG_PROJECT_STEP where STATUS_RAW <> 'N/A' group by PROJECT_ID
),
ho as (
  select PROJECT_ID, BGT_CL_DT as BGT_HO_DT, ACT_CL_DT as ACT_HO_DT, STATUS as HO_STATUS
  from a where FUNCTION = 'QC' and ROUTING_STEP = 'PROJECT HANDOVER CHECKLIST'
  qualify row_number() over (partition by PROJECT_ID order by MORDER) = 1
)
select p.STORE_CODE as SITE_CODE, p.ZONE, p.STATE, p.STORE_NAME as SITE_NAME, p.PROJECT_MANAGER,
       coalesce(agg.DELAYED, 0) as DELAYED, coalesce(agg.ON_TIME, 0) as ON_TIME, coalesce(agg.ADVANCE, 0) as ADVANCE,
       coalesce(agg.PENDING_TTL, 0) as PENDING_TTL, coalesce(agg.PEND_GT7, 0) as PEND_GT7_DAYS, coalesce(agg.PEND_GT30, 0) as PEND_GT30_DAYS,
       coalesce(agg.WIP, 0) as WIP, coalesce(agg.DONE, 0) as DONE,
       p.HANDOVER_DATE as START_DT, datediff(day, p.HANDOVER_DATE, l.TODAY_IST) as SITE_AGEING,
       coalesce(agg.TTL_COMP_PCT, 0) as TTL_COMP_PCT, coalesce(sp.V_SCOPE_COMP_PCT, 0) as V_SCOPE_COMP_PCT, coalesce(sp.L_SCOPE_COMP_PCT, 0) as L_SCOPE_COMP_PCT,
       ho.BGT_HO_DT, ho.ACT_HO_DT,
       iff(ho.PROJECT_ID is not null and ho.HO_STATUS <> 'DONE' and ho.BGT_HO_DT is not null, greatest(0, datediff(day, ho.BGT_HO_DT, l.TODAY_IST)), null) as HO_OVERAGEING,
       to_char(dateadd(day, 165, p.HANDOVER_DATE), 'Mon-YY') as BGT_MTH, dateadd(day, 165, p.HANDOVER_DATE) as BGT_OP_DT,
       p.PROJECT_ID, l.TODAY_IST as AS_OF_DATE, l.LAST_REFRESHED
from V2RETAIL.SILVER.VW_RTG_PROJECT p
left join agg on agg.PROJECT_ID = p.PROJECT_ID
left join scope_pct sp on sp.PROJECT_ID = p.PROJECT_ID
left join ho on ho.PROJECT_ID = p.PROJECT_ID
cross join V2RETAIL.SILVER.VW_RTG_LOAD l;
