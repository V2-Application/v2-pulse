set client_encoding = 'UTF8';
-- Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Recruitment > "OFFER LETTER ISSUE - GAP REPORT" (15-Dec-2026, V64150: the HR
-- Excel "OFFER LETTER ISSUE - 04 NOV-2026.xlsx", only the data Snowflake has, one detailed gap report in the Recruitment folder - not a
-- tab of the RETAIL RECRUITMENT TRACKER). Page /offer-letter-gap-report (pulse/modules/rs_offergap.py: RETAIL_HUB.RC_CANDIDATES /
-- RC_STAGES live, nothing to create). The Recruitment folder = Retail Support's 03-RETAIL HR > Recruitment. HR / EXEC / PLATFORM only (candidate CTCs). Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL).
do $$
declare
  rcf  uuid;
  rid  uuid;
begin
  -- 16-Dec-2026: found by its path - the tracker is no longer in it (remove_dept_structure_hr_reports.sql)
  select f.id into rcf
    from nav.folder f join nav.folder p on p.id = f.parent_id
   where f.tree = 'custom:retailsupport' and f.name = 'Recruitment' and p.name = '03-RETAIL HR' and not f.is_archived
   order by f.created_at limit 1;
  if rcf is null then raise exception 'Retail Support > 03-RETAIL HR > Recruitment not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-offer-letter-gap', 'OFFER LETTER ISSUE - GAP REPORT',
          'OFFER LETTER ISSUE in the HR Excel''s columns, only what Snowflake has: one row per candidate whose offer letter is issued in '
          'the recruitment app - interviews, current company, qualification, experience, previous / offered gross, growth %, salary '
          'negotiation, management remarks, offer letter status and date, joining date - and per candidate the columns Snowflake has '
          'blank (the gap). Mobile and e-mail from HRMS once joined; last increment is not in Snowflake. Live from the recruitment app.',
          'department', 'HR', 'Retail HR', 'link', '/offer-letter-gap-report', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['RECRUITMENT', 'OFFER LETTER', 'GAP', 'CANDIDATES', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> rcf;
  if not exists (select 1 from nav.item where folder_id = rcf and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (rcf, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = rcf));
  end if;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url, r.matrix, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'hr-offer-letter-gap';

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code = 'hr-offer-letter-gap');
-- delete from rpt.report where code = 'hr-offer-letter-gap';
