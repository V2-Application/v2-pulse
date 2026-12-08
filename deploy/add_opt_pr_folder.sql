set client_encoding = 'UTF8';
-- Planning > OPT PR (25-Nov-2026): new folder next to SALE PLAN etc., with one Detailed report:
-- "OPT PR LIVE (SEG)" -> /mis/pln-explorer?rpt=pln-opt-pr-seg (V2RETAIL.PULSE.V_PLN_OPT_PR_SEG over AKS_GOLD.VW_OPT_PR_SEG_LIVE).
-- The Planning parent is found from where the existing SALE PLAN explorer report is filed. Idempotent (safe to re-run).
do $$
declare
  src  rpt.report%rowtype;
  sp   nav.folder%rowtype;
  par  nav.folder%rowtype;
  opt  nav.folder%rowtype;
  rid  uuid;
  fid  uuid;
begin
  -- a Planning explorer report already in the library (to copy layer / dept / kind / tags from, and to find the folder)
  select r.* into src from rpt.report r
   where r.url like '/mis/pln-explorer?rpt=pln-sale-plan%' order by (r.url = '/mis/pln-explorer?rpt=pln-sale-plan') desc limit 1;
  if not found then raise exception 'No SALE PLAN explorer report (url /mis/pln-explorer?rpt=pln-sale-plan) in rpt.report'; end if;

  select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = src.id and not f.is_archived order by f.created_at limit 1;
  if not found then raise exception 'SALE PLAN report is not filed in any folder'; end if;
  -- OPT PR goes next to SALE PLAN: same tree, same parent (top level of the tree when SALE PLAN is top level)
  raise notice 'SALE PLAN folder: % (tree %, parent %)', sp.name, sp.tree, coalesce(sp.parent_id::text, 'top level');
  select * into par from nav.folder where id = sp.parent_id;
  select * into opt from nav.folder
   where tree = sp.tree and section = sp.section and parent_id is not distinct from sp.parent_id
     and lower(name) = 'opt pr' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
    values (fid, sp.tree, sp.section, sp.parent_id, 'OPT PR', 'Option purchase plan (DFS OPT PR Live)',
            coalesce(par.path, '/') || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder
              where tree = sp.tree and section = sp.section and parent_id is not distinct from sp.parent_id and not is_archived))
    returning * into opt;
  end if;

  -- the report (Detailed column of the folder's Report / Gap matrix)
  select id into rid from rpt.report where code = 'pln-opt-pr-seg';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-opt-pr-seg', 'OPT PR LIVE (SEG) · RDC-MJ-MONTH-OPTION',
            'DFS OPT PR Live (SEG): approved months, RDC x maj-cat x month x range seg x option - PUR OP-QTY, TTL OPT. Source AKS_GOLD.VW_OPT_PR_SEG_LIVE.',
            src.layer, src.owner_dept, src.owner_name, src.kind, '/mis/pln-explorer?rpt=pln-opt-pr-seg', src.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set url = '/mis/pln-explorer?rpt=pln-opt-pr-seg', matrix = 'report_detail' where id = rid;
  end if;

  if not exists (select 1 from nav.item where folder_id = opt.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (opt.id, 'report', rid, 10);
  end if;
end $$;

select f.name folder, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'pln-opt-pr-seg';
