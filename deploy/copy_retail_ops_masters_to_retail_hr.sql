-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake.
-- Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > MASTER: ESIC MASTER, SEAT MASTER, UAN MASTER and STAFF DRESS with
-- their 13 reports, copied (not moved) from Retail Ops > HO > MASTERS (29-Dec-2026, V64150). SEAT MASTER is the Retail Ops one;
-- the HR > MASTER > STORE_SEAT_MASTER copy planned first was dropped on the user's word.
-- The copies point to the same catalog reports and keep their audience. The source folders are only read. Idempotent.
do $$
declare
  dst nav.folder;
  ops uuid;
  f   record;
  tgt uuid;
begin
  select m.* into dst
    from nav.folder a join nav.folder b on b.parent_id = a.id join nav.folder m on m.parent_id = b.id
   where a.tree = 'custom:retailsupport' and a.section = 'reports' and a.parent_id is null and a.name = 'DEPT STRUCTURE'
     and b.name = '03-RETAIL HR' and m.name = 'MASTER' and not (a.is_archived or b.is_archived or m.is_archived);
  if dst.id is null then raise exception 'Retail Support > DEPT STRUCTURE > 03-RETAIL HR > MASTER not found'; end if;

  select m.id into ops from nav.folder a join nav.folder m on m.parent_id = a.id
   where a.tree = 'dept:RETAIL_OPS' and a.section = 'reports' and a.parent_id is null and a.name = 'HO' and m.name = 'MASTERS'
     and not (a.is_archived or m.is_archived);
  if ops is null then raise exception 'Retail Ops > HO > MASTERS not found'; end if;
  if (select count(*) from nav.folder where parent_id = ops and not is_archived
        and name in ('ESIC MASTER', 'SEAT MASTER', 'UAN MASTER', 'STAFF DRESS')) <> 4 then
    raise exception 'the 4 source folders were not all found';
  end if;

  for f in select * from nav.folder where parent_id = ops and not is_archived
            and name in ('ESIC MASTER', 'SEAT MASTER', 'UAN MASTER', 'STAFF DRESS') order by sort_order
  loop
    select id into tgt from nav.folder where parent_id = dst.id and lower(name) = lower(f.name) and not is_archived;
    if tgt is null then
      tgt := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, path, sort_order, audience_roles)
      values (tgt, dst.section, dst.tree, dst.id, f.name, dst.path || tgt || '/', f.sort_order, f.audience_roles);
    end if;
    insert into nav.item (folder_id, kind, report_id, title, sort_order)
    select tgt, i.kind, i.report_id, i.title, i.sort_order
      from nav.item i
     where i.folder_id = f.id and i.kind = 'report'
       and not exists (select 1 from nav.item x where x.folder_id = tgt and x.report_id = i.report_id);
  end loop;
end $$;

-- Undo (removes only the copies):
-- delete from nav.folder s using nav.folder m, nav.folder b
--  where m.id = s.parent_id and b.id = m.parent_id and s.tree = 'custom:retailsupport'
--    and b.name = '03-RETAIL HR' and m.name = 'MASTER'
--    and s.name in ('ESIC MASTER', 'SEAT MASTER', 'UAN MASTER', 'STAFF DRESS');
