-- =====================================================================================
-- ADMIN function-wise hierarchy: checks after 01_admin_hierarchy.sql            08-Dec-2026
-- Run as PROGRAMMER_DEV_ROLE (read-only). Results seen when the logic was tested on 08-Dec
-- (before the objects existed) are noted as "expected".
-- =====================================================================================

-- 1) Every active T1/T2 store gets every function. Seen 08-Dec after the run: T1 218 stores,
--    T2 231 stores (230 + U138 CHANDAULI, made active in HRMS on 08-Dec and mapped by itself),
--    each with all 8 functions mapped; 0 unmapped.
select TERRITORY, count(distinct ST_CD) as STORES,
       count_if(PERSON is null) as UNMAPPED_ROWS
from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
where IS_ACTIVE and TERRITORY in ('T1','T2')
group by 1 order by 1;

-- 2) Function x territory -> person, with active store counts. Expected: the 16 names of the sheet's
--    summary table (columns X-Z); T1 218 / T2 230 stores per function.
select FUNCTION_NAME, TERRITORY, PERSON, count(distinct ST_CD) as ACTIVE_STORES
from V2RETAIL.SILVER.VW_ADMIN_HIER_STORE_FUNC
where IS_ACTIVE and TERRITORY in ('T1','T2')
group by 1,2,3 order by min(SORT_NO), 2;

-- 3) Stores the sheet did not have, mapped automatically from the store master.
--    Expected 08-Dec: HK34 GADAG, HL16 LUNAWADA, HO47 BHAWANI PATNA, HX54 LATUR, HY06 NALGONDA (T1),
--    HR33 DUNGARPUR (T2; blank in the sheet).
select ST_CD, ST_NM, STATE, TERRITORY, ADMIN_MANAGER, AC, DG_PANEL_SERVO_TRANSFORMER, EQUIPMENT
from V2RETAIL.PULSE.V_ADMIN_HIERARCHY
where ST_CD in ('HK34','HL16','HO47','HX54','HY06','HR33')
order by ST_CD;

-- 4) Active stores with NO territory in the store master: HIER_STATUS = 'TERRITORY PENDING', function
--    columns blank until HRMS gives them T1/T2 (then they fill in by themselves).
--    Expected 08-Dec: HW48 KANKURGACHI, HW51 DOMJUR-2, HW53 SUTI, HX13 JANIPUR, HX14 KUNJWANI.
select ST_CD, ST_NM, STATE, ZONE, ZONAL_NAME, HIER_STATUS
from V2RETAIL.PULSE.V_ADMIN_HIERARCHY
where HIER_STATUS = 'TERRITORY PENDING'
order by ST_CD;

-- 4b) Page status counts. Seen 08-Dec: MAPPED 449, TERRITORY PENDING 5, SITE 23, INACTIVE 44, NOT MAPPED 0.
select HIER_STATUS, count(*) from V2RETAIL.PULSE.V_ADMIN_HIERARCHY group by 1 order by 1;

-- 5) HO / DC / hub sites: admin manager + DC/hub owner only (as in the sheet). Expected 23 sites.
select ST_CD, ST_NM, SITE_TYPE, ADMIN_MANAGER, DC_HUB_ADMIN_FACILITIES_FIRE_TRAINING
from V2RETAIL.PULSE.V_ADMIN_HIERARCHY
where SITE_TYPE in ('HO','DC-HUB')
order by SITE_TYPE desc, ST_CD;

-- 6) Spot check against the sheet (rows 1-4 of Harsh's sheet).
--    HJ08: T1 / T1-Z1 KRISHAN KUMAR / AATISH BAJAJ / SATISH RAWAT / NEERAJ KUMAR MISHRA / PUNIT / ANOOP KUMAR
--    HI05: T2 / T2-Z8 PINTU VERMA  / AMIT KUMAR PANDEY / RAJ RANJAN JHA / DEVI PRASAD / AJAY KUMAR SINGH / ARPIT KUMAR
--    Note: HI05's cluster is T2-Z8-C04 SANTOSH KUMAR SINGH in the live store master (sheet: T2-Z8-C05 VACANT).
select * from V2RETAIL.PULSE.V_ADMIN_HIERARCHY where ST_CD in ('HJ08','HI05','HB05','HB06') order by ST_CD;
