-- PULSE.V_BI_PPT_TO_PO_SRC with the shown 14-step labels (16-Dec-2026). Backup: backup_20261216/views_get_ddl.txt (owner DATA_PLATFORM_ADMIN).
create or replace view V2RETAIL.PULSE.V_BI_PPT_TO_PO_SRC(
	STATUS,
	PPT_NUMBER,
	PPT_TYPE,
	VENDOR_CODE,
	VENDOR_NAME,
	DIVISION,
	SUB_DIVISION,
	MAJOR_CATEGORY,
	PPT_REC_DATE,
	LAST_DONE,
	CURRENT_STATUS,
	STEPS_DONE,
	LOT_AGEING_DAYS,
	PROCESS_AGEING_DAYS,
	LAST_UPDATE,
	GAP,
	ATR,
	PO_OFFICER,
	PO_NUMBER,
	PO_DATE,
	PPT_REC_DAY,
	PPT_REC_MONTH,
	PPTS,
	P_PPT_NUMBER,
	P_PPT_TYPE,
	P_VENDOR_CODE,
	P_VENDOR_NAME,
	P_DIVISION,
	P_SUB_DIVISION,
	P_MAJOR_CATEGORY,
	P_PPT_REC_DATE,
	P_LAST_DONE,
	P_CURRENT_STATUS,
	P_STEPS_DONE,
	P_LOT_AGEING_DAYS,
	P_PROCESS_AGEING_DAYS,
	P_LAST_UPDATE,
	P_PO_OFFICER,
	D_PPT_NUMBER,
	D_PPT_TYPE,
	D_VENDOR_CODE,
	D_VENDOR_NAME,
	D_DIVISION,
	D_SUB_DIVISION,
	D_MAJOR_CATEGORY,
	D_PPT_REC_DATE,
	D_CURRENT_STATUS,
	D_LOT_AGEING_DAYS,
	D_LAST_UPDATE,
	D_PO_NUMBER,
	D_PO_DATE,
	PENDING,
	DONE,
	ON_HOLD,
	CLOSED_NO_PO,
	LOT_00_03,
	LOT_04_07,
	LOT_08_15,
	LOT_16_30,
	LOT_GT_30,
	PR_00_03,
	PR_04_07,
	PR_08_15,
	PR_16_30,
	PR_GT_30,
	LAST_REFRESHED
) COPY GRANTS COMMENT='V2Pulse dataset bm_ppt_to_po: PPT TO PO report (PPT TO PO CREATION FORMAT.xlsx PENDING / DONE / ALL) and ONE LINER (DIV / SUB DIV / ROUTING x ageing). One row per vendor presentation (PRES / APP, apparel MENS KIDS LADIES). PENDING = BRONZE.SRM_PPT_ROUTING_PENDING latest snapshot (buying portal routing, hold excluded); DONE / ON HOLD / CLOSED NO PO = BRONZE.SRM_PRESENTATIONS latest snapshot (rejected excluded). Only the newest load of the latest snapshot is read (safe for a 2nd same-day load, e.g. 12:00 IST). P_* / D_* columns = same fields only for PENDING / DONE rows (V2Pulse has no per-tab filter). GAP / ATR are manual remarks (blank). PO_OFFICER = sub div x stage (article creation / costing onward) from the 25-Nov Excel. Built 26-Nov-2026 piyush.'
 as
with
stp as (
  select current_pending_step_no no, max(current_pending_step_name) nm from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING group by 1
  union all select 14, 'Costing Approval L1 (Division)'
),
snap as (select max(snapshot_date) d, max(loaded_at) ld from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING),
pen as (
  select r.presentation_id, r.ppt_no, r.vendor_code, r.vendor_name, r.division, r.subdivision, r.major_category,
         r.created_at, r.last_update_at, r.last_done_at, r.current_pending_step_no cur_no, r.current_pending_step_name cur_nm,
         r.steps_done, r.last_done_step_no ld_no, r.snapshot_date
  from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING r, snap
  where r.snapshot_date = snap.d and r.loaded_at >= dateadd(minute, -10, snap.ld) and r.ppt_source = 'PRES' and upper(r.division) in ('MENS', 'KIDS', 'LADIES')
),
pres as (
  select * from V2RETAIL.BRONZE.SRM_PRESENTATIONS
  where snapshot_date = (select max(snapshot_date) from V2RETAIL.BRONZE.SRM_PRESENTATIONS)
    and loaded_at >= (select dateadd(minute, -10, max(loaded_at)) from V2RETAIL.BRONZE.SRM_PRESENTATIONS)
),
vn as (
  select presentation_id, max(vendor_name) vendor_name from (
    select presentation_id, vendor_name from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING
    union all select presentation_id, vendor_name from V2RETAIL.BRONZE.SRM_PPT_ROUTING_ALL) group by 1
),
lf as (select ltrim(lifnr, '0') vc, max(name1) name1 from V2RETAIL.BRONZE.LFA1 group by 1),
oth as (
  select p.presentation_id, p.ref_no ppt_no, p.vendor_code, coalesce(vn.vendor_name, lf.name1) vendor_name, p.division,
         p.sub_division subdivision, p.major_category, p.created_at, p.updated_at last_update_at, p.po_number, p.po_created_at,
         p.closed_at, p.status
  from pres p
  left join vn on vn.presentation_id = p.presentation_id
  left join lf on lf.vc = ltrim(p.vendor_code, '0')
  where p.ref_no not ilike 'V2PD%' and upper(p.division) in ('MENS', 'KIDS', 'LADIES')
    and p.status in ('po_created', 'closed_with_po', 'closed_no_po', 'hold')
    and p.presentation_id not in (select presentation_id from pen)
),
typ as (select presentation_id, upper(replace(submission_type, '_', ' ')) ppt_type from pres),
off as (
  select * from values
    ('IA','ART','ABHAY'), ('IB','ART','ABHAY'), ('IB','COST','ASHISH JI'), ('IG','ART','ABHAY'), ('IG','COST','ASHISH JI'),
    ('KI','ART','ABHAY'), ('KI','COST','ASHISH JI'), ('KG-U','ART','ABHAY'), ('KG-U','COST','ASHISH JI'),
    ('KB-L','ART','BIKELAL'), ('KB-L','COST','VISHAL'), ('KBW-L','ART','BIKELAL'), ('KG-L','COST','VISHAL'),
    ('KB-SETS','ART','POOJA'), ('KB-SETS','COST','RANDHIR'), ('KB-U','ART','SHIVANK'), ('KB-U','COST','MANU'),
    ('LK&L','ART','SHYAM SUNDER'), ('LK&L','COST','SHYAM SUNDER'), ('LN&L','ART','SHYAM SUNDER'), ('LN&L','COST','SHYAM SUNDER'),
    ('LL','ART','PREETI'), ('LL','COST','VIKAS') as t(sub_div, stage, officer)
),
u as (
  select 'PENDING' status, p.presentation_id, p.ppt_no, p.vendor_code, p.vendor_name, p.division, p.subdivision, p.major_category,
         p.created_at, p.last_update_at,
         -- 16-Dec-2026: shown 14-step routing for PRES-/APP- (PULSE.PPT_ROUTING_* = the portal's mapping); stored numbers unchanged
         nullif(V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(p.ppt_no, p.ld_no), '') last_done,
         nullif(V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(p.ppt_no, p.cur_no), '') current_status,
         V2RETAIL.PULSE.PPT_ROUTING_DONE_COUNT(p.ppt_no, p.ld_no) || '/' || V2RETAIL.PULSE.PPT_ROUTING_TOTAL_STEPS(p.ppt_no) steps_done,
         greatest(0, datediff(day, convert_timezone('Asia/Kolkata', p.created_at)::date, p.snapshot_date)) lot_age,
         greatest(0, datediff(day, convert_timezone('Asia/Kolkata', coalesce(p.last_done_at, p.created_at))::date, p.snapshot_date)) proc_age,
         null::varchar po_number, null::timestamp_tz po_at, iff(p.cur_no <= 7, 'ART', 'COST') stage
  from (select pen.*, cur_nm cur_no_nm from pen) p left join stp s1 on s1.no = p.ld_no
  union all
  select case when o.status in ('po_created', 'closed_with_po') then 'DONE' when o.status = 'hold' then 'ON HOLD' else 'CLOSED NO PO' end,
         o.presentation_id, o.ppt_no, o.vendor_code, o.vendor_name, o.division, o.subdivision, o.major_category, o.created_at, o.last_update_at,
         null, case o.status when 'po_created' then 'PO CREATED' when 'closed_with_po' then 'CLOSED WITH PO' when 'hold' then 'ON HOLD' else 'CLOSED NO PO' end,
         null,
         iff(o.po_created_at is null, null, greatest(0, datediff(day, convert_timezone('Asia/Kolkata', o.created_at)::date, convert_timezone('Asia/Kolkata', o.po_created_at)::date))),
         null, o.po_number, o.po_created_at, null
  from oth o
),
f as (
  select u.*, t.ppt_type,
    ltrim(replace(replace(replace(to_varchar(convert_timezone('Asia/Kolkata', u.created_at)::timestamp_ntz, 'DD Mon YYYY, HH12:MI AM'), ', 0', ', '), ' AM', ' am'), ' PM', ' pm'), '0') rec_txt,
    ltrim(replace(replace(replace(to_varchar(convert_timezone('Asia/Kolkata', u.last_update_at)::timestamp_ntz, 'DD Mon YYYY, HH12:MI AM'), ', 0', ', '), ' AM', ' am'), ' PM', ' pm'), '0') upd_txt,
    convert_timezone('Asia/Kolkata', u.created_at)::date rec_date,
    o.officer
  from u left join typ t on t.presentation_id = u.presentation_id
  left join off o on o.sub_div = upper(u.subdivision) and o.stage = u.stage
)
select
  status                                    as STATUS,
  ppt_no                                    as PPT_NUMBER,
  ppt_type                                  as PPT_TYPE,
  vendor_code                               as VENDOR_CODE,
  vendor_name                               as VENDOR_NAME,
  division                                  as DIVISION,
  subdivision                               as SUB_DIVISION,
  major_category                            as MAJOR_CATEGORY,
  rec_txt                                   as PPT_REC_DATE,
  last_done                                 as LAST_DONE,
  current_status                            as CURRENT_STATUS,
  steps_done                                as STEPS_DONE,
  lot_age                                   as LOT_AGEING_DAYS,
  proc_age                                  as PROCESS_AGEING_DAYS,
  upd_txt                                   as LAST_UPDATE,
  null::varchar                             as GAP,
  null::varchar                             as ATR,
  officer                                   as PO_OFFICER,
  po_number                                 as PO_NUMBER,
  convert_timezone('Asia/Kolkata', po_at)::date as PO_DATE,
  rec_date                                  as PPT_REC_DAY,
  to_varchar(rec_date, 'YYYY-MM')           as PPT_REC_MONTH,
  1                                         as PPTS,
  iff(status = 'PENDING', ppt_no, null)          as P_PPT_NUMBER,
  iff(status = 'PENDING', ppt_type, null)        as P_PPT_TYPE,
  iff(status = 'PENDING', vendor_code, null)     as P_VENDOR_CODE,
  iff(status = 'PENDING', vendor_name, null)     as P_VENDOR_NAME,
  iff(status = 'PENDING', division, null)        as P_DIVISION,
  iff(status = 'PENDING', subdivision, null)     as P_SUB_DIVISION,
  iff(status = 'PENDING', major_category, null)  as P_MAJOR_CATEGORY,
  iff(status = 'PENDING', rec_txt, null)         as P_PPT_REC_DATE,
  iff(status = 'PENDING', last_done, null)       as P_LAST_DONE,
  iff(status = 'PENDING', current_status, null)  as P_CURRENT_STATUS,
  iff(status = 'PENDING', steps_done, null)      as P_STEPS_DONE,
  iff(status = 'PENDING', lot_age, null)         as P_LOT_AGEING_DAYS,
  iff(status = 'PENDING', proc_age, null)        as P_PROCESS_AGEING_DAYS,
  iff(status = 'PENDING', upd_txt, null)         as P_LAST_UPDATE,
  iff(status = 'PENDING', officer, null)         as P_PO_OFFICER,
  iff(status = 'DONE', ppt_no, null)             as D_PPT_NUMBER,
  iff(status = 'DONE', ppt_type, null)           as D_PPT_TYPE,
  iff(status = 'DONE', vendor_code, null)        as D_VENDOR_CODE,
  iff(status = 'DONE', vendor_name, null)        as D_VENDOR_NAME,
  iff(status = 'DONE', division, null)           as D_DIVISION,
  iff(status = 'DONE', subdivision, null)        as D_SUB_DIVISION,
  iff(status = 'DONE', major_category, null)     as D_MAJOR_CATEGORY,
  iff(status = 'DONE', rec_txt, null)            as D_PPT_REC_DATE,
  iff(status = 'DONE', current_status, null)     as D_CURRENT_STATUS,
  iff(status = 'DONE', lot_age, null)            as D_LOT_AGEING_DAYS,
  iff(status = 'DONE', upd_txt, null)            as D_LAST_UPDATE,
  iff(status = 'DONE', po_number, null)          as D_PO_NUMBER,
  iff(status = 'DONE', convert_timezone('Asia/Kolkata', po_at)::date, null) as D_PO_DATE,
  iff(status = 'PENDING', 1, 0)                  as PENDING,
  iff(status = 'DONE', 1, 0)                     as DONE,
  iff(status = 'ON HOLD', 1, 0)                  as ON_HOLD,
  iff(status = 'CLOSED NO PO', 1, 0)             as CLOSED_NO_PO,
  iff(status = 'PENDING' and lot_age <= 3, 1, 0)                  as LOT_00_03,
  iff(status = 'PENDING' and lot_age between 4 and 7, 1, 0)       as LOT_04_07,
  iff(status = 'PENDING' and lot_age between 8 and 15, 1, 0)      as LOT_08_15,
  iff(status = 'PENDING' and lot_age between 16 and 30, 1, 0)     as LOT_16_30,
  iff(status = 'PENDING' and lot_age > 30, 1, 0)                  as LOT_GT_30,
  iff(status = 'PENDING' and proc_age <= 3, 1, 0)                 as PR_00_03,
  iff(status = 'PENDING' and proc_age between 4 and 7, 1, 0)      as PR_04_07,
  iff(status = 'PENDING' and proc_age between 8 and 15, 1, 0)     as PR_08_15,
  iff(status = 'PENDING' and proc_age between 16 and 30, 1, 0)    as PR_16_30,
  iff(status = 'PENDING' and proc_age > 30, 1, 0)                 as PR_GT_30,
  (select to_varchar(convert_timezone('America/Los_Angeles', 'Asia/Kolkata', max(loaded_at)), 'DD-Mon-YYYY HH24:MI') || ' IST'
     from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING) as LAST_REFRESHED
from f;
