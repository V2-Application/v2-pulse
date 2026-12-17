-- 17-Dec-2026 (Finance, Dhyanu): one folder at the top of Reports > Finance that shows every finance report.
-- "00-ALL FINANCE REPORTS" holds a second link to each report; the originals stay in their folders (REVENUE, COMMERCIAL, ...).
--
-- * Only the dept:FINANCE reports tree is read and written, and only the new folder gets rows.
-- * A folder limited to some roles (audience_roles), and everything under it, is left out, so a restricted report does not
--   become visible here.
-- * Library reports and links to V2Pulse pages are copied; links to other sites and portals are not. The same report filed in
--   two folders is listed once.
-- * Safe to re-run: the folder is reused and a report already in it is not added again. Nothing happens on a database without
--   Finance folders.
-- * A report added to Finance later needs its own link in this folder too.
do $$
declare
  t    constant text := 'dept:FINANCE';
  nm   constant text := '00-ALL FINANCE REPORTS';
  fid  uuid;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;

  select id into fid from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(name) = lower(nm) and not is_archived;
  if fid is null then
    fid := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    select fid, 'reports', t, null, nm, 'Every finance report in one place. Each report also stays in its own folder.',
           '/' || fid || '/', min(sort_order) - 10
      from nav.folder where section = 'reports' and tree = t and parent_id is null and not is_archived;
  end if;

  with recursive open_folder as (
    select f.id, array[lpad((f.sort_order + 100000)::text, 8, '0') || lower(f.name)] as place
      from nav.folder f
     where f.section = 'reports' and f.tree = t and f.parent_id is null and f.id <> fid
       and not f.is_archived and f.audience_roles = '{}'
    union all
    select f.id, p.place || (lpad((f.sort_order + 100000)::text, 8, '0') || lower(f.name))
      from nav.folder f join open_folder p on p.id = f.parent_id
     where not f.is_archived and f.audience_roles = '{}'
  ),
  item_key as (   -- one key per report: the library report, or the page's path whatever address the link was saved with
    select i.id, i.folder_id, i.kind, i.report_id, i.url, i.title, i.sort_order, i.created_at,
           coalesce(i.report_id::text, lower(regexp_replace(btrim(i.url),
             '^https?://(datacenter(\.v2rd\.com)?|192\.168\.151\.27|v2pulse\.v2retail\.com)(:(8875|8881))?(?=/)', '', 'i'))) as k
      from nav.item i
     where i.kind in ('report', 'link')
  ),
  pick as (
    select distinct on (x.k) x.*, o.place
      from item_key x join open_folder o on o.id = x.folder_id
     where (x.kind = 'report' or x.k like '/%')
       and not exists (select 1 from item_key d where d.folder_id = fid and d.k = x.k)
     order by x.k, o.place, x.sort_order, x.created_at
  )
  insert into nav.item (folder_id, kind, report_id, url, title, sort_order)
  select fid, kind, report_id, url, title,
         coalesce((select max(sort_order) from nav.item where folder_id = fid), 0)
           + 10 * row_number() over (order by place, sort_order, created_at)
    from pick;
end $$;
