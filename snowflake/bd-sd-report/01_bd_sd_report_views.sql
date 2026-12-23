-- =============================================================================================
-- 01_bd_sd_report_views.sql  (16-Dec-2026)
--
-- Why: BD asked for the security-deposit (SD) report on V2Pulse in the team's "PULSE-FORMAT" layout
--   (summary by store type + one line per site). V2Pulse so far shows only the raw share sheets.
-- What: two read-only views over the BD share sheets already copied to GOLD (10:00 / 18:30 IST).
--   PULSE.V_BD_SD_REPORT_SITE     one line per site, PULSE-FORMAT columns, plus BD manager / zone / state
--   PULSE.V_BD_SD_REPORT_SUMMARY  one line per store type (UPC, OPENED, CANCELLED SITES)
-- Sources:
--   GOLD.BDM_PAYMENT_MASTER__SD                  UPC + OPENED sites (OPENING_STATUS)
--   GOLD.BDM_CANCELED_SITES_MASTER__MASTER_SHEET cancelled sites (amount given / refunded)
--   GOLD.BDM_AGREEMENT_MASTER__CANCEL            MOU area + rent of cancelled sites (18 of 42 found)
--   GOLD.BDM_SUPPLEMENTARY_MASTER__DONE          area in the signed supplementary
--   GOLD.DIM_ORG_STORE_HIERARCHY                 zone of the store (171 of 194 found; else empty)
-- Rules (sheet's own columns, checked on 16-Dec data):
--   TTL SD AS PER MOU AREA      = TTL_SD_AMT (SD given).  SD_COUNT x MOU_RENT was tried and does not
--                                 match the sheet on 105 of 194 sites, so it is not used.
--   TTL SD AS PER REVISE AREA   = TTL_SD (final rent x SD count); empty until the site is measured
--                                 and has an SD count.
--   RECOVERY SD AMOUNT          = SD given - revised SD, never negative; empty until measured.
--                                 Cancelled site: amount given - refund received, never negative.
-- Nothing in the sheets is corrected here. Lines that look wrong carry a DATA_NOTE instead
--   (final rent that looks like a rate, repeated code, no code, no SD count, also cancelled).
-- Owner DATA_PLATFORM_ADMIN (creator) + SELECT to PULSE_SVC_ROLE.
-- Undo: drop view V2RETAIL.PULSE.V_BD_SD_REPORT_SUMMARY; drop view V2RETAIL.PULSE.V_BD_SD_REPORT_SITE;
-- =============================================================================================

create view if not exists V2RETAIL.PULSE.V_BD_SD_REPORT_SITE
  comment = 'BD SD report, one line per site (PULSE-FORMAT). Sources: BD share sheets in GOLD. See snowflake/bd-sd-report.'
as
with zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), supp as (
  select upper(trim(ST_CD)) CODE, max(try_to_double(to_varchar(FINAL_AREA))) SUPP_AREA
  from V2RETAIL.GOLD.BDM_SUPPLEMENTARY_MASTER__DONE where ST_CD is not null group by 1
), agr as (
  select upper(trim(SITE_CODE)) CODE, max(try_to_double(to_varchar(TTL_MOU_AREA))) MOU_AREA,
         max(try_to_double(to_varchar(MOU_TOTAL_RENT))) MOU_RENT
  from V2RETAIL.GOLD.BDM_AGREEMENT_MASTER__CANCEL where SITE_CODE is not null group by 1
), cancelled as (
  select distinct upper(trim(ST_CD)) CODE from V2RETAIL.GOLD.BDM_CANCELED_SITES_MASTER__MASTER_SHEET where SN is not null
), sd as (
  select s.*, upper(trim(s.ST_CD)) CODE,
         count(*) over (partition by upper(trim(s.ST_CD))) CODE_LINES,
         (s.FINAL_MESNT is not null and s.SD_COUNT is not null) MEASURED
  from V2RETAIL.GOLD.BDM_PAYMENT_MASTER__SD s where s.S_NO is not null
), lines as (
  select iff(sd.OPENING_STATUS = 'OPENED', 2, 1) TYPE_ORDER, sd.ROW_NUM,
         iff(sd.OPENING_STATUS = 'OPENED', 'OPENED', 'UPC') STORE_TYPE,
         sd.SITE_NAME, sd.CODE SITE_CODE, sd.BD_RM_NAME BD_MANAGER_NM, sd.STATE,
         sd.MOU_AREA, sd.FINAL_MESNT AFTER_MEASUREMENT_AREA, supp.SUPP_AREA SUPPLEMENTARY_AREA,
         sd.MOU_RENT, sd.FNL_RENT REVISE_RENT,
         sd.TTL_SD_AMT SD_MOU, iff(sd.MEASURED, sd.TTL_SD, null) SD_REVISE,
         iff(sd.MEASURED, greatest(coalesce(sd.TTL_SD_AMT, 0) - coalesce(sd.TTL_SD, 0), 0), null) RECOVERY,
         nullif(array_to_string(array_construct_compact(
           iff(sd.CODE is null, 'NO STORE CODE', null),
           iff(sd.CODE is not null and sd.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
           iff(sd.FNL_RENT < 1000 and sd.FINAL_MESNT > 1000, 'FINAL RENT LOOKS LIKE A RATE', null),
           iff(sd.FINAL_MESNT is null, 'MEASUREMENT PENDING', null),
           iff(sd.FINAL_MESNT is not null and sd.SD_COUNT is null, 'NO SD COUNT', null),
           iff(sd.MOU_RENT is null, 'NO MOU RENT', null),
           iff(cancelled.CODE is not null, 'ALSO IN CANCELLED SITES', null)), '; '), '') DATA_NOTE,
         sd.LAST_REFRESHED
  from sd left join supp on supp.CODE = sd.CODE left join cancelled on cancelled.CODE = sd.CODE
  union all
  select 3, c.ROW_NUM, 'CANCELLED SITES', c.ST_NM, upper(trim(c.ST_CD)), c.RM, c.STATE,
         agr.MOU_AREA, null, null, agr.MOU_RENT, null,
         try_to_double(to_varchar(c.AMT_GIVEN_TO_LL_TTL)), null,
         greatest(coalesce(try_to_double(to_varchar(c.AMT_GIVEN_TO_LL_TTL)), 0)
                  - coalesce(try_to_double(to_varchar(c.REFUND_AMOUNT)), 0), 0),
         iff(agr.CODE is null, 'MOU AREA NOT IN AGREEMENT MASTER', null),
         c.LAST_REFRESHED
  from V2RETAIL.GOLD.BDM_CANCELED_SITES_MASTER__MASTER_SHEET c
  left join agr on agr.CODE = upper(trim(c.ST_CD))
  where c.SN is not null
)
select row_number() over (order by l.TYPE_ORDER, l.ROW_NUM) SR_NO,
       l.STORE_TYPE, l.SITE_NAME, l.SITE_CODE, l.BD_MANAGER_NM, zone.ZONE_CODE ZONE, l.STATE,
       l.MOU_AREA, l.AFTER_MEASUREMENT_AREA, l.AFTER_MEASUREMENT_AREA - l.MOU_AREA AREA_DIFF,
       l.MOU_RENT, l.REVISE_RENT, l.REVISE_RENT - l.MOU_RENT RENT_DIFF,
       l.SD_MOU TTL_SD_AS_PER_MOU_AREA, l.SD_REVISE TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA,
       l.SD_REVISE - l.SD_MOU SD_DIFF, l.RECOVERY RECOVERY_SD_AMOUNT,
       l.SUPPLEMENTARY_AREA, l.DATA_NOTE, l.LAST_REFRESHED
from lines l left join zone on zone.STORE_CODE = l.SITE_CODE
order by SR_NO;

create view if not exists V2RETAIL.PULSE.V_BD_SD_REPORT_SUMMARY
  comment = 'BD SD report summary by store type (PULSE-FORMAT top block). Reads PULSE.V_BD_SD_REPORT_SITE.'
as
select STORE_TYPE, count(*) SITES,
       sum(MOU_AREA) AREA_AT_THE_TIME_OF_MOU,
       sum(SUPPLEMENTARY_AREA) AREA_AT_THE_TIME_OF_SUPPLEMENTARY,
       sum(AFTER_MEASUREMENT_AREA) FINAL_AREA,
       round(div0null(sum(iff(AFTER_MEASUREMENT_AREA is not null, REVISE_RENT, null)),
                      sum(iff(REVISE_RENT is not null, AFTER_MEASUREMENT_AREA, null))), 2) FINAL_PSF_RENT,
       sum(TTL_SD_AS_PER_MOU_AREA) SD_AS_PER_MOU,
       sum(RECOVERY_SD_AMOUNT) RECOVERABLE_SECURITY,
       count_if(DATA_NOTE is not null) LINES_WITH_NOTE
from V2RETAIL.PULSE.V_BD_SD_REPORT_SITE
group by STORE_TYPE
order by decode(STORE_TYPE, 'UPC', 1, 'OPENED', 2, 3);

grant select on view V2RETAIL.PULSE.V_BD_SD_REPORT_SITE to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_BD_SD_REPORT_SUMMARY to role PULSE_SVC_ROLE;
