-- 31-Dec-2026 (Finance, Dhyanu): FINANCE > COMMANDMENTS gets the commandment folders of B&M > COMMANDMENTS, without ABP.
-- User: "add the commandments folders same as B&M", then "do not have the ABP and in the MASTER have the master".
--
-- 1. Ten folders in FINANCE > COMMANDMENTS (made by 0084), in B&M's order: MASTERS, T CODE, MAKER CHECKER, YES/NO, HR,
--    TASK TRACER, PROJECT TRACER, RESOLUTION TRACER, SCORE CARD, SOP. A folder of that name already there is reused.
-- 2. COMMANDMENTS > MASTERS gets a copy of FINANCE CURRENT > 00-MASTERS: its sub-folders (REVENUE / EXPENSE / COMMERCIAL / TAX)
--    and their links. The links open the same masters (nav.item rows and their nav.item_tab tabs copied), not copies of them.
--    00-MASTERS stays where it is, unchanged. The other nine folders start empty.
-- * Only the dept:FINANCE reports tree is written. Reports, datasets, masters and other trees are not touched.
-- * Safe to re-run: folders are reused by name and a link a folder already has is not added again. Nothing happens without
--   a FINANCE > COMMANDMENTS folder.
do $$
declare
  t      constant text := 'dept:FINANCE';
  names  constant text[] := array['MASTERS', 'T CODE', 'MAKER CHECKER', 'YES/NO', 'HR', 'TASK TRACER', 'PROJECT TRACER',
                                  'RESOLUTION TRACER', 'SCORE CARD', 'SOP'];
  cmd_id  uuid;
  cmd_p   text;
  fid     uuid;
  mst_id  uuid;
  src_id  uuid;
  pdst    uuid;
  dst     uuid;
  i       int;
  x       record;
  nf      int := 0;
  ni      int := 0;
begin
  select id, path into cmd_id, cmd_p from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'commandments' and not is_archived;
  if cmd_id is null then
    raise notice 'no FINANCE > COMMANDMENTS folder, nothing done';
    return;
  end if;

  -- 1: the ten folders
  for i in 1 .. array_length(names, 1) loop
    fid := null;
    select id into fid from nav.folder
     where section = 'reports' and tree = t and parent_id = cmd_id and lower(btrim(name)) = lower(names[i]) and not is_archived;
    if fid is null then
      fid := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, path, sort_order)
      values (fid, 'reports', t, cmd_id, names[i], cmd_p || fid || '/', i * 10);
      nf := nf + 1;
    end if;
    if names[i] = 'MASTERS' then mst_id := fid; end if;
  end loop;

  -- 2: MASTERS = a copy of FINANCE CURRENT > 00-MASTERS (links to the same masters)
  select m.id into src_id from nav.folder m join nav.folder c on c.id = m.parent_id
   where m.section = 'reports' and m.tree = t and not m.is_archived and lower(btrim(m.name)) = '00-masters'
     and c.parent_id is null and lower(btrim(c.name)) = 'finance current' and not c.is_archived;
  if src_id is null then
    raise notice 'no FINANCE CURRENT > 00-MASTERS folder, COMMANDMENTS > MASTERS left empty';
  else
    drop table if exists fin_cmap;
    create temp table fin_cmap (src uuid primary key, dst uuid not null) on commit drop;
    insert into fin_cmap values (src_id, mst_id);
    for x in
      with recursive s as (
        select f.id, f.parent_id, f.name, f.name_hi, f.description, f.icon, f.sort_order, f.audience_roles, 1 as d
          from nav.folder f where f.parent_id = src_id and f.section = 'reports' and not f.is_archived
        union all
        select f.id, f.parent_id, f.name, f.name_hi, f.description, f.icon, f.sort_order, f.audience_roles, s.d + 1
          from nav.folder f join s on f.parent_id = s.id where f.section = 'reports' and not f.is_archived)
      select * from s order by d, sort_order, name
    loop
      select m.dst into pdst from fin_cmap m where m.src = x.parent_id;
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
      insert into fin_cmap values (x.id, dst) on conflict (src) do nothing;
    end loop;

    -- the items of 00-MASTERS and of every folder below it, with their tabs
    for x in select i.*, m.dst as to_folder from fin_cmap m join nav.item i on i.folder_id = m.src order by m.dst, i.sort_order loop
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

  raise notice 'Finance commandments: % folders made, % links copied into COMMANDMENTS > MASTERS', nf, ni;
end $$;
