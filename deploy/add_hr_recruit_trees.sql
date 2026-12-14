set client_encoding = 'UTF8';
-- Reports > Retail Support > 03-RETAIL HR > Recruitment > "RETAIL RECRUITMENT TRACKER" (14-Dec-2026, V64150: the 5 sheets of
-- RETAIL_RECRUITMENT_TRACKER.xlsx "same excel structure and in tree format", Detailed section; then "merge these 5 reports into
-- one report and add 5 tabs"): ONE link to the MIS tree /mis/hr-recruit, whose tabs are SUMMARY-RPT / PENDING / DONE - JOINED &
-- BACKOUT / HOLD / REJECTED (?rpt=rc-summary|rc-pending|rc-done|rc-hold|rc-rejected).
-- Server pulse/modules/mis_hr_recruit_explorers.py - reads V2RETAIL.RETAIL_HUB.RC_CANDIDATES / RC_STAGES live, no object to create.
-- Removes the 5 per-sheet entries an earlier run of this script added. HR / EXEC / PLATFORM only (candidate details). Idempotent.
do $$
declare
  hr   nav.folder%rowtype;
  rc   nav.folder%rowtype;
  rid  uuid;
begin
  select * into hr from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '03-RETAIL HR' and not is_archived;
  if not found then raise exception 'Retail Support > 03-RETAIL HR not found'; end if;
  select * into rc from nav.folder where section = 'reports' and parent_id = hr.id and name = 'Recruitment' and not is_archived;
  if not found then raise exception 'Retail Support > 03-RETAIL HR > Recruitment not found'; end if;

  -- the 5 per-sheet entries -> one report with tabs
  delete from nav.item where report_id in (select id from rpt.report where code in
    ('hr-recruit-summary', 'hr-recruit-pending', 'hr-recruit-done', 'hr-recruit-hold', 'hr-recruit-rejected'));
  delete from rpt.report where code in
    ('hr-recruit-summary', 'hr-recruit-pending', 'hr-recruit-done', 'hr-recruit-hold', 'hr-recruit-rejected');

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-recruit-tracker', 'RETAIL RECRUITMENT TRACKER',
          'RETAIL RECRUITMENT TRACKER as drill-down trees, one tab per sheet: SUMMARY-RPT (pending by stage, to be joined this / next '
          'month), PENDING, DONE - JOINED & BACKOUT, HOLD, REJECTED - Stage > State > Location > Candidate with the tracker''s columns '
          '(previous companies, CTC, experience, interview score cards, every stage''s BGT / ACT dates). Live from the recruitment app.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-recruit', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['RECRUITMENT', 'HIRING', 'CANDIDATES', 'Retail Support']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> rc.id;
  if not exists (select 1 from nav.item where folder_id = rc.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (rc.id, 'report', rid, 10);
  end if;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url, r.matrix, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'hr-recruit-%' order by i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code = 'hr-recruit-tracker');
-- delete from rpt.report where code = 'hr-recruit-tracker';
