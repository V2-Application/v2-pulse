set client_encoding = 'UTF8';
-- B&M > PURCHASE/GRC gets the Planning > PURCHASE PLAN reports (14-Dec-2026, V64150: "all report under planning purchase plan
-- I needed add in the B&M > PURCHASE/GRC folder ... just add the purchase plan reports, don't change anything in planning
-- purchase plan, keep them same").
-- Adds to dept:SOURCING > PURCHASE/GRC, directly in the folder (after GRC TRACKER, in the Planning order), one entry for each
-- entry of dept:MERCH > PURCHASE PLAN: the same report (same rpt.report row, so the same page and data) or, for the
-- MONTHLY LIVE PLAN link, the same link. Planning > PURCHASE PLAN is only read, never changed.
-- Idempotent: an entry already in PURCHASE/GRC (same report / same link) is not added twice.
begin;

do $$
declare
  src  uuid;
  dst  uuid;
  base int;
  n    int := 0;
  r    record;
begin
  select id into strict src from nav.folder
   where section = 'reports' and tree = 'dept:MERCH' and parent_id is null and name = 'PURCHASE PLAN' and not is_archived;
  select id into strict dst from nav.folder
   where section = 'reports' and tree = 'dept:SOURCING' and parent_id is null and name = 'PURCHASE/GRC' and not is_archived;
  select coalesce(max(sort_order), 0) into base from nav.item where folder_id = dst;

  for r in select * from nav.item where folder_id = src order by sort_order, id loop
    continue when exists (
      select 1 from nav.item i where i.folder_id = dst and i.kind = r.kind
         and (i.report_id = r.report_id or i.master_id = r.master_id or i.portal_id = r.portal_id
              or (r.kind = 'link' and i.url = r.url)));
    n := n + 1;
    insert into nav.item (id, folder_id, kind, report_id, portal_id, master_id, url, title, sort_order)
    values (gen_random_uuid(), dst, r.kind, r.report_id, r.portal_id, r.master_id, r.url, r.title, base + n * 10);
  end loop;
  raise notice 'added % entries to B&M > PURCHASE/GRC', n;
end $$;

commit;

select f.tree, f.name as folder, i.sort_order, i.kind, coalesce(i.title, rp.name, m.name) as item, coalesce(rp.code, m.code, i.url) as target
  from nav.item i join nav.folder f on f.id = i.folder_id
  left join rpt.report rp on rp.id = i.report_id left join mst.master m on m.id = i.master_id
 where f.section = 'reports' and f.parent_id is null and not f.is_archived
   and ((f.tree = 'dept:SOURCING' and f.name = 'PURCHASE/GRC') or (f.tree = 'dept:MERCH' and f.name = 'PURCHASE PLAN'))
 order by f.tree desc, i.sort_order;
