-- V2RETAIL.PULSE.V_MST_PD_PLM_GAP: one row per PLM techpack article (live mode, work started = stage <> 'empty') for the 17
-- B&M > PRODUCT DEVELOPMENT gap reports of Desktop "GAP REPORTS (1).xlsx" (user, 22-Dec-2026), master pd-plm-gap,
-- page pulse/mis_ui/pages/pd-plm-gap.js. The first two sheets (INSP. PIC.) are V_MST_PD_INSP_PIC.
-- Source: the full PLM mirror V2RETAIL.PLM.* (craftpack-studio scripts/sync-plm-mirror-to-snowflake.ts, 07:00 + 12:00 IST;
-- PLM timestamps there are IST). DIV / SUB DIV from GOLD.DIM_PRODUCT_V2 by MAJ_CAT (as the INSP. PIC. reports).
--
-- 22-Dec-2026: BUILT AS SHELLS. On this day every PLM table these rules read is empty (styles, style_development, tech packs and their
-- approvals / changes, sampling, sample differences, season milestones, vendor sample requests) and all 17,040 techpack articles
-- are at stage 'empty', so every report shows 0. The rules below are read from the PLM schema and code, NOT checked on data:
-- confirm each one with the PD team once PLM is used. Flags are 1/0 per article; today = IST now; "> N days" = more than N*24 hours.
--   TP_PLAN / TP_PREP_DELAY     Tech Pack Preparation plan vs actual: plan = season milestone 'tech_pack_creation' for the
--                               style's season (and drop); actual = first tech pack created; delay = actual (or now) > plan + 2 days.
--   TP_PEND_* / TP_DELAY_*      Tech Pack approval: latest tech pack 'pending_approval'; level 1 DES. HEAD, 2 PD MGR (PLM has no
--                               CAT HEAD level for tech packs, so CAT HEAD is always 0); waiting since the last level-1 approval
--                               of that pack, else the pack's last update; delay > 2 days.
--   FAB_ID_PLAN / FAB_ID_DELAY  Fabric Identification: article fabric_awaited_at -> fabric_aligned_at (or now) > 2 days.
--   FS_TOT / FS_PEND / FS_DELAY_*  Final Sample Approval: sample recorded (style_development.sample_recorded_at); pending =
--                               stage 'in_approval' at approval_level 1 (DES. HEAD) / 2 (PD MGR); delay > 1 day since submitted_at.
--   APP_DEV                     Sample approved (style_development.approved_at) with sample differences recorded; remarks = areas.
--   APP_REJ                     Sample approval rejection: a tech pack approval 'changes_requested' (PLM's sample rejection);
--                               REJ BY = who asked, remarks = comment.
--   SAMP_REJ                    Sample rejection at receipt: sampling_receipts.result = 'fail'.
--   DES_CHG                     Design changed after sample approval: a tech pack change raised after approved_at, not a fabric field.
--   FAB_OPT_DELAY               Fabric options submission delay: always 0 for now. The closest PLM record (vendor_sample_requests,
--                               'awaiting' > 3 days) is not in the V2RETAIL.PLM mirror; grouped WEAVE01 / MVGR2 / vendor.
--   TRIM_DELAY                  Trim & accessories identification: PLM has no field for it yet - always 0.
--   SAMP_QC_FAIL                Sample quality failure: sampling approval 'fail' more than 3 days old and no later 'pass'.
--   TP_MISMATCH                 Approved sample vs tech pack mismatch: a newer tech pack than the approved V2 (latest pack <> V2 pack).
--   FAB_CHG                     Fabric changed after sample approval: a tech pack change after approved_at on a fabric field.
--   HANDOVER_DELAY              Approved sample handover to production: approved and not sent to buying > 2 days after approval.
--   SS_PLAN / SS_DELAY          Sample submission plan vs actual: plan = milestone 'sample_received'; actual = sample_received_on;
--                               delay = actual (or today) > plan + 2 days.
--   TNA_NOT_UPD                 PD TNA not updated: started, not approved / handed to PO, stage unchanged for more than 7 days.
--   NO_BULK_REF                 Final approved sample not available for bulk reference: sent to buying but no sampling handover row.
-- New columns go at the END (masters keep column order). COPY GRANTS keeps PULSE_SVC_ROLE's SELECT. 22-Dec-2026 piyush.
create or replace view V2RETAIL.PULSE.V_MST_PD_PLM_GAP copy grants
comment = 'PLM techpack articles (live, started) with one 1/0 flag per B&M > PRODUCT DEVELOPMENT gap report of GAP REPORTS (1).xlsx (tech pack, fabric identification, sample approval / rejection / deviation, handover, TNA). Source V2RETAIL.PLM mirror (07:00 + 12:00 IST). Rules not yet checked on data (PLM empty on 22-Dec-2026). 22-Dec-2026 piyush. Source: repo V2pulse snowflake/pd-plm-gap/v_mst_pd_plm_gap.sql'
as
with now_ist as (select convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz t),
mc as (select MAJ_CAT M, any_value("DIV") D, any_value(SUB_DIV) SD from V2RETAIL.GOLD.DIM_PRODUCT_V2 where MAJ_CAT is not null group by 1),
who as (select USER_ID U, max(DISPLAY_NAME) N from V2RETAIL.PLM.PROFILES group by 1),
a as (select * from V2RETAIL.PLM.TECHPACK_DIRECT_ARTICLES where MODE = 'live' and STAGE <> 'empty'),
sty as (select * from V2RETAIL.PLM.STYLES where MODE = 'live'),
sd as (select * from V2RETAIL.PLM.STYLE_DEVELOPMENT where MODE = 'live'),
ms as (select SEASON_ID, DROP_ID, STAGE, TARGET_DATE from V2RETAIL.PLM.SEASON_MILESTONES),
tp as (select * from V2RETAIL.PLM.TECH_PACKS where MODE = 'live'),
tpf as (select STYLE_ID, min(CREATED_AT) FIRST_PACK_AT from tp group by 1),
tpl as (select * from tp qualify row_number() over (partition by STYLE_ID order by VERSION desc, CREATED_AT desc) = 1),
tpa as (select * from V2RETAIL.PLM.TECH_PACK_APPROVALS where MODE = 'live'),
l1 as (select PACK_ID, max(DECIDED_AT) L1_AT from tpa where LEVEL = 1 and DECISION = 'approved' group by 1),
rej as (select STYLE_ID, count(*) N, max_by(DECIDED_BY, DECIDED_AT) BY_, max_by(COMMENT, DECIDED_AT) RMK
        from tpa where DECISION = 'changes_requested' group by 1),
chg as (select p.STYLE_ID, c.* from V2RETAIL.PLM.TECH_PACK_CHANGES c join tp p on p.ID = c.TECH_PACK_ID where c.MODE = 'live'),
dif as (select STYLE_ID, count(*) N, listagg(AREA || ': ' || coalesce(V1_VALUE, '') || ' -> ' || coalesce(SAMPLE_VALUE, ''), '; ') within group (order by CREATED_AT) RMK
        from V2RETAIL.PLM.STYLE_SAMPLE_DIFFERENCES where MODE = 'live' group by 1),
rcp as (select STYLE_ID, count_if(RESULT = 'fail') FAILS, max_by(REMARKS, iff(RESULT = 'fail', RECEIVED_DATE, null)) RMK
        from V2RETAIL.PLM.SAMPLING_RECEIPTS where MODE = 'live' group by 1),
apv as (select STYLE_ID, max(iff(APPROVAL_RESULT = 'fail', coalesce(APPROVAL_DATE::timestamp_ntz, CREATED_AT), null)) LAST_FAIL,
               max(iff(APPROVAL_RESULT = 'pass', coalesce(APPROVAL_DATE::timestamp_ntz, CREATED_AT), null)) LAST_PASS,
               max_by(REMARKS, iff(APPROVAL_RESULT = 'fail', CREATED_AT, null)) RMK
        from V2RETAIL.PLM.SAMPLING_APPROVALS where MODE = 'live' group by 1),
hnd as (select STYLE_ID, min(HANDOVER_DATE) HANDOVER_DATE from V2RETAIL.PLM.SAMPLING_HANDOVERS where MODE = 'live' group by 1),
ven as (select ID, CODE, NAME from V2RETAIL.PLM.VENDORS),
msx as (select s.ID STYLE_ID, max(iff(ms.STAGE = 'tech_pack_creation', ms.TARGET_DATE, null)) TP_PLAN_DT,
               max(iff(ms.STAGE = 'sample_received', ms.TARGET_DATE, null)) SS_PLAN_DT
        from sty s join ms on ms.SEASON_ID = s.SEASON_ID and (ms.DROP_ID = s.DROP_ID or ms.DROP_ID is null) group by 1),
chx as (select c.STYLE_ID, (coalesce(c.FIELD_KEY, '') ilike '%fab%' or coalesce(c.SECTION, '') ilike '%fab%') IS_FAB, c.RAISED_AT, c.RAISED_BY,
               coalesce(c.FIELD_LABEL, c.FIELD_KEY) || ': ' || coalesce(c.OLD_VALUE, '') || ' -> ' || coalesce(c.NEW_VALUE, '') TXT
        from chg c join sd on sd.STYLE_ID = c.STYLE_ID where c.RAISED_AT > sd.APPROVED_AT),
cha as (select STYLE_ID, count_if(not IS_FAB) DES_CHG_N, max_by(TXT, iff(not IS_FAB, RAISED_AT, null)) DES_CHG_RMK,
               max_by(RAISED_BY, iff(not IS_FAB, RAISED_AT, null)) DES_CHG_BY, count_if(IS_FAB) FAB_CHG_N, max_by(TXT, iff(IS_FAB, RAISED_AT, null)) FAB_CHG_RMK
        from chx group by 1),
b as (
  select a.ID ART_ID, a.ARTICLE_NO, a.MAJOR_CATEGORY MAJ_CAT_, coalesce(m.D, 'BLANK') DIV_, coalesce(m.SD, 'BLANK') SUB_DIV_,
         coalesce(nullif(a.OPTION_MVGR1, ''), nullif(a.PLANNED_MVGR, ''), nullif(a.M_MAIN_MVGR, ''), 'BLANK') MVGR1_,
         coalesce(nullif(a.M_FAB_MAIN_MVGR_2, ''), 'BLANK') MVGR2_, coalesce(nullif(a.M_WEAVE_01, ''), 'BLANK') WEAVE01_,
         a.STAGE, a.STAGE_CHANGED_AT, a.WORK_OPENED_AT, a.FABRIC_AWAITED_AT, a.FABRIC_ALIGNED_AT, a.STYLE_ID, d1.N DESIGNER_,
         sd.STAGE DEV_STAGE, sd.APPROVAL_LEVEL, sd.SUBMITTED_AT, sd.APPROVED_AT, sd.SAMPLE_RECORDED_AT, sd.SAMPLE_RECEIVED_ON,
         sd.SENT_TO_BUYING_AT, sd.V2_PACK_ID,
         coalesce(v.CODE, nullif(a.VENDOR_CODE, '')) VEND_CODE_, coalesce(v.NAME, nullif(sd.VENDOR_NAME, '')) VEND_NAME_,
         mx.TP_PLAN_DT, mx.SS_PLAN_DT,
         tf.FIRST_PACK_AT, tl.ID LAST_PACK_ID, tl.VERSION LAST_PACK_VER, tl.STATUS LAST_PACK_STATUS,
         iff(tl.STATUS = 'pending_approval', iff(l1.L1_AT is not null, 2, 1), null) TP_LEVEL,
         iff(tl.STATUS = 'pending_approval', coalesce(l1.L1_AT, tl.UPDATED_AT, tl.CREATED_AT), null) TP_WAIT_SINCE,
         rj.N REJ_N, rw.N REJ_BY_, rj.RMK REJ_RMK, df.N DIF_N, df.RMK DIF_RMK, rc.FAILS RCP_FAILS, rc.RMK RCP_RMK,
         ap.LAST_FAIL, ap.LAST_PASS, ap.RMK APV_RMK, h.HANDOVER_DATE,
         ca.DES_CHG_N, ca.DES_CHG_RMK, cw.N DES_CHG_BY_, ca.FAB_CHG_N, ca.FAB_CHG_RMK,
         a.PLM_SYNCED_AT, n.t NOW_
  from a
  cross join now_ist n
  left join mc m on m.M = a.MAJOR_CATEGORY
  left join who d1 on d1.U = a.DESIGNER_ID
  left join msx mx on mx.STYLE_ID = a.STYLE_ID
  left join sd on sd.STYLE_ID = a.STYLE_ID
  left join ven v on v.ID = sd.VENDOR_ID
  left join cha ca on ca.STYLE_ID = a.STYLE_ID
  left join who cw on cw.U = ca.DES_CHG_BY
  left join tpf tf on tf.STYLE_ID = a.STYLE_ID
  left join tpl tl on tl.STYLE_ID = a.STYLE_ID
  left join l1 on l1.PACK_ID = tl.ID
  left join rej rj on rj.STYLE_ID = a.STYLE_ID
  left join who rw on rw.U = rj.BY_
  left join dif df on df.STYLE_ID = a.STYLE_ID
  left join rcp rc on rc.STYLE_ID = a.STYLE_ID
  left join apv ap on ap.STYLE_ID = a.STYLE_ID
  left join hnd h on h.STYLE_ID = a.STYLE_ID)
select
  row_number() over (order by DIV_, SUB_DIV_, MAJ_CAT_, MVGR1_, ARTICLE_NO) as ROW_NO,
  ARTICLE_NO, DIV_ as DIVISION, SUB_DIV_ as SUB_DIVISION, MAJ_CAT_ as MAJ_CAT, MVGR1_ as MVGR_1, MVGR2_ as MVGR_2, WEAVE01_ as WEAVE_01,
  VEND_CODE_ as VEND_CODE, VEND_NAME_ as VEND_NAME, upper(STAGE) as STAGE, upper(DEV_STAGE) as DEV_STAGE, DESIGNER_ as DESIGNER,
  to_char(STAGE_CHANGED_AT, 'YYYY-MM-DD HH24:MI') as STAGE_CHANGED_AT,
  -- Tech Pack Preparation plan vs actual
  TP_PLAN_DT as TP_PLAN_DATE, FIRST_PACK_AT::date as TP_ACT_DATE,
  iff(TP_PLAN_DT is not null, 1, 0) as TP_PLAN,
  iff(TP_PLAN_DT is not null and coalesce(FIRST_PACK_AT, NOW_) > dateadd('day', 2, TP_PLAN_DT::timestamp_ntz), 1, 0) as TP_PREP_DELAY,
  -- Tech Pack approval
  iff(TP_LEVEL is not null, 1, 0) as TP_PEND,
  iff(TP_LEVEL = 1, 1, 0) as TP_PEND_DES_HEAD, iff(TP_LEVEL = 2, 1, 0) as TP_PEND_PD_MGR, 0 as TP_PEND_CAT_HEAD,
  iff(TP_LEVEL = 1 and timestampdiff('hour', TP_WAIT_SINCE, NOW_) > 48, 1, 0) as TP_DELAY_DES_HEAD,
  iff(TP_LEVEL = 2 and timestampdiff('hour', TP_WAIT_SINCE, NOW_) > 48, 1, 0) as TP_DELAY_PD_MGR, 0 as TP_DELAY_CAT_HEAD,
  -- Fabric identification
  iff(FABRIC_AWAITED_AT is not null, 1, 0) as FAB_ID_PLAN,
  iff(FABRIC_AWAITED_AT is not null and timestampdiff('hour', FABRIC_AWAITED_AT, coalesce(FABRIC_ALIGNED_AT, NOW_)) > 48, 1, 0) as FAB_ID_DELAY,
  -- Final sample approval
  iff(SAMPLE_RECORDED_AT is not null, 1, 0) as FS_TOT,
  iff(DEV_STAGE = 'in_approval', 1, 0) as FS_PEND,
  iff(DEV_STAGE = 'in_approval' and APPROVAL_LEVEL = 1 and timestampdiff('hour', SUBMITTED_AT, NOW_) > 24, 1, 0) as FS_DELAY_DES_HEAD,
  iff(DEV_STAGE = 'in_approval' and APPROVAL_LEVEL = 2 and timestampdiff('hour', SUBMITTED_AT, NOW_) > 24, 1, 0) as FS_DELAY_PD_MGR,
  0 as FS_DELAY_CAT_HEAD,
  -- Approval with deviations / rejections / changes
  iff(APPROVED_AT is not null and DIF_N > 0, 1, 0) as APP_DEV, iff(APPROVED_AT is not null and DIF_N > 0, DIF_RMK, null) as APP_DEV_RMK,
  iff(REJ_N > 0, 1, 0) as APP_REJ, REJ_BY_ as APP_REJ_BY, REJ_RMK as APP_REJ_RMK,
  iff(RCP_FAILS > 0, 1, 0) as SAMP_REJ, RCP_RMK as SAMP_REJ_RMK,
  iff(DES_CHG_N > 0, 1, 0) as DES_CHG, DES_CHG_RMK, DES_CHG_BY_ as DES_CHG_BY,
  0 as FAB_OPT_DELAY,
  0 as TRIM_DELAY,
  iff(LAST_FAIL is not null and (LAST_PASS is null or LAST_PASS < LAST_FAIL) and timestampdiff('hour', LAST_FAIL, NOW_) > 72, 1, 0) as SAMP_QC_FAIL,
  APV_RMK as SAMP_QC_RMK,
  iff(APPROVED_AT is not null and V2_PACK_ID is not null and LAST_PACK_ID <> V2_PACK_ID, 1, 0) as TP_MISMATCH,
  iff(APPROVED_AT is not null and V2_PACK_ID is not null and LAST_PACK_ID <> V2_PACK_ID, 'Latest tech pack V' || LAST_PACK_VER || ' is newer than the approved one', null) as TP_MISMATCH_RMK,
  iff(FAB_CHG_N > 0, 1, 0) as FAB_CHG, FAB_CHG_RMK,
  iff(APPROVED_AT is not null and timestampdiff('hour', APPROVED_AT, coalesce(SENT_TO_BUYING_AT, NOW_)) > 48, 1, 0) as HANDOVER_DELAY,
  -- Sample submission plan vs actual
  SS_PLAN_DT as SS_PLAN_DATE, SAMPLE_RECEIVED_ON as SS_ACT_DATE, iff(SS_PLAN_DT is not null, 1, 0) as SS_PLAN,
  iff(SS_PLAN_DT is not null and coalesce(SAMPLE_RECEIVED_ON, NOW_::date) > dateadd('day', 2, SS_PLAN_DT), 1, 0) as SS_DELAY,
  -- TNA / bulk reference
  iff(STAGE not in ('approved', 'handed_to_po') and timestampdiff('hour', coalesce(STAGE_CHANGED_AT, WORK_OPENED_AT), NOW_) > 168, 1, 0) as TNA_NOT_UPD,
  iff(SENT_TO_BUYING_AT is not null and HANDOVER_DATE is null, 1, 0) as NO_BULK_REF,
  to_char(PLM_SYNCED_AT, 'YYYY-MM-DD HH24:MI') as LAST_SYNC
from b;
