-- =====================================================================================
-- APPLIED 16-Dec-2026 on v2srm as migration export_pp_article_status_v1.
-- PP SAMPLE -> Snowflake, step 1 of 3 (SRM team: Supabase project v2srm)
--
-- One RPC that returns the SRM Operations > PP Sample tab data, one row per PO x article,
-- with the SAME status logic as the portal (get_pp_po_article_statuses via get_pp_po_articles,
-- scoped by _pp_tab_scoped_pos). Read by edge function push-srm-reports-to-snowflake,
-- lane `pp` (see 03_edge_function_spec_pp.ts).
--
-- Dry-run 16-Dec-2026 (the body below as a plain SELECT): 25,811 rows, unique on
-- (po_number, art12); TAB_STATUS counts equal get_pp_tab_metrics_v2():
--   NOT_SENT 13,862 POs / 20,803 arts, APPROVED 3,488 / 4,194, RECEIVED_BY_V2 469 / 606,
--   REJECTED 114 / 137, ON_HOLD 30 / 32.  Drafts (IS_DRAFT) = 240 POs / 307 arts.
--
-- TAB_STATUS = the portal tab: SENT_AWAITING_RECEIPT and RESAMPLE_REQUESTED show under NOT_SENT,
-- exactly as get_pp_tab_metrics_v2 / get_pp_tab_list_v3 do. ARTICLE_STATUS keeps the raw value.
-- IS_DRAFT = the article has a saved draft inspection (portal "Drafts" tab).
--
-- Signature follows the edge function's RPC lane contract: p_limit / p_offset + total_count.
-- The lane asks for everything in one call (page 100000), like ppt_all, so no row can move
-- between pages mid-read.
--
-- Not callable by anon / authenticated (PO + vendor rows); service_role only.
-- =====================================================================================

create or replace function public.export_pp_article_status_v1(
  p_limit  integer default 100000,
  p_offset integer default 0
)
returns table(
  po_number text, art12 text, art10 text, gen_art text,
  vendor_code text, vendor_name text, vendor_city text,
  color_code text, color_name text, vendor_design_no text, article_desc text, qty numeric,
  division text, subdivision text, major_category text,
  grc_del_dt text, delivery_date text, zcurrent_process text,
  article_status text, tab_status text, is_draft boolean, status_source text,
  inspection_decision text, inspected_at timestamptz, inspector_name text, inspection_comments text,
  received_at timestamptz, received_by text,
  pp_sent_at timestamptz, pp_approved_at timestamptz, days_pending integer,
  rejection_remarks text, hold_remarks text, approval_remarks text,
  latest_remark text, latest_remark_by text, latest_remark_at timestamptz,
  total_count bigint
)
language sql
stable
set search_path to 'public'
set statement_timeout to '180s'
as $function$
  with s as (
    select distinct on (x.po_number) x.*
    from public._pp_tab_scoped_pos(null, null, null, null, null, null, null) x
    order by x.po_number, x.art12
  ), a as (
    select * from public.get_pp_po_articles(array(select s.po_number from s))
  ), ev as (
    -- same event reads as get_pp_tab_list_v3
    select e.po_number::text as po_number,
      min(e.created_at) filter (where e.stage = 'pp_send_to_v2' and e.status = 'DONE') as sent_at,
      min(e.created_at) filter (where e.stage = 'pp_approved'   and e.status = 'DONE') as approved_at,
      (array_agg(e.notes order by e.created_at desc) filter (where e.stage in ('pp_rejected','pp_resubmit') and e.status = 'DONE'))[1] as rej_notes,
      (array_agg(e.notes order by e.created_at desc) filter (where e.stage = 'pp_on_hold' and e.status = 'DONE'))[1] as hold_notes,
      (array_agg(e.notes order by e.created_at desc) filter (where e.stage = 'pp_approved' and e.status = 'DONE' and nullif(btrim(e.notes), '') is not null))[1] as appr_notes
    from public.po_stage_event e
    where e.po_number = any(array(select s.po_number::bigint from s))
      and e.stage in ('pp_send_to_v2','pp_approved','pp_rejected','pp_resubmit','pp_on_hold')
    group by e.po_number
  ), r as (
    select a.po_number, a.art12, a.art10, a.gen_art,
      s.vendor_code, s.vendor_name, s.vendor_city,
      a.color_code, a.color_name, a.vendor_design_no, a.article_desc, a.qty,
      coalesce(a.division, s.division), coalesce(a.subdivision, s.subdivision), a.major_category,
      coalesce(a.grc_del_dt, s.grc_del_dt), s.delivery_date, s.zcurrent_process,
      a.article_status,
      case when a.article_status in ('SENT_AWAITING_RECEIPT','RESAMPLE_REQUESTED') then 'NOT_SENT'
           else a.article_status end,
      a.draft_inspection_id is not null,
      a.status_source,
      a.inspection_decision, a.inspected_at, a.inspector_name, a.inspection_comments,
      a.received_at, a.received_by,
      ev.sent_at, ev.approved_at,
      case when ev.sent_at is not null
           then greatest(0, extract(day from (now() - ev.sent_at)))::integer else 0 end,
      ev.rej_notes, ev.hold_notes, ev.appr_notes,
      a.latest_remark, a.latest_remark_by, a.latest_remark_at,
      count(*) over ()
    from a
    join s on s.po_number = a.po_number
    left join ev on ev.po_number = a.po_number
  )
  select * from r
  order by 1, 2
  limit greatest(p_limit, 1) offset greatest(p_offset, 0)
$function$;

revoke all on function public.export_pp_article_status_v1(integer, integer) from public, anon, authenticated;
grant execute on function public.export_pp_article_status_v1(integer, integer) to service_role;

-- Check after creating (should match the PP Sample tab counts on the portal):
-- select tab_status, count(distinct po_number) pos, count(*) arts,
--        count(*) filter (where is_draft) draft_arts
-- from public.export_pp_article_status_v1() group by 1 order by 1;
