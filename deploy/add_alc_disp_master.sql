set client_encoding = 'UTF8';
-- 15-Dec-2026 (user: "use v2retail.aks_gold.vw_alloc_desp as DISPLAY MASTER"): new Allocation report DISPLAY MASTER =
-- V2RETAIL.AKS_GOLD.VW_ALLOC_DESP via V2RETAIL.PULSE.V_RPT_ALC_DISP_MASTER (deploy\34_alc_disp_master_view.sql), opened in the
-- allocation explorer /mis/alc-explorer?rpt=alc-disp-master. Filed in Allocation > ALLOCATION > MASTER (tree custom:allocation;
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

  select id into rid from rpt.report where code = 'alc-disp-master';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('alc-disp-master', 'DISPLAY MASTER',
            'Allocation display plan per store x MAJ_CAT x month (Planning > Open Stock > Alloc Disp, live): DISP Q, DISP V, '
            || 'DISP CONSIDERATION, FIXTURE, ACC DENSITY, with store name / zone / region / RDC and SEG / DIV / SUB_DIV. '
            || 'Source V2RETAIL.AKS_GOLD.VW_ALLOC_DESP.',
            coalesce(src.layer, 'department'), src.owner_dept, src.owner_name, 'link',
            '/mis/alc-explorer?rpt=alc-disp-master', coalesce(src.tags, '{}'), 'report_detail')
    returning id into rid;
  else
    update rpt.report set url = '/mis/alc-explorer?rpt=alc-disp-master', matrix = 'report_detail', status = 'live' where id = rid;
  end if;
  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (fid, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fid));
  end if;
end $$;

select f.id folder_id, f.name folder, f.tree, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'alc-disp-master';
