-- 28-Dec-2026 (Finance, Dhyanu; user: "remove them from 00-all finance reports too"). After 0065 (FINANCE > REVENUE), the
-- links of these two reports are also taken out of the top folder 00-ALL FINANCE REPORTS and every folder under it:
--   1f510cac-ef91-4822-a7e0-f527a18f6503  1.1-HEAD CASHIER - INFLOW & OUTFLOW
--   955e1488-a75d-475c-b857-8b38b3a0ea86  1.1-HEAD CASHIER - FBCJ TXN DETAIL
-- Only folder links in the dept:FINANCE tree are deleted; the two reports themselves stay. Safe to re-run.
do $$
declare
  t constant text := 'dept:FINANCE';
  a record;
begin
  select id, path into a from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports'
     and not is_archived;
  if a.id is null then
    return;
  end if;
  delete from nav.item i
   using nav.folder f
   where f.id = i.folder_id and f.tree = t and f.section = 'reports'
     and (f.id = a.id or f.path like a.path || '%')
     and (i.url ilike '%/reports/dynamic/1f510cac-ef91-4822-a7e0-f527a18f6503%'
          or i.url ilike '%/reports/dynamic/955e1488-a75d-475c-b857-8b38b3a0ea86%');
end $$;
