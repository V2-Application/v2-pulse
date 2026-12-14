set client_encoding = 'UTF8';
-- Reports > Retail Support > 03-RETAIL HR > Dashboard > "HR RECRUITMENT DASHBOARD" (14-Dec-2026, V64150: sheet "HR RECRUITMENT
-- DASHBOARD." of HR DASHBOARD ONE LINER, Detailed section, tree format): a link to the MIS tree /mis/hr-recruit?rpt=rc-dash
-- (pulse/modules/mis_hr_recruit_explorers.py - RETAIL_HUB.RC_CANDIDATES / RC_STAGES + PULSE.HR_SEAT_MASTER, nothing to create).
-- HR / EXEC / PLATFORM only (candidate names). Idempotent.
do $$
declare
  hr   nav.folder%rowtype;
  db   nav.folder%rowtype;
  rid  uuid;
begin
  select * into hr from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '03-RETAIL HR' and not is_archived;
  if not found then raise exception 'Retail Support > 03-RETAIL HR not found'; end if;
  select * into db from nav.folder where section = 'reports' and parent_id = hr.id and name = 'Dashboard' and not is_archived;
  if not found then raise exception 'Retail Support > 03-RETAIL HR > Dashboard not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-recruit-dashboard', 'HR RECRUITMENT DASHBOARD',
          'HR RECRUITMENT DASHBOARD as a drill-down tree: State > Candidate. SM & ASM vacant seats (HRMS seat master) and the '
          'recruitment stages from the recruitment app - documentation, LP BGV, negotiation (pending due this month / closed this '
          'month), offer letters, acceptance, to be joined and joined (TD / MTD). The INTERVIEW block is blank until the interview '
          'tracker is in the recruitment app.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-recruit?rpt=rc-dash', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['RECRUITMENT', 'HIRING', 'VACANCY', 'DASHBOARD', 'Retail Support']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> db.id;
  if not exists (select 1 from nav.item where folder_id = db.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (db.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = db.id));
  end if;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url, r.matrix, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'hr-recruit-dashboard';

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code = 'hr-recruit-dashboard');
-- delete from rpt.report where code = 'hr-recruit-dashboard';
