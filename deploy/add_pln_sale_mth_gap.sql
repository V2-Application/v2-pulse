set client_encoding = 'UTF8';
-- Planning > GAP REPORTS (9-Dec-2026, user: "add it in pulse ... BGT VS LYSP SALE GAP"): link "BGT vs LYSP SALE GAP" ->
-- /mis/pln-explorer?rpt=pln-sale-mth-gap (PULSE.V_PLN_SALE_MTH_RPT, deploy/pln_sale_mth_rpt.sql), filed in the existing
-- top-level GAP REPORTS folder of the Planning tree (dept:MERCH) below AUTO SALE LIVE (AJAY). Template pln-gap-lysp
-- (layer / dept / owner / kind / tags / url format). Idempotent.
do $$
declare
  t    rpt.report%rowtype;
  gf   nav.folder%rowtype;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-gap-lysp';
  if not found then raise exception 'Template pln-gap-lysp not found in rpt.report'; end if;
  select f.* into gf from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-mth-gap'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-sale-mth-gap';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-mth-gap', 'BGT vs LYSP SALE GAP',
            'Monthly, store x maj-cat x month: MTD sale (Day Ref, as Auto Sale), BGT sale (Month Plan Live WITH STR FINAL), LYSP sale, Q and V; MTD ACH%, DIFF-(BGT-LYSP)-V %, GAP-(BGT-LYSP)-Q %. Maj-cats of the Product Master only. Source PULSE.V_PLN_SALE_MTH_RPT.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, array_remove(t.tags, 'div-mens'), 'report_detail')
    returning id into rid;
  else
    update rpt.report set name = 'BGT vs LYSP SALE GAP', url = u, matrix = 'report_detail', kind = t.kind where id = rid;
  end if;
  -- 10-Dec-2026: filed only while it has no menu entry anywhere - it now lives in GAP REPORTS > BGT VS LYSP SALE GAP
  -- (add_pln_sale_gap_folders.sql), and the top-level duplicate was removed (remove_pln_sale_mth_gap_toplink.sql)
  if not exists (select 1 from nav.item where report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gf.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gf.id));
  end if;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS'
 order by i.sort_order;
