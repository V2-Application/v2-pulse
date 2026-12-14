set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > "BGV BGT VS ACT REPORT REVIEW" (14-Dec-2026, V64150: "I need this
-- format [BGV_BGT_VS_ACT_REPORT_REVIEW (2).xlsx]; tree report inside 01-PAN INDIA SUPPORT under the GAP REPORT folder"): a link to
-- the MIS Excel grid /mis/hr-bgv-gap (pulse/modules/mis_hr_bgv_gap_explorer.py, needs that code deployed). It reads Snowflake
-- PULSE.HR_LOCAL_STAFF_BGV_RAW (HRMS Candidate List), PULSE.V_HR_EMPLOYEE_MASTER and PULSE.HR_RETAIL_EXP, all already there, so
-- nothing is created in Snowflake. HR / EXEC / PLATFORM, like the other HR gap reports. The report sits in GAP REPORT only: any
-- other folder entry of it is removed. Idempotent: the report refreshed, its folder item added once.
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
  values ('hr-bgv-gap', 'BGV BGT VS ACT REPORT REVIEW',
          'Store-wise BGV of local staff, as the Retail HR Excel BGV BGT VS ACT REPORT REVIEW: candidates uploaded, rejected and '
          'pending (HRMS Candidate List) and employees joined on the Report Date and this month, pending at LP / Cluster / HR, '
          'BGT vs ACT with GAP, ACH %, STATUS, RCA and ATR. Tree Territory > Zone > Cluster > Store, Excel download.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-bgv-gap', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['BGV', 'CANDIDATE', 'HRMS', 'GAP', 'Retail Support']::text[], 'gap_detail')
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
 where r.code = 'hr-bgv-gap';
