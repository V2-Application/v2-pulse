set client_encoding = 'UTF8';
-- Reports > Retail Support (tree custom:retailsupport), 10-Dec-2026:
-- delete (archive, as the app's folder Delete does) these folders:
--   01-PAN INDIA SUPPORT (KHUSHAL KUMAR)                         (empty after move_pan_india_khushal_to_gap.sql)
--   01-PAN INDIA SUPPORT > GAP REPORT > MANAGEMENT GAP REPORT     (with its report placement)
--   01-PAN INDIA SUPPORT > GAP REPORT > NON MANAGEMENT GAP REPORT (with its report placement)
-- The report placements (nav.item) in those two sub-folders are removed; the master definitions
-- (mst.master hr-mngmt-gap-report / hr-non-mngmt-gap-report) are kept. Idempotent.
do $$
declare
  t    text := 'custom:retailsupport';
  pan  uuid;
  gap  uuid;
  ids  uuid[];
  n    int;
begin
  select id into pan from nav.folder
   where section = 'reports' and tree = t and parent_id is null and not is_archived
     and lower(btrim(name)) = lower('01-PAN INDIA SUPPORT');
  select id into gap from nav.folder
   where section = 'reports' and tree = t and parent_id = pan and not is_archived
     and lower(btrim(name)) in ('gap report', 'gap reports');

  select coalesce(array_agg(id), '{}') into ids from nav.folder
   where section = 'reports' and tree = t and not is_archived
     and ((parent_id is null and lower(btrim(name)) = lower('01-PAN INDIA SUPPORT (KHUSHAL KUMAR)'))
       or (parent_id = gap and lower(btrim(name)) in ('management gap report', 'non management gap report')));

  if exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id
              where f.id = any(ids) and lower(btrim(f.name)) = lower('01-PAN INDIA SUPPORT (KHUSHAL KUMAR)')) then
    raise exception '01-PAN INDIA SUPPORT (KHUSHAL KUMAR) is not empty - run move_pan_india_khushal_to_gap.sql first';
  end if;

  delete from nav.item where folder_id = any(ids);
  get diagnostics n = row_count;
  raise notice 'Removed % report placement(s)', n;

  update nav.folder set is_archived = true, updated_at = now()
   where id = any(ids) or exists (select 1 from nav.folder p where p.id = any(ids) and nav.folder.path like p.path || '%');
  get diagnostics n = row_count;
  raise notice 'Deleted (archived) % folder(s)', n;
end $$;
