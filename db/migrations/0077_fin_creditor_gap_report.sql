-- 30-Dec-2026 (Finance, Dhyanu): VENDOR GAP REPORT (0076) renamed CREDITOR GAP REPORT, linked next to the CREDITORS
-- REPORT and placed above GRC DONE BUT PI PENDING. User: "AGAINST THE CREDITOR REPORT HAVE THE VENDOR GAP REPORT AND
-- INSTEAD OF VENDOR GAP REPORT RENAME IT AS Creditor gap report and have it above of the grc pi pending report".
--   1. Report 29d37443 and its dataset fin_vendor_gap renamed CREDITOR GAP REPORT; folder links retitled.
--   2. Every dept:FINANCE reports folder that links the CREDITORS REPORT (dbd685e1) gets the CREDITOR GAP REPORT link
--      right after it (added where missing, moved where present).
--   3. Every other dept:FINANCE reports folder that links GRC DONE BUT PI PENDING (4d3826cc), i.e. COMMERCIAL > GAP
--      REPORTS, gets it right above that link (a folder with the CREDITORS REPORT keeps step 2's place).
-- Only links of this report are added or moved; other links keep their order (shifted down by one only when there is
-- no free sort position). Safe to re-run.

update bi.report set name = 'CREDITOR GAP REPORT', updated_at = now()
 where id = '29d37443-0bb7-4e4b-8448-bd4681f4f271' and name is distinct from 'CREDITOR GAP REPORT';
update bi.dataset set name = 'CREDITOR GAP REPORT', updated_at = now()
 where code = 'fin_vendor_gap' and name is distinct from 'CREDITOR GAP REPORT';

do $$
declare
  t      constant text := 'dept:FINANCE';
  base   constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid    constant text := '29d37443-0bb7-4e4b-8448-bd4681f4f271';
  cred   constant text := 'dbd685e1-f986-4b51-a152-2d15db372a3a';   -- CREDITORS REPORT
  grc    constant text := '4d3826cc-499f-4c2f-8986-2775cb61595f';   -- GRC DONE BUT PI PENDING
  rname  constant text := 'CREDITOR GAP REPORT';
  a      record;
  mine   record;
begin
  -- 1. folder link titles
  update nav.item i set title = rname
    from nav.folder f
   where f.id = i.folder_id and f.section = 'reports' and f.tree = t
     and i.url ilike '%/reports/dynamic/' || rid || '%' and i.title is distinct from rname;

  -- 2. right after the CREDITORS REPORT
  for a in select i.folder_id, min(i.sort_order) as so from nav.item i join nav.folder f on f.id = i.folder_id
            where f.section = 'reports' and f.tree = t and not f.is_archived
              and i.url ilike '%/reports/dynamic/' || cred || '%'
            group by i.folder_id loop
    select id, sort_order into mine from nav.item
     where folder_id = a.folder_id and url ilike '%/reports/dynamic/' || rid || '%' order by sort_order limit 1;
    -- already right after it (nothing else in between): leave as is
    continue when mine.id is not null and mine.sort_order > a.so and not exists (
      select 1 from nav.item o where o.folder_id = a.folder_id and o.id <> mine.id
         and o.url not ilike '%/reports/dynamic/' || cred || '%'
         and o.sort_order > a.so and o.sort_order <= mine.sort_order);
    if exists (select 1 from nav.item o where o.folder_id = a.folder_id and o.sort_order = a.so + 1
                  and o.id is distinct from mine.id) then
      update nav.item set sort_order = sort_order + 1
       where folder_id = a.folder_id and sort_order > a.so and id is distinct from mine.id
         and url not ilike '%/reports/dynamic/' || cred || '%';
    end if;
    if mine.id is null then
      insert into nav.item (folder_id, kind, url, title, sort_order) values (a.folder_id, 'link', base || rid, rname, a.so + 1);
    else
      update nav.item set sort_order = a.so + 1 where id = mine.id;
    end if;
  end loop;

  -- 3. right above GRC DONE BUT PI PENDING
  for a in select i.folder_id, min(i.sort_order) as so from nav.item i join nav.folder f on f.id = i.folder_id
            where f.section = 'reports' and f.tree = t and not f.is_archived
              and i.url ilike '%/reports/dynamic/' || grc || '%'
              and not exists (select 1 from nav.item c where c.folder_id = i.folder_id   -- step 2 placed it there
                                 and c.url ilike '%/reports/dynamic/' || cred || '%')
            group by i.folder_id loop
    select id, sort_order into mine from nav.item
     where folder_id = a.folder_id and url ilike '%/reports/dynamic/' || rid || '%' order by sort_order limit 1;
    if mine.id is null then
      insert into nav.item (folder_id, kind, url, title, sort_order) values (a.folder_id, 'link', base || rid, rname, a.so)
      returning id, sort_order into mine;
      update nav.item set sort_order = sort_order + 1 where folder_id = a.folder_id and sort_order >= a.so and id <> mine.id;
      continue;
    end if;
    -- already right above it (nothing else in between): leave as is
    continue when mine.sort_order < a.so and not exists (
      select 1 from nav.item o where o.folder_id = a.folder_id and o.id <> mine.id
         and o.url not ilike '%/reports/dynamic/' || grc || '%'
         and o.sort_order >= mine.sort_order and o.sort_order < a.so);
    if exists (select 1 from nav.item o where o.folder_id = a.folder_id and o.sort_order = a.so - 1 and o.id <> mine.id) then
      update nav.item set sort_order = sort_order + 1 where folder_id = a.folder_id and sort_order >= a.so and id <> mine.id;
      update nav.item set sort_order = a.so where id = mine.id;
    else
      update nav.item set sort_order = a.so - 1 where id = mine.id;
    end if;
  end loop;
end $$;
