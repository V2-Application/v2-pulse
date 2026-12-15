set client_encoding = 'UTF8';
-- Reports > Retail Support, 10-Dec-2026: put MANAGEMENT GAP REPORT and NON MANAGEMENT GAP REPORT
-- (masters hr-mngmt-gap-report / hr-non-mngmt-gap-report) directly into 01-PAN INDIA SUPPORT > GAP REPORT,
-- after delete_pan_india_empty_gap_folders.sql removed their sub-folders. Idempotent.
do $$
declare
  t    text := 'custom:retailsupport';
  gap  uuid;
  m    record;
  base int;
begin
  select g.id into strict gap from nav.folder g join nav.folder p on p.id = g.parent_id
   where g.section = 'reports' and g.tree = t and not g.is_archived and not p.is_archived and p.parent_id is null
     and lower(btrim(p.name)) = lower('01-PAN INDIA SUPPORT') and lower(btrim(g.name)) in ('gap report', 'gap reports');
  for m in select id, code from mst.master where code in ('hr-mngmt-gap-report', 'hr-non-mngmt-gap-report')
            order by case code when 'hr-mngmt-gap-report' then 1 else 2 end loop
    if not exists (select 1 from nav.item where folder_id = gap and master_id = m.id) then
      select coalesce(max(sort_order), 0) into base from nav.item where folder_id = gap;
      insert into nav.item (folder_id, kind, master_id, sort_order) values (gap, 'master', m.id, base + 10);
      raise notice 'Added %', m.code;
    end if;
  end loop;
end $$;
