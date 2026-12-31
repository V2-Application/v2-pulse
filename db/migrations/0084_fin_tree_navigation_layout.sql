-- 31-Dec-2026 (Finance, Dhyanu): the Finance reports tree in the layout of B&M (NAVIGATION / COMMANDMENTS / FUNCTIONS /
-- DASHBOARDS / B&M CURRENT). User: "change it to NAVIGATION, COMMANDMENTS, FUNCTIONS, DASHBOARDS, FINANCE CURRENT. In the
-- FUNCTIONS the REVENUE, COMMERCIAL, EXPENSE and all will be there and in the FINANCE CURRENT all the current reports,
-- structure and folders will be there."
--
-- 1. Five top folders in the dept:FINANCE reports tree, in this order: NAVIGATION, COMMANDMENTS, FUNCTIONS, DASHBOARDS,
--    FINANCE CURRENT. A top folder of that name that already exists is reused.
-- 2. Every other live top folder (00-ALL FINANCE REPORTS, 00-MASTERS, 00-PROJECT, 00-MOTHER DASHBOARD, FINANCE, and any other)
--    moves, whole and unchanged, into FINANCE CURRENT: same folder ids, same links, same order, same audience. Only parent_id
--    and path change (path the same way as the app's own folder move, reports.py move_folder). Old folder links still open.
-- 3. FUNCTIONS gets a copy of every live folder in FINANCE CURRENT > FINANCE (REVENUE, EXPENSE, COMMERCIAL, TAX and any other),
--    with all their sub-folders and links. The copied items point at the SAME reports / masters / presets / urls (nav.item
--    rows and their nav.item_tab tabs), not copies of reports: one edit to a report shows in both places. FINANCE CURRENT keeps
--    the originals.
-- 4. NAVIGATION, COMMANDMENTS and DASHBOARDS start empty.
-- * Only the dept:FINANCE reports tree is written. Reports, datasets, masters and other trees are not touched.
-- * Safe to re-run: folders are reused by name, a moved folder is not moved again, a link a folder already has is not added again.
--   A top folder whose name FINANCE CURRENT already has stays where it is (notice). Nothing happens without Finance folders.
do $$
declare
  t      constant text := 'dept:FINANCE';
  tops   constant text[] := array['NAVIGATION', 'COMMANDMENTS', 'FUNCTIONS', 'DASHBOARDS', 'FINANCE CURRENT'];
  descs  constant text[] := array[
    'Finance navigation: commandments, functions and dashboards with their owners.',
    'Finance commandments.',
    'Finance functions: REVENUE, EXPENSE, COMMERCIAL, TAX. Links to the same reports as FINANCE CURRENT.',
    'Finance dashboards.',
    'The Finance folders and reports as they were on 31-Dec-2026, unchanged.'];
  i       int;
  fid     uuid;
  cur_id  uuid;
  cur_p   text;
  fn_id   uuid;
  fin_id  uuid;
  pdst    uuid;
  dst     uuid;
  x       record;
  moved   int := 0;
  nf      int := 0;
  ni      int := 0;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;

  -- 1: the five top folders, in order
  for i in 1 .. array_length(tops, 1) loop
    select id into fid from nav.folder
     where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(tops[i]) and not is_archived;
    if fid is null then
      fid := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (fid, 'reports', t, null, tops[i], descs[i], '/' || fid || '/', i * 10);
    else
      update nav.folder set sort_order = i * 10, updated_at = now() where id = fid and sort_order <> i * 10;
    end if;
    if tops[i] = 'FINANCE CURRENT' then cur_id := fid; end if;
    if tops[i] = 'FUNCTIONS' then fn_id := fid; end if;
  end loop;
  select path into cur_p from nav.folder where id = cur_id;

  -- 2: every other live top folder moves into FINANCE CURRENT, with its whole subtree
  for x in select f.id, f.name, f.path from nav.folder f
            where f.section = 'reports' and f.tree = t and f.parent_id is null and not f.is_archived
              and upper(btrim(f.name)) <> all (tops)
            order by f.sort_order, f.name loop
    if exists (select 1 from nav.folder s where s.section = 'reports' and s.tree = t and s.parent_id = cur_id
                 and lower(btrim(s.name)) = lower(btrim(x.name)) and not s.is_archived) then
      raise notice 'FINANCE CURRENT already has a folder named %, top folder % left where it is', x.name, x.id;
      continue;
    end if;
    update nav.folder set path = cur_p || x.id || '/' || substr(path, length(x.path) + 1)
     where section = 'reports' and tree = t and path like x.path || '%';
    update nav.folder set parent_id = cur_id, updated_at = now() where id = x.id;
    moved := moved + 1;
  end loop;

  -- 3: FUNCTIONS = a copy of the folders in FINANCE CURRENT > FINANCE, links to the same reports
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id = cur_id and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is null then
    raise notice 'no FINANCE folder in FINANCE CURRENT, FUNCTIONS left empty';
  else
    drop table if exists fin_fmap;
    create temp table fin_fmap (src uuid primary key, dst uuid not null) on commit drop;
    insert into fin_fmap values (fin_id, fn_id);
    for x in
      with recursive s as (
        select f.id, f.parent_id, f.name, f.name_hi, f.description, f.icon, f.sort_order, f.audience_roles, 1 as d
          from nav.folder f where f.parent_id = fin_id and f.section = 'reports' and not f.is_archived
        union all
        select f.id, f.parent_id, f.name, f.name_hi, f.description, f.icon, f.sort_order, f.audience_roles, s.d + 1
          from nav.folder f join s on f.parent_id = s.id where f.section = 'reports' and not f.is_archived)
      select * from s order by d, sort_order, name
    loop
      select m.dst into pdst from fin_fmap m where m.src = x.parent_id;
      dst := null;
      select id into dst from nav.folder
       where section = 'reports' and tree = t and parent_id = pdst and lower(btrim(name)) = lower(btrim(x.name)) and not is_archived;
      if dst is null then
        dst := gen_random_uuid();
        insert into nav.folder (id, section, tree, parent_id, name, name_hi, description, icon, sort_order, audience_roles, path)
        select dst, 'reports', t, pdst, x.name, x.name_hi, x.description, x.icon, x.sort_order, x.audience_roles, p.path || dst || '/'
          from nav.folder p where p.id = pdst;
        nf := nf + 1;
      end if;
      insert into fin_fmap values (x.id, dst) on conflict (src) do nothing;
    end loop;

    -- the items of each copied folder (not of FINANCE itself), with their tabs
    for x in select i.*, m.dst as to_folder from fin_fmap m join nav.item i on i.folder_id = m.src
              where m.src <> fin_id order by m.dst, i.sort_order loop
      if exists (select 1 from nav.item d where d.folder_id = x.to_folder and d.kind = x.kind
                   and d.report_id is not distinct from x.report_id and d.portal_id is not distinct from x.portal_id
                   and d.master_id is not distinct from x.master_id and d.url is not distinct from x.url
                   and d.preset_api is not distinct from x.preset_api and d.preset_owner is not distinct from x.preset_owner
                   and d.preset_name is not distinct from x.preset_name) then
        continue;
      end if;
      dst := gen_random_uuid();
      insert into nav.item (id, folder_id, kind, report_id, portal_id, master_id, url, title, sort_order,
                            preset_api, preset_owner, preset_name, matrix, tab_label)
      values (dst, x.to_folder, x.kind, x.report_id, x.portal_id, x.master_id, x.url, x.title, x.sort_order,
              x.preset_api, x.preset_owner, x.preset_name, x.matrix, x.tab_label);
      insert into nav.item_tab (item_id, sort_order, label, preset_api, preset_owner, preset_name, is_sub)
      select dst, b.sort_order, b.label, b.preset_api, b.preset_owner, b.preset_name, b.is_sub
        from nav.item_tab b where b.item_id = x.id;
      ni := ni + 1;
    end loop;
  end if;

  raise notice 'Finance tree: % top folders moved into FINANCE CURRENT, % folders and % links copied into FUNCTIONS', moved, nf, ni;
end $$;
