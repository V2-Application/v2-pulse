set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > "SM-ASM E-CODE RELEASE GAP REPORT" (11-Dec-2026, V64150: "build it
-- in the GAP REPORT folder ... same Excel format, design, colour, structure, no external link, direct open"): a link to the MIS
-- Excel grid /mis/hr-smasm-gap (pulse/modules/mis_hr_smasm_gap_explorer.py, needs that code deployed). It reads HRMS straight
-- from Snowflake (PULSE.V_HR_EMPLOYEE_MASTER + PULSE.V_ADMIN_HIERARCHY), so no Snowflake object has to be created first.
-- matrix gap_detail = the Library's Gap · Detailed column. HR / EXEC / PLATFORM, like the other HR gap reports.
-- Idempotent: the report refreshed, its folder item added once.
do $$
declare
  pan  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into gap from nav.folder
   where section = pan.section and tree = pan.tree and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-smasm-gap', 'SM-ASM E-CODE RELEASE GAP REPORT',
          'Store-wise SM and ASM e-codes released in HRMS, as the Retail HR Excel SM ASM E-CODE RELEASE GAP REPORT: SM / ASM joined '
          'on TD (yesterday), this month and in the last 3 months, and SM / ASM who left in the last 3 months, with territory, '
          'territory head, zone, zonal name, cluster and CM name. Source HRMS employee master. Tree Territory > Zone > Cluster > '
          'Store, Excel download.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-smasm-gap', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['SM', 'ASM', 'E-CODE', 'HRMS', 'GAP', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> gap.id;
  if not exists (select 1 from nav.item where folder_id = gap.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gap.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gap.id));
  end if;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.matrix, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'hr-smasm-gap';
