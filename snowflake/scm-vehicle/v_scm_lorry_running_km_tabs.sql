-- V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_DC_HUB / _HUB_STORE: the two tabs of WAREHOUSE > LORRY RUNNING KM
-- (masters scm-lorry-running-km-dc-hub / -hub-store, bi datasets scm_lorry_running_km_dc_hub / _hub_store, the KPI cards).
-- Rows / columns of V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM (owned by ACCOUNTADMIN, not changed here), from 14-Nov-2026:
--   DC TO HUB = 32 FT MXL / SXL, HUB TO STORE = 20 FT and 12 FT.
-- 15-Dec-2026 soumya (user: "74 vehicles running KM showing zero" - the 14-Dec GPS daily km from the Vehicle-trip-log app came
-- in far too low, so 79 of 91 lorries fell under 30 km = HOLD):
--   * GPS DATA INCOMPLETE: on a day when half the fleet or more is under 30 km (normal days 9-30 %; 14-Nov and 14-Dec only),
--     the not-running lorries are not HOLD: DAY_STATUS / HOLD_CHECK = GPS DATA INCOMPLETE, no budget, no hold count,
--     no productivity bucket - so the cards and the hold lists are not filled with false holds
--   * GPS KM INVALID: more than 1,000 GPS km in a day (Track360 LOW-confidence odometer jumps, 0 motion hours) is not
--     counted as running km: DAY_STATUS / HOLD_CHECK = GPS KM INVALID, ACT / BGT km 0, not in running or buckets
--   GPS_KM_RAW keeps the source value. When the GPS app re-sends a corrected day, the row becomes RUNNING / HOLD again by itself.
-- 15-Dec-2026 (2): V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX = the same fix over ALL dates and sizes. The main page
--   (master scm-lorry-running-km) and the ONE LINER dashboard (bi dataset scm_lorry_running_km) read it in place of
--   V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM (another role's view, not visible to PROGRAMMER_DEV_ROLE).
-- EDIT THIS FILE, not an old copy.

create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX copy grants
comment = 'LORRY RUNNING KM - all dates and sizes: rows/columns of SILVER.V_SCM_LORRY_RUNNING_KM. 15-Dec-2026: GPS DATA INCOMPLETE days (half the fleet or more under 30 km) and GPS KM INVALID (over 1000 km a day) are not counted as hold / running. Read by master scm-lorry-running-km and bi dataset scm_lorry_running_km. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
as
with dq as (   -- a day whose GPS km came in incomplete: half the fleet or more under 30 km
    select run_date, count_if(day_status <> 'RUNNING') / count(*) >= 0.5 incomplete
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM group by 1
),
x as (
    select s.*, case when dq.incomplete and s.day_status = 'HOLD' then 'GPS DATA INCOMPLETE'
                     when s.gps_km_raw > 1000 then 'GPS KM INVALID' end as gps_flag
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM s join dq on dq.run_date = s.run_date
)
select * exclude (gps_flag) replace (
    coalesce(gps_flag, day_status)              as day_status,
    iff(gps_flag is null, bgt_km, 0)            as bgt_km,
    iff(gps_flag is null, act_km, 0)            as act_km,
    iff(gps_flag is null, productivity, 0)      as productivity,
    iff(gps_flag is null, running_cnt, 0)       as running_cnt,
    iff(gps_flag is null, hold_cnt, 0)          as hold_cnt,
    iff(gps_flag is null, b_zero, 0)            as b_zero,
    iff(gps_flag is null, b_lt25, 0)            as b_lt25,
    iff(gps_flag is null, b_25_49, 0)           as b_25_49,
    iff(gps_flag is null, b_50_74, 0)           as b_50_74,
    iff(gps_flag is null, b_75_94, 0)           as b_75_94,
    iff(gps_flag is null, b_ge95, 0)            as b_ge95,
    case gps_flag when 'GPS DATA INCOMPLETE' then 'GPS KM FOR THE DAY NOT COMPLETE IN THE SOURCE (NOT A HOLD)'
                  when 'GPS KM INVALID' then 'GPS KM OVER 1000 IN A DAY - NOT POSSIBLE, NOT COUNTED'
                  else hold_reason end           as hold_reason,
    coalesce(gps_flag, hold_check)              as hold_check,
    iff(gps_flag is null, hold_run_days, 0)     as hold_run_days
)
from x;
grant select on view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_DC_HUB copy grants
comment = 'LORRY RUNNING KM - DC to Hub: rows/columns of SILVER.V_SCM_LORRY_RUNNING_KM from 14-Nov-2026, only vehicle size 32 FT MXL and 32 FT SXL. 15-Dec-2026: GPS DATA INCOMPLETE days (half the fleet or more under 30 km) and GPS KM INVALID (over 1000 km a day) are not counted as hold / running. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
as
with dq as (   -- a day whose GPS km came in incomplete: half the fleet or more under 30 km
    select run_date, count_if(day_status <> 'RUNNING') / count(*) >= 0.5 incomplete
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM group by 1
),
x as (
    select s.*, case when dq.incomplete and s.day_status = 'HOLD' then 'GPS DATA INCOMPLETE'
                     when s.gps_km_raw > 1000 then 'GPS KM INVALID' end as gps_flag
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM s join dq on dq.run_date = s.run_date
    where s.run_date >= '2026-11-14' and regexp_like(upper(trim(s.vehicle_size)), '^\\s*32\\s*(FT|FEET)\\s*(MXL|SXL)\\s*$')
)
select * exclude (gps_flag) replace (
    coalesce(gps_flag, day_status)              as day_status,
    iff(gps_flag is null, bgt_km, 0)            as bgt_km,
    iff(gps_flag is null, act_km, 0)            as act_km,
    iff(gps_flag is null, productivity, 0)      as productivity,
    iff(gps_flag is null, running_cnt, 0)       as running_cnt,
    iff(gps_flag is null, hold_cnt, 0)          as hold_cnt,
    iff(gps_flag is null, b_zero, 0)            as b_zero,
    iff(gps_flag is null, b_lt25, 0)            as b_lt25,
    iff(gps_flag is null, b_25_49, 0)           as b_25_49,
    iff(gps_flag is null, b_50_74, 0)           as b_50_74,
    iff(gps_flag is null, b_75_94, 0)           as b_75_94,
    iff(gps_flag is null, b_ge95, 0)            as b_ge95,
    case gps_flag when 'GPS DATA INCOMPLETE' then 'GPS KM FOR THE DAY NOT COMPLETE IN THE SOURCE (NOT A HOLD)'
                  when 'GPS KM INVALID' then 'GPS KM OVER 1000 IN A DAY - NOT POSSIBLE, NOT COUNTED'
                  else hold_reason end           as hold_reason,
    coalesce(gps_flag, hold_check)              as hold_check,
    iff(gps_flag is null, hold_run_days, 0)     as hold_run_days
)
from x;

create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_HUB_STORE copy grants
comment = 'LORRY RUNNING KM - Hub to Store: rows/columns of SILVER.V_SCM_LORRY_RUNNING_KM from 14-Nov-2026, only vehicle size 20 FT and 12 FT. 15-Dec-2026: GPS DATA INCOMPLETE days (half the fleet or more under 30 km) and GPS KM INVALID (over 1000 km a day) are not counted as hold / running. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
as
with dq as (   -- a day whose GPS km came in incomplete: half the fleet or more under 30 km
    select run_date, count_if(day_status <> 'RUNNING') / count(*) >= 0.5 incomplete
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM group by 1
),
x as (
    select s.*, case when dq.incomplete and s.day_status = 'HOLD' then 'GPS DATA INCOMPLETE'
                     when s.gps_km_raw > 1000 then 'GPS KM INVALID' end as gps_flag
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM s join dq on dq.run_date = s.run_date
    where s.run_date >= '2026-11-14' and regexp_like(upper(trim(s.vehicle_size)), '^\\s*(20|12)\\s*(FT|FEET)\\b.*$')
)
select * exclude (gps_flag) replace (
    coalesce(gps_flag, day_status)              as day_status,
    iff(gps_flag is null, bgt_km, 0)            as bgt_km,
    iff(gps_flag is null, act_km, 0)            as act_km,
    iff(gps_flag is null, productivity, 0)      as productivity,
    iff(gps_flag is null, running_cnt, 0)       as running_cnt,
    iff(gps_flag is null, hold_cnt, 0)          as hold_cnt,
    iff(gps_flag is null, b_zero, 0)            as b_zero,
    iff(gps_flag is null, b_lt25, 0)            as b_lt25,
    iff(gps_flag is null, b_25_49, 0)           as b_25_49,
    iff(gps_flag is null, b_50_74, 0)           as b_50_74,
    iff(gps_flag is null, b_75_94, 0)           as b_75_94,
    iff(gps_flag is null, b_ge95, 0)            as b_ge95,
    case gps_flag when 'GPS DATA INCOMPLETE' then 'GPS KM FOR THE DAY NOT COMPLETE IN THE SOURCE (NOT A HOLD)'
                  when 'GPS KM INVALID' then 'GPS KM OVER 1000 IN A DAY - NOT POSSIBLE, NOT COUNTED'
                  else hold_reason end           as hold_reason,
    coalesce(gps_flag, hold_check)              as hold_check,
    iff(gps_flag is null, hold_run_days, 0)     as hold_run_days
)
from x;
