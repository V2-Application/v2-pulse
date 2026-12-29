-- ST FLR FIX DETAILS (/st-flr-fix-details) APPROVAL TRAIL columns (29-Dec-2026): the retail app's latest ACT submission per store
-- (Retail Planning > ST FLR FIX > ACT entry / Approvals), from its synced table RETAIL_HUB.RP_FLR_FIX_ACT_SUB.
-- Read by sopchk.StfxPack; until this view exists (and PULSE_SVC_ROLE can read it) the trail columns stay blank.
-- OBJECT_CONSTRUCT(*) + both name cases: works whether the sync made the columns upper case or quoted lower case.
-- Times: the app stores UTC (timestamptz) -> shown in IST.
use role ACCOUNTADMIN;

select count(*) as act_sub_rows from V2RETAIL.RETAIL_HUB.RP_FLR_FIX_ACT_SUB;

create or replace view V2RETAIL.PULSE.V_STFX_ACT_TRAIL as
with s as (
  select object_construct(*) o from V2RETAIL.RETAIL_HUB.RP_FLR_FIX_ACT_SUB
), f as (
  select upper(trim(coalesce(o:STORE_CODE, o:store_code)::string)) as ST_CD,
         try_to_number(coalesce(o:ID, o:id)::string) as SUB_ID,
         lower(coalesce(o:STATUS, o:status)::string) as STATUS,
         coalesce(nullif(trim(coalesce(o:SUBMITTED_BY_NAME, o:submitted_by_name)::string), ''), coalesce(o:SUBMITTED_BY, o:submitted_by)::string) as SUB_BY,
         coalesce(o:SUBMITTED_AT, o:submitted_at)::string as SUB_AT,
         coalesce(nullif(trim(coalesce(o:CM_NAME, o:cm_name)::string), ''), coalesce(o:CM_BY, o:cm_by)::string) as CM_BY,
         coalesce(o:CM_AT, o:cm_at)::string as CM_AT,
         coalesce(nullif(trim(coalesce(o:ZM_NAME, o:zm_name)::string), ''), coalesce(o:ZM_BY, o:zm_by)::string) as ZM_BY,
         coalesce(o:ZM_AT, o:zm_at)::string as ZM_AT,
         upper(coalesce(o:REJECTED_LEVEL, o:rejected_level)::string) as REJ_LEVEL,
         coalesce(nullif(trim(coalesce(o:REJECTED_NAME, o:rejected_name)::string), ''), coalesce(o:REJECTED_BY, o:rejected_by)::string) as REJ_BY,
         coalesce(o:REJECTED_AT, o:rejected_at)::string as REJ_AT
  from s
)
select ST_CD, SUB_ID, STATUS,
       SUB_BY,
       to_varchar(convert_timezone('UTC', 'Asia/Kolkata', try_to_timestamp_ntz(left(replace(SUB_AT, 'T', ' '), 19))), 'DD-Mon-YYYY HH24:MI') as SUB_ON,
       CM_BY,
       to_varchar(convert_timezone('UTC', 'Asia/Kolkata', try_to_timestamp_ntz(left(replace(CM_AT, 'T', ' '), 19))), 'DD-Mon-YYYY HH24:MI') as CM_ON,
       ZM_BY,
       to_varchar(convert_timezone('UTC', 'Asia/Kolkata', try_to_timestamp_ntz(left(replace(ZM_AT, 'T', ' '), 19))), 'DD-Mon-YYYY HH24:MI') as ZM_ON,
       iff(STATUS = 'rejected', REJ_LEVEL, null) as REJ_LEVEL,
       iff(STATUS = 'rejected', REJ_BY, null) as REJ_BY,
       iff(STATUS = 'rejected', to_varchar(convert_timezone('UTC', 'Asia/Kolkata', try_to_timestamp_ntz(left(replace(REJ_AT, 'T', ' '), 19))), 'DD-Mon-YYYY HH24:MI'), null) as REJ_ON
from f
where ST_CD is not null
qualify row_number() over (partition by ST_CD order by SUB_ID desc nulls last) = 1;

grant usage on schema V2RETAIL.PULSE to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_STFX_ACT_TRAIL to role PULSE_SVC_ROLE;

select STATUS, count(*) as stores from V2RETAIL.PULSE.V_STFX_ACT_TRAIL group by 1 order by 1;
