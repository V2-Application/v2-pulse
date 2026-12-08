set client_encoding = 'UTF8';
-- Planning > AUTO SALE PLAN (7-Dec-2026, user: "auto sale ajay ... i want grid and genric article clr as well", "live data only"):
-- links "AUTO SALE LIVE (AJAY) · GRID" -> pln-auto-ajay-grid and "AUTO SALE GEN-ART COLOUR LIVE" -> pln-auto-genclr, filed just
-- below AUTO SALE LIVE (AJAY) (pln-auto-ajay). Template pln-auto. Idempotent.
do $$
declare
  t    rpt.report%rowtype;
  sp   nav.folder%rowtype;
  rid  uuid;
  so   int;
  u    text;
  rec  record;
begin
  select x.* into t from rpt.report x where x.code = 'pln-auto';
  if not found then raise exception 'Template pln-auto not found in rpt.report'; end if;
  select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = t.id and not f.is_archived order by f.created_at limit 1;
  if not found then raise exception 'Template % is not filed in any folder', t.code; end if;
  select coalesce(min(i.sort_order), 5) into so from nav.item i join rpt.report r on r.id = i.report_id
   where i.folder_id = sp.id and r.code = 'pln-auto-ajay';
  for rec in select * from (values
      (1, 'pln-auto-ajay-grid', 'AUTO SALE LIVE (AJAY) · GRID',
       'The approved DFS auto sale plan (Ajay) split by grid level (SEG, FIT, SZ, CLR, VND, WVE, YRN): one approved run per grid level x month, store x maj-cat x grid value x month, every DFS column under its own name (DFS AKS_GOLD.VW_AUTO_SALE_AJAY_GRID_LIVE). One grid level at a time.'),
      (2, 'pln-auto-genclr', 'AUTO SALE GEN-ART COLOUR LIVE',
       'The approved DFS gen-art x colour auto sale plan: each month from the run approved for it, store x gen-article x colour x month, every DFS column under its own name (DFS AKS_GOLD.VW_AUTO_GENCLR_LIVE).')
    ) v(n, code, name, descr)
  loop
    u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=' || rec.code), '[&]div=[^&#]*', '');
    select id into rid from rpt.report where code = rec.code;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      values (rec.code, rec.name, rec.descr, t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, 'report_detail')
      returning id into rid;
    else
      update rpt.report set name = rec.name, url = u, matrix = 'report_detail', kind = t.kind where id = rid;
    end if;
    delete from nav.item where report_id = rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (sp.id, 'report', rid, so + rec.n * 2);
    raise notice 'Filed % in % at sort %', rec.code, sp.name, so + rec.n * 2;
  end loop;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.id = (select i2.folder_id from nav.item i2 join rpt.report r2 on r2.id = i2.report_id where r2.code = 'pln-auto-ajay' limit 1)
 order by i.sort_order;
