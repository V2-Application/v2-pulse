-- Retail Operations > RETAIL PLANNING > LAYOUT > {LAYOUT VS INSTD, PAN-INDIA INST VS BGT FIX, INSTALLED VS ALLOCATION}
-- Idempotent: reuses a folder when one of the same name already exists under the parent.
do $$
declare
  rp   nav.folder%rowtype;
  lay  nav.folder%rowtype;
  nm   text;
  n    int := 0;
  fid  uuid;
begin
  select * into rp from nav.folder where id = '25f31501-04d8-4649-b6ec-bd97ede0d9d5';
  if not found then raise exception 'RETAIL PLANNING folder not found'; end if;

  select * into lay from nav.folder
   where tree = rp.tree and section = rp.section and parent_id = rp.id and lower(name) = 'layout' and not is_archived
   order by created_at limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
    values (fid, rp.tree, rp.section, rp.id, 'LAYOUT', '', rp.path || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder where tree = rp.tree and section = rp.section and parent_id = rp.id))
    returning * into lay;
  end if;

  foreach nm in array array['LAYOUT VS INSTD', 'PAN-INDIA INST VS BGT FIX', 'INSTALLED VS ALLOCATION'] loop
    n := n + 1;
    if not exists (select 1 from nav.folder where tree = lay.tree and section = lay.section and parent_id = lay.id
                     and lower(name) = lower(nm) and not is_archived) then
      fid := gen_random_uuid();
      insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
      values (fid, lay.tree, lay.section, lay.id, nm, '', lay.path || fid || '/', 10 * n);
    end if;
  end loop;
end $$;

select f.name, f.path, f.sort_order
  from nav.folder f
 where f.path like (select path from nav.folder where id = '25f31501-04d8-4649-b6ec-bd97ede0d9d5') || '%'
   and not f.is_archived
 order by f.path;
