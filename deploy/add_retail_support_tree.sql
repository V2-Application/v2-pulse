set client_encoding = 'UTF8';
-- Reports > new top-level section "Retail Support" (tree custom:retailsupport) with 16 empty folders (09-Dec-2026).
-- Same rows the Manage trees page (/manage/trees, "New section") and "New folder" create. A custom section is visible
-- to every user, like Central; only portal admins can edit it.
-- Idempotent (safe to re-run): reuses the section if it exists and skips folders that already exist.
do $$
declare
  t    text := 'custom:retailsupport';
  nm   text;
  n    int := 0;
  fid  uuid;
begin
  -- the section name must be unique across all Reports trees (as /manage/trees enforces)
  if exists (select 1 from nav.tree_name where section = 'reports' and tree <> t and lower(btrim(name)) = 'retail support')
     or exists (select 1 from iam.org_node where node_type = 'dept' and is_active and lower(btrim(name)) = 'retail support'
                  and code <> 'RETAIL_SUPPORT'   -- the department this tree belongs to (30-Dec-2026)
                  and not exists (select 1 from nav.tree_name where section = 'reports' and tree = 'dept:' || code)) then
    raise exception 'Another Reports section is already called Retail Support';
  end if;

  insert into nav.tree_name (section, tree, name) values ('reports', t, 'Retail Support')
    on conflict (section, tree) do nothing;

  foreach nm in array array[
      '01-PAN INDIA SUPPORT',
      '01-PAN INDIA SUPPORT (KHUSHAL KUMAR)',
      '02-RETAIL PLANNING - TURNAROUND',
      '02-RETAIL-SUPPORT',
      '02-ZONAL SUPPORT',
      '03-RETAIL HR',
      '04-CLUSTER SUPPORT',
      '04-RETAIL NSO',
      '05-RETAIL SUPPORT',
      '06-RETAIL FINANCE',
      '07-RETAIL ADMIN',
      '08-RETAIL I.T',
      '09-RETAIL INVENTORY',
      '10-RETAIL ALLOCATION',
      '11-RETAIL MARKETING',
      '12-RETAIL LOGISTICS'] loop
    n := n + 1;
    if not exists (select 1 from nav.folder where section = 'reports' and tree = t and parent_id is null
                     and lower(name) = lower(nm) and not is_archived) then
      fid := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (fid, 'reports', t, null, nm, '', '/' || fid || '/', 10 * n);
    end if;
  end loop;
end $$;

select f.sort_order, f.name
  from nav.folder f
 where f.section = 'reports' and f.tree = 'custom:retailsupport' and f.parent_id is null and not f.is_archived
 order by f.sort_order, f.name;
