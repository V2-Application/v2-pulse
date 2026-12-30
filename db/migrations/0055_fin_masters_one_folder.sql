-- 24-Dec-2026 (Finance, Dhyanu): finance masters move to one top folder.
-- User: one MASTER folder alongside 00-MOTHER DASHBOARD / 00-ALL FINANCE REPORTS, with REVENUE / EXPENSE / COMMERCIAL /
-- TAX folders inside it.
-- 1. New top folder 00-MASTERS in the dept:FINANCE reports tree, right after 00-ALL FINANCE REPORTS, with folders
--    REVENUE / EXPENSE / COMMERCIAL / TAX. The masters of 0054 are linked there by the areas of finance's index.
-- 2. Those master links are removed from FINANCE > REVENUE / EXPENSE / COMMERCIAL / TAX > MASTER. A MASTER folder that 0054
--    created is archived once it is empty; a MASTER folder that existed before 0054 stays as it was.
-- 3. New top folder 00-PROJECT, right after 00-MASTERS, with empty REVENUE / EXPENSE / COMMERCIAL / TAX folders.
-- 4. User: remove MASTER and PROJECT from the internal folders. Every FINANCE > <area> > MASTER(S) / PROJECT(S) folder is
--    emptied into 00-MASTERS / 00-PROJECT > <area> (links and sub-folders move; a link the new folder already has is
--    dropped; a sub-folder whose name the new folder already has stays) and then archived (is_archived, not deleted).
-- 5. 00-ALL FINANCE REPORTS keeps every master. Reports and datasets are not touched.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run: folders are reused, links are added only when missing.

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  nm    constant text := '00-MASTERS';
  areas constant text[] := array['REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX'];
  top_id   uuid;
  top_path text;
  sub_id   uuid;
  fin_id   uuid;
  all_id   uuid;
  ar       text;
  n        int := 0;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;
  create temp table fin_mst (area text, ord int, id uuid) on commit drop;
  insert into fin_mst (area, ord, id) values
    ('REVENUE', 10, 'eb4b43e9-5e44-5954-8694-aecfac8c286d'),
    ('EXPENSE', 10, 'eb4b43e9-5e44-5954-8694-aecfac8c286d'),
    ('COMMERCIAL', 10, 'eb4b43e9-5e44-5954-8694-aecfac8c286d'),
    ('TAX', 10, 'eb4b43e9-5e44-5954-8694-aecfac8c286d'),
    ('REVENUE', 20, '94209745-1f44-518a-b63e-7af306d489f4'),
    ('EXPENSE', 20, '94209745-1f44-518a-b63e-7af306d489f4'),
    ('COMMERCIAL', 20, '94209745-1f44-518a-b63e-7af306d489f4'),
    ('TAX', 20, '94209745-1f44-518a-b63e-7af306d489f4'),
    ('REVENUE', 30, '2dc78585-52b3-5e68-95fa-b4c8fe4eb23a'),
    ('EXPENSE', 30, '2dc78585-52b3-5e68-95fa-b4c8fe4eb23a'),
    ('COMMERCIAL', 30, '2dc78585-52b3-5e68-95fa-b4c8fe4eb23a'),
    ('TAX', 30, '2dc78585-52b3-5e68-95fa-b4c8fe4eb23a'),
    ('REVENUE', 40, '20498321-e71e-577d-b5bf-b435027884b6'),
    ('REVENUE', 50, 'c78288d2-c951-551f-a8b5-7ae8e7c1a0fe'),
    ('REVENUE', 60, '6e59ffed-49cd-5c31-8a1c-a68d669d095c'),
    ('REVENUE', 70, '5dec2abb-3376-57f4-8a8e-9d264feaf655'),
    ('REVENUE', 80, 'c95b0dbd-8230-5fcd-9863-4c26b6f424f7'),
    ('REVENUE', 90, 'd474050d-ff3a-5010-ae93-752281fab85b'),
    ('EXPENSE', 100, '497c0ae2-6659-5f58-9e05-75b8d2bdf306'),
    ('COMMERCIAL', 100, '497c0ae2-6659-5f58-9e05-75b8d2bdf306'),
    ('EXPENSE', 110, '24bcf846-390d-53e1-a532-0b8c8dc5a659'),
    ('COMMERCIAL', 110, '24bcf846-390d-53e1-a532-0b8c8dc5a659'),
    ('EXPENSE', 120, 'f824c850-87b8-50d6-bf61-acf513197928'),
    ('COMMERCIAL', 120, 'f824c850-87b8-50d6-bf61-acf513197928'),
    ('EXPENSE', 130, 'a414a8cb-1762-5c86-b7d5-485eddf7c9ca'),
    ('COMMERCIAL', 130, 'a414a8cb-1762-5c86-b7d5-485eddf7c9ca'),
    ('EXPENSE', 140, '97a7b7dc-0289-50e2-ad7b-88495b4fff9d'),
    ('COMMERCIAL', 140, '97a7b7dc-0289-50e2-ad7b-88495b4fff9d'),
    ('EXPENSE', 150, '73c77504-193c-5339-9a9d-b3f14996b402'),
    ('COMMERCIAL', 150, '73c77504-193c-5339-9a9d-b3f14996b402'),
    ('EXPENSE', 160, '57862391-d917-5a99-8eda-40d8a8ec8eb5'),
    ('COMMERCIAL', 160, '57862391-d917-5a99-8eda-40d8a8ec8eb5'),
    ('TAX', 170, '9cccd541-23d1-51e0-8b58-130b3e07f25a'),
    ('TAX', 180, '6aff0f29-b38a-54f8-82cb-ffd2c0869865'),
    ('TAX', 190, '64c4b4fd-4d7c-5293-9940-f1c377175f8e'),
    ('TAX', 200, '3ec707c9-41b4-5ce8-90da-c7e815d4f315'),
    ('TAX', 210, 'cb3de3b2-dfe9-551d-937e-90f664191aad');

  -- 1. top folder 00-MASTERS, right after 00-ALL FINANCE REPORTS
  select id, path into top_id, top_path from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(nm) and not is_archived;
  if top_id is null then
    top_id := gen_random_uuid();
    top_path := '/' || top_id || '/';
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (top_id, 'reports', t, null, nm, 'Finance masters by area (finance''s Masters-finance.xlsx).', top_path,
            coalesce((select min(sort_order) + 1 from nav.folder
                       where section = 'reports' and tree = t and parent_id is null and not is_archived
                         and lower(btrim(name)) = '00-all finance reports'),
                     (select min(sort_order) - 10 from nav.folder
                       where section = 'reports' and tree = t and parent_id is null and not is_archived),
                     100));
  end if;

  -- 2. REVENUE / EXPENSE / COMMERCIAL / TAX folders inside it, with the master links
  foreach ar in array areas loop
    n := n + 10;
    sub_id := null;
    select id into sub_id from nav.folder where parent_id = top_id and upper(btrim(name)) = ar and not is_archived;
    if sub_id is null then
      sub_id := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (sub_id, 'reports', t, top_id, ar, '', top_path || sub_id || '/', n);
    end if;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select sub_id, 'link', base || r.id, r.name, x.ord
      from fin_mst x join bi.report r on r.id = x.id and r.visibility = 'library'
     where x.area = ar
       and not exists (select 1 from nav.item i where i.folder_id = sub_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
  end loop;

  -- 3. take the master links out of FINANCE > <area> > MASTER; archive a MASTER folder 0054 created once it is empty
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is not null then
    delete from nav.item i
     using nav.folder m, nav.folder a
     where i.folder_id = m.id and m.parent_id = a.id and a.parent_id = fin_id and not a.is_archived
       and upper(btrim(a.name)) = any(areas) and lower(btrim(m.name)) in ('master', 'masters')
       and exists (select 1 from fin_mst x where i.url ilike '%/reports/dynamic/' || x.id || '%');
    update nav.folder m set is_archived = true, updated_at = now()
      from nav.folder a
     where m.parent_id = a.id and a.parent_id = fin_id and upper(btrim(a.name)) = any(areas)
       and lower(btrim(m.name)) = 'master' and not m.is_archived
       and m.description = 'Finance masters (finance''s Masters-finance.xlsx).'
       and not exists (select 1 from nav.item i where i.folder_id = m.id)
       and not exists (select 1 from nav.folder c where c.parent_id = m.id and not c.is_archived);
  end if;

  -- 4. 00-ALL FINANCE REPORTS keeps every master too
  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || r.id, r.name, 900 + x.ord
      from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
  end if;
end $$;

do $$
declare
  t     constant text := 'dept:FINANCE';
  areas constant text[] := array['REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX'];
  tops  constant text[] := array['00-MASTERS', '00-PROJECT'];
  kinds constant text[] := array['master', 'project'];
  k        int;
  top_id   uuid;
  top_path text;
  sub_id   uuid;
  sub_path text;
  fin_id   uuid;
  ar       text;
  n        int;
  o        record;
  c        record;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;

  for k in 1 .. 2 loop
    -- top folder (00-MASTERS already made above; 00-PROJECT goes right after it)
    top_id := null;
    select id, path into top_id, top_path from nav.folder
     where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(tops[k]) and not is_archived;
    if top_id is null then
      top_id := gen_random_uuid();
      top_path := '/' || top_id || '/';
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (top_id, 'reports', t, null, tops[k], 'Finance ' || kinds[k] || ' folders by area.', top_path,
              coalesce((select min(sort_order) + 1 from nav.folder
                         where section = 'reports' and tree = t and parent_id is null and not is_archived
                           and lower(btrim(name)) = lower(tops[k - 1])),
                       100));
    end if;

    n := 0;
    foreach ar in array areas loop
      n := n + 10;
      sub_id := null;
      select id, path into sub_id, sub_path from nav.folder
       where parent_id = top_id and upper(btrim(name)) = ar and not is_archived;
      if sub_id is null then
        sub_id := gen_random_uuid();
        sub_path := top_path || sub_id || '/';
        insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
        values (sub_id, 'reports', t, top_id, ar, '', sub_path, n);
      end if;
      if fin_id is null then
        continue;
      end if;

      -- the old FINANCE > <area> > MASTER(S) / PROJECT(S) folders
      for o in select m.id, m.path from nav.folder m join nav.folder a on a.id = m.parent_id
                where a.parent_id = fin_id and not a.is_archived and upper(btrim(a.name)) = ar and not m.is_archived
                  and lower(btrim(m.name)) in (kinds[k], kinds[k] || 's') loop
        -- links / reports: drop the ones the new folder already has, move the rest
        delete from nav.item i
         where i.folder_id = o.id
           and exists (select 1 from nav.item j where j.folder_id = sub_id and j.kind = i.kind
                          and coalesce(j.url, '') = coalesce(i.url, '')
                          and coalesce(j.report_id::text, '') = coalesce(i.report_id::text, '')
                          and coalesce(j.portal_id::text, '') = coalesce(i.portal_id::text, ''));
        update nav.item set folder_id = sub_id where folder_id = o.id;
        -- sub-folders move with their whole subtree, unless the new folder has one of the same name
        for c in select f.id, f.path, f.name from nav.folder f where f.parent_id = o.id and not f.is_archived loop
          if not exists (select 1 from nav.folder x where x.parent_id = sub_id and not x.is_archived
                            and lower(x.name) = lower(c.name)) then
            update nav.folder set path = sub_path || substr(path, length(o.path) + 1), updated_at = now()
             where path like c.path || '%';
            update nav.folder set parent_id = sub_id where id = c.id;
          end if;
        end loop;
        update nav.folder set is_archived = true, updated_at = now()
         where id = o.id
           and not exists (select 1 from nav.item i where i.folder_id = o.id)
           and not exists (select 1 from nav.folder f where f.parent_id = o.id and not f.is_archived);
      end loop;
    end loop;
  end loop;
end $$;
