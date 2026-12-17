set client_encoding = 'UTF8';
-- Reports > Retail Support > HR (the tab's top-level HR folder): + HR RETAIL STORE DASHBOARD (hr-retail-store-tree, /mis/hr-retail)
-- (17-Dec-2026, V64150: the HR RETAIL sheet of \\retail\02-RETAIL-SUPPORT\03-RETAIL HR\01-RETAIL HR\00-DASHBOARD\HR DASHBOARD ONE
-- LINER <date>.xlsb "should be in the Retail Support > HR folder"). remove_retail_hr_dashboards.sql took it out of DEPT STRUCTURE >
-- 03-RETAIL HR > Dashboard on 16-Dec, which left it in no folder. Filed first (5), as the sheet comes before the recruitment sheets
-- in the Excel; the folder's other reports keep 10 / 20 / 30. HR / EXEC / PLATFORM only (the report's audience). Idempotent; run at
-- start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  hr   uuid;
  rid  uuid;
begin
  select f.id into hr from nav.folder f
   where f.tree = 'custom:retailsupport' and f.section = 'reports' and f.parent_id is null and f.name = 'HR' and not f.is_archived
   order by f.created_at limit 1;
  if hr is null then raise exception 'Retail Support > HR not found'; end if;

  select id into rid from rpt.report where code = 'hr-retail-store-tree';
  if rid is null then raise exception 'report hr-retail-store-tree not found'; end if;

  if not exists (select 1 from nav.item where folder_id = hr and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (hr, 'report', rid, 5);
  end if;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.tree = 'custom:retailsupport' and f.parent_id is null and f.name = 'HR'
 order by i.sort_order;

-- Undo:
-- delete from nav.item i using nav.folder f, rpt.report r
--  where f.id = i.folder_id and r.id = i.report_id and f.tree = 'custom:retailsupport' and f.parent_id is null and f.name = 'HR'
--    and r.code = 'hr-retail-store-tree';
