-- 22-Dec-2026 (Finance, Dhyanu): the head cashier gap reports get their own folder, FINANCE > REVENUE > GAP REPORTS,
-- the way finance's HEAD CASHIER REPORT-STORE WISE workbook keeps its gap sheets apart from the main report.
--
-- 1. FINANCE > REVENUE > GAP REPORTS is created (or reused), just after REVENUE > REPORTS.
-- 2. The 5 gap reports move there from REVENUE > REPORTS. The link row itself is moved, so any tab or preset saved on it stays.
--    A report that was not in REVENUE > REPORTS is linked in GAP REPORTS.
-- 3. 00-ALL FINANCE REPORTS keeps its links to them.
--
-- * Only the dept:FINANCE reports tree is written.
-- * The report ids are the live library reports; an id that is not in bi.report (another database) is skipped.
-- * Safe to re-run: the folder is reused and a report already in GAP REPORTS is not added again. Nothing happens without FINANCE > REVENUE.
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  fin_id uuid;
  rev    record;
  rep    record;
  gap_id uuid;
begin
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is null then
    return;
  end if;
  select id, path into rev from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'REVENUE' and not is_archived;
  if rev.id is null then
    return;
  end if;
  select id, sort_order into rep from nav.folder
   where section = 'reports' and tree = t and parent_id = rev.id and lower(btrim(name)) = 'reports' and not is_archived;

  create temp table gap_rep (ord int, id uuid) on commit drop;
  insert into gap_rep (ord, id) values
    (10, '49193b24-a6f7-407d-a2e0-28785d0e2a73'),   -- AMT REC FROM CASHIER NOT POSTED
    (20, '0fee22e5-8b81-40f4-8b2b-0c8afb8db43c'),   -- CLOSING BAL BGT VS COUNTED
    (30, '37eee43b-777b-4100-bb9f-f9444ef4d230'),   -- SH&EX IN CASH COLLECTED
    (40, '057bea44-a69e-45b7-9536-671bb9560a2e'),   -- CASH PAID TO HC NOT POSTED
    (50, '5975aa64-5f1f-4c6a-b83d-d3a310ea74bd');   -- CASH SALES NOT POSTED

  -- 1: the folder
  select id into gap_id from nav.folder
   where section = 'reports' and tree = t and parent_id = rev.id and lower(btrim(name)) = 'gap reports' and not is_archived;
  if gap_id is null then
    gap_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (gap_id, 'reports', t, rev.id, 'GAP REPORTS', 'Head cashier gap reports (finance 1.6).',
            rev.path || gap_id || '/', coalesce(rep.sort_order, 120) + 1);
  end if;

  -- 2a: move the links out of REVENUE > REPORTS (one per report; any second copy there is dropped below)
  if rep.id is not null then
    update nav.item i
       set folder_id = gap_id, sort_order = x.ord
      from gap_rep x
     where i.folder_id = rep.id
       and i.url ilike '%/reports/dynamic/' || x.id || '%'
       and i.id = (select min(j.id::text)::uuid from nav.item j
                    where j.folder_id = rep.id and j.url ilike '%/reports/dynamic/' || x.id || '%')
       and not exists (select 1 from nav.item g where g.folder_id = gap_id and g.url ilike '%/reports/dynamic/' || x.id || '%');
    delete from nav.item i
     using gap_rep x
     where i.folder_id = rep.id
       and i.url ilike '%/reports/dynamic/' || x.id || '%'
       and exists (select 1 from nav.item g where g.folder_id = gap_id and g.url ilike '%/reports/dynamic/' || x.id || '%');
  end if;

  -- 2b: link any gap report not there yet
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select gap_id, 'link', base || r.id, r.name, x.ord
    from gap_rep x join bi.report r on r.id = x.id and r.visibility = 'library'
   where not exists (select 1 from nav.item i where i.folder_id = gap_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
end $$;
