set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > RDC-OPS > MASTER: the RDC-OPS master folders (17-Dec-2026, V64150: "create these folder under
-- SCM > SCM > RDC-OPS > MASTER"): CENTRAL, GATE ENTRY, HR, INVENTORY, LP/ADMIN, MSA, QUALITY, RECEIVING - empty, in that order
-- (sort_order 10, 20, ...). Only a missing folder is added: a rename / move / order set later in the library stays.
-- Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  ms   nav.folder%rowtype;
  r    record;
  fid  uuid;
begin
  select f.* into ms
    from nav.folder f
    join nav.folder ro on ro.id = f.parent_id
    join nav.folder sc on sc.id = ro.parent_id
   where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = 'MASTER' and not f.is_archived
     and ro.name = 'RDC-OPS' and not ro.is_archived and sc.name = 'SCM' and sc.parent_id is null and not sc.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'SCM > RDC-OPS > MASTER not found'; end if;

  for r in
    select * from (values
      (10, 'CENTRAL'),
      (20, 'GATE ENTRY'),
      (30, 'HR'),
      (40, 'INVENTORY'),
      (50, 'LP/ADMIN'),
      (60, 'MSA'),
      (70, 'QUALITY'),
      (80, 'RECEIVING')) v(ord, name)
  loop
    if not exists (select 1 from nav.folder where parent_id = ms.id and lower(trim(name)) = lower(r.name) and not is_archived) then
      fid := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (fid, ms.section, ms.tree, ms.id, r.name, '', ms.path || fid || '/', r.ord);
    end if;
  end loop;
end $$;

select f.sort_order, f.name
  from nav.folder f join nav.folder p on p.id = f.parent_id join nav.folder ro on ro.id = p.parent_id
 where f.tree = 'dept:WAREHOUSE' and p.name = 'MASTER' and ro.name = 'RDC-OPS' and not f.is_archived
 order by f.sort_order;

-- Undo (only while they are still empty):
-- delete from nav.folder f using nav.folder p, nav.folder ro
--  where p.id = f.parent_id and ro.id = p.parent_id and f.tree = 'dept:WAREHOUSE' and p.name = 'MASTER' and ro.name = 'RDC-OPS'
--    and f.name in ('CENTRAL', 'GATE ENTRY', 'HR', 'INVENTORY', 'LP/ADMIN', 'MSA', 'QUALITY', 'RECEIVING')
--    and not exists (select 1 from nav.folder c where c.parent_id = f.id)
--    and not exists (select 1 from nav.item i where i.folder_id = f.id);
