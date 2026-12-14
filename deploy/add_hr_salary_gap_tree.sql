set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > "DESIGNATION WISE SALARY GAP REPORT" (14-Dec-2026, V64150: the
-- Retail HR Excel 2.82 DESIGNATION WISE HIGH SALARY GAP "in the tree format", previous month by itself): a link to the MIS tree
-- /mis/hr-salary-gap (pulse/modules/mis_hr_salary_gap_explorer.py - reads PULSE.HR_SALARY_MONTHLY, no Snowflake object to create).
-- Run AFTER that code is live. HR / EXEC / PLATFORM only (employee salaries). Idempotent.
do $$
declare
  pan  nav.folder%rowtype;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into pan from nav.folder where section = 'reports' and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-salary-gap-tree', 'DESIGNATION WISE SALARY GAP REPORT',
          'DESIGNATION WISE SALARY GAP REPORT as a drill-down tree: State > Store > Designation > Employee with TOTAL / SUB TOTAL rows. '
          'Store employees'' CTC of the previous month (HRMS payroll; moves on by itself each month) vs the average CTC of the same '
          'state + designation: employees above it, more than 20% higher, monthly excess, gap and gap %.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-salary-gap', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['SALARY', 'CTC', 'GAP', 'HRMS', 'Retail Support']::text[], 'gap_detail')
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
 where r.code = 'hr-salary-gap-tree';

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code = 'hr-salary-gap-tree');
-- delete from rpt.report where code = 'hr-salary-gap-tree';
