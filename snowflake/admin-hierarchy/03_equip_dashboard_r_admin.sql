-- =====================================================================================================
-- EQUIPMENT DASHBOARD: R_ADMIN FROM THE ADMIN HIERARCHY                                    08-Dec-2026
-- Approved by Shubham 08-Dec-2026; applied 08-Dec-2026 ~18:00 IST as PROGRAMMER_DEV_ROLE (he first moved
-- SILVER.VW_EQUIP_STORE ownership from ACCOUNTADMIN to PROGRAMMER_DEV_ROLE, grants kept).
-- Seen after the run: backups 33,413 = live; map 17 rows, 0 bad codes; view 32 columns, 33,413 rows,
-- 24,391 R_ADMIN changed, blank/#N/A/'-' 385 before and after; grants unchanged.
-- Mapping taken only from Harsh Yadav's sheet ("covers").
-- -----------------------------------------------------------------------------------------------------
-- TODAY
--   V2Pulse Equipment Dashboard = PULSE.V_EQUIP_DASHBOARD = select * from GOLD.EQUIP_DASHBOARD, rebuilt
--   hourly (TASK_EQUIP_DASHBOARD_REFRESH, 08:05-22:05) from SILVER.VW_EQUIP_STORE.
--   R_ADMIN in SILVER.VW_EQUIP_STORE:
--     DG / PANEL / SERVO / TRANSFORMER -> SILVER.VW_ADMIN_FUNC_OWNER_STORE (state rule, 01-Dec-2026)
--     everything else                  -> one name per store from the old equipment masters
--                                         (SATISH / RAJ RANJAN / NEERAJ / AJAY, a few '#N/A' and '-').
--
-- CHANGE
--   R_ADMIN = the owner of the equipment's admin function from SILVER.VW_ADMIN_HIER_STORE_FUNC
--   (Harsh's hierarchy: territory T1/T2 live from HRMS, owners in GOLD.ADMIN_HIER_RULE).
--   Equipment -> function lives in a small table, GOLD.ADMIN_HIER_EQUIP_MAP, so a correction from
--   Admin is a one-row UPDATE, not a view change. A new EQUIPMENT value that is not in the table, or a
--   store with no owner in the hierarchy (TERRITORY PENDING, vendor codes, "NO STORE CODE"), keeps
--   today's name, so nothing goes blank because of this change.
--   Names become the full names of the hierarchy (NEERAJ -> NEERAJ KUMAR MISHRA, AJAY -> AJAY KUMAR
--   SINGH, ...). Anyone filtering the dashboard by the old short names will need the new ones.
--
-- OBJECTS
--   GOLD.ADMIN_HIER_EQUIP_MAP          new, 17 rows (EQUIPMENT -> FUNCTION_CODE)
--   SILVER.VW_EQUIP_STORE              replaced, same 32 columns in the same order, COPY GRANTS
--   GOLD.EQUIP_DASHBOARD_BAK_20261208  new zero-copy clone (backup of the data as it is today)
--   SILVER.VW_EQUIP_STORE_BAK_20261208 new view = today's VW_EQUIP_STORE logic, for side-by-side checks
--   Nothing is dropped, deleted or truncated. SILVER.VW_EQUIP_STORE_APP and the 01-Dec tables are not
--   touched.
--
-- Role: PROGRAMMER_DEV_ROLE, warehouse WH_SAP_LOAD. The dashboard picks the change up at the next hourly
-- run (or "execute task", which needs the task owner's role).
-- =====================================================================================================

use role PROGRAMMER_DEV_ROLE;
use warehouse WH_SAP_LOAD;

-- 0. BACKUP FIRST ------------------------------------------------------------------------------------
create table if not exists V2RETAIL.GOLD.EQUIP_DASHBOARD_BAK_20261208
    clone V2RETAIL.GOLD.EQUIP_DASHBOARD;
comment on table V2RETAIL.GOLD.EQUIP_DASHBOARD_BAK_20261208 is
    'Backup before R_ADMIN from the admin hierarchy, 08-Dec-2026. Keep; do not drop.';

create view if not exists V2RETAIL.SILVER.VW_EQUIP_STORE_BAK_20261208
    comment = 'Backup of SILVER.VW_EQUIP_STORE logic before R_ADMIN from the admin hierarchy, 08-Dec-2026. Keep; do not drop.'
as
select a.EQUIPMENT, a.MONTH, a.ST_CD, a.ST_NM,
       iff(a.EQUIPMENT in ('DG', 'PANEL', 'SERVO', 'TRANSFORMER'), o.R_ADMIN, a.R_ADMIN) as R_ADMIN,
       a.STATE, a.ROW_COUNT, a.TOTAL_QTY, a.NW_OPEN_QTY, a.NW_PENDING_QTY, a.NW_WIP_QTY, a.NW_DONE_QTY,
       a.OPEN_TICKETS, a.DONE_TICKETS, a.OPEN_ISSUE_NOS, a.NW_STATUS, a.IS_NW_STORE, a.PMS_STATUS,
       a.IS_PMS_FILLED, a.IS_PMS_NOT_FILLED, a.PMS_FILLED_DAYS, a.PMS_DUE_DAYS, a.PMS_GAP_DAYS, a.IS_PMS_GAP,
       a.DG_SERVICE_DONE, a.DG_SERVICE_PENDING, a.LAST_REFRESHED, a.OPEN_ISSUE_DETAIL, a.MAX_OPEN_AGEING,
       a.SUB_CATEGORY, a.MONTH_DT, a.PMS_GAP_ST
from V2RETAIL.SILVER.VW_EQUIP_STORE_APP a
left join V2RETAIL.SILVER.VW_ADMIN_FUNC_OWNER_STORE o
       on o.ST_CD = a.ST_CD and o.FUNCTION = a.EQUIPMENT;

-- Check: live_rows = backup_rows > 0 before going on.
select (select count(*) from V2RETAIL.GOLD.EQUIP_DASHBOARD)             as live_rows,
       (select count(*) from V2RETAIL.GOLD.EQUIP_DASHBOARD_BAK_20261208) as backup_rows;

-- 1. Equipment -> admin function ---------------------------------------------------------------------
--    Only what Harsh's own sheet says (column "covers" of the summary): AC = AC, AC filter; DG function =
--    DG, panel, servo, transformer; EQUIPMENT = UPS, inverter, lights, lift, sensomatic, CCTV, RO, air
--    curtain, fan (+ the dashboard's generic EQUIPMENT ISSUE). 17 rows.
--    NOT mapped on purpose (the sheet does not say; they keep today's name until Admin tells us):
--    REPAIR & MAINTENANCE, CIVIL, FIRE SAFETY, HK, ADMIN HO, AX POS, OTHER, OTHER ISSUE.
--    Proposed for Admin to confirm later (one INSERT each): R&M + CIVIL -> RM_REFURBISHMENT;
--    FIRE SAFETY + HK + ADMIN HO -> DC_HUB_ADMIN_FACILITIES_FIRE; AX POS + OTHER + OTHER ISSUE -> ADMIN_MANAGER.
create table if not exists V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP (
    EQUIPMENT      varchar not null,   -- = GOLD.EQUIP_DASHBOARD.EQUIPMENT
    FUNCTION_CODE  varchar not null,   -- = GOLD.ADMIN_HIER_FUNCTION.FUNCTION_CODE
    UPDATED_ON     timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
    UPDATED_BY     varchar,
    NOTE           varchar
) comment = 'Equipment Dashboard: which admin function owns each EQUIPMENT. R_ADMIN = that function''s owner in the admin hierarchy. Data team only, on a mail from Admin.';

insert into V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP (EQUIPMENT, FUNCTION_CODE, UPDATED_BY, NOTE)
select v.EQUIPMENT, v.FUNCTION_CODE, 'PRANJUL', 'Initial mapping 08-Dec-2026, from the "covers" column of Harsh Yadav''s hierarchy sheet'
from values
  ('AC',                   'AC'),
  ('AC FILTER',            'AC'),
  ('DG',                   'DG_PANEL_SERVO_TRANSFORMER'),
  ('DG RUNNING',           'DG_PANEL_SERVO_TRANSFORMER'),
  ('PANEL',                'DG_PANEL_SERVO_TRANSFORMER'),
  ('SERVO',                'DG_PANEL_SERVO_TRANSFORMER'),
  ('TRANSFORMER',          'DG_PANEL_SERVO_TRANSFORMER'),
  ('AIR CURTAIN',          'EQUIPMENT'),
  ('CCTV',                 'EQUIPMENT'),
  ('FAN',                  'EQUIPMENT'),
  ('INVERTER',             'EQUIPMENT'),
  ('LIFT',                 'EQUIPMENT'),
  ('LIGHT',                'EQUIPMENT'),
  ('ONLINE UPS',           'EQUIPMENT'),
  ('RO',                   'EQUIPMENT'),
  ('SENSOMATIC',           'EQUIPMENT'),
  ('EQUIPMENT ISSUE',      'EQUIPMENT')
  v(EQUIPMENT, FUNCTION_CODE)
where not exists (select 1 from V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP m where m.EQUIPMENT = v.EQUIPMENT);

-- Check: 17 rows, every FUNCTION_CODE known (second number must be 0).
select (select count(*) from V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP) as map_rows,
       (select count(*) from V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP m
         where not exists (select 1 from V2RETAIL.GOLD.ADMIN_HIER_FUNCTION f where f.FUNCTION_CODE = m.FUNCTION_CODE)) as bad_codes;

-- 2. Dashboard source: same 32 columns, R_ADMIN from the hierarchy, today's name as fallback ----------
create or replace view V2RETAIL.SILVER.VW_EQUIP_STORE copy grants
comment = 'Equipment Dashboard source. R_ADMIN = owner of the equipment''s admin function (GOLD.ADMIN_HIER_EQUIP_MAP -> SILVER.VW_ADMIN_HIER_STORE_FUNC); falls back to the 01-Dec logic when the equipment or store has no owner there. 08-Dec-2026.'
as
select a.EQUIPMENT, a.MONTH, a.ST_CD, a.ST_NM,
       coalesce(h.PERSON,
                iff(a.EQUIPMENT in ('DG', 'PANEL', 'SERVO', 'TRANSFORMER'), o.R_ADMIN, a.R_ADMIN)) as R_ADMIN,
       a.STATE, a.ROW_COUNT, a.TOTAL_QTY, a.NW_OPEN_QTY, a.NW_PENDING_QTY, a.NW_WIP_QTY, a.NW_DONE_QTY,
       a.OPEN_TICKETS, a.DONE_TICKETS, a.OPEN_ISSUE_NOS, a.NW_STATUS, a.IS_NW_STORE, a.PMS_STATUS,
       a.IS_PMS_FILLED, a.IS_PMS_NOT_FILLED, a.PMS_FILLED_DAYS, a.PMS_DUE_DAYS, a.PMS_GAP_DAYS, a.IS_PMS_GAP,
       a.DG_SERVICE_DONE, a.DG_SERVICE_PENDING, a.LAST_REFRESHED, a.OPEN_ISSUE_DETAIL, a.MAX_OPEN_AGEING,
       a.SUB_CATEGORY, a.MONTH_DT, a.PMS_GAP_ST
from V2RETAIL.SILVER.VW_EQUIP_STORE_APP a
left join V2RETAIL.SILVER.VW_ADMIN_FUNC_OWNER_STORE o
       on o.ST_CD = a.ST_CD and o.FUNCTION = a.EQUIPMENT
left join V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP m
       on m.EQUIPMENT = a.EQUIPMENT
left join V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC h
       on h.ST_CD = upper(trim(a.ST_CD)) and h.FUNCTION_CODE = m.FUNCTION_CODE;

-- 3. After the next hourly run: owners per equipment (expect the hierarchy names; old short names only
--    on fallback rows).
-- select EQUIPMENT, R_ADMIN, count(distinct ST_CD) from V2RETAIL.GOLD.EQUIP_DASHBOARD group by 1, 2 order by 1, 2;

-- HOW A MAPPING IS ADDED OR CHANGED (data team only, on a mail from Admin):
--   new equipment, e.g. HK to DC / hub / facilities:
--   insert into V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP (EQUIPMENT, FUNCTION_CODE, UPDATED_BY, NOTE)
--   values ('HK', 'DC_HUB_ADMIN_FACILITIES_FIRE', 'PRANJUL', 'Mail from Harsh Yadav, <date>');
--   existing equipment, e.g. FAN moved to R&M:
--   update V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP
--      set FUNCTION_CODE = 'RM_REFURBISHMENT', UPDATED_BY = 'PRANJUL',
--          UPDATED_ON = convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
--          NOTE = 'Mail from Harsh Yadav, <date>'
--    where EQUIPMENT = 'FAN';
--
-- ROLLBACK (no data is deleted; only the view goes back to the 01-Dec logic):
--   create or replace view V2RETAIL.SILVER.VW_EQUIP_STORE copy grants as
--   select * from V2RETAIL.SILVER.VW_EQUIP_STORE_BAK_20261208;
--   The next hourly run rebuilds GOLD.EQUIP_DASHBOARD with today's names. Today's rows are also kept in
--   GOLD.EQUIP_DASHBOARD_BAK_20261208.
-- =====================================================================================================
