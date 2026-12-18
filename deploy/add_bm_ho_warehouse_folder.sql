set client_encoding = 'UTF8';
-- Reports > B&M (tree dept:SOURCING) > HO WAREHOUSE (18-Dec-2026, Udit Malik): new top-level folder, right after
-- INVENTORY/STK (SH-EX-CF), for the HO warehouse (plant RH01, storage type H01) inventory output reports: ONE LINER,
-- GAP REPORT and DASHBOARD over SAP table ZCRATE_RH01_FILE (bins A-SM / F-SM / AL01 / S-BD, quantity not zero).
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL). Idempotent: made only when B&M has never had a top-level folder
-- of that name, so a folder the user later renames, moves or archives is never made again.
do $$
declare
  inv  nav.folder%rowtype;
  fid  uuid;
begin
  if exists (select 1 from nav.folder
              where tree = 'dept:SOURCING' and section = 'reports' and parent_id is null
                and upper(trim(name)) = 'HO WAREHOUSE') then
    return;
  end if;

  select * into inv from nav.folder
   where tree = 'dept:SOURCING' and section = 'reports' and parent_id is null
     and upper(trim(name)) = 'INVENTORY/STK (SH-EX-CF)' and not is_archived
   order by created_at limit 1;
  if not found then raise exception 'B&M > INVENTORY/STK (SH-EX-CF) folder not found'; end if;

  fid := gen_random_uuid();
  insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
  values (fid, inv.tree, inv.section, null, 'HO WAREHOUSE', '/' || fid || '/', inv.sort_order + 5);
end $$;
