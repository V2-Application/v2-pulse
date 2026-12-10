set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > "HIGH ATTRITION STORE GAP REPORT" (10-Dec-2026, Pinku: the Retail HR Excel
-- 2.68 - ATTRITION TREND REPORT \ HIGH ATTRITION  STORE GAP REPORT.xlsx "inside the 01-PAN INDIA SUPPORT gap report, same format,
-- same theme with colour"): a link to the MIS Excel grid /mis/hr-attrition-gap (pulse/modules/mis_hr_attrition_explorer.py, needs
-- that code deployed and the Snowflake view snowflake/hr-attrition/01_v_hr_high_attrition_store.sql created first).
-- Filed in the subfolder GAP REPORT beside SEAT BGT VS ACT, NAPS BGT VS ACT, MANAGEMENT GAP REPORT ... (10-Dec-2026 user: the
-- report must show with those). matrix gap_detail = the Library's Gap · Detailed column. Same audience as the other HR grids (HR, EXEC, PLATFORM).
-- Idempotent.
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
  values ('hr-high-attrition-gap', 'HIGH ATTRITION STORE GAP REPORT',
          'The Retail HR Excel ATTRITION TREND REPORT - HIGH ATTRITION STORE GAP REPORT from V2 Parivar HRMS: store-wise attrition % '
          'for the last 13 complete months (green - yellow - red), 12M exits, average headcount and 12M attrition %, then exits and '
          'month-end headcount by month. TOTAL = all stores (the Excel Summary). Tree Territory > Zone > Cluster > Store, Excel download. '
          'Exits are counted in the month the employee left (HRMS leaving date).',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-attrition-gap', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['ATTRITION', 'GAP', 'HRMS', 'Retail Support']::text[], 'gap_detail')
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
 where r.code = 'hr-high-attrition-gap';
