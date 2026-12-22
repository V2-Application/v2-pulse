set client_encoding = 'UTF8';
-- 21-Dec-2026: Admin PAYMENT DASHBOARD - put all 8 portal reports (masters admin-payment-dashboard-*) in one folder.
-- Seen 21-Dec: 8 masters exist (Snowflake views V_UR_ADMIN_PAYMENT_DASHBOARD__*), only 2 of them are in a folder, so
-- users cannot find the other 6. The folder is the one the already-placed ones sit in (found here, not typed in), so
-- this needs no folder name. Stops, changing nothing, if none or more than one live folder holds them.
-- Only adds nav.item rows; never moves, removes or renames anything. Safe to re-run (a placed report is skipped).
-- Run on the V2Pulse server: deploy\add_admin_payment_dashboard_place.bat
do $$
declare
  codes  text[] := array[
    'admin-payment-dashboard-detailed-report',
    'admin-payment-dashboard-admin-manager-wise',
    'admin-payment-dashboard-vendor-wise',
    'admin-payment-dashboard-pending-bill',
    'admin-payment-dashboard-pending-bills',
    'admin-payment-dashboard-advance-given-to-ac',
    'admin-payment-dashboard-month-wise-po-grc',
    'admin-payment-dashboard-month-wise-po-grc-amount'];
  n_fld  int;
  fid    uuid;
  fpath  text;
  so     int;
  m      record;
  added  int := 0;
begin
  -- the live folder(s) that already hold any of these masters
  select count(distinct i.folder_id), min(i.folder_id::text)::uuid into n_fld, fid
    from nav.item i
    join mst.master mm on mm.id = i.master_id
    join nav.folder f  on f.id = i.folder_id and not f.is_archived
   where i.kind = 'master' and mm.code = any(codes);
  if n_fld = 0 then
    raise exception 'No Admin PAYMENT DASHBOARD report is in a folder yet: say which folder to use.';
  end if;
  if n_fld > 1 then
    raise exception 'Admin PAYMENT DASHBOARD reports are in % folders: say which one to use.', n_fld;
  end if;

  with recursive up as (
    select id, parent_id, name, 1 as lvl from nav.folder where id = fid
    union all
    select f.id, f.parent_id, f.name, up.lvl + 1 from nav.folder f join up on f.id = up.parent_id)
  select string_agg(name, ' > ' order by lvl desc) into fpath from up;
  raise notice 'Folder: %', fpath;

  select coalesce(max(sort_order), 0) into so from nav.item where folder_id = fid;

  for m in
    select c.code, mm.id, mm.name, mm.status
      from unnest(codes) with ordinality c(code, n)
      left join mst.master mm on mm.code = c.code
     order by c.n
  loop
    if m.id is null then
      raise notice 'skip, master not found: %', m.code;
      continue;
    end if;
    if m.status = 'deprecated' then
      raise notice 'skip, hidden (deprecated): %', m.code;
      continue;
    end if;
    if exists (select 1 from nav.item where folder_id = fid and master_id = m.id) then
      raise notice 'already there: %', m.code;
      continue;
    end if;
    so := so + 10;
    insert into nav.item (folder_id, kind, master_id, sort_order) values (fid, 'master', m.id, so);
    added := added + 1;
    raise notice 'placed: % (%)', m.code, m.name;
  end loop;

  raise notice 'Done: % report(s) placed in %', added, fpath;
end $$;

-- Check: the folder should now list all 8 (the live ones).
select f.name as folder, mm.code, mm.name, mm.status, i.sort_order
  from nav.item i
  join mst.master mm on mm.id = i.master_id
  join nav.folder f  on f.id = i.folder_id and not f.is_archived
 where mm.code like 'admin-payment-dashboard-%'
 order by f.name, i.sort_order;

-- Undo (removes only what this script added on 21-Dec; the 2 placed before stay):
-- delete from nav.item i using mst.master mm
--  where mm.id = i.master_id and mm.code like 'admin-payment-dashboard-%' and i.created_at >= '2026-12-21';
