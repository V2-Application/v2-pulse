set client_encoding = 'UTF8';
-- Planning > GAP REPORTS > BGT VS ACTUAL SALE GAP (10-Dec-2026, user: "new report: BGT vs Actual sale q, v"): folder BGT VS ACTUAL
-- SALE GAP next to BGT VS LYSP / BGT VS AUTO SALE GAP, holding the report "BGT vs ACTUAL SALE GAP" ->
-- /mis/pln-explorer?rpt=pln-sale-act-gap (PULSE.V_PLN_SALE_ACT_GAP, deploy/pln_sale_act_gap.sql). Shown under REPORT > Detailed
-- like its siblings (matrix report_detail). Template pln-sale-auto-gap (layer / dept / owner / kind / tags / url format). Idempotent.
do $$
declare
  t    rpt.report%rowtype;
  gr   nav.folder%rowtype;
  top  uuid;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-sale-auto-gap';
  if not found then raise exception 'Template pln-sale-auto-gap not found in rpt.report'; end if;
  select f.* into gr from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  select id into top from nav.folder where tree = gr.tree and parent_id = gr.id and upper(name) = 'BGT VS ACTUAL SALE GAP' and not is_archived;
  if top is null then
    top := gen_random_uuid();
    insert into nav.folder (id, tree, parent_id, name, description, path, sort_order, section)
    values (top, gr.tree, gr.id, 'BGT VS ACTUAL SALE GAP',
            'BGT sale (Month Plan Live WITH STR FINAL; current month day-wise till the last sale day) vs ACTUAL sale (Day Ref), Q and V, store x maj-cat x month.',
            gr.path || top || '/', (select coalesce(max(sort_order), 0) + 10 from nav.folder where parent_id = gr.id), gr.section);
  end if;

  u := regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-act-gap');
  select id into rid from rpt.report where code = 'pln-sale-act-gap';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-act-gap', 'BGT vs ACTUAL SALE GAP',
            'Monthly, store x maj-cat x month up to the current month: BGT sale (Month Plan Live WITH STR FINAL; the current month day-wise up to the last sale day) and ACTUAL sale (Day Ref SAP FP bills), Q and V; DIFF-(BGT-ACT)-V / GAP-(BGT-ACT)-Q % and <70% / 70-130% / >130% labels. Maj-cats of the Product Master only. Source PULSE.V_PLN_SALE_ACT_GAP.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set name = 'BGT vs ACTUAL SALE GAP', description = (select description from rpt.report where id = rid), url = u, matrix = 'report_detail', kind = t.kind where id = rid;
  end if;
  if not exists (select 1 from nav.item where folder_id = top and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (top, 'report', rid, 10);
  end if;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
 where r.code in ('pln-sale-act-gap', 'pln-sale-auto-gap', 'pln-sale-mth-gap')
 order by 1, 2;
