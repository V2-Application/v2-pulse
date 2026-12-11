set client_encoding = 'UTF8';
-- Reports > Retail Support (tree custom:retailsupport), 10-Dec-2026:
-- move every item (the 4 reports) out of the top-level folder "01-PAN INDIA SUPPORT (KHUSHAL KUMAR)"
-- into "GAP REPORT", the sub-folder of the top-level folder "01-PAN INDIA SUPPORT".
-- Only nav.item rows move; rpt.report is untouched, so report links and data stay the same.
-- The source folder is left in place (now empty).
-- Idempotent (safe to re-run): a report already placed in GAP REPORT is not duplicated.
do $$
declare
  t      text := 'custom:retailsupport';
  src    uuid;
  pan    uuid;
  dst    uuid;
  n      int;
  base   int;
begin
  select id into strict src from nav.folder
   where section = 'reports' and tree = t and parent_id is null and not is_archived
     and lower(btrim(name)) = lower('01-PAN INDIA SUPPORT (KHUSHAL KUMAR)');

  select id into strict pan from nav.folder
   where section = 'reports' and tree = t and parent_id is null and not is_archived
     and lower(btrim(name)) = lower('01-PAN INDIA SUPPORT');

  -- "GAP REPORT" directly under 01-PAN INDIA SUPPORT (exactly one, or the script stops)
  select id into strict dst from nav.folder
   where section = 'reports' and tree = t and parent_id = pan and not is_archived
     and lower(regexp_replace(btrim(name), '\s+', ' ', 'g')) in ('gap report', 'gap reports');

  select count(*) into n from nav.item where folder_id = src;
  raise notice 'Items in source folder before move: %', n;

  -- drop a source row whose report / portal / link / master is already in GAP REPORT (would be a duplicate)
  delete from nav.item s
   using nav.item d
   where s.folder_id = src and d.folder_id = dst and s.kind = d.kind
     and s.report_id is not distinct from d.report_id
     and s.portal_id is not distinct from d.portal_id
     and s.url is not distinct from d.url
     and s.master_id is not distinct from d.master_id;

  -- append after whatever GAP REPORT already holds, keeping the source order
  select coalesce(max(sort_order), 0) into base from nav.item where folder_id = dst;
  update nav.item i
     set folder_id = dst,
         sort_order = base + 10 * o.rn
    from (select id, row_number() over (order by sort_order, created_at) as rn
            from nav.item where folder_id = src) o
   where i.id = o.id;
  get diagnostics n = row_count;
  raise notice 'Moved % item(s) into GAP REPORT', n;
end $$;

-- check: GAP REPORT now, and the (empty) source folder
select f.name as folder, i.sort_order, i.kind, coalesce(i.title, r.name, i.url) as item
  from nav.folder f
  join nav.item i on i.folder_id = f.id
  left join rpt.report r on r.id = i.report_id
 where f.section = 'reports' and f.tree = 'custom:retailsupport' and not f.is_archived
   and (lower(f.name) = lower('01-PAN INDIA SUPPORT (KHUSHAL KUMAR)')
        or lower(regexp_replace(btrim(f.name), '\s+', ' ', 'g')) in ('gap report', 'gap reports'))
 order by f.name, i.sort_order;
