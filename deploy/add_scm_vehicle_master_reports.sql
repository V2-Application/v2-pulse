set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER: the Logistics Excel 01-ALL-VEHICLE MASTER REPORT.xlsx
-- as a report (16-Dec-2026, V64150: "should open on click directly and inside the given folder"):
--   10  scm-vehicle-master   ALL VEHICLE MASTER REPORT   /scm-vehicle-master   (the Excel's format: V2 MASTER-RDC / HUB tabs + KPI cards)
-- The tree version (scm-vehicle-master-tree, /mis/scm-vehicle-master) was dropped the same day (V64150: "remove the tree format and keep
-- the ALL VEHICLE MASTER REPORT"): its library entry is taken out here.
-- Page: pulse/modules/scm_vehicle_master.py; data PULSE.SCM_VEHICLE_MASTER_RPT (snowflake/scm-vehicle-master/load_vehicle_master.py).
-- The folder comes from add_scm_logops_masters.sql (runs before this one).
-- No role list: whoever sees the folder. Idempotent: the report is refreshed and filed once; a later move in the library stays.
-- Run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  vm   nav.folder%rowtype;
  rid  uuid;
begin
  select f.* into vm
    from nav.folder f
    join nav.folder ms on ms.id = f.parent_id
    join nav.folder lo on lo.id = ms.parent_id
    join nav.folder sc on sc.id = lo.parent_id
   where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = '01-VEHICLE MASTER' and not f.is_archived
     and ms.name = 'MASTER' and lo.name = 'LOG-OPS' and sc.name = 'SCM' and sc.parent_id is null
   order by f.created_at limit 1;
  if not found then raise exception 'SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('scm-vehicle-master', 'ALL VEHICLE MASTER REPORT',
          'The Logistics ALL VEHICLE MASTER REPORT in its own Excel format: tabs V2 MASTER-RDC and V2 MASTER-HUB, every vehicle with its '
          'details, online paper validity dates, physical papers and tools; KPI cards on top follow the column filters. Filters, freeze, '
          'sort and Excel download.',
          'department', 'WAREHOUSE', 'SCM Logistics', 'link', '/scm-vehicle-master', '{}'::text[],
          array['SCM', 'LOGISTICS', 'VEHICLE', 'MASTER']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;
  if not exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id where i.report_id = rid and f.tree = vm.tree) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (vm.id, 'report', rid, 10);
  end if;

  -- the dropped tree version
  delete from nav.item where report_id in (select id from rpt.report where code = 'scm-vehicle-master-tree');
  delete from rpt.report where code = 'scm-vehicle-master-tree';
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code in ('scm-vehicle-master', 'scm-vehicle-master-tree')
 order by i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code = 'scm-vehicle-master');
-- delete from rpt.report where code = 'scm-vehicle-master';
