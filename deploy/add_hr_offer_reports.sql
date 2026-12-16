set client_encoding = 'UTF8';
-- Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Recruitment: three more recruitment gap reports in the HR Excels' structure
-- (15-Dec-2026, V64150: "all these gap reports in the above format and in the same path"; the format = OFFER LETTER ISSUE - GAP REPORT,
-- add_hr_offer_gap_report.sql). Pages from pulse/modules/rs_offer_reports.py (RETAIL_HUB.RC_CANDIDATES / RC_STAGES live, nothing to
-- create):
--   hr-offer-letter-tat     OFFER LETTER TAT GAP REPORT               /offer-letter-tat-gap-report
--   hr-offer-acceptance     OFFER LETTER ACCEPTANCE                   /offer-letter-acceptance
--   hr-offer-not-join       OFFER OR NOT JOIN CANDIDATES GAP REPORT   /offer-not-join-gap-report
--   hr-offered-salary-gap   OFFERED SALARY STRUCTURE GAP              /offered-salary-structure-gap
--   hr-salary-negotiation   SALARY NEGOTIATION TRACKER                /salary-negotiation-tracker
-- The Recruitment folder = Retail Support's 03-RETAIL HR > Recruitment. HR / EXEC / PLATFORM only (candidate CTCs,
-- contacts). Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL).
do $$
declare
  rcf  uuid;
  rid  uuid;
  r    record;
begin
  -- 16-Dec-2026: found by its path - the tracker is no longer in it (remove_dept_structure_hr_reports.sql)
  select f.id into rcf
    from nav.folder f join nav.folder p on p.id = f.parent_id
   where f.tree = 'custom:retailsupport' and f.name = 'Recruitment' and p.name = '03-RETAIL HR' and not f.is_archived
   order by f.created_at limit 1;
  if rcf is null then raise exception 'Retail Support > 03-RETAIL HR > Recruitment not found'; end if;

  for r in
    select * from (values
      ('hr-offer-letter-tat', 'OFFER LETTER TAT GAP REPORT', '/offer-letter-tat-gap-report', 'gap_detail',
       'OFFER LETTER TAT GAP REPORT in the HR Excel''s columns, only what Snowflake has: one row per candidate with an offer letter (LOI) '
       'stage in the recruitment app - name, selected for, current company, qualification, current CTC, contact, LOI BGT / ACT and the '
       'GAP (n DAY AGING, ON TIME or OFFER LETTER PENDING). Corrected company name and ATR are not in Snowflake (blank). Live.',
       array['RECRUITMENT', 'OFFER LETTER', 'TAT', 'GAP', 'Retail Support']::text[]),
      ('hr-offer-acceptance', 'OFFER LETTER ACCEPTANCE', '/offer-letter-acceptance', 'gap_detail',
       'OFFER LETTER ACCEPTANCE in the HR Excel''s columns, only what Snowflake has: every candidate whose offer letter is issued - '
       'interviews, salaries, offer letter, joining date BGT / ACT, emp code, V2 offer acceptance, police verification, current '
       'company resignation and follow-up. Last increment is not in Snowflake (blank). Live from the recruitment app.',
       array['RECRUITMENT', 'OFFER LETTER', 'ACCEPTANCE', 'JOINING', 'Retail Support']::text[]),
      ('hr-offer-not-join', 'OFFER OR NOT JOIN CANDIDATES GAP REPORT', '/offer-not-join-gap-report', 'gap_detail',
       'OFFER OR NOT JOIN CANDIDATES in the HR Excel''s sheets, only what Snowflake has: SUMMARY and MONTH WISE SUMMARY (zone wise '
       'documents, BGV, salary negotiation, offer letter and joining status for SM & ASM, SM and ASM), RECURITMENT TRACKER (every '
       'candidate, all stages) and HOLD (salary negotiation and approval). Columns Snowflake has no source for are blank. Live.',
       array['RECRUITMENT', 'OFFER LETTER', 'JOINING', 'BACKOUT', 'GAP', 'Retail Support']::text[]),
      ('hr-offered-salary-gap', 'OFFERED SALARY STRUCTURE GAP', '/offered-salary-structure-gap', 'gap_detail',
       'OFFERED SALARY STRUCTURE GAP in the HR Excel''s columns, only what Snowflake has: every candidate who reached salary '
       'negotiation - current CTC, expected (BGT) and offered (ACT) gross, GAP where the offer is over 20% above the current, status '
       'and remarks. Corrected company name is not in Snowflake (blank). Live from the recruitment app.',
       array['RECRUITMENT', 'SALARY', 'NEGOTIATION', 'GAP', 'Retail Support']::text[]),
      ('hr-salary-negotiation', 'SALARY NEGOTIATION TRACKER', '/salary-negotiation-tracker', 'gap_detail',
       'Salary Negotiation Tracker in the HR Excel''s columns, only what Snowflake has: per negotiation the date, candidate, state, '
       'company, experience, current and offered gross, difference, growth %, management approval, DOJ, status and remarks. '
       'Current company experience and management approval date are not in Snowflake (blank). Live from the recruitment app.',
       array['RECRUITMENT', 'SALARY', 'NEGOTIATION', 'Retail Support']::text[])
    ) v(code, name, url, matrix, descr, tags)
  loop
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name, r.descr, 'department', 'HR', 'Retail HR', 'link', r.url, array['HR', 'EXEC', 'PLATFORM']::text[], r.tags,
            r.matrix)
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;

    delete from nav.item where report_id = rid and folder_id <> rcf;
    if not exists (select 1 from nav.item where folder_id = rcf and report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order)
      values (rcf, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = rcf));
    end if;
  end loop;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url, r.matrix
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code in ('hr-offer-letter-tat', 'hr-offer-acceptance', 'hr-offer-not-join', 'hr-offered-salary-gap', 'hr-salary-negotiation')
 order by i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code in ('hr-offer-letter-tat', 'hr-offer-acceptance', 'hr-offer-not-join', 'hr-offered-salary-gap', 'hr-salary-negotiation'));
-- delete from rpt.report where code in ('hr-offer-letter-tat', 'hr-offer-acceptance', 'hr-offer-not-join', 'hr-offered-salary-gap', 'hr-salary-negotiation');
