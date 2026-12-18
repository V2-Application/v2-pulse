set client_encoding = 'UTF8';
-- Planning > GAP REPORTS > BGT VS AUTO SALE GAP (10-Dec-2026, user: "use the auto sale v and auto sale q columns from this [Auto
-- Sale Live (Ajay)] to create a similar report to bgt vs lysp"): folder BGT VS AUTO SALE GAP next to BGT VS LYSP SALE GAP, holding
-- the report "BGT vs AUTO SALE GAP" -> /mis/pln-explorer?rpt=pln-sale-auto-gap (PULSE.V_PLN_SALE_AUTO_GAP,
-- deploy/pln_sale_auto_gap.sql). Shown under REPORT > Detailed like the LYSP core report (matrix report_detail).
-- Template pln-sale-mth-gap (layer / dept / owner / kind / tags / url format). Idempotent.
do $$
declare
  t    rpt.report%rowtype;
  gr   nav.folder%rowtype;
  top  uuid;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-sale-mth-gap';
  if not found then raise exception 'Template pln-sale-mth-gap not found in rpt.report'; end if;
  select f.* into gr from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  select id into top from nav.folder where tree = gr.tree and parent_id = gr.id and upper(name) in ('AUTO VS BGT SALE GAP', 'BGT VS AUTO SALE GAP') and not is_archived;
  if top is null then
    top := gen_random_uuid();
    insert into nav.folder (id, tree, parent_id, name, description, path, sort_order, section)
    values (top, gr.tree, gr.id, 'AUTO VS BGT SALE GAP',
            'AUTO SALE (Auto Sale Live (Ajay) SALE Q / V RXL CAP) vs BGT sale (Month Plan Live WITH STR FINAL), AUTO / BGT x 100, store x maj-cat x month.',
            gr.path || top || '/', (select coalesce(max(sort_order), 0) + 10 from nav.folder where parent_id = gr.id), gr.section);
  else
    -- 18-Dec-2026 (user: "auto versus budget"): the folder made as BGT VS AUTO SALE GAP takes the new name
    update nav.folder set name = 'AUTO VS BGT SALE GAP',
           description = 'AUTO SALE (Auto Sale Live (Ajay) SALE Q / V RXL CAP) vs BGT sale (Month Plan Live WITH STR FINAL), AUTO / BGT x 100, store x maj-cat x month.'
     where id = top and name <> 'AUTO VS BGT SALE GAP';
  end if;

  u := regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-auto-gap');
  select id into rid from rpt.report where code = 'pln-sale-auto-gap';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-auto-gap', 'AUTO vs BGT SALE GAP',
            'Monthly, store x maj-cat x month: AUTO SALE (approved Auto Sale Live (Ajay), AUTO-SALE QTY / VAL = SALE Q / V RXL CAP, value in rupees) against BGT sale (Month Plan Live WITH STR FINAL), AUTO vs BGT % = AUTO / BGT x 100, Q and V. Maj-cats of the Product Master only. Source PULSE.V_PLN_SALE_AUTO_GAP.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set name = 'AUTO vs BGT SALE GAP', url = u, matrix = 'report_detail', kind = t.kind where id = rid;
  end if;
  if not exists (select 1 from nav.item where folder_id = top and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (top, 'report', rid, 10);
  end if;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
 where r.code in ('pln-sale-auto-gap', 'pln-sale-mth-gap')
 order by 1, 2;
