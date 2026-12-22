-- 04: BD SD AREA MISMATCH gap (applied 21-Dec-2026, live in V2RETAIL.PULSE).
-- SD MASTER areas (latest snapshot in BRONZE.DEPT_DASHBOARD_RAW) vs MEASUREMENT MASTER (GOLD.BDM_MEASUREMENT_MASTER__*),
-- same sources as V_BD_SD_REPORT_SITE. One row per mismatch (MOU AREA / FINAL AREA, 1 sq ft tolerance) + summary
-- by store type. Feeds BD -> MASTER -> GAP in V2Pulse.

create or replace view V2RETAIL.PULSE.V_BD_SD_AREA_GAP
comment = 'BD SD gap: SD MASTER areas vs MEASUREMENT MASTER (MOU area and after-measurement area, 1 sq ft tolerance). One row per mismatch. Same sources as V_BD_SD_REPORT_SITE. Added 2026-12-21.'
as
with latest as (
  select SHEET_NAME, ROW_NUM, CELLS, LOADED_AT, FILE_MODIFIED
  from V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW
  where FILE_NAME = 'SD MASTER.xlsx' and upper(FILE_PATH) like '%09-MASTER%49- SD MASTER%'
  qualify dense_rank() over (order by SNAPSHOT_DATE desc, FILE_MODIFIED desc) = 1
), raw as (
  select * from latest qualify row_number() over (partition by SHEET_NAME, ROW_NUM order by LOADED_AT desc) = 1
), norm as (
  select SHEET_NAME, ROW_NUM, CELLS, FILE_MODIFIED, transform(CELLS, c -> upper(trim(c::string))) H
  from raw where SHEET_NAME in ('OPENED STR', 'UPC STR')
), hdr as (
  select SHEET_NAME, ROW_NUM HDR_ROW, H from norm where array_contains('ST CD'::variant, H)
  qualify row_number() over (partition by SHEET_NAME order by ROW_NUM) = 1
), sd as (
  select iff(n.SHEET_NAME = 'OPENED STR', 'OPENED', 'UPC') STORE_TYPE, n.FILE_MODIFIED,
    try_to_double(get(n.CELLS, array_position('S NO'::variant, h.H))::string) S_NO,
    trim(get(n.CELLS, array_position('BD RM NAME'::variant, h.H))::string) BD_MANAGER_NM,
    trim(get(n.CELLS, array_position('STATE'::variant, h.H))::string) STATE,
    upper(trim(get(n.CELLS, array_position('ST CD'::variant, h.H))::string)) SITE_CODE,
    trim(get(n.CELLS, array_position('SITE NAME'::variant, h.H))::string) SITE_NAME,
    try_to_double(get(n.CELLS, array_position('MOU AREA'::variant, h.H))::string) SD_MOU_AREA,
    try_to_double(get(n.CELLS, array_position('MOU RENT'::variant, h.H))::string) MOU_RENT,
    try_to_double(get(n.CELLS, array_position('FINAL MESNT'::variant, h.H))::string) SD_FINAL_AREA
  from norm n join hdr h on h.SHEET_NAME = n.SHEET_NAME and n.ROW_NUM > h.HDR_ROW
), sd1 as (
  select * from sd where S_NO is not null and SITE_CODE is not null
  qualify row_number() over (partition by SITE_CODE order by STORE_TYPE desc) = 1
), mm as (
  select upper(trim(ST_CD)) CODE, 'OPENED STR' MM_SHEET, try_to_double(to_varchar(MOU_AREA)) MOU_AREA,
         try_to_double(to_varchar(AFTER_MEASUREMENT_AREA)) FINAL_AREA, MEASUREMENT_STATUS, to_varchar(SUPPLEMENTARY_STATUS) SUPPLEMENTARY_STATUS
  from V2RETAIL.GOLD.BDM_MEASUREMENT_MASTER__OPENED_STR where ST_CD is not null
  union all
  select upper(trim(ST_CD)), 'UPC STR', try_to_double(to_varchar(MOU_AREA)), try_to_double(to_varchar(AFTER_MEASUREMENT_AREA)),
         MEASUREMENT_STATUS, to_varchar(SUPPLEMENTARY_SENT_TO_LL)
  from V2RETAIL.GOLD.BDM_MEASUREMENT_MASTER__UPC_STR where ST_CD is not null
), meas as (
  select * from mm qualify row_number() over (partition by CODE order by FINAL_AREA desc nulls last) = 1
), zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), g0 as (
  select s.*, m.MM_SHEET, m.MEASUREMENT_STATUS, m.SUPPLEMENTARY_STATUS, k.GAP_TYPE,
         iff(k.GAP_TYPE = 'MOU AREA MISMATCH', s.SD_MOU_AREA, s.SD_FINAL_AREA) SD_AREA,
         iff(k.GAP_TYPE = 'MOU AREA MISMATCH', m.MOU_AREA, m.FINAL_AREA) MEASUREMENT_AREA
  from sd1 s join meas m on m.CODE = s.SITE_CODE
  cross join (select column1 GAP_TYPE from values ('MOU AREA MISMATCH'), ('FINAL AREA MISMATCH')) k
), g as (
  select * from g0 where SD_AREA is not null and MEASUREMENT_AREA is not null and abs(SD_AREA - MEASUREMENT_AREA) >= 1
)
select g.STORE_TYPE, g.SITE_CODE, g.SITE_NAME, g.BD_MANAGER_NM, z.ZONE_CODE ZONE, g.STATE, g.GAP_TYPE,
       g.SD_AREA SD_MASTER_AREA, g.MEASUREMENT_AREA MEASUREMENT_MASTER_AREA, g.SD_AREA - g.MEASUREMENT_AREA AREA_DIFF,
       round(g.MOU_RENT / nullif(g.SD_MOU_AREA, 0), 2) PSF_RENT,
       round(abs(g.SD_AREA - g.MEASUREMENT_AREA) * g.MOU_RENT / nullif(g.SD_MOU_AREA, 0)) MONTHLY_RENT_IMPACT,
       g.MM_SHEET MEASUREMENT_SHEET, g.MEASUREMENT_STATUS, g.SUPPLEMENTARY_STATUS,
       to_varchar(g.FILE_MODIFIED, 'DD-MM-YYYY HH24:MI') LAST_REFRESHED
from g left join zone z on z.STORE_CODE = g.SITE_CODE;

create or replace view V2RETAIL.PULSE.V_BD_SD_AREA_GAP_SUMMARY
comment = 'BD SD area-mismatch gap summary by store type + TOTAL. Reads PULSE.V_BD_SD_AREA_GAP. Added 2026-12-21.'
as
select coalesce(STORE_TYPE, 'TOTAL') STORE_TYPE,
       count(distinct iff(GAP_TYPE = 'MOU AREA MISMATCH', SITE_CODE, null)) MOU_MISMATCH_SITES,
       sum(iff(GAP_TYPE = 'MOU AREA MISMATCH', abs(AREA_DIFF), 0)) MOU_DIFF_SQFT,
       count(distinct iff(GAP_TYPE = 'FINAL AREA MISMATCH', SITE_CODE, null)) FINAL_MISMATCH_SITES,
       sum(iff(GAP_TYPE = 'FINAL AREA MISMATCH', abs(AREA_DIFF), 0)) FINAL_DIFF_SQFT,
       sum(iff(GAP_TYPE = 'FINAL AREA MISMATCH', MONTHLY_RENT_IMPACT, 0)) FINAL_MONTHLY_RENT_IMPACT,
       count(distinct SITE_CODE) SITES_WITH_GAP,
       max(LAST_REFRESHED) LAST_REFRESHED
from V2RETAIL.PULSE.V_BD_SD_AREA_GAP
group by rollup (STORE_TYPE);
