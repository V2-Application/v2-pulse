-- Vendor PPT (B&M > PPT TO PO, MIS page /mis/vendor-ppt, master bm-vendor-ppt), 16-Dec-2026 piyush.
-- The buying portal's PPT -> PO routing table (buying.v2retail.net/ppt-routing), vendor (PRES-) and app (APP-) presentations, with its
-- tabs PENDING / DONE / ON HOLD / REJECTED, refreshed daily with the 07:00 IST SRM snapshot.
--   PENDING  = BRONZE.SRM_PPT_ROUTING_PENDING (the portal's own list_ppt_routing(status=pending, exclude_hold), latest snapshot), steps on
--              the portal's 14-step routing (PULSE.PPT_ROUTING_*): LAST DONE, CURRENT STATUS, PROGRESS x/14, lot and process ageing.
--   the rest = BRONZE.SRM_PRESENTATIONS (latest snapshot), bucketed like the portal page (lifecycleBucket): rejected, or closed without a PO
--              -> REJECTED; hold -> ON HOLD; a PO number -> DONE. Fabric presentations are left out, as on the portal.
-- Owner DATA_PLATFORM_ADMIN.
create or replace view V2RETAIL.PULSE.V_MST_VENDOR_PPT
  comment = 'V2Pulse master bm-vendor-ppt (MIS page /mis/vendor-ppt): the buying portal PPT -> PO routing table for vendor (PRES-) and app (APP-) presentations, tabs PENDING / DONE / ON HOLD / REJECTED, 14-step routing. Daily SRM snapshot (BRONZE.SRM_PPT_ROUTING_PENDING + BRONZE.SRM_PRESENTATIONS).'
as
with
snap as (select max(SNAPSHOT_DATE) d, max(LOADED_AT) ld from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING),
pen as (
  select r.* from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING r, snap
  where r.SNAPSHOT_DATE = snap.d and r.LOADED_AT >= dateadd(minute, -10, snap.ld) and V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(r.PPT_NO)
),
psnap as (select max(SNAPSHOT_DATE) d, max(LOADED_AT) ld from V2RETAIL.BRONZE.SRM_PRESENTATIONS),
pres as (
  select p.* from V2RETAIL.BRONZE.SRM_PRESENTATIONS p, psnap
  where p.SNAPSHOT_DATE = psnap.d and p.LOADED_AT >= dateadd(minute, -10, psnap.ld) and V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(p.REF_NO)
),
vn as (   -- vendor names as the portal shows them (routing tables), else SAP
  select PRESENTATION_ID, max(VENDOR_NAME) VENDOR_NAME from (
    select PRESENTATION_ID, VENDOR_NAME from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING where VENDOR_NAME is not null
    union all select PRESENTATION_ID, VENDOR_NAME from V2RETAIL.BRONZE.SRM_PPT_ROUTING_ALL where VENDOR_NAME is not null) group by 1
),
lf as (select ltrim(LIFNR, '0') vc, max(NAME1) NAME1 from V2RETAIL.BRONZE.LFA1 group by 1),
p_rows as (
  select iff(trim(coalesce(r.PO_NUMBER, '')) <> '', 'DONE', 'PENDING') STATUS,
         r.PRESENTATION_ID, r.PPT_NO, r.VENDOR_CODE, r.VENDOR_NAME, r.DIVISION, r.SUBDIVISION, r.MAJOR_CATEGORY,
         r.CREATED_AT, r.LAST_UPDATE_AT,
         nullif(V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(r.PPT_NO, r.LAST_DONE_STEP_NO), '') LAST_DONE,
         nullif(V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(r.PPT_NO, r.CURRENT_PENDING_STEP_NO), '') CURRENT_STATUS,
         V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(r.PPT_NO, r.CURRENT_PENDING_STEP_NO) STEP_NO,
         V2RETAIL.PULSE.PPT_ROUTING_DONE_COUNT(r.PPT_NO, r.LAST_DONE_STEP_NO) || '/' || V2RETAIL.PULSE.PPT_ROUTING_TOTAL_STEPS(r.PPT_NO) PROGRESS,
         greatest(0, datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE)) LOT_AGEING_DAYS,
         greatest(0, datediff(day, convert_timezone('Asia/Kolkata', coalesce(r.LAST_DONE_AT, r.CREATED_AT))::date, r.SNAPSHOT_DATE)) PROCESS_AGEING_DAYS,
         nullif(trim(r.PO_NUMBER), '') PO_NUMBER, null::timestamp_tz PO_AT
  from pen r
),
o_rows as (
  select case when lower(p.STATUS) = 'rejected' then 'REJECTED'
              when lower(p.STATUS) in ('hold', 'on_hold') then 'ON HOLD'
              when trim(coalesce(p.PO_NUMBER, '')) = '' and lower(p.STATUS) in ('closed_no_po', 'closed') then 'REJECTED'
              when trim(coalesce(p.PO_NUMBER, '')) <> '' then 'DONE' end STATUS,
         p.PRESENTATION_ID, p.REF_NO PPT_NO, p.VENDOR_CODE, coalesce(vn.VENDOR_NAME, lf.NAME1) VENDOR_NAME, p.DIVISION,
         p.SUB_DIVISION SUBDIVISION, p.MAJOR_CATEGORY, p.CREATED_AT, coalesce(p.UPDATED_AT, p.CREATED_AT) LAST_UPDATE_AT,
         null::varchar LAST_DONE,
         case lower(p.STATUS) when 'po_created' then 'PO CREATED' when 'closed_with_po' then 'CLOSED WITH PO'
              when 'rejected' then 'REJECTED' when 'hold' then 'ON HOLD' when 'on_hold' then 'ON HOLD'
              when 'closed_no_po' then 'CLOSED NO PO' when 'closed' then 'CLOSED' else upper(replace(p.STATUS, '_', ' ')) end CURRENT_STATUS,
         null::number STEP_NO, null::varchar PROGRESS,
         iff(p.PO_CREATED_AT is null, null,
             greatest(0, datediff(day, convert_timezone('Asia/Kolkata', p.CREATED_AT)::date, convert_timezone('Asia/Kolkata', p.PO_CREATED_AT)::date))) LOT_AGEING_DAYS,
         null::number PROCESS_AGEING_DAYS, nullif(trim(p.PO_NUMBER), '') PO_NUMBER, p.PO_CREATED_AT PO_AT
  from pres p
  left join vn on vn.PRESENTATION_ID = p.PRESENTATION_ID
  left join lf on lf.vc = ltrim(p.VENDOR_CODE, '0')
  where p.PRESENTATION_ID not in (select PRESENTATION_ID from pen)
    -- fabric presentations are not on the PPT routing page (portal _is_fabric_presentation, as SILVER.SRM_PPT_ROUTING_LINE)
    and not ( upper(coalesce(p.DIVISION, '')) in ('WOVEN', 'KNITS', 'DENIM')
      or upper(coalesce(p.MAJOR_CATEGORY, '')) in ('COTTON POLY','KNITS','WOVEN','DENIM','SHIRTING','SUITING','LYCRA','COTTON',
           'POLY','VISCOSE','RAYON','LINEN','FABRIC','NYLON','SILK','WOOL','SPANDEX','POLYESTER')
      or upper(coalesce(p.MAJOR_CATEGORY, '')) like '%FABRIC%' or upper(coalesce(p.MAJOR_CATEGORY, '')) like '%KNIT%'
      or upper(coalesce(p.MAJOR_CATEGORY, '')) like '%WOVEN%' or upper(coalesce(p.MAJOR_CATEGORY, '')) like '%DENIM%' )
),
u as (
  select * from p_rows
  union all
  select * from o_rows where STATUS is not null   -- still open in SRM but not in the portal's pending list = not on the page
),
typ as (select PRESENTATION_ID, initcap(replace(max(SUBMISSION_TYPE), '_', ' ')) SUBMISSION_TYPE from pres group by 1)   -- the portal's PPT TYPE (ppt_type, e.g. Physical) is not in the Snowflake copy
select
  row_number() over (order by u.CREATED_AT desc, u.PPT_NO)                                    as ROW_NO,
  u.STATUS                                                                                       as STATUS,
  convert_timezone('Asia/Kolkata', u.CREATED_AT)::date                                         as PPT_REC_DATE,
  to_varchar(convert_timezone('Asia/Kolkata', u.CREATED_AT)::timestamp_ntz, 'YYYY-MM-DD HH24:MI') as PPT_REC_TIME,
  u.PPT_NO                                                                                       as PPT_NUMBER,
  t.SUBMISSION_TYPE                                                                              as SUBMISSION_TYPE,
  split_part(u.PPT_NO, '-', 1)                                                                   as SOURCE,
  u.VENDOR_NAME                                                                                  as VENDOR_NAME,
  ltrim(u.VENDOR_CODE, '0')                                                                      as VENDOR_CODE,
  u.DIVISION                                                                                     as DIVISION,
  u.SUBDIVISION                                                                                  as SUB_DIVISION,
  u.MAJOR_CATEGORY                                                                               as MAJ_CAT,
  u.LAST_DONE                                                                                    as LAST_DONE,
  u.CURRENT_STATUS                                                                               as CURRENT_STATUS,
  u.STEP_NO                                                                                      as STEP_NO,
  u.LOT_AGEING_DAYS                                                                              as LOT_AGEING_DAYS,
  u.PROCESS_AGEING_DAYS                                                                          as PROCESS_AGEING_DAYS,
  u.PROGRESS                                                                                     as PROGRESS,
  to_varchar(convert_timezone('Asia/Kolkata', u.LAST_UPDATE_AT)::timestamp_ntz, 'YYYY-MM-DD HH24:MI') as LAST_UPDATE,
  u.PO_NUMBER                                                                                    as PO_NUMBER,
  convert_timezone('Asia/Kolkata', u.PO_AT)::date                                              as PO_DATE,
  u.PRESENTATION_ID                                                                              as PRESENTATION_ID,
  (select to_varchar(convert_timezone('America/Los_Angeles', 'Asia/Kolkata', max(LOADED_AT)), 'DD-Mon-YYYY HH24:MI') || ' IST'
     from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING)                                             as LAST_REFRESHED
from u left join typ t on t.PRESENTATION_ID = u.PRESENTATION_ID;
grant select on view V2RETAIL.PULSE.V_MST_VENDOR_PPT to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_MST_VENDOR_PPT to role PROGRAMMER_DEV_ROLE;
