set client_encoding = 'UTF8';
-- Reports > B&M (tree dept:SOURCING) > HR (15-Dec-2026, Pinku): the HR attendance reports straight in the B&M HR folder,
-- next to the Daily Attendance Report card already there. The library's matrix puts them by name (no matrix set):
--   REPORT > Detailed   Daily Attendance Report (already there), Attendance Trend (MTD) Dashboard,
--                       Daily Attendance Dashboard (latest complete day)
--   GAP > Detailed      LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT - Dashboard, LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT
-- Only library cards (nav.item) are added; the same rpt.report rows are reused, so data, scope and links are unchanged.
-- The HR department tree (HR > SUB DEPT > ATTENDANCE) keeps its own cards: HR users still find the reports where they were.
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL). Idempotent: a report that already has a card anywhere in the B&M
-- tree is not filed again, so a later move of a card in the library is never undone.
do $$
declare
  hr   nav.folder%rowtype;
  rid  uuid;
  ttl  text;
  c    record;
begin
  select * into hr from nav.folder
   where section = 'reports' and tree = 'dept:SOURCING' and parent_id is null and name = 'HR' and not is_archived
   order by created_at limit 1;
  if not found then raise exception 'B&M > HR folder not found'; end if;

  for c in select * from (values
      ('ct-hr-sf-attendance-trend-dash', 20),
      ('ct-hr-sf-daily-attendance-dash', 30),
      ('HR-SEP-AGEING-GAP-DASH',         40),
      ('HR-SEP-AGEING-GAP-RPT',          50)) v(code, ord)
  loop
    select id into rid from rpt.report where code = c.code;
    if rid is null then
      raise notice 'report % not found - skipped', c.code;
      continue;
    end if;
    if exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id
                where i.report_id = rid and f.tree = hr.tree and f.section = hr.section and not f.is_archived) then
      continue;
    end if;
    -- same card title as in the HR department tree
    select i.title into ttl from nav.item i join nav.folder f on f.id = i.folder_id
     where i.report_id = rid and f.tree = 'dept:HR' order by i.created_at limit 1;
    insert into nav.item (folder_id, kind, report_id, title, sort_order)
    values (hr.id, 'report', rid, ttl, c.ord);
  end loop;
end $$;

-- check: the B&M > HR folder now
select i.sort_order, coalesce(i.title, r.name) as item, r.code, r.matrix
  from nav.folder f
  join nav.item i on i.folder_id = f.id
  join rpt.report r on r.id = i.report_id
 where f.section = 'reports' and f.tree = 'dept:SOURCING' and f.parent_id is null and f.name = 'HR' and not f.is_archived
 order by i.sort_order;
