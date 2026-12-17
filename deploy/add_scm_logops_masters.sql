set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS > MASTER: the logistics master folders (16-Dec-2026, V64150: "create these folders
-- under SCM > SCM LOG-OPS > MASTER" - the list of the Logistics share). Empty folders, in the share's order (sort_order 10, 20, ...);
-- the two "19-" names are as in the share. Only a missing folder is added: a rename / move / order set later in the library stays.
-- Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  pl   nav.folder%rowtype;
  r    record;
  fid  uuid;
begin
  select f.* into pl
    from nav.folder f
    join nav.folder lo on lo.id = f.parent_id
    join nav.folder sc on sc.id = lo.parent_id
   where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = 'MASTER' and not f.is_archived
     and lo.name = 'LOG-OPS' and not lo.is_archived and sc.name = 'SCM' and sc.parent_id is null and not sc.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'SCM > LOG-OPS > MASTER not found'; end if;

  for r in
    select * from (values
      (10,  '01-VEHICLE MASTER'),
      (20,  '02-ROUTE MASTER'),
      (30,  '03-DRIVER MASTER'),
      (40,  '04-STORE MASTER'),
      (50,  '05-EV MASTER'),
      (60,  '06-FASTAG MASTER'),
      (70,  '07-OUTWARD RATE MASTER'),
      (80,  '08-PETRO CARD MASTER'),
      (90,  '09-SERVICE MASTER'),
      (100, '10-TYRE MASTER'),
      (110, '11-SCHEDULE MASTER'),
      (120, '12-DOCUMENT MASTER'),
      (130, '13-RDC-HUB-ST MASTER'),
      (140, '14-BIN MASTER'),
      (150, '15-PETRO PUMP MASTER'),
      (160, '16-VEHICLE CAPACITY MASTER'),
      (170, '17-VEHICLE GPS MASTER'),
      (180, '18-VEHICLE BATTERY MASTER'),
      (190, '19-GPS LOCK MASTER'),
      (200, '19-TPT RATE MASTER'),
      (210, '20-VEHICLE ONLINE PAPER MASTER REPORT-2025')) v(ord, name)
  loop
    if not exists (select 1 from nav.folder where parent_id = pl.id and lower(trim(name)) = lower(r.name) and not is_archived) then
      fid := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (fid, pl.section, pl.tree, pl.id, r.name, '', pl.path || fid || '/', r.ord);
    end if;
  end loop;
end $$;

select f.sort_order, f.name
  from nav.folder f join nav.folder p on p.id = f.parent_id join nav.folder lo on lo.id = p.parent_id
 where f.tree = 'dept:WAREHOUSE' and p.name = 'MASTER' and lo.name = 'LOG-OPS' and not f.is_archived
 order by f.sort_order;

-- Undo (only while they are still empty):
-- delete from nav.folder f using nav.folder p, nav.folder lo
--  where p.id = f.parent_id and lo.id = p.parent_id and f.tree = 'dept:WAREHOUSE' and p.name = 'MASTER' and lo.name = 'LOG-OPS'
--    and f.name ~ '^(0[1-9]|1[0-9]|20)-' and not exists (select 1 from nav.folder c where c.parent_id = f.id)
--    and not exists (select 1 from nav.item i where i.folder_id = f.id);
