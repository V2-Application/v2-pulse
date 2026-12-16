set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > GND GAP REPORT > "GND GAP REPORT" (15-Dec-2026, Pinku: the Retail Allocation Excel
-- GND_Gap_Report (1).xlsx - 5.2 ALLOCATION GONDOLA PLAN VS INSTALLED GONDOLA - "same format"): a link to the MIS Excel grid
-- /mis/gnd-gap (pulse/modules/mis_gnd_gap_explorer.py, needs that code deployed). It reads PULSE.STMJ_EXP and PULSE.V_PLN_LAYOUT
-- straight from Snowflake, so no Snowflake object has to be created first. Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL).
-- matrix gap_detail = the Library's Gap · Detailed column. No role list: whoever sees the folder, like the other gap reports there.
-- Idempotent: the report is refreshed and filed once; a later move of the card in the library is never undone.
do $$
declare
  pan  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  gnd  nav.folder%rowtype;
  fid  uuid;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into gap from nav.folder
   where section = pan.section and tree = pan.tree and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;
  -- 15-Dec-2026: GAP REPORT > GND GAP REPORT holds this grid and the L-ART-layout sheets (gndgx.py, which also makes the folder)
  select * into gnd from nav.folder
   where section = gap.section and tree = gap.tree and parent_id = gap.id and lower(trim(name)) = 'gnd gap report' and not is_archived
   order by created_at limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (fid, gap.section, gap.tree, gap.id, 'GND GAP REPORT', '', gap.path || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = gap.section and tree = gap.tree and parent_id = gap.id))
    returning * into gnd;
  end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  -- 16-Dec-2026 (V64150): renamed from GND GAP - DETAILED GRID; /mis/gnd-gap opens it in the NAPS BGT vs ACT design (app.py, rs_xpack)
  values ('gnd-gap', 'Installed vs Current GND Gap Report',
          'Store-wise gondola (GND) gap, as the Retail Allocation Excel GND Gap Report: installed vs current GND, current vs ALC GND, '
          'current vs the month''s BGT (short / excess) and BGT vs allocation, each flagged beyond +/-10 gondolas. Live from the '
          'ST-MJ table and the DFS space plan. SUMMARY, Territory / Zone / Cluster / Store wise tabs, Excel download.',
          'department', 'SOURCING', 'Retail Allocation', 'link', '/mis/gnd-gap', '{}'::text[],
          array['GND', 'GONDOLA', 'GAP', 'ALLOCATION', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  -- moved from GAP REPORT (where the first version filed it) into GAP REPORT > GND GAP REPORT
  update nav.item set folder_id = gnd.id where report_id = rid and folder_id = gap.id
     and not exists (select 1 from nav.item k where k.folder_id = gnd.id and k.report_id = rid);
  delete from nav.item where report_id = rid and folder_id = gap.id;
  if not exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id where i.report_id = rid and f.tree = gap.tree) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gnd.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gnd.id));
  end if;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.matrix
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'gnd-gap';
