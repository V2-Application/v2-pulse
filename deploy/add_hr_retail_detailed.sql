set client_encoding = 'UTF8';
-- Reports > Retail Support > 03-RETAIL HR > Dashboard > "HR DASHBOARD ONE LINER - HR RETAIL (Detailed)" (09-Dec-2026, V64150:
-- "same format detailed section report like the Excel, not one liner"): a link to the Excel grid /mis/hr-retail
-- (pulse/modules/mis_hr_retail_explorer.py, needs that code deployed and snowflake/hr-retail/02_hr_retail_exp_table_task.sql run).
-- The flat one-liner table report (hr-retail-one-liner, deploy/add_hr_retail_report.sql) is taken out of the folder; the report
-- and its query stay, so re-running add_hr_retail_report.sql files it again. Idempotent.
do $$
declare
  db   nav.folder%rowtype;
  rid  uuid;
begin
  select f.* into db from nav.folder f join nav.folder hr on hr.id = f.parent_id
   where hr.section = 'reports' and hr.tree = 'custom:retailsupport' and hr.parent_id is null and hr.name = '03-RETAIL HR'
     and lower(f.name) = 'dashboard' and not f.is_archived and not hr.is_archived;
  if not found then raise exception 'Retail Support > 03-RETAIL HR > Dashboard not found (run deploy/add_hr_retail_report.sql first)'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-retail-detailed', 'HR DASHBOARD ONE LINER - HR RETAIL (Detailed)',
          'The HR RETAIL sheet of the HR DASHBOARD ONE LINER file in the Excel format: one row per store with the same sections and '
          '3-row headings (seat master, employee data AVL / NOT AVL, attendance TD / MTD, joining, BGV, separation, attrition, NAPS, '
          'commando hierarchy BGT vs ACT), Zone and Territory rows as in ZONE / TERRITORY SUMMARY, Excel download. From V2 Parivar HRMS, '
          'refreshed 07:45 and 13:45 IST. Blank until a source exists: BGV, RETAIL HR name, store area, handover ageing, '
          'other-location punching, gap remark.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-retail', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['HR RETAIL', 'HRMS', 'Retail Support']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> db.id;
  if not exists (select 1 from nav.item where folder_id = db.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (db.id, 'report', rid, 10);
  end if;

  -- the flat one-liner leaves the folder (report + query kept)
  delete from nav.item i using rpt.report r where r.id = i.report_id and r.code = 'hr-retail-one-liner' and i.folder_id = db.id;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'hr-retail-%';
