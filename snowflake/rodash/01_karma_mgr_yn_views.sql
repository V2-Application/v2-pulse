-- Retail Ops Dashboard: "ZM / CM / Territory Yes/No" card (after Emp Wise Yes/No), 14-Dec-2026
-- (user: "after this card add one card for ZM, CM, and territories wise YES / NO from issue tracker (Karma) APP")
-- Read by pulse/modules/rodash.py (/api/v1/retail-ops-dashboard/kmyn). PULSE views because PULSE_SVC_ROLE reads the PULSE schema only.
-- Applied 14-Dec-2026 as ACCOUNTADMIN; owned by DATA_PLATFORM_ADMIN.

-- Who: Retail Ops ZM, CM and T1 / T2 heads per Karma employee snapshot date
create or replace view V2RETAIL.PULSE.V_RODASH_KMYN_ROSTER
  comment = 'Retail Ops Dashboard - ZM / CM / territory head Yes/No (Karma): the Retail Ops ZM, CM and T1 / T2 heads per Karma employee snapshot date (SILVER.KARMA_EMP_SNAP). 14-Dec-2026.'
as select REPORT_DATE, upper(trim(E_CODE)) E_CODE, EMP_NAME, DESIGNATION, SUB_DEPT_1, SUB_DEPT_2,
          case when DESIGNATION = 'ZONAL MANAGER' then 'ZM' when DESIGNATION = 'CLUSTER MANAGER' then 'CM' else 'TERRITORY HEAD' end GRP
   from V2RETAIL.SILVER.KARMA_EMP_SNAP
   where DEPT = 'RETAIL OPERATIONS' and DESIGNATION in ('ZONAL MANAGER', 'CLUSTER MANAGER', 'T1 HEAD', 'T2 HEAD')
     and REPORT_DATE >= dateadd(day, -120, current_date());

-- What: per employee x day the Karma Yes/No lines filled; YES = done (actual qty, or nothing budgeted), NO = budgeted but actual 0
create or replace view V2RETAIL.PULSE.V_RODASH_KMYN_DAY
  comment = 'Retail Ops Dashboard - ZM / CM / territory head Yes/No (Karma): per employee x day the Karma Yes/No lines filled (KARMA.YES_NO_REPORT); YES = done (actual qty, or nothing budgeted), NO = budgeted but actual 0. 14-Dec-2026.'
as select upper(trim(EMP_ID)) E_CODE, ACT_DATE, count(*) ITEMS,
          -- 17-Dec-2026: a quantity typed as '-' in Karma broke the whole view ("Numeric value '-' is not recognized"); read as blank
          count_if(coalesce(try_to_number(ACT_QTY::varchar), 0) > 0 or coalesce(try_to_number(BGT_QTY::varchar), 0) = 0) YES_ITEMS,
          count_if(coalesce(try_to_number(BGT_QTY::varchar), 0) > 0 and coalesce(try_to_number(ACT_QTY::varchar), 0) = 0) NO_ITEMS
   from V2RETAIL.KARMA.YES_NO_REPORT
   where DEPT = 'RETAIL OPERATIONS' and EMP_ID is not null and ACT_DATE >= dateadd(day, -120, current_date())
   group by 1, 2;

grant ownership on view V2RETAIL.PULSE.V_RODASH_KMYN_ROSTER to role DATA_PLATFORM_ADMIN copy current grants;
grant ownership on view V2RETAIL.PULSE.V_RODASH_KMYN_DAY to role DATA_PLATFORM_ADMIN copy current grants;
grant select on view V2RETAIL.PULSE.V_RODASH_KMYN_ROSTER to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_RODASH_KMYN_DAY to role PULSE_SVC_ROLE;
