set client_encoding = 'UTF8';
-- SCM > LOG-OPS > REPORTS > FLEET MANAGEMENT (30-Dec-2026, V64150): "LORRY RUNNING KM - ONE LINER", just before LORRY RUNNING KM; "ONE LINER" in the
-- title puts it in the One liner column. Its page is /lorry-running-km-oneliner (pulse/lorryol, modules/lorryol.py). Safe to re-run: adds one row once.
-- Undo: delete from nav.item where url = '/lorry-running-km-oneliner';
insert into nav.item (folder_id, kind, url, title, sort_order)
select i.folder_id, 'link', '/lorry-running-km-oneliner', 'LORRY RUNNING KM - ONE LINER', i.sort_order - 5
  from nav.item i
  join mst.master m on m.id = i.master_id and m.code = 'scm-lorry-running-km'
  join nav.folder f on f.id = i.folder_id and f.tree = 'dept:WAREHOUSE' and not f.is_archived
 where not exists (select 1 from nav.item x where x.folder_id = i.folder_id and x.url = '/lorry-running-km-oneliner');
