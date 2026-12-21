-- =====================================================================================================
-- EQUIPMENT DASHBOARD: FIXES FROM HARSH'S CHECKS                                         09-Dec-2026
-- Approved by Shubham 10-Dec-2026 09:13.
-- PART 1 applied 10-Dec-2026 ~09:25 IST as PROGRAMMER_DEV_ROLE. Seen after the run: backup 4,168 rows,
--   0 diff; new view 4,168 rows, 72 changed, 9 stores from zonal manager, unmapped 0; 16 grant rows
--   kept. SILVER.VW_EQUIP_STORE then shows AC / Light / UPS / DG / Panel with full names only, except
--   AC '-' (HU69), '#N/A' (DH24), Light AJAY 245 (HW49), UPS AJAY 3 (HW49, HP19).
-- PART 2 applied 10-Dec-2026 after Shubham moved VW_EQUIP_STORE_APP to PROGRAMMER_DEV_ROLE. Seen:
--   dashboard clone 33,468 rows = live; backup view equals live on every column except OPEN_ISSUE_DETAIL,
--   whose order for issues with equal ageing changes from run to run (seen on live alone), so the checks
--   use hash_agg(* exclude (LAST_REFRESHED, OPEN_ISSUE_DETAIL)). After: non-servo identical; servo 274
--   rows / 246 stores / 259 units, 13 UNMAPPED; 16 grant rows kept. Servo owners: DEVI PRASAD 141
--   stores, NEERAJ KUMAR MISHRA 110, NEERAJ 2 (HJ22 no zone, HK05 not in store hierarchy), blank 1
--   (V57480, not a store code).
-- Harsh Yadav (Admin) checked the live Equipment Dashboard on 09-Dec and found:
--   (a) short / old owner names (SATISH, AJAY, NEERAJ, #N/A) on Online UPS, Light, DG, Panel, ... next to
--       the full names (SATISH RAWAT, NEERAJ KUMAR MISHRA, ...);
--   (b) SERVO rows with the store name under "Store code", the code under "Store name", state UNMAPPED
--       and R.Admin blank.
-- -----------------------------------------------------------------------------------------------------
-- (a) CAUSE: a few new stores have no TERRITORY_CODE in GOLD.DIM_ORG_STORE_HIERARCHY (they still carry
--     old zone codes Z1 / Z3 / Z4 / Z5, not T1-Z5 etc.), so the admin hierarchy has no owner for them
--     (TERRITORY PENDING) and the dashboard falls back to the old Excel master's short names.
--     FIX: a store with no territory takes it from its zonal manager, when every store of that zonal
--     manager is in one territory (true for all of them today: Krishan Kumar, Arun Nardia, Gaurav
--     Kaushik = T1 only; Indra Kumar Mishra = T2 only). MAPPED_BY says 'TERRITORY FROM ZONAL MANAGER'.
--     A real TERRITORY_CODE always wins. This also covers future new stores (Harsh 08-Dec: "manager's
--     name should be updated automatically whenever a new store is opened under T1 or T2").
--     Tested read-only 09-Dec: 4,168 rows before and after; 72 rows change = 9 stores x 8 functions:
--     H051, HB73, HJ30, HW48, HW50, HW51, HW53 -> T1;  HX13, HX14 -> T2.  TERRITORY PENDING 370 -> 298
--     rows. Stores with no zone at all (HW49, HP19, HU69, DH24, ...) and hubs / DCs stay pending.
--     Dashboard, from today's data: Light SATISH 1,107 units -> PUNIT; Online UPS SATISH 22 -> PUNIT;
--     DG / Panel NEERAJ -> NEERAJ KUMAR MISHRA; AC SATISH -> SATISH RAWAT; AC AJAY -> RAJ RANJAN JHA;
--     CCTV / inverter / UPS AJAY -> AJAY KUMAR SINGH; DG running -> NEERAJ KUMAR MISHRA / DEVI PRASAD.
--     Left as is: Light AJAY 245 and UPS AJAY 3 (HW49 Laketown, HP19 Malerkotla: no zone, inactive).
--
-- (b) CAUSE: SERVO MASTER.xlsx ("Add Report / Master" upload) has two headings the wrong way round: the
--     column read as ST holds a short store name (AKBRPR, KHTM), the one read as ST_NM holds the code
--     (HU48, HT16), in 257 of 261 rows. SILVER.VW_EQUIP_STORE_APP takes the code from ST, so most servo
--     stores fail its 3-6 character code check and are dropped, and the rest show a name as code.
--     FIX: code from ST_NM, and no name from this sheet (its short names would replace the proper names
--     of the same stores on other equipment; tested: 1,414 rows). One line of the view.
--     Tested read-only 09-Dec: every non-SERVO row identical (hash_agg equal, 0 rows differ);
--     SERVO 97 rows / 67 stores / 77 units -> 274 rows / 246 stores / 259 units; 13 servo rows still
--     UNMAPPED state (code not in DIM_STORE_V2), 4 without a name. R.Admin for servo then comes from the
--     hierarchy (DG / panel / servo / transformer: NEERAJ KUMAR MISHRA T1, DEVI PRASAD T2).
--     If Admin later corrects the headings in the Excel and re-uploads, this line must go back, or code
--     and name swap again. No upload has reached Snowflake since 25-Nov (BRONZE.ROUTING_APP_RAW last
--     loaded 26-Nov 07:53 IST), so that cannot happen until that loader runs again.
-- -----------------------------------------------------------------------------------------------------
-- OBJECTS
--   SILVER.VW_ADMIN_HIER_STORE_FUNC              replaced, same 16 columns, COPY GRANTS (owner already
--                                                PROGRAMMER_DEV_ROLE)
--   SILVER.VW_ADMIN_HIER_STORE_FUNC_BAK_20261209 new view = today's logic, word for word
--   SILVER.VW_EQUIP_STORE_APP                    replaced, same 32 columns, COPY GRANTS
--   SILVER.VW_EQUIP_STORE_APP_BAK_20261209       new view = today's logic, word for word (get_ddl 09-Dec;
--                                                tested: same hash_agg as live, 33,424 rows)
--   GOLD.EQUIP_DASHBOARD_BAK_20261209            new zero-copy clone of the dashboard table
--   Nothing is dropped, deleted or truncated.
--
-- BEFORE RUNNING PART 2: SILVER.VW_EQUIP_STORE_APP is owned by ACCOUNTADMIN. It needs to move to
--   PROGRAMMER_DEV_ROLE with grants kept (as done for VW_EQUIP_STORE on 08-Dec):
--   grant ownership on view V2RETAIL.SILVER.VW_EQUIP_STORE_APP to role PROGRAMMER_DEV_ROLE copy current grants;
--   Part 1 can run without it.
-- Role: PROGRAMMER_DEV_ROLE, warehouse WH_SAP_LOAD. The dashboard picks both up at the next hourly run
-- (TASK_EQUIP_DASHBOARD_REFRESH, hh:05). The V2Pulse Admin Hierarchy pages show part 1 at once.
-- =====================================================================================================

use role PROGRAMMER_DEV_ROLE;
use warehouse WH_SAP_LOAD;

-- =====================================================================================================
-- PART 1: TERRITORY FROM THE ZONAL MANAGER (admin hierarchy)
-- =====================================================================================================

-- 1.0 Backup view = today's logic
create view if not exists V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC_BAK_20261209
    comment = 'Backup of SILVER.VW_ADMIN_HIER_STORE_FUNC logic before territory-from-zonal-manager, 09-Dec-2026. Keep; do not drop.'
as
with site as (
    select ST_CD, max(ST_NM) as ST_NM, max(STATE) as STATE, max(SITE_TYPE) as SITE_TYPE
    from V2RETAIL.GOLD.ADMIN_HIER_SITE group by ST_CD
),
st as (
    select h.STORE_CODE as ST_CD, coalesce(ss.ST_NM, h.STORE_NAME) as ST_NM,
           coalesce(a.STATE, h.STORE_STATE, ss.STATE) as STATE,
           iff(ss.ST_CD is not null, true, h.STORE_IS_ACTIVE) as IS_ACTIVE,
           coalesce(ss.SITE_TYPE, 'STORE') as SITE_TYPE,
           h.TERRITORY_CODE as TERRITORY, h.TERRITORY_EMP_NAME as TERRITORY_HEAD,
           h.ZONE_CODE as ZONE, h.ZONE_EMP_NAME as ZONAL_NAME,
           h.CLUSTER_CODE as CLUSTER, h.CLUSTER_EMP_NAME as CM_NAME
    from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY h
    left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.STORE_CODE = h.STORE_CODE
    left join site ss on ss.ST_CD = h.STORE_CODE
    union all
    select s.ST_CD, s.ST_NM, s.STATE, true, s.SITE_TYPE, null, null, null, null, null, null
    from site s
    where not exists (select 1 from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY h where h.STORE_CODE = s.ST_CD)
)
select st.ST_CD, st.ST_NM, st.STATE, st.IS_ACTIVE, st.SITE_TYPE,
       st.TERRITORY, st.TERRITORY_HEAD, st.ZONE, st.ZONAL_NAME, st.CLUSTER, st.CM_NAME,
       f.FUNCTION_CODE, f.FUNCTION_NAME, f.SORT_NO,
       coalesce(x.PERSON, r.PERSON) as PERSON,
       case when x.ST_CD is not null then 'SITE'
            when r.PERSON is not null then 'TERRITORY RULE'
            when st.TERRITORY is null then 'TERRITORY PENDING'
            else 'NOT MAPPED' end as MAPPED_BY
from st
cross join V2RETAIL.GOLD.ADMIN_HIER_FUNCTION f
left join site sc on sc.ST_CD = st.ST_CD
left join V2RETAIL.GOLD.ADMIN_HIER_SITE x on x.ST_CD = st.ST_CD and x.FUNCTION_CODE = f.FUNCTION_CODE
left join V2RETAIL.GOLD.ADMIN_HIER_RULE r on r.FUNCTION_CODE = f.FUNCTION_CODE and r.TERRITORY = st.TERRITORY
                                         and sc.ST_CD is null;

-- Check: diff_rows = 0 and live_rows = backup_rows before going on.
select (select count(*) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC)             as live_rows,
       (select count(*) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC_BAK_20261209) as backup_rows,
       (select count(*) from (select * from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
                              minus select * from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC_BAK_20261209)) as diff_rows;

-- 1.1 The change (lines marked -- 05)
create or replace view V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC copy grants
comment = 'Admin function-wise hierarchy, long form: every store / site x admin function -> person. Territory, heads, zone, cluster live from GOLD.DIM_ORG_STORE_HIERARCHY (a store with no territory takes its zonal manager''s territory when all that manager''s stores are in one territory, 09-Dec-2026); function owners from GOLD.ADMIN_HIER_RULE; HO / DC / hub sites from GOLD.ADMIN_HIER_SITE.'
as
with site as (
    select ST_CD, max(ST_NM) as ST_NM, max(STATE) as STATE, max(SITE_TYPE) as SITE_TYPE
    from V2RETAIL.GOLD.ADMIN_HIER_SITE group by ST_CD
),
zt as (                                                                                         -- 05
    -- zonal managers whose stores are all in ONE territory (today: every zonal manager)         -- 05
    select upper(trim(ZONE_EMP_NAME)) as ZN, min(TERRITORY_CODE) as TERRITORY                   -- 05
    from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY                                                  -- 05
    where TERRITORY_CODE in ('T1', 'T2') and nullif(trim(ZONE_EMP_NAME), '') is not null        -- 05
    group by 1 having count(distinct TERRITORY_CODE) = 1                                         -- 05
),                                                                                              -- 05
st as (
    select h.STORE_CODE as ST_CD, coalesce(ss.ST_NM, h.STORE_NAME) as ST_NM,
           coalesce(a.STATE, h.STORE_STATE, ss.STATE) as STATE,
           iff(ss.ST_CD is not null, true, h.STORE_IS_ACTIVE) as IS_ACTIVE,
           coalesce(ss.SITE_TYPE, 'STORE') as SITE_TYPE,
           coalesce(h.TERRITORY_CODE, zt.TERRITORY) as TERRITORY, h.TERRITORY_EMP_NAME as TERRITORY_HEAD,   -- 05
           h.ZONE_CODE as ZONE, h.ZONE_EMP_NAME as ZONAL_NAME,
           h.CLUSTER_CODE as CLUSTER, h.CLUSTER_EMP_NAME as CM_NAME,
           (h.TERRITORY_CODE is null and zt.TERRITORY is not null) as TERRITORY_FROM_ZONE                  -- 05
    from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY h
    left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.STORE_CODE = h.STORE_CODE
    left join site ss on ss.ST_CD = h.STORE_CODE
    left join zt on zt.ZN = upper(trim(h.ZONE_EMP_NAME))                                        -- 05
    union all
    select s.ST_CD, s.ST_NM, s.STATE, true, s.SITE_TYPE, null, null, null, null, null, null, false         -- 05
    from site s
    where not exists (select 1 from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY h where h.STORE_CODE = s.ST_CD)
)
select st.ST_CD, st.ST_NM, st.STATE, st.IS_ACTIVE, st.SITE_TYPE,
       st.TERRITORY, st.TERRITORY_HEAD, st.ZONE, st.ZONAL_NAME, st.CLUSTER, st.CM_NAME,
       f.FUNCTION_CODE, f.FUNCTION_NAME, f.SORT_NO,
       coalesce(x.PERSON, r.PERSON) as PERSON,
       case when x.ST_CD is not null then 'SITE'
            when r.PERSON is not null and st.TERRITORY_FROM_ZONE then 'TERRITORY FROM ZONAL MANAGER'      -- 05
            when r.PERSON is not null then 'TERRITORY RULE'
            when st.TERRITORY is null then 'TERRITORY PENDING'
            else 'NOT MAPPED' end as MAPPED_BY
from st
cross join V2RETAIL.GOLD.ADMIN_HIER_FUNCTION f
left join site sc on sc.ST_CD = st.ST_CD
left join V2RETAIL.GOLD.ADMIN_HIER_SITE x on x.ST_CD = st.ST_CD and x.FUNCTION_CODE = f.FUNCTION_CODE
left join V2RETAIL.GOLD.ADMIN_HIER_RULE r on r.FUNCTION_CODE = f.FUNCTION_CODE and r.TERRITORY = st.TERRITORY
                                         and sc.ST_CD is null;

-- 1.2 Check: new_rows 4,168; changed_rows 72; stores_from_zonal_manager 9; unmapped_should_be_0 = 0.
select (select count(*) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC) as new_rows,
       (select count(*) from (select * from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
                              minus select * from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC_BAK_20261209)) as changed_rows,
       (select count(distinct ST_CD) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
         where MAPPED_BY = 'TERRITORY FROM ZONAL MANAGER') as stores_from_zonal_manager,
       (select count(*) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
         where IS_ACTIVE and TERRITORY in ('T1', 'T2') and PERSON is null) as unmapped_should_be_0;

-- =====================================================================================================
-- PART 2: SERVO CODE (needs the ownership move above)
-- =====================================================================================================

-- 2.0 Backups
create table if not exists V2RETAIL.GOLD.EQUIP_DASHBOARD_BAK_20261209
    clone V2RETAIL.GOLD.EQUIP_DASHBOARD;
comment on table V2RETAIL.GOLD.EQUIP_DASHBOARD_BAK_20261209 is
    'Backup before the 09-Dec-2026 fixes (territory from zonal manager, servo code). Keep; do not drop.';

create view if not exists V2RETAIL.SILVER.VW_EQUIP_STORE_APP_BAK_20261209
    comment = 'Backup of SILVER.VW_EQUIP_STORE_APP logic before the servo code fix, 09-Dec-2026. Keep; do not drop.'
as
with
td as (select convert_timezone('Asia/Kolkata', current_timestamp())::date d),
rd as (select dateadd(day, -1, (select d from td)) d),
cur as (select upper(to_char((select d from rd), 'MON-YY')) m, date_trunc('month', (select d from rd)) ms),
pb as (select upper(trim(ST_CODE)) st, max(ST_NAME) st_nm, max(F_ADMIN) radm, max(try_to_date(ST_OP_DATE, 'DD-MM-YYYY')) od from V2RETAIL.PULSE.V_UR_ADMIN_PANNEL_CHECKLIST_GAP_REPORT__SUMMARY where regexp_like(trim(ST_CODE), '^[A-Za-z0-9]{3,6}$') group by 1),
tot as (
  select 'AC' eq, upper(trim(SITE_CODE)) st, max(ST_NAME) st_nm, max(REGIONAL_ADMIN_NAME) radm, sum(try_to_number(replace(TTL_MACHINE, ',', ''))) qty
    from V2RETAIL.PULSE.V_UR_ADMIN_STORE_WISE_AC_DETAILS__PAN_INDIA_STORE where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'AIR CURTAIN', upper(trim(ST_CODE)), max(ST_NAME), max(F_ADMIN), sum(try_to_number(PHY_QTY))
    from V2RETAIL.PULSE.V_UR_ADMIN_AIR_CURTAIN_MASTER__AIR_CURTAIN_MASTER where regexp_like(trim(ST_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'CCTV', upper(trim(ST_CD)), max(ST_NM), null, sum(try_to_number(replace(NORNAL_CAM_IP_CAM, ',', '')))
    from V2RETAIL.PULSE.V_UR_ADMIN_PAN_INDIA_CCTV_MASTER__PAN_INDIA_CCTV_DATA_2026 where regexp_like(trim(ST_CD), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'DG', coalesce(nullif(upper(trim(ST_CD)), ''), 'NO STORE CODE'), max(ST_NM), null, sum(DG_ROWS)
    from V2RETAIL.PULSE.V_DG_SERVICE_DASHBOARD_BI group by 1, 2
  union all select 'ONLINE UPS', upper(trim(SITE_CODE)), max(ST_NAME), max(R_ADMINS), sum(try_to_number(TTL_UPS))
    from V2RETAIL.PULSE.V_UR_ADMIN_UPS_MASTER__MAIN where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'LIGHT', upper(trim(SITE_CODE)), max(ST_NAME), max(R_ADMINS), sum(try_to_number(replace(TTL_LIGHT, ',', '')))
    from V2RETAIL.PULSE.V_UR_ADMIN_LIGHT_TRACKER__MAIN where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'SERVO', upper(trim(ST)), max(ST_NM), null, sum(coalesce(try_to_number(PHY_QTY), 1))
    from V2RETAIL.PULSE.V_UR_ADMIN_SERVO_MASTER__SERVO_MASTER where regexp_like(trim(ST), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'PANEL', st, st_nm, radm, 1 from pb),
tk0 as (
  select case
           when g = 'EQUIPMENT ISSUE' then case s when 'AC' then 'AC' when 'CCTV' then 'CCTV' when 'RO' then 'RO' when 'INVERTER' then 'INVERTER'
                                                  when 'INSIDE LIGHT' then 'LIGHT' when 'HALOGEN LIGHT' then 'LIGHT' when 'GENSET' then 'DG'
                                                  when 'SENSOMATIC' then 'SENSOMATIC' when 'ELECTRIC PANEL' then 'PANEL' when 'SERVO' then 'SERVO'
                                                  when 'AIR- CURTAIN' then 'AIR CURTAIN' else 'EQUIPMENT ISSUE' end
           when g = 'SEN-SOMATIC' then 'SENSOMATIC'
           when g is null or g = '' then 'OTHER'
           else g end eq,
         st, issue, status, m, 1 n, greatest(ceil(coalesce(try_to_decimal(bq, 12, 2), 1)), 1) q, null::varchar radm, issue_text, ageing, nullif(s, '') sub
  from (select upper(trim(ISSUESUBCATEGORY)) s, upper(trim("Group")) g,
               coalesce(nullif(upper(trim(STORECODE)), ''), 'NO STORE CODE') st, '#' || ltrim(replace("Issue #", 'I-', ''), '0') issue,
               case "Status" when 'Completed' then 'DONE' when 'Pending' then 'PENDING' when 'In Progress' then 'WIP' else upper("Status") end status,
               case when "Status" = 'Completed' then coalesce(upper(to_char(coalesce(try_to_date(COMPLETEDDATE, 'DD-Mon-YYYY'), try_to_date("Created At", 'DD-Mon-YYYY')), 'MON-YY')), 'NO MONTH') else upper(to_char(dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date), 'MON-YY')) end m,
               "Title" issue_text, BGTQTY bq, try_to_number(TASKAGEING) ageing
        from V2RETAIL.KARMA.ISSUE_REPORT where "Category" = 'ADMIN SUPPORT')),
tk as (
  select eq, st, m, sub, max(radm) radm,
         sum(iff(status = 'DONE', n, 0)) done_tickets, sum(iff(status = 'DONE' and (eq not in ('AC','DG','CCTV') or (eq = 'AC' and sub in ('AC-NOT WORKING','COOLING ISSUE')) or (eq = 'DG' and sub in ('DG NOT WORKING','DG OVER HEAT')) or (eq = 'CCTV' and sub in ('CCTV NOT WORKING'))) and not (eq = 'ONLINE UPS' and issue in ('#34802', '#35053')), q, 0)) done_qty, sum(iff(status in ('PENDING', 'WIP'), n, 0)) open_tickets,
         sum(iff(status = 'WIP' and (eq not in ('AC','DG','CCTV') or (eq = 'AC' and sub in ('AC-NOT WORKING','COOLING ISSUE')) or (eq = 'DG' and sub in ('DG NOT WORKING','DG OVER HEAT')) or (eq = 'CCTV' and sub in ('CCTV NOT WORKING'))) and not (eq = 'ONLINE UPS' and issue in ('#34802', '#35053')), q, 0)) nw_wip,
         sum(iff(status = 'PENDING' and (eq not in ('AC','DG','CCTV') or (eq = 'AC' and sub in ('AC-NOT WORKING','COOLING ISSUE')) or (eq = 'DG' and sub in ('DG NOT WORKING','DG OVER HEAT')) or (eq = 'CCTV' and sub in ('CCTV NOT WORKING'))) and not (eq = 'ONLINE UPS' and issue in ('#34802', '#35053')), q, 0)) nw_pending,
         listagg(iff(status in ('PENDING', 'WIP'), issue, null), ', ') within group (order by issue) open_issue_nos,
         listagg(iff(status in ('PENDING', 'WIP'), issue || ' | ' || coalesce(sub, '') || ' | ' || status || ' | ' || coalesce(ageing::string, '?') || ' days | ' || coalesce(issue_text, ''), null), '  ;  ') within group (order by ageing desc) open_issue_detail,
         max(iff(status in ('PENDING', 'WIP'), ageing, null)) max_open_ageing
  from tk0 group by 1, 2, 3, 4),
pr as (select column1 pid, column2 eq, column3 wk from values
        ('0edddaa6-765c-4601-9e12-3ba7f6353761', 'AC', false),
        ('490aaeed-847e-41fc-9581-a982fe310c7b', 'CCTV', false),
        ('428558e3-200d-4730-b1b6-8da04e8c4cfa', 'PANEL', false),
        ('1d501883-6493-423c-b886-441824ed04a9', 'DG', false),
        ('352b1ec9-83eb-4f15-8305-ebf8a8a3406a', 'INVERTER', false),
        ('73754822-8b7a-4871-a4e5-48ccfc5f03e9', 'ONLINE UPS', false),
        ('c6858f1e-927b-4d16-bbea-ff1ded51fa2c', 'HK', false),
        ('13f30f66-e70c-4ba8-933f-62bad5185900', 'AC FILTER', true),
        ('f3e41130-9921-4759-aa33-084d4462ac88', 'DG RUNNING', false)),
sd as (select distinct pr.eq, pr.wk, upper(trim(s.STORE_CODE)) st, s.REPORT_DATE d, s.STORE_NAME st_nm
       from V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV s join pr on pr.pid = s.PROCESS_ID
       where s.REPORT_DATE >= '2026-04-01' and regexp_like(trim(s.STORE_CODE), '^[A-Za-z0-9]{3,6}$')),
pst as (select eq, wk, st, min(first_dt) first_dt, max(last_dt) last_dt, max(st_nm) st_nm from (
  select eq, wk, st, min(d) first_dt, max(d) last_dt, max(st_nm) st_nm from sd group by 1, 2, 3 having max(d) >= dateadd(day, -90, (select d from td))
  union all select pr.eq, pr.wk, pb.st, pb.od, null, pb.st_nm from pb cross join pr) group by 1, 2, 3),
mon as (select distinct date_trunc('month', d) ms from sd where d <= (select d from rd) union select ms from cur),
grid as (select p.eq, p.wk, p.st, p.last_dt, mon.ms,
                greatest(mon.ms, p.first_dt) ps, least(last_day(mon.ms), dateadd(day, -1, (select d from td))) pe
         from pst p join mon on mon.ms >= date_trunc('month', p.first_dt)),
pm as (select g.eq, g.st, upper(to_char(g.ms, 'MON-YY')) m, g.ms,
              greatest(datediff(day, g.ps, g.pe) + 1, 0) due_d,
              count(distinct iff(sd.d between g.ps and g.pe, sd.d, null)) filled_d,
              count(distinct iff(sd.d between g.ps and g.pe, date_trunc('week', sd.d), null)) filled_w,
              g.wk, g.last_dt
       from grid g left join sd on sd.eq = g.eq and sd.st = g.st and date_trunc('month', sd.d) = g.ms
       group by g.eq, g.st, g.ms, g.ps, g.pe, g.wk, g.last_dt),
pms as (select eq, st, m,
               iff(wk, ceil(due_d / 7), due_d) due_days,
               iff(wk, least(filled_w, ceil(due_d / 7)), filled_d) filled_days,
               greatest(iff(wk, ceil(due_d / 7), due_d) - iff(wk, least(filled_w, ceil(due_d / 7)), filled_d), 0) gap_days,
               case when ms = (select ms from cur)
                      then iff(last_dt >= dateadd(day, iff(wk, -7, -1), (select d from td)), 'FILLED', 'NOT FILLED')
                    else iff(greatest(iff(wk, ceil(due_d / 7), due_d) - iff(wk, least(filled_w, ceil(due_d / 7)), filled_d), 0) = 0, 'FILLED', 'NOT FILLED') end pms_status
        from pm),
svc as (select 'DG' eq, coalesce(nullif(upper(trim(ST_CD)), ''), 'NO STORE CODE') st,
               sum(IS_SERVICE_DONE) svc_done, sum(IS_SERVICE_PENDING) svc_pending
        from V2RETAIL.PULSE.V_DG_SERVICE_DASHBOARD_BI group by 1, 2),
k0 as (select eq, st, m, sub, 1 t from tk
       union all select eq, st, (select m from cur), null, 0 from tot
       union all select eq, st, m, null, 0 from pms),
k1 as (select eq, st, m, sub, max(t) t from k0 where coalesce(try_to_date('01-' || m, 'DD-MON-YY') <= (select ms from cur), true) group by 1, 2, 3, 4),
k2 as (select eq, st, m, sub from k1 qualify t = 1 or count(sub) over (partition by eq, st, m) = 0),
k as (select eq, st, m, sub, iff(row_number() over (partition by eq, st, m order by sub nulls first) = 1, 1, 0) prim from k2),
dim as (select upper(trim(STORE_CODE)) st, max(nullif(upper(trim(STATE)), '')) state from V2RETAIL.GOLD.DIM_STORE_V2 group by 1),
nm as (select st, max(st_nm) st_nm, max(radm) radm from tot group by 1),
anm as (select st, max(st_nm) st_nm from pst group by 1)
select k.eq as EQUIPMENT, k.m as MONTH, k.st as ST_CD,
       coalesce(nm.st_nm, anm.st_nm) as ST_NM,
       upper(trim(coalesce(nm.radm, tk.radm))) as R_ADMIN,
       coalesce(dim.state, 'UNMAPPED') as STATE,
       1 as ROW_COUNT,
       tot.qty as TOTAL_QTY,
       coalesce(tk.nw_pending, 0) + coalesce(tk.nw_wip, 0) as NW_OPEN_QTY,
       coalesce(tk.nw_pending, 0) as NW_PENDING_QTY, coalesce(tk.nw_wip, 0) as NW_WIP_QTY, coalesce(tk.done_qty, 0) as NW_DONE_QTY,
       coalesce(tk.open_tickets, 0) as OPEN_TICKETS, coalesce(tk.done_tickets, 0) as DONE_TICKETS, tk.open_issue_nos as OPEN_ISSUE_NOS,
       case when coalesce(tk.nw_pending, 0) > 0 then '1. NW - PENDING'
            when coalesce(tk.nw_wip, 0) > 0 then '2. NW - WIP'
            when coalesce(tk.done_tickets, 0) > 0 then '3. NW - DONE'
            else '4. NO NW ISSUE' end as NW_STATUS,
       iff(coalesce(tk.nw_pending, 0) + coalesce(tk.nw_wip, 0) > 0, 1, 0) as IS_NW_STORE,
       case when pms.pms_status is not null then pms.pms_status
            when k.eq in ('AC','CCTV','PANEL','DG','INVERTER','ONLINE UPS','HK','AC FILTER','DG RUNNING') then 'NOT IN RETAIL APP'
            else 'NO PMS CHECKLIST' end as PMS_STATUS,
       iff(pms.pms_status = 'FILLED', 1, 0) as IS_PMS_FILLED,
       iff(pms.pms_status = 'NOT FILLED', 1, 0) as IS_PMS_NOT_FILLED,
       pms.filled_days as PMS_FILLED_DAYS, pms.due_days as PMS_DUE_DAYS, pms.gap_days as PMS_GAP_DAYS,
       iff(pms.gap_days > 0, 1, 0) as IS_PMS_GAP,
       svc.svc_done as DG_SERVICE_DONE, svc.svc_pending as DG_SERVICE_PENDING,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED,
       tk.open_issue_detail as OPEN_ISSUE_DETAIL, tk.max_open_ageing as MAX_OPEN_AGEING,
       k.eq || ' - ' || coalesce(k.sub, iff(tk.eq is not null, 'NOT GIVEN', 'NO TICKET')) as SUB_CATEGORY, try_to_date('01-' || k.m, 'DD-MON-YY') as MONTH_DT, iff(pms.gap_days > 0, k.st, null) as PMS_GAP_ST
from k
cross join cur
left join tk on tk.eq = k.eq and tk.st = k.st and tk.m = k.m and equal_null(tk.sub, k.sub)
left join tot on tot.eq = k.eq and tot.st = k.st and k.m = cur.m and k.prim = 1
left join pms on pms.eq = k.eq and pms.st = k.st and pms.m = k.m and k.prim = 1
left join svc on svc.eq = k.eq and svc.st = k.st and k.m = cur.m and k.prim = 1
left join nm on nm.st = k.st
left join anm on anm.st = k.st
left join dim on dim.st = k.st;

-- Check: live_rows = backup_rows > 0 and same_logic = TRUE before going on.
select (select count(*) from V2RETAIL.GOLD.EQUIP_DASHBOARD)             as live_rows,
       (select count(*) from V2RETAIL.GOLD.EQUIP_DASHBOARD_BAK_20261209) as backup_rows,
       (select hash_agg(* exclude LAST_REFRESHED) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP)
     = (select hash_agg(* exclude LAST_REFRESHED) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP_BAK_20261209) as same_logic;

-- 2.1 The change: only the SERVO line of "tot" (marked -- 05); everything else word for word
create or replace view V2RETAIL.SILVER.VW_EQUIP_STORE_APP copy grants as
with
td as (select convert_timezone('Asia/Kolkata', current_timestamp())::date d),
rd as (select dateadd(day, -1, (select d from td)) d),
cur as (select upper(to_char((select d from rd), 'MON-YY')) m, date_trunc('month', (select d from rd)) ms),
pb as (select upper(trim(ST_CODE)) st, max(ST_NAME) st_nm, max(F_ADMIN) radm, max(try_to_date(ST_OP_DATE, 'DD-MM-YYYY')) od from V2RETAIL.PULSE.V_UR_ADMIN_PANNEL_CHECKLIST_GAP_REPORT__SUMMARY where regexp_like(trim(ST_CODE), '^[A-Za-z0-9]{3,6}$') group by 1),
tot as (
  select 'AC' eq, upper(trim(SITE_CODE)) st, max(ST_NAME) st_nm, max(REGIONAL_ADMIN_NAME) radm, sum(try_to_number(replace(TTL_MACHINE, ',', ''))) qty
    from V2RETAIL.PULSE.V_UR_ADMIN_STORE_WISE_AC_DETAILS__PAN_INDIA_STORE where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'AIR CURTAIN', upper(trim(ST_CODE)), max(ST_NAME), max(F_ADMIN), sum(try_to_number(PHY_QTY))
    from V2RETAIL.PULSE.V_UR_ADMIN_AIR_CURTAIN_MASTER__AIR_CURTAIN_MASTER where regexp_like(trim(ST_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'CCTV', upper(trim(ST_CD)), max(ST_NM), null, sum(try_to_number(replace(NORNAL_CAM_IP_CAM, ',', '')))
    from V2RETAIL.PULSE.V_UR_ADMIN_PAN_INDIA_CCTV_MASTER__PAN_INDIA_CCTV_DATA_2026 where regexp_like(trim(ST_CD), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'DG', coalesce(nullif(upper(trim(ST_CD)), ''), 'NO STORE CODE'), max(ST_NM), null, sum(DG_ROWS)
    from V2RETAIL.PULSE.V_DG_SERVICE_DASHBOARD_BI group by 1, 2
  union all select 'ONLINE UPS', upper(trim(SITE_CODE)), max(ST_NAME), max(R_ADMINS), sum(try_to_number(TTL_UPS))
    from V2RETAIL.PULSE.V_UR_ADMIN_UPS_MASTER__MAIN where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  union all select 'LIGHT', upper(trim(SITE_CODE)), max(ST_NAME), max(R_ADMINS), sum(try_to_number(replace(TTL_LIGHT, ',', '')))
    from V2RETAIL.PULSE.V_UR_ADMIN_LIGHT_TRACKER__MAIN where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$') group by 1, 2
  -- SERVO: SERVO MASTER.xlsx has the store code under heading ST_NM and a short name under ST.          -- 05
  -- Code from ST_NM; no name from this sheet (its short names would replace proper names elsewhere).    -- 05
  union all select 'SERVO', upper(trim(ST_NM)), null, null, sum(coalesce(try_to_number(PHY_QTY), 1))      -- 05
    from V2RETAIL.PULSE.V_UR_ADMIN_SERVO_MASTER__SERVO_MASTER where regexp_like(trim(ST_NM), '^[A-Za-z0-9]{3,6}$') group by 1, 2  -- 05
  union all select 'PANEL', st, st_nm, radm, 1 from pb),
tk0 as (
  select case
           when g = 'EQUIPMENT ISSUE' then case s when 'AC' then 'AC' when 'CCTV' then 'CCTV' when 'RO' then 'RO' when 'INVERTER' then 'INVERTER'
                                                  when 'INSIDE LIGHT' then 'LIGHT' when 'HALOGEN LIGHT' then 'LIGHT' when 'GENSET' then 'DG'
                                                  when 'SENSOMATIC' then 'SENSOMATIC' when 'ELECTRIC PANEL' then 'PANEL' when 'SERVO' then 'SERVO'
                                                  when 'AIR- CURTAIN' then 'AIR CURTAIN' else 'EQUIPMENT ISSUE' end
           when g = 'SEN-SOMATIC' then 'SENSOMATIC'
           when g is null or g = '' then 'OTHER'
           else g end eq,
         st, issue, status, m, 1 n, greatest(ceil(coalesce(try_to_decimal(bq, 12, 2), 1)), 1) q, null::varchar radm, issue_text, ageing, nullif(s, '') sub
  from (select upper(trim(ISSUESUBCATEGORY)) s, upper(trim("Group")) g,
               coalesce(nullif(upper(trim(STORECODE)), ''), 'NO STORE CODE') st, '#' || ltrim(replace("Issue #", 'I-', ''), '0') issue,
               case "Status" when 'Completed' then 'DONE' when 'Pending' then 'PENDING' when 'In Progress' then 'WIP' else upper("Status") end status,
               case when "Status" = 'Completed' then coalesce(upper(to_char(coalesce(try_to_date(COMPLETEDDATE, 'DD-Mon-YYYY'), try_to_date("Created At", 'DD-Mon-YYYY')), 'MON-YY')), 'NO MONTH') else upper(to_char(dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date), 'MON-YY')) end m,
               "Title" issue_text, BGTQTY bq, try_to_number(TASKAGEING) ageing
        from V2RETAIL.KARMA.ISSUE_REPORT where "Category" = 'ADMIN SUPPORT')),
tk as (
  select eq, st, m, sub, max(radm) radm,
         sum(iff(status = 'DONE', n, 0)) done_tickets, sum(iff(status = 'DONE' and (eq not in ('AC','DG','CCTV') or (eq = 'AC' and sub in ('AC-NOT WORKING','COOLING ISSUE')) or (eq = 'DG' and sub in ('DG NOT WORKING','DG OVER HEAT')) or (eq = 'CCTV' and sub in ('CCTV NOT WORKING'))) and not (eq = 'ONLINE UPS' and issue in ('#34802', '#35053')), q, 0)) done_qty, sum(iff(status in ('PENDING', 'WIP'), n, 0)) open_tickets,
         sum(iff(status = 'WIP' and (eq not in ('AC','DG','CCTV') or (eq = 'AC' and sub in ('AC-NOT WORKING','COOLING ISSUE')) or (eq = 'DG' and sub in ('DG NOT WORKING','DG OVER HEAT')) or (eq = 'CCTV' and sub in ('CCTV NOT WORKING'))) and not (eq = 'ONLINE UPS' and issue in ('#34802', '#35053')), q, 0)) nw_wip,
         sum(iff(status = 'PENDING' and (eq not in ('AC','DG','CCTV') or (eq = 'AC' and sub in ('AC-NOT WORKING','COOLING ISSUE')) or (eq = 'DG' and sub in ('DG NOT WORKING','DG OVER HEAT')) or (eq = 'CCTV' and sub in ('CCTV NOT WORKING'))) and not (eq = 'ONLINE UPS' and issue in ('#34802', '#35053')), q, 0)) nw_pending,
         listagg(iff(status in ('PENDING', 'WIP'), issue, null), ', ') within group (order by issue) open_issue_nos,
         listagg(iff(status in ('PENDING', 'WIP'), issue || ' | ' || coalesce(sub, '') || ' | ' || status || ' | ' || coalesce(ageing::string, '?') || ' days | ' || coalesce(issue_text, ''), null), '  ;  ') within group (order by ageing desc) open_issue_detail,
         max(iff(status in ('PENDING', 'WIP'), ageing, null)) max_open_ageing
  from tk0 group by 1, 2, 3, 4),
pr as (select column1 pid, column2 eq, column3 wk from values
        ('0edddaa6-765c-4601-9e12-3ba7f6353761', 'AC', false),
        ('490aaeed-847e-41fc-9581-a982fe310c7b', 'CCTV', false),
        ('428558e3-200d-4730-b1b6-8da04e8c4cfa', 'PANEL', false),
        ('1d501883-6493-423c-b886-441824ed04a9', 'DG', false),
        ('352b1ec9-83eb-4f15-8305-ebf8a8a3406a', 'INVERTER', false),
        ('73754822-8b7a-4871-a4e5-48ccfc5f03e9', 'ONLINE UPS', false),
        ('c6858f1e-927b-4d16-bbea-ff1ded51fa2c', 'HK', false),
        ('13f30f66-e70c-4ba8-933f-62bad5185900', 'AC FILTER', true),
        ('f3e41130-9921-4759-aa33-084d4462ac88', 'DG RUNNING', false)),
sd as (select distinct pr.eq, pr.wk, upper(trim(s.STORE_CODE)) st, s.REPORT_DATE d, s.STORE_NAME st_nm
       from V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV s join pr on pr.pid = s.PROCESS_ID
       where s.REPORT_DATE >= '2026-04-01' and regexp_like(trim(s.STORE_CODE), '^[A-Za-z0-9]{3,6}$')),
pst as (select eq, wk, st, min(first_dt) first_dt, max(last_dt) last_dt, max(st_nm) st_nm from (
  select eq, wk, st, min(d) first_dt, max(d) last_dt, max(st_nm) st_nm from sd group by 1, 2, 3 having max(d) >= dateadd(day, -90, (select d from td))
  union all select pr.eq, pr.wk, pb.st, pb.od, null, pb.st_nm from pb cross join pr) group by 1, 2, 3),
mon as (select distinct date_trunc('month', d) ms from sd where d <= (select d from rd) union select ms from cur),
grid as (select p.eq, p.wk, p.st, p.last_dt, mon.ms,
                greatest(mon.ms, p.first_dt) ps, least(last_day(mon.ms), dateadd(day, -1, (select d from td))) pe
         from pst p join mon on mon.ms >= date_trunc('month', p.first_dt)),
pm as (select g.eq, g.st, upper(to_char(g.ms, 'MON-YY')) m, g.ms,
              greatest(datediff(day, g.ps, g.pe) + 1, 0) due_d,
              count(distinct iff(sd.d between g.ps and g.pe, sd.d, null)) filled_d,
              count(distinct iff(sd.d between g.ps and g.pe, date_trunc('week', sd.d), null)) filled_w,
              g.wk, g.last_dt
       from grid g left join sd on sd.eq = g.eq and sd.st = g.st and date_trunc('month', sd.d) = g.ms
       group by g.eq, g.st, g.ms, g.ps, g.pe, g.wk, g.last_dt),
pms as (select eq, st, m,
               iff(wk, ceil(due_d / 7), due_d) due_days,
               iff(wk, least(filled_w, ceil(due_d / 7)), filled_d) filled_days,
               greatest(iff(wk, ceil(due_d / 7), due_d) - iff(wk, least(filled_w, ceil(due_d / 7)), filled_d), 0) gap_days,
               case when ms = (select ms from cur)
                      then iff(last_dt >= dateadd(day, iff(wk, -7, -1), (select d from td)), 'FILLED', 'NOT FILLED')
                    else iff(greatest(iff(wk, ceil(due_d / 7), due_d) - iff(wk, least(filled_w, ceil(due_d / 7)), filled_d), 0) = 0, 'FILLED', 'NOT FILLED') end pms_status
        from pm),
svc as (select 'DG' eq, coalesce(nullif(upper(trim(ST_CD)), ''), 'NO STORE CODE') st,
               sum(IS_SERVICE_DONE) svc_done, sum(IS_SERVICE_PENDING) svc_pending
        from V2RETAIL.PULSE.V_DG_SERVICE_DASHBOARD_BI group by 1, 2),
k0 as (select eq, st, m, sub, 1 t from tk
       union all select eq, st, (select m from cur), null, 0 from tot
       union all select eq, st, m, null, 0 from pms),
k1 as (select eq, st, m, sub, max(t) t from k0 where coalesce(try_to_date('01-' || m, 'DD-MON-YY') <= (select ms from cur), true) group by 1, 2, 3, 4),
k2 as (select eq, st, m, sub from k1 qualify t = 1 or count(sub) over (partition by eq, st, m) = 0),
k as (select eq, st, m, sub, iff(row_number() over (partition by eq, st, m order by sub nulls first) = 1, 1, 0) prim from k2),
dim as (select upper(trim(STORE_CODE)) st, max(nullif(upper(trim(STATE)), '')) state from V2RETAIL.GOLD.DIM_STORE_V2 group by 1),
nm as (select st, max(st_nm) st_nm, max(radm) radm from tot group by 1),
anm as (select st, max(st_nm) st_nm from pst group by 1)
select k.eq as EQUIPMENT, k.m as MONTH, k.st as ST_CD,
       coalesce(nm.st_nm, anm.st_nm) as ST_NM,
       upper(trim(coalesce(nm.radm, tk.radm))) as R_ADMIN,
       coalesce(dim.state, 'UNMAPPED') as STATE,
       1 as ROW_COUNT,
       tot.qty as TOTAL_QTY,
       coalesce(tk.nw_pending, 0) + coalesce(tk.nw_wip, 0) as NW_OPEN_QTY,
       coalesce(tk.nw_pending, 0) as NW_PENDING_QTY, coalesce(tk.nw_wip, 0) as NW_WIP_QTY, coalesce(tk.done_qty, 0) as NW_DONE_QTY,
       coalesce(tk.open_tickets, 0) as OPEN_TICKETS, coalesce(tk.done_tickets, 0) as DONE_TICKETS, tk.open_issue_nos as OPEN_ISSUE_NOS,
       case when coalesce(tk.nw_pending, 0) > 0 then '1. NW - PENDING'
            when coalesce(tk.nw_wip, 0) > 0 then '2. NW - WIP'
            when coalesce(tk.done_tickets, 0) > 0 then '3. NW - DONE'
            else '4. NO NW ISSUE' end as NW_STATUS,
       iff(coalesce(tk.nw_pending, 0) + coalesce(tk.nw_wip, 0) > 0, 1, 0) as IS_NW_STORE,
       case when pms.pms_status is not null then pms.pms_status
            when k.eq in ('AC','CCTV','PANEL','DG','INVERTER','ONLINE UPS','HK','AC FILTER','DG RUNNING') then 'NOT IN RETAIL APP'
            else 'NO PMS CHECKLIST' end as PMS_STATUS,
       iff(pms.pms_status = 'FILLED', 1, 0) as IS_PMS_FILLED,
       iff(pms.pms_status = 'NOT FILLED', 1, 0) as IS_PMS_NOT_FILLED,
       pms.filled_days as PMS_FILLED_DAYS, pms.due_days as PMS_DUE_DAYS, pms.gap_days as PMS_GAP_DAYS,
       iff(pms.gap_days > 0, 1, 0) as IS_PMS_GAP,
       svc.svc_done as DG_SERVICE_DONE, svc.svc_pending as DG_SERVICE_PENDING,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED,
       tk.open_issue_detail as OPEN_ISSUE_DETAIL, tk.max_open_ageing as MAX_OPEN_AGEING,
       k.eq || ' - ' || coalesce(k.sub, iff(tk.eq is not null, 'NOT GIVEN', 'NO TICKET')) as SUB_CATEGORY, try_to_date('01-' || k.m, 'DD-MON-YY') as MONTH_DT, iff(pms.gap_days > 0, k.st, null) as PMS_GAP_ST
from k
cross join cur
left join tk on tk.eq = k.eq and tk.st = k.st and tk.m = k.m and equal_null(tk.sub, k.sub)
left join tot on tot.eq = k.eq and tot.st = k.st and k.m = cur.m and k.prim = 1
left join pms on pms.eq = k.eq and pms.st = k.st and pms.m = k.m and k.prim = 1
left join svc on svc.eq = k.eq and svc.st = k.st and k.m = cur.m and k.prim = 1
left join nm on nm.st = k.st
left join anm on anm.st = k.st
left join dim on dim.st = k.st;

-- 2.2 Check: non_servo_same = TRUE; servo about 274 rows / 246 stores with units / 259 units.
select (select hash_agg(* exclude LAST_REFRESHED) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP where EQUIPMENT <> 'SERVO')
     = (select hash_agg(* exclude LAST_REFRESHED) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP_BAK_20261209 where EQUIPMENT <> 'SERVO') as non_servo_same,
       (select count(*) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP where EQUIPMENT = 'SERVO') as servo_rows,
       (select count(distinct ST_CD) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP where EQUIPMENT = 'SERVO' and TOTAL_QTY is not null) as servo_stores,
       (select sum(TOTAL_QTY) from V2RETAIL.SILVER.VW_EQUIP_STORE_APP where EQUIPMENT = 'SERVO') as servo_units;

-- 3. After the next hourly run (hh:05): owners per equipment.
-- select EQUIPMENT, R_ADMIN, count(distinct ST_CD) stores, sum(TOTAL_QTY) units
--   from V2RETAIL.GOLD.EQUIP_DASHBOARD group by 1, 2 order by 1, 2;

-- ROLLBACK (no data is deleted; each view goes back to today's logic, independently):
--   create or replace view V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC copy grants as
--   select * from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC_BAK_20261209;
--   create or replace view V2RETAIL.SILVER.VW_EQUIP_STORE_APP copy grants as
--   select * from V2RETAIL.SILVER.VW_EQUIP_STORE_APP_BAK_20261209;
--   The next hourly run rebuilds GOLD.EQUIP_DASHBOARD; today's rows are also kept in
--   GOLD.EQUIP_DASHBOARD_BAK_20261209.
-- =====================================================================================================
