-- 28-Dec-2026 (Finance, Dhyanu; user: "in the revenue tab 1.1 head cashier - inflow & outflow and 1.1 fbcj txn detail
-- remove them"). Their links are taken out of FINANCE > REVENUE and every folder under it:
--   1f510cac-ef91-4822-a7e0-f527a18f6503  1.1-HEAD CASHIER - INFLOW & OUTFLOW
--   955e1488-a75d-475c-b857-8b38b3a0ea86  1.1-HEAD CASHIER - FBCJ TXN DETAIL
-- Only folder links in the dept:FINANCE tree under REVENUE are deleted. The two reports, their links in
-- 00-ALL FINANCE REPORTS and in other trees stay. Safe to re-run (nothing left to delete).
do $$
declare
  t constant text := 'dept:FINANCE';
  fin_id uuid;
  rev    record;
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
  delete from nav.item i
   using nav.folder f
   where f.id = i.folder_id and f.tree = t and f.section = 'reports'
     and (f.id = rev.id or f.path like rev.path || '%')
     and (i.url ilike '%/reports/dynamic/1f510cac-ef91-4822-a7e0-f527a18f6503%'
          or i.url ilike '%/reports/dynamic/955e1488-a75d-475c-b857-8b38b3a0ea86%');
end $$;
