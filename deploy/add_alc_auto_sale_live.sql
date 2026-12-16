set client_encoding = 'UTF8';
-- 15-Dec-2026 (user: "new report: AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE as auto sale live"): new Allocation report AUTO SALE LIVE =
-- V2RETAIL.AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE via V2RETAIL.PULSE.V_RPT_ALC_AUTO_SALE_LIVE (deploy\35_alc_auto_sale_live_view.sql),
-- opened in the allocation explorer /mis/alc-explorer?rpt=alc-auto-sale-live. Filed in Allocation > ALLOCATION > MASTER (tree custom:allocation;
-- folder bcefd9e8-15a8-46e5-9849-c994a00d300d, or found by name where that id does not exist). layer / dept / owner / tags
-- copied from alc-genclr-gm. Idempotent (safe to re-run).
do $$
declare
  tr   text := 'custom:allocation';
  src  rpt.report%rowtype;
  fid  uuid;
  rid  uuid;
begin
  select * into src from rpt.report where code = 'alc-genclr-gm';
  if not found then
    select rr.* into src from rpt.report rr join nav.item i on i.report_id = rr.id join nav.folder f on f.id = i.folder_id
     where f.tree = tr and not f.is_archived order by (rr.kind = 'link') desc, rr.created_at limit 1;
  end if;

  select id into fid from nav.folder where id = 'bcefd9e8-15a8-46e5-9849-c994a00d300d' and tree = tr and not is_archived;
  if fid is null then
    select f.id into fid from nav.folder f join nav.folder pf on pf.id = f.parent_id
     where f.tree = tr and upper(f.name) = 'MASTER' and upper(pf.name) = 'ALLOCATION' and not f.is_archived and not pf.is_archived
     order by f.created_at limit 1;
  end if;
  if fid is null then raise exception 'No Allocation > ALLOCATION > MASTER folder found'; end if;

  select id into rid from rpt.report where code = 'alc-auto-sale-live';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('alc-auto-sale-live', 'AUTO SALE LIVE',
            'Approved auto sale plan per store x MAJ_CAT x month (one approved run per month): budget, MTD / L7 / L30 sale and GM, '
            || 'auto and final sale Q / V, references, remaining budget, MBQ, stock, excess / short. Opens on the current month. '
            || 'Source V2RETAIL.AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE.',
            coalesce(src.layer, 'department'), src.owner_dept, src.owner_name, 'link',
            '/mis/alc-explorer?rpt=alc-auto-sale-live', coalesce(src.tags, '{}'), 'report_detail')
    returning id into rid;
  else
    update rpt.report set url = '/mis/alc-explorer?rpt=alc-auto-sale-live', matrix = 'report_detail', status = 'live' where id = rid;
  end if;
  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (fid, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fid));
  end if;
end $$;

select f.id folder_id, f.name folder, f.tree, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'alc-auto-sale-live';
