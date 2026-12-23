create or replace view V_SCM_LORRY_RUNNING_KM_DC_HUB(
	RUN_DATE,
	MONTH_START,
	MONTH_NAME,
	LORRY_NO,
	VEH_MODEL,
	REG_DATE,
	USE_TYPE,
	VEHICLE_SIZE,
	TANK_SIZE,
	TPT,
	DAY_STATUS,
	BGT_KM_PER_DAY,
	BGT_KM,
	ACT_KM,
	GPS_KM_RAW,
	PRODUCTIVITY,
	LORRY_CNT,
	RUNNING_CNT,
	HOLD_CNT,
	B_ZERO,
	B_LT25,
	B_25_49,
	B_50_74,
	B_75_94,
	B_GE95,
	LAST_REFRESHED,
	HOLD_REASON,
	HOLD_CHECK,
	HOLD_RUN_DAYS,
	HOLD_LOCATION,
	GPS_HALT_REMARK,
	GEOFENCE_TYPE,
	GEOFENCE_CODE,
	HALT_HRS,
	MOTION_HRS,
	IDLE_HRS,
	STOP_HRS,
	CONT_HALT_HRS,
	AVG_SPEED,
	MAX_SPEED,
	ODOMETER,
	GPS_SOURCE,
	GPS_CONFIDENCE
) COMMENT='LORRY RUNNING KM - DC to Hub: rows/columns of SILVER.V_SCM_LORRY_RUNNING_KM from 14-Nov-2026, only vehicle size 32 FT MXL and 32 FT SXL. 15-Dec-2026: GPS DATA INCOMPLETE days (half the fleet or more under 30 km) and GPS KM INVALID (over 1000 km a day) are not counted as hold / running. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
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
