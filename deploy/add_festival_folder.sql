set client_encoding = 'UTF8';
-- Planning > FESTIVAL PLAN (27-Nov-2026): files "DAY WISE FESTIVAL SPLIT · ST-MJ" -> /mis/pln-explorer?rpt=pln-fest-split
-- (V2RETAIL.PULSE.V_PLN_FEST_SPLIT over AKS_GOLD.VW_DAY_WISE_FESTIVAL_SPLIT) in the EXISTING Planning folder FESTIVAL PLAN
-- (user: "put it in FESTIVAL PLAN folder" - no new folder). The Planning tree is found from where the SALE PLAN explorer
-- report is filed. Idempotent (safe to re-run); removes the report from any other folder.
do $$
declare
  src  rpt.report%rowtype;
  sp   nav.folder%rowtype;
  fp   nav.folder%rowtype;
  rid  uuid;
begin
  select r.* into src from rpt.report r
   where r.url like '/mis/pln-explorer?rpt=pln-sale-plan%' order by (r.url = '/mis/pln-explorer?rpt=pln-sale-plan') desc limit 1;
  if not found then raise exception 'No SALE PLAN explorer report (url /mis/pln-explorer?rpt=pln-sale-plan) in rpt.report'; end if;

  select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = src.id and not f.is_archived and upper(f.name) = 'SALE PLAN' order by f.created_at limit 1;
  if not found then
    select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
     where i.report_id = src.id and not f.is_archived order by f.created_at limit 1;
  end if;
  if not found then raise exception 'SALE PLAN report is not filed in any folder'; end if;

  -- the existing FESTIVAL PLAN folder of the same (Planning) tree, preferably next to SALE PLAN
  select * into fp from nav.folder
   where tree = sp.tree and upper(trim(name)) = 'FESTIVAL PLAN' and not is_archived
   order by (parent_id is not distinct from sp.parent_id) desc, created_at limit 1;
  if not found then raise exception 'No FESTIVAL PLAN folder in tree % (Planning)', sp.tree; end if;
  raise notice 'Filing into folder: % (%)', fp.name, fp.id;

  select id into rid from rpt.report where code = 'pln-fest-split';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-fest-split', 'DAY WISE FESTIVAL SPLIT · ST-MJ',
            'Approved DFS day-wise sale plan (BGT STR SALE = WITH STR FINAL Q / V) split into FESTIVAL / NON-FESTIVAL days with D GROWTH % (festival per-day vs non-festival per-day), store x maj-cat x month. Source AKS_GOLD.VW_DAY_WISE_FESTIVAL_SPLIT.',
            src.layer, src.owner_dept, src.owner_name, src.kind, '/mis/pln-explorer?rpt=pln-fest-split', src.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set url = '/mis/pln-explorer?rpt=pln-fest-split', matrix = 'report_detail' where id = rid;
  end if;

  delete from nav.item where report_id = rid and folder_id <> fp.id;
  if not exists (select 1 from nav.item where folder_id = fp.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (fp.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fp.id));
  end if;
end $$;

select f.name folder, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'pln-fest-split';
