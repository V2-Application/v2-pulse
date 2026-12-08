-- =====================================================================================
-- ADMIN - STORE'S FUNCTION-WISE HIERARCHY  (step 1: the hierarchy itself)       08-Dec-2026
-- =====================================================================================
-- Source: Harsh Yadav's mail "ADMIN - STORE'S FUNC. WISE HIERARCHY" + sheet
--         ADMIN-ACTIVE-STORE-FUNC. WISE-HIERARCHY.xlsx (468 rows).
--
-- THE RULE (verified on all 443 T1/T2 stores of the sheet, 0 exceptions):
--     person = f(store's TERRITORY (T1/T2), FUNCTION)
--   The store's territory, territory head, zone and cluster come LIVE from the HRMS store
--   master GOLD.DIM_ORG_STORE_HIERARCHY (refreshed daily). Sheet vs store master: territory
--   443/443 match, territory heads and all 12 zones match. A new store therefore gets every
--   function owner automatically as soon as the store master gives it T1 or T2.
--   (443 = T1/T2 stores in the sheet. The store master on 08-Dec has 453 active stores,
--    448 of them in T1/T2: the 5 extra are new stores the sheet did not have yet.)
--
--   Active stores with NO territory in the store master (08-Dec: HW48, HW51, HW53, HX13, HX14,
--   old zone codes Z5 / Z3) are NOT guessed: MAPPED_BY / HIER_STATUS say 'TERRITORY PENDING'
--   and they fill in by themselves once HRMS gives them T1 or T2. A zone-code fallback would be
--   wrong here: "Z3" would map to T1-Z3 (GAURAV AGARWAL), but their zone head INDRA KUMAR MISHRA
--   runs T2-Z7.
--
--   HO / DC / hub site codes: GOLD.ADMIN_HIER_SITE wins over the store master (RH01 is in the
--   store master as "TEST", inactive, no territory).
--
--   Only the 16 function owners (8 functions x T1/T2) are not in HRMS. They live in
--   GOLD.ADMIN_HIER_RULE, which ONLY the data team changes (on a mail from Admin).
--   Head Office / DC / hub sites (not in the store master) are in GOLD.ADMIN_HIER_SITE.
--
-- OBJECTS (all new; nothing existing is changed, dropped or deleted):
--   GOLD.ADMIN_HIER_FUNCTION          8 functions (code, name, what it covers)
--   GOLD.ADMIN_HIER_RULE              16 rows: function x T1/T2 -> person   (+ who/when changed)
--   GOLD.ADMIN_HIER_SITE              46 rows: HO / DC / hub sites -> admin manager, DC/hub owner
--   SILVER.VW_ADMIN_HIER_STORE_FUNC   long: every store x function -> person (what reports join to)
--   PULSE.V_ADMIN_HIERARCHY           wide: one row per store, same layout as Harsh's sheet
--   PULSE.V_ADMIN_HIERARCHY_SUMMARY   T1/T2 summary: function -> T1 person, T2 person, store counts
--
-- Re-runnable: tables are "create if not exists", seed rows are inserted only if missing,
-- views are "create or replace" (they are new and hold no data).
-- Role: PROGRAMMER_DEV_ROLE builds and owns the views, so it also runs the two GRANTs at the end.
-- Layering note: SILVER.VW_ADMIN_HIER_STORE_FUNC reads GOLD tables (reverse of the usual order);
-- agreed with Shubham as fine for now. Do not build GOLD objects on top of it.
-- =====================================================================================

use role PROGRAMMER_DEV_ROLE;
use warehouse WH_SAP_LOAD;

-- -------------------------------------------------------------------------------------
-- 1) Functions
-- -------------------------------------------------------------------------------------
create table if not exists V2RETAIL.GOLD.ADMIN_HIER_FUNCTION (
    FUNCTION_CODE varchar not null,
    FUNCTION_NAME varchar not null,
    COVERS        varchar,
    SORT_NO       number
) comment = 'Admin function-wise hierarchy: the admin functions (Harsh Yadav sheet, Dec-2026).';

insert into V2RETAIL.GOLD.ADMIN_HIER_FUNCTION (FUNCTION_CODE, FUNCTION_NAME, COVERS, SORT_NO)
select v.* from values
  ('ADMIN_MANAGER',               'ADMIN MANAGER',                             'Overall admin manager of the store', 1),
  ('AC',                          'AC',                                        'AC, AC filter cleaning / PMS, wet servicing', 2),
  ('DG_PANEL_SERVO_TRANSFORMER',  'DG, PANEL, SERVO, TRANSFORMER',             'DG / genset, panel, servo, transformer', 3),
  ('DC_HUB_ADMIN_FACILITIES_FIRE','DC, HUB, ADMIN, FACILITIES, FIRE TRAINING',  'DC / hub admin, facilities, housekeeping, fire training', 4),
  ('ELECTRICITY_BILLS',           'ELECTRICITY BILLS',                         'Electricity bills, load, power factor', 5),
  ('EQUIPMENT',                   'EQUIPMENT',                                 'UPS online/offline, inverter, lights, footfall counting machine, lift, sensomatic, CCTV, RO, PA system, air curtain, vacuum cleaner, fan', 6),
  ('RM_REFURBISHMENT',            'R&M / REFURBISHMENT',                       'Repair & maintenance, refurbishment', 7),
  ('RENT_BILLS',                  'RENT BILLS',                                'Rent bills', 8)
  v(FUNCTION_CODE, FUNCTION_NAME, COVERS, SORT_NO)
where not exists (select 1 from V2RETAIL.GOLD.ADMIN_HIER_FUNCTION f where f.FUNCTION_CODE = v.FUNCTION_CODE);

-- -------------------------------------------------------------------------------------
-- 2) Rule: function x territory -> person  (the ONLY place a function owner is changed)
-- -------------------------------------------------------------------------------------
create table if not exists V2RETAIL.GOLD.ADMIN_HIER_RULE (
    FUNCTION_CODE varchar not null,
    TERRITORY     varchar not null,          -- T1 / T2, as in GOLD.DIM_ORG_STORE_HIERARCHY.TERRITORY_CODE
    PERSON        varchar,
    UPDATED_ON    timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
    UPDATED_BY    varchar,
    NOTE          varchar
) comment = 'Admin function-wise hierarchy: function x T1/T2 -> person. Changed only by the data team, on a mail from Admin.';

insert into V2RETAIL.GOLD.ADMIN_HIER_RULE (FUNCTION_CODE, TERRITORY, PERSON, UPDATED_BY, NOTE)
select v.FUNCTION_CODE, v.TERRITORY, v.PERSON, 'PRANJUL', 'Initial load from Harsh Yadav sheet, 08-Dec-2026'
from values
  ('ADMIN_MANAGER',               'T1', 'AATISH BAJAJ'),        ('ADMIN_MANAGER',               'T2', 'AMIT KUMAR PANDEY'),
  ('AC',                          'T1', 'SATISH RAWAT'),        ('AC',                          'T2', 'RAJ RANJAN JHA'),
  ('DG_PANEL_SERVO_TRANSFORMER',  'T1', 'NEERAJ KUMAR MISHRA'), ('DG_PANEL_SERVO_TRANSFORMER',  'T2', 'DEVI PRASAD'),
  ('DC_HUB_ADMIN_FACILITIES_FIRE','T1', 'DHEERAJ'),             ('DC_HUB_ADMIN_FACILITIES_FIRE','T2', 'DHEERAJ'),
  ('ELECTRICITY_BILLS',           'T1', 'ANUJ SHANKHDHAR'),     ('ELECTRICITY_BILLS',           'T2', 'ANUJ SHANKHDHAR'),
  ('EQUIPMENT',                   'T1', 'PUNIT'),               ('EQUIPMENT',                   'T2', 'AJAY KUMAR SINGH'),
  ('RM_REFURBISHMENT',            'T1', 'ANOOP KUMAR'),         ('RM_REFURBISHMENT',            'T2', 'ARPIT KUMAR'),
  ('RENT_BILLS',                  'T1', 'ADARSH'),              ('RENT_BILLS',                  'T2', 'ADARSH')
  v(FUNCTION_CODE, TERRITORY, PERSON)
where not exists (select 1 from V2RETAIL.GOLD.ADMIN_HIER_RULE r
                  where r.FUNCTION_CODE = v.FUNCTION_CODE and r.TERRITORY = v.TERRITORY);

-- -------------------------------------------------------------------------------------
-- 3) Sites outside the store master (Head Office, DC / hubs): only what the sheet gives them
-- -------------------------------------------------------------------------------------
create table if not exists V2RETAIL.GOLD.ADMIN_HIER_SITE (
    ST_CD         varchar not null,
    ST_NM         varchar,
    STATE         varchar,
    SITE_TYPE     varchar,                   -- HO / DC-HUB
    FUNCTION_CODE varchar not null,
    PERSON        varchar,
    UPDATED_ON    timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
    UPDATED_BY    varchar
) comment = 'Admin function-wise hierarchy: Head Office / DC / hub sites (not in DIM_ORG_STORE_HIERARCHY). Overrides the T1/T2 rule.';

insert into V2RETAIL.GOLD.ADMIN_HIER_SITE (ST_CD, ST_NM, STATE, SITE_TYPE, FUNCTION_CODE, PERSON, UPDATED_BY)
select s.ST_CD, s.ST_NM, s.STATE, s.SITE_TYPE, f.FUNCTION_CODE,
       iff(f.FUNCTION_CODE = 'ADMIN_MANAGER', s.ADMIN_MANAGER, 'DHEERAJ'), 'PRANJUL'
from values
  ('RH01','HEAD OFFICE',          null,             'HO',     'AMIT KUMAR PANDEY'),
  ('RD04','HEAD OFFICE OLD',      null,             'HO',     'AMIT KUMAR PANDEY'),
  ('DB03','PATNA-HUB-(V2)',       'BIHAR',          'DC-HUB', 'AATISH BAJAJ'),
  ('DB04','MUZZAFARPUR',          'BIHAR',          'DC-HUB', 'AATISH BAJAJ'),
  ('DH27','WAZIRPUR-HUB',         'HARYANA',        'DC-HUB', 'AATISH BAJAJ'),
  ('DH24','FARUKHNAGAR',          'HARYANA',        'DC-HUB', 'AATISH BAJAJ'),
  ('DJ02','DHANBAD (HUB)-V2',     'JHARKHAND',      'DC-HUB', 'AATISH BAJAJ'),
  ('DK02','HUBLI HUB-(V2)',       'KARNATAKA',      'DC-HUB', 'AATISH BAJAJ'),
  ('DK05','BANGLORE',             'KARNATAKA',      'DC-HUB', 'AATISH BAJAJ'),
  ('DM01','BHOPAL HUB (V2)',      'MADHYA PRADESH', 'DC-HUB', 'AATISH BAJAJ'),
  ('DM02','JABALPUR',             'MADHYA PRADESH', 'DC-HUB', 'AATISH BAJAJ'),
  ('DN01','GUWAHATI(HUB)-V2',     'ASSAM',          'DC-HUB', 'AATISH BAJAJ'),
  ('DN02','DIBRUGARH',            'ASSAM',          'DC-HUB', 'AATISH BAJAJ'),
  ('DO01','BHUBANESWAR (HUB)-V2', 'ODISHA',         'DC-HUB', 'AATISH BAJAJ'),
  ('DO02','JARSUGUDA',            'ODISHA',         'DC-HUB', 'AATISH BAJAJ'),
  ('DP01','JALANDHAR',            'PUNJAB',         'DC-HUB', 'AATISH BAJAJ'),
  ('DR01','AJMER',                'RAJASTHAN',      'DC-HUB', 'AATISH BAJAJ'),
  ('DU05','VARANASI (HUB)-V2',    'UTTAR PRADESH',  'DC-HUB', 'AATISH BAJAJ'),
  ('DU06','LUCKNOW HUB (V2)',     'UTTAR PRADESH',  'DC-HUB', 'AATISH BAJAJ'),
  ('DU07','MURADABAD',            'UTTAR PRADESH',  'DC-HUB', 'AATISH BAJAJ'),
  ('DW01','KOLKATA-HUB',          'WEST BENGAL',    'DC-HUB', 'AATISH BAJAJ'),
  ('DW02','KOLKATA-HUB',          'WEST BENGAL',    'DC-HUB', 'AATISH BAJAJ'),
  ('DX01','JAMMU',                'JAMMU & KASHMIR','DC-HUB', 'AATISH BAJAJ')
  s(ST_CD, ST_NM, STATE, SITE_TYPE, ADMIN_MANAGER)
cross join (select column1 FUNCTION_CODE from values ('ADMIN_MANAGER'), ('DC_HUB_ADMIN_FACILITIES_FIRE')) f
where not exists (select 1 from V2RETAIL.GOLD.ADMIN_HIER_SITE x
                  where x.ST_CD = s.ST_CD and x.FUNCTION_CODE = f.FUNCTION_CODE);

-- -------------------------------------------------------------------------------------
-- 4) Long view: every store x function -> person.  Reports join to this on (ST_CD, FUNCTION_CODE).
--    Priority: site row (HO / DC / hub)  >  T1/T2 rule on the store's live territory.
-- -------------------------------------------------------------------------------------
create or replace view V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
comment = 'Admin function-wise hierarchy, long form: every store / site x admin function -> person. Territory, heads, zone, cluster live from GOLD.DIM_ORG_STORE_HIERARCHY; function owners from GOLD.ADMIN_HIER_RULE; HO / DC / hub sites from GOLD.ADMIN_HIER_SITE.'
as
-- Site codes take their name / type from ADMIN_HIER_SITE (RH01 is "TEST", inactive in the store master).
-- Note: do NOT put "not exists (...)" inside a LEFT JOIN's ON clause: Snowflake drops those rows
-- (tried on 08-Dec: every HO / DC row vanished). The "site" join + "sc.ST_CD is null" does the same job.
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

-- -------------------------------------------------------------------------------------
-- 5) Wide view for V2Pulse: one row per store, same columns as Harsh's sheet (read-only page)
-- -------------------------------------------------------------------------------------
create or replace view V2RETAIL.PULSE.V_ADMIN_HIERARCHY
comment = 'V2Pulse "Admin Hierarchy" page: one row per store / site with every admin function owner. Read-only; changes go through the data team (GOLD.ADMIN_HIER_RULE).'
as
select ST_CD, ST_NM, STATE, IS_ACTIVE, SITE_TYPE,
       TERRITORY, TERRITORY_HEAD, ZONE, ZONAL_NAME, CLUSTER, CM_NAME,
       max(iff(FUNCTION_CODE = 'ADMIN_MANAGER',                PERSON, null)) as ADMIN_MANAGER,
       max(iff(FUNCTION_CODE = 'AC',                           PERSON, null)) as AC,
       max(iff(FUNCTION_CODE = 'DG_PANEL_SERVO_TRANSFORMER',   PERSON, null)) as DG_PANEL_SERVO_TRANSFORMER,
       max(iff(FUNCTION_CODE = 'DC_HUB_ADMIN_FACILITIES_FIRE', PERSON, null)) as DC_HUB_ADMIN_FACILITIES_FIRE_TRAINING,
       max(iff(FUNCTION_CODE = 'ELECTRICITY_BILLS',            PERSON, null)) as ELECTRICITY_BILLS,
       max(iff(FUNCTION_CODE = 'EQUIPMENT',                    PERSON, null)) as EQUIPMENT,
       max(iff(FUNCTION_CODE = 'RM_REFURBISHMENT',             PERSON, null)) as RM_REFURBISHMENT,
       max(iff(FUNCTION_CODE = 'RENT_BILLS',                   PERSON, null)) as RENT_BILLS,
       case when SITE_TYPE <> 'STORE'                       then 'SITE'
            when not IS_ACTIVE                              then 'INACTIVE'
            when count_if(MAPPED_BY = 'TERRITORY PENDING') > 0 then 'TERRITORY PENDING'
            when count_if(PERSON is null) > 0               then 'NOT MAPPED'
            else 'MAPPED' end                                                  as HIER_STATUS,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz  as LAST_REFRESHED
from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
group by ST_CD, ST_NM, STATE, IS_ACTIVE, SITE_TYPE, TERRITORY, TERRITORY_HEAD, ZONE, ZONAL_NAME, CLUSTER, CM_NAME;

-- -------------------------------------------------------------------------------------
-- 6) T1/T2 summary (the "separate T1/T2 summary hierarchy")
-- -------------------------------------------------------------------------------------
create or replace view V2RETAIL.PULSE.V_ADMIN_HIERARCHY_SUMMARY
comment = 'V2Pulse "Admin Hierarchy" page, summary tab: function -> T1 owner, T2 owner, active store counts, last change.'
as
select f.SORT_NO, f.FUNCTION_NAME, f.COVERS,
       max(iff(r.TERRITORY = 'T1', r.PERSON, null)) as T1_PERSON,
       max(iff(r.TERRITORY = 'T2', r.PERSON, null)) as T2_PERSON,
       (select count(*) from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY h where h.STORE_IS_ACTIVE and h.TERRITORY_CODE = 'T1') as T1_ACTIVE_STORES,
       (select count(*) from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY h where h.STORE_IS_ACTIVE and h.TERRITORY_CODE = 'T2') as T2_ACTIVE_STORES,
       max(r.UPDATED_ON) as LAST_CHANGED_ON,
       max_by(r.UPDATED_BY, r.UPDATED_ON) as LAST_CHANGED_BY,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED
from V2RETAIL.GOLD.ADMIN_HIER_FUNCTION f
left join V2RETAIL.GOLD.ADMIN_HIER_RULE r on r.FUNCTION_CODE = f.FUNCTION_CODE
group by f.SORT_NO, f.FUNCTION_NAME, f.COVERS;

-- -------------------------------------------------------------------------------------
-- 7) Grants: V2Pulse reads PULSE views as PULSE_SVC_ROLE. PROGRAMMER_DEV_ROLE owns the views,
--    so it grants them itself (no ACCOUNTADMIN needed).
-- -------------------------------------------------------------------------------------
grant select on view V2RETAIL.PULSE.V_ADMIN_HIERARCHY         to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_ADMIN_HIERARCHY_SUMMARY to role PULSE_SVC_ROLE;

-- -------------------------------------------------------------------------------------
-- 8) Checks (seen 08-Dec: 16 rules, 46 site rows, 449 active T1/T2 stores (448 + U138 made active that day), 0 unmapped,
--    5 TERRITORY PENDING, 23 sites)
-- -------------------------------------------------------------------------------------
select (select count(*) from V2RETAIL.GOLD.ADMIN_HIER_RULE) as RULES,
       (select count(*) from V2RETAIL.GOLD.ADMIN_HIER_SITE) as SITE_ROWS,
       (select count(distinct ST_CD) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC where IS_ACTIVE and TERRITORY in ('T1','T2')) as ACTIVE_T1_T2_STORES,
       (select count(*) from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC where IS_ACTIVE and TERRITORY in ('T1','T2') and PERSON is null) as UNMAPPED_SHOULD_BE_0,
       (select count(*) from V2RETAIL.PULSE.V_ADMIN_HIERARCHY where HIER_STATUS = 'TERRITORY PENDING') as TERRITORY_PENDING,
       (select count(*) from V2RETAIL.PULSE.V_ADMIN_HIERARCHY where HIER_STATUS = 'SITE') as SITES;

select * from V2RETAIL.PULSE.V_ADMIN_HIERARCHY_SUMMARY order by SORT_NO;

-- -------------------------------------------------------------------------------------
-- HOW A NAME IS CHANGED LATER (data team only, on a mail from Admin), e.g. AC for T2:
--   update V2RETAIL.GOLD.ADMIN_HIER_RULE
--      set PERSON = 'NEW NAME', UPDATED_BY = 'PRANJUL',
--          UPDATED_ON = convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
--          NOTE = 'Mail from Harsh Yadav, <date>'
--    where FUNCTION_CODE = 'AC' and TERRITORY = 'T2';
--   Every report that reads the hierarchy shows the new name at its next refresh.
--
-- ROLLBACK (only if asked): drop the 3 views and 3 tables created above. Nothing else was touched.
-- =====================================================================================
