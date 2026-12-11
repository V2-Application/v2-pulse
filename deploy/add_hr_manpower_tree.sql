set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > "HIERARCHY TRACKER - MANPOWER PLAN (TREE)" (10-Dec-2026, V64150: "this report
-- in tree format like the ST-MJ Explorer"): a link to the MIS explorer /mis/hr-manpower-plan (pulse/modules/mis_hr_manpower_explorer.py,
-- needs that code deployed). The dynamic report "HIERARCHY TRACKER - MANPOWER PLAN (ALL STORES)" (4d58b3fe) stays in the folder.
-- Idempotent.
do $$
declare
  pan  nav.folder%rowtype;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-manpower-plan-tree', 'HIERARCHY TRACKER - MANPOWER PLAN (TREE)',
          'Sheet MANPOWER PLAN-FINAL-1 of the HIERARCHY TRACKER as a drill-down tree: Territory > Zone > Cluster > Store with TOTAL / '
          'SUB TOTAL rows. Role-wise BGT (Excel sheet formulas) vs ACT (HR active staff) and EXCESS, AS PER SEAT BGT (HR seat master), '
          'sale in Rs lakhs. All stores, no cost columns. Refreshed 10:45 and 16:45 IST.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-manpower-plan', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['HIERARCHY TRACKER', 'MANPOWER PLAN', 'HRMS', 'Retail Support']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> pan.id;
  if not exists (select 1 from nav.item where folder_id = pan.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (pan.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = pan.id));
  end if;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'hr-manpower-plan-tree';
