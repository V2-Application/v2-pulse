-- Links for the two new B&M formats, put straight into the folders (08-Dec-2026 piyush). There is no "DETAILED" sub-folder:
-- "Detailed" is the column the Report library fills with every item whose title has no ONE LINER / GAP / DASHBOARD
-- (pulse/theme/overrides.js byName), so 0031 found no DETAIL folder and linked nothing.
--   B&M > PRODUCT DEVELOPMENT (b8cc0b1a)  -> WEAVE WISE REPORT          (/mis/pd-weave-wise)
--   B&M > PPT TO PO           (62e8587f)  -> VENDOR PPT TO PRESENTATION (/mis/ppt-to-po?tab=details, the DETAILS sheet tab)
-- Each only if the folder is live and has no link to that page yet (also safe if an admin already added it by hand).
insert into nav.item (folder_id, kind, url, title, sort_order)
select f.id, 'link', 'https://v2pulse.v2retail.com/mis/pd-weave-wise', 'WEAVE WISE REPORT',
       coalesce((select max(i.sort_order) from nav.item i where i.folder_id = f.id), 0) + 10
  from nav.folder f
 where f.id = 'b8cc0b1a-f789-466d-9121-75b8d0ba3565' and not f.is_archived
   and not exists (select 1 from nav.item i where i.folder_id = f.id and i.url like '%/mis/pd-weave-wise%');

insert into nav.item (folder_id, kind, url, title, sort_order)
select f.id, 'link', 'https://v2pulse.v2retail.com/mis/ppt-to-po?tab=details', 'VENDOR PPT TO PRESENTATION',
       coalesce((select max(i.sort_order) from nav.item i where i.folder_id = f.id), 0) + 10
  from nav.folder f
 where f.id = '62e8587f-d5c9-4048-9bbd-376182b017f3' and not f.is_archived
   and not exists (select 1 from nav.item i where i.folder_id = f.id and i.url like '%/mis/ppt-to-po?tab=details%');
