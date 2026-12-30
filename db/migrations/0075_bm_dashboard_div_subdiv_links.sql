-- B&M DASHBOARD (/reports/dynamic/6297b3ba-...) by tab, in the folders of B&M > DASHBOARDS (30-Dec-2026, user: "route this
-- Div, Sub Div separately in folder of its"):
--   DASHBOARDS > DIV     (bd859052)  -> B&M DASHBOARD - DIV      (?page=0, the DIV tab)
--   DASHBOARDS > SUB-DIV (b7136b2d)  -> B&M DASHBOARD - SUB-DIV  (?page=1, the SUB-DIV tab)
-- Links to the SAME report, not copies: its layout and the scripts tied to its id stay as they are, and one edit serves both.
-- ?page= is the tab's position in the report, so moving or adding tabs before SUB-DIV needs these links changed too.
-- The link in B&M CURRENT > B&M stays. Each link only if the folder is live and has no link to this report yet.
insert into nav.item (folder_id, kind, url, title, sort_order)
select f.id, 'link', '/reports/dynamic/6297b3ba-db95-41b6-b237-12af98ed21f3?page=' || v.page, v.title,
       coalesce((select max(i.sort_order) from nav.item i where i.folder_id = f.id), 0) + 10
  from (values ('bd859052-5708-4ba8-9142-77e2da12f97e'::uuid, 0, 'B&M DASHBOARD - DIV'),
               ('b7136b2d-5c7c-415f-ba9f-2585c14675dc'::uuid, 1, 'B&M DASHBOARD - SUB-DIV')) as v(folder_id, page, title)
  join nav.folder f on f.id = v.folder_id and not f.is_archived
 where not exists (select 1 from nav.item i where i.folder_id = f.id
                      and i.url like '%/reports/dynamic/6297b3ba-db95-41b6-b237-12af98ed21f3%');
