set client_encoding = 'UTF8';
-- Reports > Retail Support > DEPT STRUCTURE (any depth): take out RETAIL RECRUITMENT TRACKER (hr-recruit-tracker), HR RECRUITMENT
-- DASHBOARD (hr-recruit-dashboard) and HIERARCHY TRACKER - MANPOWER PLAN (hr-manpower-plan-tree) (16-Dec-2026, V64150: "remove these
-- three reports from DEPT STRUCTURE"). On 16-Dec they were in 03-RETAIL HR > Recruitment and 01-PAN INDIA SUPPORT > 07-HR > 01-HIERARCHY.
-- Only those entries go: the reports and their other places (Retail Support > HR, the HR tree) stay. Idempotent; run at start-up
-- (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
begin
  with recursive ds as (
    select f.id from nav.folder f
     where f.tree = 'custom:retailsupport' and f.parent_id is null and f.name = 'DEPT STRUCTURE'
    union all
    select c.id from nav.folder c join ds on c.parent_id = ds.id
  )
  delete from nav.item i
   using rpt.report r
   where r.id = i.report_id
     and r.code in ('hr-recruit-tracker', 'hr-recruit-dashboard', 'hr-manpower-plan-tree')
     and i.folder_id in (select id from ds);
end $$;

select r.code, r.name, f.name as folder
  from nav.item i join rpt.report r on r.id = i.report_id join nav.folder f on f.id = i.folder_id
 where r.code in ('hr-recruit-tracker', 'hr-recruit-dashboard', 'hr-manpower-plan-tree') and f.tree = 'custom:retailsupport';

-- Undo (their 16-Dec places):
-- insert into nav.item (folder_id, kind, report_id, sort_order)
-- select f.id, 'report', r.id, 10 from nav.folder f join nav.folder p on p.id = f.parent_id, rpt.report r
--  where f.tree = 'custom:retailsupport' and f.name = 'Recruitment' and p.name = '03-RETAIL HR' and r.code = 'hr-recruit-tracker';
-- insert into nav.item (folder_id, kind, report_id, sort_order)
-- select f.id, 'report', r.id, 10 from nav.folder f join nav.folder p on p.id = f.parent_id, rpt.report r
--  where f.tree = 'custom:retailsupport' and f.name = '01-HIERARCHY' and p.name = '07-HR' and r.code = 'hr-manpower-plan-tree';
