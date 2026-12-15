set client_encoding = 'UTF8';
-- Reports > B&M (tree dept:SOURCING) > HR (15-Dec-2026, Pinku): the HR attendance reports for B&M, laid out as
--   HR > DAILY ATTENDANCE REPORT      Daily Attendance Report (the card already in HR, moved in here)
--                                     Attendance Trend (MTD) Dashboard
--                                     Daily Attendance Dashboard (latest complete day)
--        > GAP DETAILED               LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT - Dashboard
--                                     LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT
-- Only library cards (nav.item) are added; the same rpt.report rows are reused, so data, scope and links are unchanged.
-- The HR department tree (HR > SUB DEPT > ATTENDANCE) keeps its own cards: HR users still find the reports where they were.
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL). Idempotent: a report that already has a card anywhere in the B&M
-- tree is not filed again, so a later move of a card in the library is never undone.
do $$
declare
  hr   nav.folder%rowtype;
  att  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  fid  uuid;
  rid  uuid;
  ttl  text;
  c    record;
begin
  select * into hr from nav.folder
   where section = 'reports' and tree = 'dept:SOURCING' and parent_id is null and name = 'HR' and not is_archived
   order by created_at limit 1;
  if not found then raise exception 'B&M > HR folder not found'; end if;

  -- HR > DAILY ATTENDANCE REPORT
  select * into att from nav.folder
   where section = hr.section and tree = hr.tree and parent_id = hr.id and lower(trim(name)) = 'daily attendance report' and not is_archived
   order by created_at limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (fid, hr.section, hr.tree, hr.id, 'DAILY ATTENDANCE REPORT', '', hr.path || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = hr.section and tree = hr.tree and parent_id = hr.id))
    returning * into att;
  end if;

  -- HR > DAILY ATTENDANCE REPORT > GAP DETAILED
  select * into gap from nav.folder
   where section = att.section and tree = att.tree and parent_id = att.id and lower(trim(name)) = 'gap detailed' and not is_archived
   order by created_at limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (fid, att.section, att.tree, att.id, 'GAP DETAILED', '', att.path || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = att.section and tree = att.tree and parent_id = att.id))
    returning * into gap;
  end if;

  -- the Daily Attendance Report card that sits directly in HR moves into DAILY ATTENDANCE REPORT
  select id into rid from rpt.report where code = 'ct-hr-sf-daily-attendance';
  if rid is not null then
    update nav.item set folder_id = att.id, sort_order = 10 where folder_id = hr.id and report_id = rid
       and not exists (select 1 from nav.item k where k.folder_id = att.id and k.report_id = rid);
    delete from nav.item where folder_id = hr.id and report_id = rid;
  end if;

  for c in select * from (values
      ('ct-hr-sf-daily-attendance',      'att', 10),
      ('ct-hr-sf-attendance-trend-dash', 'att', 20),
      ('ct-hr-sf-daily-attendance-dash', 'att', 30),
      ('HR-SEP-AGEING-GAP-DASH',         'gap', 10),
      ('HR-SEP-AGEING-GAP-RPT',          'gap', 20)) v(code, dst, ord)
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
    values (case c.dst when 'att' then att.id else gap.id end, 'report', rid, ttl, c.ord);
  end loop;
end $$;

-- check: the B&M > HR attendance folders now
select f.name as folder, i.sort_order, coalesce(i.title, r.name) as item, r.code
  from nav.folder f
  join nav.item i on i.folder_id = f.id
  join rpt.report r on r.id = i.report_id
 where f.section = 'reports' and f.tree = 'dept:SOURCING' and not f.is_archived
   and lower(f.name) in ('hr', 'daily attendance report', 'gap detailed')
 order by f.path, i.sort_order;
