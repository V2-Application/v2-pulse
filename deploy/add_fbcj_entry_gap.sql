set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > Retail Finance > "FBCJ ENTRY GAP REPORT" (11-Dec-2026, V64150: "build
-- it in the GAP REPORT folder, make a folder called Retail Finance"): a link to the MIS Excel grid /mis/fbcj-entry-gap
-- (pulse/modules/mis_fbcj_gap_explorer.py, needs that code deployed). It reads SAP FBCJ straight from Snowflake
-- (GOLD.FBCJ_POS / FBCJ_CLOSING + PULSE.V_ADMIN_HIERARCHY), so no Snowflake object has to be created first.
-- matrix gap_detail = the Library's Gap · Detailed column. No role list: whoever sees the folder, like the other gap reports there.
-- Idempotent: the Retail Finance folder is made once, the report refreshed, its folder item added once.
do $$
declare
  pan  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  fin  nav.folder%rowtype;
  fid  uuid;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into gap from nav.folder
   where section = pan.section and tree = pan.tree and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;

  select * into fin from nav.folder
   where section = gap.section and tree = gap.tree and parent_id = gap.id and lower(trim(name)) = 'retail finance' and not is_archived;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (fid, gap.section, gap.tree, gap.id, 'Retail Finance', 'Retail Finance gap reports (SAP).', gap.path || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = gap.section and tree = gap.tree and parent_id = gap.id))
    returning * into fin;
  end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('fbcj-entry-gap', 'FBCJ ENTRY GAP REPORT',
          'Store-wise SAP cash journal (FBCJ) entry, as the Retail Finance Excel FBCJ ENTRY GAP REPORT: TD (yesterday) BGT / ACT / '
          'STATUS DONE or PENDING, MTD days with an FBCJ posting against days in the month, the cash journal closing amount as per '
          'SAP (TD and latest this month), with territory, territory head, zone, zonal name, cluster and CM name. REASON / ACTION / '
          'REMARK left blank. SAP data loaded daily at 06:00 IST. Tree Territory > Zone > Cluster > Store, Excel download.',
          'department', 'FINANCE', 'Retail Finance', 'link', '/mis/fbcj-entry-gap', '{}'::text[],
          array['FBCJ', 'CASH JOURNAL', 'GAP', 'SAP', 'Retail Finance', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  delete from nav.item where report_id = rid and folder_id <> fin.id;
  if not exists (select 1 from nav.item where folder_id = fin.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (fin.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fin.id));
  end if;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.matrix, r.audience_roles
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'fbcj-entry-gap';
