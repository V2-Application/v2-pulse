set client_encoding = 'UTF8';
-- Reports > Retail Support > HR (the tab's top-level HR folder) holds three reports (16-Dec-2026, V64150: "all 3 Retail Recruitment
-- Tracker, HR RECRUITMENT DASHBOARD, HIERARCHY TRACKER - MANPOWER PLAN inside the Retail Support > HR folder"):
--   10  hr-recruit-tracker      RETAIL RECRUITMENT TRACKER          /retail-recruitment-tracker?sheet=SUMMARY  (no HR RECRUITMENT DASHBOARD tab now)
--   20  hr-recruit-dashboard    HR RECRUITMENT DASHBOARD            /hr-recruitment-dashboard                  (its own report now, rs_recruit.DASH_PACK)
--   30  hr-manpower-plan-tree   HIERARCHY TRACKER - MANPOWER PLAN   /hr-manpower-plan
-- Added there; their other places stay (the tracker's folder 03-RETAIL HR > Recruitment is how add_hr_offer_reports.sql finds that folder).
-- Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL).
do $$
declare
  hr  uuid;
  r   record;
begin
  select f.id into hr from nav.folder f
   where f.tree = 'custom:retailsupport' and f.section = 'reports' and f.parent_id is null and f.name = 'HR' and not f.is_archived
   order by f.created_at limit 1;
  if hr is null then raise exception 'Retail Support > HR not found'; end if;

  -- the dashboard opens its own page (the tracker's ?sheet=DASH tab is gone)
  update rpt.report set url = '/hr-recruitment-dashboard'
   where code = 'hr-recruit-dashboard' and url is distinct from '/hr-recruitment-dashboard';

  for r in
    select x.id, v.ord from (values ('hr-recruit-tracker', 10), ('hr-recruit-dashboard', 20), ('hr-manpower-plan-tree', 30)) v(code, ord)
      join rpt.report x on x.code = v.code
  loop
    if not exists (select 1 from nav.item where folder_id = hr and report_id = r.id) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (hr, 'report', r.id, r.ord);
    end if;
  end loop;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.tree = 'custom:retailsupport' and f.parent_id is null and f.name = 'HR'
 order by i.sort_order;

-- Undo:
-- delete from nav.item i using nav.folder f, rpt.report r
--  where f.id = i.folder_id and r.id = i.report_id and f.tree = 'custom:retailsupport' and f.parent_id is null and f.name = 'HR'
--    and r.code in ('hr-recruit-tracker', 'hr-recruit-dashboard', 'hr-manpower-plan-tree');
-- update rpt.report set url = '/retail-recruitment-tracker?sheet=DASH' where code = 'hr-recruit-dashboard';
