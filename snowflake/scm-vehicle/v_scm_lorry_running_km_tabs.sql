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
-- 16-Dec-2026 piyush (user: "some vehicles show 0 km while they are moving"; root cause in BRONZE.SCM_GPS_DAILY_KM, which
--   the GPS app reloads whole at ~02:31 and ~12:00 IST): the 02:31 load carries yesterday WITHOUT iAlert km, so lorries
--   tracked by iAlert fall back to Track360 = ~0 km; 14-Dec Track360 itself failed (LOW confidence, negative odometer) on
--   48.4 % of the fleet, just under the 50 % rule. Two more flags, both not counted as hold / running (like the two above):
--   * GPS PENDING: HOLD, the lorry had iAlert km in the 7 days before, but the day's km is not from iAlert (iAlert km not
--     loaded yet) - becomes RUNNING / HOLD by itself once the GPS app loads iAlert for the day
--   * GPS DOUBTFUL: HOLD, but the GPS row contradicts itself: 1 h or more in motion, LOW confidence or a negative odometer
--   SAP gate exits (YWM_GENR, BRONZE.ZGEHD) are shown, not used to clear a hold (an exit is a document time and the GPS
--   showed 0 motion on most such days): HOLD + an exit = HOLD_CHECK 'CHECK - SAP GATE EXIT BUT GPS UNDER 30 KM'.
--   New columns at the end: IALERT_LORRY (Y/N), SAP_GATE_EXITS, SAP_FIRST_EXIT (HH:MI of the first exit that day).
--   DC_HUB / HUB_STORE now read GPSFIX with their filters (one copy of the logic instead of three, same rows).
--   16-Dec-2026 (2): iAlert turned out NOT to be a daily feed (bulk only for 13 and 14-Dec, 0-6 rows other days), so a
--   lorry flagged PENDING stayed out of the hold count for days. GPS PENDING now applies only to the newest completed day
--   (yesterday); once the next day is in, a lorry still without iAlert km follows the normal rules (HOLD / DOUBTFUL).
--   Old DDL: backup/V_SCM_LORRY_RUNNING_KM_*_20261216_before_gpspending.sql. SAP has no actual km (ZGEHD KMBEGIN = route
--   distance, KMEND never filled).
-- 17-Dec-2026 piyush (user: "16-Dec shows 9.3K km"): every GPS load (~02:31 and ~12:00 IST) also carries the CURRENT day up
--   to the load time (16-Dec: 524 km in the 02:30 load, 10,052 km in the 12:00 load), and the 17-Dec 02:31 load never ran,
--   so 16-Dec sat in the report as a full day with half its km (DC-HUB 9,259 km, 20 false GPS PENDING). New flag, first:
--   * GPS DAY NOT COMPLETE: every row of a day on or after the date of the last GPS load (BRONZE.SCM_GPS_DAILY_KM.LOADED_AT,
--     IST): the day was still running when it was loaded. Not counted (like the flags above); GPS_KM_RAW shows the km so far.
--     Becomes RUNNING / HOLD by itself after the next morning load. GPS PENDING's "newest completed day" = load date - 1.
--   Checked and NOT added: rejecting 600-1000 km days with 0 motion - all 84 such rows are track360_flagged LOW with 0 motion
--   (Track360 marks every >600 km day so), the same lorries run 500-600 km the days around them: real long-haul days.
--   Old DDL: backup/V_SCM_LORRY_RUNNING_KM_*_20261217_before_daynotcomplete.sql.
-- 28-Dec-2026 (V64150: "include the hold days" in the productivity): in DC_HUB / HUB_STORE a HOLD / NO GPS day now has its full
--   budget (BGT_KM = BGT_KM_PER_DAY, was 0), so Act km / BGT km over several lorries or days counts the idle days as 0 %.
--   GPS-problem days (DAY_STATUS 'GPS ...') stay out: BGT_KM 0. PRODUCTIVITY of the row and the B_ columns are unchanged.
--   GPSFIX (bi dataset scm_lorry_running_km, the ONE LINER dashboard) is NOT changed: hold days excluded there.
--   Run in Snowflake 30-Dec-2026, with the columns below. Old DDL: backup/V_SCM_LORRY_RUNNING_KM_*_20261230_before_halting.sql.
-- 30-Dec-2026 (V64150: "add the halting hour, halting location column"): three columns at the end of DC_HUB / HUB_STORE, from
--   V_SCM_LORRY_HALT_DAY (v_scm_lorry_halt_day.sql, run it first):
--   * HALTING_HRS  = the longer of the GPS halt time (CONT_HALT_HRS) and the time inside our DC / hub / store circles
--   * RUNNING_HRS  = 24 - HALTING_HRS (an estimate: GPS sends no usable motion hours, 0 on most running days)
--   * HALTING_LOCATION = each place with hours and in-out time of that day; the rest = ON ROAD / OTHER PLACE
--   Hours are blank when GPS sent no halt time (null or 0; HR55AQ4333 always 0) and the lorry was not at a known place for 23 h,
--   on a day still running, and when the km would need an average of more than 80 km/h in the running hours left.
-- EDIT THIS FILE, not an old copy.

create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX copy grants
comment = 'LORRY RUNNING KM - all dates and sizes: rows/columns of SILVER.V_SCM_LORRY_RUNNING_KM + IALERT_LORRY, SAP_GATE_EXITS, SAP_FIRST_EXIT. Not counted as hold / running: GPS DAY NOT COMPLETE (day on or after the last GPS load date - still running when loaded), GPS DATA INCOMPLETE (half the fleet or more under 30 km), GPS KM INVALID (over 1000 km), GPS PENDING (iAlert lorry whose iAlert km for the day is not loaded yet), GPS DOUBTFUL (GPS row contradicts itself). Read by masters scm-lorry-running-km(-dc-hub/-hub-store) and bi datasets scm_lorry_running_km*. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
as
with s as (
    select s.*,
           count_if(s.gps_source like 'ialert%') over (partition by s.lorry_no order by s.run_date
                                                       rows between 7 preceding and 1 preceding) as ialert_days_7,
           ld.load_day,                           -- date (IST) of the last GPS load: that day and later were not over when loaded
           dateadd(day, -1, ld.load_day) as last_day   -- the newest completed day: the only day that can be PENDING
    from V2RETAIL.SILVER.V_SCM_LORRY_RUNNING_KM s
    cross join (select to_date(max(loaded_at)) as load_day from V2RETAIL.BRONZE.SCM_GPS_DAILY_KM) ld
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
           case when s.run_date >= s.load_day then 'GPS DAY NOT COMPLETE'
                when dq.incomplete and s.day_status = 'HOLD' then 'GPS DATA INCOMPLETE'
                when s.gps_km_raw > 1000 then 'GPS KM INVALID'
                when s.day_status = 'HOLD' and s.run_date = s.last_day and s.ialert_days_7 > 0
                     and coalesce(s.gps_source, '') not like 'ialert%' then 'GPS PENDING'
                when s.day_status = 'HOLD' and (s.motion_hrs >= 1 or s.gps_confidence = 'LOW' or s.odometer < 0) then 'GPS DOUBTFUL'
           end as gps_flag
    from s
    join dq on dq.run_date = s.run_date
    left join sap on sap.lorry_key = replace(s.lorry_no, ' ', '') and sap.run_date = s.run_date
)
select * exclude (gps_flag, ialert_days_7, load_day, last_day, sap_gate_exits, sap_first_exit) replace (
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
    case gps_flag when 'GPS DAY NOT COMPLETE' then 'GPS KM FOR THE DAY STILL COMING IN (DAY NOT OVER AT THE LAST GPS LOAD) - COUNTED AFTER THE NEXT MORNING LOAD'
                  when 'GPS DATA INCOMPLETE' then 'GPS KM FOR THE DAY NOT COMPLETE IN THE SOURCE (NOT A HOLD)'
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
grant select on view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_DC_HUB copy grants
comment = 'LORRY RUNNING KM - DC to Hub: rows/columns of PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX from 14-Nov-2026, only vehicle size 32 FT MXL and 32 FT SXL. BGT_KM includes hold days (full budget), 0 only on GPS-problem days. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
as
with g as (
    select g.*, h.places,
           coalesce(greatest(nullif(g.cont_halt_hrs, 0), coalesce(round(h.place_min / 60, 1), 0)),   -- 0 = GPS sent no halt time
                    iff(h.place_min >= 1380, round(h.place_min / 60, 1), null)) as halt_h,
           round(h.place_min / 60, 1) as place_h
    from V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX g
    left join V2RETAIL.PULSE.V_SCM_LORRY_HALT_DAY h on h.run_date = g.run_date
        and h.vkey = regexp_replace(regexp_replace(upper(g.lorry_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
    where g.run_date >= '2026-11-14' and regexp_like(upper(trim(vehicle_size)), '^\\s*32\\s*(FT|FEET)\\s*(MXL|SXL)\\s*$')
),
k as (
    select g.*, iff(halt_h > 24 or day_status = 'GPS DAY NOT COMPLETE' or act_km > 80 * (24 - halt_h + 0.5), null, halt_h) as halting
    from g
)
select * exclude (places, halt_h, place_h, halting) replace (iff(startswith(day_status, 'GPS '), 0, bgt_km_per_day) as bgt_km),
       halting::number(5, 1)        as halting_hrs,
       (24 - halting)::number(5, 1) as running_hrs,
       nullif(array_to_string(array_construct_compact(
           coalesce(places, iff(hold_location like 'ON ROAD%', null, hold_location)),
           iff(halting - coalesce(place_h, 0) >= 0.5 and (places is not null or coalesce(hold_location, 'ON ROAD') like 'ON ROAD%'),
               'ON ROAD / OTHER PLACE ' || to_char(halting - coalesce(place_h, 0), 'FM990.0') || ' h', null)), ' | '), '') as halting_location
from k;

create or replace view V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_HUB_STORE copy grants
comment = 'LORRY RUNNING KM - Hub to Store: rows/columns of PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX from 14-Nov-2026, only vehicle size 20 FT and 12 FT. BGT_KM includes hold days (full budget), 0 only on GPS-problem days. Repo snowflake/scm-vehicle/v_scm_lorry_running_km_tabs.sql.'
as
with g as (
    select g.*, h.places,
           coalesce(greatest(nullif(g.cont_halt_hrs, 0), coalesce(round(h.place_min / 60, 1), 0)),   -- 0 = GPS sent no halt time
                    iff(h.place_min >= 1380, round(h.place_min / 60, 1), null)) as halt_h,
           round(h.place_min / 60, 1) as place_h
    from V2RETAIL.PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX g
    left join V2RETAIL.PULSE.V_SCM_LORRY_HALT_DAY h on h.run_date = g.run_date
        and h.vkey = regexp_replace(regexp_replace(upper(g.lorry_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
    where g.run_date >= '2026-11-14' and regexp_like(upper(trim(vehicle_size)), '^\\s*(20|12)\\s*(FT|FEET)\\b.*$')
),
k as (
    select g.*, iff(halt_h > 24 or day_status = 'GPS DAY NOT COMPLETE' or act_km > 80 * (24 - halt_h + 0.5), null, halt_h) as halting
    from g
)
select * exclude (places, halt_h, place_h, halting) replace (iff(startswith(day_status, 'GPS '), 0, bgt_km_per_day) as bgt_km),
       halting::number(5, 1)        as halting_hrs,
       (24 - halting)::number(5, 1) as running_hrs,
       nullif(array_to_string(array_construct_compact(
           coalesce(places, iff(hold_location like 'ON ROAD%', null, hold_location)),
           iff(halting - coalesce(place_h, 0) >= 0.5 and (places is not null or coalesce(hold_location, 'ON ROAD') like 'ON ROAD%'),
               'ON ROAD / OTHER PLACE ' || to_char(halting - coalesce(place_h, 0), 'FM990.0') || ' h', null)), ' | '), '') as halting_location
from k;
