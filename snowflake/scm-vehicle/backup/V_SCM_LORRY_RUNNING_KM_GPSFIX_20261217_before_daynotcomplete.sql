create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX(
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
	GPS_CONFIDENCE,
	IALERT_LORRY,
	SAP_GATE_EXITS,
	SAP_FIRST_EXIT
) COMMENT='LORRY RUNNING KM - all dates and sizes: rows/columns of SILVER.V_SCM_LORRY_RUNNING_KM + IALERT_LORRY, SAP_GATE_EXITS, SAP_FIRST_EXIT. Not counted as hold / running: GPS DATA INCOMPLETE (half the fleet or more under 30 km), GPS KM INVALID (over 1000 km), GPS PENDING (iAlert lorry whose iAlert km for the day is not loaded yet), GPS DOUBTFUL (GPS row contradicts itself). Read by masters scm-lorry-running-km(-dc-hub/-hub-store) and bi datasets scm_lorry_running_km*. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
 as
with s as (
    select s.*,
           count_if(s.gps_source like 'ialert%') over (partition by s.lorry_no order by s.run_date
                                                       rows between 7 preceding and 1 preceding) as ialert_days_7,
           max(s.run_date) over () as last_day    -- the newest completed day (yesterday): the only day that can be PENDING
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM s
),
dq as (   -- a day whose GPS km came in incomplete: half the fleet or more under 30 km
    select run_date, count_if(day_status <> 'RUNNING') / count(*) >= 0.5 as incomplete
    from s group by 1
),
sap as (  -- SAP gate exits (YWM_GENR, BRONZE.ZGEHD) of the lorry on the day: shown, not used to clear a hold
    select upper(replace(lrno, ' ', '')) as lorry_key, try_to_date(exdate, 'YYYYMMDD') as run_date,
           count(distinct pcode || '-' || extime) as exits, min(extime) as first_exit
    from V2RETAIL.BRONZE.ZGEHD
    where exdate >= '20261001' and try_to_date(exdate, 'YYYYMMDD') is not null and nullif(trim(lrno), '') is not null
    group by 1, 2
),
x as (
    select s.*, sap.exits as sap_gate_exits,
           iff(sap.first_exit is null, null, substr(lpad(sap.first_exit, 6, '0'), 1, 2) || ':' || substr(lpad(sap.first_exit, 6, '0'), 3, 2)) as sap_first_exit,
           case when dq.incomplete and s.day_status = 'HOLD' then 'GPS DATA INCOMPLETE'
                when s.gps_km_raw > 1000 then 'GPS KM INVALID'
                when s.day_status = 'HOLD' and s.run_date = s.last_day and s.ialert_days_7 > 0
                     and coalesce(s.gps_source, '') not like 'ialert%' then 'GPS PENDING'
                when s.day_status = 'HOLD' and (s.motion_hrs >= 1 or s.gps_confidence = 'LOW' or s.odometer < 0) then 'GPS DOUBTFUL'
           end as gps_flag
    from s
    join dq on dq.run_date = s.run_date
    left join sap on sap.lorry_key = replace(s.lorry_no, ' ', '') and sap.run_date = s.run_date
)
select * exclude (gps_flag, ialert_days_7, last_day, sap_gate_exits, sap_first_exit) replace (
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
                  when 'GPS PENDING' then 'IALERT GPS KM FOR THE DAY NOT LOADED YET (NOT A HOLD) - RE-CHECKED AT EVERY GPS LOAD'
                  when 'GPS DOUBTFUL' then 'GPS DATA BROKEN FOR THE DAY (MOTION WITHOUT KM / LOW CONFIDENCE / BAD ODOMETER) - NOT COUNTED'
                  else hold_reason end           as hold_reason,
    coalesce(gps_flag, iff(day_status = 'HOLD' and sap_gate_exits > 0, 'CHECK - SAP GATE EXIT BUT GPS UNDER 30 KM', hold_check)) as hold_check,
    iff(gps_flag is null, hold_run_days, 0)     as hold_run_days
),
    iff(ialert_days_7 > 0, 'Y', 'N')            as ialert_lorry,
    coalesce(sap_gate_exits, 0)                 as sap_gate_exits,
    sap_first_exit
from x;
