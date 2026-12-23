-- CCTV MONITORING REPORT (Loss & Prevention > REPORT FORMATS > CCTV, and GAP RPT > CCTV) on the Retail Operations store hierarchy
-- (23-Dec-2026, user: "in this folder report use retail app hierarchy same as a retail operations").
--
-- Before: CCTVX_STORES took codes and head names from RETAIL_HUB.STORE_HIERARCHY / OPSD_STORE, whose head names are out of date
-- (e.g. T1-Z1 showed GAURAV KAUSHIK / CHANDAN KUMAR MANGALAM; the app has SHAKTI PRASAD MOHANTY / KRISHAN KUMAR), had no
-- territory, repeated the zone as "REGION" (~T1-Z1), and kept stores that are not in the app hierarchy (HW48 / HW50 / HW51 /
-- HW53 on old Z5-R14 codes; HT01 / HM40 / HP22 / HP19 with none).
--
-- After: same store list and the same 8 columns (so all CCTVX_* views keep working), filled as pulse/modules/rs_hier.py does for
-- Retail Ops / Retail Support: codes from PULSE.V_STORE_HIERARCHY, head names from the retail app (GOLD.DIM_ORG_STORE_HIERARCHY),
-- else the head's E-CODE in PULSE.V_HR_EMPLOYEE_MASTER. Stores not in that hierarchy (or with no territory) are left out, and
-- CCTVX_BASE keeps only issues of hierarchy stores. The column headers in pulse/modules/cctvx_spec.json are renamed to match:
--   ZONE -> TERRITORY (T1)          ZM -> TERRITORY HEAD
--   REGION -> ZONE (T1-Z1)          RM -> ZM NAME
--   AREA -> CLUSTER (T1-Z1-C01)     CM -> CM NAME
--
-- Deploy: both views are owned by ACCOUNTADMIN, so run this as ACCOUNTADMIN, BEFORE the V2Pulse change (branch
-- shubham/cctv-retail-hier) goes live - otherwise the new headers sit over the old values for a while.

use role ACCOUNTADMIN;

create or replace view V2RETAIL.PULSE.CCTVX_STORES copy grants as
with m as (select * from V2RETAIL.PULSE.CCTVX_META),
s as (select upper(STORE_CODE) ST from V2RETAIL.PULSE.OPSD_STORE
      union select distinct STORE_CODE from V2RETAIL.RETAIL_HUB.CCTV_ISSUES_FEED f, m
      where not coalesce(f.IS_HUB, false) and f.CREATED_IST::date between m.MTD_FROM and m.AS_OF),
hh as (
    select h.STORE_CODE as ST_CD,
           coalesce(g.STORE_NAME, h.STORE_NAME) as ST_NM,
           coalesce(h.TERRITORY_CODE, iff(regexp_like(h.ZONE_CODE, '^T[0-9]+-.*'), split_part(h.ZONE_CODE, '-', 1), 'NO TERRITORY')) as TERRITORY,
           coalesce(nullif(g.TERRITORY_EMP_NAME, ''), et.NAME) as TERRITORY_NM,
           h.ZONE_CODE as ZONE,
           coalesce(nullif(g.ZONE_EMP_NAME, ''), ez.NAME) as ZM_NM,
           h.CLUSTER_CODE as CLUSTER,
           coalesce(nullif(g.CLUSTER_EMP_NAME, ''), h.CLUSTER_HEAD_NAME, ec.NAME) as CM_NM
    from V2RETAIL.PULSE.V_STORE_HIERARCHY h
    left join V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY g on upper(trim(g.STORE_CODE)) = h.STORE_CODE
    left join V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER et on upper(trim(et.E_CODE)) = h.TERRITORY_HEAD_ECODE
    left join V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER ez on upper(trim(ez.E_CODE)) = h.ZONE_HEAD_ECODE
    left join V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER ec on upper(trim(ec.E_CODE)) = h.CLUSTER_HEAD_ECODE
    where h.ZONE_CODE is not null
    qualify row_number() over (partition by h.STORE_CODE order by g.STORE_CODE nulls last) = 1
)
select s.ST, coalesce(hh.ST_NM, s.ST) as STNM,
       hh.TERRITORY as ZONE, hh.TERRITORY_NM as ZM,      -- shown as TERRITORY / TERRITORY HEAD
       hh.ZONE as REGION, hh.ZM_NM as RM,                -- shown as ZONE / ZM NAME
       hh.CLUSTER as AREA, hh.CM_NM as CM                -- shown as CLUSTER / CM NAME
from s
join hh on hh.ST_CD = s.ST and hh.TERRITORY <> 'NO TERRITORY';

-- CCTVX_BASE: unchanged except "left join" -> "join", so issues of stores outside the hierarchy are left out (as Retail Ops)
create or replace view V2RETAIL.PULSE.CCTVX_BASE copy grants as
select f.*, f.CREATED_IST::date RDATE, least(5, ceil(day(f.CREATED_IST) / 7)) WK, iff(f.CREATED_IST::date = m.AS_OF, 1, 0) TD,
       iff(upper(f.STATUS) = 'RESOLVED', 1, 0) DONE, iff(upper(f.CRITICALITY) = 'CRITICAL', 1, 0) CRIT,
       case upper(f.PRIORITY) when 'URGENT' then 'VH' when 'HIGH' then 'H' when 'MEDIUM' then 'M' else coalesce(f.DISC_PRIORITY, '') end PRIO,
       coalesce(f.SCORE, f.PARAM_SCORE, 0) SC, coalesce(nullif(trim(f.DEPT), ''), '(blank)') LOC,
       s.STNM, s.ZONE, s.ZM, s.REGION, s.RM, s.AREA, s.CM, m.AS_OF, least(5, ceil(day(m.AS_OF) / 7)) - 1 CW
from V2RETAIL.RETAIL_HUB.CCTV_ISSUES_FEED f cross join V2RETAIL.PULSE.CCTVX_META m
join V2RETAIL.PULSE.CCTVX_STORES s on s.ST = f.STORE_CODE
where not coalesce(f.IS_HUB, false) and f.CREATED_IST::date between m.MTD_FROM and m.AS_OF;

-- check: 12 zones in 2 territories, no blank territory
select ZONE as TERRITORY, REGION as ZONE, any_value(ZM) as TERRITORY_HEAD, any_value(RM) as ZM, count(*) as STORES
from V2RETAIL.PULSE.CCTVX_STORES group by 1, 2 order by 1, 2;
