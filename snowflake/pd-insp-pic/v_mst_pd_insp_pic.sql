-- V2RETAIL.PULSE.V_MST_PD_INSP_PIC: one row per PLM inspiration picture (live mode) for the two B&M > PRODUCT DEVELOPMENT gap
-- reports (master pd-insp-pic): /mis/insp-pic-gap (DIV WISE SUB DIV MAJ CAT WISE INSP. PIC. GAP REPORT) and
-- /mis/insp-pic-app-delay (INSP. PIC. APP DELAY GAP REPORT). Format: Desktop "GAP REPORTS.xlsx" (user, 18-Dec-2026).
-- Source: BRONZE.PLM_INSPIRATIONS + BRONZE.PLM_INSPIRATION_APPROVAL_STEPS, copied from the PLM app (plm.v2retail.net) by
-- craftpack-studio scripts/sync-plm-to-snowflake.ts at 07:00 and 12:00 IST. DIV / SUB DIV from GOLD.DIM_PRODUCT_V2 by MAJ_CAT.
-- Approval chain: level 1 DES. HEAD (Design Head) -> 2 PD MGR (PD Head) -> 3 CAT HEAD (Category Head) -> 4 B&M HEAD.
-- Ageing (IST, worked out when read, so it keeps growing between syncs):
--   AGEING_DAYS      = days since the picture was submitted (INSP. PIC. GAP: pictures still pending approval);
--   LEVEL_AGE_DAYS   = days at its current level = since the last approval (not reversed) or, at level 1, since submission
--                      (APP DELAY);
--   ...>2 days       = more than 48 hours.
-- 18-Dec-2026 piyush. New columns go at the END (masters keep column order). COPY GRANTS keeps PULSE_SVC_ROLE's SELECT.
create or replace view V2RETAIL.PULSE.V_MST_PD_INSP_PIC copy grants
comment = 'PLM inspiration pictures (live) for the B&M > PRODUCT DEVELOPMENT INSP. PIC. gap reports (master pd-insp-pic): DIV / SUB DIV / MAJ CAT / MVGR 1, approval status and pending level (DES. HEAD / PD MGR / CAT HEAD / B&M HEAD), ageing since submission and at the current level. Source BRONZE.PLM_INSPIRATIONS (+ approval steps), synced 07:00 and 12:00 IST. 18-Dec-2026 piyush. Source: repo V2pulse snowflake/pd-insp-pic/v_mst_pd_insp_pic.sql'
as
with now_ist as (select convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz t),
mc as (select MAJ_CAT M, any_value("DIV") D, any_value(SUB_DIV) SD from V2RETAIL.GOLD.DIM_PRODUCT_V2 where MAJ_CAT is not null group by 1),
st as (select ARTICLE_ID, max(iff(DECISION = 'approved' and REVERSED_AT is null, DECIDED_AT, null)) LAST_APPROVED_AT,
              max_by(DECIDED_BY_NAME, iff(DECISION = 'approved' and REVERSED_AT is null, DECIDED_AT, null)) LAST_APPROVED_BY
       from V2RETAIL.BRONZE.PLM_INSPIRATION_APPROVAL_STEPS where MODE = 'live' group by 1),
b as (
  select i.*, coalesce(m.D, 'BLANK') DIV_, coalesce(m.SD, 'BLANK') SUB_DIV_, s.LAST_APPROVED_AT, s.LAST_APPROVED_BY,
         i.APPROVAL_STATUS = 'pending_approval' IS_PENDING,
         iff(i.APPROVAL_STATUS = 'pending_approval', iff(i.APPROVAL_LEVEL > 1, coalesce(s.LAST_APPROVED_AT, i.SUBMITTED_AT), i.SUBMITTED_AT), null) WAITING_SINCE_,
         n.t NOW_
  from V2RETAIL.BRONZE.PLM_INSPIRATIONS i
  cross join now_ist n
  left join mc m on m.M = i.MAJOR_CAT
  left join st s on s.ARTICLE_ID = i.ID
  where i.MODE = 'live')
select
  row_number() over (order by DIV_, SUB_DIV_, MAJOR_CAT, MVGR1, SUBMITTED_AT, CODE) as ROW_NO,
  CODE as INSP_NO, NAME as INSP_NAME, DIV_ as DIVISION, SUB_DIV_ as SUB_DIVISION, MAJOR_CAT as MAJ_CAT, MVGR1 as MVGR_1, MVGR2 as MVGR_2,
  INSPIRATION_TYPE as INSP_TYPE, INSPIRATION_PURPOSE as INSP_PURPOSE,
  case APPROVAL_STATUS when 'pending_approval' then 'PENDING' when 'rejected' then 'REJECTED' when 'approved' then 'APPROVED'
       else upper(APPROVAL_STATUS) end as STATUS,
  iff(IS_PENDING, APPROVAL_LEVEL, null) as PENDING_LEVEL,
  iff(IS_PENDING, case APPROVAL_LEVEL when 1 then 'DES. HEAD' when 2 then 'PD MGR' when 3 then 'CAT HEAD' when 4 then 'B&M HEAD'
                       else 'LEVEL ' || APPROVAL_LEVEL end, null) as PENDING_WITH,
  CREATED_BY_NAME as DESIGNER, LAST_APPROVED_BY,
  SUBMITTED_AT::date as SUBMITTED_DATE, to_char(SUBMITTED_AT, 'YYYY-MM-DD HH24:MI') as SUBMITTED_AT,
  to_char(WAITING_SINCE_, 'YYYY-MM-DD HH24:MI') as WAITING_SINCE,
  floor(timestampdiff('hour', SUBMITTED_AT, NOW_) / 24) as AGEING_DAYS,
  iff(IS_PENDING, floor(timestampdiff('hour', WAITING_SINCE_, NOW_) / 24), null) as LEVEL_AGE_DAYS,
  iff(IS_PENDING, 1, 0) as PENDING,
  iff(IS_PENDING and timestampdiff('hour', SUBMITTED_AT, NOW_) > 48, 1, 0) as OVER_2D,
  iff(IS_PENDING and APPROVAL_LEVEL = 1, 1, 0) as PEND_DES_HEAD,
  iff(IS_PENDING and APPROVAL_LEVEL = 2, 1, 0) as PEND_PD_MGR,
  iff(IS_PENDING and APPROVAL_LEVEL = 3, 1, 0) as PEND_CAT_HEAD,
  iff(IS_PENDING and APPROVAL_LEVEL = 4, 1, 0) as PEND_BM_HEAD,
  iff(IS_PENDING and APPROVAL_LEVEL = 1 and timestampdiff('hour', WAITING_SINCE_, NOW_) > 48, 1, 0) as DELAY_DES_HEAD,
  iff(IS_PENDING and APPROVAL_LEVEL = 2 and timestampdiff('hour', WAITING_SINCE_, NOW_) > 48, 1, 0) as DELAY_PD_MGR,
  iff(IS_PENDING and APPROVAL_LEVEL = 3 and timestampdiff('hour', WAITING_SINCE_, NOW_) > 48, 1, 0) as DELAY_CAT_HEAD,
  iff(IS_PENDING and APPROVAL_LEVEL = 4 and timestampdiff('hour', WAITING_SINCE_, NOW_) > 48, 1, 0) as DELAY_BM_HEAD,
  IMAGE_URL as PHOTO,
  to_char(SYNCED_AT, 'YYYY-MM-DD HH24:MI') as LAST_SYNC
from b;
