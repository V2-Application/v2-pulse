set client_encoding = 'UTF8';
-- Planning > AUTO SALE folder (7-Dec-2026, user: "add this report under planning folder" - DFS screen "Auto Sale Live (Ajay)"):
-- link "AUTO SALE LIVE (AJAY)" -> pln-auto-ajay (PULSE.V_PLN_AUTO_SALE_AJAY over DFS AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE), filed in the
-- folder that holds the existing auto sale report pln-auto, above its first link. Template pln-auto. Idempotent.
do $$
declare
  t    rpt.report%rowtype;
  sp   nav.folder%rowtype;
  rid  uuid;
  so   int;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-auto';
  if not found then raise exception 'Template pln-auto not found in rpt.report'; end if;
  select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = t.id and not f.is_archived order by f.created_at limit 1;
  if not found then raise exception 'Template % is not filed in any folder', t.code; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-auto-ajay'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-auto-ajay';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-auto-ajay', 'AUTO SALE LIVE (AJAY)',
            'The approved DFS auto sale plan (Auto Sale Live (Ajay)): each month shows the run approved for it on Auto Sale Saved, store x maj-cat x month, every DFS column under its own name (DFS AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE).',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set name = 'AUTO SALE LIVE (AJAY)', url = u, matrix = 'report_detail', kind = t.kind where id = rid;
  end if;
  delete from nav.item where report_id = rid;
  select min(sort_order) - 5 into so from nav.item where folder_id = sp.id;
  if so is null then so := 10; end if;
  insert into nav.item (folder_id, kind, report_id, sort_order) values (sp.id, 'report', rid, so);
  raise notice 'Filed in % at sort %', sp.name, so;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.id = (select i2.folder_id from nav.item i2 join rpt.report r2 on r2.id = i2.report_id where r2.code = 'pln-auto-ajay' limit 1)
 order by i.sort_order;
