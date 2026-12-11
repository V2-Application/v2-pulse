set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > 07-HR > 01-HIERARCHY, section "Report · Detailed" (matrix report_detail):
-- "HIERARCHY TRACKER - MANPOWER PLAN (TREE)" (10-Dec-2026, V64150: "this report in tree format like the ST-MJ Explorer"), a link to
-- the MIS explorer /mis/hr-manpower-plan (pulse/modules/mis_hr_manpower_explorer.py, needs that code deployed).
-- 11-Dec-2026 (V64150: "I just need this report in the detailed section, not in a separate folder called DETAILED"): the Detailed
-- section comes from rpt.report.matrix, not from a folder. This replaces the hand-made link item in 01-HIERARCHY > DETAILED and
-- archives that DETAILED folder once it is empty. Idempotent.
do $$
declare
  hier uuid;
  det  uuid;
  rid  uuid;
begin
  select h.id into hier
    from nav.folder pan
    join nav.folder hr on hr.parent_id = pan.id and hr.name = '07-HR' and not hr.is_archived
    join nav.folder h  on h.parent_id = hr.id and h.name = '01-HIERARCHY' and not h.is_archived
   where pan.section = 'reports' and pan.tree = 'custom:retailsupport' and pan.parent_id is null
     and pan.name = '01-PAN INDIA SUPPORT' and not pan.is_archived;
  if hier is null then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > 07-HR > 01-HIERARCHY not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-manpower-plan-tree', 'HIERARCHY TRACKER - MANPOWER PLAN',   -- 11-Dec-2026: "(TREE)" dropped from the name
          'Sheet MANPOWER PLAN-FINAL-1 of the HIERARCHY TRACKER as a drill-down tree: Territory > Zone > Cluster > Store with TOTAL / '
          'SUB TOTAL rows. Role-wise BGT (Excel sheet formulas) vs ACT (HR active staff) and EXCESS, AS PER SEAT BGT (HR seat master), '
          'sale in Rs lakhs. All stores, no cost columns. Refreshed 10:45 and 16:45 IST.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-manpower-plan', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['HIERARCHY TRACKER', 'MANPOWER PLAN', 'HRMS', 'Retail Support']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> hier;
  if not exists (select 1 from nav.item where folder_id = hier and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (hier, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = hier));
  end if;

  -- the hand-made link item and the DETAILED subfolder it sat in
  select id into det from nav.folder where parent_id = hier and name = 'DETAILED' and not is_archived;
  if det is not null then
    delete from nav.item where folder_id = det and kind = 'link' and url like '%/mis/hr-manpower-plan';
    if not exists (select 1 from nav.item where folder_id = det)
       and not exists (select 1 from nav.folder where parent_id = det and not is_archived) then
      update nav.folder set is_archived = true, updated_at = now() where id = det;
    end if;
  end if;
end $$;

select f.name as folder, r.code, r.name, r.matrix, r.url, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'hr-manpower-plan-tree';
