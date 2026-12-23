-- =====================================================================================================
-- ELECTRICITY REPORTS: R_ADMIN FROM THE ADMIN HIERARCHY  --  DRAFT, NOT APPLIED          09-Dec-2026
-- For: Shubham (Snowflake change review). As per Harsh Yadav's mail of 08-Dec ("all master reports and
-- gap reports updated as per the attached hierarchy") and his sheet's "ELEC. BILLS" column.
-- -----------------------------------------------------------------------------------------------------
-- TODAY
--   Every Electricity report takes R_ADMIN from SILVER.VW_ELEC_BILL_ALL, which reads the name typed in
--   the Excel bill register (VW_ELEC_BILL_XL). FinanceHUB months (Oct-26 on, VW_ELEC_BILL_FH_RECENT) take
--   the latest register name per store from the same view. Readers of VW_ELEC_BILL_ALL:
--     SILVER.VW_ELEC_BILL_DETAIL_SRC -> GOLD.ELEC_BILL_DETAIL (hourly task) -> PULSE.V_ELEC_BILL_DETAIL
--     SILVER.VW_ELEC_BILL_FH_RECENT
--     PULSE.V_ELEC_GAP_POWER_FACTOR, _POWER_FACTOR_SUMMARY, _SUBMIT_PROCESS_AGING, _PROCESS_VS_PAYMENT,
--           _LAST_YEAR, _LOAD_BGT_VS_SANCTION, _LOAD_SANCTION_VS_ACT, _SQFT_STATE, _SQFT_STORE
--
-- CHANGE (one view)
--   R_ADMIN = the store's ELECTRICITY_BILLS owner in SILVER.VW_ADMIN_HIER_STORE_FUNC (Harsh's sheet:
--   ANUJ SHANKHDHAR for T1 and T2). A store with no owner there (TERRITORY PENDING, HO/DC, codes that are
--   not stores) keeps today's register name, so nothing goes blank because of this change.
--   Only R_ADMIN changes: same 60 columns, same rows, same order.
--
-- OBJECTS
--   SILVER.VW_ELEC_BILL_ALL               replaced, COPY GRANTS
--   SILVER.VW_ELEC_BILL_ALL_BAK_20261209  new view = today's logic, for side-by-side checks and rollback
--   GOLD.ELEC_BILL_DETAIL_BAK_20261209    new zero-copy clone (backup of the dashboard data today)
--   Nothing is dropped, deleted or truncated.
--
-- BEFORE RUNNING: SILVER.VW_ELEC_BILL_ALL is owned by ACCOUNTADMIN, so PROGRAMMER_DEV_ROLE cannot replace
-- it. Ownership needs moving to PROGRAMMER_DEV_ROLE with grants kept (as done for VW_EQUIP_STORE on 08-Dec).
--
-- Tested 09-Dec (read-only): the backup body returns exactly today's view (same hash_agg, 6,075 rows);
-- the new body returns the same 6,075 rows with every other column identical (hash_agg exclude R_ADMIN
-- equal); 5,804 rows get ANUJ SHANKHDHAR, 271 keep the register name, UNMAPPED 37 -> 16.
-- Dashboard estimate (GOLD.ELEC_BILL_DETAIL, Sep-24 to Nov-26, 7,028 rows): 6,744 rows get ANUJ SHANKHDHAR,
-- 284 keep today's name, UNMAPPED 48 -> 17. Jul-26 onwards: RAJ RANJAN JHA -> ANUJ SHANKHDHAR on 422 stores;
-- 20 stores not in the hierarchy keep RAJ RANJAN JHA.
--
-- Role: PROGRAMMER_DEV_ROLE, warehouse WH_SAP_LOAD. The dashboard picks it up at the next hourly run of
-- GOLD.TASK_ELEC_BILL_DETAIL_REFRESH (hh:20); the PULSE gap views change at once.
-- =====================================================================================================

use role PROGRAMMER_DEV_ROLE;
use warehouse WH_SAP_LOAD;

-- 0. BACKUP FIRST ------------------------------------------------------------------------------------
create table if not exists V2RETAIL.GOLD.ELEC_BILL_DETAIL_BAK_20261209
    clone V2RETAIL.GOLD.ELEC_BILL_DETAIL;
comment on table V2RETAIL.GOLD.ELEC_BILL_DETAIL_BAK_20261209 is
    'Backup before R_ADMIN from the admin hierarchy, 09-Dec-2026. Keep; do not drop.';

-- Today's SILVER.VW_ELEC_BILL_ALL, word for word (get_ddl 09-Dec-2026).
create view if not exists V2RETAIL.SILVER.VW_ELEC_BILL_ALL_BAK_20261209
    comment = 'Backup of SILVER.VW_ELEC_BILL_ALL logic before R_ADMIN from the admin hierarchy, 09-Dec-2026. Keep; do not drop.'
as
with lm as (
  select upper(trim(ST_CD)) st_cd, max(nullif(upper(trim(STATE)),'')) state, max(nullif(upper(trim(ZONE)),'')) zone,
         max(coalesce(try_to_date(nullif(ELEC_CONN_DATE,''), 'DD-MM-YYYY'), try_to_date(nullif(ELEC_CONN_DATE,'')))) elec_conn_date,
         max(try_to_number(regexp_substr(BGT_LOAD, '[0-9]+(\\.[0-9]+)?'), 18, 2)) bgt_load,
         max(try_to_number(regexp_substr(SANCTIONED_LOAD, '[0-9]+(\\.[0-9]+)?'), 18, 2)) sanc_load,
         max(try_to_number(regexp_substr(ACT_LOAD_APPROX, '[0-9]+(\\.[0-9]+)?'), 18, 2)) act_load,
         max(try_to_number(regexp_substr(AREA_SQ_FT, '[0-9]+(\\.[0-9]+)?'), 18, 2)) area
  from V2RETAIL.PULSE.V_UR_ADMIN_ELECTRICTY_LOAD_MASTER__MASTER_DATA where nullif(trim(ST_CD),'') is not null group by 1),
dim as (select upper(trim(STORE_CODE)) st_cd, max(nullif(upper(trim(STATE)),'')) state, max(nullif(upper(trim(ZONE)),'')) zone from V2RETAIL.GOLD.DIM_STORE_V2 group by 1),
szc as (select ST_CD, upper(trim(ZONE)) zone, count(*) n, max(BILL_MONTH) last_m from V2RETAIL.SILVER.VW_ELEC_BILL_XL
        where upper(trim(ZONE)) in ('EAST','NORTH','SOUTH','WEST','NCR','HO','DC','HUB') group by 1, 2),
sz as (select ST_CD, zone from szc qualify row_number() over (partition by ST_CD order by n desc, last_m desc) = 1),
j0 as (
  select x.*, x.PAID_DATE_XL paid_dt,
         (x.PAID_DATE_XL is not null or coalesce(x.PAD_AMOUNT, 0) > 0) paid,
         coalesce(sz.zone, iff(lm.zone in ('EAST','NORTH','SOUTH','WEST','NCR','HO','DC','HUB'), lm.zone, null),
                  iff(dim.zone in ('EAST','NORTH','SOUTH','WEST'), dim.zone, null), 'UNMAPPED') zone_f,
         regexp_replace(coalesce(lm.state, dim.state), '\\s+', ' ') state_raw,
         regexp_replace(upper(trim(x.R_ADMIN)), '\\s+', ' ') radmin_raw,
         lm.elec_conn_date, lm.area, lm.bgt_load lm_bgt, lm.sanc_load lm_sanc, lm.act_load lm_act,
         (x.AMOUNT is not null) received,
         (x.SUBMIT_FILLED = 1) submitted
  from V2RETAIL.SILVER.VW_ELEC_BILL_XL x left join lm on lm.st_cd = x.ST_CD left join dim on dim.st_cd = x.ST_CD left join sz on sz.ST_CD = x.ST_CD),
j as (
  select j0.*,
         case when state_raw is null then 'UNMAPPED'
              when state_raw in ('UP', 'U.P.', 'U P') then 'UTTAR PRADESH'
              when state_raw in ('CHATTISGARH', 'CHHATISGARH') then 'CHHATTISGARH'
              when state_raw = 'GUJRAT' then 'GUJARAT'
              when state_raw in ('HIMACHAL', 'HP') then 'HIMACHAL PRADESH'
              when state_raw = 'ORISSA' then 'ODISHA'
              when state_raw in ('J&K', 'JAMMU AND KASHMIR') then 'JAMMU & KASHMIR'
              else state_raw end state_f,
         case when radmin_raw is null then 'UNMAPPED'
              when radmin_raw = 'RAJ RANJHAN JHA' then 'RAJ RANJAN JHA'
              when radmin_raw = 'AWDESH' then 'AWADHESH'
              when radmin_raw in ('DEBASHIS', 'DEBASIS MOHNTY') then 'DEBASIS MOHANTY'
              else radmin_raw end radmin_f
  from j0)
select j.ID, j.SOURCE, j.XL_ROW_NO, null::varchar as FH_BILL_ID, j.BILL_NO, j.BILL_MONTH, j.zone_f as ZONE, j.state_f as STATE, null::varchar as CITY, null::varchar as CLUSTER,
       j.ST_CD, j.ST_NM, j.radmin_f as R_ADMIN, j.CA_NUMBER, j.DEPT_NAME, j.TYPE_OF_BILL, j.STORE_OPEN_DATE, j.elec_conn_date as ELEC_CONN_DATE,
       coalesce(j.BGT_LOAD, j.lm_bgt) as BGT_LOAD, coalesce(j.SANCTION_LOAD, j.lm_sanc) as SANCTION_LOAD, coalesce(j.ACT_LOAD, j.lm_act) as ACT_LOAD,
       j.OP_DATE, j.CL_DATE, j.BILL_GNR_DATE, j.BILL_SUBMIT_DATE, j.DUE_DATE,
       j.AMOUNT, j.UNITS_KWH, j.ACT_CONSUMPTION_KVA,
       iff(j.POWER_FACTOR_RAW > 0 and j.POWER_FACTOR_RAW <= 1, j.POWER_FACTOR_RAW, null) as POWER_FACTOR,
       coalesce(nullif(j.SQ_FT, 0), j.area) as SQ_FT,
       round(j.AMOUNT / nullif(coalesce(nullif(j.SQ_FT, 0), j.area), 0), 2) as AMT_PER_SQFT,
       j.FIXED_CHARGE, j.ENERGY_CHARGE, j.ELEC_DUTY_TAX, j.PENALTY_ARREAR, j.UNIT_RATE, j.REBATE_AMOUNT, j.PAD_AMOUNT,
       case when not j.received then 'NO BILL'
            when j.POWER_FACTOR_RAW is null or j.POWER_FACTOR_RAW = 0 then 'MISSING'
            when j.POWER_FACTOR_RAW < 0.9 then '< 0.9' when j.POWER_FACTOR_RAW <= 1 then '0.9 - 1.0' else '> 1 (CHECK)' end as PF_BAND,
       null::varchar as APPROVAL_STATUS, null::varchar as SAP_DOC, null::date as SAP_BOOKED_DATE, j.paid_dt as PAID_DATE, null::varchar as PAY_DOC,
       case when j.paid then 'PAID'
            when j.submitted then 'SUBMITTED - PAYMENT PENDING'
            when j.received then 'RECEIVED - NOT SUBMITTED'
            else 'NO BILL' end as PROCESS_STAGE,
       iff(j.submitted, coalesce(j.AMOUNT, 0), 0) as PROCESSED_AMT,
       iff(j.paid, coalesce(j.PAD_AMOUNT, j.AMOUNT, 0), 0) as PAID_AMT,
       datediff(day, j.BILL_GNR_DATE, j.BILL_SUBMIT_DATE) as SUBMIT_DAYS,
       iff(j.BILL_SUBMIT_DATE is null, null, datediff(day, j.BILL_SUBMIT_DATE, coalesce(j.paid_dt, current_date()))) as PROCESS_DAYS,
       iff(j.received and j.BILL_GNR_DATE is not null and (not j.submitted or datediff(day, j.BILL_GNR_DATE, j.BILL_SUBMIT_DATE) > 1), 'Y', 'N') as SUBMIT_GAP,
       iff(j.BILL_SUBMIT_DATE is not null and not j.paid and datediff(day, j.BILL_SUBMIT_DATE, current_date()) > 2, 'Y', 'N') as PROCESS_GAP,
       dateadd(day, 2, j.BILL_SUBMIT_DATE) as PROCESS_TARGET_DATE,
       iff(j.received and j.DUE_DATE < coalesce(j.paid_dt, current_date()) and not (j.paid and j.paid_dt is null), datediff(day, j.DUE_DATE, coalesce(j.paid_dt, current_date())), 0) as DAYS_PAST_DUE,
       j.REMARKS, j.LOADED_AT as LAST_REFRESHED, j.POWER_FACTOR_RAW,
       iff(j.received, 1, 0) as IS_RECEIVED, iff(j.submitted, 1, 0) as IS_SUBMITTED, iff(j.paid, 1, 0) as IS_PAID
from j;

-- Check: the backup view must return exactly what the live view returns (diff_rows = 0) before going on.
select (select count(*) from V2RETAIL.GOLD.ELEC_BILL_DETAIL)                    as live_rows,
       (select count(*) from V2RETAIL.GOLD.ELEC_BILL_DETAIL_BAK_20261209)        as backup_rows,
       (select count(*) from V2RETAIL.SILVER.VW_ELEC_BILL_ALL)                    as view_rows,
       (select count(*) from (select * from V2RETAIL.SILVER.VW_ELEC_BILL_ALL
                              minus select * from V2RETAIL.SILVER.VW_ELEC_BILL_ALL_BAK_20261209)) as diff_rows;

-- 1. Electricity source: R_ADMIN from the hierarchy, today's name as fallback ------------------------
--    Same text as the backup, with two changes marked "-- HIER": the join in j0 and R_ADMIN in the select.
create or replace view V2RETAIL.SILVER.VW_ELEC_BILL_ALL copy grants
comment = 'Electricity bills, Excel register. R_ADMIN = the store''s ELECTRICITY_BILLS owner in SILVER.VW_ADMIN_HIER_STORE_FUNC (Harsh Yadav''s admin hierarchy); falls back to the register name when the store has no owner there. 09-Dec-2026.'
as
with lm as (
  select upper(trim(ST_CD)) st_cd, max(nullif(upper(trim(STATE)),'')) state, max(nullif(upper(trim(ZONE)),'')) zone,
         max(coalesce(try_to_date(nullif(ELEC_CONN_DATE,''), 'DD-MM-YYYY'), try_to_date(nullif(ELEC_CONN_DATE,'')))) elec_conn_date,
         max(try_to_number(regexp_substr(BGT_LOAD, '[0-9]+(\\.[0-9]+)?'), 18, 2)) bgt_load,
         max(try_to_number(regexp_substr(SANCTIONED_LOAD, '[0-9]+(\\.[0-9]+)?'), 18, 2)) sanc_load,
         max(try_to_number(regexp_substr(ACT_LOAD_APPROX, '[0-9]+(\\.[0-9]+)?'), 18, 2)) act_load,
         max(try_to_number(regexp_substr(AREA_SQ_FT, '[0-9]+(\\.[0-9]+)?'), 18, 2)) area
  from V2RETAIL.PULSE.V_UR_ADMIN_ELECTRICTY_LOAD_MASTER__MASTER_DATA where nullif(trim(ST_CD),'') is not null group by 1),
dim as (select upper(trim(STORE_CODE)) st_cd, max(nullif(upper(trim(STATE)),'')) state, max(nullif(upper(trim(ZONE)),'')) zone from V2RETAIL.GOLD.DIM_STORE_V2 group by 1),
szc as (select ST_CD, upper(trim(ZONE)) zone, count(*) n, max(BILL_MONTH) last_m from V2RETAIL.SILVER.VW_ELEC_BILL_XL
        where upper(trim(ZONE)) in ('EAST','NORTH','SOUTH','WEST','NCR','HO','DC','HUB') group by 1, 2),
sz as (select ST_CD, zone from szc qualify row_number() over (partition by ST_CD order by n desc, last_m desc) = 1),
j0 as (
  select x.*, x.PAID_DATE_XL paid_dt,
         (x.PAID_DATE_XL is not null or coalesce(x.PAD_AMOUNT, 0) > 0) paid,
         coalesce(sz.zone, iff(lm.zone in ('EAST','NORTH','SOUTH','WEST','NCR','HO','DC','HUB'), lm.zone, null),
                  iff(dim.zone in ('EAST','NORTH','SOUTH','WEST'), dim.zone, null), 'UNMAPPED') zone_f,
         regexp_replace(coalesce(lm.state, dim.state), '\\s+', ' ') state_raw,
         regexp_replace(upper(trim(x.R_ADMIN)), '\\s+', ' ') radmin_raw,
         lm.elec_conn_date, lm.area, lm.bgt_load lm_bgt, lm.sanc_load lm_sanc, lm.act_load lm_act,
         (x.AMOUNT is not null) received,
         (x.SUBMIT_FILLED = 1) submitted,
         hier.PERSON as hier_person                                                                  -- HIER
  from V2RETAIL.SILVER.VW_ELEC_BILL_XL x left join lm on lm.st_cd = x.ST_CD left join dim on dim.st_cd = x.ST_CD left join sz on sz.ST_CD = x.ST_CD
  left join V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC hier                                             -- HIER
         on hier.ST_CD = upper(trim(x.ST_CD)) and hier.FUNCTION_CODE = 'ELECTRICITY_BILLS'),          -- HIER
j as (
  select j0.*,
         case when state_raw is null then 'UNMAPPED'
              when state_raw in ('UP', 'U.P.', 'U P') then 'UTTAR PRADESH'
              when state_raw in ('CHATTISGARH', 'CHHATISGARH') then 'CHHATTISGARH'
              when state_raw = 'GUJRAT' then 'GUJARAT'
              when state_raw in ('HIMACHAL', 'HP') then 'HIMACHAL PRADESH'
              when state_raw = 'ORISSA' then 'ODISHA'
              when state_raw in ('J&K', 'JAMMU AND KASHMIR') then 'JAMMU & KASHMIR'
              else state_raw end state_f,
         case when radmin_raw is null then 'UNMAPPED'
              when radmin_raw = 'RAJ RANJHAN JHA' then 'RAJ RANJAN JHA'
              when radmin_raw = 'AWDESH' then 'AWADHESH'
              when radmin_raw in ('DEBASHIS', 'DEBASIS MOHNTY') then 'DEBASIS MOHANTY'
              else radmin_raw end radmin_f
  from j0)
select j.ID, j.SOURCE, j.XL_ROW_NO, null::varchar as FH_BILL_ID, j.BILL_NO, j.BILL_MONTH, j.zone_f as ZONE, j.state_f as STATE, null::varchar as CITY, null::varchar as CLUSTER,
       j.ST_CD, j.ST_NM, coalesce(j.hier_person, j.radmin_f) as R_ADMIN,                            -- HIER
       j.CA_NUMBER, j.DEPT_NAME, j.TYPE_OF_BILL, j.STORE_OPEN_DATE, j.elec_conn_date as ELEC_CONN_DATE,
       coalesce(j.BGT_LOAD, j.lm_bgt) as BGT_LOAD, coalesce(j.SANCTION_LOAD, j.lm_sanc) as SANCTION_LOAD, coalesce(j.ACT_LOAD, j.lm_act) as ACT_LOAD,
       j.OP_DATE, j.CL_DATE, j.BILL_GNR_DATE, j.BILL_SUBMIT_DATE, j.DUE_DATE,
       j.AMOUNT, j.UNITS_KWH, j.ACT_CONSUMPTION_KVA,
       iff(j.POWER_FACTOR_RAW > 0 and j.POWER_FACTOR_RAW <= 1, j.POWER_FACTOR_RAW, null) as POWER_FACTOR,
       coalesce(nullif(j.SQ_FT, 0), j.area) as SQ_FT,
       round(j.AMOUNT / nullif(coalesce(nullif(j.SQ_FT, 0), j.area), 0), 2) as AMT_PER_SQFT,
       j.FIXED_CHARGE, j.ENERGY_CHARGE, j.ELEC_DUTY_TAX, j.PENALTY_ARREAR, j.UNIT_RATE, j.REBATE_AMOUNT, j.PAD_AMOUNT,
       case when not j.received then 'NO BILL'
            when j.POWER_FACTOR_RAW is null or j.POWER_FACTOR_RAW = 0 then 'MISSING'
            when j.POWER_FACTOR_RAW < 0.9 then '< 0.9' when j.POWER_FACTOR_RAW <= 1 then '0.9 - 1.0' else '> 1 (CHECK)' end as PF_BAND,
       null::varchar as APPROVAL_STATUS, null::varchar as SAP_DOC, null::date as SAP_BOOKED_DATE, j.paid_dt as PAID_DATE, null::varchar as PAY_DOC,
       case when j.paid then 'PAID'
            when j.submitted then 'SUBMITTED - PAYMENT PENDING'
            when j.received then 'RECEIVED - NOT SUBMITTED'
            else 'NO BILL' end as PROCESS_STAGE,
       iff(j.submitted, coalesce(j.AMOUNT, 0), 0) as PROCESSED_AMT,
       iff(j.paid, coalesce(j.PAD_AMOUNT, j.AMOUNT, 0), 0) as PAID_AMT,
       datediff(day, j.BILL_GNR_DATE, j.BILL_SUBMIT_DATE) as SUBMIT_DAYS,
       iff(j.BILL_SUBMIT_DATE is null, null, datediff(day, j.BILL_SUBMIT_DATE, coalesce(j.paid_dt, current_date()))) as PROCESS_DAYS,
       iff(j.received and j.BILL_GNR_DATE is not null and (not j.submitted or datediff(day, j.BILL_GNR_DATE, j.BILL_SUBMIT_DATE) > 1), 'Y', 'N') as SUBMIT_GAP,
       iff(j.BILL_SUBMIT_DATE is not null and not j.paid and datediff(day, j.BILL_SUBMIT_DATE, current_date()) > 2, 'Y', 'N') as PROCESS_GAP,
       dateadd(day, 2, j.BILL_SUBMIT_DATE) as PROCESS_TARGET_DATE,
       iff(j.received and j.DUE_DATE < coalesce(j.paid_dt, current_date()) and not (j.paid and j.paid_dt is null), datediff(day, j.DUE_DATE, coalesce(j.paid_dt, current_date())), 0) as DAYS_PAST_DUE,
       j.REMARKS, j.LOADED_AT as LAST_REFRESHED, j.POWER_FACTOR_RAW,
       iff(j.received, 1, 0) as IS_RECEIVED, iff(j.submitted, 1, 0) as IS_SUBMITTED, iff(j.paid, 1, 0) as IS_PAID
from j;

-- 2. After-check: same rows; only R_ADMIN differs (expect changed_other_cols = 0).
-- select count(*) rows_,
--        count_if(n.R_ADMIN is distinct from b.R_ADMIN) changed_r_admin
-- from V2RETAIL.SILVER.VW_ELEC_BILL_ALL n join V2RETAIL.SILVER.VW_ELEC_BILL_ALL_BAK_20261209 b on b.ID = n.ID;
-- select (select count(*) from (select * exclude R_ADMIN from V2RETAIL.SILVER.VW_ELEC_BILL_ALL
--         minus select * exclude R_ADMIN from V2RETAIL.SILVER.VW_ELEC_BILL_ALL_BAK_20261209)) changed_other_cols;
-- After the next hh:20 run: select R_ADMIN, count(*), count(distinct ST_CD) from V2RETAIL.GOLD.ELEC_BILL_DETAIL group by 1 order by 2 desc;

-- ROLLBACK (no data is deleted; only the view goes back to the register names):
--   create or replace view V2RETAIL.SILVER.VW_ELEC_BILL_ALL copy grants as
--   select * from V2RETAIL.SILVER.VW_ELEC_BILL_ALL_BAK_20261209;
--   The next hh:20 run rebuilds GOLD.ELEC_BILL_DETAIL with the old names. Today's rows are also kept in
--   GOLD.ELEC_BILL_DETAIL_BAK_20261209.
-- =====================================================================================================
