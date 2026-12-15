set client_encoding = 'UTF8';
-- 15-Dec-2026 (user: "CREATE A HEADING CALLED CONTRIBUTION % IT WILL HAVE AROUND 8 REPORTS INSIDE IT"): empty folder
-- Allocation > ALLOCATION > CONTRIBUTION %, right after MASTER (sort_order 15). The reports are added later.
-- Parent = the folder that holds MASTER (folder bcefd9e8-15a8-46e5-9849-c994a00d300d locally; found by name elsewhere).
-- Idempotent (safe to re-run).
do $$
declare
  tr   text := 'custom:allocation';
  par  nav.folder%rowtype;
  fid  uuid;
begin
  select pf.* into par from nav.folder f join nav.folder pf on pf.id = f.parent_id
   where f.id = 'bcefd9e8-15a8-46e5-9849-c994a00d300d' and f.tree = tr and not pf.is_archived;
  if not found then
    select pf.* into par from nav.folder f join nav.folder pf on pf.id = f.parent_id
     where f.tree = tr and upper(f.name) = 'MASTER' and upper(pf.name) = 'ALLOCATION' and not f.is_archived and not pf.is_archived
     order by f.created_at limit 1;
  end if;
  if not found then raise exception 'No Allocation > ALLOCATION folder found'; end if;

  select id into fid from nav.folder where tree = tr and parent_id = par.id and upper(name) = 'CONTRIBUTION %' and not is_archived;
  if fid is null then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, parent_id, name, name_hi, description, icon, sort_order, path, section)
    values (fid, tr, par.id, 'CONTRIBUTION %', 'CONTRIBUTION %', 'Contribution % reports', 'folder', 15,
            par.path || fid::text || '/', 'reports');
  end if;
end $$;

select f.id, f.name, f.sort_order, f.path, p.name parent
  from nav.folder f join nav.folder p on p.id = f.parent_id
 where f.tree = 'custom:allocation' and f.name = 'CONTRIBUTION %';
