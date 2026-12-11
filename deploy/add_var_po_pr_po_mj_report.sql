set client_encoding = 'UTF8';
-- B&M (SOURCING) > PO RAISING (11-Dec-2026, user: "add new report V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V here as we have developed
-- planning folder reports"): Detailed report "PR vs PO vs GRC vs OTB · MAJ-CAT (DEL MONTH)" -> /mis/pln-explorer?rpt=pln-var-po-pr-po-mj
-- (PULSE.V_PLN_VAR_PO_PR_PO_MJ over SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V, deploy/pln_var_po_pr_po_mj.sql), filed after the
-- reports already in the folder. Layer / kind / tags from pln-sale-plan, owner SOURCING (B&M). Idempotent.
do $$
declare
  po   nav.folder%rowtype;
  t    rpt.report%rowtype;
  rid  uuid;
  u    text := '/mis/pln-explorer?rpt=pln-var-po-pr-po-mj';
begin
  select * into po from nav.folder where id = '4038e66b-84d1-4228-ac2e-c71ce0b516dd' and not is_archived;
  if not found then
    select * into po from nav.folder where upper(name) = 'PO RAISING' and tree = 'dept:SOURCING' and not is_archived
     order by created_at limit 1;
  end if;
  if not found then raise exception 'B&M > PO RAISING folder not found'; end if;

  -- the folder holds only plain links (no library reports), so layer / kind / tags come from the Planning explorer reports
  select r.* into t from rpt.report r where r.code = 'pln-sale-plan';
  if not found then raise exception 'Template pln-sale-plan not found in rpt.report'; end if;
  t.owner_dept := 'SOURCING';
  t.owner_name := 'B&M';

  select id into rid from rpt.report where code = 'pln-var-po-pr-po-mj';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-var-po-pr-po-mj', 'PR vs PO vs GRC vs OTB · MAJ-CAT (DEL MONTH)',
            'SEG x DIV x SUB-DIV x MAJ-CAT x delivery month (CM .. CM+11): INT / AUTO PR qty, PO raised TD / MTD / total, delivery-pending PO, GRC TD / MTD / auto, OTB and auto OTB, DC short. Source V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V (MIS VAR-PO report pr-po-mj-rpt-v).',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, t.tags, 'report_detail')
    returning id into rid;
  else
    update rpt.report set url = u, matrix = 'report_detail' where id = rid;
  end if;

  if not exists (select 1 from nav.item where folder_id = po.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (po.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = po.id));
  end if;
  raise notice 'Filed in % (%)', po.name, po.id;
end $$;

select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.id = (select folder_id from nav.item i2 join rpt.report r2 on r2.id = i2.report_id where r2.code = 'pln-var-po-pr-po-mj' limit 1)
 order by i.sort_order;
