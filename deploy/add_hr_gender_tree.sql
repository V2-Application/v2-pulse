set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > Gap · Detailed > "GAP-GENDER RATIO (TREE)" (10-Dec-2026, V64150: "the tree
-- format report of this inside the PAN INDIA SUPPORT detailed gap section"): a link to the MIS explorer /mis/hr-gender-ratio
-- (pulse/modules/mis_hr_gender_explorer.py, needs that code deployed and the Snowflake view
-- snowflake/hr-seat-gap/05_v_hr_gender_ratio.sql). Idempotent.
do $$
declare
  pan  nav.folder%rowtype;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  -- 10-Dec-2026 (V64150: "directly under the GAP REPORT"): filed in the subfolder 01-PAN INDIA SUPPORT > GAP REPORT
  select * into pan from nav.folder where section = 'reports' and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-gender-ratio-tree', 'GENDER RATIO GAP REPORT',   -- 11-Dec-2026: renamed from GAP-GENDER RATIO (TREE)
          'GENDER RATIO GAP REPORT as a drill-down tree: Territory > Zone > Cluster > Store with TOTAL / SUB TOTAL rows. BGT / ACT from the '
          'HRMS Seat Master, MALE / FEMALE = active employees at their last punch location (HRMS employee master), FEMALE% / MALE% '
          'against BGT and against ACT as in the Excel. Store locations only, counts only. Refreshed daily after the HRMS sync.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-gender-ratio', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['GENDER RATIO', 'GAP', 'HRMS', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> pan.id;
  if not exists (select 1 from nav.item where folder_id = pan.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (pan.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = pan.id));
  end if;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.matrix, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'hr-gender-ratio-tree';
