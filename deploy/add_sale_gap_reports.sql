set client_encoding = 'UTF8';
-- Planning > SALE PLAN > Gap (26/27-Nov-2026): the four sale-plan gap reports (6 links) filed in the SALE PLAN folder,
-- next to the existing "SALE vs PLAN" gap links:
--   pln-gap-lysp-1l / pln-gap-lysp   BGT SALE vs LYSP GAP            (PULSE.V_PLN_GAP_BGT_LYSP)
--   pln-gap-auto-1l / pln-gap-auto   BGT SALE vs AUTO SALE GAP       (PULSE.V_PLN_GAP_BGT_AUTO)
--   pln-gap-ssn                      SALE BGT SSN vs LYSP SSN GAP    (PULSE.V_PLN_GAP_SSN_LYSP)
--   pln-gap-ssn-gr                   BGT SALE SSN MONTH GR / DGR     (PULSE.V_PLN_GAP_SSN_MONTH_GR)
-- Templates = the existing gap links of the same folder ("SALE vs PLAN · ONE LINER" / "SALE vs PLAN GAP · ST-MJ"):
-- their folder, link format (url with rpt=<code>), kind, layer, dept, tags and matrix column are copied.
-- 27-Nov fix: first run copied a MENS division template (folder SALES PLAN, url &div=MENS); now uses pln-sale-ach itself,
-- files only in SALE PLAN and removes the links from any other folder. Idempotent (safe to re-run).
do $$
declare
  t1   rpt.report%rowtype;   -- template, gap one liner
  t2   rpt.report%rowtype;   -- template, gap detailed
  sp   nav.folder%rowtype;
  rid  uuid;
  r    record;
  t    rpt.report%rowtype;
  so   int;
  u    text;
begin
  -- the Planning department's own templates (code exactly pln-sale-ach / -1l, no division filter in the url);
  -- division copies (pln-sale-ach--mens ..., url &div=...) are skipped
  select x.* into t2 from rpt.report x where x.code = 'pln-sale-ach';
  if not found then
    select x.* into t2 from rpt.report x where (x.url ilike '%rpt=pln-sale-ach' or x.url ilike '%rpt=pln-sale-ach&%')
       and x.url not ilike '%div=%' order by x.code limit 1;
  end if;
  if not found then raise exception 'Template pln-sale-ach (SALE vs PLAN GAP · ST-MJ, no division) not found in rpt.report'; end if;
  select x.* into t1 from rpt.report x where x.code = 'pln-sale-ach-1l';
  if not found then
    select x.* into t1 from rpt.report x where x.url ilike '%rpt=pln-sale-ach-1l%' and x.url not ilike '%div=%' order by x.code limit 1;
  end if;
  if not found then t1 := t2; end if;
  raise notice 'Templates: one liner % [% / %], detailed % [% / %]', t1.code, t1.matrix, t1.url, t2.code, t2.matrix, t2.url;

  select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = t2.id and not f.is_archived and upper(f.name) = 'SALE PLAN' order by f.created_at limit 1;
  if not found then
    select f.* into sp from nav.item i join nav.folder f on f.id = i.folder_id
     where i.report_id = t2.id and not f.is_archived order by f.created_at limit 1;
  end if;
  if not found then raise exception 'Template % is not filed in any folder', t2.code; end if;
  raise notice 'Filing into folder: % (%)', sp.name, sp.id;

  select coalesce(max(sort_order), 0) into so from nav.item where folder_id = sp.id;

  for r in
    select * from (values
      ('pln-gap-lysp-1l', 1, 'BGT SALE vs LYSP GAP · ONE LINER',
       'BGT SALE (Month Plan Live WITH STR FINAL) vs LYSP SALE by Zone > Region > Store, V and Q: GAP = BGT - LYSP, GR/DGR %. Source AKS_GOLD.VW_GAP_BGT_VS_LYSP.'),
      ('pln-gap-auto-1l', 1, 'BGT SALE vs AUTO SALE GAP · ONE LINER',
       'BGT SALE (WITH STR FINAL) vs approved AUTO SALE (FINAL) by Zone > Region > Store, V and Q: GAP = AUTO - BGT, GAP %. Source AKS_GOLD.VW_GAP_BGT_VS_AUTO.'),
      ('pln-gap-ssn', 1, 'SALE BGT SSN vs LYSP SSN GAP (FY › SEASON › ZONE)',
       'Season totals per FY: BGT SALE (WITH STR FINAL) vs LYSP SALE by FY > SSN > Zone > Region > Store, V and Q: GAP, GR/DGR %. Source AKS_GOLD.VW_GAP_SSN_BGT_VS_LYSP.'),
      ('pln-gap-lysp', 2, 'BGT SALE vs LYSP GAP · ST-MJ',
       'BGT SALE (WITH STR FINAL) vs LYSP SALE, store x maj-cat x month, V and Q: GAP = BGT - LYSP, GR/DGR %. Source AKS_GOLD.VW_GAP_BGT_VS_LYSP.'),
      ('pln-gap-auto', 2, 'BGT SALE vs AUTO SALE GAP · ST-MJ',
       'BGT SALE (WITH STR FINAL) vs approved AUTO SALE (FINAL), store x maj-cat x month, V and Q: GAP = AUTO - BGT, GAP %. Source AKS_GOLD.VW_GAP_BGT_VS_AUTO.'),
      ('pln-gap-ssn-gr', 2, 'BGT SALE SSN MONTH GR / DGR · ST-SSN',
       'Store x season x month GR/DGR % of BGT SALE (WITH STR FINAL) over LYSP SALE (+ growth / - de-growth), V and Q. Source AKS_GOLD.VW_GAP_SSN_MONTH_GR.')
    ) v(code, tpl, name, descr)
  loop
    t := case when r.tpl = 1 then t1 else t2 end;
    u := regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=' || r.code);
    u := regexp_replace(u, '[&]div=[^&#]*', '');   -- never a division filter
    select id into rid from rpt.report where code = r.code;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      values (r.code, r.name, r.descr, t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, t.matrix)
      returning id into rid;
    else
      update rpt.report set name = r.name, description = r.descr, url = u, matrix = t.matrix, kind = t.kind where id = rid;
    end if;
    delete from nav.item where report_id = rid and folder_id <> sp.id;   -- 27-Nov: undo the first run's MENS 'SALES PLAN' filing
    if not exists (select 1 from nav.item where folder_id = sp.id and report_id = rid) then
      so := so + 10;
      insert into nav.item (folder_id, kind, report_id, sort_order) values (sp.id, 'report', rid, so);
    end if;
  end loop;
end $$;

select f.name folder, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'pln-gap-%'
 order by i.sort_order;
