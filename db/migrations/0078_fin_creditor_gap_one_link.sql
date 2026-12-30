-- 30-Dec-2026 (Finance, Dhyanu): CREDITOR GAP REPORT showed twice in FINANCE > COMMERCIAL (user: "why it is in 2 tabs?").
-- 0077 added a link in COMMERCIAL > REPORTS right after the CREDITORS REPORT and kept the one in COMMERCIAL > GAP REPORTS.
-- The folder page puts every link with GAP in its name in the GAP column, so both showed there. With only the GAP
-- REPORTS link, the GAP column starts with it: first row beside the CREDITORS REPORT, above GRC DONE BUT PI PENDING.
-- This takes out only the CREDITOR GAP REPORT link in FINANCE > COMMERCIAL > REPORTS (the row 0077 added). The GAP
-- REPORTS link and the 00-ALL FINANCE REPORTS link stay. Safe to re-run.
do $$
declare
  t      constant text := 'dept:FINANCE';
  rid    constant text := '29d37443-0bb7-4e4b-8448-bd4681f4f271';
  fin_id uuid;
  com_id uuid;
  rep_id uuid;
begin
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is null then
    return;
  end if;
  select id into com_id from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'COMMERCIAL' and not is_archived;
  if com_id is null then
    return;
  end if;
  select id into rep_id from nav.folder
   where section = 'reports' and tree = t and parent_id = com_id and lower(btrim(name)) = 'reports' and not is_archived;
  if rep_id is null then
    return;
  end if;
  delete from nav.item
   where folder_id = rep_id and kind = 'link' and url ilike '%/reports/dynamic/' || rid || '%';
end $$;
