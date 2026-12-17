-- 17-Dec-2026 (Finance, Dhyanu): file the finance reports in Reports > Finance again, and list them all in one folder.
-- The Finance tree was rebuilt with empty standard folders, so most finance reports were in no folder at all.
--
-- 1. FINANCE > REVENUE / EXPENSE / COMMERCIAL / TAX: the sub-folder REPORT FORMATS is renamed REPORTS.
-- 2. The finance reports are linked there.
-- 3. New top folder 00-ALL FINANCE REPORTS links all of them, plus LOAN EMI and the CFO dashboard.
--
-- * Only the dept:FINANCE reports tree is written. Links in other departments (B&M > FINANCE, IT > GAP REPORT) stay.
-- * The report ids are the live library reports; an id that is not in bi.report (another database) is skipped.
-- * Safe to re-run: folders are reused and a report already in a folder is not added again. Nothing happens without Finance folders.
-- * Links only: who can open a report is still decided by the report itself.
do $$
declare
  t     constant text := 'dept:FINANCE';
  nm    constant text := '00-ALL FINANCE REPORTS';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  all_id uuid;
  fin_id uuid;
  a      record;
  rep_id uuid;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;

  create temp table fin_rep (area text, ord int, id uuid) on commit drop;
  insert into fin_rep (area, ord, id) values
    (null,         10, '56bfe220-d5bb-45e3-b4a2-0b48b57a9ce4'),   -- CFO-DASHBOARD (already in 00-MOTHER DASHBOARD)
    ('REVENUE',   110, '60e0b879-c57a-41c6-987b-4013d5a7d79e'),   -- 1.1-HEAD CASHIER
    ('REVENUE',   120, '1f510cac-ef91-4822-a7e0-f527a18f6503'),   -- 1.1-HEAD CASHIER - INFLOW & OUTFLOW
    ('REVENUE',   130, '955e1488-a75d-475c-b857-8b38b3a0ea86'),   -- 1.1-HEAD CASHIER - FBCJ TXN DETAIL
    ('REVENUE',   140, '4a38b001-7671-4fdf-8279-d157ed503ff5'),   -- 1.2-CASHIER WISE-CASH-RPT
    ('REVENUE',   150, 'f40ef96b-24c8-40d0-9812-33fb7be0145a'),   -- 1.2-CASHIER WISE-GAP RPT
    ('REVENUE',   160, 'bba3bff1-f1ea-4613-b3f9-989ef12e7255'),   -- 1.4-BILL-WISE-MOP-WISE-RPT
    ('REVENUE',   170, 'a73d5d6f-0c75-42e1-b0ca-ff6416122bb4'),   -- 1.5-ST-WISE-MOP-WISE-RPT
    ('REVENUE',   180, 'f072b675-780e-4dbe-930d-92d1d820905b'),   -- 1.5-ST-WISE-MOP-WISE-RPT - GAPS ONLY
    ('REVENUE',   190, 'e58f4eb1-9083-4333-abb2-95d75ed8d4ef'),   -- 3.1-AXAPTA VS SAP-SALE-RPT
    ('REVENUE',   200, '06a53ea8-feb9-4627-8bcd-e2d26474ce08'),   -- 3.1-AXAPTA VS SAP-SALE-RPT - GAPS ONLY
    ('REVENUE',   210, 'bd429392-d7f3-40de-92f2-c6670dd1de68'),   -- 3.2-MOP VS SAP-SALE-RPT
    ('REVENUE',   220, '9d6425a2-8e50-4870-9bcb-faa917464c83'),   -- 3.2-MOP VS SAP-SALE-RPT - GAPS ONLY
    ('REVENUE',   230, 'd6ef8e84-f0f9-43c3-abe2-8050c8888db9'),   -- ARTICLE-WISE AX VS SAP
    ('REVENUE',   240, '1f8d2996-fec6-4f93-809d-ad0f3f57879d'),   -- ARTICLE-WISE AX VS SAP - differences
    ('REVENUE',   250, '49193b24-a6f7-407d-a2e0-28785d0e2a73'),   -- AMT REC FROM CASHIER NOT POSTED
    ('REVENUE',   260, '057bea44-a69e-45b7-9536-671bb9560a2e'),   -- CASH PAID TO HC NOT POSTED
    ('REVENUE',   270, '5975aa64-5f1f-4c6a-b83d-d3a310ea74bd'),   -- CASH SALES NOT POSTED
    ('REVENUE',   280, '0fee22e5-8b81-40f4-8b2b-0c8afb8db43c'),   -- CLOSING BAL BGT VS COUNTED
    ('REVENUE',   290, '37eee43b-777b-4100-bb9f-f9444ef4d230'),   -- SH&EX IN CASH COLLECTED
    ('EXPENSE',   310, '36e3680b-134e-4689-8405-3119ce71900b'),   -- 03.V2R EXP TD & MTD
    ('EXPENSE',   320, '65d4175d-509e-4004-b3b8-cda21f206a2f'),   -- Rent report
    ('EXPENSE',   330, 'ba4d44eb-204f-45ba-a3cb-bad67f2c7503'),   -- Electricity report
    ('COMMERCIAL', 410, 'dbd685e1-f986-4b51-a152-2d15db372a3a'),  -- CREDITORS REPORT
    ('COMMERCIAL', 420, 'a650a50f-b3bd-4db6-a749-fa869ce2315f'),  -- 04-EMP-CREDITORS-REPORT-WISE
    ('COMMERCIAL', 430, '4716fcc7-88e4-4d3a-9af8-004f4a71ec91'),  -- 01-VND-PUR-INV-WISE-GST-INPUT
    ('COMMERCIAL', 440, 'c7f83058-5390-46b8-9bbb-3ade15209f79'),  -- 02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT
    ('COMMERCIAL', 450, 'b68488ea-c347-4f2d-8238-eed9b896ea9b'),  -- 05-STO-PUR-INV-WISE-GST-INPUT
    ('TAX',       510, '8c0f831f-0e3a-4ec0-ab8d-9e90a7e821a3'),   -- STO-SALE INV-WISE GST OUTPUT
    ('TAX',       520, '0272f2b6-463b-4dd6-bee3-0ce94fb866e7'),   -- STO-SALE ODN-DT-WISE GST OUTPUT
    (null,        610, '972572c6-b2bb-4b42-9d36-a5a07fde9338');   -- LOAN EMI - BANK & LINE WISE

  -- 1 + 2: REPORTS under each area of FINANCE
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  for a in select f.id, f.path, upper(btrim(f.name)) as area from nav.folder f
            where f.parent_id = fin_id and not f.is_archived and upper(btrim(f.name)) in ('REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX') loop
    select id into rep_id from nav.folder where parent_id = a.id and lower(btrim(name)) = 'reports' and not is_archived;
    if rep_id is null then
      update nav.folder set name = 'REPORTS', updated_at = now()
       where parent_id = a.id and lower(btrim(name)) = 'report formats' and not is_archived returning id into rep_id;
    end if;
    if rep_id is null then
      rep_id := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, path, sort_order)
      values (rep_id, 'reports', t, a.id, 'REPORTS', a.path || rep_id || '/', 120);
    end if;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select rep_id, 'link', base || r.id, r.name, x.ord
      from fin_rep x join bi.report r on r.id = x.id and r.visibility = 'library'
     where x.area = a.area
       and not exists (select 1 from nav.item i where i.folder_id = rep_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
  end loop;

  -- 3: everything in one folder, first in the Finance list
  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(nm) and not is_archived;
  if all_id is null then
    all_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    select all_id, 'reports', t, null, nm, 'Every finance report in one place. Each report is also in its own folder.',
           '/' || all_id || '/', min(sort_order) - 10
      from nav.folder where section = 'reports' and tree = t and parent_id is null and not is_archived;
  end if;
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select all_id, 'link', base || r.id, r.name, x.ord
    from fin_rep x join bi.report r on r.id = x.id and r.visibility = 'library'
   where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
end $$;
