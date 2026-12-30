-- EBIDTA report (Retail Operations > HO > EBIDTA), 30-Dec-2026.
-- Matches finance's GL-WISE-MRDC-MRST-<yyyy-mm>_UPDATED_P&L workbook.
--
--   PULSE.EBIDTA_GL_MONTH : actuals, posting month x location (SAP profit centre) x GL account, in rupees, credits negative
--                           (as the workbook). From BRONZE.ACDOCA (company 1100, leading ledger 0L), only GL accounts in
--                           BRONZE.PNL_GL_MAP; P&L head / group GL / GL name and the location's type / name / area are copied in
--                           from PNL_GL_MAP / PNL_LOC_MAP at each refresh. Covers 01-Apr-2025 onwards (last year for LYSM).
--                           Rebuilt nightly by SP_EBIDTA_GL_MONTH_REFRESH (TASK_EBIDTA_GL_MONTH, 04:00 IST, after the SAP load).
--   PULSE.EBIDTA_BGT      : budget, month x location x P&L head x group GL, in Rs lakh (as the workbook). Loaded from the
--                           workbook's "GROUP-GL-WISE / ST-MTH-WISE SHEET sheets by tools/ebidta_bgt_load.py (app key), replaced per FY.
--
-- Run as ACCOUNTADMIN (reads BRONZE). Procedure, task and EBIDTA_GL_MONTH stay with ACCOUNTADMIN (as the other SAP-fed builds);
-- EBIDTA_BGT goes to DATA_PLATFORM_ADMIN. PULSE_SVC_ROLE reads both and writes EBIDTA_BGT.
use role ACCOUNTADMIN;
use warehouse WH_SAP_LOAD;

-- 1. Tables --------------------------------------------------------------------------------------------------------------------------
create table if not exists V2RETAIL.PULSE.EBIDTA_GL_MONTH (
  MTH           date          not null,   -- first day of the posting month
  LOC_CD        varchar(20)   not null,   -- SAP profit centre ('-' when blank)
  LOC_NAME      varchar(200),
  ST_TYP        varchar(50),               -- PNL_LOC_MAP: Store / DC / Hub / Office ...
  AREA_SQFT     number(18,2),
  GL_ACCOUNT    varchar(20)   not null,
  GL_NAME       varchar(200),
  PNL_GROUP     varchar(100),              -- 01. SALE, 02.COGS, 04.OTR INCOME, 05.EXP, 10.FIN COST, B2B ..., NOT REQ
  GROUP_GL      varchar(100),              -- 01 RENT, 02 EMPLOYEES COST ... (the P&L head when the map has none)
  AMT           number(20,2)  not null,    -- rupees, credits negative
  N_LINES       number(12,0),
  REFRESHED_AT  timestamp_ntz
) comment = 'EBIDTA report: SAP ACDOCA actuals by posting month x profit centre x P&L GL (PNL_GL_MAP), rupees, credits negative. Rebuilt nightly by PULSE.SP_EBIDTA_GL_MONTH_REFRESH. 30-Dec-2026.';

create table if not exists V2RETAIL.PULSE.EBIDTA_BGT (
  FY            varchar(10)   not null,   -- 2026-27
  MTH           date          not null,
  LOC_CD        varchar(20)   not null,
  PNL_GROUP     varchar(100)  not null,   -- as the workbook, including 07.HO-COST / 08.DC-COST / HUB-COST
  GROUP_GL      varchar(100)  not null,
  BGT_LAKH      number(20,6)  not null,   -- Rs lakh, credits negative
  SRC_FILE      varchar(300),
  LOADED_AT     timestamp_ntz,
  LOADED_BY     varchar(100)
) comment = 'EBIDTA report: finance budget (BGT-MTH) by month x location x P&L head x group GL, Rs lakh, from the GL-WISE-MRDC-MRST P&L workbook (tools/ebidta_bgt_load.py). 30-Dec-2026.';

-- 2. Nightly rebuild -----------------------------------------------------------------------------------------------------------------
create or replace procedure V2RETAIL.PULSE.SP_EBIDTA_GL_MONTH_REFRESH()
returns varchar
language sql
execute as owner
as
$$
declare
  n integer default 0;
begin
  begin transaction;
  delete from V2RETAIL.PULSE.EBIDTA_GL_MONTH;
  insert into V2RETAIL.PULSE.EBIDTA_GL_MONTH
    (MTH, LOC_CD, LOC_NAME, ST_TYP, AREA_SQFT, GL_ACCOUNT, GL_NAME, PNL_GROUP, GROUP_GL, AMT, N_LINES, REFRESHED_AT)
  with g as (select gl_account, max(gl_name) gl_name, max(pnl_group) pnl_group, max(group_gl) group_gl
             from V2RETAIL.BRONZE.PNL_GL_MAP group by 1),
  l as (select upper(trim(loc_cd)) loc_cd, max(loc_name) loc_name, max(st_typ) st_typ, max(area_sqft) area_sqft
        from V2RETAIL.BRONZE.PNL_LOC_MAP group by 1),
  a as (select date_trunc('month', try_to_date(a.budat, 'YYYYMMDD')) mth,
               coalesce(nullif(upper(trim(a.prctr)), ''), '-') loc_cd, a.racct,
               iff(right(a.hsl, 1) = '-', -try_to_decimal(rtrim(a.hsl, '-'), 23, 2), try_to_decimal(a.hsl, 23, 2)) amt
        from V2RETAIL.BRONZE.ACDOCA a
        where a.rldnr = '0L' and a.rbukrs = '1100' and a.poper <> '000' and a.budat >= '20250401'
          and a.racct in (select gl_account from g))
  select a.mth, a.loc_cd, l.loc_name, l.st_typ, l.area_sqft, a.racct, g.gl_name, g.pnl_group, coalesce(g.group_gl, g.pnl_group),
         sum(a.amt), count(*), convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
  from a join g on g.gl_account = a.racct left join l on l.loc_cd = a.loc_cd
  where a.mth is not null
  group by a.mth, a.loc_cd, l.loc_name, l.st_typ, l.area_sqft, a.racct, g.gl_name, g.pnl_group, coalesce(g.group_gl, g.pnl_group);
  n := sqlrowcount;
  commit;
  return 'EBIDTA_GL_MONTH rows: ' || n;
exception when other then
  rollback;
  raise;
end;
$$;

create or replace task V2RETAIL.PULSE.TASK_EBIDTA_GL_MONTH
  warehouse = WH_SAP_LOAD
  schedule = 'USING CRON 0 4 * * * Asia/Kolkata'
  comment = 'EBIDTA report: nightly rebuild of PULSE.EBIDTA_GL_MONTH from BRONZE.ACDOCA (after the ~03:10 IST SAP load)'
as
  call V2RETAIL.PULSE.SP_EBIDTA_GL_MONTH_REFRESH();

-- 3. Ownership, grants, first run, start the task ------------------------------------------------------------------------------------
grant select on table V2RETAIL.PULSE.EBIDTA_GL_MONTH to role DATA_PLATFORM_ADMIN;
grant select on table V2RETAIL.PULSE.EBIDTA_GL_MONTH to role PULSE_SVC_ROLE;
grant ownership on table V2RETAIL.PULSE.EBIDTA_BGT to role DATA_PLATFORM_ADMIN copy current grants;
grant select, insert, delete on table V2RETAIL.PULSE.EBIDTA_BGT to role PULSE_SVC_ROLE;

call V2RETAIL.PULSE.SP_EBIDTA_GL_MONTH_REFRESH();
alter task V2RETAIL.PULSE.TASK_EBIDTA_GL_MONTH resume;

-- 4. Check: Nov-2026 by P&L head, Rs lakh (workbook GL-WISE: SALE -48,350.72, COGS 33,342.79, EXP 8,870.13, FIN COST 337.66)
select PNL_GROUP, round(sum(AMT) / 1e5, 2) LAKH, count(*) ROWS_, max(REFRESHED_AT) REFRESHED_AT
from V2RETAIL.PULSE.EBIDTA_GL_MONTH where MTH = '2026-11-01' group by 1 order by 1;

-- ROLLBACK ---------------------------------------------------------------------------------------------------------------------------
-- use role ACCOUNTADMIN;
-- alter task if exists V2RETAIL.PULSE.TASK_EBIDTA_GL_MONTH suspend;
-- drop task if exists V2RETAIL.PULSE.TASK_EBIDTA_GL_MONTH;
-- drop procedure if exists V2RETAIL.PULSE.SP_EBIDTA_GL_MONTH_REFRESH();
-- drop table if exists V2RETAIL.PULSE.EBIDTA_GL_MONTH;
-- drop table if exists V2RETAIL.PULSE.EBIDTA_BGT;
