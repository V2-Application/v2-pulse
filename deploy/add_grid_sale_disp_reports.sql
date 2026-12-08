set client_encoding = 'UTF8';
-- Planning > SALE PLAN (1-Dec-2026, user: "MRDC-MJ-GRID-WISE-REPORT ... create one vw from grid and show in V2Pulse under Planning >
-- Sale Plan"): link "MRDC MJ GRID-WISE REPORT" -> pln-mrdc-mj-grid (PULSE.V_PLN_MRDC_MJ_GRID), filed just above
-- VW_GRID_SALE_DISP_STK_PLAN (pln-grid-maj-stk-vw) and the 7 GRID links. Template pln-sale-plan. Idempotent.
-- (Previous body, 27-Nov pln-grid-maj-stk-vw filing: add_grid_sale_disp_reports.sql.bak_stkplan.)
do $$
declare
  t    rpt.report%rowtype;
  sp   nav.folder%rowtype;
  rid  uuid;
  so   int;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-sale-plan';
  if not found then raise exception 'Template pln-sale-plan not found in rpt.report'; end if;
  select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = t.id and not f.is_archived and upper(f.name) = 'SALE PLAN' order by f.created_at limit 1;
  if not found then raise exception 'Template % is not filed in a SALE PLAN folder', t.code; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-mrdc-mj-grid'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-mrdc-mj-grid';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-mrdc-mj-grid', 'MRDC MJ GRID-WISE REPORT',
            'Company (all stores) month x MAJ-CAT x FATHER GRID (MAJ-CAT, RNG_SEG, FAB_MVGR_1, FAB_MVGR_2, SZ, FIT, CLR, VND) x ALL GRID: BGT SALE Q/V and SALE BGT CONT% (grid value share of its MAJ-CAT; MAJ-CAT share of its SUB-DIV), from the Grid Sale Plan Live and Month Plan Live (DFS AKS_GOLD.VW_MRDC_MJ_GRID_LIVE).',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set name = 'MRDC MJ GRID-WISE REPORT', url = u, matrix = 'report_detail', kind = t.kind where id = rid;
  end if;
  delete from nav.item where report_id = rid;
  select min(i.sort_order) - 5 into so from nav.item i join rpt.report r on r.id = i.report_id
   where i.folder_id = sp.id and r.code like 'pln-grid-%';
  if so is null then select coalesce(max(sort_order), 0) + 10 into so from nav.item where folder_id = sp.id; end if;
  insert into nav.item (folder_id, kind, report_id, sort_order) values (sp.id, 'report', rid, so);
  raise notice 'Filed in % at sort %', sp.name, so;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'pln-grid-%' or r.code = 'pln-mrdc-mj-grid'
 order by i.sort_order;
