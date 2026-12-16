set client_encoding = 'UTF8';
-- Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Dashboard: take out "HR RETAIL STORE DASHBOARD" (hr-retail-store-tree) and
-- "HR RECRUITMENT DASHBOARD" (hr-recruit-dashboard) (16-Dec-2026, V64150: "remove these two"). Only their entries in that folder go:
-- the reports themselves and their places in the HR tree (HR, HR > SUB-DEPT > RECRUITMENT > RETAIL) stay. Idempotent; run at start-up
-- (seed.DEPLOY_FOLDER_SQL).
-- (start-up runs only the first DO block of a deploy script)
do $$
begin
  delete from nav.item i
   using rpt.report r, nav.folder f, nav.folder p
   where r.id = i.report_id and f.id = i.folder_id and p.id = f.parent_id
     and r.code in ('hr-retail-store-tree', 'hr-recruit-dashboard')
     and f.name = 'Dashboard' and p.name = '03-RETAIL HR';
end $$;

select f.name as folder, i.sort_order, r.code, r.name
  from nav.item i join nav.folder f on f.id = i.folder_id join nav.folder p on p.id = f.parent_id join rpt.report r on r.id = i.report_id
 where f.name = 'Dashboard' and p.name = '03-RETAIL HR'
 order by i.sort_order;

-- Undo (puts them back at their old places, 10 and 20):
-- insert into nav.item (folder_id, kind, report_id, sort_order)
-- select f.id, 'report', r.id, case r.code when 'hr-retail-store-tree' then 10 else 20 end
--   from nav.folder f join nav.folder p on p.id = f.parent_id, rpt.report r
--  where f.name = 'Dashboard' and p.name = '03-RETAIL HR' and r.code in ('hr-retail-store-tree', 'hr-recruit-dashboard');
