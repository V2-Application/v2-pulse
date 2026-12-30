-- Finance masters added to V2Pulse: ELECTRICITY_MASTER (EXPENDITURE\ELECTRICITY_MASTER.xlsx) (Dhyanu; spec snowflake/fin-masters/fin_masters_spec.py).
-- Data: fin_masters_gold.py loads V2RETAIL.GOLD.FIN_MST_<KEY> (bank account / card numbers, phones, e-mail and PAN masked),
-- read through V2RETAIL.PULSE.V_FIN_MST_<KEY>; reloaded at 09:30 and 18:30 IST when the file has changed.
-- 1. One dataset fin_mst_<key> and one library report per master added here (table of every column, the master's filters).
-- 2. Every master is linked once, directly in the top folder 00-MASTERS (no area folders), and in 00-ALL FINANCE REPORTS.
--    The link block covers every master; a link already there is left alone.
-- 3. The REVENUE / EXPENSE / COMMERCIAL / TAX folders of 0055 inside 00-MASTERS and 00-PROJECT are emptied into their top
--    folder (a link the top folder already has is dropped; sub-folders move unless the name is taken) and archived
--    (is_archived, not deleted). User, 24-Dec: all the masters under 00-MASTERS, the same for 00-PROJECT.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run.

-- ELECTRICITY_MASTER
insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('fin_mst_electricity', $t$FIN MASTER - ELECTRICITY_MASTER$t$, $t$Finance master ELECTRICITY_MASTER from \\file\04-DEPARTMENT\01-FINANCE\08. MASTERS\EXPENDITURE. Reloaded when the file changes (09:30 and 18:30 IST). Bank account and card numbers, phones, e-mail and PAN are masked.$t$, 'V2RETAIL.PULSE.V_FIN_MST_ELECTRICITY', $json$[{"key": "st_cd", "label": "STORE CODE", "col": "ST_CD", "type": "text", "group": "Master"}, {"key": "st_nm", "label": "STORE NAME", "col": "ST_NM", "type": "text", "group": "Master"}, {"key": "category", "label": "CATEGORY", "col": "CATEGORY", "type": "text", "group": "Master"}, {"key": "sr_open_dt", "label": "SR OPEN DT", "col": "SR_OPEN_DT", "type": "date", "group": "Master"}, {"key": "type_of_bill", "label": "TYPE OF BILL", "col": "TYPE_OF_BILL", "type": "text", "group": "Master"}, {"key": "sanction_load", "label": "SANCTION LOAD", "col": "SANCTION_LOAD", "type": "text", "group": "Master"}, {"key": "invoice_day", "label": "INVOICE DATE (DAY OF MONTH)", "col": "INVOICE_DAY", "type": "text", "group": "Master"}, {"key": "bill_due_day", "label": "BILL DUE DATE (DAY OF MONTH)", "col": "BILL_DUE_DAY", "type": "text", "group": "Master"}, {"key": "last_refreshed", "label": "LAST REFRESHED", "col": "LAST_REFRESHED", "type": "text", "group": "Time"}, {"key": "source_file", "label": "SOURCE FILE", "col": "SOURCE_FILE", "type": "text", "group": "Time"}]$json$, $json$[{"key": "area", "label": "AREA", "col": "AREA", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "rows", "label": "ROWS", "col": "ST_CD", "agg": "count", "format": "count", "time_agg": "sum"}]$json$, null, null,
        $t$Loader fin_masters_gold.py at 09:30 and 18:30 IST, when the master file has changed. See LAST REFRESHED.$t$,
        'live', '{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}', 900)
on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, updated_at = now();
update bi.report set definition = $json${"pages": [{"name": "ELECTRICITY_MASTER", "slicers": [{"dim": "category"}, {"dim": "type_of_bill"}, {"dim": "st_cd"}], "visuals": [{"id": "mstelectricit", "type": "table", "title": "ELECTRICITY_MASTER: finance's master (EXPENDITURE). Masked: bank account / card numbers, phones, e-mail, PAN", "dims": ["st_cd", "st_nm", "category", "sr_open_dt", "type_of_bill", "sanction_load", "invoice_day", "bill_due_day", "last_refreshed"], "measures": ["area", "rows"], "sort": {"by": "st_cd", "dir": "asc"}, "x": 0, "y": 0, "w": 12, "h": 22, "limit": 5000, "pageRows": 1000, "totalsTop": true, "fullTotals": true, "fitScreen": true}]}]}$json$, description = $t$Finance master ELECTRICITY_MASTER from \\file\04-DEPARTMENT\01-FINANCE\08. MASTERS\EXPENDITURE. Reloaded when the file changes (09:30 and 18:30 IST). Bank account and card numbers, phones, e-mail and PAN are masked.$t$, updated_at = now() where id = 'd90866d6-2ccb-5da7-a00c-82ef4ed91af2';
insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select 'd90866d6-2ccb-5da7-a00c-82ef4ed91af2', 'library', $t$ELECTRICITY_MASTER$t$, $t$Finance master ELECTRICITY_MASTER from \\file\04-DEPARTMENT\01-FINANCE\08. MASTERS\EXPENDITURE. Reloaded when the file changes (09:30 and 18:30 IST). Bank account and card numbers, phones, e-mail and PAN are masked.$t$, 'Finance', 'fin_mst_electricity', $json${"pages": [{"name": "ELECTRICITY_MASTER", "slicers": [{"dim": "category"}, {"dim": "type_of_bill"}, {"dim": "st_cd"}], "visuals": [{"id": "mstelectricit", "type": "table", "title": "ELECTRICITY_MASTER: finance's master (EXPENDITURE). Masked: bank account / card numbers, phones, e-mail, PAN", "dims": ["st_cd", "st_nm", "category", "sr_open_dt", "type_of_bill", "sanction_load", "invoice_day", "bill_due_day", "last_refreshed"], "measures": ["area", "rows"], "sort": {"by": "st_cd", "dir": "asc"}, "x": 0, "y": 0, "w": 12, "h": 22, "limit": 5000, "pageRows": 1000, "totalsTop": true, "fullTotals": true, "fitScreen": true}]}]}$json$, 'published', '{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}'
 where not exists (select 1 from bi.report where id = 'd90866d6-2ccb-5da7-a00c-82ef4ed91af2');

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  tops  constant text[] := array['00-MASTERS', '00-PROJECT'];
  k        int;
  top_id   uuid;
  top_path text;
  all_id   uuid;
  kids     uuid[];
  cid      uuid;
  cpath    text;
  g        record;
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
    ('TAX', 210, 'cb3de3b2-dfe9-551d-937e-90f664191aad'),
    ('EXPENSE', 220, 'd90866d6-2ccb-5da7-a00c-82ef4ed91af2'),
    ('COMMERCIAL', 220, 'd90866d6-2ccb-5da7-a00c-82ef4ed91af2');

  for k in 1 .. 2 loop
    -- top folder: 00-MASTERS right after 00-ALL FINANCE REPORTS, 00-PROJECT right after 00-MASTERS
    top_id := null;
    select id, path into top_id, top_path from nav.folder
     where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(tops[k]) and not is_archived;
    if top_id is null then
      top_id := gen_random_uuid();
      top_path := '/' || top_id || '/';
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (top_id, 'reports', t, null, tops[k],
              case k when 1 then 'Finance masters (finance''s Masters-finance.xlsx).' else 'Finance projects.' end, top_path,
              coalesce((select min(sort_order) + 1 from nav.folder
                         where section = 'reports' and tree = t and parent_id is null and not is_archived
                           and lower(btrim(name)) = case k when 1 then '00-all finance reports' else lower(tops[1]) end),
                       100));
    end if;

    if k = 1 then
      -- every master once, straight in 00-MASTERS
      insert into nav.item (folder_id, kind, url, title, sort_order)
      select top_id, 'link', base || r.id, r.name, x.ord
        from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
       where not exists (select 1 from nav.item i where i.folder_id = top_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
    end if;

    -- the REVENUE / EXPENSE / COMMERCIAL / TAX folders of 0055 inside the top folder: empty them into it, then archive.
    -- Only those four names, so any other sub-folder (also one moved up here) stays a folder.
    select array_agg(id) into kids from nav.folder
     where parent_id = top_id and not is_archived and upper(btrim(name)) in ('REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX');
    foreach cid in array coalesce(kids, '{}'::uuid[]) loop
      select path into cpath from nav.folder where id = cid;
      delete from nav.item i
       where i.folder_id = cid
         and exists (select 1 from nav.item j where j.folder_id = top_id and j.kind = i.kind
                        and coalesce(j.url, '') = coalesce(i.url, '')
                        and coalesce(j.report_id::text, '') = coalesce(i.report_id::text, '')
                        and coalesce(j.portal_id::text, '') = coalesce(i.portal_id::text, ''));
      update nav.item set folder_id = top_id where folder_id = cid;
      for g in select f.id, f.path, f.name from nav.folder f where f.parent_id = cid and not f.is_archived loop
        if not exists (select 1 from nav.folder x where x.parent_id = top_id and not x.is_archived and lower(x.name) = lower(g.name)) then
          update nav.folder set path = top_path || substr(path, length(cpath) + 1), updated_at = now()
           where path like g.path || '%';
          update nav.folder set parent_id = top_id where id = g.id;
        end if;
      end loop;
      update nav.folder set is_archived = true, updated_at = now()
       where id = cid
         and not exists (select 1 from nav.item i where i.folder_id = cid)
         and not exists (select 1 from nav.folder f where f.parent_id = cid and not f.is_archived);
    end loop;
  end loop;

  -- 00-ALL FINANCE REPORTS keeps every master too
  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || r.id, r.name, 900 + x.ord
      from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || r.id || '%');
  end if;
end $$;
